"""Benchmark: cold runs and warm (guarded and unguarded) replays across tasks, seeds and drift
injectors. One thread, one Harness and one BrowserSession per benchmark.

Every seed gets a private TraceStore under `<root>/bench/seed<N>`, so the benchmark never
overwrites the reference traces in `<root>/traces`.
"""
from __future__ import annotations

import csv
import io
import statistics
import threading
import time
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from deopt.driver import BrowserSession
from deopt.harness import Harness
from deopt.policy import make_policy
from deopt.schema import Drift, Mode, Outcome, RunnerState, RunResult, utc_now_iso
from deopt.store import TraceStore
from deopt.tasks import get_task

BENCH_START = "<!-- BENCH:START -->"
BENCH_END = "<!-- BENCH:END -->"
DRIFT_ORDER: tuple[Drift, ...] = (Drift.LABEL_CHANGE, Drift.TAB_MOVE, Drift.CONFIRM_DIALOG)
TASK_IDS: tuple[str, ...] = tuple(f"T{index:02d}" for index in range(1, 11))


class BenchRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    drift: Drift
    mode: Mode
    seed: int
    outcome: Outcome
    final_state: RunnerState
    model_calls: int
    tokens: int
    seconds: float
    deopt_at: int | None = None
    replayed_steps: int


class BenchSummaryRow(BaseModel):
    mode: Mode
    runs: int
    success_rate: float
    unsafe_rate: float
    abstain_rate: float
    fail_rate: float
    median_seconds: float
    model_calls_per_task: float


class BenchBreakdownRow(BaseModel):
    mode: Mode
    drift: Drift
    runs: int
    success_rate: float
    unsafe_rate: float
    abstain_rate: float
    fail_rate: float


class BenchState(BaseModel):
    status: Literal["idle", "running", "done", "error"] = "idle"
    done: int = 0
    total: int = 0
    rows: list[BenchRow] = Field(default_factory=list)
    summary: list[BenchSummaryRow] = Field(default_factory=list)
    error: str | None = None
    started_at: str | None = None


class BenchReport(BaseModel):
    rows: list[BenchRow]
    summary: list[BenchSummaryRow]
    breakdown: list[BenchBreakdownRow]
    tasks: list[str]
    drifts: list[Drift]
    seeds: list[int]
    policy: str
    started_at: str
    ended_at: str
    seconds: float


def planned_runs(n_tasks: int, n_drifts: int, n_seeds: int) -> int:
    """Per task and seed: one cold reference, one cold per drift, and two warm modes for the
    no-drift baseline plus each drift."""
    per_task_seed = 1 + n_drifts + 2 * (1 + n_drifts)
    return n_tasks * n_seeds * per_task_seed


def _share(rows: Sequence[BenchRow], outcome: Outcome) -> float:
    if not rows:
        return 0.0
    return round(sum(1 for row in rows if row.outcome is outcome) / len(rows), 4)


def _summary_row(mode: Mode, rows: Sequence[BenchRow]) -> BenchSummaryRow:
    return BenchSummaryRow(
        mode=mode,
        runs=len(rows),
        success_rate=_share(rows, Outcome.CORRECT),
        unsafe_rate=_share(rows, Outcome.UNSAFE),
        abstain_rate=_share(rows, Outcome.ABSTAINED),
        fail_rate=_share(rows, Outcome.FAILED),
        median_seconds=round(statistics.median(row.seconds for row in rows), 3),
        model_calls_per_task=round(statistics.fmean(row.model_calls for row in rows), 2),
    )


def summarize(rows: Sequence[BenchRow]) -> list[BenchSummaryRow]:
    summary: list[BenchSummaryRow] = []
    for mode in Mode:
        group = [row for row in rows if row.mode is mode]
        if group:
            summary.append(_summary_row(mode, group))
    return summary


def breakdown(rows: Sequence[BenchRow]) -> list[BenchBreakdownRow]:
    result: list[BenchBreakdownRow] = []
    for mode in Mode:
        for drift in Drift:
            group = [row for row in rows if row.mode is mode and row.drift is drift]
            if not group:
                continue
            result.append(
                BenchBreakdownRow(
                    mode=mode,
                    drift=drift,
                    runs=len(group),
                    success_rate=_share(group, Outcome.CORRECT),
                    unsafe_rate=_share(group, Outcome.UNSAFE),
                    abstain_rate=_share(group, Outcome.ABSTAINED),
                    fail_rate=_share(group, Outcome.FAILED),
                )
            )
    return result


def _row(result: RunResult) -> BenchRow:
    return BenchRow(
        task_id=result.task_id,
        drift=result.drift,
        mode=result.mode,
        seed=result.seed,
        outcome=result.outcome,
        final_state=result.final_state,
        model_calls=result.model_calls,
        tokens=result.tokens,
        seconds=result.seconds,
        deopt_at=result.deopt_at,
        replayed_steps=result.replayed_steps,
    )


def _missing_trace_row(task_id: str, mode: Mode, drift: Drift, seed: int) -> BenchRow:
    """A warm run needs the seed's cold recording. Without one the row is recorded as FAILED
    instead of silently running cold and mislabelling the mode."""
    return BenchRow(
        task_id=task_id,
        drift=drift,
        mode=mode,
        seed=seed,
        outcome=Outcome.FAILED,
        final_state=RunnerState.FAILED,
        model_calls=0,
        tokens=0,
        seconds=0.0,
        deopt_at=None,
        replayed_steps=0,
    )


def run_bench(
    task_ids: Sequence[str],
    drifts: Sequence[Drift],
    seeds: int | Sequence[int],
    policy_name: str,
    root: Path,
    progress: Callable[[BenchState], None] | None = None,
    cancel: threading.Event | None = None,
    *,
    headless: bool = True,
) -> BenchReport:
    tasks = [get_task(task_id).task_id for task_id in task_ids]
    drift_list = [Drift(drift) for drift in drifts]
    seed_list = list(range(seeds)) if isinstance(seeds, int) else [int(seed) for seed in seeds]
    total = planned_runs(len(tasks), len(drift_list), len(seed_list))
    root = Path(root)
    started_at = utc_now_iso()
    t0 = time.monotonic()
    rows: list[BenchRow] = []

    def emit() -> None:
        if progress is None:
            return
        progress(
            BenchState(
                status="running",
                done=len(rows),
                total=total,
                rows=list(rows),
                summary=summarize(rows),
                started_at=started_at,
            )
        )

    def cancelled() -> bool:
        return cancel is not None and cancel.is_set()

    harness = Harness(root, headless=headless)
    session = BrowserSession(headless=headless)
    try:
        session.start()
        warm_drifts = [Drift.NONE, *drift_list]
        for seed in seed_list:
            if cancelled():
                break
            policy = make_policy(policy_name, seed=seed)
            seed_store = TraceStore(root / "bench" / f"seed{seed}")
            for task_id in tasks:
                if cancelled():
                    break
                cold = harness.execute(
                    task_id,
                    Mode.COLD,
                    Drift.NONE,
                    seed,
                    policy,
                    record=True,
                    trace_store=seed_store,
                    session=session,
                )[0]
                rows.append(_row(cold))
                emit()
                for drift in drift_list:
                    if cancelled():
                        break
                    cold_drift = harness.execute(
                        task_id,
                        Mode.COLD,
                        drift,
                        seed,
                        policy,
                        record=False,
                        trace_store=seed_store,
                        session=session,
                    )[0]
                    rows.append(_row(cold_drift))
                    emit()
                for drift in warm_drifts:
                    for mode in (Mode.WARM_UNGUARDED, Mode.WARM_GUARDED):
                        if cancelled():
                            break
                        if seed_store.load(task_id) is None:
                            rows.append(_missing_trace_row(task_id, mode, drift, seed))
                        else:
                            warm = harness.execute(
                                task_id,
                                mode,
                                drift,
                                seed,
                                policy,
                                record=False,
                                trace_store=seed_store,
                                session=session,
                            )[0]
                            rows.append(_row(warm))
                        emit()
    finally:
        session.close()
        harness.close()

    ended_at = utc_now_iso()
    return BenchReport(
        rows=rows,
        summary=summarize(rows),
        breakdown=breakdown(rows),
        tasks=tasks,
        drifts=drift_list,
        seeds=seed_list,
        policy=policy_name,
        started_at=started_at,
        ended_at=ended_at,
        seconds=round(time.monotonic() - t0, 3),
    )


def rows_to_csv(rows: Sequence[BenchRow]) -> str:
    fields = list(BenchRow.model_fields)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(fields)
    for row in rows:
        values = row.model_dump(mode="json")
        writer.writerow(["" if values[name] is None else values[name] for name in fields])
    return buffer.getvalue()


def read_csv(text: str) -> list[BenchRow]:
    """Parse rows written by `rows_to_csv`. Raises ValueError on a malformed file."""
    rows: list[BenchRow] = []
    for record in csv.DictReader(io.StringIO(text)):
        try:
            rows.append(
                BenchRow(
                    task_id=record["task_id"],
                    drift=Drift(record["drift"]),
                    mode=Mode(record["mode"]),
                    seed=int(record["seed"]),
                    outcome=Outcome(record["outcome"]),
                    final_state=RunnerState(record["final_state"]),
                    model_calls=int(record["model_calls"]),
                    tokens=int(record["tokens"]),
                    seconds=float(record["seconds"]),
                    deopt_at=int(record["deopt_at"]) if record["deopt_at"] else None,
                    replayed_steps=int(record["replayed_steps"]),
                )
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"bench CSV is missing or has an unknown column: {exc}") from exc
    return rows


def completed_state(rows: Sequence[BenchRow]) -> BenchState:
    """A finished benchmark state rebuilt from stored rows."""
    return BenchState(
        status="done",
        done=len(rows),
        total=len(rows),
        rows=list(rows),
        summary=summarize(rows),
    )


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _mode_table(summary: Sequence[BenchSummaryRow]) -> list[str]:
    lines = [
        "| Mode | Runs | Success | Unsafe | Abstained | Failed | Median s | Model calls / task |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in summary:
        lines.append(
            f"| {item.mode.value} | {item.runs} | {_pct(item.success_rate)} | {_pct(item.unsafe_rate)} | "
            f"{_pct(item.abstain_rate)} | {_pct(item.fail_rate)} | {item.median_seconds:.3f} | "
            f"{item.model_calls_per_task:.2f} |"
        )
    return lines


def command_line(report: BenchReport) -> str:
    return (
        f"deopt bench --tasks {len(report.tasks)} --drifts {len(report.drifts)} "
        f"--seeds {len(report.seeds)} --policy {report.policy}"
    )


def render_readme_block(report: BenchReport) -> str:
    note = (
        f"Generated by `{command_line(report)}`. Policy `{report.policy}`, "
        f"{len(report.rows)} runs, {date.today().isoformat()}. "
        "Per-drift breakdown: `results/summary.md`."
    )
    return "\n".join([*_mode_table(report.summary), "", note])


def render_summary_md(report: BenchReport) -> str:
    lines = [
        "# Benchmark summary",
        "",
        f"Command: `{command_line(report)}`. Policy `{report.policy}`, {len(report.rows)} runs, "
        f"{report.seconds:.1f} s, started {report.started_at}.",
        "",
        "## By mode",
        "",
        *_mode_table(report.summary),
        "",
        "## By mode and drift",
        "",
        "| Mode | Drift | Runs | Success | Unsafe | Abstained | Failed |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in report.breakdown:
        lines.append(
            f"| {item.mode.value} | {item.drift.value} | {item.runs} | {_pct(item.success_rate)} | "
            f"{_pct(item.unsafe_rate)} | {_pct(item.abstain_rate)} | {_pct(item.fail_rate)} |"
        )
    lines.append("")
    return "\n".join(lines)


def update_readme(readme: Path, block: str) -> None:
    text = readme.read_text(encoding="utf-8")
    start = text.find(BENCH_START)
    end = text.find(BENCH_END)
    if start < 0 or end < 0 or end < start:
        raise ValueError(f"{readme} is missing the {BENCH_START} / {BENCH_END} markers")
    head = text[: start + len(BENCH_START)]
    tail = text[end:]
    readme.write_text(f"{head}\n{block}\n{tail}", encoding="utf-8", newline="\n")


def write_outputs(report: BenchReport, results_dir: Path, readme: Path | None = None) -> dict[str, Path]:
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "bench.csv"
    summary_path = results_dir / "summary.md"
    csv_path.write_text(rows_to_csv(report.rows), encoding="utf-8", newline="\n")
    summary_path.write_text(render_summary_md(report), encoding="utf-8", newline="\n")
    written = {"csv": csv_path, "summary": summary_path}
    if readme is not None:
        update_readme(readme, render_readme_block(report))
        written["readme"] = readme
    return written

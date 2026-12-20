"""Command line entry point: `deopt tasks|run|replay|bench|serve|export-contracts`.

The working root is `DEOPT_ROOT` when set, otherwise the current directory. Traces live in
`<root>/traces`, run logs in `<root>/runs` and benchmark output in `<root>/results`.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from deopt.bench import BenchReport, BenchState, planned_runs, run_bench, write_outputs
from deopt.config import ConfigError
from deopt.harness import Harness
from deopt.policy import PolicyError, make_policy
from deopt.schema import Drift, Mode, RunResult
from deopt.store import TraceStore
from deopt.tasks import TASK_LIST, get_task

ROOT_ENV = "DEOPT_ROOT"
BENCH_DRIFTS = ("label_change", "tab_move", "confirm_dialog")


def _root() -> Path:
    override = os.environ.get(ROOT_ENV)
    return Path(override) if override else Path.cwd()


def _drift(value: str) -> Drift:
    try:
        return Drift(value)
    except ValueError as exc:
        choices = ", ".join(d.value for d in Drift)
        raise argparse.ArgumentTypeError(f"unknown drift '{value}' (choose from {choices})") from exc


def _result_line(result: RunResult, policy: str) -> str:
    return (
        f"{result.task_id} {result.mode.value} drift={result.drift.value} policy={policy} "
        f"outcome={result.outcome.value} state={result.final_state.value} "
        f"model_calls={result.model_calls} tokens={result.tokens} "
        f"replayed={result.replayed_steps} seconds={result.seconds:.2f}"
        + (f" error={result.error}" if result.error else "")
    )


def _print_mode_table(report: BenchReport) -> None:
    print(f"{'mode':<16}{'runs':>6}{'success':>10}{'unsafe':>9}{'abstain':>9}{'fail':>7}{'median s':>10}{'calls/task':>12}")
    for item in report.summary:
        print(
            f"{item.mode.value:<16}{item.runs:>6}{item.success_rate * 100:>9.1f}%"
            f"{item.unsafe_rate * 100:>8.1f}%{item.abstain_rate * 100:>8.1f}%"
            f"{item.fail_rate * 100:>6.1f}%{item.median_seconds:>10.3f}{item.model_calls_per_task:>12.2f}"
        )


def cmd_tasks(_: argparse.Namespace) -> int:
    print(f"{'id':<5}{'slug':<20}{'title':<36}goal")
    for task in TASK_LIST:
        print(f"{task.task_id:<5}{task.slug:<20}{task.title:<36}{task.goal}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    root = _root()
    task = get_task(args.task)
    policy = make_policy(args.policy, seed=args.seed)
    drift = _drift(args.drift)
    with Harness(root, headless=not args.headed) as harness:
        result, _ = harness.execute(task.task_id, Mode.COLD, drift, args.seed, policy, record=drift is Drift.NONE)
    print(_result_line(result, policy.name))
    if drift is Drift.NONE and result.outcome.value == "CORRECT":
        print(f"trace saved to {TraceStore(root).traces_dir / (task.task_id + '.json')}")
    return 0 if result.outcome.value == "CORRECT" else 1


def cmd_replay(args: argparse.Namespace) -> int:
    root = _root()
    task = get_task(args.task)
    store = TraceStore(root)
    if store.load(task.task_id) is None:
        print(
            f"error: no trace for {task.task_id} in {store.traces_dir}. "
            f"Run `deopt run --task {task.task_id}` first.",
            file=sys.stderr,
        )
        return 1
    policy = make_policy(args.policy, seed=args.seed)
    drift = _drift(args.drift)
    mode = Mode.WARM_UNGUARDED if args.unguarded else Mode.WARM_GUARDED
    with Harness(root, headless=not args.headed) as harness:
        result, _ = harness.execute(task.task_id, mode, drift, args.seed, policy, record=False, trace_store=store)
    print(_result_line(result, policy.name))
    return 0 if result.outcome.value == "CORRECT" else 1


def cmd_bench(args: argparse.Namespace) -> int:
    root = _root()
    if not 1 <= args.tasks <= len(TASK_LIST):
        print(f"error: --tasks must be between 1 and {len(TASK_LIST)}", file=sys.stderr)
        return 2
    if not 0 <= args.drifts <= len(BENCH_DRIFTS):
        print(f"error: --drifts must be between 0 and {len(BENCH_DRIFTS)}", file=sys.stderr)
        return 2
    if args.seeds < 1:
        print("error: --seeds must be at least 1", file=sys.stderr)
        return 2
    task_ids = [task.task_id for task in TASK_LIST[: args.tasks]]
    drifts = [Drift(value) for value in BENCH_DRIFTS[: args.drifts]]
    total = planned_runs(len(task_ids), len(drifts), args.seeds)
    print(f"bench: {len(task_ids)} tasks, {len(drifts)} drifts, {args.seeds} seeds, policy {args.policy}, {total} runs")

    def progress(state: BenchState) -> None:
        sys.stdout.write(f"\r  run {state.done}/{state.total}")
        sys.stdout.flush()

    report = run_bench(task_ids, drifts, args.seeds, args.policy, root, progress=progress)
    print()
    _print_mode_table(report)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    written = write_outputs(report, out, readme=root / "README.md" if (root / "README.md").is_file() else None)
    for label, path in written.items():
        print(f"wrote {label}: {path}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from deopt.api import create_api

    root = _root()
    app = create_api(root, headless=not args.headed)
    print(f"deopt control API and Studio on http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def cmd_export_contracts(_: argparse.Namespace) -> int:
    from deopt.contracts import export_contracts

    paths = export_contracts(_root())
    for label, path in paths.items():
        print(f"wrote {label}: {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="deopt", description="Guarded trace-reuse engine for browser agents.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("tasks", help="list benchmark tasks").set_defaults(func=cmd_tasks)

    run = sub.add_parser("run", help="cold run that records a trace")
    run.add_argument("--task", required=True)
    run.add_argument("--drift", default="none", type=_drift)
    run.add_argument("--policy", default="mock", choices=["mock", "byok"])
    run.add_argument("--headed", action="store_true")
    run.add_argument("--seed", type=int, default=0)
    run.set_defaults(func=cmd_run)

    replay = sub.add_parser("replay", help="warm run from the recorded trace")
    replay.add_argument("--task", required=True)
    replay.add_argument("--drift", default="none", type=_drift)
    replay.add_argument("--unguarded", action="store_true")
    replay.add_argument("--policy", default="mock", choices=["mock", "byok"])
    replay.add_argument("--headed", action="store_true")
    replay.add_argument("--seed", type=int, default=0)
    replay.set_defaults(func=cmd_replay)

    bench = sub.add_parser("bench", help="run the benchmark and write results")
    bench.add_argument("--tasks", type=int, default=10)
    bench.add_argument("--drifts", type=int, default=3)
    bench.add_argument("--seeds", type=int, default=3)
    bench.add_argument("--policy", default="mock", choices=["mock", "byok"])
    bench.add_argument("--out", default="results")
    bench.set_defaults(func=cmd_bench)

    serve = sub.add_parser("serve", help="run the control API and Studio")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--headed", action="store_true")
    serve.set_defaults(func=cmd_serve)

    sub.add_parser("export-contracts", help="write contracts/ for the Kotlin port").set_defaults(
        func=cmd_export_contracts
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (PolicyError, ConfigError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

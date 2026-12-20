"""Benchmark rows, CSV, summary rates and README marker replacement."""
from __future__ import annotations

from pathlib import Path

import pytest

from deopt.bench import (
    BENCH_END,
    BENCH_START,
    BenchRow,
    read_csv,
    rows_to_csv,
    run_bench,
    update_readme,
    write_outputs,
)
from deopt.schema import Drift, Mode


@pytest.fixture(scope="module")
def bench_report(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("bench-root")
    report = run_bench(["T01", "T02"], [Drift.LABEL_CHANGE], 1, "mock", root)
    return root, report


def test_row_count_matches_plan(bench_report) -> None:
    _, report = bench_report
    # 2 tasks * 1 seed * (1 cold + 1 cold per drift + 2 warm modes * (1 + 1 drift))
    assert len(report.rows) == 2 * (1 + 1 + 2 * 2)
    cold_rows = [row for row in report.rows if row.mode is Mode.COLD]
    assert {row.drift for row in cold_rows} == {Drift.NONE, Drift.LABEL_CHANGE}
    assert {row.mode for row in report.rows} == set(Mode)


def test_warm_rows_replay_without_model_calls(bench_report) -> None:
    _, report = bench_report
    warm_none = [row for row in report.rows if row.mode is not Mode.COLD and row.drift is Drift.NONE]
    assert warm_none and all(row.model_calls == 0 for row in warm_none)
    assert all(row.outcome.value == "CORRECT" for row in warm_none)


def test_summary_rates_are_fractions(bench_report) -> None:
    _, report = bench_report
    assert report.summary
    for item in report.summary:
        for rate in (item.success_rate, item.unsafe_rate, item.abstain_rate, item.fail_rate):
            assert 0.0 <= rate <= 1.0
        assert item.success_rate + item.unsafe_rate + item.abstain_rate + item.fail_rate == pytest.approx(1.0)
        assert item.median_seconds >= 0.0


def test_csv_header_and_rows(bench_report, tmp_path: Path) -> None:
    _, report = bench_report
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{BENCH_START}\nold table\n{BENCH_END}\noutro\n", encoding="utf-8")
    written = write_outputs(report, tmp_path / "results", readme=readme)

    lines = written["csv"].read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(BenchRow.model_fields)
    assert len(lines) == len(report.rows) + 1
    assert rows_to_csv(report.rows) == written["csv"].read_text(encoding="utf-8")


def test_summary_markdown_has_both_tables(bench_report, tmp_path: Path) -> None:
    _, report = bench_report
    written = write_outputs(report, tmp_path / "results")
    text = written["summary"].read_text(encoding="utf-8")
    assert "## By mode\n" in text
    assert "## By mode and drift" in text
    assert "| warm_guarded | label_change |" in text


def test_readme_markers_are_replaced(bench_report, tmp_path: Path) -> None:
    _, report = bench_report
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{BENCH_START}\nold table\n{BENCH_END}\noutro\n", encoding="utf-8")
    write_outputs(report, tmp_path / "results", readme=readme)
    text = readme.read_text(encoding="utf-8")
    assert text.startswith("intro\n")
    assert text.endswith(f"{BENCH_END}\noutro\n")
    assert "old table" not in text
    assert "| Mode | Runs |" in text
    assert "deopt bench --tasks 2 --drifts 1 --seeds 1 --policy mock" in text


def test_update_readme_requires_markers(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("no markers here\n", encoding="utf-8")
    with pytest.raises(ValueError):
        update_readme(readme, "table")


def test_csv_round_trips_through_read_csv(bench_report) -> None:
    _, report = bench_report
    assert read_csv(rows_to_csv(report.rows)) == report.rows


def test_read_csv_rejects_unknown_columns() -> None:
    with pytest.raises(ValueError):
        read_csv("task_id,drift\nT01,none\n")

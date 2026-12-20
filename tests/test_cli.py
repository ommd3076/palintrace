"""CLI commands, exercised through main([...]) with DEOPT_ROOT pointing at a temp directory."""
from __future__ import annotations

from pathlib import Path

import pytest

from deopt.cli import main


@pytest.fixture
def cli_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setenv("DEOPT_ROOT", str(root))
    monkeypatch.setenv("DEOPT_HOME", str(tmp_path / "home"))
    monkeypatch.chdir(root)
    return root


def test_tasks_lists_all_ten(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["tasks"]) == 0
    out = capsys.readouterr().out
    for index in range(1, 11):
        assert f"T{index:02d}" in out


def test_unknown_task_is_an_error(cli_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--task", "T99"]) == 2
    assert "unknown task" in capsys.readouterr().err


def test_replay_without_trace_explains_how_to_record(cli_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["replay", "--task", "T02"]) == 1
    err = capsys.readouterr().err
    assert "no trace for T02" in err
    assert "deopt run --task T02" in err


def test_run_records_trace_and_replay_uses_no_model(cli_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--task", "T02"]) == 0
    assert (cli_root / "traces" / "T02.json").is_file()
    cold_line = capsys.readouterr().out
    assert "cold" in cold_line and "outcome=CORRECT" in cold_line

    assert main(["replay", "--task", "T02"]) == 0
    warm_line = capsys.readouterr().out
    assert "warm_guarded" in warm_line
    assert "model_calls=0" in warm_line
    assert "outcome=CORRECT" in warm_line

    assert main(["replay", "--task", "T02", "--unguarded"]) == 0
    assert "warm_unguarded" in capsys.readouterr().out

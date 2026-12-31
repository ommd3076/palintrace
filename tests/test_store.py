from pathlib import Path

import pytest

from deopt.schema import Drift, Mode, Outcome, RunEvent, RunnerState, RunResult, Trace
from deopt.store import TraceStore


def test_trace_store_round_trip(tmp_path: Path) -> None:
    store = TraceStore(tmp_path)
    trace = Trace(task_id="T02", app="mock-ehr", created_at="2026-01-01T00:00:00Z", steps=[])
    path = store.save(trace)
    assert path == tmp_path / "traces" / "T02.json"
    assert store.load("T02") == trace
    assert store.load("T99") is None
    assert [t.task_id for t in store.list()] == ["T02"]
    assert store.delete("T02") is True
    assert store.list() == []


def test_run_store_round_trip(tmp_path: Path) -> None:
    store = TraceStore(tmp_path)
    result = RunResult(
        run_id="r1",
        task_id="T02",
        mode=Mode.COLD,
        drift=Drift.NONE,
        seed=0,
        policy="mock",
        outcome=Outcome.CORRECT,
        final_state=RunnerState.DONE,
        steps=5,
        replayed_steps=0,
        model_calls=5,
        tokens=0,
        seconds=1.5,
        started_at="2026-01-01T00:00:00Z",
        ended_at="2026-01-01T00:00:02Z",
    )
    event = RunEvent(run_id="r1", seq=0, state=RunnerState.COLD, step_index=0)
    store.save_run(result, [event])
    loaded = store.load_run("r1")
    assert loaded is not None
    assert loaded[0] == result
    assert loaded[1] == [event]
    assert store.list_runs() == [result]


@pytest.mark.parametrize("bad_id", ["", "../escape", "..\\escape", "a/b", "a\\b", "x\x00y"])
def test_store_rejects_invalid_identifiers(tmp_path: Path, bad_id: str) -> None:
    store = TraceStore(tmp_path)
    with pytest.raises(ValueError):
        store.load(bad_id)
    with pytest.raises(ValueError):
        store.delete(bad_id)
    with pytest.raises(ValueError):
        store.load_run(bad_id)

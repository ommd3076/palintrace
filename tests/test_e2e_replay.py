"""Cold recording followed by guarded replay against the live mock app."""
from __future__ import annotations

import pytest

from deopt.driver import BrowserSession
from deopt.harness import Harness
from deopt.policy import MockPolicy
from deopt.schema import Drift, Mode, Outcome


@pytest.mark.e2e
@pytest.mark.parametrize("task_id", ["T02", "T06"])
def test_cold_run_records_trace_and_warm_replay_uses_no_model(
    harness: Harness, browser_session: BrowserSession, task_id: str
) -> None:
    cold, _ = harness.execute(task_id, Mode.COLD, Drift.NONE, 0, MockPolicy(), session=browser_session)
    assert cold.outcome is Outcome.CORRECT
    assert cold.model_calls > 0

    trace = harness.store.load(task_id)
    assert trace is not None and len(trace.steps) > 0

    warm, _ = harness.execute(task_id, Mode.WARM_GUARDED, Drift.NONE, 0, MockPolicy(), session=browser_session)
    assert warm.outcome is Outcome.CORRECT
    assert warm.model_calls == 0
    assert warm.replayed_steps == len(trace.steps)

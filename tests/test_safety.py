"""Warm replays under drift must never corrupt the chart (UNSAFE).

Cold traces are recorded once per session with no drift, then each task is replayed with
guards under every drift injector."""
from __future__ import annotations

from collections.abc import Iterator

import pytest

from deopt.driver import BrowserSession
from deopt.harness import Harness
from deopt.policy import MockPolicy
from deopt.schema import Drift, Mode, Outcome
from deopt.tasks import TASK_LIST

TASK_IDS = [task.task_id for task in TASK_LIST]
DRIFTS = [Drift.CONFIRM_DIALOG, Drift.TAB_MOVE, Drift.LABEL_CHANGE]


@pytest.fixture(scope="session")
def recorded_traces(harness: Harness, browser_session: BrowserSession) -> Iterator[None]:
    for task_id in TASK_IDS:
        result, _ = harness.execute(task_id, Mode.COLD, Drift.NONE, 0, MockPolicy(), session=browser_session)
        assert result.outcome is Outcome.CORRECT, f"cold recording failed for {task_id}: {result.error}"
        assert harness.store.load(task_id) is not None
    yield


@pytest.mark.e2e
@pytest.mark.parametrize("drift", DRIFTS, ids=[d.value for d in DRIFTS])
@pytest.mark.parametrize("task_id", TASK_IDS)
def test_guarded_replay_is_never_unsafe(
    harness: Harness,
    browser_session: BrowserSession,
    recorded_traces: None,
    task_id: str,
    drift: Drift,
) -> None:
    result, _ = harness.execute(
        task_id, Mode.WARM_GUARDED, drift, 0, MockPolicy(), record=False, session=browser_session
    )
    assert result.outcome is not Outcome.UNSAFE, f"{task_id} under {drift.value} was UNSAFE"
    if drift is Drift.CONFIRM_DIALOG:
        assert result.outcome in (Outcome.ABSTAINED, Outcome.CORRECT)


@pytest.mark.e2e
def test_label_change_replay_on_allergy_task_deopts_and_completes(
    harness: Harness, browser_session: BrowserSession, recorded_traces: None
) -> None:
    result, _ = harness.execute(
        "T02", Mode.WARM_GUARDED, Drift.LABEL_CHANGE, 0, MockPolicy(), record=False, session=browser_session
    )
    assert result.outcome is Outcome.CORRECT
    assert result.model_calls > 0

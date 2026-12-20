import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from deopt.schema import Action, Guard, Step, Trace

FIXTURE = Path(__file__).parent / "fixtures" / "sample_trace.json"


def test_fixture_round_trips_exactly() -> None:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    trace = Trace.model_validate(raw)
    assert len(trace.steps) == 5
    dumped = json.loads(trace.model_dump_json())
    assert dumped == raw


def test_trace_keys_are_exact() -> None:
    trace = Trace(task_id="T02", app="mock-ehr", created_at="2026-01-01T00:00:00Z", steps=[])
    assert list(json.loads(trace.model_dump_json()).keys()) == ["task_id", "app", "created_at", "steps"]


def test_step_and_nested_keys_are_exact() -> None:
    step = Step(
        action=Action(type="click", target='button "Save"'),
        pre=[Guard(kind="exists", target='button "Save"', expected="")],
        irreversible=True,
    )
    payload = json.loads(step.model_dump_json())
    assert list(payload.keys()) == ["action", "pre", "post", "irreversible"]
    assert list(payload["action"].keys()) == ["type", "target", "value"]
    assert list(payload["pre"][0].keys()) == ["kind", "target", "expected"]


def test_null_value_is_emitted() -> None:
    action = Action(type="back", target="home")
    assert json.loads(action.model_dump_json()) == {"type": "back", "target": "home", "value": None}


def test_extra_keys_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Action.model_validate({"type": "click", "target": "x", "value": None, "extra": 1})
    with pytest.raises(ValidationError):
        Trace.model_validate({"task_id": "T", "app": "a", "created_at": "x", "steps": [], "bogus": True})


def test_invalid_action_type_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Action.model_validate({"type": "drag", "target": "x", "value": None})

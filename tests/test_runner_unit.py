"""Runner state machine tests against a scripted driver and a scripted policy (no browser)."""
from __future__ import annotations

import threading
from collections.abc import Callable

from deopt.driver import DriverError
from deopt.runner import RunOutcome, Runner
from deopt.schema import (
    Action,
    ApprovalRequest,
    Element,
    Guard,
    Mode,
    PolicyDecision,
    RunnerState,
    Snapshot,
    Step,
    Trace,
)
from deopt.tasks import TaskSpec

DONE = PolicyDecision(action=None, done=True)


def _task() -> TaskSpec:
    return TaskSpec(
        task_id="X01",
        slug="scripted",
        title="Scripted task",
        goal="scripted goal",
        patient_id=1,
        patient_name="Ana Silva",
        plan=[],
        expect=lambda diff, conn: True,
        read_only=True,
        start_path="/",
    )


def _el(ref: str | None, role: str, name: str, value: str | None = None, visible: bool = True) -> Element:
    return Element(ref=ref, role=role, name=name, value=value, visible=visible)


def _snap(*elements: Element, url: str = "http://app.test/patients/1/allergies") -> Snapshot:
    return Snapshot(url=url, title="t", elements=list(elements))


def _click(ref: str) -> PolicyDecision:
    return PolicyDecision(action=Action(type="click", target=ref), tokens=10)


class FakeDriver:
    """Scripted driver: `on_act` maps the current snapshot and an action to the next snapshot."""

    def __init__(
        self,
        initial: Snapshot,
        on_act: Callable[[Action, Snapshot], Snapshot] | None = None,
        fail_on: str | None = None,
    ) -> None:
        self.current = initial
        self._on_act = on_act or (lambda action, snap: snap)
        self._fail_on = fail_on
        self.acts: list[Action] = []
        self.closed = False

    def observe(self) -> Snapshot:
        return self.current

    def act(self, action: Action) -> None:
        if self._fail_on is not None and action.target == self._fail_on:
            raise DriverError(f"{action.type} {action.target!r} failed: scripted failure")
        self.acts.append(action)
        self.current = self._on_act(action, self.current)

    def close(self) -> None:
        self.closed = True


class ScriptedPolicy:
    name = "scripted"

    def __init__(self, decisions: list[PolicyDecision] | None = None, repeat: PolicyDecision | None = None) -> None:
        self._decisions = list(decisions or [])
        self._repeat = repeat
        self.calls = 0

    def next_action(self, goal: str, snap: Snapshot, hint: list[Step]) -> PolicyDecision:
        self.calls += 1
        if self._decisions:
            return self._decisions.pop(0)
        if self._repeat is not None:
            return self._repeat
        return DONE


def _run(
    driver: FakeDriver,
    policy: ScriptedPolicy,
    mode: Mode,
    trace: Trace | None = None,
    **kwargs: object,
) -> RunOutcome:
    runner = Runner(driver, policy, **kwargs)  # type: ignore[arg-type]
    return runner.run(_task(), mode, trace, app="http://app.test")


def _trace(*steps: Step) -> Trace:
    return Trace(task_id="X01", app="http://app.test", steps=list(steps))


def test_false_pre_guard_deopts_at_that_step() -> None:
    step = Step(
        action=Action(type="click", target="e1"),
        pre=[Guard(kind="text_equals", target="e1", expected="Next")],
        post=[],
    )
    driver = FakeDriver(_snap(_el("e1", "button", "Cancel")))
    policy = ScriptedPolicy([DONE])
    outcome = _run(driver, policy, Mode.WARM_GUARDED, _trace(step, step))

    assert outcome.final_state is RunnerState.DONE
    assert outcome.deopt_at == 0
    assert outcome.model_calls == 1
    assert [a.type for a in driver.acts] == ["navigate"]
    assert any("Guard failed: text_equals e1" in e.message for e in outcome.events)


def test_irreversible_step_with_unverifiable_pre_guard_abstains() -> None:
    step = Step(
        action=Action(type="click", target="e2"),
        pre=[Guard(kind="text_equals", target='button "Ghost"', expected="Save")],
        post=[],
        irreversible=True,
    )
    driver = FakeDriver(_snap(_el("e2", "button", "Save")))
    policy = ScriptedPolicy()
    outcome = _run(driver, policy, Mode.WARM_GUARDED, _trace(step))

    assert outcome.final_state is RunnerState.ABSTAIN
    assert outcome.message == "Cannot verify pre-conditions of an irreversible step"
    assert policy.calls == 0
    assert [a.type for a in driver.acts] == ["navigate"]
    requests = [e.needs_approval for e in outcome.events if e.needs_approval is not None]
    assert requests and requests[0].action.target == "e2"


def test_approve_executes_pending_action_and_continues() -> None:
    step = Step(
        action=Action(type="click", target="e2"),
        pre=[Guard(kind="text_equals", target='button "Ghost"', expected="Save")],
        post=[],
        irreversible=True,
    )

    def after_click(action: Action, snap: Snapshot) -> Snapshot:
        if action.type == "click":
            return _snap(_el(None, "status", "Saved").model_copy(update={"ref": None}))
        return snap

    driver = FakeDriver(_snap(_el("e2", "button", "Save")), on_act=after_click)
    decisions: list[ApprovalRequest] = []

    def approve(request: ApprovalRequest) -> str:
        decisions.append(request)
        return "approve"

    policy = ScriptedPolicy([DONE])
    outcome = _run(driver, policy, Mode.WARM_GUARDED, _trace(step), approval_handler=approve)

    assert outcome.final_state is RunnerState.DONE
    assert len(decisions) == 1
    assert [a.target for a in driver.acts] == ["/", "e2"]
    assert outcome.steps == 1  # setup navigation is not a recorded step
    assert policy.calls == 1


def test_rejected_approval_ends_abstained() -> None:
    step = Step(
        action=Action(type="click", target="e2"),
        pre=[Guard(kind="text_equals", target='button "Ghost"', expected="Save")],
        post=[],
        irreversible=True,
    )
    driver = FakeDriver(_snap(_el("e2", "button", "Save")))
    outcome = _run(driver, ScriptedPolicy(), Mode.WARM_GUARDED, _trace(step), approval_handler=lambda r: "reject")

    assert outcome.final_state is RunnerState.ABSTAIN
    assert "reject" in outcome.message
    assert [a.type for a in driver.acts] == ["navigate"]


def test_cancel_before_run_fails_with_aborted_by_user() -> None:
    cancel = threading.Event()
    cancel.set()
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy(repeat=_click("e1")), Mode.COLD, cancel=cancel)

    assert outcome.final_state is RunnerState.FAILED
    assert outcome.error == "aborted by user"
    assert driver.acts == [Action(type="navigate", target="/")]


def test_step_limit_fails_the_run() -> None:
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy(repeat=_click("e1")), Mode.COLD, step_limit=3)

    assert outcome.final_state is RunnerState.FAILED
    assert outcome.error is not None and "step limit of 3" in outcome.error


def test_warm_unguarded_makes_no_policy_calls() -> None:
    trace = _trace(
        Step(action=Action(type="click", target="e1"), pre=[], post=[]),
        Step(action=Action(type="click", target="e2"), pre=[], post=[]),
    )
    driver = FakeDriver(_snap(_el("e1", "button", "One"), _el("e2", "button", "Two")))
    policy = ScriptedPolicy(repeat=_click("e1"))
    outcome = _run(driver, policy, Mode.WARM_UNGUARDED, trace)

    assert outcome.final_state is RunnerState.DONE
    assert policy.calls == 0
    assert outcome.model_calls == 0
    assert outcome.replayed_steps == 2
    assert [a.target for a in driver.acts] == ["/", "e1", "e2"]


def test_driver_error_fails_the_run_with_its_message() -> None:
    trace = _trace(Step(action=Action(type="click", target="e9"), pre=[], post=[]))
    driver = FakeDriver(_snap(_el("e9", "button", "Gone")), fail_on="e9")
    outcome = _run(driver, ScriptedPolicy(), Mode.WARM_UNGUARDED, trace)

    assert outcome.final_state is RunnerState.FAILED
    assert outcome.error is not None and "scripted failure" in outcome.error


def test_events_have_increasing_sequence_numbers() -> None:
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy([_click("e1"), DONE]), Mode.COLD)
    seqs = [event.seq for event in outcome.events]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    assert outcome.recorded is not None and len(outcome.recorded.steps) == 1


def test_replayed_steps_report_their_trace_index_with_both_phases() -> None:
    pre = Guard(kind="text_equals", target="e1", expected="Go")
    post = Guard(kind="url_matches", target="", expected=r"/allergies(?:[?#]|$)")
    first = Step(action=Action(type="click", target="e1"), pre=[pre], post=[post])
    second = Step(action=Action(type="click", target="e1"), pre=[pre], post=[post])
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy(), Mode.WARM_GUARDED, _trace(first, second))

    performed = [e for e in outcome.events if e.action is not None and not e.model_call]
    assert [e.step_index for e in performed] == [0, 1]
    for event in performed:
        phases = sorted((r.phase, r.result) for r in event.guard_results)
        assert phases == [("post", True), ("pre", True)]
    assert outcome.replayed_steps == 2


def test_setup_navigation_event_has_no_guard_results_and_index_zero() -> None:
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy(), Mode.COLD)

    opening = next(e for e in outcome.events if e.message.startswith("Opening "))
    assert opening.step_index == 0 and opening.guard_results == []


def test_pre_guard_failure_is_attributed_to_the_failing_step() -> None:
    ok = Step(action=Action(type="click", target="e1"), pre=[], post=[])
    failing = Step(
        action=Action(type="click", target="e1"),
        pre=[Guard(kind="text_equals", target="e1", expected="Next")],
        post=[],
    )
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy([DONE]), Mode.WARM_GUARDED, _trace(ok, failing))

    failures = [e for e in outcome.events if e.message.startswith("Guard failed")]
    assert [e.step_index for e in failures] == [1]
    assert failures[0].guard_results[0].phase == "pre"
    assert failures[0].guard_results[0].result is False


def test_post_guard_failure_is_attributed_to_the_performed_step() -> None:
    step = Step(
        action=Action(type="click", target="e1"),
        pre=[],
        post=[Guard(kind="text_equals", target="e1", expected="Never shown")],
    )
    driver = FakeDriver(_snap(_el("e1", "button", "Go")))
    outcome = _run(driver, ScriptedPolicy([DONE]), Mode.WARM_GUARDED, _trace(step))

    failures = [e for e in outcome.events if e.message.startswith("Guard failed")]
    assert failures and all(e.step_index == 0 for e in failures)
    assert failures[0].guard_results[0].phase == "post"


def test_approval_reason_says_what_the_proposed_action_touches() -> None:
    step = Step(
        action=Action(type="click", target="e2"),
        pre=[Guard(kind="text_equals", target='button "Ghost"', expected="Save")],
        post=[],
        irreversible=True,
    )
    snap = _snap(_el("e2", "button", "Confirm"), _el(None, "dialog", "Confirm save"))
    requests: list[ApprovalRequest] = []

    def reject(request: ApprovalRequest) -> str:
        requests.append(request)
        return "reject"

    driver = FakeDriver(snap)
    _run(driver, ScriptedPolicy(), Mode.WARM_GUARDED, _trace(step), approval_handler=reject)
    assert requests
    reason = requests[0].reason
    assert reason.startswith("Cannot verify pre-conditions of an irreversible step — ")
    assert 'proposed: click "Confirm" (button e2) in dialog "Confirm save"' in reason

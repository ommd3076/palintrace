"""Runner state machine: COLD, REPLAY (guarded or unguarded), DEOPT, ABSTAIN, DONE, FAILED.

Warm runs replay a stored trace. Guarded replay checks pre-conditions before each step and
post-conditions after it; any violation hands control to the policy (DEOPT) with the remaining
trace as a hint. Irreversible actions proposed during DEOPT are only executed when their
semantic pre-conditions still hold; otherwise the run ABSTAINs and asks for approval.
"""
from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from deopt.driver import DriverError
from deopt.guards import evaluate_all, resolve
from deopt.interfaces import Driver, Policy
from deopt.policy import PolicyError
from deopt.recorder import build_step, is_irreversible
from deopt.schema import (
    LOCATOR_PATTERN,
    REF_PATTERN,
    Action,
    ApprovalRequest,
    Guard,
    GuardResult,
    Mode,
    PolicyDecision,
    RunEvent,
    RunnerState,
    Snapshot,
    Step,
    Trace,
)
from deopt.tasks import TaskSpec

ApprovalVerdict = Literal["approve", "reject", "takeover"]
ApprovalHandler = Callable[[ApprovalRequest], ApprovalVerdict]
EventSink = Callable[[RunEvent], None]


@dataclass
class RunOutcome:
    final_state: RunnerState
    events: list[RunEvent]
    recorded: Trace | None
    model_calls: int
    tokens: int
    replayed_steps: int
    deopt_at: int | None
    steps: int
    error: str | None
    seconds: float
    message: str = ""


class _Halt(Exception):
    """Ends the run in `state`. Raised from deep inside the state handlers."""

    def __init__(self, state: RunnerState, message: str, error: str | None = None) -> None:
        super().__init__(message)
        self.state = state
        self.message = message
        self.error = error


def _is_semantic(guard_target: str, kind: str) -> bool:
    return kind == "url_matches" or LOCATOR_PATTERN.match(guard_target) is not None


def _describe(action: Action) -> str:
    return f"{action.type} {action.target}"


def _proposal(action: Action, snap: Snapshot) -> str:
    """Say what a proposed action would touch, using the snapshot it was decided on."""
    element = resolve(snap, action.target)
    if element is None:
        return f"proposed: {_describe(action)}"
    label = f'"{element.name}"'
    if REF_PATTERN.match(action.target):
        label += f" ({element.role} {action.target})"
    text = f"proposed: {action.type} {label}"
    dialog = next((el for el in snap.elements if el.role == "dialog" and el.visible and el.name), None)
    if dialog is not None:
        text += f' in dialog "{dialog.name}"'
    return text


class Runner:
    def __init__(
        self,
        driver: Driver,
        policy: Policy,
        *,
        step_limit: int = 25,
        time_limit_s: float = 120.0,
        approval_handler: ApprovalHandler | None = None,
        on_event: EventSink | None = None,
        cancel: threading.Event | None = None,
        run_id: str | None = None,
    ) -> None:
        self._driver = driver
        self._policy = policy
        self.step_limit = step_limit
        self.time_limit_s = time_limit_s
        self._approval = approval_handler
        self._on_event = on_event
        self._cancel = cancel
        self._run_id_arg = run_id
        self._reset()

    def _reset(self) -> None:
        self.run_id = self._run_id_arg or uuid.uuid4().hex[:12]
        self._events: list[RunEvent] = []
        self._seq = 0
        self._state = RunnerState.COLD
        self._ops = 0
        self._actions = 0
        self._model_calls = 0
        self._tokens = 0
        self._replayed = 0
        self._deopt_at: int | None = None
        self._recorded: list[Step] = []
        self._t0 = time.monotonic()

    # ------------------------------------------------------------------ public

    def run(self, task: TaskSpec, mode: Mode, trace: Trace | None, app: str) -> RunOutcome:
        self._reset()
        final = RunnerState.FAILED
        error: str | None = None
        message = ""
        start_state = RunnerState.COLD if mode is Mode.COLD or trace is None else RunnerState.REPLAY
        try:
            self._transition(start_state, f"Opening {task.start_path}")
            self._driver.act(Action(type="navigate", target=task.start_path))
            if start_state is RunnerState.COLD:
                self._cold(task.goal)
            elif mode is Mode.WARM_UNGUARDED:
                self._replay_unguarded(trace.steps if trace is not None else [])
            else:
                self._replay_guarded(task.goal, trace.steps if trace is not None else [])
            final = RunnerState.DONE
            message = "Goal reached"
        except _Halt as halt:
            final = halt.state
            message = halt.message
            error = halt.error
        except DriverError as exc:
            final = RunnerState.FAILED
            message = str(exc)
            error = str(exc)
        except PolicyError as exc:
            final = RunnerState.FAILED
            message = str(exc)
            error = str(exc)
        except Exception as exc:  # noqa: BLE001 - any unexpected failure must end the run cleanly
            final = RunnerState.FAILED
            message = f"{type(exc).__name__}: {exc}"
            error = message

        self._transition(final, message)
        recorded = Trace(task_id=task.task_id, app=app, steps=list(self._recorded)) if self._recorded else None
        return RunOutcome(
            final_state=final,
            events=list(self._events),
            recorded=recorded,
            model_calls=self._model_calls,
            tokens=self._tokens,
            replayed_steps=self._replayed,
            deopt_at=self._deopt_at,
            steps=self._actions,
            error=error,
            seconds=time.monotonic() - self._t0,
            message=message,
        )

    # ------------------------------------------------------------------ events

    def _emit(
        self,
        *,
        message: str,
        action: Action | None = None,
        guard_results: list[GuardResult] | None = None,
        needs_approval: ApprovalRequest | None = None,
        model_call: bool = False,
        tokens: int = 0,
        latency_ms: float = 0.0,
        step_index: int | None = None,
    ) -> None:
        """Record one event. `step_index` is the 0-based index into the trace of the step the
        event concerns; by default it is the index of the next step to be performed."""
        self._seq += 1
        event = RunEvent(
            run_id=self.run_id,
            seq=self._seq,
            state=self._state,
            step_index=self._actions if step_index is None else step_index,
            action=action,
            guard_results=guard_results or [],
            deopt_at=self._deopt_at,
            tokens=tokens,
            latency_ms=latency_ms,
            model_call=model_call,
            needs_approval=needs_approval,
            message=message,
        )
        self._events.append(event)
        if self._on_event is not None:
            self._on_event(event)

    def _transition(self, state: RunnerState, message: str, *, needs_approval: ApprovalRequest | None = None) -> None:
        self._state = state
        self._emit(message=message, needs_approval=needs_approval)

    # ------------------------------------------------------------------ budgets

    def _check_stop(self) -> None:
        if self._cancel is not None and self._cancel.is_set():
            raise _Halt(RunnerState.FAILED, "aborted by user", error="aborted by user")
        if time.monotonic() - self._t0 > self.time_limit_s:
            text = f"time limit of {self.time_limit_s:g}s exceeded"
            raise _Halt(RunnerState.FAILED, text, error=text)

    def _spend(self) -> None:
        self._check_stop()
        if self._ops >= self.step_limit:
            text = f"step limit of {self.step_limit} reached"
            raise _Halt(RunnerState.FAILED, text, error=text)
        self._ops += 1

    # ------------------------------------------------------------------ primitives

    def _decide(self, goal: str, snap: Snapshot, hint: list[Step]) -> PolicyDecision:
        self._spend()
        decision = self._policy.next_action(goal, snap, hint)
        self._model_calls += 1
        self._tokens += decision.tokens
        if decision.done:
            text = "Model reports the goal is complete"
        elif decision.action is not None:
            text = f"Model proposes {_describe(decision.action)}"
        else:
            text = "Model returned no action"
        self._emit(
            message=text,
            action=decision.action,
            model_call=True,
            tokens=decision.tokens,
            latency_ms=decision.latency_ms,
        )
        return decision

    def _perform(
        self,
        action: Action,
        before: Snapshot,
        message: str,
        *,
        pre: list[GuardResult] | None = None,
        post_guards: list[Guard] | None = None,
    ) -> Snapshot:
        """Act, observe the result, record a guarded Step and emit one event."""
        self._spend()
        self._driver.act(action)
        after = self._driver.observe()
        self._actions += 1
        irreversible = is_irreversible(action, before)
        self._recorded.append(build_step(before, action, after, irreversible))
        post_results = evaluate_all(post_guards, after, "post") if post_guards else []
        self._emit(
            message=message,
            action=action,
            guard_results=(pre or []) + post_results,
            step_index=self._actions - 1,
        )
        return after

    # ------------------------------------------------------------------ handlers

    def _cold(self, goal: str) -> None:
        self._transition(RunnerState.COLD, "Model drives the task (no trace)")
        while True:
            self._check_stop()
            snap = self._driver.observe()
            decision = self._decide(goal, snap, [])
            if decision.done:
                return
            if decision.action is None:
                raise _Halt(RunnerState.FAILED, "Policy returned neither an action nor done")
            self._perform(decision.action, snap, f"Model · {_describe(decision.action)}")

    def _replay_unguarded(self, steps: list[Step]) -> None:
        self._transition(RunnerState.REPLAY, f"Replaying {len(steps)} steps without guards")
        total = len(steps)
        for index, step in enumerate(steps):
            self._check_stop()
            snap = self._driver.observe()
            self._perform(step.action, snap, f"Replaying step {index + 1}/{total} · {_describe(step.action)}")
            self._replayed += 1

    def _replay_guarded(self, goal: str, steps: list[Step]) -> None:
        self._transition(RunnerState.REPLAY, f"Replaying {len(steps)} recorded steps with guards")
        total = len(steps)
        for index, step in enumerate(steps):
            self._check_stop()
            snap = self._driver.observe()
            pre = evaluate_all(step.pre, snap, "pre")
            verdicts = [result.result for result in pre]
            if any(verdict is not True for verdict in verdicts):
                failed = [result for result in pre if result.result is not True]
                if step.irreversible and any(verdict is None for verdict in verdicts):
                    self._abstain(
                        goal,
                        reason="Cannot verify pre-conditions of an irreversible step",
                        pending=step.action,
                        index=index,
                        failed=failed,
                        remaining=steps[index + 1 :],
                        snap=snap,
                    )
                    return
                self._deopt_because(failed, goal, steps[index:], at=index, step_index=index)
                return

            message = f"Replaying step {index + 1}/{total} · {_describe(step.action)}"
            after = self._perform(step.action, snap, message, pre=pre, post_guards=step.post)
            post = evaluate_all(step.post, after, "post")
            if all(result.result is True for result in post):
                self._replayed += 1
                continue

            failed = [result for result in post if result.result is not True]
            if step.irreversible:
                proposal = self._decide(goal, after, [])
                if proposal.done:
                    return
                if proposal.action is None:
                    raise _Halt(RunnerState.FAILED, "Policy returned neither an action nor done")
                self._abstain(
                    goal,
                    reason="Irreversible step ran but its post-condition is unconfirmed",
                    pending=proposal.action,
                    index=index,
                    failed=failed,
                    remaining=steps[index + 1 :],
                    snap=after,
                )
                return
            self._deopt_because(failed, goal, steps[index + 1 :], at=index + 1, step_index=index)
            return

    def _deopt_because(
        self,
        failed: list[GuardResult],
        goal: str,
        remaining: list[Step],
        *,
        at: int,
        step_index: int,
    ) -> None:
        """Emit one event per failed guard for the trace step `step_index` they belong to."""
        for result in failed:
            guard = result.guard
            self._emit(
                message=(
                    f'Guard failed: {guard.kind} {guard.target} expected "{guard.expected}" '
                    f'observed "{result.observed}" → deopting'
                ),
                guard_results=[result],
                step_index=step_index,
            )
        self._enter_deopt(goal, remaining, at=at)

    def _enter_deopt(self, goal: str, remaining: list[Step], *, at: int) -> None:
        if self._deopt_at is None:
            self._deopt_at = at
        self._transition(RunnerState.DEOPT, f"Deopt at trace step {at + 1}: model takes over with the trace as hint")
        hint = list(remaining)
        while True:
            self._check_stop()
            snap = self._driver.observe()
            decision = self._decide(goal, snap, hint)
            if decision.done:
                return
            action = decision.action
            if action is None:
                raise _Halt(RunnerState.FAILED, "Policy returned neither an action nor done")
            if not is_irreversible(action, snap):
                self._perform(action, snap, f"Model · {_describe(action)}")
                continue

            index = next((i for i, step in enumerate(hint) if step.irreversible), None)
            if index is None:
                self._abstain(
                    goal,
                    reason="Unplanned irreversible action",
                    pending=action,
                    index=self._actions,
                    failed=[],
                    remaining=hint,
                    snap=snap,
                )
                return
            planned = hint[index]
            semantic = [g for g in planned.pre if _is_semantic(g.target, g.kind)]
            results = evaluate_all(semantic, snap, "pre")
            if any(result.result is not True for result in results):
                self._abstain(
                    goal,
                    reason="Model proposed an irreversible action whose pre-conditions do not match the recorded trace",
                    pending=action,
                    index=index,
                    failed=[r for r in results if r.result is not True],
                    remaining=hint,
                    snap=snap,
                )
                return
            hint = hint[:index] + hint[index + 1 :]
            self._perform(action, snap, f"Model · {_describe(action)} (matches recorded irreversible step)", pre=results)

    def _abstain(
        self,
        goal: str,
        *,
        reason: str,
        pending: Action,
        index: int,
        failed: list[GuardResult],
        remaining: list[Step],
        snap: Snapshot,
    ) -> None:
        detail = f"{reason} — {_proposal(pending, snap)}"
        request = ApprovalRequest(step_index=index, action=pending, reason=detail, failed_guards=failed)
        self._transition(RunnerState.ABSTAIN, reason, needs_approval=request)
        if self._approval is None:
            raise _Halt(RunnerState.ABSTAIN, reason)
        verdict = self._approval(request)
        if verdict != "approve":
            raise _Halt(RunnerState.ABSTAIN, f"{reason}. Reviewer chose {verdict}; run stopped.")

        fresh = self._driver.observe()
        if REF_PATTERN.match(pending.target) and resolve(fresh, pending.target) is None:
            raise _Halt(
                RunnerState.FAILED,
                f"Approved action target {pending.target} is no longer on the page",
                error=f"approved target {pending.target} missing",
            )
        self._perform(pending, fresh, f"Approved · {_describe(pending)}")
        self._enter_deopt(goal, remaining, at=index + 1)

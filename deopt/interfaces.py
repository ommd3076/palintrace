"""Structural interfaces (typing.Protocol) that the runner, drivers, policies and
verifiers implement. Concrete classes never import each other through these."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from deopt.schema import Action, Outcome, PolicyDecision, RunnerState, Snapshot, Step, Trace


@runtime_checkable
class Driver(Protocol):
    """Browser (or device) adapter. `observe` returns the compact snapshot the policy
    and guards read; `act` performs one action; `close` releases the session."""

    def observe(self) -> Snapshot: ...

    def act(self, action: Action) -> None: ...

    def close(self) -> None: ...


@runtime_checkable
class Policy(Protocol):
    """Chooses the next action. `hint` holds the remaining steps of a stored trace
    (empty for cold runs). A decision with done=True and action=None means the
    policy believes the goal is complete."""

    name: str

    def next_action(self, goal: str, snap: Snapshot, hint: list[Step]) -> PolicyDecision: ...


@runtime_checkable
class GuardCheck(Protocol):
    """Single guard evaluation. None means the guard cannot be verified: the runner
    ABSTAINs on irreversible steps and DEOPTs on reversible ones."""

    def check(self, snap: Snapshot) -> bool | None: ...


@runtime_checkable
class Verifier(Protocol):
    """Labels a finished run by inspecting the application's ground-truth state."""

    def label(self, task_id: str, db_path: str, final_state: RunnerState | None = None) -> Outcome: ...


@runtime_checkable
class TraceStoreProtocol(Protocol):
    def save(self, trace: Trace) -> Path: ...

    def load(self, task_id: str) -> Trace | None: ...

    def list(self) -> list[Trace]: ...

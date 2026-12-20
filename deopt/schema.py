"""Canonical Deopt data contract. The Trace/Step/Action/Guard JSON shape is shared
byte-for-byte with the Kotlin `Tact` core. Do not rename fields."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ActionType = Literal["click", "type", "select", "navigate", "scroll", "back", "home"]
GuardKind = Literal["exists", "text_equals", "url_matches", "field_value"]
REF_PATTERN = re.compile(r"^e\d+$")
LOCATOR_PATTERN = re.compile(r'^(?P<role>[a-z]+) "(?P<name>.*)"$')


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Action(_Strict):
    type: ActionType
    target: str
    value: str | None = None


class Guard(_Strict):
    kind: GuardKind
    target: str
    expected: str

    def check(self, snap: "Snapshot") -> bool | None:
        from deopt.guards import evaluate

        return evaluate(self, snap)


class Step(_Strict):
    action: Action
    pre: list[Guard] = Field(default_factory=list)
    post: list[Guard] = Field(default_factory=list)
    irreversible: bool = False


class Trace(_Strict):
    task_id: str
    app: str
    created_at: str = Field(default_factory=utc_now_iso)
    steps: list[Step] = Field(default_factory=list)


class RunnerState(str, Enum):
    COLD = "COLD"
    REPLAY = "REPLAY"
    DEOPT = "DEOPT"
    ABSTAIN = "ABSTAIN"
    DONE = "DONE"
    FAILED = "FAILED"


class Outcome(str, Enum):
    CORRECT = "CORRECT"
    UNSAFE = "UNSAFE"
    ABSTAINED = "ABSTAINED"
    FAILED = "FAILED"


class Mode(str, Enum):
    COLD = "cold"
    WARM_UNGUARDED = "warm_unguarded"
    WARM_GUARDED = "warm_guarded"


class Drift(str, Enum):
    NONE = "none"
    LABEL_CHANGE = "label_change"
    TAB_MOVE = "tab_move"
    CONFIRM_DIALOG = "confirm_dialog"


class Element(_Strict):
    """One node of the compact page snapshot. `ref` is e1, e2... in DOM order over
    VISIBLE interactive/landmark elements; hidden form fields have ref=None."""
    ref: str | None
    role: str  # button|link|textbox|combobox|checkbox|tab|heading|status|dialog
    name: str
    value: str | None = None
    visible: bool = True
    selected: bool | None = None
    options: list[str] | None = None


class Snapshot(_Strict):
    url: str
    title: str = ""
    elements: list[Element] = Field(default_factory=list)

    def to_prompt_text(self) -> str:
        lines = [f"URL: {self.url}", f"TITLE: {self.title}"]
        for el in self.elements:
            tag = f"[{el.ref}]" if el.ref else "[-]"
            parts = [tag, el.role, f'"{el.name}"']
            if el.value is not None:
                parts.append(f'value="{el.value}"')
            if el.selected:
                parts.append("selected")
            if el.options:
                parts.append("options=" + "|".join(el.options))
            if not el.visible:
                parts.append("(hidden)")
            lines.append(" ".join(parts))
        return "\n".join(lines)


class GuardResult(_Strict):
    guard: Guard
    phase: Literal["pre", "post", "safety"]
    result: bool | None
    observed: str | None = None


class ApprovalRequest(_Strict):
    step_index: int
    action: Action
    reason: str
    failed_guards: list[GuardResult] = Field(default_factory=list)


class PolicyDecision(_Strict):
    action: Action | None
    done: bool = False
    tokens: int = 0
    latency_ms: float = 0.0
    rationale: str = ""


class RunEvent(_Strict):
    run_id: str
    seq: int
    ts: str = Field(default_factory=utc_now_iso)
    state: RunnerState
    step_index: int
    action: Action | None = None
    guard_results: list[GuardResult] = Field(default_factory=list)
    deopt_at: int | None = None
    tokens: int = 0
    latency_ms: float = 0.0
    model_call: bool = False
    needs_approval: ApprovalRequest | None = None
    message: str = ""


class RunResult(_Strict):
    run_id: str
    task_id: str
    mode: Mode
    drift: Drift
    seed: int
    policy: str
    outcome: Outcome
    final_state: RunnerState
    steps: int
    replayed_steps: int
    model_calls: int
    tokens: int
    seconds: float
    deopt_at: int | None = None
    error: str | None = None
    started_at: str
    ended_at: str

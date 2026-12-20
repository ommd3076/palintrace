"""Action policies. MockPolicy is a deterministic, offline oracle that solves any benchmark
task from the snapshot alone. OpenAICompatPolicy calls any OpenAI-compatible chat endpoint
with the user's own key (BYOK)."""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from deopt.config import ByokConfig, load_config
from deopt.schema import Action, Element, PolicyDecision, Snapshot, Step
from deopt.tasks import TASK_LIST, PlanStep, TaskSpec


class PolicyError(RuntimeError):
    """The policy could not produce a usable decision."""


SYSTEM_PROMPT = """You operate a web browser to complete one goal in a clinical records web app.
Reply with exactly one JSON object and nothing else.

Action form:
  {"type": "click" | "type" | "select" | "navigate" | "scroll" | "back" | "home", "target": "...", "value": "text or null"}
Completion form:
  {"done": true}

Targets:
- "eN" (for example "e12") refers to the ref shown in square brackets in the PAGE list. Use only refs from the current PAGE.
- role "name" (for example link "Allergies" or textbox "Substance") names an element by its exact role and accessible name.
- For navigate, the target is a path such as /patients/1.
- For type, value is the text to enter. For select, value is the option label.

Irreversible buttons (Save, Update record, Confirm) must only be pressed when every field is already correct.
Report done only when the goal is complete, shown by a visible "Saved" status or by the requested read-only view.
"""

_FENCE_RE = re.compile(r"```(?:json)?", re.IGNORECASE)
_ACTION_KEYS = ("type", "target", "value")


def _task_for_goal(goal: str) -> TaskSpec:
    for task in TASK_LIST:
        if task.goal == goal:
            return task
    raise PolicyError(f"mock policy has no task for goal: {goal!r}")


def _element_ref(element: Element) -> str:
    if element.ref is None:
        raise PolicyError(f"element {element.role} {element.name!r} has no ref")
    return element.ref


def _visible(snap: Snapshot, role: str, name: str) -> Element | None:
    for element in snap.elements:
        if element.role == role and element.name == name and element.visible:
            return element
    return None


def _find(snap: Snapshot, role: str, name: str) -> Element | None:
    """Visible match first, otherwise a hidden field with the same role and name."""
    visible = _visible(snap, role, name)
    if visible is not None:
        return visible
    for element in snap.elements:
        if element.role == role and element.name == name:
            return element
    return None


def _first_unselected_tab(snap: Snapshot) -> Element | None:
    for element in snap.elements:
        if element.role == "tab" and element.visible and element.selected is not True:
            return element
    return None


def _click(ref: str) -> Action:
    return Action(type="click", target=ref)


def _navigate(path: str) -> Action:
    return Action(type="navigate", target=path)


_Outcome = tuple[bool, Action | None]


class MockPolicy:
    """Deterministic oracle. `seed` odd selects the search-box route for patient lookup, so the
    same task is reached by two different paths depending on the seed."""

    name = "mock"

    def __init__(self, seed: int = 0) -> None:
        self.seed = seed

    def next_action(self, goal: str, snap: Snapshot, hint: list[Step]) -> PolicyDecision:
        started = time.perf_counter()
        task = _task_for_goal(goal)
        action, done = self._decide(task, snap)
        latency_ms = (time.perf_counter() - started) * 1000.0
        return PolicyDecision(
            action=action,
            done=done,
            tokens=len(snap.to_prompt_text()) // 4 + 40,
            latency_ms=latency_ms,
            rationale="mock oracle",
        )

    def _decide(self, task: TaskSpec, snap: Snapshot) -> tuple[Action | None, bool]:
        path = urlsplit(snap.url).path
        if task.read_only:
            if path.endswith(f"/patients/{task.patient_id}") and _visible(snap, "heading", task.patient_name):
                return None, True
        elif _visible(snap, "status", "Saved"):
            return None, True

        if any(element.role == "dialog" and element.visible for element in snap.elements):
            confirm = _visible(snap, "button", "Confirm")
            if confirm is not None:
                return _click(_element_ref(confirm)), False

        for op in task.plan:
            satisfied, action = self._apply(op, snap, path)
            if satisfied:
                continue
            if action is not None:
                return action, False
            break
        return _navigate("/"), False

    def _apply(self, op: PlanStep, snap: Snapshot, path: str) -> _Outcome:
        kind = op["op"]
        if kind == "open_patient":
            return self._open_patient(str(op["name"]), snap)
        if kind == "open_link":
            return self._open_link(str(op["name"]), str(op["url_contains"]), snap, path)
        if kind == "fill":
            return self._fill(str(op["label"]), str(op["value"]), str(op["role"]), snap)
        if kind == "commit":
            return self._commit(snap)
        raise PolicyError(f"unknown plan op: {kind}")

    def _open_patient(self, name: str, snap: Snapshot) -> _Outcome:
        if _visible(snap, "heading", name):
            return True, None
        link = _visible(snap, "link", name)
        if link is not None:
            return False, _click(_element_ref(link))
        search = _find(snap, "textbox", "Search patients")
        if self.seed % 2 == 1 and search is not None:
            if search.visible:
                if (search.value or "") != name:
                    return False, Action(type="type", target=_element_ref(search), value=name)
                button = _visible(snap, "button", "Search")
                if button is not None:
                    return False, _click(_element_ref(button))
            else:
                tab = _first_unselected_tab(snap)
                if tab is not None:
                    return False, _click(_element_ref(tab))
        return False, None

    def _open_link(self, name: str, url_contains: str, snap: Snapshot, path: str) -> _Outcome:
        if url_contains in path:
            return True, None
        link = _visible(snap, "link", name)
        if link is not None:
            return False, _click(_element_ref(link))
        return False, None

    def _fill(self, label: str, value: str, role: str, snap: Snapshot) -> _Outcome:
        field = _find(snap, role, label)
        if field is None:
            return False, None
        if (field.value or "") == value:
            return True, None
        if field.visible:
            ref = _element_ref(field)
            if role == "combobox":
                return False, Action(type="select", target=ref, value=value)
            return False, Action(type="type", target=ref, value=value)
        tab = _first_unselected_tab(snap)
        if tab is not None:
            return False, _click(_element_ref(tab))
        return False, None

    def _commit(self, snap: Snapshot) -> _Outcome:
        for label in ("Save", "Update record"):
            button = _visible(snap, "button", label)
            if button is not None:
                return False, _click(_element_ref(button))
        return False, None


def parse_decision(text: str) -> tuple[Action | None, bool]:
    """Extract the first JSON object from model text. Accepts fenced blocks and surrounding prose."""
    cleaned = _FENCE_RE.sub("", text).strip()
    start = cleaned.find("{")
    if start < 0:
        raise PolicyError(f"no JSON object in model output: {text[:200]!r}")
    try:
        parsed, _ = json.JSONDecoder().raw_decode(cleaned[start:])
    except json.JSONDecodeError as exc:
        raise PolicyError(f"unparseable model output: {exc}") from exc
    if not isinstance(parsed, dict):
        raise PolicyError("model output is not a JSON object")
    if parsed.get("done") is True:
        return None, True
    try:
        action = Action.model_validate({key: parsed.get(key) for key in _ACTION_KEYS})
    except ValidationError as exc:
        raise PolicyError(f"model output is not a valid action: {exc.errors()[0]['msg']}") from exc
    return action, False


def _user_prompt(goal: str, snap: Snapshot, hint: list[Step]) -> str:
    hint_lines = [
        json.dumps(step.action.model_dump(mode="json"), separators=(",", ":")) for step in hint
    ]
    hint_text = "\n".join(hint_lines) if hint_lines else "(none)"
    return f"GOAL: {goal}\nRECORDED HINT (remaining steps, actions only):\n{hint_text}\nPAGE:\n{snap.to_prompt_text()}"


DEFAULT_TIMEOUT_S = 120.0


class OpenAICompatPolicy:
    """Calls `POST {base_url}/chat/completions` with the user's key. Temperature is always 0."""

    def __init__(
        self,
        config: ByokConfig,
        client: httpx.Client | None = None,
        timeout: float | None = None,
    ) -> None:
        self.config = config
        if timeout is None:
            timeout = float(os.environ.get("DEOPT_TIMEOUT", DEFAULT_TIMEOUT_S))
        self._client = client if client is not None else httpx.Client(timeout=timeout)

    @property
    def name(self) -> str:
        return f"{self.config.provider}:{self.config.model}"

    def _endpoint(self) -> str:
        if self.config.base_url is None or self.config.api_key is None:
            raise PolicyError("BYOK provider is not configured with a base URL and API key")
        return self.config.base_url.rstrip("/") + "/chat/completions"

    def _post(self, body: dict[str, Any]) -> tuple[dict[str, Any], float]:
        assert self.config.api_key is not None
        headers = {"Authorization": f"Bearer {self.config.api_key.get_secret_value()}"}
        started = time.perf_counter()
        try:
            response = self._client.post(self._endpoint(), headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise PolicyError(f"request failed: {exc}") from exc
        latency_ms = (time.perf_counter() - started) * 1000.0
        if response.status_code >= 400:
            raise PolicyError(f"HTTP {response.status_code}: {response.text[:200]}")
        try:
            data = response.json()
        except ValueError as exc:
            raise PolicyError("response is not JSON") from exc
        if not isinstance(data, dict):
            raise PolicyError("response is not a JSON object")
        return data, latency_ms

    def next_action(self, goal: str, snap: Snapshot, hint: list[Step]) -> PolicyDecision:
        body: dict[str, Any] = {
            "model": self.config.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(goal, snap, hint)},
            ],
        }
        data, latency_ms = self._post(body)
        try:
            content = str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise PolicyError("response has no message content") from exc
        action, done = parse_decision(content)
        tokens = _usage_tokens(data)
        if tokens is None:
            tokens = len(_user_prompt(goal, snap, hint)) // 4 + len(content) // 4
        return PolicyDecision(action=action, done=done, tokens=tokens, latency_ms=latency_ms)

    def test_connection(self) -> tuple[bool, float, str | None]:
        body: dict[str, Any] = {
            "model": self.config.model,
            "temperature": 0,
            "max_tokens": 1,
            "messages": [{"role": "user", "content": "ok"}],
        }
        try:
            data, latency_ms = self._post(body)
        except PolicyError as exc:
            return False, 0.0, str(exc)
        if not isinstance(data.get("choices"), list):
            return False, 0.0, "response has no choices"
        return True, latency_ms, None


def _usage_tokens(data: dict[str, Any]) -> int | None:
    usage = data.get("usage")
    if isinstance(usage, dict):
        total = usage.get("total_tokens")
        if isinstance(total, int):
            return total
    return None


def make_policy(name: str, seed: int = 0) -> MockPolicy | OpenAICompatPolicy:
    if name == "mock":
        return MockPolicy(seed=seed)
    if name == "byok":
        config = load_config()
        if config.provider == "mock":
            return MockPolicy(seed=seed)
        return OpenAICompatPolicy(config)
    raise ValueError(f"unknown policy: {name}")

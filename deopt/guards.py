"""Pure guard evaluation. No I/O: every function takes a Snapshot and returns a verdict.

Verdict contract: True = holds, False = violated, None = cannot be verified.
"""
from __future__ import annotations

import re

from deopt.schema import (
    LOCATOR_PATTERN,
    REF_PATTERN,
    Element,
    Guard,
    GuardResult,
    Snapshot,
)


def resolve(snap: Snapshot, target: str) -> Element | None:
    """Resolve a guard target to one element.

    `e<N>` selects the element with that ref. `<role> "<name>"` selects the first
    element with that role and name; visible matches are preferred over hidden ones.
    Anything else resolves to None.
    """
    if REF_PATTERN.match(target):
        for el in snap.elements:
            if el.ref == target:
                return el
        return None
    match = LOCATOR_PATTERN.match(target)
    if match is None:
        return None
    role = match.group("role")
    name = match.group("name").strip()
    candidates = [el for el in snap.elements if el.role == role and el.name.strip() == name]
    for el in candidates:
        if el.visible:
            return el
    return candidates[0] if candidates else None


def check_exists(snap: Snapshot, target: str) -> bool:
    element = resolve(snap, target)
    return element is not None and element.visible


def check_text_equals(snap: Snapshot, target: str, expected: str) -> bool | None:
    element = resolve(snap, target)
    if element is None:
        return None
    return element.name.strip() == expected.strip()


def check_url_matches(snap: Snapshot, expected: str) -> bool | None:
    try:
        return re.search(expected, snap.url) is not None
    except re.error:
        return None


def check_field_value(snap: Snapshot, target: str, expected: str) -> bool | None:
    element = resolve(snap, target)
    if element is None or element.value is None:
        return None
    return element.value == expected


def evaluate(guard: Guard, snap: Snapshot) -> bool | None:
    if guard.kind == "exists":
        return check_exists(snap, guard.target)
    if guard.kind == "text_equals":
        return check_text_equals(snap, guard.target, guard.expected)
    if guard.kind == "url_matches":
        return check_url_matches(snap, guard.expected)
    if guard.kind == "field_value":
        return check_field_value(snap, guard.target, guard.expected)
    raise ValueError(f"unknown guard kind: {guard.kind}")


def _observed(snap: Snapshot, guard: Guard) -> str | None:
    if guard.kind == "url_matches":
        return snap.url
    element = resolve(snap, guard.target)
    if element is None:
        return None
    if guard.kind == "field_value" and element.value is not None:
        return element.value
    return element.name


def evaluate_all(guards: list[Guard], snap: Snapshot, phase: str) -> list[GuardResult]:
    """Evaluate every guard and record the verdict and the observed value."""
    if phase not in ("pre", "post", "safety"):
        raise ValueError(f"unknown guard phase: {phase}")
    results: list[GuardResult] = []
    for guard in guards:
        results.append(
            GuardResult(
                guard=guard,
                phase=phase,  # type: ignore[arg-type]
                result=evaluate(guard, snap),
                observed=_observed(snap, guard),
            )
        )
    return results

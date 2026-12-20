"""Builds guarded Steps from an executed action and the snapshots before and after it."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from deopt.guards import resolve
from deopt.schema import Action, Element, Guard, Snapshot, Step

IRREVERSIBLE_RE = re.compile(r"\b(save|submit|delete|discontinue|confirm|update record|send|remove|pay)\b", re.I)
FIELD_ROLES = ("textbox", "combobox")


def is_irreversible(action: Action, snap: Snapshot) -> bool:
    """A click on a button whose accessible name matches the irreversible vocabulary."""
    if action.type != "click":
        return False
    element = resolve(snap, action.target)
    return element is not None and element.role == "button" and IRREVERSIBLE_RE.search(element.name) is not None


def path_pattern(url: str) -> str:
    """A regex that matches the URL's path, optionally followed by a query or fragment."""
    path = urlsplit(url).path or "/"
    return re.escape(path) + r"(?:[?#]|$)"


def normalize_navigate_target(target: str) -> str:
    """Strip the origin from a navigate target, keeping path and query."""
    parts = urlsplit(target)
    path = parts.path or "/"
    return f"{path}?{parts.query}" if parts.query else path


def _semantic(element: Element) -> str:
    return f'{element.role} "{element.name}"'


def build_step(before: Snapshot, action: Action, after: Snapshot, irreversible: bool) -> Step:
    if action.type == "navigate":
        target = normalize_navigate_target(action.target)
        return Step(
            action=Action(type="navigate", target=target, value=action.value),
            pre=[],
            post=[Guard(kind="url_matches", target="", expected=path_pattern(after.url))],
            irreversible=irreversible,
        )

    pre: list[Guard] = []
    post: list[Guard] = []
    element = resolve(before, action.target) if action.type in ("click", "type", "select") else None
    pre.append(Guard(kind="url_matches", target="", expected=path_pattern(before.url)))
    if action.type in ("click", "type", "select"):
        pre.append(Guard(kind="exists", target=action.target, expected=""))
        if element is not None:
            pre.append(Guard(kind="text_equals", target=action.target, expected=element.name))

    if irreversible:
        heading = next((el for el in before.elements if el.role == "heading" and el.visible), None)
        if heading is not None:
            pre.append(Guard(kind="exists", target=f'heading "{heading.name}"', expected=""))
        for field in before.elements:
            if field.role in FIELD_ROLES and field.value:
                pre.append(Guard(kind="field_value", target=_semantic(field), expected=field.value))

    post.append(Guard(kind="url_matches", target="", expected=path_pattern(after.url)))
    if action.type in ("type", "select"):
        field_target = _semantic(element) if element is not None else action.target
        post.append(Guard(kind="field_value", target=field_target, expected=action.value or ""))
    if irreversible and any(el.role == "status" and el.name == "Saved" and el.visible for el in after.elements):
        post.append(Guard(kind="exists", target='status "Saved"', expected=""))

    return Step(action=action, pre=pre, post=post, irreversible=irreversible)

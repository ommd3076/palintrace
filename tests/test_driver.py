"""Driver tests against the live mock app."""
from __future__ import annotations

from pathlib import Path

import pytest

from deopt.driver import BrowserSession, PermissionDenied
from deopt.mock_app.server import start_in_thread
from deopt.mock_app.workspace import WorkspaceRegistry
from deopt.schema import Action, Drift


def _serve(tmp_path: Path, drift: Drift) -> tuple[str, str, object]:
    registry = WorkspaceRegistry(tmp_path / "ws")
    workspace = registry.create(drift=drift, seed=0)
    base_url, stop = start_in_thread(registry)
    return base_url, workspace.ws_id, stop


@pytest.mark.e2e
def test_observe_returns_allergy_field_with_ref(tmp_path: Path, browser_session: BrowserSession) -> None:
    base_url, ws_id, stop = _serve(tmp_path, Drift.NONE)
    driver = browser_session.new_driver(base_url, cookies={"deopt_ws": ws_id})
    try:
        driver.act(Action(type="navigate", target="/patients/1/allergies"))
        snap = driver.observe()
        substance = [e for e in snap.elements if e.role == "textbox" and e.name == "Substance"]
        assert len(substance) == 1
        assert substance[0].ref is not None and substance[0].ref.startswith("e")
        assert substance[0].visible is True
    finally:
        driver.close()
        stop()


@pytest.mark.e2e
def test_tab_move_hides_substance_field_without_ref(tmp_path: Path, browser_session: BrowserSession) -> None:
    base_url, ws_id, stop = _serve(tmp_path, Drift.TAB_MOVE)
    driver = browser_session.new_driver(base_url, cookies={"deopt_ws": ws_id})
    try:
        driver.act(Action(type="navigate", target="/patients/1/allergies"))
        snap = driver.observe()
        substance = [e for e in snap.elements if e.role == "textbox" and e.name == "Substance"]
        assert len(substance) == 1
        assert substance[0].visible is False
        assert substance[0].ref is None
        assert any(e.role == "tab" and e.selected is True for e in snap.elements)
    finally:
        driver.close()
        stop()


@pytest.mark.e2e
def test_navigation_outside_allowed_origins_is_denied(tmp_path: Path, browser_session: BrowserSession) -> None:
    base_url, ws_id, stop = _serve(tmp_path, Drift.NONE)
    driver = browser_session.new_driver(base_url, cookies={"deopt_ws": ws_id})
    try:
        with pytest.raises(PermissionDenied):
            driver.act(Action(type="navigate", target="https://example.invalid/elsewhere"))
    finally:
        driver.close()
        stop()

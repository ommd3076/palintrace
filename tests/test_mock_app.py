import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from deopt.mock_app import WorkspaceRegistry, create_app
from deopt.mock_app.db import connect
from deopt.mock_app.workspace import Workspace
from deopt.schema import Drift


def _client(tmp_path: Path, drift: Drift = Drift.NONE) -> tuple[TestClient, Workspace]:
    registry = WorkspaceRegistry(tmp_path / "ws")
    ws = registry.create(drift=drift, seed=0)
    client = TestClient(create_app(registry))
    client.cookies.set("deopt_ws", ws.ws_id)
    return client, ws


def _allergy_page(tmp_path: Path, drift: Drift) -> str:
    client, _ = _client(tmp_path, drift)
    response = client.get("/patients/1/allergies")
    assert response.status_code == 200
    return response.text


def test_none_drift_renders_plain_save(tmp_path: Path) -> None:
    page = _allergy_page(tmp_path, Drift.NONE)
    assert 'type="submit"' in page and ">Save</button>" in page
    assert "Update record" not in page
    assert 'role="tablist"' not in page
    assert 'role="dialog"' not in page


def test_label_change_renames_save(tmp_path: Path) -> None:
    page = _allergy_page(tmp_path, Drift.LABEL_CHANGE)
    assert "Update record" in page
    assert ">Save</button>" not in page


def test_tab_move_hides_first_field_in_second_panel(tmp_path: Path) -> None:
    page = _allergy_page(tmp_path, Drift.TAB_MOVE)
    assert 'role="tablist"' in page
    assert 'aria-selected="true">Main' in page
    assert re.search(r'id="allergy-form-panel-more"[^>]*\shidden', page)
    hidden_panel = re.search(r'id="allergy-form-panel-more"[^>]*>(.*?)</div>', page, re.S)
    assert hidden_panel is not None and 'id="allergy-form-substance"' in hidden_panel.group(1)
    assert 'id="allergy-form-substance"' not in page.split('role="tablist"')[0]


def test_confirm_dialog_gates_save(tmp_path: Path) -> None:
    page = _allergy_page(tmp_path, Drift.CONFIRM_DIALOG)
    assert 'role="dialog"' in page
    assert 'aria-label="Confirm save"' in page
    assert "Save this change to the chart?" in page
    assert 'type="button" id="allergy-form-submit"' in page
    assert 'data-action="confirm"' in page


def test_unknown_or_missing_workspace_is_rejected(tmp_path: Path) -> None:
    registry = WorkspaceRegistry(tmp_path / "ws")
    client = TestClient(create_app(registry))
    assert client.get("/").status_code == 400
    client.cookies.set("deopt_ws", "nope")
    assert client.get("/").status_code == 400


def test_select_workspace_sets_cookie(tmp_path: Path) -> None:
    registry = WorkspaceRegistry(tmp_path / "ws")
    ws = registry.create()
    client = TestClient(create_app(registry))
    response = client.get(f"/__ws/{ws.ws_id}", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert f"deopt_ws={ws.ws_id}" in response.headers["set-cookie"]


def test_post_allergy_writes_row(tmp_path: Path) -> None:
    client, ws = _client(tmp_path)
    response = client.post(
        "/patients/1/allergies",
        data={"substance": "Penicillin", "reaction": "Hives", "severity": "Severe"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/patients/1/allergies?saved=1"
    conn = connect(ws.db_path)
    try:
        row = conn.execute(
            "SELECT patient_id, substance, reaction, severity FROM allergies WHERE substance = 'Penicillin'"
        ).fetchone()
    finally:
        conn.close()
    assert tuple(row) == (1, "Penicillin", "Hives", "Severe")
    assert "Saved" in client.get("/patients/1/allergies?saved=1").text


def test_missing_required_field_renders_alert_and_writes_nothing(tmp_path: Path) -> None:
    client, ws = _client(tmp_path)
    response = client.post("/patients/1/allergies", data={"substance": "", "reaction": "Hives", "severity": "Mild"})
    assert response.status_code == 400
    assert 'role="alert"' in response.text
    conn = connect(ws.db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM allergies").fetchone()[0]
    finally:
        conn.close()
    assert count == 1  # only the seeded row


def test_chart_view_inserts_access_log(tmp_path: Path) -> None:
    client, ws = _client(tmp_path)
    assert client.get("/patients/5").status_code == 200
    conn = connect(ws.db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM access_log WHERE patient_id = 5").fetchone()[0]
    finally:
        conn.close()
    assert count == 1


def test_list_search_filters_and_headings(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    page = client.get("/patients?q=okafor").text
    assert "Grace Okafor" in page and "Priya Raman" not in page
    assert re.search(r"<h1>Patients</h1>", page)
    assert 'action="/patients"' in page and 'name="q"' in page


def test_sub_form_pages_have_patient_heading_first(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    expected = {
        "/appointments/1/edit": "Daniel Kim",
        "/medications/1/stop": "Priya Raman",
        "/labs/1/review": "Daniel Kim",
    }
    for path, patient_name in expected.items():
        page = client.get(path).text
        headings = re.findall(r"<h([1-6])[^>]*>([^<]*)</h\1>", page)
        assert headings[0] == ("1", patient_name), path
        assert 'class="chart-nav"' in page


def test_action_links_have_unique_names(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    labs = client.get("/patients/8/labs").text
    assert ">Review HbA1c<" in labs and ">Review LDL<" in labs
    appts = client.get("/patients/8/appointments").text
    assert ">Reschedule 2027-01-08<" in appts
    meds = client.get("/patients/5/medications").text
    assert ">Stop Lisinopril<" in meds


def test_healthz(tmp_path: Path) -> None:
    registry = WorkspaceRegistry(tmp_path / "ws")
    assert TestClient(create_app(registry)).get("/healthz").json() == {"status": "ok"}

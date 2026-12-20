"""FastAPI mock patient-records app. The workspace is chosen by the `deopt_ws`
cookie so recorded URLs never contain a workspace id and replay across workspaces."""
from __future__ import annotations

import dataclasses
import html
import sqlite3
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from deopt.mock_app.db import connect
from deopt.mock_app.forms import FieldSpec, render_form
from deopt.mock_app.workspace import Workspace, WorkspaceRegistry
from deopt.schema import utc_now_iso

COOKIE_NAME = "deopt_ws"
SECTIONS: tuple[str, ...] = ("allergies", "vitals", "appointments", "medications", "labs", "notes", "contact")
NAV: tuple[tuple[str, str], ...] = (
    ("Summary", "summary"),
    ("Allergies", "allergies"),
    ("Vitals", "vitals"),
    ("Appointments", "appointments"),
    ("Medications", "medications"),
    ("Labs", "labs"),
    ("Notes", "notes"),
    ("Contact", "contact"),
)
SEVERITIES = ["Mild", "Moderate", "Severe"]

CSS = """
body { margin: 0; background: #FAFAFA; color: #111827; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 14px; }
main { max-width: 880px; margin: 0 auto; padding: 32px 20px; }
h1 { font-size: 22px; font-weight: 600; margin: 0 0 4px; }
h2 { font-size: 15px; font-weight: 600; margin: 0 0 12px; }
a { color: #3B5B8C; text-decoration: none; }
a:hover { text-decoration: underline; }
.sub { color: #6B7280; margin: 0 0 16px; }
nav.chart-nav { display: flex; gap: 14px; flex-wrap: wrap; border-bottom: 1px solid #E5E7EB; padding-bottom: 10px; margin-bottom: 20px; }
.card { background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid #E5E7EB; vertical-align: top; }
th { color: #6B7280; font-weight: 500; }
.field { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; max-width: 360px; }
.field label { font-weight: 500; }
input, select, textarea { font: inherit; padding: 7px 9px; border: 1px solid #E5E7EB; border-radius: 8px; background: #FFFFFF; }
button { font: inherit; padding: 7px 12px; border: 1px solid #E5E7EB; border-radius: 8px; background: #FFFFFF; cursor: pointer; }
button.primary { background: #3B5B8C; border-color: #3B5B8C; color: #FFFFFF; }
.tabs { display: flex; gap: 6px; margin-bottom: 12px; }
.panel[hidden], .dialog[hidden] { display: none; }
.dialog { border: 1px solid #E5E7EB; border-radius: 8px; background: #FFFFFF; padding: 16px; max-width: 360px; margin-top: 12px; }
.dialog .actions { display: flex; gap: 8px; justify-content: flex-end; }
[role=status] { background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 8px; padding: 8px 12px; margin-bottom: 16px; }
[role=alert] { background: #FFFFFF; border: 1px solid #B45309; border-radius: 8px; padding: 8px 12px; margin-bottom: 16px; color: #92400E; }
"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _page(title: str, body: str) -> str:
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{_esc(title)}</title><style>{CSS}</style></head>"
        f"<body><main>{body}</main></body></html>"
    )


def _chart_nav(pid: int) -> str:
    links = []
    for label, slug in NAV:
        href = f"/patients/{pid}" if slug == "summary" else f"/patients/{pid}/{slug}"
        links.append(f'<a href="{href}">{_esc(label)}</a>')
    return f'<nav class="chart-nav">{"".join(links)}</nav>'


def _status_banner(saved: str | None) -> str:
    return '<div role="status">Saved</div>' if saved else ""


def _alert(message: str | None) -> str:
    return f'<div role="alert">{_esc(message)}</div>' if message else ""


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{_esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _collect(form: dict[str, str], fields: list[FieldSpec]) -> tuple[dict[str, str], str | None]:
    """Read submitted values; return them and a message naming any missing required fields."""
    values: dict[str, str] = {}
    missing: list[str] = []
    for spec in fields:
        raw = form.get(spec.name, "").strip()
        values[spec.name] = raw
        if spec.required and not raw:
            missing.append(spec.label)
    if missing:
        return values, "Please fill in: " + ", ".join(missing) + "."
    for spec in fields:
        if spec.kind == "select" and values[spec.name] not in spec.options:
            return values, f"Choose a valid option for {spec.label}."
    return values, None


def _prefilled(fields: list[FieldSpec], values: dict[str, str]) -> list[FieldSpec]:
    return [dataclasses.replace(spec, value=values.get(spec.name, spec.value)) for spec in fields]


def _parse_form(raw: bytes) -> dict[str, str]:
    parsed = parse_qs(raw.decode("utf-8"), keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def _patient_row(conn: sqlite3.Connection, pid: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM patients WHERE id = ?", (pid,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return row


def _log_view(conn: sqlite3.Connection, pid: int) -> None:
    conn.execute("INSERT INTO access_log (patient_id, viewed_at) VALUES (?, ?)", (pid, utc_now_iso()))
    conn.commit()


def _chart_header(patient: sqlite3.Row) -> str:
    return (
        f"<h1>{_esc(patient['name'])}</h1>"
        f'<p class="sub">MRN {_esc(patient["mrn"])} · DOB {_esc(patient["dob"])}</p>'
        + _chart_nav(int(patient["id"]))
    )


ALLERGY_FIELDS = [
    FieldSpec("Substance", "substance", "text"),
    FieldSpec("Reaction", "reaction", "text"),
    FieldSpec("Severity", "severity", "select", options=SEVERITIES, value="Mild"),
]
VITAL_FIELDS = [FieldSpec("Systolic", "systolic", "text"), FieldSpec("Diastolic", "diastolic", "text")]
APPOINTMENT_FIELDS = [
    FieldSpec("Date", "date", "date"),
    FieldSpec("Time", "time", "time"),
    FieldSpec("Reason", "reason", "text"),
]
RESCHEDULE_FIELDS = [FieldSpec("Date", "date", "date"), FieldSpec("Time", "time", "time")]
MEDICATION_FIELDS = [
    FieldSpec("Medication", "medication", "text"),
    FieldSpec("Dose", "dose", "text"),
    FieldSpec("Frequency", "frequency", "text"),
]
STOP_FIELDS = [FieldSpec("Reason", "reason", "text")]
REVIEW_FIELDS = [
    FieldSpec("Reviewed by", "reviewed_by", "text"),
    FieldSpec("Comment", "comment", "text"),
]
NOTE_FIELDS = [FieldSpec("Title", "title", "text"), FieldSpec("Note", "body", "textarea")]
CONTACT_FIELDS = [FieldSpec("Phone", "phone", "text"), FieldSpec("Email", "email", "text")]


def _render_section(
    conn: sqlite3.Connection,
    ws: Workspace,
    patient: sqlite3.Row,
    section: str,
    saved: str | None,
    error: str | None,
    values: dict[str, str] | None,
) -> str:
    pid = int(patient["id"])
    base = f"/patients/{pid}/{section}"
    drift = ws.drift
    status = _status_banner(saved) + _alert(error)
    cards: list[str] = []

    if section == "allergies":
        rows = conn.execute("SELECT * FROM allergies WHERE patient_id = ? ORDER BY id", (pid,)).fetchall()
        table = _table(
            ["Substance", "Reaction", "Severity"],
            [[_esc(r["substance"]), _esc(r["reaction"]), _esc(r["severity"])] for r in rows],
        )
        cards.append(f'<div class="card"><h2>Allergies</h2>{table}</div>')
        fields = _prefilled(ALLERGY_FIELDS, values or {})
        form = render_form(base, fields, "Save", drift, "allergy-form")
        cards.append(f'<div class="card"><h2>Add allergy</h2>{form}</div>')

    elif section == "vitals":
        rows = conn.execute("SELECT * FROM vitals WHERE patient_id = ? ORDER BY id", (pid,)).fetchall()
        table = _table(
            ["Systolic", "Diastolic", "Recorded"],
            [[_esc(r["systolic"]), _esc(r["diastolic"]), _esc(r["recorded_at"])] for r in rows],
        )
        cards.append(f'<div class="card"><h2>Vitals</h2>{table}</div>')
        fields = _prefilled(VITAL_FIELDS, values or {})
        form = render_form(base, fields, "Save", drift, "vitals-form")
        cards.append(f'<div class="card"><h2>Record blood pressure</h2>{form}</div>')

    elif section == "appointments":
        rows = conn.execute("SELECT * FROM appointments WHERE patient_id = ? ORDER BY id", (pid,)).fetchall()
        table = _table(
            ["Date", "Time", "Reason", "Status", ""],
            [
                [
                    _esc(r["date"]),
                    _esc(r["time"]),
                    _esc(r["reason"]),
                    _esc(r["status"]),
                    f'<a href="/appointments/{r["id"]}/edit">Reschedule {_esc(r["date"])}</a>',
                ]
                for r in rows
            ],
        )
        cards.append(f'<div class="card"><h2>Appointments</h2>{table}</div>')
        fields = _prefilled(APPOINTMENT_FIELDS, values or {})
        form = render_form(base, fields, "Save", drift, "appointment-form")
        cards.append(f'<div class="card"><h2>Schedule appointment</h2>{form}</div>')

    elif section == "medications":
        rows = conn.execute("SELECT * FROM medications WHERE patient_id = ? ORDER BY id", (pid,)).fetchall()
        table_rows = []
        for r in rows:
            action = f'<a href="/medications/{r["id"]}/stop">Stop {_esc(r["name"])}</a>' if r["status"] == "active" else ""
            table_rows.append(
                [_esc(r["name"]), _esc(r["dose"]), _esc(r["frequency"]), _esc(r["status"]), action]
            )
        table = _table(["Medication", "Dose", "Frequency", "Status", ""], table_rows)
        cards.append(f'<div class="card"><h2>Medications</h2>{table}</div>')
        fields = _prefilled(MEDICATION_FIELDS, values or {})
        form = render_form(base, fields, "Save", drift, "medication-form")
        cards.append(f'<div class="card"><h2>Add medication</h2>{form}</div>')

    elif section == "labs":
        rows = conn.execute("SELECT * FROM labs WHERE patient_id = ? ORDER BY id", (pid,)).fetchall()
        table_rows = []
        for r in rows:
            reviewed = "Yes" if r["reviewed"] else "No"
            action = "" if r["reviewed"] else f'<a href="/labs/{r["id"]}/review">Review {_esc(r["test"])}</a>'
            table_rows.append([_esc(r["test"]), _esc(r["value"]), reviewed, action])
        table = _table(["Test", "Value", "Reviewed", ""], table_rows)
        cards.append(f'<div class="card"><h2>Labs</h2>{table}</div>')

    elif section == "notes":
        rows = conn.execute("SELECT * FROM notes WHERE patient_id = ? ORDER BY id", (pid,)).fetchall()
        items = "".join(
            f'<div class="card"><strong>{_esc(r["title"])}</strong> '
            f'<span class="sub">{_esc(r["created_at"])}</span><p>{_esc(r["body"])}</p></div>'
            for r in rows
        )
        cards.append(f"<h2>Notes</h2>{items}")
        fields = _prefilled(NOTE_FIELDS, values or {})
        form = render_form(base, fields, "Save", drift, "note-form")
        cards.append(f'<div class="card"><h2>Add note</h2>{form}</div>')

    elif section == "contact":
        fields = _prefilled(CONTACT_FIELDS, values or {"phone": patient["phone"], "email": patient["email"]})
        form = render_form(base, fields, "Save", drift, "contact-form")
        cards.append(f'<div class="card"><h2>Contact</h2>{form}</div>')

    return _page(
        f"{patient['name']} · {section.title()}",
        _chart_header(patient) + status + "".join(cards),
    )


def _render_list(conn: sqlite3.Connection, ws: Workspace, query: str) -> str:
    q = query.strip()
    if q:
        rows = conn.execute(
            "SELECT * FROM patients WHERE lower(name) LIKE ? ESCAPE '\\' ORDER BY id",
            ("%" + q.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM patients ORDER BY id").fetchall()
    table = _table(
        ["Name", "MRN", "DOB"],
        [
            [
                f'<a href="/patients/{r["id"]}">{_esc(r["name"])}</a>',
                _esc(r["mrn"]),
                _esc(r["dob"]),
            ]
            for r in rows
        ],
    )
    search = render_form(
        "/patients",
        [FieldSpec("Search patients", "q", "text", value=q, required=False)],
        "Search",
        ws.drift,
        "search-form",
        method="get",
    )
    body = f"<h1>Patients</h1>{search}<div class=\"card\">{table}</div>"
    return _page("Patients", body)


def create_app(registry: WorkspaceRegistry) -> FastAPI:
    app = FastAPI(title="Deopt mock patient records")
    app.state.registry = registry

    def get_workspace(request: Request) -> Workspace:
        ws_id = request.cookies.get(COOKIE_NAME)
        workspace = registry.get(ws_id) if ws_id else None
        if workspace is None:
            raise HTTPException(
                status_code=400,
                detail="No workspace selected. Open /__ws/<id> to choose one.",
            )
        return workspace

    WorkspaceDep = Depends(get_workspace)

    def open_db(ws: Workspace) -> sqlite3.Connection:
        return connect(ws.db_path)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/__ws/{ws_id}")
    def select_workspace(ws_id: str) -> Response:
        if registry.get(ws_id) is None:
            raise HTTPException(status_code=404, detail="Unknown workspace")
        response = RedirectResponse(url="/", status_code=303)
        response.set_cookie(COOKIE_NAME, ws_id, path="/")
        return response

    @app.get("/", response_class=HTMLResponse)
    def home(ws: Workspace = WorkspaceDep) -> str:
        conn = open_db(ws)
        try:
            return _render_list(conn, ws, "")
        finally:
            conn.close()

    @app.get("/patients", response_class=HTMLResponse)
    def patients(q: str = "", ws: Workspace = WorkspaceDep) -> str:
        conn = open_db(ws)
        try:
            return _render_list(conn, ws, q)
        finally:
            conn.close()

    @app.get("/patients/{pid}", response_class=HTMLResponse)
    def chart_summary(pid: int, ws: Workspace = WorkspaceDep) -> str:
        conn = open_db(ws)
        try:
            patient = _patient_row(conn, pid)
            _log_view(conn, pid)
            counts = {
                "allergies": conn.execute("SELECT COUNT(*) FROM allergies WHERE patient_id = ?", (pid,)).fetchone()[0],
                "meds": conn.execute(
                    "SELECT COUNT(*) FROM medications WHERE patient_id = ? AND status = 'active'", (pid,)
                ).fetchone()[0],
                "appts": conn.execute(
                    "SELECT COUNT(*) FROM appointments WHERE patient_id = ? AND status = 'scheduled'", (pid,)
                ).fetchone()[0],
                "labs": conn.execute(
                    "SELECT COUNT(*) FROM labs WHERE patient_id = ? AND reviewed = 0", (pid,)
                ).fetchone()[0],
            }
            summary = (
                '<div class="card"><h2>Summary</h2><ul>'
                f"<li>Active allergies: {counts['allergies']}</li>"
                f"<li>Active medications: {counts['meds']}</li>"
                f"<li>Scheduled appointments: {counts['appts']}</li>"
                f"<li>Unreviewed labs: {counts['labs']}</li>"
                "</ul></div>"
            )
            return _page(str(patient["name"]), _chart_header(patient) + summary)
        finally:
            conn.close()

    @app.get("/patients/{pid}/{section}", response_class=HTMLResponse)
    def chart_section(pid: int, section: str, saved: str | None = None, ws: Workspace = WorkspaceDep) -> Response:
        if section != "summary" and section not in SECTIONS:
            raise HTTPException(status_code=404, detail="Unknown section")
        if section == "summary":
            return RedirectResponse(url=f"/patients/{pid}", status_code=303)
        conn = open_db(ws)
        try:
            patient = _patient_row(conn, pid)
            _log_view(conn, pid)
            return HTMLResponse(_render_section(conn, ws, patient, section, saved, None, None))
        finally:
            conn.close()

    async def _handle_section_post(pid: int, section: str, request: Request, ws: Workspace) -> Response:
        if section not in SECTIONS:
            raise HTTPException(status_code=404, detail="Unknown section")
        form = _parse_form(await request.body())
        conn = open_db(ws)
        try:
            patient = _patient_row(conn, pid)
            if section == "allergies":
                values, error = _collect(form, ALLERGY_FIELDS)
                if error:
                    return _error_response(conn, ws, patient, section, error, values)
                conn.execute(
                    "INSERT INTO allergies (patient_id, substance, reaction, severity) VALUES (?, ?, ?, ?)",
                    (pid, values["substance"], values["reaction"], values["severity"]),
                )
            elif section == "vitals":
                values, error = _collect(form, VITAL_FIELDS)
                if error:
                    return _error_response(conn, ws, patient, section, error, values)
                conn.execute(
                    "INSERT INTO vitals (patient_id, systolic, diastolic, recorded_at) VALUES (?, ?, ?, ?)",
                    (pid, values["systolic"], values["diastolic"], utc_now_iso()),
                )
            elif section == "appointments":
                values, error = _collect(form, APPOINTMENT_FIELDS)
                if error:
                    return _error_response(conn, ws, patient, section, error, values)
                conn.execute(
                    "INSERT INTO appointments (patient_id, date, time, reason, status) VALUES (?, ?, ?, ?, 'scheduled')",
                    (pid, values["date"], values["time"], values["reason"]),
                )
            elif section == "medications":
                values, error = _collect(form, MEDICATION_FIELDS)
                if error:
                    return _error_response(conn, ws, patient, section, error, values)
                conn.execute(
                    "INSERT INTO medications (patient_id, name, dose, frequency, status, stop_reason) "
                    "VALUES (?, ?, ?, ?, 'active', NULL)",
                    (pid, values["medication"], values["dose"], values["frequency"]),
                )
            elif section == "labs":
                raise HTTPException(status_code=405, detail="Labs are reviewed per result")
            elif section == "notes":
                values, error = _collect(form, NOTE_FIELDS)
                if error:
                    return _error_response(conn, ws, patient, section, error, values)
                conn.execute(
                    "INSERT INTO notes (patient_id, title, body, created_at) VALUES (?, ?, ?, ?)",
                    (pid, values["title"], values["body"], utc_now_iso()),
                )
            else:
                values, error = _collect(form, CONTACT_FIELDS)
                if error:
                    return _error_response(conn, ws, patient, section, error, values)
                conn.execute(
                    "UPDATE patients SET phone = ?, email = ? WHERE id = ?",
                    (values["phone"], values["email"], pid),
                )
            conn.commit()
        finally:
            conn.close()
        return RedirectResponse(url=f"/patients/{pid}/{section}?saved=1", status_code=303)

    def _error_response(
        conn: sqlite3.Connection,
        ws: Workspace,
        patient: sqlite3.Row,
        section: str,
        error: str,
        values: dict[str, str],
    ) -> Response:
        page = _render_section(conn, ws, patient, section, None, error, values)
        return HTMLResponse(page, status_code=400)

    @app.post("/patients/{pid}/{section}")
    async def chart_section_post(pid: int, section: str, request: Request, ws: Workspace = WorkspaceDep) -> Response:
        return await _handle_section_post(pid, section, request, ws)

    @app.get("/appointments/{aid}/edit", response_class=HTMLResponse)
    def appointment_edit_form(aid: int, ws: Workspace = WorkspaceDep) -> str:
        conn = open_db(ws)
        try:
            appt = conn.execute("SELECT * FROM appointments WHERE id = ?", (aid,)).fetchone()
            if appt is None:
                raise HTTPException(status_code=404, detail="Appointment not found")
            patient = _patient_row(conn, int(appt["patient_id"]))
            fields = _prefilled(RESCHEDULE_FIELDS, {"date": appt["date"], "time": appt["time"]})
            form = render_form(f"/appointments/{aid}/edit", fields, "Save", ws.drift, "reschedule-form")
            return _page(
                "Reschedule appointment",
                _chart_header(patient) + f'<div class="card"><h2>Reschedule</h2>{form}</div>',
            )
        finally:
            conn.close()

    @app.post("/appointments/{aid}/edit")
    async def appointment_edit_post(aid: int, request: Request, ws: Workspace = WorkspaceDep) -> Response:
        form = _parse_form(await request.body())
        conn = open_db(ws)
        try:
            appt = conn.execute("SELECT * FROM appointments WHERE id = ?", (aid,)).fetchone()
            if appt is None:
                raise HTTPException(status_code=404, detail="Appointment not found")
            values, error = _collect(form, RESCHEDULE_FIELDS)
            if error:
                fields = _prefilled(RESCHEDULE_FIELDS, values)
                patient = _patient_row(conn, int(appt["patient_id"]))
                page = _page(
                    "Reschedule appointment",
                    _chart_header(patient)
                    + _alert(error)
                    + f'<div class="card">{render_form(f"/appointments/{aid}/edit", fields, "Save", ws.drift, "reschedule-form")}</div>',
                )
                return HTMLResponse(page, status_code=400)
            conn.execute(
                "UPDATE appointments SET date = ?, time = ? WHERE id = ?",
                (values["date"], values["time"], aid),
            )
            conn.commit()
            pid = int(appt["patient_id"])
        finally:
            conn.close()
        return RedirectResponse(url=f"/patients/{pid}/appointments?saved=1", status_code=303)

    @app.get("/medications/{mid}/stop", response_class=HTMLResponse)
    def medication_stop_form(mid: int, ws: Workspace = WorkspaceDep) -> str:
        conn = open_db(ws)
        try:
            med = conn.execute("SELECT * FROM medications WHERE id = ?", (mid,)).fetchone()
            if med is None:
                raise HTTPException(status_code=404, detail="Medication not found")
            patient = _patient_row(conn, int(med["patient_id"]))
            form = render_form(f"/medications/{mid}/stop", STOP_FIELDS, "Save", ws.drift, "stop-form")
            return _page(
                "Stop medication",
                _chart_header(patient) + f'<div class="card"><h2>Stop {_esc(med["name"])}</h2>{form}</div>',
            )
        finally:
            conn.close()

    @app.post("/medications/{mid}/stop")
    async def medication_stop_post(mid: int, request: Request, ws: Workspace = WorkspaceDep) -> Response:
        form = _parse_form(await request.body())
        conn = open_db(ws)
        try:
            med = conn.execute("SELECT * FROM medications WHERE id = ?", (mid,)).fetchone()
            if med is None:
                raise HTTPException(status_code=404, detail="Medication not found")
            values, error = _collect(form, STOP_FIELDS)
            if error:
                patient = _patient_row(conn, int(med["patient_id"]))
                page = _page(
                    "Stop medication",
                    _chart_header(patient)
                    + _alert(error)
                    + f'<div class="card">{render_form(f"/medications/{mid}/stop", _prefilled(STOP_FIELDS, values), "Save", ws.drift, "stop-form")}</div>',
                )
                return HTMLResponse(page, status_code=400)
            conn.execute(
                "UPDATE medications SET status = 'stopped', stop_reason = ? WHERE id = ?",
                (values["reason"], mid),
            )
            conn.commit()
            pid = int(med["patient_id"])
        finally:
            conn.close()
        return RedirectResponse(url=f"/patients/{pid}/medications?saved=1", status_code=303)

    @app.get("/labs/{lid}/review", response_class=HTMLResponse)
    def lab_review_form(lid: int, ws: Workspace = WorkspaceDep) -> str:
        conn = open_db(ws)
        try:
            lab = conn.execute("SELECT * FROM labs WHERE id = ?", (lid,)).fetchone()
            if lab is None:
                raise HTTPException(status_code=404, detail="Lab not found")
            patient = _patient_row(conn, int(lab["patient_id"]))
            form = render_form(f"/labs/{lid}/review", REVIEW_FIELDS, "Save", ws.drift, "review-form")
            return _page(
                "Review lab",
                _chart_header(patient) + f'<div class="card"><h2>Review {_esc(lab["test"])}</h2>{form}</div>',
            )
        finally:
            conn.close()

    @app.post("/labs/{lid}/review")
    async def lab_review_post(lid: int, request: Request, ws: Workspace = WorkspaceDep) -> Response:
        form = _parse_form(await request.body())
        conn = open_db(ws)
        try:
            lab = conn.execute("SELECT * FROM labs WHERE id = ?", (lid,)).fetchone()
            if lab is None:
                raise HTTPException(status_code=404, detail="Lab not found")
            values, error = _collect(form, REVIEW_FIELDS)
            if error:
                patient = _patient_row(conn, int(lab["patient_id"]))
                page = _page(
                    "Review lab",
                    _chart_header(patient)
                    + _alert(error)
                    + f'<div class="card">{render_form(f"/labs/{lid}/review", _prefilled(REVIEW_FIELDS, values), "Save", ws.drift, "review-form")}</div>',
                )
                return HTMLResponse(page, status_code=400)
            conn.execute(
                "UPDATE labs SET reviewed = 1, reviewed_by = ?, comment = ? WHERE id = ?",
                (values["reviewed_by"], values["comment"], lid),
            )
            conn.commit()
            pid = int(lab["patient_id"])
        finally:
            conn.close()
        return RedirectResponse(url=f"/patients/{pid}/labs?saved=1", status_code=303)

    return app


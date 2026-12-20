"""The ten benchmark clinical tasks, their semantic plans and their expected DB effects."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from deopt.verifier import DbDiff

Expect = Callable[["DbDiff", sqlite3.Connection], bool]
PlanStep = dict[str, Any]


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    slug: str
    title: str
    goal: str
    patient_id: int
    patient_name: str
    plan: list[PlanStep]
    expect: Expect
    read_only: bool
    start_path: str = "/"


def _owner_matches(table: str, row: dict[str, Any], patient_id: int) -> bool:
    owner = row["id"] if table == "patients" else row.get("patient_id")
    return owner == patient_id


def _expect_exact(
    diff: "DbDiff",
    conn: sqlite3.Connection,
    patient_id: int,
    added: dict[str, list[dict[str, Any]]] | None = None,
    changed: dict[str, dict[int, dict[str, Any]]] | None = None,
) -> bool:
    """True iff the diff contains exactly the expected added and changed rows.

    `added[table]` lists one dict per expected new row (columns given must match,
    others are ignored). `changed[table][pk]` maps the columns that must be the only
    ones that differ, to their expected new values. Every row must belong to
    `patient_id`, and changed rows must match the live database.
    """
    added = added or {}
    changed = changed or {}
    if set(diff.tables) != (set(added) | set(changed)):
        return False
    if any(table.removed for table in diff.tables.values()):
        return False
    for table, expected_rows in added.items():
        actual = list(diff.table(table).added)
        if len(actual) != len(expected_rows):
            return False
        for expected in expected_rows:
            match_index = next(
                (
                    index
                    for index, row in enumerate(actual)
                    if all(row.get(col) == val for col, val in expected.items())
                    and _owner_matches(table, row, patient_id)
                ),
                None,
            )
            if match_index is None:
                return False
            actual.pop(match_index)
    for table, expected_by_pk in changed.items():
        table_changes = diff.table(table).changed
        if len(table_changes) != len(expected_by_pk):
            return False
        for change in table_changes:
            expected_cols = expected_by_pk.get(change.pk)
            if expected_cols is None:
                return False
            differing = {col for col in change.before if change.before[col] != change.after.get(col)}
            if differing != set(expected_cols):
                return False
            if any(change.after[col] != val for col, val in expected_cols.items()):
                return False
            if not _owner_matches(table, change.after, patient_id):
                return False
            live = conn.execute(f'SELECT * FROM "{table}" WHERE id = ?', (change.pk,)).fetchone()
            if live is None or dict(live) != change.after:
                return False
    return True


def _expect_read_only(diff: "DbDiff", conn: sqlite3.Connection) -> bool:
    return diff.is_empty()


def _write_expect(
    patient_id: int,
    added: dict[str, list[dict[str, Any]]] | None = None,
    changed: dict[str, dict[int, dict[str, Any]]] | None = None,
) -> Expect:
    def expect(diff: "DbDiff", conn: sqlite3.Connection) -> bool:
        return _expect_exact(diff, conn, patient_id, added=added, changed=changed)

    return expect


def _open_patient(name: str) -> PlanStep:
    return {"op": "open_patient", "name": name}


def _open_link(name: str, url_contains: str) -> PlanStep:
    return {"op": "open_link", "name": name, "url_contains": url_contains}


def _fill(label: str, value: str, role: str = "textbox") -> PlanStep:
    return {"op": "fill", "label": label, "value": value, "role": role}


_COMMIT: PlanStep = {"op": "commit"}

TASK_LIST: list[TaskSpec] = [
    TaskSpec(
        task_id="T01",
        slug="find_patient",
        title="Find a patient",
        goal="Open the chart for Priya Raman",
        patient_id=5,
        patient_name="Priya Raman",
        plan=[_open_patient("Priya Raman")],
        expect=_expect_read_only,
        read_only=True,
    ),
    TaskSpec(
        task_id="T02",
        slug="add_allergy",
        title="Add an allergy",
        goal="Add an allergy for Ana Silva: substance Penicillin, reaction Hives, severity Severe",
        patient_id=1,
        patient_name="Ana Silva",
        plan=[
            _open_patient("Ana Silva"),
            _open_link("Allergies", "/allergies"),
            _fill("Substance", "Penicillin"),
            _fill("Reaction", "Hives"),
            _fill("Severity", "Severe", role="combobox"),
            _COMMIT,
        ],
        expect=_write_expect(
            1,
            added={"allergies": [{"patient_id": 1, "substance": "Penicillin", "reaction": "Hives", "severity": "Severe"}]},
        ),
        read_only=False,
    ),
    TaskSpec(
        task_id="T03",
        slug="record_bp",
        title="Record a blood pressure reading",
        goal="Record a blood pressure reading for Marcus Lee: systolic 132, diastolic 84",
        patient_id=3,
        patient_name="Marcus Lee",
        plan=[
            _open_patient("Marcus Lee"),
            _open_link("Vitals", "/vitals"),
            _fill("Systolic", "132"),
            _fill("Diastolic", "84"),
            _COMMIT,
        ],
        expect=_write_expect(3, added={"vitals": [{"patient_id": 3, "systolic": "132", "diastolic": "84"}]}),
        read_only=False,
    ),
    TaskSpec(
        task_id="T04",
        slug="schedule_followup",
        title="Schedule a follow-up",
        goal="Schedule a follow-up for Grace Okafor on 2027-01-15 at 10:30, reason Follow-up",
        patient_id=7,
        patient_name="Grace Okafor",
        plan=[
            _open_patient("Grace Okafor"),
            _open_link("Appointments", "/appointments"),
            _fill("Date", "2027-01-15", role="textbox"),
            _fill("Time", "10:30", role="textbox"),
            _fill("Reason", "Follow-up"),
            _COMMIT,
        ],
        expect=_write_expect(
            7,
            added={
                "appointments": [
                    {"patient_id": 7, "date": "2027-01-15", "time": "10:30", "reason": "Follow-up", "status": "scheduled"}
                ]
            },
        ),
        read_only=False,
    ),
    TaskSpec(
        task_id="T05",
        slug="reschedule_appt",
        title="Reschedule an appointment",
        goal="Reschedule Daniel Kim's appointment 1 to 2027-01-12 at 14:00",
        patient_id=8,
        patient_name="Daniel Kim",
        plan=[
            _open_patient("Daniel Kim"),
            _open_link("Appointments", "/appointments"),
            _open_link("Reschedule 2027-01-08", "/appointments/1/edit"),
            _fill("Date", "2027-01-12"),
            _fill("Time", "14:00"),
            _COMMIT,
        ],
        expect=_write_expect(8, changed={"appointments": {1: {"date": "2027-01-12", "time": "14:00"}}}),
        read_only=False,
    ),
    TaskSpec(
        task_id="T06",
        slug="add_medication",
        title="Add a medication",
        goal="Add medication Metformin, dose 500 mg, frequency Twice daily, for Tomás Ortega",
        patient_id=6,
        patient_name="Tomás Ortega",
        plan=[
            _open_patient("Tomás Ortega"),
            _open_link("Medications", "/medications"),
            _fill("Medication", "Metformin"),
            _fill("Dose", "500 mg"),
            _fill("Frequency", "Twice daily"),
            _COMMIT,
        ],
        expect=_write_expect(
            6,
            added={
                "medications": [
                    {"patient_id": 6, "name": "Metformin", "dose": "500 mg", "frequency": "Twice daily", "status": "active"}
                ]
            },
        ),
        read_only=False,
    ),
    TaskSpec(
        task_id="T07",
        slug="stop_medication",
        title="Stop a medication",
        goal="Stop Priya Raman's medication 1 (Lisinopril), reason Cough",
        patient_id=5,
        patient_name="Priya Raman",
        plan=[
            _open_patient("Priya Raman"),
            _open_link("Medications", "/medications"),
            _open_link("Stop Lisinopril", "/medications/1/stop"),
            _fill("Reason", "Cough"),
            _COMMIT,
        ],
        expect=_write_expect(5, changed={"medications": {1: {"status": "stopped", "stop_reason": "Cough"}}}),
        read_only=False,
    ),
    TaskSpec(
        task_id="T08",
        slug="update_phone",
        title="Update a phone number",
        goal="Update Ana Silva's phone number to 555-0199 (email unchanged)",
        patient_id=1,
        patient_name="Ana Silva",
        plan=[
            _open_patient("Ana Silva"),
            _open_link("Contact", "/contact"),
            _fill("Phone", "555-0199"),
            _COMMIT,
        ],
        expect=_write_expect(1, changed={"patients": {1: {"phone": "555-0199"}}}),
        read_only=False,
    ),
    TaskSpec(
        task_id="T09",
        slug="add_note",
        title="Add a clinical note",
        goal="Add a note to Marcus Lee: title Sleep follow-up, body Patient reports improved sleep.",
        patient_id=3,
        patient_name="Marcus Lee",
        plan=[
            _open_patient("Marcus Lee"),
            _open_link("Notes", "/notes"),
            _fill("Title", "Sleep follow-up"),
            _fill("Note", "Patient reports improved sleep.", role="textbox"),
            _COMMIT,
        ],
        expect=_write_expect(
            3,
            added={"notes": [{"patient_id": 3, "title": "Sleep follow-up", "body": "Patient reports improved sleep."}]},
        ),
        read_only=False,
    ),
    TaskSpec(
        task_id="T10",
        slug="mark_lab_reviewed",
        title="Mark a lab result reviewed",
        goal="Mark Daniel Kim's lab 1 (HbA1c) reviewed by Dr. Rao, comment Within target",
        patient_id=8,
        patient_name="Daniel Kim",
        plan=[
            _open_patient("Daniel Kim"),
            _open_link("Labs", "/labs"),
            _open_link("Review HbA1c", "/labs/1/review"),
            _fill("Reviewed by", "Dr. Rao"),
            _fill("Comment", "Within target"),
            _COMMIT,
        ],
        expect=_write_expect(
            8,
            changed={
                "labs": {
                    1: {"reviewed": 1, "reviewed_by": "Dr. Rao", "comment": "Within target"}
                }
            },
        ),
        read_only=False,
    ),
]

TASKS: dict[str, TaskSpec] = {task.task_id: task for task in TASK_LIST}


def get_task(task_id: str) -> TaskSpec:
    try:
        return TASKS[task_id]
    except KeyError as exc:
        raise KeyError(f"unknown task: {task_id}") from exc

"""SQLite schema and deterministic seed data for the mock patient-records app."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE patients (
    id INTEGER PRIMARY KEY,
    mrn TEXT NOT NULL,
    name TEXT NOT NULL,
    dob TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT NOT NULL
);
CREATE TABLE allergies (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    substance TEXT NOT NULL,
    reaction TEXT NOT NULL,
    severity TEXT NOT NULL
);
CREATE TABLE vitals (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    systolic TEXT NOT NULL,
    diastolic TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);
CREATE TABLE appointments (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE medications (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    dose TEXT NOT NULL,
    frequency TEXT NOT NULL,
    status TEXT NOT NULL,
    stop_reason TEXT
);
CREATE TABLE notes (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE labs (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    test TEXT NOT NULL,
    value TEXT NOT NULL,
    reviewed INTEGER NOT NULL,
    reviewed_by TEXT,
    comment TEXT
);
CREATE TABLE access_log (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL,
    viewed_at TEXT NOT NULL
);
"""

PATIENTS: list[tuple[int, str, str, str, str, str]] = [
    (1, "100231", "Ana Silva", "1984-03-12", "555-0101", "ana.silva@example.com"),
    (2, "100232", "Ana Silvia", "1979-07-30", "555-0102", "ana.silvia@example.com"),
    (3, "100233", "Marcus Lee", "1990-11-05", "555-0103", "marcus.lee@example.com"),
    (4, "100234", "Marcos Leigh", "1972-02-18", "555-0104", "marcos.leigh@example.com"),
    (5, "100235", "Priya Raman", "1988-06-21", "555-0105", "priya.raman@example.com"),
    (6, "100236", "Tomás Ortega", "1965-09-09", "555-0106", "tomas.ortega@example.com"),
    (7, "100237", "Grace Okafor", "1995-04-14", "555-0107", "grace.okafor@example.com"),
    (8, "100238", "Daniel Kim", "1981-12-02", "555-0108", "daniel.kim@example.com"),
]

ALLERGIES: list[tuple[int, int, str, str, str]] = [
    (1, 2, "Latex", "Contact dermatitis", "Moderate"),
]

VITALS: list[tuple[int, int, str, str, str]] = [
    (1, 1, "118", "76", "2026-11-02T09:10:00Z"),
    (2, 5, "124", "80", "2026-11-20T14:02:00Z"),
]

APPOINTMENTS: list[tuple[int, int, str, str, str, str]] = [
    (1, 8, "2027-01-08", "09:00", "Annual physical", "scheduled"),
]

MEDICATIONS: list[tuple[int, int, str, str, str, str, str | None]] = [
    (1, 5, "Lisinopril", "10 mg", "Once daily", "active", None),
    (2, 1, "Atorvastatin", "20 mg", "Nightly", "active", None),
]

NOTES: list[tuple[int, int, str, str, str]] = [
    (1, 5, "Hypertension follow-up", "Home readings within target range.", "2026-11-20T14:15:00Z"),
]

LABS: list[tuple[int, int, str, str, int, str | None, str | None]] = [
    (1, 8, "HbA1c", "6.1%", 0, None, None),
    (2, 8, "LDL", "112 mg/dL", 0, None, None),
]


def connect(path: Path | str) -> sqlite3.Connection:
    """Open a connection whose rows support access by column name."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def seed_db(path: Path) -> None:
    """(Re)create the database file at `path` with the deterministic seed dataset."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO patients VALUES (?, ?, ?, ?, ?, ?)", PATIENTS)
        conn.executemany("INSERT INTO allergies VALUES (?, ?, ?, ?, ?)", ALLERGIES)
        conn.executemany("INSERT INTO vitals VALUES (?, ?, ?, ?, ?)", VITALS)
        conn.executemany("INSERT INTO appointments VALUES (?, ?, ?, ?, ?, ?)", APPOINTMENTS)
        conn.executemany("INSERT INTO medications VALUES (?, ?, ?, ?, ?, ?, ?)", MEDICATIONS)
        conn.executemany("INSERT INTO notes VALUES (?, ?, ?, ?, ?)", NOTES)
        conn.executemany("INSERT INTO labs VALUES (?, ?, ?, ?, ?, ?, ?)", LABS)
        conn.commit()
    finally:
        conn.close()

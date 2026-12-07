"""Queue DB. Stores patient IDs only, never names or diagnoses."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS visits (
  id INTEGER PRIMARY KEY,
  patient_id TEXT NOT NULL,
  doctor_id TEXT NOT NULL,
  visit_type TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('scheduled','walkin','emergency')),
  slot TEXT NOT NULL,
  ticket TEXT NOT NULL,
  token TEXT UNIQUE,
  status TEXT NOT NULL CHECK (status IN ('booked','present','in_visit','done','removed')),
  started_at TEXT,
  card_closed_at TEXT,
  arrived_at TEXT,
  severity TEXT,
  base_kind TEXT,
  unplanned_on TEXT  -- the day a patient without an appointment was registered
);
CREATE TABLE IF NOT EXISTS pending_opens (
  doctor_id TEXT PRIMARY KEY,
  visit_id INTEGER NOT NULL,
  opened_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (doctor_id TEXT, visit_type TEXT, minutes REAL);
CREATE TABLE IF NOT EXISTS seen_events (event_id TEXT PRIMARY KEY);
"""


def connect(path=":memory:"):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

"""
Tests for the health timeline service.

These tests use an in-memory SQLite database populated with known fixtures,
so they run without requiring Ollama, Gemini, or the production database.

The in-memory connection is injected via unittest.mock.patch so the
timeline service uses our controlled DB instead of the real one.
"""

import sqlite3
import uuid
from unittest.mock import MagicMock, patch

import pytest

from backend.services.timeline import (
    get_record_detail,
    get_symptom_progression,
    get_timeline,
)


# ---------------------------------------------------------------------------
# In-memory DB DDL
# ---------------------------------------------------------------------------

_DDL = """
CREATE TABLE IF NOT EXISTS health_records (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       TEXT    NOT NULL,
    original_transcript TEXT,
    english_transcript  TEXT,
    detected_language   TEXT DEFAULT 'en',
    recording_date      TEXT,
    created_at          TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS health_issues (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL,
    record_id  INTEGER,
    name       TEXT,
    status     TEXT DEFAULT 'present',
    severity   TEXT,
    onset      TEXT,
    duration   TEXT,
    frequency  TEXT,
    pattern    TEXT,
    evidence   TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS medications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL,
    record_id  INTEGER,
    name       TEXT,
    dosage     TEXT,
    frequency  TEXT,
    duration   TEXT,
    purpose    TEXT,
    evidence   TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS medical_conditions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      TEXT NOT NULL,
    record_id       INTEGER,
    name            TEXT,
    status          TEXT DEFAULT 'current',
    diagnosed_when  TEXT,
    evidence        TEXT,
    created_at      TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS health_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id  TEXT NOT NULL,
    record_id   INTEGER,
    event_type  TEXT,
    description TEXT,
    date        TEXT,
    evidence    TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS record_extractions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id          TEXT NOT NULL,
    record_id           INTEGER UNIQUE,
    status              TEXT DEFAULT 'success',
    missing_information TEXT DEFAULT '[]',
    additional_context  TEXT DEFAULT '[]',
    created_at          TEXT DEFAULT (datetime('now'))
);
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_conn() -> sqlite3.Connection:
    """Create a fresh in-memory SQLite connection with all required tables."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(_DDL)
    return conn


def _insert_record(conn, patient_id, english_transcript, recording_date=None,
                   original_transcript=None):
    cur = conn.execute(
        """INSERT INTO health_records
               (patient_id, original_transcript, english_transcript,
                detected_language, recording_date)
           VALUES (?, ?, ?, 'en', ?)""",
        (
            patient_id,
            original_transcript or english_transcript,
            english_transcript,
            recording_date,
        ),
    )
    conn.commit()
    return cur.lastrowid


def _insert_symptom(conn, patient_id, record_id, name, status="present"):
    conn.execute(
        "INSERT INTO health_issues (patient_id, record_id, name, status) VALUES (?, ?, ?, ?)",
        (patient_id, record_id, name, status),
    )
    conn.commit()


def _mock_conn_factory(real_conn: sqlite3.Connection):
    """
    Return a factory function that wraps the real connection in a MagicMock,
    allowing us to override .close() without hitting Python's read-only
    descriptor restriction on sqlite3.Connection.
    """
    def factory():
        wrapper = MagicMock(wraps=real_conn)
        wrapper.close = MagicMock()   # no-op so we can keep using real_conn
        return wrapper
    return factory


# ---------------------------------------------------------------------------
# Tests – get_timeline
# ---------------------------------------------------------------------------

class TestGetTimeline:
    def test_empty_returns_zero_total(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid)
        assert result["total"] == 0
        assert result["records"] == []

    def test_returns_own_records_only(self):
        conn = _make_conn()
        pid_a = str(uuid.uuid4())
        pid_b = str(uuid.uuid4())
        _insert_record(conn, pid_a, "Patient A: I have a headache", "2024-01-10")
        _insert_record(conn, pid_b, "Patient B: I have fever", "2024-01-11")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid_a)

        assert result["total"] == 1
        assert result["records"][0]["patient_id"] == pid_a

    def test_chronological_order(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        _insert_record(conn, pid, "Third visit", "2024-03-01")
        _insert_record(conn, pid, "First visit", "2024-01-01")
        _insert_record(conn, pid, "Second visit", "2024-02-01")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid)

        transcripts = [r["english_transcript"] for r in result["records"]]
        assert transcripts == ["First visit", "Second visit", "Third visit"]

    def test_start_date_filter(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        _insert_record(conn, pid, "January visit", "2024-01-15")
        _insert_record(conn, pid, "March visit", "2024-03-10")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, start_date="2024-02-01")

        assert result["total"] == 1
        assert result["records"][0]["english_transcript"] == "March visit"

    def test_end_date_filter(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        _insert_record(conn, pid, "January visit", "2024-01-15")
        _insert_record(conn, pid, "March visit", "2024-03-10")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, end_date="2024-02-01")

        assert result["total"] == 1
        assert result["records"][0]["english_transcript"] == "January visit"

    def test_date_range_filter(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        _insert_record(conn, pid, "Jan", "2024-01-01")
        _insert_record(conn, pid, "Feb", "2024-02-01")
        _insert_record(conn, pid, "Mar", "2024-03-01")
        _insert_record(conn, pid, "Apr", "2024-04-01")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, start_date="2024-02-01", end_date="2024-03-31")

        assert result["total"] == 2
        texts = {r["english_transcript"] for r in result["records"]}
        assert texts == {"Feb", "Mar"}

    def test_keyword_filter(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        _insert_record(conn, pid, "I have a severe headache today", "2024-01-01")
        _insert_record(conn, pid, "I have stomach pain and fever", "2024-01-02")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, keyword="headache")

        assert result["total"] == 1
        assert "headache" in result["records"][0]["english_transcript"]

    def test_keyword_filter_case_insensitive(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        _insert_record(conn, pid, "I have a Headache today", "2024-01-01")
        _insert_record(conn, pid, "Stomach pain", "2024-01-02")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, keyword="headache")

        # SQLite LIKE is case-insensitive for ASCII; "Headache" should match "headache"
        assert result["total"] == 1

    def test_pagination_limit(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        for i in range(5):
            _insert_record(conn, pid, f"Visit {i}", f"2024-0{i+1}-01")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, limit=2, offset=0)

        assert result["total"] == 5
        assert len(result["records"]) == 2

    def test_pagination_offset(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        for i in range(5):
            _insert_record(conn, pid, f"Visit {i+1}", f"2024-0{i+1}-01")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid, limit=2, offset=2)

        assert len(result["records"]) == 2
        assert result["records"][0]["english_transcript"] == "Visit 3"

    def test_record_includes_extracted_symptoms(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        rid = _insert_record(conn, pid, "I have a headache", "2024-01-01")
        _insert_symptom(conn, pid, rid, "headache", "present")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_timeline(pid)

        assert len(result["records"]) == 1
        symptoms = result["records"][0]["symptoms"]
        assert len(symptoms) == 1
        assert symptoms[0]["name"] == "headache"


# ---------------------------------------------------------------------------
# Tests – get_record_detail
# ---------------------------------------------------------------------------

class TestGetRecordDetail:
    def test_returns_none_for_missing_record(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_record_detail(pid, 99999)
        assert result is None

    def test_returns_none_for_wrong_patient(self):
        conn = _make_conn()
        pid_a = str(uuid.uuid4())
        pid_b = str(uuid.uuid4())
        rid = _insert_record(conn, pid_a, "Patient A record", "2024-01-01")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_record_detail(pid_b, rid)
        assert result is None

    def test_returns_full_detail_for_own_record(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        rid = _insert_record(conn, pid, "I feel tired", "2024-01-15")
        _insert_symptom(conn, pid, rid, "fatigue", "present")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_record_detail(pid, rid)

        assert result is not None
        assert result["id"] == rid
        assert result["patient_id"] == pid
        assert result["english_transcript"] == "I feel tired"
        assert len(result["symptoms"]) == 1
        assert result["symptoms"][0]["name"] == "fatigue"


# ---------------------------------------------------------------------------
# Tests – get_symptom_progression
# ---------------------------------------------------------------------------

class TestSymptomProgression:
    def test_no_matches_returns_empty_list(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_symptom_progression(pid, "headache")
        assert result == []

    def test_returns_occurrences_in_chronological_order(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        rid1 = _insert_record(conn, pid, "Visit 1", "2024-01-01")
        rid2 = _insert_record(conn, pid, "Visit 2", "2024-02-01")
        rid3 = _insert_record(conn, pid, "Visit 3", "2024-03-01")

        # Insert out of order
        _insert_symptom(conn, pid, rid3, "headache", "present")
        _insert_symptom(conn, pid, rid1, "headache", "present")
        _insert_symptom(conn, pid, rid2, "headache", "absent")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_symptom_progression(pid, "headache")

        assert len(result) == 3
        # Must be chronological
        dates = [r["visit_date"] for r in result]
        assert dates == sorted(dates)
        statuses = [r["status"] for r in result]
        assert statuses[0] == "present"  # Jan
        assert statuses[1] == "absent"   # Feb

    def test_case_insensitive_match(self):
        conn = _make_conn()
        pid = str(uuid.uuid4())
        rid = _insert_record(conn, pid, "Visit 1", "2024-01-01")
        _insert_symptom(conn, pid, rid, "Headache", "present")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_symptom_progression(pid, "headache")

        assert len(result) == 1

    def test_scoped_to_patient(self):
        conn = _make_conn()
        pid_a = str(uuid.uuid4())
        pid_b = str(uuid.uuid4())

        rid_a = _insert_record(conn, pid_a, "A visit", "2024-01-01")
        rid_b = _insert_record(conn, pid_b, "B visit", "2024-01-01")
        _insert_symptom(conn, pid_a, rid_a, "headache", "present")
        _insert_symptom(conn, pid_b, rid_b, "headache", "present")

        with patch("backend.services.timeline.get_db_connection", _mock_conn_factory(conn)):
            result = get_symptom_progression(pid_a, "headache")

        assert len(result) == 1
        assert result[0]["patient_id"] == pid_a

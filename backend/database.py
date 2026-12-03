"""
CareTrace – Database module.

All table creation uses CREATE TABLE IF NOT EXISTS.
All column additions use a safe ALTER TABLE pattern that
catches "duplicate column" errors so existing data is never lost.

NEVER drop existing tables or columns.
"""

import sqlite3
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "data"
DATABASE_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = DATABASE_DIR / "caretrace.db"


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------

def get_db_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row factory and foreign keys enabled."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------------------
# Safe column-add helper (idempotent)
# ---------------------------------------------------------------------------

def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    """Add a column to a table only if it does not already exist.

    NOTE: SQLite's ALTER TABLE ADD COLUMN only supports constant defaults,
    not expression defaults like strftime(). For timestamp columns we use
    a plain NULL default here and rely on INSERT statements to supply the value.
    """
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        # Strip any expression default for compatibility with SQLite ALTER TABLE
        safe_def = definition
        if "DEFAULT (" in definition:
            safe_def = definition[:definition.index("DEFAULT (")].strip()
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {safe_def}")


# ---------------------------------------------------------------------------
# Table creation functions
# ---------------------------------------------------------------------------

def create_patients_table() -> None:
    """Create the patients table for authentication."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id       TEXT PRIMARY KEY,
                name     TEXT NOT NULL,
                email    TEXT NOT NULL UNIQUE,
                mobile   TEXT,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime'))
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_patients_email ON patients(email)"
        )
        conn.commit()
    finally:
        conn.close()


def create_health_records_table() -> None:
    """Create the health_records table and add new columns if missing."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS health_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT NOT NULL,
                original_transcript TEXT NOT NULL,
                english_transcript TEXT NOT NULL,
                detected_language TEXT,
                recording_date TEXT,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime'))
            )
        """)
        # Safe migrations for existing databases
        _add_column_if_missing(conn, "health_records", "detected_language", "TEXT")
        _add_column_if_missing(conn, "health_records", "recording_date", "TEXT")
        _add_column_if_missing(conn, "health_records", "updated_at", "TEXT")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_records_patient ON health_records(patient_id)"
        )
        conn.commit()
    finally:
        conn.close()


def create_health_issues_tables() -> None:
    """Create record_extractions and health_issues tables."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS record_extractions (
                record_id   INTEGER PRIMARY KEY,
                patient_id  TEXT NOT NULL,
                status      TEXT NOT NULL,
                error       TEXT,
                additional_context   TEXT NOT NULL DEFAULT '[]',
                missing_information  TEXT NOT NULL DEFAULT '[]',
                extracted_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                FOREIGN KEY (record_id) REFERENCES health_records(id) ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS health_issues (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id   INTEGER NOT NULL,
                patient_id  TEXT NOT NULL,
                name        TEXT NOT NULL,
                body_part   TEXT,
                status      TEXT NOT NULL,
                onset       TEXT,
                duration    TEXT,
                severity    TEXT,
                frequency   TEXT,
                pattern     TEXT,
                evidence    TEXT NOT NULL,
                evidence_verified INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (record_id) REFERENCES health_records(id) ON DELETE CASCADE
            )
        """)
        _add_column_if_missing(conn, "health_issues", "body_part", "TEXT")
        _add_column_if_missing(conn, "health_issues", "frequency", "TEXT")

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_issues_patient ON health_issues(patient_id)"
        )
        conn.commit()
    finally:
        conn.close()


def create_medications_table() -> None:
    """Create medications table."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS medications (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id       INTEGER NOT NULL,
                patient_id      TEXT NOT NULL,
                medication_name TEXT NOT NULL,
                purpose         TEXT,
                frequency       TEXT,
                duration        TEXT,
                evidence        TEXT,
                created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                FOREIGN KEY (record_id) REFERENCES health_records(id) ON DELETE CASCADE
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_medications_patient ON medications(patient_id)"
        )
        conn.commit()
    finally:
        conn.close()


def create_medical_conditions_table() -> None:
    """Create medical_conditions table."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS medical_conditions (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id      INTEGER NOT NULL,
                patient_id     TEXT NOT NULL,
                condition_name TEXT NOT NULL,
                status         TEXT NOT NULL DEFAULT 'reported',
                evidence       TEXT,
                created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                FOREIGN KEY (record_id) REFERENCES health_records(id) ON DELETE CASCADE
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conditions_patient ON medical_conditions(patient_id)"
        )
        conn.commit()
    finally:
        conn.close()


def create_health_events_table() -> None:
    """Create health_events table."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS health_events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id   INTEGER NOT NULL,
                patient_id  TEXT NOT NULL,
                event_type  TEXT NOT NULL,
                event_date  TEXT,
                description TEXT NOT NULL,
                evidence    TEXT,
                created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                FOREIGN KEY (record_id) REFERENCES health_records(id) ON DELETE CASCADE
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_patient ON health_events(patient_id)"
        )
        conn.commit()
    finally:
        conn.close()


def create_record_summaries_table() -> None:
    """Create record_summaries table."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS record_summaries (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id        INTEGER NOT NULL,
                patient_id       TEXT NOT NULL,
                summary_language TEXT NOT NULL DEFAULT 'en',
                summary_content  TEXT NOT NULL,
                generated_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')),
                FOREIGN KEY (record_id) REFERENCES health_records(id) ON DELETE CASCADE
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rec_summaries_record ON record_summaries(record_id)"
        )
        conn.commit()
    finally:
        conn.close()


def create_patient_summaries_table() -> None:
    """Create patient_summaries table."""
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS patient_summaries (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id       TEXT NOT NULL,
                start_date       TEXT,
                end_date         TEXT,
                summary_language TEXT NOT NULL DEFAULT 'en',
                summary_content  TEXT NOT NULL,
                generated_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime'))
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_pat_summaries_patient ON patient_summaries(patient_id)"
        )
        conn.commit()
    finally:
        conn.close()


def initialize_all_tables() -> None:
    """Create all tables in dependency order. Safe to call multiple times."""
    create_patients_table()
    create_health_records_table()
    create_health_issues_tables()
    create_medications_table()
    create_medical_conditions_table()
    create_health_events_table()
    create_record_summaries_table()
    create_patient_summaries_table()
    print("[DB] All tables initialized.")

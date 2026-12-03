"""
CareTrace – Health issues persistence service.

Persists all entities extracted from a health record into the database:
  - health_issues       (symptoms)
  - medications
  - medical_conditions
  - health_events
  - record_extractions  (meta + additional_context + missing_info)

All writes are patient-scoped and idempotent (re-running replaces the
extraction for the same record_id).

NEVER reads other patients' data. All queries are WHERE patient_id = ?.
"""

import json
import logging
from typing import List, Optional

from backend.database import get_db_connection
from backend.schemas.health import HealthExtractionResponse
from backend.services.extraction import extract_health_information

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Retrieve
# ---------------------------------------------------------------------------

def get_health_issues(patient_id: str, record_id: Optional[int] = None) -> List[dict]:
    """Return health issues for a patient (optionally filtered by record)."""
    conn = get_db_connection()
    try:
        if record_id is not None:
            rows = conn.execute(
                "SELECT * FROM health_issues WHERE patient_id = ? AND record_id = ? ORDER BY id",
                (patient_id, record_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM health_issues WHERE patient_id = ? ORDER BY id",
                (patient_id,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_medications(patient_id: str, record_id: Optional[int] = None) -> List[dict]:
    conn = get_db_connection()
    try:
        if record_id is not None:
            rows = conn.execute(
                "SELECT * FROM medications WHERE patient_id = ? AND record_id = ? ORDER BY id",
                (patient_id, record_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM medications WHERE patient_id = ? ORDER BY id",
                (patient_id,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_conditions(patient_id: str, record_id: Optional[int] = None) -> List[dict]:
    conn = get_db_connection()
    try:
        if record_id is not None:
            rows = conn.execute(
                "SELECT * FROM medical_conditions WHERE patient_id = ? AND record_id = ? ORDER BY id",
                (patient_id, record_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM medical_conditions WHERE patient_id = ? ORDER BY id",
                (patient_id,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_events(patient_id: str, record_id: Optional[int] = None) -> List[dict]:
    conn = get_db_connection()
    try:
        if record_id is not None:
            rows = conn.execute(
                "SELECT * FROM health_events WHERE patient_id = ? AND record_id = ? ORDER BY id",
                (patient_id, record_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM health_events WHERE patient_id = ? ORDER BY id",
                (patient_id,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_extraction_meta(patient_id: str, record_id: int) -> Optional[dict]:
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM record_extractions WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Persist
# ---------------------------------------------------------------------------

def save_extraction(patient_id: str, record_id: int, extraction: HealthExtractionResponse) -> None:
    """
    Persist all extracted entities for a record.
    Replaces any previous extraction for the same (patient_id, record_id).
    """
    conn = get_db_connection()
    try:
        # Delete previous extraction data for this record (idempotent)
        conn.execute(
            "DELETE FROM health_issues WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        )
        conn.execute(
            "DELETE FROM medications WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        )
        conn.execute(
            "DELETE FROM medical_conditions WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        )
        conn.execute(
            "DELETE FROM health_events WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        )
        conn.execute(
            "DELETE FROM record_extractions WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        )

        # Persist symptoms
        for sym in extraction.symptoms:
            conn.execute(
                """
                INSERT INTO health_issues
                    (record_id, patient_id, name, body_part, status, onset, duration,
                     severity, frequency, pattern, evidence, evidence_verified)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    record_id, patient_id,
                    sym.name, sym.body_part, sym.status,
                    sym.onset, sym.duration, sym.severity,
                    sym.frequency, sym.pattern, sym.evidence,
                    1 if sym.evidence else 0,
                ),
            )

        # Persist medications
        for med in extraction.medications:
            conn.execute(
                """
                INSERT INTO medications
                    (record_id, patient_id, medication_name, purpose, frequency, duration, evidence)
                VALUES (?,?,?,?,?,?,?)
                """,
                (
                    record_id, patient_id,
                    med.medication_name, med.purpose,
                    med.frequency, med.duration, med.evidence,
                ),
            )

        # Persist medical conditions
        for cond in extraction.medical_conditions:
            conn.execute(
                """
                INSERT INTO medical_conditions
                    (record_id, patient_id, condition_name, status, evidence)
                VALUES (?,?,?,?,?)
                """,
                (
                    record_id, patient_id,
                    cond.condition_name, cond.status, cond.evidence,
                ),
            )

        # Persist health events
        for event in extraction.health_events:
            conn.execute(
                """
                INSERT INTO health_events
                    (record_id, patient_id, event_type, event_date, description, evidence)
                VALUES (?,?,?,?,?,?)
                """,
                (
                    record_id, patient_id,
                    event.event_type, event.event_date,
                    event.description, event.evidence,
                ),
            )

        # Persist extraction metadata
        conn.execute(
            """
            INSERT INTO record_extractions
                (record_id, patient_id, status, additional_context, missing_information)
            VALUES (?, ?, 'success', ?, ?)
            """,
            (
                record_id, patient_id,
                json.dumps(extraction.additional_context),
                json.dumps(extraction.missing_information),
            ),
        )

        conn.commit()
        logger.info("[Issues] Saved extraction for record_id=%s patient=%s", record_id, patient_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def save_extraction_error(patient_id: str, record_id: int, error_message: str) -> None:
    """Record a failed extraction attempt."""
    conn = get_db_connection()
    try:
        conn.execute(
            "DELETE FROM record_extractions WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        )
        conn.execute(
            """
            INSERT INTO record_extractions
                (record_id, patient_id, status, error, additional_context, missing_information)
            VALUES (?, ?, 'error', ?, '[]', '[]')
            """,
            (record_id, patient_id, error_message),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Full pipeline: extract + save
# ---------------------------------------------------------------------------

def process_record_extraction(
    patient_id: str,
    record_id: int,
    english_transcript: str,
    language: str = "en",
) -> HealthExtractionResponse:
    """
    Extract health information from a transcript and persist the results.

    Returns the HealthExtractionResponse on success.
    Records an error entry in record_extractions on failure and re-raises.
    """
    try:
        extraction = extract_health_information(english_transcript, language)
        save_extraction(patient_id, record_id, extraction)
        return extraction
    except Exception as exc:
        logger.error(
            "[Issues] Extraction failed for record_id=%s: %s",
            record_id,
            type(exc).__name__,
        )
        save_extraction_error(patient_id, record_id, str(exc))
        raise

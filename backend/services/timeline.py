"""
CareTrace – Health timeline service.

Returns the patient's health records in chronological order,
with their extracted health data, supporting:
  - Date range filtering
  - Symptom/keyword search
  - Detailed record view

ALWAYS enforces patient_id ownership. Never returns another patient's data.
"""

import logging
from typing import List, Optional

from backend.database import get_db_connection

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Timeline helpers
# ---------------------------------------------------------------------------

def _build_record_detail(conn, patient_id: str, record_id: int) -> dict:
    """
    Build a detailed dictionary for one health record,
    including extracted symptoms, medications, conditions, and events.
    """
    import json
    record = conn.execute(
        "SELECT * FROM health_records WHERE id = ? AND patient_id = ?",
        (record_id, patient_id),
    ).fetchone()
    if record is None:
        return {}

    symptoms = conn.execute(
        "SELECT * FROM health_issues WHERE record_id = ? AND patient_id = ?",
        (record_id, patient_id),
    ).fetchall()
    medications = conn.execute(
        "SELECT * FROM medications WHERE record_id = ? AND patient_id = ?",
        (record_id, patient_id),
    ).fetchall()
    conditions = conn.execute(
        "SELECT * FROM medical_conditions WHERE record_id = ? AND patient_id = ?",
        (record_id, patient_id),
    ).fetchall()
    events = conn.execute(
        "SELECT * FROM health_events WHERE record_id = ? AND patient_id = ?",
        (record_id, patient_id),
    ).fetchall()
    meta = conn.execute(
        "SELECT * FROM record_extractions WHERE record_id = ? AND patient_id = ?",
        (record_id, patient_id),
    ).fetchone()

    missing = []
    additional = []
    extraction_status = "not_extracted"
    if meta:
        extraction_status = meta["status"]
        try:
            missing = json.loads(meta["missing_information"] or "[]")
            additional = json.loads(meta["additional_context"] or "[]")
        except Exception:
            pass

    # sqlite3.Row does not have a .get() method – convert to dict first
    record_dict = dict(record)
    recording_date = (
        record_dict.get("recording_date")
        or (record_dict.get("created_at") or "")[:10]
    )
    return {
        "id": record_dict["id"],
        "patient_id": record_dict["patient_id"],
        "original_transcript": record_dict["original_transcript"],
        "english_transcript": record_dict["english_transcript"],
        "detected_language": record_dict.get("detected_language") or "en",
        "recording_date": recording_date,
        "created_at": record_dict["created_at"],
        "extraction_status": extraction_status,
        "symptoms": [dict(s) for s in symptoms],
        "medications": [dict(m) for m in medications],
        "conditions": [dict(c) for c in conditions],
        "events": [dict(e) for e in events],
        "missing_information": missing,
        "additional_context": additional,
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_timeline(
    patient_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    keyword: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    """
    Return the patient's chronological health timeline.

    Args:
        patient_id: The authenticated patient's ID.
        start_date: Optional ISO date 'YYYY-MM-DD' (inclusive).
        end_date:   Optional ISO date 'YYYY-MM-DD' (inclusive).
        keyword:    Optional keyword to filter records (searched in transcripts).
        limit:      Max number of records to return.
        offset:     Pagination offset.

    Returns:
        {
            "total": int,
            "records": [detailed record dicts in chronological order]
        }
    """
    conn = get_db_connection()
    try:
        query = "SELECT id FROM health_records WHERE patient_id = ?"
        params: list = [patient_id]

        if start_date:
            query += (
                " AND (recording_date >= ?"
                " OR (recording_date IS NULL AND created_at >= ?))"
            )
            params.extend([start_date, start_date])

        if end_date:
            query += (
                " AND (recording_date <= ?"
                " OR (recording_date IS NULL AND created_at <= ?))"
            )
            params.extend([end_date, end_date])

        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            query += (
                " AND (english_transcript LIKE ?"
                " OR original_transcript LIKE ?)"
            )
            params.extend([kw, kw])

        # Count total
        count_row = conn.execute(
            query.replace("SELECT id", "SELECT COUNT(*)", 1), params
        ).fetchone()
        total = count_row[0] if count_row else 0

        # Paginated results
        query += " ORDER BY COALESCE(recording_date, created_at) ASC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = conn.execute(query, params).fetchall()
        record_ids = [r["id"] for r in rows]

        records = [_build_record_detail(conn, patient_id, rid) for rid in record_ids]

        return {
            "total": total,
            "records": records,
        }
    finally:
        conn.close()


def get_record_detail(patient_id: str, record_id: int) -> Optional[dict]:
    """Return full detail for one record, or None if not found / not owned."""
    conn = get_db_connection()
    try:
        detail = _build_record_detail(conn, patient_id, record_id)
        return detail if detail else None
    finally:
        conn.close()


def get_symptom_progression(patient_id: str, symptom_name: str) -> List[dict]:
    """
    Return all occurrences of a named symptom across all records,
    in chronological order, to track progression.
    """
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                hi.id, hi.record_id, hi.patient_id,
                hi.name, hi.status, hi.onset, hi.duration,
                hi.severity, hi.frequency, hi.pattern, hi.evidence,
                COALESCE(hr.recording_date, hr.created_at) AS visit_date
            FROM health_issues hi
            JOIN health_records hr ON hr.id = hi.record_id
            WHERE hi.patient_id = ?
              AND LOWER(hi.name) LIKE LOWER(?)
            ORDER BY visit_date ASC
            """,
            (patient_id, f"%{symptom_name}%"),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

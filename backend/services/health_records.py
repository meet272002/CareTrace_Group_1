"""
CareTrace – Health records persistence service.
"""

from typing import List, Optional

from backend.database import get_db_connection


def save_health_record(
    patient_id: str,
    original_transcript: str,
    english_transcript: str,
    detected_language: Optional[str] = "en",
    recording_date: Optional[str] = None,
) -> dict:
    """
    Save a patient's health record in the database.

    Args:
        patient_id:          The authenticated patient's ID.
        original_transcript: Transcript in the original language.
        english_transcript:  English version of the transcript.
        detected_language:   Language code ('en', 'hi', 'gu').
        recording_date:      ISO date string 'YYYY-MM-DD' (optional).

    Returns the saved record as a dict.
    """
    connection = get_db_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO health_records
                (patient_id, original_transcript, english_transcript,
                 detected_language, recording_date)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                original_transcript,
                english_transcript,
                detected_language or "en",
                recording_date,
            ),
        )
        connection.commit()

        row = connection.execute(
            "SELECT * FROM health_records WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return dict(row)
    finally:
        connection.close()


def get_patient_health_records(patient_id: str) -> List[dict]:
    """
    Retrieve all health records for a patient in reverse chronological order.
    ALWAYS enforces patient_id ownership.
    """
    connection = get_db_connection()
    try:
        records = connection.execute(
            """
            SELECT *
            FROM health_records
            WHERE patient_id = ?
            ORDER BY COALESCE(recording_date, created_at) DESC, id DESC
            """,
            (patient_id,),
        ).fetchall()
        return [dict(record) for record in records]
    finally:
        connection.close()


def get_health_record(patient_id: str, record_id: int) -> Optional[dict]:
    """Return a single health record if it belongs to the patient."""
    connection = get_db_connection()
    try:
        row = connection.execute(
            "SELECT * FROM health_records WHERE id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()

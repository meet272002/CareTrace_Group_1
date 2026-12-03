"""
CareTrace – Issues API routes (JWT-authenticated).
"""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth.dependencies import get_current_patient
from backend.database import get_db_connection
from backend.services.issues import (
    get_conditions,
    get_events,
    get_extraction_meta,
    get_health_issues,
    get_medications,
    process_record_extraction,
)

router = APIRouter()


@router.get("/issues")
def list_issues(patient: dict = Depends(get_current_patient)):
    """Return all extracted health issues for the authenticated patient."""
    try:
        patient_id = patient["id"]
        return {
            "status": "success",
            "patient_id": patient_id,
            "symptoms": get_health_issues(patient_id),
            "medications": get_medications(patient_id),
            "conditions": get_conditions(patient_id),
            "events": get_events(patient_id),
        }
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to retrieve issues: {error}",
        )


@router.get("/issues/record/{record_id}")
def issues_for_record(
    record_id: int,
    patient: dict = Depends(get_current_patient),
):
    """Return extracted issues for a specific record owned by the authenticated patient."""
    patient_id = patient["id"]
    # Ownership check
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id FROM health_records WHERE id=? AND patient_id=?",
            (record_id, patient_id),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")

    try:
        return {
            "record_id": record_id,
            "symptoms": get_health_issues(patient_id, record_id),
            "medications": get_medications(patient_id, record_id),
            "conditions": get_conditions(patient_id, record_id),
            "events": get_events(patient_id, record_id),
            "extraction_meta": get_extraction_meta(patient_id, record_id),
        }
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        )


@router.post("/issues/extract/{record_id}")
def extract_one(
    record_id: int,
    patient: dict = Depends(get_current_patient),
):
    """(Re-)run extraction for a single record owned by the authenticated patient."""
    patient_id = patient["id"]
    conn = get_db_connection()
    try:
        record = conn.execute(
            "SELECT * FROM health_records WHERE id=? AND patient_id=?",
            (record_id, patient_id),
        ).fetchone()
    finally:
        conn.close()

    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")

    try:
        extraction = process_record_extraction(
            patient_id=patient_id,
            record_id=record_id,
            english_transcript=record["english_transcript"],
            language=record["detected_language"] or "en",
        )
        return {
            "status": "success",
            "record_id": record_id,
            "symptoms_count": len(extraction.symptoms),
            "medications_count": len(extraction.medications),
            "conditions_count": len(extraction.medical_conditions),
            "events_count": len(extraction.health_events),
        }
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Extraction failed: {error}",
        )

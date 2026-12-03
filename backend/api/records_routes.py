"""
CareTrace – Health records API routes (JWT-authenticated).
"""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth.dependencies import get_current_patient
from backend.services.health_records import (
    get_patient_health_records,
    save_health_record,
)

router = APIRouter()


@router.post("/records", status_code=status.HTTP_201_CREATED)
def create_record(
    original_transcript: str,
    english_transcript: str,
    detected_language: str = "en",
    patient: dict = Depends(get_current_patient),
):
    """Create a health record for the authenticated patient (text input, no audio)."""
    try:
        saved = save_health_record(
            patient_id=patient["id"],
            original_transcript=original_transcript,
            english_transcript=english_transcript,
            detected_language=detected_language,
        )
        return {"status": "success", "message": "Health record saved.", "record": saved}
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to save health record: {error}",
        )


@router.get("/records")
def get_records(patient: dict = Depends(get_current_patient)):
    """Return all health records for the authenticated patient."""
    try:
        records = get_patient_health_records(patient["id"])
        return {
            "status": "success",
            "patient_id": patient["id"],
            "total_records": len(records),
            "records": records,
        }
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to retrieve health records: {error}",
        )

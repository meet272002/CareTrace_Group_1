"""
CareTrace – Timeline API routes.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.auth.dependencies import get_current_patient
from backend.services.timeline import get_record_detail, get_symptom_progression, get_timeline

router = APIRouter(prefix="/timeline", tags=["Timeline"])


@router.get("")
def list_timeline(
    start_date: Optional[str] = Query(default=None, description="YYYY-MM-DD"),
    end_date: Optional[str] = Query(default=None, description="YYYY-MM-DD"),
    keyword: Optional[str] = Query(default=None, description="Search keyword in transcripts"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    patient: dict = Depends(get_current_patient),
):
    """Return the authenticated patient's chronological health timeline."""
    try:
        result = get_timeline(
            patient_id=patient["id"],
            start_date=start_date,
            end_date=end_date,
            keyword=keyword,
            limit=limit,
            offset=offset,
        )
        return result
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/record/{record_id}")
def get_record(
    record_id: int,
    patient: dict = Depends(get_current_patient),
):
    """Return full detail for a single health record."""
    detail = get_record_detail(patient["id"], record_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")
    return detail


@router.get("/symptom/{symptom_name}")
def symptom_progression(
    symptom_name: str,
    patient: dict = Depends(get_current_patient),
):
    """Return all occurrences of a symptom across time, for progression tracking."""
    try:
        rows = get_symptom_progression(patient["id"], symptom_name)
        return {"symptom": symptom_name, "occurrences": rows}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))

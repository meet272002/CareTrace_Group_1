"""
CareTrace – Summary API routes.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel

from backend.auth.dependencies import get_current_patient
from backend.services.summary import (
    generate_patient_summary,
    generate_record_summary,
    get_cached_record_summary,
    get_patient_summary_history,
)
from backend.services.pdf_export import generate_pdf

router = APIRouter(prefix="/summary", tags=["Summary"])


class RecordSummaryRequest(BaseModel):
    record_id: int
    language: str = "en"
    force_regenerate: bool = False


class PatientSummaryRequest(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    language: str = "en"


@router.post("/record")
def summarize_record(
    payload: RecordSummaryRequest,
    patient: dict = Depends(get_current_patient),
):
    """Generate (or return cached) summary for a single health record."""
    try:
        # Check cache first unless force_regenerate
        if not payload.force_regenerate:
            cached = get_cached_record_summary(
                patient["id"], payload.record_id, payload.language
            )
            if cached:
                return {"summary": cached, "source": "cache"}

        summary = generate_record_summary(
            patient_id=patient["id"],
            record_id=payload.record_id,
            language=payload.language,
        )
        return {"summary": summary, "source": "generated"}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/record/pdf")
def summarize_record_pdf(
    payload: RecordSummaryRequest,
    patient: dict = Depends(get_current_patient),
):
    """Generate record summary and return as PDF download."""
    try:
        cached = None if payload.force_regenerate else get_cached_record_summary(
            patient["id"], payload.record_id, payload.language
        )
        summary = cached or generate_record_summary(
            patient_id=patient["id"],
            record_id=payload.record_id,
            language=payload.language,
        )
        pdf_bytes = generate_pdf(
            title=f"Health Record #{payload.record_id} Summary",
            content=summary,
            patient_name=patient.get("name", "Patient"),
            language=payload.language,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=record_{payload.record_id}_summary.pdf"},
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/patient")
def summarize_patient(
    payload: PatientSummaryRequest,
    patient: dict = Depends(get_current_patient),
):
    """Generate an overall patient health summary across multiple records."""
    try:
        summary = generate_patient_summary(
            patient_id=patient["id"],
            start_date=payload.start_date,
            end_date=payload.end_date,
            language=payload.language,
        )
        return {"summary": summary}
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/patient/pdf")
def summarize_patient_pdf(
    payload: PatientSummaryRequest,
    patient: dict = Depends(get_current_patient),
):
    """Generate patient summary and return as PDF download."""
    try:
        summary = generate_patient_summary(
            patient_id=patient["id"],
            start_date=payload.start_date,
            end_date=payload.end_date,
            language=payload.language,
        )
        pdf_bytes = generate_pdf(
            title="Overall Health Summary",
            content=summary,
            patient_name=patient.get("name", "Patient"),
            language=payload.language,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=patient_summary.pdf"},
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/history")
def summary_history(patient: dict = Depends(get_current_patient)):
    """List previously generated patient-level summaries."""
    try:
        history = get_patient_summary_history(patient["id"])
        return {"summaries": history}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))

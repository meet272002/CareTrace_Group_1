"""
CareTrace – Appointment preparation API routes.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel

from backend.auth.dependencies import get_current_patient
from backend.services.appointment import generate_appointment_report
from backend.services.pdf_export import generate_pdf

router = APIRouter(prefix="/appointment", tags=["Appointment Preparation"])


class AppointmentReportRequest(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    language: str = "en"


@router.post("/report")
def create_report(
    payload: AppointmentReportRequest,
    patient: dict = Depends(get_current_patient),
):
    """Generate a pre-appointment health summary report."""
    try:
        report = generate_appointment_report(
            patient_id=patient["id"],
            start_date=payload.start_date,
            end_date=payload.end_date,
            language=payload.language,
            patient_name=patient.get("name", "Patient"),
        )
        return {"report": report}
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/report/pdf")
def download_report_pdf(
    payload: AppointmentReportRequest,
    patient: dict = Depends(get_current_patient),
):
    """Generate and download the appointment report as PDF."""
    try:
        report = generate_appointment_report(
            patient_id=patient["id"],
            start_date=payload.start_date,
            end_date=payload.end_date,
            language=payload.language,
            patient_name=patient.get("name", "Patient"),
        )
        pdf_bytes = generate_pdf(
            title="Pre-Appointment Health Report",
            content=report,
            patient_name=patient.get("name", "Patient"),
            language=payload.language,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=appointment_report.pdf"
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))

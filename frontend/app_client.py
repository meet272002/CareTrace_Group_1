"""
CareTrace – Streamlit API client.

Provides a typed, error-aware interface to the FastAPI backend.
Stores the JWT token in Streamlit session_state.
"""

from __future__ import annotations

import logging
from typing import Any, BinaryIO, Optional

import requests
import streamlit as st

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_URL = "http://127.0.0.1:8000/api/v1"
TIMEOUT_UPLOAD = 300   # seconds – audio upload + processing
TIMEOUT_AI = 300       # seconds – AI generation (summaries, appointment)
TIMEOUT_FAST = 10      # seconds – quick reads


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def _token() -> Optional[str]:
    return st.session_state.get("auth_token")


def _headers() -> dict:
    token = _token()
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _get(path: str, params: dict = None, timeout: int = TIMEOUT_FAST) -> Optional[Any]:
    try:
        r = requests.get(f"{BASE_URL}{path}", headers=_headers(), params=params, timeout=timeout)
        if r.status_code == 200:
            return r.json()
        logger.warning("GET %s → %s: %s", path, r.status_code, r.text[:200])
        return None
    except requests.RequestException as exc:
        logger.error("GET %s failed: %s", path, exc)
        return None


def _post(path: str, json: dict = None, timeout: int = TIMEOUT_AI) -> Optional[Any]:
    try:
        r = requests.post(f"{BASE_URL}{path}", headers=_headers(), json=json, timeout=timeout)
        if r.status_code in (200, 201):
            return r.json()
        logger.warning("POST %s → %s: %s", path, r.status_code, r.text[:200])
        return {"error": r.json().get("detail", r.text) if r.text else "Unknown error"}
    except requests.RequestException as exc:
        logger.error("POST %s failed: %s", path, exc)
        return {"error": str(exc)}


def _post_raw(path: str, json: dict = None, timeout: int = TIMEOUT_AI) -> Optional[bytes]:
    """Return raw bytes (for PDF downloads)."""
    try:
        r = requests.post(f"{BASE_URL}{path}", headers=_headers(), json=json, timeout=timeout)
        if r.status_code == 200:
            return r.content
        return None
    except requests.RequestException as exc:
        logger.error("POST_RAW %s failed: %s", path, exc)
        return None


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def register(name: str, email: str, password: str, mobile: str = "") -> dict:
    """Register a new patient account."""
    payload = {"name": name, "email": email, "password": password}
    if mobile:
        payload["mobile"] = mobile
    try:
        r = requests.post(
            f"{BASE_URL}/auth/register", json=payload, timeout=TIMEOUT_FAST
        )
        if r.status_code == 201:
            return {"success": True, "data": r.json()}
        return {"success": False, "error": r.json().get("detail", r.text)}
    except requests.RequestException as exc:
        return {"success": False, "error": str(exc)}


def login(email: str, password: str) -> dict:
    """Authenticate and store the JWT token in session_state."""
    try:
        r = requests.post(
            f"{BASE_URL}/auth/login",
            json={"email": email, "password": password},
            timeout=TIMEOUT_FAST,
        )
        if r.status_code == 200:
            data = r.json()
            st.session_state["auth_token"] = data["access_token"]
            st.session_state["patient_id"] = data["patient_id"]
            st.session_state["patient_name"] = data["name"]
            return {"success": True, "data": data}
        return {"success": False, "error": r.json().get("detail", r.text)}
    except requests.RequestException as exc:
        return {"success": False, "error": str(exc)}


def logout():
    """Clear authentication state."""
    for key in ("auth_token", "patient_id", "patient_name"):
        st.session_state.pop(key, None)


def is_authenticated() -> bool:
    return bool(st.session_state.get("auth_token"))


def get_me() -> Optional[dict]:
    return _get("/auth/me")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

def health_check() -> bool:
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Transcription / recording
# ---------------------------------------------------------------------------

def transcribe_audio(
    audio_bytes: bytes,
    filename: str,
    language: str,
    mime_type: str = "audio/wav",
) -> dict:
    """
    Upload audio and transcribe + extract health information.

    Args:
        audio_bytes: Raw audio content (WAV, WebM, OGG, MP3, etc.).
        filename:    Original filename with extension (e.g. "recording.webm").
        language:    BCP-47 code: 'en', 'hi', or 'gu'.
        mime_type:   MIME type of the audio. Defaults to 'audio/wav'.
                     Pass 'audio/webm' for live browser recordings.

    Returns the API response dict or an error dict.
    """
    try:
        r = requests.post(
            f"{BASE_URL}/transcribe",
            headers=_headers(),
            params={"language": language},
            files={"audio": (filename, audio_bytes, mime_type)},
            timeout=TIMEOUT_UPLOAD,
        )
        if r.status_code == 200:
            return {"success": True, **r.json()}
        return {"success": False, "error": r.json().get("detail", r.text)}
    except requests.RequestException as exc:
        return {"success": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------

def get_records() -> list:
    result = _get("/records")
    return result.get("records", []) if result else []


# ---------------------------------------------------------------------------
# Issues
# ---------------------------------------------------------------------------

def get_all_issues() -> dict:
    return _get("/issues") or {}


def get_record_issues(record_id: int) -> dict:
    return _get(f"/issues/record/{record_id}") or {}


def trigger_extraction(record_id: int) -> dict:
    return _post(f"/issues/extract/{record_id}") or {}


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------

def get_timeline(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    keyword: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    params = {"limit": limit, "offset": offset}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if keyword:
        params["keyword"] = keyword
    return _get("/timeline", params=params) or {"total": 0, "records": []}


def get_record_detail(record_id: int) -> Optional[dict]:
    return _get(f"/timeline/record/{record_id}")


def get_symptom_progression(symptom_name: str) -> dict:
    return _get(f"/timeline/symptom/{symptom_name}") or {}


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def generate_record_summary(
    record_id: int,
    language: str = "en",
    force_regenerate: bool = False,
) -> Optional[str]:
    result = _post(
        "/summary/record",
        json={"record_id": record_id, "language": language, "force_regenerate": force_regenerate},
    )
    if result and "summary" in result:
        return result["summary"]
    return result.get("error") if result else None


def generate_patient_summary(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    language: str = "en",
) -> Optional[str]:
    result = _post(
        "/summary/patient",
        json={"start_date": start_date, "end_date": end_date, "language": language},
    )
    if result and "summary" in result:
        return result["summary"]
    return result.get("error") if result else None


def download_record_summary_pdf(record_id: int, language: str = "en") -> Optional[bytes]:
    return _post_raw(
        "/summary/record/pdf",
        json={"record_id": record_id, "language": language, "force_regenerate": False},
    )


def download_patient_summary_pdf(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    language: str = "en",
) -> Optional[bytes]:
    return _post_raw(
        "/summary/patient/pdf",
        json={"start_date": start_date, "end_date": end_date, "language": language},
    )


# ---------------------------------------------------------------------------
# Appointment preparation
# ---------------------------------------------------------------------------

def generate_appointment_report(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    language: str = "en",
) -> Optional[str]:
    result = _post(
        "/appointment/report",
        json={"start_date": start_date, "end_date": end_date, "language": language},
    )
    if result and "report" in result:
        return result["report"]
    return result.get("error") if result else None


def download_appointment_pdf(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    language: str = "en",
) -> Optional[bytes]:
    return _post_raw(
        "/appointment/report/pdf",
        json={"start_date": start_date, "end_date": end_date, "language": language},
    )

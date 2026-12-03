"""
CareTrace – FastAPI dependency: resolve the authenticated patient from Bearer token.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.auth.auth import decode_access_token
from backend.services.auth_service import get_patient_by_id

_bearer = HTTPBearer()


def get_current_patient(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """
    FastAPI dependency that extracts and validates the JWT Bearer token.

    Returns the patient row dict on success.
    Raises HTTP 401 for any auth failure.
    """
    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    patient_id: str | None = payload.get("sub")
    if not patient_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    patient = get_patient_by_id(patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Patient account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return patient

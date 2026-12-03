"""
CareTrace – Authentication API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth.auth import create_access_token
from backend.auth.dependencies import get_current_patient
from backend.schemas.auth import PatientLogin, PatientProfile, PatientRegister, Token
from backend.services.auth_service import authenticate_patient, register_patient

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=PatientProfile, status_code=status.HTTP_201_CREATED)
def register(payload: PatientRegister):
    """Register a new patient account."""
    try:
        patient = register_patient(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            mobile=payload.mobile,
        )
        return PatientProfile(**patient)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Registration failed: {exc}")


@router.post("/login", response_model=Token)
def login(payload: PatientLogin):
    """Authenticate a patient and return a JWT."""
    patient = authenticate_patient(payload.email, payload.password)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token({"sub": patient["id"]})
    return Token(
        access_token=token,
        patient_id=patient["id"],
        name=patient["name"],
    )


@router.get("/me", response_model=PatientProfile)
def get_me(patient: dict = Depends(get_current_patient)):
    """Return the authenticated patient's profile."""
    return PatientProfile(**patient)

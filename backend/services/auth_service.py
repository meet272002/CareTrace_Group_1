"""
CareTrace – Authentication service layer.
"""

import uuid
from typing import Optional

from backend.auth.auth import hash_password, verify_password
from backend.database import get_db_connection


def register_patient(
    name: str,
    email: str,
    password: str,
    mobile: Optional[str] = None,
) -> dict:
    """
    Register a new patient.

    Returns the new patient row dict.
    Raises ValueError if the email is already registered.
    """
    conn = get_db_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM patients WHERE email = ?", (email.lower(),)
        ).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")

        patient_id = str(uuid.uuid4())
        hashed = hash_password(password)

        conn.execute(
            """
            INSERT INTO patients (id, name, email, mobile, password_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            (patient_id, name.strip(), email.lower(), mobile, hashed),
        )
        conn.commit()

        row = conn.execute(
            "SELECT id, name, email, mobile, created_at FROM patients WHERE id = ?",
            (patient_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def authenticate_patient(email: str, password: str) -> Optional[dict]:
    """
    Verify email + password.

    Returns the patient row dict on success, or None on failure.
    Does NOT reveal whether the email exists (timing-safe).
    """
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM patients WHERE email = ?", (email.lower(),)
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        # Still run bcrypt to prevent timing attacks
        verify_password("dummy", "$2b$12$aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
        return None

    patient = dict(row)
    if not verify_password(password, patient["password_hash"]):
        return None

    return patient


def get_patient_by_id(patient_id: str) -> Optional[dict]:
    """Return patient row dict by ID, or None if not found."""
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id, name, email, mobile, created_at FROM patients WHERE id = ?",
            (patient_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_patient_by_email(email: str) -> Optional[dict]:
    """Return patient row dict by email, or None if not found."""
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id, name, email, mobile, created_at FROM patients WHERE email = ?",
            (email.lower(),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

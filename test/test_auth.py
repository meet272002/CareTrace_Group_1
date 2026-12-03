"""
CareTrace – Auth service tests.

Tests registration, login, duplicate email detection, password verification,
and JWT token creation/decoding.
"""

import uuid
import pytest

from backend.database import initialize_all_tables
from backend.services.auth_service import (
    authenticate_patient,
    get_patient_by_email,
    get_patient_by_id,
    register_patient,
)
from backend.auth.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


@pytest.fixture(autouse=True)
def setup_db():
    """Ensure all tables exist before each test."""
    initialize_all_tables()


def _unique_email() -> str:
    return f"test_{uuid.uuid4().hex[:8]}@caretrace-test.example"


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

class TestPasswordHashing:
    def test_hash_is_different_from_plain(self):
        plain = "SecurePass123!"
        hashed = hash_password(plain)
        assert hashed != plain

    def test_verify_correct_password(self):
        plain = "MySecret99"
        hashed = hash_password(plain)
        assert verify_password(plain, hashed) is True

    def test_reject_wrong_password(self):
        hashed = hash_password("correct_horse")
        assert verify_password("wrong_horse", hashed) is False

    def test_different_hashes_for_same_password(self):
        plain = "same_password"
        h1 = hash_password(plain)
        h2 = hash_password(plain)
        assert h1 != h2  # bcrypt uses random salt


# ---------------------------------------------------------------------------
# JWT
# ---------------------------------------------------------------------------

class TestJWT:
    def test_create_and_decode_token(self):
        token = create_access_token({"sub": "patient-123"})
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "patient-123"

    def test_invalid_token_returns_none(self):
        result = decode_access_token("not.a.valid.token")
        assert result is None

    def test_tampered_token_returns_none(self):
        token = create_access_token({"sub": "patient-999"})
        tampered = token[:-5] + "XXXXX"
        assert decode_access_token(tampered) is None


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

class TestRegistration:
    def test_register_new_patient(self):
        email = _unique_email()
        patient = register_patient("Test User", email, "Password123")
        assert patient["email"] == email.lower()
        assert "id" in patient
        assert "password_hash" not in patient  # never returned

    def test_duplicate_email_raises(self):
        email = _unique_email()
        register_patient("User A", email, "Password123")
        with pytest.raises(ValueError, match="already exists"):
            register_patient("User B", email, "Password456")

    def test_email_stored_lowercase(self):
        email = _unique_email().upper()
        patient = register_patient("Upper User", email, "Password123")
        assert patient["email"] == email.lower()


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

class TestAuthentication:
    def test_correct_credentials(self):
        email = _unique_email()
        register_patient("Auth User", email, "CorrectPass1")
        patient = authenticate_patient(email, "CorrectPass1")
        assert patient is not None
        assert patient["email"] == email.lower()

    def test_wrong_password_returns_none(self):
        email = _unique_email()
        register_patient("Wrong Pass", email, "RightPass99")
        result = authenticate_patient(email, "WrongPass00")
        assert result is None

    def test_nonexistent_email_returns_none(self):
        result = authenticate_patient("nonexistent@nowhere.test", "anypassword")
        assert result is None


# ---------------------------------------------------------------------------
# Lookup
# ---------------------------------------------------------------------------

class TestPatientLookup:
    def test_get_by_id(self):
        email = _unique_email()
        patient = register_patient("Lookup User", email, "LookupPass1")
        found = get_patient_by_id(patient["id"])
        assert found is not None
        assert found["id"] == patient["id"]

    def test_get_by_email(self):
        email = _unique_email()
        register_patient("Email User", email, "EmailPass1")
        found = get_patient_by_email(email)
        assert found is not None
        assert found["email"] == email.lower()

    def test_missing_id_returns_none(self):
        assert get_patient_by_id("nonexistent-id") is None

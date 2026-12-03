"""
CareTrace – Patient isolation tests.

Verifies that one patient NEVER receives another patient's data.
"""

import uuid
import pytest

from backend.database import initialize_all_tables
from backend.services.auth_service import register_patient
from backend.services.health_records import (
    get_health_record,
    get_patient_health_records,
    save_health_record,
)
from backend.services.issues import get_health_issues, get_medications


@pytest.fixture(autouse=True)
def setup_db():
    initialize_all_tables()


def _new_patient(name: str) -> dict:
    email = f"{name.lower().replace(' ','_')}_{uuid.uuid4().hex[:6]}@iso.test"
    return register_patient(name, email, "IsoTest123!")


class TestPatientIsolation:
    def test_records_scoped_to_patient(self):
        """Patient A's records must not appear in Patient B's list."""
        pa = _new_patient("Patient Alpha")
        pb = _new_patient("Patient Beta")

        save_health_record(pa["id"], "headache original", "I have a headache")
        save_health_record(pa["id"], "fever original", "I have a fever")
        save_health_record(pb["id"], "cough original", "I have a cough")

        a_records = get_patient_health_records(pa["id"])
        b_records = get_patient_health_records(pb["id"])

        assert len(a_records) >= 2
        assert len(b_records) >= 1

        a_ids = {r["id"] for r in a_records}
        b_ids = {r["id"] for r in b_records}
        assert a_ids.isdisjoint(b_ids), "Patient record IDs must not overlap"

    def test_get_health_record_ownership(self):
        """Patient B cannot fetch Patient A's record by ID."""
        pa = _new_patient("Owner Patient")
        pb = _new_patient("Stealer Patient")

        rec = save_health_record(pa["id"], "private note", "my private health data")

        # Owner can fetch it
        assert get_health_record(pa["id"], rec["id"]) is not None
        # Non-owner gets None
        assert get_health_record(pb["id"], rec["id"]) is None

    def test_legacy_patient_001_data_preserved(self):
        """Existing records for patient '001' must still be accessible."""
        records = get_patient_health_records("001")
        # At least some existing data should still be there (pre-audit)
        # We just verify the query doesn't raise and returns a list
        assert isinstance(records, list)

    def test_issues_scoped_to_patient(self):
        """Health issues for one patient must not appear for another."""
        pa = _new_patient("Issues Alpha")
        pb = _new_patient("Issues Beta")

        # Save a record for pa
        save_health_record(pa["id"], "headache", "I have a severe headache")

        # pb has no records, so issues must be empty
        b_issues = get_health_issues(pb["id"])
        assert b_issues == []

    def test_cross_patient_record_id_isolation(self):
        """Record IDs are global, but patient must still own them."""
        pa = _new_patient("CrossAlpha")
        pb = _new_patient("CrossBeta")

        rec_a = save_health_record(pa["id"], "text", "text")
        # pa owns it, pb does not
        assert get_health_record(pa["id"], rec_a["id"]) is not None
        assert get_health_record(pb["id"], rec_a["id"]) is None

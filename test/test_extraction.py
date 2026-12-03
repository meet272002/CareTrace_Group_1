"""
Tests for the health information extraction service.

These tests are unit tests that mock the AI provider so they run
without requiring Ollama or Gemini to be available.
"""

import json
import pytest
from unittest.mock import patch, MagicMock

from backend.schemas.health import (
    HealthExtractionResponse,
    Symptom,
    Medication,
    MedicalCondition,
    HealthEvent,
    LifestylePrecaution,
)
from backend.services.extraction import extract_health_information


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_mock_provider(json_response: str):
    """Return a mock HybridAIProvider that returns the given JSON string."""
    mock = MagicMock()
    mock.generate_json.return_value = json_response
    return mock


def _minimal_extraction(**kwargs) -> dict:
    """Return a minimal valid HealthExtractionResponse dict."""
    defaults = {
        "language": "en",
        "symptoms": [],
        "medications": [],
        "medical_conditions": [],
        "health_events": [],
        "lifestyle_precautions": [],
        "additional_context": [],
        "missing_information": [],
    }
    defaults.update(kwargs)
    return defaults


# ---------------------------------------------------------------------------
# Schema validation tests (no AI call needed)
# ---------------------------------------------------------------------------

class TestHealthExtractionResponseSchema:
    def test_empty_extraction_is_valid(self):
        data = _minimal_extraction()
        result = HealthExtractionResponse.model_validate(data)
        assert result.symptoms == []
        assert result.medications == []
        assert result.language == "en"

    def test_symptom_with_all_fields(self):
        symptom = Symptom(
            name="headache",
            status="present",
            severity="severe",
            onset="2 days ago",
            duration="2 days",
            frequency="constant",
            pattern="worse in the morning",
            evidence="I have a severe headache since 2 days",
        )
        assert symptom.name == "headache"
        assert symptom.status == "present"
        assert symptom.severity == "severe"

    def test_symptom_minimal_fields(self):
        """Evidence is required; other optional fields default to None."""
        symptom = Symptom(name="fever", status="present", evidence="I have fever")
        assert symptom.name == "fever"
        assert symptom.severity is None
        assert symptom.duration is None

    def test_symptom_absent_status(self):
        symptom = Symptom(name="fever", status="absent", evidence="I do not have fever")
        assert symptom.status == "absent"

    def test_medication_schema(self):
        """Medication uses medication_name (not name) as the primary key."""
        med = Medication(
            medication_name="paracetamol",
            frequency="twice daily",
            duration="3 days",
            purpose="fever",
            evidence="I am taking paracetamol twice a day",
        )
        assert med.medication_name == "paracetamol"

    def test_medical_condition_schema(self):
        """MedicalCondition uses condition_name (not name) as the primary key."""
        cond = MedicalCondition(
            condition_name="diabetes",
            status="current",
            evidence="I have diabetes for 5 years",
        )
        assert cond.condition_name == "diabetes"
        assert cond.status == "current"

    def test_health_event_schema(self):
        """HealthEvent uses event_date (not date)."""
        event = HealthEvent(
            event_type="doctor_visit",
            description="Visited GP",
            event_date="2024-01-15",
            evidence="I went to the doctor last week",
        )
        assert event.event_type == "doctor_visit"
        assert event.event_date == "2024-01-15"

    def test_lifestyle_precaution_schema(self):
        lp = LifestylePrecaution(
            category="diet",
            description="Avoiding spicy food",
            evidence="I stopped eating spicy food",
        )
        assert lp.category == "diet"


# ---------------------------------------------------------------------------
# Extraction service tests with mocked AI
# ---------------------------------------------------------------------------

class TestExtractionService:
    def test_empty_transcript_raises_value_error(self):
        with pytest.raises(ValueError, match="empty"):
            extract_health_information("")

    def test_whitespace_only_transcript_raises(self):
        with pytest.raises(ValueError, match="empty"):
            extract_health_information("   \n\t  ")

    def test_successful_extraction_with_symptoms(self):
        response_json = json.dumps(_minimal_extraction(
            symptoms=[
                {
                    "name": "headache",
                    "status": "present",
                    "severity": "mild",
                    "evidence": "I have a mild headache",
                }
            ],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information("I have a mild headache.")

        assert isinstance(result, HealthExtractionResponse)
        assert len(result.symptoms) == 1
        assert result.symptoms[0].name == "headache"
        assert result.symptoms[0].severity == "mild"

    def test_extraction_with_medication(self):
        response_json = json.dumps(_minimal_extraction(
            medications=[
                {
                    "medication_name": "ibuprofen",
                    "frequency": "once",
                    "purpose": "pain",
                    "evidence": "I took ibuprofen for pain",
                }
            ],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information("I took ibuprofen for pain.")

        assert len(result.medications) == 1
        assert result.medications[0].medication_name == "ibuprofen"

    def test_extraction_absent_symptom(self):
        """Negated symptoms should be extracted with status='absent'."""
        response_json = json.dumps(_minimal_extraction(
            symptoms=[
                {
                    "name": "fever",
                    "status": "absent",
                    "evidence": "I do not have a fever",
                }
            ],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information("I do not have a fever.")

        assert result.symptoms[0].status == "absent"

    def test_extraction_with_condition_and_event(self):
        response_json = json.dumps(_minimal_extraction(
            medical_conditions=[
                {
                    "condition_name": "hypertension",
                    "status": "current",
                    "evidence": "I have hypertension",
                }
            ],
            health_events=[
                {
                    "event_type": "doctor_visit",
                    "description": "GP visit",
                    "evidence": "I went to the doctor",
                }
            ],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information("I have hypertension. I went to the doctor.")

        assert len(result.medical_conditions) == 1
        assert result.medical_conditions[0].condition_name == "hypertension"
        assert len(result.health_events) == 1

    def test_extraction_passes_language_to_provider(self):
        response_json = json.dumps(_minimal_extraction(language="hi"))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_provider = _make_mock_provider(response_json)
            mock_get.return_value = mock_provider
            extract_health_information("मुझे सिरदर्द है।", language="hi")

        call_kwargs = mock_provider.generate_json.call_args
        # user_prompt is the second positional or keyword argument
        user_prompt = (
            call_kwargs.kwargs.get("user_prompt")
            or (call_kwargs.args[1] if len(call_kwargs.args) > 1 else "")
        )
        assert "hi" in user_prompt

    def test_extraction_with_missing_information(self):
        response_json = json.dumps(_minimal_extraction(
            symptoms=[{"name": "headache", "status": "present", "evidence": "headache"}],
            missing_information=["severity of headache not stated"],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information("I have a headache.")

        assert len(result.missing_information) == 1
        assert "severity" in result.missing_information[0]

    def test_multiple_symptoms_extracted_separately(self):
        """Different symptoms must not be merged."""
        response_json = json.dumps(_minimal_extraction(
            symptoms=[
                {"name": "headache", "status": "present", "evidence": "headache"},
                {"name": "stomach pain", "status": "present", "evidence": "stomach pain"},
                {"name": "fever", "status": "present", "evidence": "fever"},
            ],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information(
                "I have a headache, stomach pain, and fever."
            )

        assert len(result.symptoms) == 3
        names = {s.name for s in result.symptoms}
        assert "headache" in names
        assert "stomach pain" in names
        assert "fever" in names

    def test_ai_provider_error_propagates(self):
        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_provider = MagicMock()
            mock_provider.generate_json.side_effect = RuntimeError("AI unavailable")
            mock_get.return_value = mock_provider

            with pytest.raises(RuntimeError, match="AI unavailable"):
                extract_health_information("I feel unwell.")

    def test_lifestyle_precaution_extracted(self):
        response_json = json.dumps(_minimal_extraction(
            lifestyle_precautions=[
                {
                    "category": "diet",
                    "description": "Avoiding spicy food",
                    "evidence": "I stopped eating spicy food",
                }
            ],
        ))

        with patch("backend.services.extraction.get_ai_provider") as mock_get:
            mock_get.return_value = _make_mock_provider(response_json)
            result = extract_health_information("I stopped eating spicy food.")

        assert len(result.lifestyle_precautions) == 1
        assert result.lifestyle_precautions[0].category == "diet"

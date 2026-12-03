"""
CareTrace – Pydantic schemas for health information.

Covers symptoms, medications, medical conditions, health events,
lifestyle information, and the full extraction response.
"""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    service: str


# ---------------------------------------------------------------------------
# Symptom
# ---------------------------------------------------------------------------

class Symptom(BaseModel):
    name: str = Field(description="Normalized English name of the symptom")
    body_part: Optional[str] = Field(
        default=None, description="Body part or region affected, if stated"
    )
    onset: Optional[str] = Field(
        default=None, description="When the symptom started, as reported by the patient"
    )
    duration: Optional[str] = Field(
        default=None, description="How long the symptom has lasted, as reported"
    )
    severity: Optional[str] = Field(
        default=None, description="Severity level, only if explicitly stated"
    )
    frequency: Optional[str] = Field(
        default=None, description="How often the symptom occurs, if stated"
    )
    pattern: Optional[str] = Field(
        default=None, description="How the symptom changes over time (e.g., worse at night)"
    )
    status: Literal["present", "absent", "unclear"] = Field(
        default="unclear", description="Whether the symptom is present, absent, or unclear"
    )
    evidence: str = Field(
        description="Exact phrase from the transcript supporting this symptom"
    )


# ---------------------------------------------------------------------------
# Medication
# ---------------------------------------------------------------------------

class Medication(BaseModel):
    medication_name: str = Field(description="Name of the medication as mentioned")
    purpose: Optional[str] = Field(
        default=None, description="Purpose if explicitly stated by the patient"
    )
    frequency: Optional[str] = Field(
        default=None, description="Dosing frequency if explicitly stated"
    )
    duration: Optional[str] = Field(
        default=None, description="Duration of use if explicitly stated"
    )
    evidence: Optional[str] = Field(
        default=None, description="Transcript phrase supporting this medication mention"
    )


# ---------------------------------------------------------------------------
# Medical Condition
# ---------------------------------------------------------------------------

class MedicalCondition(BaseModel):
    condition_name: str = Field(description="Name of the condition as reported by the patient")
    status: Literal["current", "historical", "uncertain"] = Field(
        default="uncertain",
        description="Whether this is a current, past, or uncertain condition"
    )
    evidence: Optional[str] = Field(
        default=None, description="Transcript phrase supporting this condition mention"
    )


# ---------------------------------------------------------------------------
# Health Event
# ---------------------------------------------------------------------------

class HealthEvent(BaseModel):
    event_type: str = Field(
        description="Type: improvement, worsening, diagnosis, test, procedure, visit, other"
    )
    event_date: Optional[str] = Field(
        default=None, description="Date of the event as stated by the patient"
    )
    description: str = Field(description="Brief description of the event")
    evidence: Optional[str] = Field(
        default=None, description="Transcript phrase supporting this event"
    )


# ---------------------------------------------------------------------------
# Lifestyle & Precaution
# ---------------------------------------------------------------------------

class LifestylePrecaution(BaseModel):
    category: str = Field(
        description="Category: diet, sleep, exercise, precaution, other"
    )
    description: str = Field(description="Description of the lifestyle item or precaution")
    evidence: Optional[str] = Field(default=None)


# ---------------------------------------------------------------------------
# Full extraction response
# ---------------------------------------------------------------------------

class HealthExtractionResponse(BaseModel):
    language: str = Field(description="Language of the input transcript")

    symptoms: List[Symptom] = Field(
        default_factory=list,
        description="All symptoms explicitly mentioned by the patient"
    )
    medications: List[Medication] = Field(
        default_factory=list,
        description="Medications mentioned by name"
    )
    medical_conditions: List[MedicalCondition] = Field(
        default_factory=list,
        description="Pre-existing or reported medical conditions"
    )
    health_events: List[HealthEvent] = Field(
        default_factory=list,
        description="Notable health events mentioned (improvements, worsenings, visits, etc.)"
    )
    lifestyle_precautions: List[LifestylePrecaution] = Field(
        default_factory=list,
        description="Diet, sleep, exercise, or precaution information mentioned"
    )
    additional_context: List[str] = Field(
        default_factory=list,
        description="Other relevant context not covered by the above categories"
    )
    missing_information: List[str] = Field(
        default_factory=list,
        description="Useful information that the patient did NOT provide"
    )
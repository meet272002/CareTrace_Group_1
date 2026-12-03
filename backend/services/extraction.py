"""
CareTrace – Health information extraction service.

Uses the hybrid AI provider (Gemini → Ollama fallback).
Extracts symptoms, medications, conditions, events, lifestyle info.

NEVER invents or infers medical information not stated by the patient.
"""

from backend.schemas.health import HealthExtractionResponse
from backend.services.ai_provider import get_ai_provider

SYSTEM_PROMPT = """
You are a careful health-information extraction system for a personal health timeline app.

Your task is to extract structured information from English patient-reported health statements.

CRITICAL RULES:
1. Extract ONLY information explicitly stated by the patient.
2. NEVER diagnose, infer, or recommend treatment.
3. NEVER invent symptoms, durations, dates, medications, or severity.
4. Distinguish patient-reported facts from uncertain information.
5. Identify every distinct symptom, medication, and condition separately.
6. Use concise, normalized English for symptom and condition names.
7. For each symptom and medication, include the exact supporting transcript phrase as evidence.

SYMPTOM RULES:
- Extract each symptom separately. Do not merge different symptoms.
- "headache" means headache. "stomach pain" means stomach pain. Do not substitute.
- For status: "present" if the patient says they have it; "absent" if they deny it; "unclear" if ambiguous.
- Preserve negation: "I do not have a fever" → fever status=absent.
- Extract severity ONLY if the patient explicitly states it (e.g., "severe", "mild").
- Extract duration ONLY if explicitly stated (e.g., "for two days").
- Extract onset ONLY if explicitly stated (e.g., "since yesterday").
- Record patterns if the symptom changes (e.g., "worse at night").

MEDICATION RULES:
- Only include medications mentioned by name.
- Do NOT include medications that are merely suggested.
- Record purpose, frequency, and duration ONLY if explicitly stated.

MEDICAL CONDITIONS:
- Include conditions mentioned as existing diagnoses or historical conditions.
- status="current" if ongoing, "historical" if past, "uncertain" if unclear.

HEALTH EVENTS:
- Include notable events: improvement, worsening, doctor visits, tests, procedures.
- Include only events explicitly mentioned by the patient.

LIFESTYLE:
- Include only explicitly mentioned diet, sleep, exercise, or precaution information.

MISSING INFORMATION:
- List only genuinely missing useful information (e.g., "severity of headache not stated").
- Do NOT list information that was provided.
- Do NOT list information that is irrelevant to the transcript.

Return valid JSON exactly matching the provided schema.
""".strip()


def extract_health_information(
    transcript: str,
    language: str = "en",
) -> HealthExtractionResponse:
    """
    Extract structured health information from an English transcript.

    Args:
        transcript: The English transcript to analyze.
        language:   The language code of the original recording (for context).

    Returns:
        HealthExtractionResponse with all extracted entities.

    Raises:
        ValueError:  If transcript is empty.
        RuntimeError: If the AI provider fails.
    """
    if not transcript or not transcript.strip():
        raise ValueError("Transcript cannot be empty.")

    user_prompt = f"""
Extract health information from the following patient statement.

Transcript language (original): {language}

Transcript:
<transcript>
{transcript}
</transcript>

Rules:
- Extract only information explicitly stated.
- Do not assume or infer missing information.
- Return only information supported by the transcript.
- Preserve exact evidence phrases from the transcript.
""".strip()

    provider = get_ai_provider()
    schema = HealthExtractionResponse.model_json_schema()

    raw_json = provider.generate_json(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=schema,
        timeout=180,
    )

    # Parse and validate
    result = HealthExtractionResponse.model_validate_json(raw_json)
    return result

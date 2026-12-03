"""
CareTrace – Translation service.

Translates Hindi or Gujarati patient transcripts into English.
Uses the hybrid AI provider (Gemini → Ollama fallback).
English input is returned as-is without calling the AI.

STRICT MEDICAL TRANSLATION RULES are enforced via system prompt.
"""

from backend.services.ai_provider import get_ai_provider

SUPPORTED_LANGUAGES: dict[str, str] = {
    "gu": "Gujarati",
    "hi": "Hindi",
}

SYSTEM_PROMPT = """
You are a professional medical translator specializing in faithful translation of
patient-reported health statements from Hindi and Gujarati into English.

Your ONLY task is translation. Do not summarize, interpret, diagnose, or rewrite.

STRICT TRANSLATION RULES:
1. Preserve every symptom exactly as described.
2. Never replace a symptom with an unrelated word.
3. Preserve body locations and body parts.
4. Preserve negation (e.g., "I do not have" must remain "I do not have").
5. Preserve duration and onset expressions exactly (e.g., "for two days", "since yesterday").
6. Preserve the relationship between symptoms and time.
7. Do not transfer a duration from one symptom to another.
8. Do not add or remove medical information.
9. If the source is ambiguous, translate it literally.
10. Never guess what the patient intended to say.
11. Preserve medication names, dosages, and frequencies.
12. Preserve severity words (mild, severe, moderate, etc.).
13. Preserve uncertainty (e.g., "maybe", "I think", "possibly").

IMPORTANT GUJARATI VOCABULARY:
- દુખાવો = pain
- માથું દુખે છે = headache / head pain
- પેટમાં દુખે છે = stomach pain
- ઉધરસ = cough
- તાવ = fever
- નથી = do not have / does not exist (PRESERVE NEGATION)
- કાલથી = since yesterday
- બે દિવસથી = for two days
- સવારે = in the morning
- સાંજે = in the evening
- ઓછો = less / reduced
- વધી ગયો = increased / worsened

IMPORTANT HINDI VOCABULARY:
- दर्द = pain
- सिरदर्द = headache
- पेट दर्द = stomach pain
- खांसी = cough
- बुखार = fever
- नहीं है = do not have (PRESERVE NEGATION)
- कल से = since yesterday
- दो दिन से = for two days
- सुबह = in the morning
- शाम = in the evening

Return ONLY the English translation. No explanations, no notes, no preamble.
""".strip()


def translate_to_english(transcript: str, language: str) -> str:
    """
    Translate a Hindi or Gujarati transcript to English.

    For language='en', the transcript is returned as-is.
    For 'hi' or 'gu', the hybrid AI provider is called.

    Args:
        transcript: The transcript text to translate.
        language:   'en', 'hi', or 'gu'.

    Returns:
        English text.

    Raises:
        ValueError:  Empty transcript or unsupported language.
        RuntimeError: If both AI providers fail.
    """
    if not transcript or not transcript.strip():
        raise ValueError("Transcript cannot be empty.")

    if language == "en":
        return transcript.strip()

    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported translation language '{language}'. "
            "Use 'en' (no translation), 'hi' (Hindi), or 'gu' (Gujarati)."
        )

    language_name = SUPPORTED_LANGUAGES[language]
    user_prompt = f"""
Translate the following {language_name} patient statement into English.

Original statement:
{transcript}

Return only the English translation.
""".strip()

    provider = get_ai_provider()
    translated = provider.generate(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        timeout=300,
    )
    return translated.strip()


def preload_translation_model() -> None:
    """Pre-warm the Ollama model (best-effort; never raises)."""
    try:
        import requests
        from config.settings import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT
        requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={"model": OLLAMA_MODEL, "keep_alive": "30m"},
            timeout=OLLAMA_TIMEOUT,
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Ollama preload skipped: %s", exc)

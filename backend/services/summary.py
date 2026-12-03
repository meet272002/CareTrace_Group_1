"""
CareTrace – Summary generation service.

Two functions:
1. generate_record_summary()   – Summarise a single health record.
2. generate_patient_summary()  – Summarise all records in a date range,
                                 tracking progression over time.

Both support English, Hindi, and Gujarati output.
Both use the hybrid AI provider (Gemini → Ollama fallback).

SAFETY GUARDRAILS:
- Never diagnoses the patient.
- Explicitly labels output as a personal health log summary, not medical advice.
- Includes a standard disclaimer.
"""

import json
import logging
from typing import List, Optional

from backend.database import get_db_connection
from backend.services.ai_provider import get_ai_provider

logger = logging.getLogger(__name__)

LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "gu": "Gujarati"}

DISCLAIMER_EN = (
    "\n\n---\n*This summary is a personal health log generated from patient-reported "
    "statements. It is NOT medical advice and does NOT constitute a diagnosis. "
    "Please consult a qualified healthcare professional for medical guidance.*"
)

DISCLAIMER_HI = (
    "\n\n---\n*यह सारांश रोगी द्वारा रिपोर्ट की गई जानकारी से तैयार किया गया व्यक्तिगत स्वास्थ्य लॉग है। "
    "यह चिकित्सा सलाह नहीं है और इसे निदान नहीं माना जाना चाहिए। "
    "चिकित्सा मार्गदर्शन के लिए किसी योग्य स्वास्थ्य पेशेवर से परामर्श लें।*"
)

DISCLAIMER_GU = (
    "\n\n---\n*આ સારાંશ દર્દી દ્વારા નોંધાયેલ માહિતી પર આધારિત વ્યક્તિગત સ્વાસ્થ્ય લૉગ છે. "
    "આ તબીબી સલાહ નથી અને નિદાન ગણવું જોઈએ નહીં. "
    "તબીબી માર્ગદર્શન માટે કોઈ લાયક આરોગ્ય વ્યવસાયી સાથે સંપર્ક કરો.*"
)

DISCLAIMERS = {"en": DISCLAIMER_EN, "hi": DISCLAIMER_HI, "gu": DISCLAIMER_GU}


# ---------------------------------------------------------------------------
# Record summary
# ---------------------------------------------------------------------------

def generate_record_summary(
    patient_id: str,
    record_id: int,
    language: str = "en",
) -> str:
    """
    Summarise a single health record.

    Returns the summary text. Also persists it in record_summaries.
    """
    conn = get_db_connection()
    try:
        # Fetch record (enforce ownership)
        record = conn.execute(
            "SELECT * FROM health_records WHERE id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchone()
        if record is None:
            raise ValueError(f"Record {record_id} not found for patient.")

        # Fetch extracted data for context
        issues = conn.execute(
            "SELECT * FROM health_issues WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchall()
        meds = conn.execute(
            "SELECT * FROM medications WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchall()
        conds = conn.execute(
            "SELECT * FROM medical_conditions WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchall()
        events = conn.execute(
            "SELECT * FROM health_events WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchall()
        meta = conn.execute(
            "SELECT * FROM record_extractions WHERE record_id = ? AND patient_id = ?",
            (record_id, patient_id),
        ).fetchone()
    finally:
        conn.close()

    language_name = LANGUAGE_NAMES.get(language, "English")
    transcript_en = record["english_transcript"]
    record_date = record["recording_date"] or (record["created_at"] or "")[:10]

    # Build structured context for the AI
    symptoms_txt = "\n".join(
        f"  - {r['name']} | status={r['status']} | duration={r['duration']} | "
        f"severity={r['severity']} | evidence: {r['evidence']}"
        for r in issues
    ) or "  None"
    meds_txt = "\n".join(
        f"  - {r['medication_name']} | freq={r['frequency']} | purpose={r['purpose']}"
        for r in meds
    ) or "  None"
    conds_txt = "\n".join(
        f"  - {r['condition_name']} | status={r['status']}"
        for r in conds
    ) or "  None"
    events_txt = "\n".join(
        f"  - [{r['event_type']}] {r['description']} | date={r['event_date']}"
        for r in events
    ) or "  None"
    missing_txt = ""
    if meta:
        missing = json.loads(meta["missing_information"] or "[]")
        if missing:
            missing_txt = "\nMissing information: " + "; ".join(missing)

    system_prompt = f"""
You are a compassionate health log writer.
Write a clear, concise summary of a single patient health record visit in {language_name}.
The summary is for the patient's personal health timeline. It is NOT medical advice.
Do NOT diagnose. Do NOT recommend treatment. Do NOT make up information not in the transcript.
Write in {language_name}. Use clear, plain language.
Structure the summary in these sections:
1. Visit Overview (date, main complaint)
2. Symptoms Reported
3. Medications Mentioned
4. Medical Conditions Mentioned
5. Health Events
6. Missing Information (if any)
""".strip()

    user_prompt = f"""
Create a health record summary for the visit on {record_date}.

TRANSCRIPT:
{transcript_en}

EXTRACTED SYMPTOMS:
{symptoms_txt}

EXTRACTED MEDICATIONS:
{meds_txt}

EXTRACTED CONDITIONS:
{conds_txt}

EXTRACTED EVENTS:
{events_txt}
{missing_txt}

Write the summary in {language_name}. Do not include any diagnostic conclusions or treatment recommendations.
""".strip()

    provider = get_ai_provider()
    summary = provider.generate(system_prompt=system_prompt, user_prompt=user_prompt, timeout=180)
    summary += DISCLAIMERS.get(language, DISCLAIMER_EN)

    # Persist summary
    _save_record_summary(patient_id, record_id, language, summary)
    return summary


def _save_record_summary(patient_id: str, record_id: int, language: str, content: str) -> None:
    conn = get_db_connection()
    try:
        conn.execute(
            """
            DELETE FROM record_summaries
            WHERE record_id = ? AND patient_id = ? AND summary_language = ?
            """,
            (record_id, patient_id, language),
        )
        conn.execute(
            """
            INSERT INTO record_summaries
                (record_id, patient_id, summary_language, summary_content)
            VALUES (?, ?, ?, ?)
            """,
            (record_id, patient_id, language, content),
        )
        conn.commit()
    finally:
        conn.close()


def get_cached_record_summary(patient_id: str, record_id: int, language: str) -> Optional[str]:
    """Return a cached record summary if available."""
    conn = get_db_connection()
    try:
        row = conn.execute(
            """
            SELECT summary_content FROM record_summaries
            WHERE record_id = ? AND patient_id = ? AND summary_language = ?
            ORDER BY generated_at DESC LIMIT 1
            """,
            (record_id, patient_id, language),
        ).fetchone()
        return row["summary_content"] if row else None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Patient overall summary
# ---------------------------------------------------------------------------

def generate_patient_summary(
    patient_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    language: str = "en",
) -> str:
    """
    Summarise a patient's health across multiple records.

    Tracks:
    - Recurring symptoms
    - Progression (improving / worsening / new / resolved)
    - All medications mentioned across records
    - All conditions across records
    - Key health events

    Args:
        patient_id: The authenticated patient's ID.
        start_date: Optional ISO date string 'YYYY-MM-DD' (inclusive).
        end_date:   Optional ISO date string 'YYYY-MM-DD' (inclusive).
        language:   Output language ('en', 'hi', 'gu').

    Returns the summary text. Also saves it in patient_summaries.
    """
    conn = get_db_connection()
    try:
        # Fetch records within date range (patient-scoped)
        query = "SELECT * FROM health_records WHERE patient_id = ?"
        params: list = [patient_id]
        if start_date:
            query += " AND (recording_date >= ? OR (recording_date IS NULL AND created_at >= ?))"
            params.extend([start_date, start_date])
        if end_date:
            query += " AND (recording_date <= ? OR (recording_date IS NULL AND created_at <= ?))"
            params.extend([end_date, end_date])
        query += " ORDER BY COALESCE(recording_date, created_at)"
        records = conn.execute(query, params).fetchall()

        if not records:
            return "No health records found for the selected date range." + DISCLAIMERS.get(language, DISCLAIMER_EN)

        # Build timeline context for each record
        record_contexts = []
        for rec in records:
            rid = rec["id"]
            rec_date = rec["recording_date"] or (rec["created_at"] or "")[:10]
            issues = conn.execute(
                "SELECT name, status, duration, severity FROM health_issues WHERE record_id = ? AND patient_id = ?",
                (rid, patient_id),
            ).fetchall()
            meds = conn.execute(
                "SELECT medication_name, frequency FROM medications WHERE record_id = ? AND patient_id = ?",
                (rid, patient_id),
            ).fetchall()
            conds = conn.execute(
                "SELECT condition_name, status FROM medical_conditions WHERE record_id = ? AND patient_id = ?",
                (rid, patient_id),
            ).fetchall()
            events = conn.execute(
                "SELECT event_type, description FROM health_events WHERE record_id = ? AND patient_id = ?",
                (rid, patient_id),
            ).fetchall()

            ctx = f"=== Record {rid} | Date: {rec_date} ===\n"
            if issues:
                ctx += "Symptoms: " + ", ".join(
                    f"{r['name']}({r['status']},dur={r['duration']},sev={r['severity']})" for r in issues
                ) + "\n"
            if meds:
                ctx += "Medications: " + ", ".join(r["medication_name"] for r in meds) + "\n"
            if conds:
                ctx += "Conditions: " + ", ".join(
                    f"{r['condition_name']}({r['status']})" for r in conds
                ) + "\n"
            if events:
                ctx += "Events: " + ", ".join(r["description"] for r in events) + "\n"
            record_contexts.append(ctx)
    finally:
        conn.close()

    language_name = LANGUAGE_NAMES.get(language, "English")
    timeline_text = "\n".join(record_contexts)
    date_range_text = ""
    if start_date and end_date:
        date_range_text = f" from {start_date} to {end_date}"
    elif start_date:
        date_range_text = f" from {start_date}"
    elif end_date:
        date_range_text = f" up to {end_date}"

    system_prompt = f"""
You are a compassionate health log summarizer.
Summarize a patient's health journey across multiple visits{date_range_text} in {language_name}.
This is for the patient's personal health timeline. It is NOT medical advice.

Do NOT diagnose. Do NOT recommend treatment. Do NOT invent information not present.

Provide:
1. Overall health status across the period
2. Recurring symptoms and their progression (improving/worsening/stable/resolved/new)
3. Medications mentioned
4. Medical conditions mentioned
5. Notable health events (improvements, worsenings, significant changes)
6. Summary of data completeness (missing info patterns)

Write in clear, plain {language_name}. Be compassionate and factual.
""".strip()

    user_prompt = f"""
Create a comprehensive patient health summary for the period{date_range_text}.
Total records: {len(records)}.

HEALTH TIMELINE:
{timeline_text}

Write the summary in {language_name}. Focus on progression and patterns. 
Do not diagnose or recommend treatment.
""".strip()

    provider = get_ai_provider()
    summary = provider.generate(system_prompt=system_prompt, user_prompt=user_prompt, timeout=240)
    summary += DISCLAIMERS.get(language, DISCLAIMER_EN)

    # Persist
    conn2 = get_db_connection()
    try:
        conn2.execute(
            """
            INSERT INTO patient_summaries
                (patient_id, start_date, end_date, summary_language, summary_content)
            VALUES (?, ?, ?, ?, ?)
            """,
            (patient_id, start_date, end_date, language, summary),
        )
        conn2.commit()
    finally:
        conn2.close()

    return summary


def get_patient_summary_history(patient_id: str) -> List[dict]:
    """Return a list of previously generated patient summaries."""
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, start_date, end_date, summary_language, generated_at
            FROM patient_summaries WHERE patient_id = ?
            ORDER BY generated_at DESC
            """,
            (patient_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


Optional = Optional  # re-export for type annotation use
List = List

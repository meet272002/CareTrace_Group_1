"""
CareTrace – Medical appointment preparation service.

Generates a structured pre-appointment report for the patient to bring
to their doctor. Never diagnoses. Provides factual, chronological,
patient-reported information.
"""

import logging
from typing import Optional

from backend.database import get_db_connection
from backend.services.ai_provider import get_ai_provider

logger = logging.getLogger(__name__)

LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "gu": "Gujarati"}

DISCLAIMER_EN = (
    "\n\n---\n*This report contains patient-reported health information generated "
    "by CareTrace. It is NOT a medical diagnosis or medical advice. "
    "Please share this with your healthcare provider and follow their guidance.*"
)
DISCLAIMER_HI = (
    "\n\n---\n*यह रिपोर्ट CareTrace द्वारा रोगी-रिपोर्टेड स्वास्थ्य जानकारी से तैयार की गई है। "
    "यह चिकित्सा निदान या सलाह नहीं है। इसे अपने डॉक्टर के साथ साझा करें।*"
)
DISCLAIMER_GU = (
    "\n\n---\n*આ રિપોર્ટ CareTrace દ્વારા દર્દી-નોંધેલ માહિતી પર આધારિત છે. "
    "આ તબીબી નિદાન અથવા સલાહ નથી. આ તમારા ડૉક્ટર સાથે શેર કરો।*"
)
DISCLAIMERS = {"en": DISCLAIMER_EN, "hi": DISCLAIMER_HI, "gu": DISCLAIMER_GU}


def generate_appointment_report(
    patient_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    language: str = "en",
    patient_name: str = "Patient",
) -> str:
    """
    Generate a pre-appointment medical summary report.

    Args:
        patient_id:   The authenticated patient's ID.
        start_date:   Optional ISO date to filter records (inclusive).
        end_date:     Optional ISO date to filter records (inclusive).
        language:     Output language ('en', 'hi', 'gu').
        patient_name: Patient's name for the report header.

    Returns the report as a formatted string with the disclaimer.
    """
    conn = get_db_connection()
    try:
        # Fetch records within date range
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

        # Build structured summary of all records
        all_symptoms: list = []
        all_meds: list = []
        all_conds: list = []
        all_events: list = []
        all_missing: list = []
        timeline_entries: list = []
        import json

        for rec in records:
            rid = rec["id"]
            rec_date = rec["recording_date"] or (rec["created_at"] or "")[:10]

            symptoms = conn.execute(
                "SELECT * FROM health_issues WHERE record_id=? AND patient_id=?",
                (rid, patient_id),
            ).fetchall()
            meds = conn.execute(
                "SELECT * FROM medications WHERE record_id=? AND patient_id=?",
                (rid, patient_id),
            ).fetchall()
            conds = conn.execute(
                "SELECT * FROM medical_conditions WHERE record_id=? AND patient_id=?",
                (rid, patient_id),
            ).fetchall()
            events = conn.execute(
                "SELECT * FROM health_events WHERE record_id=? AND patient_id=?",
                (rid, patient_id),
            ).fetchall()
            meta = conn.execute(
                "SELECT missing_information FROM record_extractions WHERE record_id=? AND patient_id=?",
                (rid, patient_id),
            ).fetchone()

            for s in symptoms:
                all_symptoms.append(f"{s['name']} (status={s['status']}, date={rec_date})")
            for m in meds:
                all_meds.append(f"{m['medication_name']} (date={rec_date})")
            for c in conds:
                all_conds.append(f"{c['condition_name']} ({c['status']})")
            for e in events:
                all_events.append(f"[{rec_date}] {e['event_type']}: {e['description']}")
            if meta:
                try:
                    missing = json.loads(meta["missing_information"] or "[]")
                    all_missing.extend(missing)
                except Exception:
                    pass

            # Build timeline entry
            entry = f"Visit: {rec_date}\n"
            entry += f"  Symptoms: {', '.join(s['name'] for s in symptoms) or 'None reported'}\n"
            if meds:
                entry += f"  Medications: {', '.join(m['medication_name'] for m in meds)}\n"
            if events:
                entry += f"  Events: {', '.join(e['description'] for e in events)}\n"
            timeline_entries.append(entry)
    finally:
        conn.close()

    language_name = LANGUAGE_NAMES.get(language, "English")

    system_prompt = f"""
You are a medical scribe assisting a patient in preparing for a doctor's appointment.
Your task is to create a clear, structured pre-appointment health summary in {language_name}.

This report will be shared with the patient's healthcare provider. 
Write factually and compassionately.

RULES:
- Do NOT diagnose the patient.
- Do NOT recommend specific medications or treatments.
- Organize information clearly so the doctor can quickly understand the patient's situation.
- Include only information from the provided records.
- Write in {language_name}.

Structure the report with these sections:
1. Patient Information
2. Reason for Today's Visit / Chief Concerns (top symptoms/issues)
3. Symptom Summary (all symptoms, with dates and progression)
4. Current Medications (as reported by patient)
5. Known Medical Conditions
6. Recent Health Events (significant changes, improvements, or worsenings)
7. Important Missing Information (gaps the doctor should ask about)
8. Timeline of Visits

End with the medical disclaimer.
""".strip()

    date_range = ""
    if start_date and end_date:
        date_range = f" from {start_date} to {end_date}"
    elif start_date:
        date_range = f" from {start_date}"
    elif end_date:
        date_range = f" up to {end_date}"

    user_prompt = f"""
Create a pre-appointment health report for patient: {patient_name}
Period: {date_range or 'All available records'}
Total visits in period: {len(records)}

SYMPTOM HISTORY:
{chr(10).join(all_symptoms) or 'No symptoms recorded'}

MEDICATIONS MENTIONED:
{chr(10).join(set(all_meds)) or 'None recorded'}

MEDICAL CONDITIONS:
{chr(10).join(set(all_conds)) or 'None recorded'}

HEALTH EVENTS:
{chr(10).join(all_events) or 'None recorded'}

MISSING INFORMATION:
{chr(10).join(set(all_missing)) or 'None identified'}

VISIT TIMELINE:
{chr(10).join(timeline_entries)}

Write the complete appointment preparation report in {language_name}.
""".strip()

    provider = get_ai_provider()
    report = provider.generate(system_prompt=system_prompt, user_prompt=user_prompt, timeout=240)
    report += DISCLAIMERS.get(language, DISCLAIMER_EN)
    return report

# CareTrace – System Workflow

This document describes the end-to-end data flow through the CareTrace system,
from patient voice input to structured health records, summaries, and appointment
preparation reports.

---

## Architecture Overview

```
┌───────────────────────────────────────────────────────────────────┐
│                    Streamlit Frontend (port 8501)                 │
│  Login / Register │ Dashboard │ Record │ History │ Summary │ Appt │
└──────────────────────────┬────────────────────────────────────────┘
                           │  HTTP REST (JSON / Bytes)
                           ▼
┌───────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend (port 8000)                    │
│  /auth  │  /records  │  /issues  │  /summary  │  /timeline  │ /appointment │
└──────────────────────────┬────────────────────────────────────────┘
              ┌────────────┴────────────┐
              ▼                         ▼
  ┌─────────────────┐       ┌─────────────────────────┐
  │  SQLite (data/) │       │  AI Provider Layer       │
  │  caretrace.db   │       │  Gemini 2.5 Flash (1st)  │
  └─────────────────┘       │  Ollama qwen2.5:3b (2nd) │
                            └─────────────────────────┘
```

---

## 1. Authentication Flow

```
Patient                   FastAPI /auth
  │── POST /register ────────────────► Validate fields
  │                                    Hash password (bcrypt)
  │                                    INSERT INTO patients
  │◄── 201 {id, name, email} ─────────┘
  │
  │── POST /login ──────────────────► Lookup by email
  │                                   Verify bcrypt hash
  │◄── 200 {access_token, …} ─────── Create JWT (HS256, 60 min)
  │
  │  Every subsequent request includes:
  │  Authorization: Bearer <token>
  │  FastAPI dependency verifies JWT → extracts patient_id
```

---

## 2. Health Recording Flow

```
Patient speaks (Hindi / Gujarati / English)
        │
        ▼
  [Browser audio capture – Streamlit audio_recorder]
        │  WAV / WebM bytes
        ▼
  POST /api/v1/records  (multipart, Bearer token)
        │
        ▼
  backend/services/transcription.py
  ┌─────────────────────────────────┐
  │  Primary:  IndicConformer 600M  │  (best for Indic languages)
  │  Fallback: faster-whisper       │  (large-v3-turbo)
  └─────────────────────────────────┘
        │  raw transcript (may be Hindi / Gujarati)
        ▼
  backend/services/translation.py
  ┌────────────────────────────────────────────┐
  │  English → passthrough (no AI call needed) │
  │  Hindi / Gujarati → Ollama qwen2.5:3b      │
  │                      (preserves medical    │
  │                       terminology)         │
  └────────────────────────────────────────────┘
        │  english_transcript
        ▼
  INSERT INTO health_records
  (patient_id, original_transcript, english_transcript,
   detected_language, recording_date)
        │
        ▼
  backend/services/extraction.py
  ┌───────────────────────────────────────────────┐
  │  HybridAIProvider:                            │
  │    1st: Gemini 2.5 Flash (google-genai SDK)   │
  │    2nd: Ollama qwen2.5:3b (REST)              │
  │                                               │
  │  Extracts → HealthExtractionResponse (Pydantic│
  │   symptoms, medications, medical_conditions,  │
  │   health_events, lifestyle_precautions,       │
  │   missing_information, extraction_confidence  │
  └───────────────────────────────────────────────┘
        │  structured JSON
        ▼
  INSERT INTO health_issues, medications,
              medical_conditions, health_events,
              record_extractions
        │
        ▼
  Response: {record_id, extraction_status, symptoms, …}
```

---

## 3. Summary Flow

### Per-Record Summary
```
GET /api/v1/summary/record/{record_id}?language=en
        │
        ▼
  backend/services/summary.py
  ┌────────────────────────────────────────────┐
  │  Load record + all extracted data          │
  │  HybridAIProvider → narrative summary      │
  │  Language: English / Hindi / Gujarati      │
  │  Appends safety disclaimer (not medical    │
  │  advice)                                   │
  │  Caches in record_summaries table          │
  └────────────────────────────────────────────┘
        │
        ▼
  Response: {summary_text, language, generated_at}
```

### Patient-Level Summary
```
GET /api/v1/summary/patient?start_date=&end_date=&language=en
        │
        ▼
  backend/services/summary.py
  ┌────────────────────────────────────────────┐
  │  Aggregate all records in date range       │
  │  Track symptom frequency & progression     │
  │  HybridAIProvider → structured paragraph  │
  │  Caches in patient_summaries table         │
  └────────────────────────────────────────────┘
```

---

## 4. Timeline Flow

```
GET /api/v1/timeline?start_date=&end_date=&keyword=&limit=&offset=
        │
        ▼
  backend/services/timeline.py
  ┌────────────────────────────────────────────┐
  │  SQL: SELECT from health_records           │
  │       WHERE patient_id = <jwt_patient>     │
  │       AND date filters                     │
  │       AND keyword LIKE search              │
  │  ORDER BY recording_date / created_at ASC  │
  │  Paginated: LIMIT / OFFSET                 │
  │  For each record → JOIN symptoms,          │
  │   medications, conditions, events          │
  └────────────────────────────────────────────┘
        │
        ▼
  Response: {total, records: [{…detail…}, …]}
```

---

## 5. Appointment Preparation Flow

```
POST /api/v1/appointment/prepare
     {start_date, end_date, language, include_medications, include_conditions}
        │
        ▼
  backend/services/appointment.py
  ┌────────────────────────────────────────────┐
  │  Load all records + extracted data in      │
  │  date range (patient-scoped)               │
  │  Compile: chief complaints, medications,   │
  │   conditions, questions for doctor         │
  │  HybridAIProvider → structured report      │
  │  Language: English / Hindi / Gujarati      │
  └────────────────────────────────────────────┘
        │
        ▼
  Response: {report, generated_at, record_count}

POST /api/v1/appointment/pdf    → PDF download (ReportLab)
```

---

## 6. PDF Export Flow

```
backend/services/pdf_export.py
  ┌────────────────────────────────────────────┐
  │  ReportLab PDF canvas                      │
  │  Unicode font: Noto Sans (bundled) for     │
  │   Hindi / Gujarati rendering               │
  │  Sections: Header, Summary, Symptoms,      │
  │   Medications, Conditions, Events,         │
  │   Appointment Report, Disclaimer           │
  │  Returns bytes → streamed as               │
  │   application/pdf                          │
  └────────────────────────────────────────────┘
```

---

## 7. AI Provider Fallback Logic

```
HybridAIProvider.generate_json(system_prompt, user_prompt, schema, timeout)
        │
        ├─► Try primary provider (default: Gemini)
        │     Validate GEMINI_API_KEY starts with "AIza"
        │     Call google.genai SDK
        │     Parse JSON response
        │     Validate against Pydantic schema
        │
        │   On failure (invalid key / network / timeout):
        │
        └─► Try fallback provider (default: Ollama)
              POST http://localhost:11434/api/chat
              model: qwen2.5:3b
              Parse JSON response
              Validate against Pydantic schema

              On failure → raise RuntimeError
```

---

## 8. Database Tables

| Table | Purpose |
|---|---|
| `patients` | Registered patient accounts (bcrypt hashed password) |
| `health_records` | Raw + translated transcripts per recording |
| `health_issues` | Extracted symptoms per record |
| `medications` | Extracted medications per record |
| `medical_conditions` | Existing conditions per record |
| `health_events` | Doctor visits, procedures per record |
| `record_extractions` | Extraction metadata / status per record |
| `record_summaries` | AI-generated per-record summaries (cached) |
| `patient_summaries` | AI-generated patient-level summaries (cached) |

All tables enforce `patient_id` ownership. Cross-patient access is impossible
through any API endpoint.

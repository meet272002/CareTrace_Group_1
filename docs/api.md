# CareTrace – REST API Reference

**Base URL**: `http://localhost:8000/api/v1`  
**Authentication**: Bearer JWT (`Authorization: Bearer <token>`)  
**Interactive Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## Authentication (`/auth`)

### POST `/auth/register`
Register a new patient account.

**Request body**:
```json
{
  "name": "Alice Patel",
  "email": "alice@example.com",
  "password": "SecurePass123!",
  "mobile": "+91-9876543210"
}
```

**Response `201`**:
```json
{
  "id": "uuid",
  "name": "Alice Patel",
  "email": "alice@example.com",
  "created_at": "2024-01-15T10:30:00"
}
```

**Errors**: `422` (validation), `409` (email already registered)

---

### POST `/auth/login`
Authenticate and receive a JWT token.

**Request body**:
```json
{
  "email": "alice@example.com",
  "password": "SecurePass123!"
}
```

**Response `200`**:
```json
{
  "access_token": "eyJhbGc...",
  "token_type": "bearer",
  "expires_in": 3600,
  "patient": {
    "id": "uuid",
    "name": "Alice Patel",
    "email": "alice@example.com"
  }
}
```

**Errors**: `401` (invalid credentials)

---

### GET `/auth/me` 🔒
Return the currently authenticated patient's profile.

**Response `200`**:
```json
{
  "id": "uuid",
  "name": "Alice Patel",
  "email": "alice@example.com",
  "mobile": "+91-9876543210",
  "created_at": "2024-01-15T10:30:00"
}
```

---

## Core Health Recording (`/`)

### POST `/record` 🔒
Upload an audio file. Transcribes (IndicConformer / Whisper), translates to
English if needed, extracts health data via AI, and persists everything.

**Content-Type**: `multipart/form-data`

| Field | Type | Description |
|---|---|---|
| `audio` | File | WAV, WebM, MP3, OGG (max 50 MB) |
| `language` | string | `"en"`, `"hi"`, or `"gu"` |
| `recording_date` | string? | ISO date `YYYY-MM-DD` (optional) |

**Response `200`**:
```json
{
  "record_id": 42,
  "original_transcript": "मुझे सिरदर्द है।",
  "english_transcript": "I have a headache.",
  "detected_language": "hi",
  "extraction_status": "success",
  "symptoms": [
    {"name": "headache", "status": "present", "evidence": "I have a headache"}
  ],
  "medications": [],
  "medical_conditions": [],
  "health_events": [],
  "missing_information": ["severity of headache not stated"],
  "extraction_confidence": "high"
}
```

**Errors**: `400` (invalid file type/size), `422` (validation), `500` (AI failure)

---

### GET `/records` 🔒
List all health records for the authenticated patient.

**Response `200`**:
```json
[
  {
    "id": 42,
    "english_transcript": "I have a headache.",
    "detected_language": "hi",
    "recording_date": "2024-01-15",
    "created_at": "2024-01-15T10:35:00"
  }
]
```

---

## Records (`/records`)

### GET `/records/{record_id}` 🔒
Get one record with full extracted data.

**Response `200`**: Full record detail including symptoms, medications, conditions, events.

**Errors**: `404` (not found or not owned by patient)

---

### POST `/records/{record_id}/re-extract` 🔒
Re-run AI extraction on an existing record (uses cached English transcript).

**Response `200`**: Updated extraction result.

---

## Health Issues (`/issues`)

### GET `/issues` 🔒
List all extracted symptoms for the authenticated patient.

**Query params**:
- `record_id` (int, optional) – filter by record
- `status` (string, optional) – `"present"`, `"absent"`, `"unclear"`

**Response `200`**: Array of symptom objects.

---

### GET `/issues/medications` 🔒
List all extracted medications.

### GET `/issues/conditions` 🔒
List all medical conditions.

### GET `/issues/events` 🔒
List all health events.

---

## Health Timeline (`/timeline`)

### GET `/timeline` 🔒
Paginated chronological health timeline.

**Query params**:
| Param | Type | Description |
|---|---|---|
| `start_date` | string? | `YYYY-MM-DD` inclusive start |
| `end_date` | string? | `YYYY-MM-DD` inclusive end |
| `keyword` | string? | Search in transcripts |
| `limit` | int | Max records (default 50, max 200) |
| `offset` | int | Pagination offset (default 0) |

**Response `200`**:
```json
{
  "total": 15,
  "records": [
    {
      "id": 1,
      "english_transcript": "...",
      "recording_date": "2024-01-10",
      "symptoms": [...],
      "medications": [...],
      "conditions": [...],
      "events": [...]
    }
  ]
}
```

---

### GET `/timeline/{record_id}` 🔒
Full detail for one timeline record.

---

### GET `/timeline/progression/{symptom_name}` 🔒
Track one symptom's progression across all records.

**Response `200`**: Array of symptom occurrences in chronological order.

---

## Summaries (`/summary`)

### GET `/summary/record/{record_id}` 🔒
AI-generated narrative summary for one health record.

**Query params**:
- `language` – `"en"` (default), `"hi"`, `"gu"`
- `force_regenerate` – boolean (bypass cache)

**Response `200`**:
```json
{
  "record_id": 42,
  "summary_text": "On 15 January 2024, the patient reported...",
  "language": "en",
  "generated_at": "2024-01-15T11:00:00"
}
```

---

### GET `/summary/patient` 🔒
AI-generated overall patient health summary.

**Query params**:
- `start_date`, `end_date` – date range
- `language` – `"en"`, `"hi"`, `"gu"`
- `force_regenerate` – boolean

---

### GET `/summary/record/{record_id}/pdf` 🔒
Download record summary as PDF.

### GET `/summary/patient/pdf` 🔒
Download patient summary as PDF.

---

## Appointment Preparation (`/appointment`)

### POST `/appointment/prepare` 🔒
Generate a pre-appointment medical report.

**Request body**:
```json
{
  "start_date": "2024-01-01",
  "end_date": "2024-03-31",
  "language": "en",
  "include_medications": true,
  "include_conditions": true,
  "doctor_specialty": "General Physician"
}
```

**Response `200`**:
```json
{
  "report": "APPOINTMENT PREPARATION REPORT\n\nPatient: Alice Patel\n...",
  "generated_at": "2024-04-01T09:00:00",
  "record_count": 5,
  "language": "en"
}
```

---

### POST `/appointment/pdf` 🔒
Download the appointment preparation report as PDF.

Same body as `/appointment/prepare`.

---

## Error Responses

All endpoints return structured error responses:

```json
{
  "detail": "Human-readable error message"
}
```

| Code | Meaning |
|---|---|
| `400` | Bad request (invalid file, empty transcript, etc.) |
| `401` | Missing or invalid JWT token |
| `403` | Authenticated but not authorized (wrong patient) |
| `404` | Resource not found |
| `409` | Conflict (duplicate email) |
| `422` | Validation error (Pydantic) |
| `500` | Internal server error (AI failure, DB error) |

---

## Rate Limits

No rate limiting is enforced in the current development build. For production
deployments, add rate limiting middleware (e.g., `slowapi`) to the FastAPI app.

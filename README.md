# 🩺 CareTrace

> **CareTrace: An AI-powered Personal Healthcare Timeline and Medical Appointment Preparation Assistant.**

Record your health experiences by voice in **Hindi, Gujarati, or English** — CareTrace transcribes them, extracts structured medical information, and generates comprehensive summaries and appointment reports.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔐 **Patient Accounts** | Secure registration & JWT authentication |
| 🎙️ **Voice Recording** | Upload audio in Hindi, Gujarati, or English |
| 🤖 **AI Extraction** | Automatic symptom, medication & condition extraction |
| 📋 **Health History** | Searchable, filterable chronological timeline |
| 📊 **Health Summary** | AI-generated patient-wide summaries |
| 🩺 **Appointment Prep** | Structured reports for doctor visits |
| 📄 **PDF Export** | Download all reports as PDFs (supports Hindi/Gujarati fonts) |
| 🌐 **Multi-language** | AI output in English, Hindi, and Gujarati |

---

## 🛠️ Technology Stack

- **Frontend**: Streamlit (glassmorphism dark UI)
- **Backend**: FastAPI with modular routers
- **Database**: SQLite (safe migrations, never drops data)
- **Auth**: JWT (python-jose) + bcrypt password hashing
- **AI Primary**: Google Gemini (`google-genai`)
- **AI Fallback**: Ollama with `qwen2.5:3b` (fully local)
- **ASR**: IndicConformer (Hindi/Gujarati) + Whisper fallback
- **PDF**: ReportLab with Noto Unicode font support
- **Tests**: Pytest (31 tests)

---

## 🚀 Quick Start

### 1. Prerequisites

```bash
# Python 3.10+
python --version

# Ollama (for local AI fallback)
ollama pull qwen2.5:3b

# FFmpeg (for audio processing)
ffmpeg -version
```

### 2. Clone & Setup

```bash
git clone https://github.com/meet272002/CareTrace.git
cd CareTrace

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
# Edit .env and set your GEMINI_API_KEY (or leave blank to use Ollama)
# Generate a SECRET_KEY: python -c "import secrets; print(secrets.token_hex(32))"
nano .env
```

### 4. Run

**Terminal 1 – Backend:**
```bash
source .venv/bin/activate
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 – Frontend:**
```bash
source .venv/bin/activate
streamlit run frontend/app.py
```

Then open **http://localhost:8501** in your browser.

---

## 🔑 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | ✅ | JWT signing key (generate a random 32-byte hex) |
| `GEMINI_API_KEY` | ⚡ | Google Gemini API key (falls back to Ollama if missing) |
| `GEMINI_MODEL` | No | Default: `gemini-2.5-flash` |
| `OLLAMA_BASE_URL` | No | Default: `http://localhost:11434` |
| `OLLAMA_MODEL` | No | Default: `qwen2.5:3b` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Default: `60` |

> **Note:** If `GEMINI_API_KEY` is missing or invalid, the system automatically falls back to Ollama. The app remains fully functional without a Gemini key.

---

## 🏗️ Project Structure

```
CareTrace/
├── backend/
│   ├── main.py                  # FastAPI app, router registration, startup
│   ├── database.py              # SQLite schema (safe/idempotent migrations)
│   ├── auth/
│   │   ├── auth.py              # bcrypt + JWT
│   │   └── dependencies.py      # FastAPI get_current_patient dependency
│   ├── api/
│   │   ├── auth_routes.py       # POST /auth/register, /login, GET /me
│   │   ├── routes.py            # POST /transcribe
│   │   ├── records_routes.py    # GET /records
│   │   ├── issues_routes.py     # GET /issues, POST /issues/extract/{id}
│   │   ├── summary_routes.py    # POST /summary/record, /patient, /*/pdf
│   │   ├── timeline_routes.py   # GET /timeline, /timeline/record/{id}
│   │   └── appointment_routes.py # POST /appointment/report, /pdf
│   ├── schemas/
│   │   ├── auth.py              # Pydantic: register, login, token, profile
│   │   └── health.py            # Pydantic: symptoms, medications, extraction
│   └── services/
│       ├── ai_provider.py       # HybridAIProvider (Gemini + Ollama)
│       ├── transcription.py     # IndicConformer + Whisper ASR
│       ├── translation.py       # Hindi/Gujarati → English (English passthrough)
│       ├── extraction.py        # AI health information extraction
│       ├── issues.py            # Symptoms/medication/condition persistence
│       ├── health_records.py    # Health record CRUD
│       ├── summary.py           # Record & patient summary generation
│       ├── timeline.py          # Chronological timeline with filtering
│       ├── appointment.py       # Appointment preparation report
│       └── pdf_export.py        # ReportLab PDF with Unicode font
├── frontend/
│   ├── app.py                   # Streamlit multi-page application
│   └── app_client.py            # Typed API client
├── config/
│   └── settings.py              # python-dotenv config loader
├── test/
│   ├── test_auth.py             # Auth: hashing, JWT, register, login (16 tests)
│   ├── test_patient_isolation.py # Cross-patient data isolation (5 tests)
│   ├── test_issues.py           # Extraction & persistence (4 tests)
│   └── test_translation.py      # Translation passthrough & errors (6 tests)
├── data/
│   └── caretrace.db             # SQLite database
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🧪 Running Tests

```bash
source .venv/bin/activate
pytest test/ -v
# Expected: 31 passed
```

---

## 🌐 API Documentation

Once the backend is running, visit:
- **Swagger UI**: http://127.0.0.1:8000/docs
- **ReDoc**: http://127.0.0.1:8000/redoc

### Key Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/api/v1/auth/register` | ❌ | Register new patient |
| `POST` | `/api/v1/auth/login` | ❌ | Login, receive JWT |
| `GET`  | `/api/v1/auth/me` | ✅ | Current patient profile |
| `POST` | `/api/v1/transcribe` | ✅ | Upload audio → transcribe + extract |
| `GET`  | `/api/v1/records` | ✅ | List patient's health records |
| `GET`  | `/api/v1/issues` | ✅ | All extracted health issues |
| `POST` | `/api/v1/issues/extract/{id}` | ✅ | Re-run AI extraction |
| `GET`  | `/api/v1/timeline` | ✅ | Filtered chronological timeline |
| `POST` | `/api/v1/summary/record` | ✅ | Generate record summary |
| `POST` | `/api/v1/summary/patient` | ✅ | Generate patient-wide summary |
| `POST` | `/api/v1/summary/record/pdf` | ✅ | Record summary as PDF |
| `POST` | `/api/v1/summary/patient/pdf` | ✅ | Patient summary as PDF |
| `POST` | `/api/v1/appointment/report` | ✅ | Generate appointment report |
| `POST` | `/api/v1/appointment/report/pdf` | ✅ | Appointment report as PDF |

---

## ⚠️ Medical Disclaimer

CareTrace stores and summarises patient-reported information. It **does not** diagnose, prescribe, or replace professional medical advice. Always consult a qualified healthcare provider for medical decisions.

---

## 📄 License

MIT License – See [LICENSE](LICENSE) for details.

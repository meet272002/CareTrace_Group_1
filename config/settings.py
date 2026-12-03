"""
CareTrace – Centralized configuration.

All environment variables are loaded from the .env file (if present) via
python-dotenv, then read through os.getenv so the same code also works when
variables are injected by the deployment environment.

NEVER print or log credential values.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Load .env from the project root (two levels up from this file)
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env", override=False)

# ==========================================
# APPLICATION
# ==========================================
APP_NAME: str = os.getenv("APP_NAME", "CareTrace")
APP_ENV: str = os.getenv("APP_ENV", "development")
DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

# ==========================================
# DATABASE
# ==========================================
DATABASE_URL: str = os.getenv(
    "DATABASE_URL", "sqlite:///./data/caretrace.db"
)

# ==========================================
# AUTHENTICATION & SECURITY
# ==========================================
SECRET_KEY: str = os.getenv(
    "SECRET_KEY",
    "change-me-in-production-use-a-long-random-secret-key",
)
ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)

# ==========================================
# AI PROVIDER CONFIGURATION
# ==========================================
AI_PRIMARY_PROVIDER: str = os.getenv("AI_PRIMARY_PROVIDER", "gemini")
AI_FALLBACK_PROVIDER: str = os.getenv("AI_FALLBACK_PROVIDER", "ollama")

# Gemini
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Ollama (also used for translation fallback)
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_TIMEOUT: int = int(os.getenv("OLLAMA_TIMEOUT", "300"))

# ==========================================
# SPEECH RECOGNITION
# ==========================================
# "indic_conformer" (best for Hindi/Gujarati) or "whisper"
ASR_BACKEND: str = os.getenv("ASR_BACKEND", "indic_conformer")

WHISPER_MODEL: str = os.getenv("WHISPER_MODEL", "large-v3-turbo")
WHISPER_DEVICE: str = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

INDIC_CONFORMER_MODEL: str = os.getenv(
    "INDIC_CONFORMER_MODEL",
    "ai4bharat/indic-conformer-600m-multilingual",
)
INDIC_DECODER: str = os.getenv("INDIC_DECODER", "ctc")

# ==========================================
# LANGUAGE CONFIGURATION
# ==========================================
SUPPORTED_LANGUAGES_STR: str = os.getenv("SUPPORTED_LANGUAGES", "en,hi,gu")
SUPPORTED_LANGUAGES: list[str] = [
    lang.strip() for lang in SUPPORTED_LANGUAGES_STR.split(",") if lang.strip()
]
DEFAULT_LANGUAGE: str = os.getenv("DEFAULT_LANGUAGE", "en")

# ==========================================
# AUDIO & FILE STORAGE
# ==========================================
STORE_AUDIO_FILES: bool = os.getenv("STORE_AUDIO_FILES", "false").lower() == "true"
STORE_TRANSCRIPTS: bool = os.getenv("STORE_TRANSCRIPTS", "true").lower() == "true"

# ==========================================
# SERVER CONFIGURATION
# ==========================================
BACKEND_HOST: str = os.getenv("BACKEND_HOST", "127.0.0.1")
BACKEND_PORT: int = int(os.getenv("BACKEND_PORT", "8000"))
FRONTEND_PORT: int = int(os.getenv("FRONTEND_PORT", "8501"))

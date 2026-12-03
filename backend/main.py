"""
CareTrace – FastAPI application entry point.

Registers all routers, initialises all database tables (safe/idempotent),
and pre-warms ASR and translation models in background threads.
"""

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.appointment_routes import router as appointment_router
from backend.api.auth_routes import router as auth_router
from backend.api.issues_routes import router as issues_router
from backend.api.records_routes import router as records_router
from backend.api.routes import router as core_router
from backend.api.summary_routes import router as summary_router
from backend.api.timeline_routes import router as timeline_router
from backend.database import initialize_all_tables


# ---------------------------------------------------------------------------
# Lifespan (replaces deprecated @app.on_event)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    """Run startup tasks before yielding, cleanup tasks after yield."""
    # -- Startup --
    # 1. Ensure all DB tables exist (safe, idempotent, never drops data)
    initialize_all_tables()

    # 2. Pre-warm ASR and translation models in background threads
    from backend.services.transcription import preload_models
    from backend.services.translation import preload_translation_model

    for task in (preload_models, preload_translation_model):
        threading.Thread(target=task, daemon=True, name=task.__name__).start()

    yield  # Application runs here

    # -- Shutdown (nothing to clean up currently) --


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="CareTrace API",
    description=(
        "AI-powered Personal Healthcare Timeline and "
        "Medical Appointment Preparation Assistant.\n\n"
        "Supports voice input in Hindi, Gujarati, and English."
    ),
    version="2.0.0",
    contact={
        "name": "CareTrace Team",
        "url": "https://github.com/meet272002/CareTrace",
    },
    license_info={"name": "MIT"},
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS (allow Streamlit frontend on localhost during development)
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
API_V1 = "/api/v1"

app.include_router(auth_router,        prefix=API_V1)
app.include_router(core_router,        prefix=API_V1)
app.include_router(records_router,     prefix=API_V1)
app.include_router(issues_router,      prefix=API_V1)
app.include_router(summary_router,     prefix=API_V1)
app.include_router(timeline_router,    prefix=API_V1)
app.include_router(appointment_router, prefix=API_V1)


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    """Root endpoint – quick availability check."""
    return {
        "message": "Welcome to CareTrace API.",
        "status": "running",
        "version": "2.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
    }

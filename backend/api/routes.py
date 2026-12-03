"""
CareTrace – Core API routes.

/health  – Public health check
/transcribe – Authenticated: record, transcribe, translate, extract health data
"""

import os
import tempfile
import traceback
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from backend.auth.dependencies import get_current_patient
from backend.services.health_records import save_health_record
from backend.services.issues import process_record_extraction
from backend.services.transcription import transcribe_audio_file
from backend.services.translation import translate_to_english

router = APIRouter()

# Allowed audio MIME types
ALLOWED_MIME_TYPES = {
    "audio/wav", "audio/wave", "audio/x-wav",
    "audio/mpeg", "audio/mp3",
    "audio/mp4", "audio/m4a", "audio/x-m4a",
    "audio/ogg", "audio/webm",
    "audio/flac", "audio/x-flac",
    "application/octet-stream",  # generic binary (some browsers send this)
}

# Max audio file size: 50 MB
MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024


@router.get("/health")
def health_check():
    """Public health check endpoint."""
    return {
        "status": "healthy",
        "service": "CareTrace API",
    }


@router.post("/transcribe")
async def transcribe_audio(
    language: Literal["hi", "gu", "en"],
    audio: UploadFile = File(...),
    patient: dict = Depends(get_current_patient),
):
    """
    Authenticated endpoint:
    1. Receive audio (Hindi, Gujarati, or English)
    2. Transcribe with IndicConformer / Whisper
    3. Translate to English (passthrough for English)
    4. Save both transcripts in the database
    5. Extract & persist health information

    The patient is identified entirely by the JWT Bearer token.
    No hardcoded patient_id.
    """
    patient_id = patient["id"]

    if not audio.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio filename is missing.",
        )

    # Validate MIME type
    content_type = audio.content_type or ""
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported audio format: {content_type}. "
                   "Supported: wav, mp3, m4a, ogg, webm, flac.",
        )

    suffix = os.path.splitext(audio.filename)[1] or ".wav"
    temporary_path = None

    try:
        # Read audio into temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            temporary_path = tmp.name
            content = await audio.read()

        # Validate file size
        if len(content) > MAX_AUDIO_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Audio file too large ({len(content) // (1024*1024)} MB). Max 50 MB.",
            )

        with open(temporary_path, "wb") as f:
            f.write(content)

        # Step 1: Transcribe
        original_transcript = transcribe_audio_file(
            audio_path=temporary_path,
            language=language,
        )
        if not original_transcript.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No speech was detected in the audio.",
            )

        # Step 2: Translate (English passthrough)
        english_transcript = translate_to_english(
            transcript=original_transcript,
            language=language,
        )

        # Step 3: Save record (patient-scoped)
        saved_record = save_health_record(
            patient_id=patient_id,
            original_transcript=original_transcript,
            english_transcript=english_transcript,
            detected_language=language,
        )

        # Step 4: Extract health info (best-effort; record is already saved)
        try:
            extraction = process_record_extraction(
                patient_id=patient_id,
                record_id=saved_record["id"],
                english_transcript=english_transcript,
                language=language,
            )
            extraction_result = {
                "status": "success",
                "symptoms_count": len(extraction.symptoms),
                "medications_count": len(extraction.medications),
                "conditions_count": len(extraction.medical_conditions),
            }
        except Exception as extraction_err:
            # Non-fatal: record is saved, extraction failed
            extraction_result = {
                "status": "failed",
                "error": type(extraction_err).__name__,
            }

        return {
            "status": "success",
            "patient_id": patient_id,
            "filename": audio.filename,
            "original_transcript": original_transcript,
            "english_transcript": english_transcript,
            "detected_language": language,
            "record": saved_record,
            "extraction": extraction_result,
            "message": "Health record saved successfully.",
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to process health record: {str(error)}",
        )

    finally:
        if temporary_path and os.path.exists(temporary_path):
            try:
                os.remove(temporary_path)
            except OSError:
                pass

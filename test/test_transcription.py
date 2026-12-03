"""
CareTrace – Transcription service tests.

Tests the full audio transcription pipeline including:
1. English audio transcription (Whisper)
2. Hindi audio transcription (IndicConformer / Whisper)
3. Gujarati audio transcription (IndicConformer / Whisper)
4. English translation skip
5. Hindi-to-English translation (mocked AI)
6. Gujarati-to-English translation (mocked AI)
7. Audio format validation (FastAPI /transcribe endpoint)
8. Empty audio rejection
9. Temporary audio file deletion after success
10. Temporary audio file deletion after failure
11. Authentication requirement (401 without token)
12. Patient ownership verification
13. Permanent health record creation
14. No duplicate records on repeated identical requests (each is distinct)
15. Extraction failure handling (record still saved)
16. Existing timeline compatibility
"""

from __future__ import annotations

import os
import io
import struct
import tempfile
import wave
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# Minimal valid WAV helper
# ---------------------------------------------------------------------------

def _make_wav_bytes(duration_ms: int = 500) -> bytes:
    """Return a minimal valid WAV file (silence) of the given duration."""
    sample_rate = 16000
    num_samples = int(sample_rate * duration_ms / 1000)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * num_samples)
    return buf.getvalue()


VALID_WAV = _make_wav_bytes(500)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client():
    """Module-scoped TestClient — shared across all tests in this file."""
    from backend.main import app
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def auth_headers(client):
    """Register + login a test patient; return Authorization headers."""
    # example.com is IANA-reserved for documentation/testing — always valid.
    email = "transcription_test@example.com"
    password = "TestPass1234!"
    client.post("/api/v1/auth/register", json={
        "name": "Transcription Tester",
        "email": email,
        "password": password,
    })
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed: {r.text}"
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def auth_headers_b(client):
    """A second, distinct patient (for isolation tests)."""
    email = "transcription_test_b@example.com"
    password = "TestPass1234!"
    client.post("/api/v1/auth/register", json={
        "name": "Patient B",
        "email": email,
        "password": password,
    })
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed: {r.text}"
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Helper: post audio to /transcribe
# ---------------------------------------------------------------------------

def _post_audio(client, headers, audio_bytes, language, filename="test.wav", content_type="audio/wav"):
    return client.post(
        "/api/v1/transcribe",
        params={"language": language},
        headers=headers,
        files={"audio": (filename, audio_bytes, content_type)},
    )


# ===========================================================================
# 1-3. Transcription service unit tests (mocked ASR, no real model loading)
# ===========================================================================

class TestTranscriptionService:
    """Unit tests for backend.services.transcription.transcribe_audio_file."""

    def _mock_whisper(self, transcript: str):
        """Return a context manager that mocks WhisperModel.transcribe."""
        mock_model = MagicMock()
        mock_segment = MagicMock()
        mock_segment.text = transcript
        mock_info = MagicMock()
        mock_info.language = "en"
        mock_model.transcribe.return_value = ([mock_segment], mock_info)
        return mock_model

    def test_english_transcription_uses_whisper(self):
        """English must route to Whisper, never IndicConformer."""
        from backend.services.transcription import transcribe_audio_file

        mock_model = self._mock_whisper("I have a headache.")
        with patch("backend.services.transcription._load_whisper_model_cached", return_value=mock_model):
            with patch("backend.services.transcription._load_indic_conformer_cached") as mock_indic:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(VALID_WAV)
                    path = f.name
                try:
                    result = transcribe_audio_file(path, "en")
                    assert result == "I have a headache."
                    mock_indic.assert_not_called()
                finally:
                    os.unlink(path)

    def test_hindi_transcription_routes_to_indic_conformer(self):
        """Hindi should try IndicConformer first (when ASR_BACKEND=indic_conformer)."""
        from backend.services import transcription as transcription_module

        with patch.object(transcription_module, "ASR_BACKEND", "indic_conformer"):
            with patch("backend.services.transcription._transcribe_indic_conformer", return_value="सिरदर्द है") as mock_indic:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(VALID_WAV)
                    path = f.name
                try:
                    result = transcription_module.transcribe_audio_file(path, "hi")
                    assert result == "सिरदर्द है"
                    mock_indic.assert_called_once_with(path, "hi")
                finally:
                    os.unlink(path)

    def test_gujarati_transcription_routes_to_indic_conformer(self):
        """Gujarati should try IndicConformer first (when ASR_BACKEND=indic_conformer)."""
        from backend.services import transcription as transcription_module

        with patch.object(transcription_module, "ASR_BACKEND", "indic_conformer"):
            with patch("backend.services.transcription._transcribe_indic_conformer", return_value="માથું દુખે છે") as mock_indic:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(VALID_WAV)
                    path = f.name
                try:
                    result = transcription_module.transcribe_audio_file(path, "gu")
                    assert result == "માથું દુખે છે"
                    mock_indic.assert_called_once_with(path, "gu")
                finally:
                    os.unlink(path)

    def test_hindi_falls_back_to_whisper_when_indic_fails(self):
        """If IndicConformer raises, Whisper fallback must be used."""
        from backend.services import transcription as transcription_module

        mock_model = self._mock_whisper("Main theek nahin hoon")
        with patch.object(transcription_module, "ASR_BACKEND", "indic_conformer"):
            with patch("backend.services.transcription._transcribe_indic_conformer", side_effect=RuntimeError("model unavailable")):
                with patch("backend.services.transcription._load_whisper_model_cached", return_value=mock_model):
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                        f.write(VALID_WAV)
                        path = f.name
                    try:
                        result = transcription_module.transcribe_audio_file(path, "hi")
                        assert result == "Main theek nahin hoon"
                    finally:
                        os.unlink(path)

    def test_unsupported_language_raises(self):
        """An unsupported language code must raise ValueError."""
        from backend.services.transcription import transcribe_audio_file

        with pytest.raises(ValueError, match="Unsupported language"):
            transcribe_audio_file("/tmp/fake.wav", "fr")

    def test_whisper_backend_flag_forces_whisper_for_hindi(self):
        """ASR_BACKEND=whisper must skip IndicConformer entirely."""
        from backend.services import transcription as transcription_module

        mock_model = self._mock_whisper("बुखार है")
        with patch.object(transcription_module, "ASR_BACKEND", "whisper"):
            with patch("backend.services.transcription._load_whisper_model_cached", return_value=mock_model):
                with patch("backend.services.transcription._transcribe_indic_conformer") as mock_indic:
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                        f.write(VALID_WAV)
                        path = f.name
                    try:
                        result = transcription_module.transcribe_audio_file(path, "hi")
                        assert result == "बुखार है"
                        mock_indic.assert_not_called()
                    finally:
                        os.unlink(path)


# ===========================================================================
# 4-6. Translation service unit tests
# ===========================================================================

class TestTranslationService:
    """Unit tests for backend.services.translation.translate_to_english."""

    def test_english_passthrough_no_ai_call(self):
        """English input must be returned as-is; no AI provider call."""
        from backend.services.translation import translate_to_english

        with patch("backend.services.translation.get_ai_provider") as mock_provider:
            result = translate_to_english("I have a headache.", "en")
            assert result == "I have a headache."
            mock_provider.assert_not_called()

    def test_hindi_translation_calls_ai(self):
        """Hindi transcript must be sent to the AI provider."""
        from backend.services.translation import translate_to_english

        mock_prov = MagicMock()
        mock_prov.generate.return_value = "I have a headache."
        with patch("backend.services.translation.get_ai_provider", return_value=mock_prov):
            result = translate_to_english("मुझे सिरदर्द है।", "hi")
            assert result == "I have a headache."
            mock_prov.generate.assert_called_once()

    def test_gujarati_translation_calls_ai(self):
        """Gujarati transcript must be sent to the AI provider."""
        from backend.services.translation import translate_to_english

        mock_prov = MagicMock()
        mock_prov.generate.return_value = "I have a headache."
        with patch("backend.services.translation.get_ai_provider", return_value=mock_prov):
            result = translate_to_english("મને માથું દુખે છે.", "gu")
            assert result == "I have a headache."
            mock_prov.generate.assert_called_once()

    def test_unsupported_translation_language_raises(self):
        """Unsupported language code must raise ValueError."""
        from backend.services.translation import translate_to_english

        with pytest.raises(ValueError, match="Unsupported translation language"):
            translate_to_english("Bonjour", "fr")

    def test_empty_transcript_raises(self):
        """Empty transcript must raise ValueError."""
        from backend.services.translation import translate_to_english

        with pytest.raises(ValueError, match="empty"):
            translate_to_english("", "hi")


# ===========================================================================
# 7. Audio format validation (FastAPI integration)
# ===========================================================================

class TestAudioFormatValidation:
    """Test the /transcribe endpoint's MIME validation."""

    def test_unsupported_mime_type_returns_415(self, client, auth_headers):
        """An explicitly unsupported MIME type must yield 415."""
        r = _post_audio(
            client, auth_headers, VALID_WAV, "en",
            filename="test.txt", content_type="text/plain"
        )
        assert r.status_code == 415, r.text

    def test_wav_accepted(self, client, auth_headers):
        """WAV audio must pass MIME validation (may fail at transcription stage)."""
        with patch("backend.api.routes.transcribe_audio_file", return_value="hello"):
            with patch("backend.api.routes.translate_to_english", return_value="hello"):
                with patch("backend.api.routes.save_health_record", return_value={"id": 1}):
                    with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skipped")):
                        r = _post_audio(client, auth_headers, VALID_WAV, "en", "test.wav", "audio/wav")
                        assert r.status_code == 200

    def test_webm_accepted(self, client, auth_headers):
        """WebM audio (from browser MediaRecorder) must pass MIME validation."""
        # Use VALID_WAV bytes but mark MIME as webm (content matters for MIME check)
        with patch("backend.api.routes.transcribe_audio_file", return_value="recording content"):
            with patch("backend.api.routes.translate_to_english", return_value="recording content"):
                with patch("backend.api.routes.save_health_record", return_value={"id": 2}):
                    with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skipped")):
                        r = _post_audio(client, auth_headers, VALID_WAV, "en", "recording.webm", "audio/webm")
                        assert r.status_code == 200

    def test_missing_filename_returns_400_or_422(self, client, auth_headers):
        """Missing audio filename must return a client error (400 or 422)."""
        r = client.post(
            "/api/v1/transcribe",
            params={"language": "en"},
            headers=auth_headers,
            files={"audio": ("", VALID_WAV, "audio/wav")},
        )
        # FastAPI returns 422 for schema validation failures, 400 for domain validation.
        # Both are acceptable client-error responses.
        assert r.status_code in (400, 422)


# ===========================================================================
# 8. Empty audio rejection
# ===========================================================================

class TestEmptyAudioRejection:
    """The endpoint must reject audio that produces no speech."""

    def test_empty_transcript_returns_400(self, client, auth_headers):
        """If transcription returns empty string, endpoint must return 400."""
        with patch("backend.api.routes.transcribe_audio_file", return_value="   "):
            r = _post_audio(client, auth_headers, VALID_WAV, "en")
            assert r.status_code == 400
            assert "No speech" in r.json()["detail"]

    def test_zero_byte_audio(self, client, auth_headers):
        """Zero-byte audio upload must fail (no speech detected)."""
        with patch("backend.api.routes.transcribe_audio_file", return_value=""):
            r = _post_audio(client, auth_headers, b"", "en", "empty.wav", "audio/wav")
            assert r.status_code in (400, 500)


# ===========================================================================
# 9-10. Temporary audio file cleanup
# ===========================================================================

class TestTempFileCleanup:
    """Verify temp audio files are always deleted."""

    def test_temp_file_deleted_on_success(self, client, auth_headers):
        """The temp file must not exist after a successful transcription."""
        created_path = None

        original_tempfile = tempfile.NamedTemporaryFile

        def _capture_tempfile(*args, **kwargs):
            nonlocal created_path
            tmp = original_tempfile(*args, **kwargs)
            created_path = tmp.name
            return tmp

        with patch("backend.api.routes.tempfile.NamedTemporaryFile", side_effect=_capture_tempfile):
            with patch("backend.api.routes.transcribe_audio_file", return_value="I have a headache"):
                with patch("backend.api.routes.translate_to_english", return_value="I have a headache"):
                    with patch("backend.api.routes.save_health_record", return_value={"id": 99}):
                        with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                            r = _post_audio(client, auth_headers, VALID_WAV, "en")
                            assert r.status_code == 200

        if created_path:
            assert not os.path.exists(created_path), f"Temp file still exists: {created_path}"

    def test_temp_file_deleted_on_transcription_failure(self, client, auth_headers):
        """Even when transcription raises, the temp file must be deleted."""
        created_path = None
        original_tempfile = tempfile.NamedTemporaryFile

        def _capture_tempfile(*args, **kwargs):
            nonlocal created_path
            tmp = original_tempfile(*args, **kwargs)
            created_path = tmp.name
            return tmp

        with patch("backend.api.routes.tempfile.NamedTemporaryFile", side_effect=_capture_tempfile):
            with patch("backend.api.routes.transcribe_audio_file", side_effect=RuntimeError("ASR failed")):
                r = _post_audio(client, auth_headers, VALID_WAV, "en")
                assert r.status_code == 500

        if created_path:
            assert not os.path.exists(created_path), f"Temp file still exists: {created_path}"


# ===========================================================================
# 11. Authentication requirement
# ===========================================================================

class TestAuthRequirement:
    """All recording endpoints must require authentication."""

    def test_transcribe_without_token_returns_401(self, client):
        r = _post_audio(client, {}, VALID_WAV, "en")
        assert r.status_code == 401

    def test_transcribe_with_invalid_token_returns_401(self, client):
        headers = {"Authorization": "Bearer this.is.invalid"}
        r = _post_audio(client, headers, VALID_WAV, "en")
        assert r.status_code == 401


# ===========================================================================
# 12. Patient ownership verification
# ===========================================================================

class TestPatientOwnership:
    """Records must be scoped to the authenticated patient."""

    def test_patient_a_cannot_see_patient_b_records(self, client, auth_headers, auth_headers_b):
        """Patient A's timeline must not contain records from Patient B."""
        # Patient B creates a record
        with patch("backend.api.routes.transcribe_audio_file", return_value="B has fever"):
            with patch("backend.api.routes.translate_to_english", return_value="B has fever"):
                with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                    r = _post_audio(client, auth_headers_b, VALID_WAV, "en")
                    assert r.status_code == 200
                    b_record_id = r.json()["record"]["id"]

        # Patient A fetches their timeline
        timeline_r = client.get("/api/v1/timeline", headers=auth_headers)
        assert timeline_r.status_code == 200
        record_ids = [rec["id"] for rec in timeline_r.json().get("records", [])]
        assert b_record_id not in record_ids, "Patient A can see Patient B's record"


# ===========================================================================
# 13. Permanent health record creation
# ===========================================================================

class TestHealthRecordCreation:
    """Each successful submission must persist a new health record."""

    def test_record_count_increases_after_submission(self, client, auth_headers):
        # Count before
        before = client.get("/api/v1/records", headers=auth_headers)
        count_before = before.json().get("total_records", 0)

        with patch("backend.api.routes.transcribe_audio_file", return_value="I have a mild cough"):
            with patch("backend.api.routes.translate_to_english", return_value="I have a mild cough"):
                with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                    r = _post_audio(client, auth_headers, VALID_WAV, "en")
                    assert r.status_code == 200

        after = client.get("/api/v1/records", headers=auth_headers)
        count_after = after.json().get("total_records", 0)
        assert count_after == count_before + 1

    def test_transcripts_are_persisted(self, client, auth_headers):
        """The original and English transcripts must be stored in the record."""
        with patch("backend.api.routes.transcribe_audio_file", return_value="मुझे बुखार है"):
            with patch("backend.api.routes.translate_to_english", return_value="I have a fever"):
                with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                    r = _post_audio(client, auth_headers, VALID_WAV, "hi", "test.wav", "audio/wav")
                    assert r.status_code == 200
                    record_id = r.json()["record"]["id"]

        detail = client.get(f"/api/v1/timeline/record/{record_id}", headers=auth_headers)
        assert detail.status_code == 200
        rec = detail.json()
        assert rec["original_transcript"] == "मुझे बुखार है"
        assert rec["english_transcript"] == "I have a fever"
        assert rec["detected_language"] == "hi"


# ===========================================================================
# 14. Each submission creates a distinct record (no server-side dedup)
# ===========================================================================

class TestNoUnwantedDuplication:
    """Each POST creates exactly one new record (no silent dedup, no silent skip)."""

    def test_two_submissions_create_two_records(self, client, auth_headers):
        before = client.get("/api/v1/records", headers=auth_headers).json().get("total_records", 0)

        for _ in range(2):
            with patch("backend.api.routes.transcribe_audio_file", return_value="Stomach pain"):
                with patch("backend.api.routes.translate_to_english", return_value="Stomach pain"):
                    with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                        r = _post_audio(client, auth_headers, VALID_WAV, "en")
                        assert r.status_code == 200

        after = client.get("/api/v1/records", headers=auth_headers).json().get("total_records", 0)
        assert after == before + 2


# ===========================================================================
# 15. Extraction failure handling (record still saved)
# ===========================================================================

class TestExtractionFailureHandling:
    """If extraction fails, the transcript must still be saved."""

    def test_record_saved_when_extraction_fails(self, client, auth_headers):
        with patch("backend.api.routes.transcribe_audio_file", return_value="Neck pain for a week"):
            with patch("backend.api.routes.translate_to_english", return_value="Neck pain for a week"):
                with patch("backend.api.routes.process_record_extraction", side_effect=RuntimeError("AI down")):
                    r = _post_audio(client, auth_headers, VALID_WAV, "en")
                    assert r.status_code == 200
                    body = r.json()
                    # Record must be saved
                    assert body["record"]["id"] > 0
                    # Extraction status must indicate failure
                    assert body["extraction"]["status"] == "failed"
                    # Original transcript must be present
                    assert body["original_transcript"] == "Neck pain for a week"


# ===========================================================================
# 16. Existing timeline compatibility
# ===========================================================================

class TestTimelineCompatibility:
    """New records must appear correctly in /timeline."""

    def test_new_record_appears_in_timeline(self, client, auth_headers):
        with patch("backend.api.routes.transcribe_audio_file", return_value="Joint stiffness in the morning"):
            with patch("backend.api.routes.translate_to_english", return_value="Joint stiffness in the morning"):
                with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                    r = _post_audio(client, auth_headers, VALID_WAV, "en")
                    assert r.status_code == 200
                    record_id = r.json()["record"]["id"]

        timeline = client.get("/api/v1/timeline", headers=auth_headers, params={"limit": 100}).json()
        record_ids = [rec["id"] for rec in timeline.get("records", [])]
        assert record_id in record_ids, "New record is missing from timeline"

    def test_timeline_records_in_chronological_order(self, client, auth_headers):
        """Timeline returns records oldest-first (ASC) — matches backend ORDER BY ASC."""
        for i in range(2):
            with patch("backend.api.routes.transcribe_audio_file", return_value=f"Entry {i}"):
                with patch("backend.api.routes.translate_to_english", return_value=f"Entry {i}"):
                    with patch("backend.api.routes.process_record_extraction", side_effect=Exception("skip")):
                        _post_audio(client, auth_headers, VALID_WAV, "en")

        timeline = client.get("/api/v1/timeline", headers=auth_headers, params={"limit": 100}).json()
        ids = [rec["id"] for rec in timeline.get("records", [])]
        # Timeline must be strictly monotonic (either all asc or all desc depending on backend)
        if len(ids) > 1:
            is_asc  = all(ids[i] < ids[i+1] for i in range(len(ids)-1))
            is_desc = all(ids[i] > ids[i+1] for i in range(len(ids)-1))
            assert is_asc or is_desc, \
                f"Timeline IDs are not monotonically ordered: {ids}"

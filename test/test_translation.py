"""
CareTrace – Translation service tests (no AI call needed for English passthrough).
"""

import pytest
from backend.services.translation import translate_to_english


class TestTranslationPassthrough:
    def test_english_passthrough(self):
        """English transcripts must be returned unchanged (no AI called)."""
        text = "I have had a headache for two days."
        result = translate_to_english(text, "en")
        assert result == text

    def test_english_whitespace_stripped(self):
        text = "  I have a fever.  "
        result = translate_to_english(text, "en")
        assert result == text.strip()

    def test_empty_transcript_raises(self):
        with pytest.raises(ValueError, match="empty"):
            translate_to_english("", "en")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValueError, match="empty"):
            translate_to_english("   ", "hi")

    def test_unsupported_language_raises(self):
        with pytest.raises(ValueError, match="Unsupported"):
            translate_to_english("some text", "fr")

    def test_unsupported_language_code_raises(self):
        with pytest.raises(ValueError):
            translate_to_english("some text", "es")

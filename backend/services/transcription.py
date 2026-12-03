"""
CareTrace – Speech-to-text transcription service.

Supported languages:
  - 'en' → English  (Faster-Whisper with language='en')
  - 'hi' → Hindi    (IndicConformer primary, Whisper fallback)
  - 'gu' → Gujarati (IndicConformer primary, Whisper fallback)

ASR_BACKEND env var:
  'indic_conformer' (default) – uses IndicConformer for hi/gu, Whisper for en
  'whisper'                   – uses Whisper for all languages
"""

import threading
from functools import lru_cache
from faster_whisper import WhisperModel

from config.settings import (
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE,
    ASR_BACKEND,
    INDIC_CONFORMER_MODEL,
    INDIC_DECODER,
)


# ==========================================
# MODEL CONFIGURATION (see config/settings.py)
# ==========================================

MODEL_SIZE = WHISPER_MODEL          # default: "large-v3-turbo"
DEVICE = WHISPER_DEVICE
COMPUTE_TYPE = WHISPER_COMPUTE_TYPE

# All languages supported by this service
SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "gu": "Gujarati",
}

# Languages that use IndicConformer (Whisper handles 'en' directly)
INDIC_LANGUAGES = {"hi", "gu"}


# ==========================================
# LOAD WHISPER MODEL
# ==========================================

_load_lock = threading.RLock()


@lru_cache(maxsize=1)
def _load_whisper_model_cached():
    """
    Load the Whisper model once and reuse it
    for subsequent transcription requests.
    """

    print(f"Loading Whisper model: {MODEL_SIZE}")

    model = WhisperModel(
        MODEL_SIZE,
        device=DEVICE,
        compute_type=COMPUTE_TYPE,
    )

    print("Whisper model loaded successfully!")

    return model


# ==========================================
# TRANSCRIPTION FUNCTIONS
# ==========================================

def _transcribe_whisper(
    audio_path: str,
    language: str,
) -> str:
    """
    Transcribe an audio file using local Faster-Whisper.

    Args:
        audio_path: Path to the audio file.
        language:   BCP-47 language code ('en', 'hi', 'gu').

    Returns:
        Transcribed text in the specified language.
    """

    model = load_whisper_model()

    lang_name = SUPPORTED_LANGUAGES.get(language, language)
    print(f"Starting {lang_name} transcription with Whisper...")

    segments, info = model.transcribe(
        audio_path,
        language=language,
        task="transcribe",
        beam_size=5,
        vad_filter=True,
    )

    transcript_parts = [segment.text.strip() for segment in segments]
    transcript = " ".join(transcript_parts).strip()

    print(f"Detected language: {info.language}")
    print("Whisper transcription completed!")

    return transcript


# ==========================================
# INDICCONFORMER (AI4Bharat) BACKEND
# ==========================================

@lru_cache(maxsize=1)
def _load_indic_conformer_cached():
    """
    Load IndicConformer once. The model on Hugging Face is gated:
    accept its terms on the model page and run `huggingface-cli login` once.
    """
    from transformers import AutoModel

    print(f"Loading IndicConformer: {INDIC_CONFORMER_MODEL}")
    model = AutoModel.from_pretrained(
        INDIC_CONFORMER_MODEL, trust_remote_code=True
    )
    print("IndicConformer loaded successfully!")
    return model


def _transcribe_indic_conformer(audio_path: str, language: str) -> str:
    import torch
    from faster_whisper.audio import decode_audio

    # decode_audio handles wav/mp3/m4a and returns 16 kHz mono float32
    samples = decode_audio(audio_path, sampling_rate=16000)
    wav = torch.from_numpy(samples).unsqueeze(0)  # [1, samples]

    model = load_indic_conformer()
    with torch.no_grad():
        text = model(wav, language, INDIC_DECODER)

    if isinstance(text, (list, tuple)):
        text = text[0]
    return str(text).strip()


# ==========================================
# PUBLIC ENTRY POINT
# ==========================================

def transcribe_audio_file(
    audio_path: str,
    language: str,
) -> str:
    """
    Transcribe an audio file in the specified language.

    - 'en' → Faster-Whisper (English)
    - 'hi' → IndicConformer primary, Whisper fallback
    - 'gu' → IndicConformer primary, Whisper fallback

    Set ASR_BACKEND=whisper to force Whisper for all languages.

    Args:
        audio_path: Absolute path to the audio file.
        language:   'en', 'hi', or 'gu'.

    Returns:
        Transcribed text in the original language.

    Raises:
        ValueError: Unsupported language code.
        RuntimeError: Transcription failed completely.
    """

    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported language '{language}'. "
            "Supported: 'en' (English), 'hi' (Hindi), 'gu' (Gujarati)."
        )

    # English is always handled by Whisper (IndicConformer is Indic-only)
    if language == "en":
        return _transcribe_whisper(audio_path, language="en")

    # Hindi / Gujarati: IndicConformer primary, Whisper fallback
    if ASR_BACKEND == "indic_conformer":
        try:
            return _transcribe_indic_conformer(audio_path, language)
        except Exception as error:  # noqa: BLE001
            print(
                f"[WARNING] IndicConformer failed ({error!r}); "
                "falling back to Whisper."
            )

    return _transcribe_whisper(audio_path, language)


# ==========================================
# WARM-UP (load models at server start)
# ==========================================

def load_whisper_model():
    with _load_lock:  # a request arriving mid-warm-up waits instead of loading twice
        return _load_whisper_model_cached()


def load_indic_conformer():
    with _load_lock:
        return _load_indic_conformer_cached()


def preload_models() -> None:
    """Load the speech model now so the first request is fast."""
    try:
        if ASR_BACKEND == "indic_conformer":
            try:
                load_indic_conformer()
                return
            except Exception as error:  # noqa: BLE001
                print(f"[WARNING] IndicConformer preload failed ({error!r}); loading Whisper.")
        load_whisper_model()
    except Exception as error:  # noqa: BLE001
        print(f"[WARNING] Model preload failed: {error!r}")

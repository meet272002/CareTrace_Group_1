"""
CareTrace – Audio recorder Streamlit component.

Wraps the browser-native MediaRecorder HTML component and returns
the recorded audio as bytes to Python.

Usage:
    from frontend.components.audio_recorder.component import audio_recorder
    result = audio_recorder()
    if result:
        audio_bytes = result["audio_bytes"]
        mime_type   = result["mime_type"]
        filename    = result["filename"]
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Optional

import streamlit.components.v1 as components


# Absolute path to the HTML component directory
_COMPONENT_DIR = Path(__file__).parent.resolve()

# Declare the component (bidirectional; reads value via setComponentValue)
_audio_recorder = components.declare_component(
    "audio_recorder",
    path=str(_COMPONENT_DIR),
)


def audio_recorder(key: Optional[str] = None) -> Optional[dict]:
    """
    Render the in-browser microphone recorder component.

    Returns None if no recording has been submitted yet, or a dict:
        {
            "audio_bytes": bytes,   # raw audio data
            "mime_type":   str,     # e.g. "audio/webm"
            "filename":    str,     # e.g. "recording.webm"
            "size_bytes":  int,     # file size in bytes
        }

    The component handles all UI states internally (idle, recording,
    preview, submit).  Python only receives data after the user clicks
    "Submit Recording".
    """
    raw = _audio_recorder(key=key, default=None)
    if raw is None:
        return None

    # Decode base64 → bytes
    try:
        audio_bytes = base64.b64decode(raw["audio_base64"])
    except Exception:
        return None

    return {
        "audio_bytes": audio_bytes,
        "mime_type":   raw.get("mime_type", "audio/webm"),
        "filename":    raw.get("filename", "recording.webm"),
        "size_bytes":  raw.get("size_bytes", len(audio_bytes)),
    }

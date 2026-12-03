"""
CareTrace – Hybrid AI provider abstraction.

Primary:  Google Gemini (via google-genai SDK)
Fallback: Ollama (local LLM)

Usage
-----
provider = get_ai_provider()
response_text = provider.generate(system_prompt, user_prompt)
json_response = provider.generate_json(system_prompt, user_prompt, schema_dict)

The provider chosen is logged (without exposing credentials or health data).
If both providers fail, RuntimeError is raised with a meaningful message.
"""

import json
import logging
from typing import Any, Optional

import requests

from config.settings import (
    AI_FALLBACK_PROVIDER,
    AI_PRIMARY_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Base interface
# ---------------------------------------------------------------------------

class AIProvider:
    """Abstract AI provider interface."""

    name: str = "base"

    def generate(self, system_prompt: str, user_prompt: str, timeout: int = 120) -> str:
        raise NotImplementedError

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[dict] = None,
        timeout: int = 120,
    ) -> str:
        """Generate a response constrained to JSON. Returns the raw JSON string."""
        raise NotImplementedError

    def is_available(self) -> bool:
        """Quick health check without sending real user data."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Gemini provider
# ---------------------------------------------------------------------------

class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not GEMINI_API_KEY or not GEMINI_API_KEY.strip():
                raise RuntimeError(
                    "Gemini API key is missing. Set GEMINI_API_KEY in .env."
                )
            from google import genai  # type: ignore
            self._client = genai.Client(api_key=GEMINI_API_KEY)
        return self._client

    def is_available(self) -> bool:
        try:
            self._get_client()
            return True
        except Exception:
            return False

    def generate(self, system_prompt: str, user_prompt: str, timeout: int = 120) -> str:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = self._get_client()
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.0,
            ),
        )
        text = response.text
        if not text or not text.strip():
            raise RuntimeError("Gemini returned an empty response.")
        return text.strip()

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[dict] = None,
        timeout: int = 120,
    ) -> str:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = self._get_client()

        mime = "application/json"
        config_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": 0.0,
            "response_mime_type": mime,
        }
        if schema:
            # Pass JSON schema as response_schema when supported
            try:
                config_kwargs["response_schema"] = schema
            except Exception:
                pass  # Older SDK versions may not support this; fall through

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        text = response.text
        if not text or not text.strip():
            raise RuntimeError("Gemini returned an empty JSON response.")
        return text.strip()


# ---------------------------------------------------------------------------
# Ollama provider
# ---------------------------------------------------------------------------

class OllamaProvider(AIProvider):
    name = "ollama"

    def is_available(self) -> bool:
        try:
            r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def generate(self, system_prompt: str, user_prompt: str, timeout: int = OLLAMA_TIMEOUT) -> str:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=timeout,
        )
        response.raise_for_status()
        text = response.json()["message"]["content"].strip()
        if not text:
            raise RuntimeError("Ollama returned an empty response.")
        return text

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[dict] = None,
        timeout: int = OLLAMA_TIMEOUT,
    ) -> str:
        body: dict[str, Any] = {
            "model": OLLAMA_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": 0},
        }
        if schema:
            body["format"] = schema

        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=body,
            timeout=timeout,
        )
        response.raise_for_status()
        text = response.json()["message"]["content"].strip()
        if not text:
            raise RuntimeError("Ollama returned an empty JSON response.")
        return text


# ---------------------------------------------------------------------------
# Provider registry & factory
# ---------------------------------------------------------------------------

_PROVIDERS: dict[str, type[AIProvider]] = {
    "gemini": GeminiProvider,
    "ollama": OllamaProvider,
}


def _make_provider(name: str) -> AIProvider:
    cls = _PROVIDERS.get(name.lower())
    if cls is None:
        raise ValueError(f"Unknown AI provider: '{name}'. Valid options: {list(_PROVIDERS)}")
    return cls()


class HybridAIProvider(AIProvider):
    """
    Tries the primary provider first; falls back to secondary on any error.
    Never exposes credentials or health data in log messages.
    """

    name = "hybrid"

    def __init__(self):
        self._primary = _make_provider(AI_PRIMARY_PROVIDER)
        self._fallback = _make_provider(AI_FALLBACK_PROVIDER)

    def _call_with_fallback(self, method: str, *args, **kwargs) -> tuple[str, str]:
        """
        Returns (result, provider_name).
        Raises RuntimeError if both providers fail.
        """
        try:
            result = getattr(self._primary, method)(*args, **kwargs)
            logger.info("[AI] Used provider: %s", self._primary.name)
            return result, self._primary.name
        except Exception as primary_err:
            logger.warning(
                "[AI] Primary error code=%s status=%s",
                getattr(primary_err, "code", None),
                getattr(primary_err, "status", None),
            )

        try:
            result = getattr(self._fallback, method)(*args, **kwargs)
            logger.info("[AI] Used fallback provider: %s", self._fallback.name)
            return result, self._fallback.name
        except Exception as fallback_err:
            raise RuntimeError(
                f"Both AI providers failed. "
                f"Primary ({self._primary.name}): unavailable or errored. "
                f"Fallback ({self._fallback.name}): {type(fallback_err).__name__}."
            ) from fallback_err

    def generate(self, system_prompt: str, user_prompt: str, timeout: int = 120) -> str:
        result, _ = self._call_with_fallback("generate", system_prompt, user_prompt, timeout)
        return result

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[dict] = None,
        timeout: int = 120,
    ) -> str:
        result, _ = self._call_with_fallback("generate_json", system_prompt, user_prompt, schema, timeout)
        return result

    def is_available(self) -> bool:
        return self._primary.is_available() or self._fallback.is_available()


# ---------------------------------------------------------------------------
# Public singleton
# ---------------------------------------------------------------------------

_hybrid_provider: Optional[HybridAIProvider] = None


def get_ai_provider() -> HybridAIProvider:
    """Return the shared HybridAIProvider instance."""
    global _hybrid_provider
    if _hybrid_provider is None:
        _hybrid_provider = HybridAIProvider()
    return _hybrid_provider

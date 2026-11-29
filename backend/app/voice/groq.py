"""Groq Whisper adapter (free tier). OpenAI-compatible POST {base}/audio/transcriptions.

Free-tier fallback added because the team is on free tiers only (see DECISIONS.md).
Whisper takes a single language and a text `prompt`; we feed it the same dictionary terms and
continuity text that `context.build()` produced for Wispr.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings
from app.voice.base import http, normalize_lang
from app.voice.context import hint_terms
from app.voice.types import (
    BadRequest,
    PayloadTooLarge,
    ProviderAuthError,
    ProviderError,
    ProviderResult,
    ProviderUnavailable,
    TranscribeExtra,
)


class GroqProvider:
    name = "groq"

    def available(self) -> bool:
        return bool(get_settings().groq_api_key)

    async def transcribe(self, wav: bytes, language: list[str], context: dict[str, Any],
                         extra: TranscribeExtra | None = None) -> ProviderResult:
        s = get_settings()
        if not s.groq_api_key:
            raise ProviderUnavailable("GROQ_API_KEY not set")
        before = ((context.get("textbox_contents") or {}).get("before_text") or "")[-200:]
        prompt = ", ".join(hint_terms(context, 40))
        if before:
            prompt = f"{prompt}. {before}" if prompt else before
        data: dict[str, Any] = {"model": s.groq_stt_model, "response_format": "verbose_json", "temperature": "0"}
        if language:
            data["language"] = language[0]
        if prompt:
            data["prompt"] = prompt[:380]  # Groq caps prompts (896 by its count); Whisper only uses ~224 tokens anyway
        try:
            r = await http().post(f"{s.groq_base_url.rstrip('/')}/audio/transcriptions", data=data,
                                  files={"file": ("audio.wav", wav, "audio/wav")},
                                  headers={"Authorization": f"Bearer {s.groq_api_key}"}, timeout=s.stt_timeout_s)
        except httpx.TimeoutException as e:
            raise ProviderError("groq timeout", retryable=True) from e
        except httpx.HTTPError as e:
            raise ProviderError(f"groq network error: {e}", retryable=True) from e
        if r.status_code == 401:
            raise ProviderAuthError("groq unauthorized (check GROQ_API_KEY)", status=401)
        if r.status_code == 413:
            raise PayloadTooLarge("groq payload too large", status=413)
        if r.status_code in (400, 422):
            raise BadRequest(f"groq bad request: {r.text[:300]}", status=r.status_code)
        if r.status_code == 429 or r.status_code >= 500:
            raise ProviderError(f"groq {r.status_code}", status=r.status_code, retryable=True)
        if r.status_code != 200:
            raise ProviderError(f"groq {r.status_code}: {r.text[:200]}", status=r.status_code)
        body = r.json()
        return ProviderResult(text=(body.get("text") or "").strip(),
                              detected_language=normalize_lang(body.get("language")),
                              request_id=r.headers.get("x-request-id"), latency_ms=None)

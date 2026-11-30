"""Sarvam STT adapter (docs.sarvam.ai): POST https://api.sarvam.ai/speech-to-text (multipart).

Header `api-subscription-key`. Fields: file, model (saaras:v4), language_code (ta-IN | unknown),
mode (transcribe | codemix | verbatim ...), keyterms (JSON list, <=50, saaras:v4 only).
Sync REST accepts audio under 30 s, so longer audio is split on silence and joined.
Response: {request_id, transcript, language_code}.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import get_settings
from app.voice import audio
from app.voice.base import http, normalize_lang
from app.voice.context import hint_terms
from app.voice.types import (
    BadRequest,
    ProviderAuthError,
    ProviderError,
    ProviderResult,
    ProviderUnavailable,
    TranscribeExtra,
)

URL = "https://api.sarvam.ai/speech-to-text"
SYNC_MAX_MS = 29_000
from app import langs as _langs  # noqa: E402

# All 22 scheduled languages + English (app/langs.py). Odia is "od-IN" at Sarvam.
LOCALE = {lang.code: lang.sarvam_stt for lang in _langs.LANGS if lang.sarvam_stt}


class SarvamProvider:
    name = "sarvam"

    def available(self) -> bool:
        return bool(get_settings().sarvam_api_key)

    async def transcribe(self, wav: bytes, language: list[str], context: dict[str, Any],
                         extra: TranscribeExtra | None = None) -> ProviderResult:
        s = get_settings()
        if not s.sarvam_api_key:
            raise ProviderUnavailable("SARVAM_API_KEY not set")
        indic = [lang for lang in language if lang != "en"]
        if indic:
            lang_code = LOCALE.get(indic[0], "unknown")
        elif language:
            lang_code = LOCALE.get(language[0], "unknown")
        else:
            lang_code = "unknown"
        # Code-mixed speech (e.g. ["ta", "en"] = Tanglish) uses Sarvam's codemix mode.
        mode = "codemix" if indic and "en" in language else "transcribe"
        # Sarvam rejects keyterms containing ',' or ';' ("3, 4, 5"): drop those
        terms = [x for x in hint_terms(context) if ',' not in x and ';' not in x]

        texts: list[str] = []
        detected: str | None = None
        request_id: str | None = None
        for chunk in audio.split_to_max(wav, SYNC_MAX_MS):
            data = {"model": s.sarvam_stt_model, "language_code": lang_code, "mode": mode}
            if terms and s.sarvam_stt_model.endswith("v4"):
                data["keyterms"] = json.dumps(terms, ensure_ascii=False)
            try:
                r = await http().post(URL, data=data, files={"file": ("audio.wav", chunk, "audio/wav")},
                                      headers={"api-subscription-key": s.sarvam_api_key},
                                      timeout=s.stt_timeout_s)
            except httpx.TimeoutException as e:
                raise ProviderError("sarvam timeout", retryable=True) from e
            except httpx.HTTPError as e:
                raise ProviderError(f"sarvam network error: {e}", retryable=True) from e
            if r.status_code == 403:
                raise ProviderAuthError("sarvam forbidden (check SARVAM_API_KEY)", status=403)
            if r.status_code in (400, 422):
                raise BadRequest(f"sarvam bad request: {r.text[:300]}", status=r.status_code)
            if r.status_code == 429 or r.status_code >= 500:
                raise ProviderError(f"sarvam {r.status_code}", status=r.status_code, retryable=True)
            if r.status_code != 200:
                raise ProviderError(f"sarvam {r.status_code}: {r.text[:200]}", status=r.status_code)
            body = r.json()
            texts.append((body.get("transcript") or "").strip())
            detected = detected or normalize_lang(body.get("language_code"))
            request_id = request_id or body.get("request_id")
        return ProviderResult(text=" ".join(t for t in texts if t), detected_language=detected,
                              request_id=request_id, latency_ms=None)

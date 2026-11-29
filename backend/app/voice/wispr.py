"""Wispr Flow REST client (api-docs.wisprflow.ai).

POST {base}/api           Bearer <org API key>   body {audio(b64 16k wav), language[], context{}}
POST {base}/client_api    Bearer <client JWT>
POST {base}/generate_access_token   {client_id, duration_secs, metadata} -> {access_token, expires_in}
GET  {base}/warmup_dash   keep-alive ~60 s
Response: {id, text, detected_language, total_time (ms), generated_tokens}
Errors: 400, 401, 413, 500 with {"detail": "..."}
"""

from __future__ import annotations

import base64
import logging
import time
from typing import Any

import httpx

from app.config import get_settings
from app.voice.base import http, normalize_lang
from app.voice.types import (
    BadRequest,
    PayloadTooLarge,
    ProviderAuthError,
    ProviderError,
    ProviderResult,
    ProviderUnavailable,
    TranscribeExtra,
)

log = logging.getLogger("notesmate.wispr")

_last_warmup = 0.0
WARMUP_EVERY_S = 60.0
last_auth_error: str | None = None


def _headers() -> dict[str, str]:
    key = get_settings().wispr_api_key
    if not key:
        raise ProviderUnavailable("WISPR_API_KEY not set")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _legacy_properties(language: list[str], context: dict[str, Any]) -> dict[str, Any]:
    tb = context.get("textbox_contents") or {}
    return {
        "language": language[0] if language else "en",
        "app_type": (context.get("app") or {}).get("type", "other"),
        "dictionary": context.get("dictionary_context", []),
        "before_text": tb.get("before_text", ""),
        "selected_text": tb.get("selected_text", ""),
        "after_text": tb.get("after_text", ""),
    }


class WisprProvider:
    name = "wispr"

    def available(self) -> bool:
        return bool(get_settings().wispr_api_key)

    async def transcribe(self, wav: bytes, language: list[str], context: dict[str, Any],
                         extra: TranscribeExtra | None = None) -> ProviderResult:
        global last_auth_error
        s = get_settings()
        body: dict[str, Any] = {"audio": base64.b64encode(wav).decode("ascii"), "context": context}
        if language:
            body["language"] = language
        url = f"{s.wispr_base_url.rstrip('/')}/api"
        resp = await self._post(url, body)
        if resp.status_code in (400, 422):
            # Docs inconsistency (plan §3.1): OpenAPI marks legacy `properties` required.
            log.warning("wispr %s, retrying with legacy properties: %s", resp.status_code, resp.text[:300])
            body["properties"] = _legacy_properties(language, context)
            resp = await self._post(url, body)
        if resp.status_code == 401:
            last_auth_error = f"401 at {time.strftime('%H:%M:%S')}: {resp.text[:200]}"
            log.error("WISPR 401: bad or expired API key. %s", resp.text[:200])
            raise ProviderAuthError("wispr unauthorized (check WISPR_API_KEY)", status=401)
        if resp.status_code == 413:
            raise PayloadTooLarge("wispr payload too large", status=413)
        if resp.status_code in (400, 422):
            raise BadRequest(f"wispr bad request: {resp.text[:300]}", status=resp.status_code)
        if resp.status_code >= 500:
            raise ProviderError(f"wispr {resp.status_code}: {resp.text[:200]}", status=resp.status_code,
                                retryable=True)
        if resp.status_code != 200:
            raise ProviderError(f"wispr {resp.status_code}: {resp.text[:200]}", status=resp.status_code)
        data = resp.json()
        last_auth_error = None
        total = data.get("total_time")
        return ProviderResult(
            text=(data.get("text") or "").strip(),
            detected_language=normalize_lang(data.get("detected_language")),
            request_id=data.get("id"),
            latency_ms=int(total) if isinstance(total, int | float) else None,
        )

    async def _post(self, url: str, body: dict[str, Any]) -> httpx.Response:
        try:
            return await http().post(url, json=body, headers=_headers(), timeout=get_settings().stt_timeout_s)
        except httpx.TimeoutException as e:
            raise ProviderError("wispr timeout", retryable=True) from e
        except httpx.HTTPError as e:
            raise ProviderError(f"wispr network error: {e}", retryable=True) from e


async def warmup(force: bool = False) -> bool:
    """GET warmup_dash at most once per 60 s. Returns True if a request was made and succeeded."""
    global _last_warmup
    s = get_settings()
    if not s.wispr_api_key:
        return False
    now = time.monotonic()
    if not force and now - _last_warmup < WARMUP_EVERY_S:
        return False
    _last_warmup = now
    try:
        r = await http().get(f"{s.wispr_base_url.rstrip('/')}/warmup_dash", headers=_headers(), timeout=10)
        return r.is_success
    except httpx.HTTPError as e:
        log.info("wispr warmup failed: %s", e)
        return False


async def generate_access_token(client_id: str, duration_secs: int = 900,
                                metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    """Mint a short-lived client JWT (Phase 9 WebSocket path). The org key never leaves the server."""
    s = get_settings()
    r = await http().post(
        f"{s.wispr_base_url.rstrip('/')}/generate_access_token",
        json={"client_id": client_id, "duration_secs": duration_secs, "metadata": metadata or {}},
        headers=_headers(), timeout=15,
    )
    if r.status_code == 401:
        raise ProviderAuthError("wispr unauthorized minting token", status=401)
    r.raise_for_status()
    return r.json()

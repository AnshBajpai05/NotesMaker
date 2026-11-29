from __future__ import annotations

from typing import Any, Protocol

import httpx

from app.voice.types import ProviderResult, TranscribeExtra

# ISO 639-1 <-> names, used to normalise provider language outputs.
LANG_NAMES = {
    "en": "english", "ta": "tamil", "hi": "hindi", "te": "telugu", "kn": "kannada", "ml": "malayalam",
    "bn": "bengali", "mr": "marathi", "gu": "gujarati", "pa": "punjabi", "or": "odia", "ur": "urdu",
}
NAME_TO_CODE = {v: k for k, v in LANG_NAMES.items()}


def normalize_lang(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip().lower()
    if v in NAME_TO_CODE:
        return NAME_TO_CODE[v]
    v = v.split("-")[0].split("_")[0]
    if v == "od":
        return "or"
    return v or None


class SttProvider(Protocol):
    name: str

    def available(self) -> bool: ...

    async def transcribe(self, wav: bytes, language: list[str], context: dict[str, Any],
                         extra: TranscribeExtra | None) -> ProviderResult: ...


_client: httpx.AsyncClient | None = None


def http() -> httpx.AsyncClient:
    """One shared client so Wispr warm-up actually keeps a warm connection."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=10.0),
            limits=httpx.Limits(max_keepalive_connections=10, keepalive_expiry=60.0),
        )
    return _client


async def close_http() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None

"""Text-to-speech behind one interface, cached by SHA-1 of (provider, voice, lang, text).

Providers:
  edge   - Microsoft Edge neural voices via `edge-tts` (free, no key; needs internet). Default.
  sarvam - Sarvam bulbul (free credits on signup) - best Indic prosody.
  mock   - no audio file; the frontend speaks the text with the browser's speechSynthesis.
Files are written to AUDIO_DIR/tts and served at /media/tts/<hash>.<ext>.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
from dataclasses import dataclass

import httpx

from app.config import get_settings

log = logging.getLogger("notesmate.tts")

EDGE_VOICES = {
    "ta": "ta-IN-PallaviNeural",
    "en": "en-IN-NeerjaNeural",
    "hi": "hi-IN-SwaraNeural",
    "te": "te-IN-ShrutiNeural",
    "kn": "kn-IN-SapnaNeural",
    "ml": "ml-IN-SobhanaNeural",
}
SARVAM_LOCALE = {"ta": "ta-IN", "hi": "hi-IN", "en": "en-IN", "te": "te-IN", "kn": "kn-IN", "ml": "ml-IN"}
SARVAM_MAX_CHARS = 2400

_sem: asyncio.Semaphore | None = None
_sem_loop: asyncio.AbstractEventLoop | None = None


def _semaphore() -> asyncio.Semaphore:
    global _sem, _sem_loop
    loop = asyncio.get_running_loop()
    if _sem is None or _sem_loop is not loop:
        _sem, _sem_loop = asyncio.Semaphore(8), loop
    return _sem


@dataclass
class TTSResult:
    url: str | None  # None => browser speech fallback
    provider: str
    cached: bool = False


def _chain() -> list[str]:
    p = (get_settings().tts_provider or "auto").lower()
    if p == "auto":
        return ["sarvam", "edge", "mock"] if get_settings().sarvam_api_key else ["edge", "mock"]
    if p == "mock":
        return ["mock"]
    return [p, "mock"] if p != "edge" else ["edge", "mock"]


def _key(provider: str, voice: str, lang: str, text: str) -> str:
    return hashlib.sha1(f"{provider}|{voice}|{lang}|{text}".encode()).hexdigest()


def _tts_dir():
    d = get_settings().audio_path / "tts"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def _edge(text: str, lang: str) -> str | None:
    import edge_tts

    voice = EDGE_VOICES.get(lang, EDGE_VOICES["en"])
    key = _key("edge", voice, lang, text)
    path = _tts_dir() / f"{key}.mp3"
    if path.exists() and path.stat().st_size > 0:
        return f"/media/tts/{path.name}"
    tmp = path.with_suffix(".part")
    comm = edge_tts.Communicate(text, voice, rate="-5%")
    await asyncio.wait_for(comm.save(str(tmp)), timeout=45)
    if not tmp.exists() or tmp.stat().st_size == 0:
        return None
    tmp.replace(path)
    return f"/media/tts/{path.name}"


async def _sarvam(text: str, lang: str) -> str | None:
    s = get_settings()
    if not s.sarvam_api_key or lang not in SARVAM_LOCALE:
        return None
    key = _key("sarvam", s.sarvam_tts_speaker, lang, text)
    path = _tts_dir() / f"{key}.wav"
    if path.exists() and path.stat().st_size > 0:
        return f"/media/tts/{path.name}"
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post("https://api.sarvam.ai/text-to-speech",
                              headers={"api-subscription-key": s.sarvam_api_key},
                              json={"text": text[:SARVAM_MAX_CHARS], "language_code": SARVAM_LOCALE[lang],
                                    "model": s.sarvam_tts_model, "speaker": s.sarvam_tts_speaker, "pace": 0.95})
    if r.status_code != 200:
        log.warning("sarvam tts %s: %s", r.status_code, r.text[:200])
        return None
    audios = r.json().get("audios") or []
    if not audios:
        return None
    path.write_bytes(base64.b64decode(audios[0]))
    return f"/media/tts/{path.name}"


async def synthesize(text: str, lang: str) -> TTSResult:
    text = (text or "").strip()
    if not text:
        return TTSResult(None, "mock")
    for provider in _chain():
        if provider == "mock":
            return TTSResult(None, "mock")
        try:
            async with _semaphore():
                url = await (_edge(text, lang) if provider == "edge" else _sarvam(text, lang))
            if url:
                return TTSResult(url, provider)
        except Exception as e:  # noqa: BLE001 - offline / service hiccup: fall through to next provider
            log.warning("tts %s failed (%s): %s", provider, lang, repr(e)[:200])
    return TTSResult(None, "mock")


async def synthesize_many(items: list[tuple[str, str]]) -> list[TTSResult]:
    return list(await asyncio.gather(*(synthesize(text, lang) for text, lang in items)))

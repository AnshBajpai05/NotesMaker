"""The single entry point for speech-to-text: `transcribe(audio, purpose, speaker, extra)`.

Order (plan §3.3): normalise audio -> build language/context -> pick provider chain ->
call each provider under a global semaphore (30 s timeout, one retry on timeout/5xx) ->
quality check -> fall through on failure -> always write a VoiceLog row.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING

import numpy as np

from app import langs
from app.config import get_settings, redact
from app.db import new_session
from app.models import VoiceLog
from app.voice import audio, context, quality
from app.voice.groq import GroqProvider
from app.voice.mock import MockProvider
from app.voice.sarvam import SarvamProvider
from app.voice.types import (
    PURPOSE_MAX_MS,
    WISPR_MAX_REQUEST_MS,
    AudioTooLong,
    BadRequest,
    PayloadTooLarge,
    ProviderAuthError,
    ProviderError,
    ProviderResult,
    ProviderUnavailable,
    Purpose,
    SttError,
    TranscribeExtra,
    Transcript,
)
from app.voice.wispr import WisprProvider

if TYPE_CHECKING:
    from app.models import User

log = logging.getLogger("notesmate.voice")

PROVIDERS = {
    "wispr": WisprProvider(),
    "sarvam": SarvamProvider(),
    "groq": GroqProvider(),
    "mock": MockProvider(),
}
REAL_ORDER = ["wispr", "sarvam", "groq"]
LENGTH_TOLERANCE_MS = 2000
# Near-silence guard (D27): real STT models invent text for pauses (Sarvam wrote whole Tamil phrases into
# the quiet gap between attendance and the lesson), so audio this quiet never reaches a provider.
SILENT_MIN_AUDIO_MS = 2000
SILENT_MAX_VOICED_MS = 300

_semaphore: asyncio.Semaphore | None = None
_sem_loop: asyncio.AbstractEventLoop | None = None


def _sem() -> asyncio.Semaphore:
    global _semaphore, _sem_loop
    loop = asyncio.get_running_loop()
    if _semaphore is None or _sem_loop is not loop:
        _semaphore = asyncio.Semaphore(get_settings().stt_max_concurrency)
        _sem_loop = loop
    return _semaphore


# Languages OpenAI Whisper (Groq) can transcribe, among ours.
WHISPER_LANGS = {"en", "hi", "bn", "ta", "te", "mr", "gu", "kn", "ml", "ur", "pa", "as", "ne", "sa", "sd"}


def auto_order(lang: str | None) -> list[str]:
    """Default provider order per language (app/langs.py): Wispr first only where Wispr is known to
    handle the language; Sarvam (all 22 scheduled languages) first everywhere else; Groq Whisper only
    for languages Whisper knows."""
    code = langs.ensure(lang) if lang else None
    order = list(REAL_ORDER) if (code is None or langs.wispr_supported(code)) else ["sarvam", "wispr", "groq"]
    if code and not langs.wispr_supported(code):
        order.remove("wispr")
    if code and code not in WHISPER_LANGS:
        order.remove("groq")
    return order


def _parse_chain(value: str, lang: str | None = None) -> list[str]:
    value = (value or "").strip().lower()
    if not value or value == "auto":
        chain = [p for p in auto_order(lang) if PROVIDERS[p].available()]
        return chain or ["mock"]
    return [p.strip() for p in value.split(",") if p.strip() in PROVIDERS]


def chain_for(lang: str | None) -> list[str]:
    s = get_settings()
    override = s.stt_chain_override(lang)
    chain = _parse_chain(override, lang) if override else _parse_chain(s.stt_provider_chain_default, lang)
    return chain or ["mock"]


def active_chain_summary() -> dict[str, list[str]]:
    return {code: chain_for(code) for code in langs.CODES}


async def _call_with_retry(provider, wav: bytes, language: list[str], ctx: dict, extra: TranscribeExtra) -> ProviderResult:
    timeout = get_settings().stt_timeout_s
    for attempt in range(2):
        try:
            async with _sem():
                return await asyncio.wait_for(provider.transcribe(wav, language, ctx, extra), timeout=timeout)
        except TimeoutError as e:
            if attempt == 0:
                await asyncio.sleep(0.8)
                continue
            raise ProviderError(f"{provider.name} timed out", retryable=True) from e
        except ProviderError as e:
            if e.retryable and not isinstance(e, ProviderAuthError | BadRequest | PayloadTooLarge) and attempt == 0:
                await asyncio.sleep(0.8)
                continue
            raise
    raise ProviderError("unreachable")  # pragma: no cover


async def _call_split(provider, wav: bytes, language: list[str], ctx: dict, extra: TranscribeExtra) -> ProviderResult:
    """413 path: split on the nearest silence, transcribe both halves, join with a space."""
    a, b = audio.split_on_silence(wav)
    ra = await _call_with_retry(provider, a, language, ctx, extra)
    rb = await _call_with_retry(provider, b, language, ctx, extra)
    lat = (ra.latency_ms or 0) + (rb.latency_ms or 0) or None
    return ProviderResult(text=f"{ra.text} {rb.text}".strip(), detected_language=ra.detected_language or rb.detected_language,
                          request_id=ra.request_id, latency_ms=lat)


async def _transcribe_one(provider, wav: bytes, language: list[str], ctx: dict, extra: TranscribeExtra) -> ProviderResult:
    chunks = audio.split_to_max(wav, WISPR_MAX_REQUEST_MS) if provider.name == "wispr" else [wav]
    results: list[ProviderResult] = []
    for chunk in chunks:
        try:
            results.append(await _call_with_retry(provider, chunk, language, ctx, extra))
        except PayloadTooLarge:
            results.append(await _call_split(provider, chunk, language, ctx, extra))
    if len(results) == 1:
        return results[0]
    lat = sum(r.latency_ms or 0 for r in results) or None
    return ProviderResult(text=" ".join(r.text for r in results if r.text).strip(),
                          detected_language=results[0].detected_language, request_id=results[0].request_id,
                          latency_ms=lat)


async def transcribe(wav_bytes: bytes, purpose: Purpose, speaker: User,
                     extra: TranscribeExtra | None = None) -> Transcript:
    t0 = time.perf_counter()
    extra = extra or TranscribeExtra()
    extra.purpose = purpose
    s = get_settings()

    wav = await audio.ensure_wav16k_mono(wav_bytes)
    audio_ms = audio.duration_ms(wav)
    max_ms = PURPOSE_MAX_MS[purpose]
    if purpose != Purpose.LECTURE_SEGMENT and audio_ms > max_ms + LENGTH_TOLERANCE_MS:
        raise AudioTooLong(f"{purpose.value} audio is {audio_ms} ms (max {max_ms})",
                           user_message=f"That was too long. Keep it under {max_ms // 1000} seconds.")
    try:
        voiced = audio.voiced_ms(audio.pcm16(wav))
    except ValueError:
        voiced = 0

    language, ctx = context.build(purpose, speaker, extra)

    if extra.mock_fixture and (s.demo_mode or "mock" in chain_for(None)):
        chain = ["mock"]
    elif extra.force_chain:
        chain = [p for p in extra.force_chain if p in PROVIDERS]
    else:
        chain = chain_for(language[0] if language else None)

    if chain != ["mock"] and audio_ms >= SILENT_MIN_AUDIO_MS and voiced < SILENT_MAX_VOICED_MS:
        return _silent(purpose, speaker, language, audio_ms, voiced, t0)

    attempts: list[dict] = []
    best: tuple[str, ProviderResult, str | None] | None = None
    chosen: tuple[str, ProviderResult] | None = None
    first_available: str | None = None
    last_error: str | None = None

    for name in chain:
        provider = PROVIDERS[name]
        if not provider.available():
            attempts.append({"provider": name, "status": "skipped", "reason": "not configured"})
            continue
        call_language = language
        if name == "wispr":
            # Wispr: one "must select" language per request, and only languages it's known to handle.
            call_language = langs.wispr_language_list(language) if language else language
            if language and not call_language:
                attempts.append({"provider": name, "status": "skipped", "reason": "language not supported by Wispr"})
                continue
        first_available = first_available or name
        t_call = time.perf_counter()
        try:
            res = await _transcribe_one(provider, wav, call_language, ctx, extra)
        except ProviderUnavailable as e:
            attempts.append({"provider": name, "status": "skipped", "reason": redact(str(e))})
            continue
        except ProviderAuthError as e:
            log.error("STT auth failure on %s: %s", name, e)
            attempts.append({"provider": name, "status": "auth_error", "reason": redact(str(e))})
            last_error = redact(str(e))
            continue
        except (ProviderError, SttError) as e:
            attempts.append({"provider": name, "status": "error", "reason": redact(str(e))[:300],
                             "ms": int((time.perf_counter() - t_call) * 1000)})
            last_error = redact(str(e))
            continue
        except Exception as e:  # noqa: BLE001 - never let one provider crash the chain
            log.exception("unexpected STT error from %s", name)
            attempts.append({"provider": name, "status": "error", "reason": redact(repr(e))[:300]})
            last_error = redact(repr(e))
            continue
        ok, reason = (True, None) if name == "mock" else quality.check(res.text, audio_ms, voiced, language,
                                                                      res.detected_language)
        attempts.append({"provider": name, "status": "ok" if ok else "quality_fail", "reason": reason,
                         "ms": int((time.perf_counter() - t_call) * 1000), "latency_ms": res.latency_ms})
        if ok:
            chosen = (name, res)
            break
        if res.text.strip() and best is None:
            best = (name, res, reason)

    quality_warning = None
    if chosen is None and best is not None:
        chosen = (best[0], best[1])
        quality_warning = best[2]

    roundtrip_ms = int((time.perf_counter() - t0) * 1000)
    log_row = VoiceLog(
        purpose=purpose.value, user_id=speaker.id, provider=chosen[0] if chosen else None,
        lang_requested=language, detected_language=chosen[1].detected_language if chosen else None,
        audio_ms=audio_ms, provider_latency_ms=chosen[1].latency_ms if chosen else None,
        roundtrip_ms=roundtrip_ms, fallback_used=bool(chosen and chosen[0] != first_available),
        provider_request_id=chosen[1].request_id if chosen else None, attempts=attempts,
        error=None if chosen else (last_error or "no provider succeeded"),
    )
    with new_session() as session:
        session.add(log_row)
        session.commit()

    if chosen is None:
        raise SttError(f"all STT providers failed: {attempts}")
    name, res = chosen
    return Transcript(
        text=res.text.strip(), detected_language=res.detected_language, provider=name,
        provider_request_id=res.request_id, provider_latency_ms=res.latency_ms, roundtrip_ms=roundtrip_ms,
        audio_ms=audio_ms, fallback_used=log_row.fallback_used, voice_log_id=log_row.id,
        quality_warning=quality_warning, language_requested=language,
    )


def _silent(purpose: Purpose, speaker: User, language: list[str], audio_ms: int, voiced: int, t0: float) -> Transcript:
    """No speech in this audio: log it, and return an empty lecture part (or a retry prompt for short clips)."""
    roundtrip_ms = int((time.perf_counter() - t0) * 1000)
    reason = f"no speech ({voiced} ms voiced in {audio_ms} ms)"
    log_row = VoiceLog(purpose=purpose.value, user_id=speaker.id, provider="silence", lang_requested=language,
                       audio_ms=audio_ms, roundtrip_ms=roundtrip_ms, fallback_used=False,
                       attempts=[{"provider": "silence", "status": "skipped", "reason": reason}],
                       error=None if purpose == Purpose.LECTURE_SEGMENT else reason)
    with new_session() as session:
        session.add(log_row)
        session.commit()
    if purpose != Purpose.LECTURE_SEGMENT:
        raise SttError(reason, user_message="Didn't hear anything. Hold the button and speak.")
    return Transcript(text="", detected_language=None, provider="silence", provider_request_id=None,
                      provider_latency_ms=None, roundtrip_ms=roundtrip_ms, audio_ms=audio_ms, fallback_used=False,
                      voice_log_id=log_row.id, language_requested=language)


def silence_wav(ms: int = 1000) -> bytes:
    """Tiny helper for demo/fixture paths that need a WAV but have no audio."""
    return audio.build_wav(np.zeros(int(16 * ms), dtype=np.int16))

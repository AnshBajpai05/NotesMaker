"""Fixture-driven STT provider: the demo's offline safety net (plan §3.9).

Matching order:
  1. `X-Mock-Fixture` (extra.mock_fixture), e.g. "doubt_hypotenuse" or "lecture_pythagoras#4"
  2. SHA-1 of the PCM payload -> fixture id (audio files under fixtures/audio/ named <fixture_id>.wav)
  3. A per-purpose default (lecture segments walk through the fixture lecture by `seq`).
"""

from __future__ import annotations

import asyncio
import itertools
import json
import random
from functools import lru_cache
from typing import Any

from app.config import FIXTURES_DIR, get_settings
from app.voice import audio
from app.voice.types import ProviderResult, Purpose, TranscribeExtra

TRANSCRIPTS = FIXTURES_DIR / "transcripts"
AUDIO = FIXTURES_DIR / "audio"

DEFAULT_FOR: dict[str, str] = {
    Purpose.ATTENDANCE: "attendance",
    Purpose.EXPLAIN_BACK: "kavya_explain",
    Purpose.TEACH_AMMA: "teach_amma_kavya",
    Purpose.CIRCULAR: "circular_ptm",
    Purpose.PARENT_QUESTION: "parent_ta",
    Purpose.QUIZ_REQUEST: "quiz_request",
    Purpose.HOMEWORK: "homework",
    Purpose.VOICE_SEARCH: "search_hypotenuse",
    Purpose.ASSISTANT: "assistant_study",
    Purpose.VOICE_EDIT: "edit_simpler",
    Purpose.STUDENT_RECAP: "recap_kavya",
}
DOUBT_ROTATION = ["doubt_hypotenuse", "doubt_ladder", "doubt_which_c", "doubt_opposite", "doubt_longest"]
_doubt_cycle = itertools.cycle(DOUBT_ROTATION)


@lru_cache
def fixtures() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    if TRANSCRIPTS.exists():
        for f in sorted(TRANSCRIPTS.glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            out[data.get("fixture_id", f.stem)] = data
    return out


@lru_cache
def hash_index() -> dict[str, str]:
    idx: dict[str, str] = {}
    if AUDIO.exists():
        for f in AUDIO.rglob("*.wav"):
            try:
                wav = audio.ensure_wav16k_mono_sync(f.read_bytes())
                idx[audio.pcm_sha1(wav)] = f.stem
            except Exception:  # noqa: BLE001 - a bad fixture file shouldn't break the mock
                continue
    return idx


def lecture_segment_text(fixture_id: str, seq: int) -> tuple[str, str]:
    fx = fixtures().get(fixture_id) or fixtures().get("lecture_pythagoras")
    if not fx or not fx.get("segments"):
        return "(mock) The teacher is explaining the lesson.", "en"
    segs = fx["segments"]
    seg = segs[seq % len(segs)]
    return seg["text"], seg.get("detected_language", fx.get("detected_language", "ta"))


def resolve(purpose: Purpose, wav: bytes | None, extra: TranscribeExtra | None) -> tuple[str, str | None, str]:
    """Return (text, detected_language, fixture_id)."""
    fid = extra.mock_fixture if extra else None
    seq = extra.seq if extra and extra.seq is not None else 0
    if fid and "#" in fid:  # "lecture_pythagoras#4"
        base, _, n = fid.partition("#")
        text, lang = lecture_segment_text(base, int(n or 0))
        return text, lang, fid
    if fid and fid in fixtures():
        fx = fixtures()[fid]
        if fx.get("segments"):
            text, lang = lecture_segment_text(fid, seq)
            return text, lang, f"{fid}#{seq}"
        return fx["text"], fx.get("detected_language"), fid
    if wav:
        hit = hash_index().get(audio.pcm_sha1(wav))
        if hit and hit in fixtures() and not fixtures()[hit].get("segments"):
            fx = fixtures()[hit]
            return fx["text"], fx.get("detected_language"), hit
    if purpose == Purpose.LECTURE_SEGMENT:
        text, lang = lecture_segment_text("lecture_pythagoras", seq)
        return text, lang, f"lecture_pythagoras#{seq}"
    if purpose == Purpose.DOUBT:
        fid = next(_doubt_cycle)
    else:
        fid = DEFAULT_FOR.get(purpose, "")
    fx = fixtures().get(fid)
    if fx:
        return fx["text"], fx.get("detected_language"), fid
    return f"(mock transcript for {purpose.value})", "en", "none"


class MockProvider:
    name = "mock"

    def available(self) -> bool:
        return True

    async def transcribe(self, wav: bytes, language: list[str], context: dict[str, Any],
                         extra: TranscribeExtra | None = None) -> ProviderResult:
        s = get_settings()
        if s.mock_latency_max_ms > 0:
            await asyncio.sleep(random.randint(s.mock_latency_min_ms, s.mock_latency_max_ms) / 1000)
        purpose = (extra.purpose if extra and extra.purpose else None) or Purpose.ASSISTANT
        text, lang, fid = resolve(purpose, wav, extra)
        return ProviderResult(text=text, detected_language=lang, request_id=f"mock:{fid}", latency_ms=None)

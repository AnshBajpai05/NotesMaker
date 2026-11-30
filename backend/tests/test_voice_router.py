"""Provider chain: fallback, 413 split, VoiceLog, and the real Wispr adapter against a mocked HTTP API."""

from __future__ import annotations

import json

import httpx
import numpy as np
import pytest
from sqlmodel import select

from app.config import get_settings
from app.db import new_session
from app.models import User, VoiceLog
from app.voice import audio, router, wispr
from app.voice.types import (
    PayloadTooLarge,
    ProviderError,
    ProviderResult,
    Purpose,
    SttError,
)

SPEAKER = User(id="t1", role="teacher", first_name="Lakshmi", last_name="Raman", lang="ta")


def speech_wav(seconds: float = 3.0) -> bytes:
    t = np.arange(int(seconds * 16000)) / 16000
    return audio.build_wav((0.3 * np.sin(2 * np.pi * 200 * t) * 32767).astype(np.int16))


class Fake:
    def __init__(self, name, results):
        self.name, self.results, self.calls = name, list(results), []

    def available(self):
        return True

    async def transcribe(self, wav, language, context, extra):
        self.calls.append(audio.duration_ms(wav))
        r = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture
def providers(monkeypatch, seeded):
    def install(**fakes):
        for name, fake in fakes.items():
            monkeypatch.setitem(router.PROVIDERS, name, fake)
        monkeypatch.setenv("STT_PROVIDER_CHAIN_DEFAULT", ",".join(fakes))
        monkeypatch.setenv("STT_PROVIDER_CHAIN_TA", ",".join(fakes))
        from app.config import reset_settings_cache

        reset_settings_cache()
    yield install
    from app.config import reset_settings_cache

    monkeypatch.undo()
    reset_settings_cache()


async def test_wispr_500_falls_back_to_sarvam(providers):
    w = Fake("wispr", [ProviderError("boom", status=500, retryable=True)])
    s = Fake("sarvam", [ProviderResult("இது ஒரு சோதனை test", "ta", "sv-1")])
    providers(wispr=w, sarvam=s)
    tr = await router.transcribe(speech_wav(), Purpose.EXPLAIN_BACK, SPEAKER)
    assert tr.provider == "sarvam" and tr.fallback_used
    assert len(w.calls) == 2  # one retry on 5xx
    with new_session() as session:
        log = session.get(VoiceLog, tr.voice_log_id)
        assert log.provider == "sarvam" and log.fallback_used
        assert [a["status"] for a in log.attempts] == ["error", "ok"]


async def test_quality_fail_falls_through(providers):
    w = Fake("wispr", [ProviderResult("", "ta", "w-1")])
    s = Fake("sarvam", [ProviderResult("hypotenuse is the longest side", "ta", "sv-2")])
    providers(wispr=w, sarvam=s)
    tr = await router.transcribe(speech_wav(), Purpose.DOUBT, SPEAKER)
    assert tr.provider == "sarvam" and tr.fallback_used


async def test_413_splits_and_joins(providers):
    def first_call_too_large():
        yield PayloadTooLarge("too big", status=413)
        yield ProviderResult("first half", "en", "a", 100)
        yield ProviderResult("second half", "en", "b", 120)

    w = Fake("wispr", list(first_call_too_large()))
    providers(wispr=w)
    tr = await router.transcribe(speech_wav(8), Purpose.EXPLAIN_BACK, SPEAKER)
    assert tr.text == "first half second half"
    assert tr.provider_latency_ms == 220
    assert len(w.calls) == 3 and w.calls[1] + w.calls[2] == w.calls[0]


async def test_all_fail_raises_and_logs(providers):
    providers(wispr=Fake("wispr", [ProviderError("down", status=503, retryable=True)]))
    with pytest.raises(SttError):
        await router.transcribe(speech_wav(), Purpose.DOUBT, SPEAKER)
    with new_session() as session:
        last = session.exec(select(VoiceLog).order_by(VoiceLog.created_at.desc())).first()
        assert last.provider is None and last.error


def quiet_wav(seconds: float = 30.0) -> bytes:
    """Room hiss with no speech: the kind of gap where real STT models make up a sentence."""
    rng = np.random.default_rng(7)
    return audio.build_wav((rng.normal(0, 0.002, int(seconds * 16000)) * 32767).astype(np.int16))


async def test_silent_lecture_part_skips_providers(providers):
    s = Fake("sarvam", [ProviderResult("தெரியாத பக்கத்தைக் கண்டறிதும்", "ta", "sv-x")])
    providers(sarvam=s)
    tr = await router.transcribe(quiet_wav(), Purpose.LECTURE_SEGMENT, SPEAKER)
    assert tr.text == "" and tr.provider == "silence" and s.calls == []
    with new_session() as session:
        assert session.get(VoiceLog, tr.voice_log_id).attempts[0]["provider"] == "silence"


async def test_silent_doubt_asks_to_retry(providers):
    s = Fake("sarvam", [ProviderResult("made up words", "ta", "sv-y")])
    providers(sarvam=s)
    with pytest.raises(SttError) as e:
        await router.transcribe(quiet_wav(4), Purpose.DOUBT, SPEAKER)
    assert s.calls == [] and "speak" in e.value.user_message


async def test_too_long_is_rejected(providers):
    providers(wispr=Fake("wispr", [ProviderResult("x", "en")]))
    with pytest.raises(SttError):
        await router.transcribe(speech_wav(25), Purpose.ATTENDANCE, SPEAKER)  # max 20 s


async def test_mock_fixture_short_circuits_to_mock(seeded):
    from app.voice.types import TranscribeExtra

    tr = await router.transcribe(speech_wav(1), Purpose.DOUBT, SPEAKER, TranscribeExtra(mock_fixture="doubt_ladder"))
    assert tr.provider == "mock" and "Ladder" in tr.text


# ---- the real Wispr adapter over a mocked HTTP API --------------------------------------------------
@pytest.fixture
def wispr_http(monkeypatch, seeded):
    calls: list[dict] = []
    responses: list[httpx.Response] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append({"url": str(request.url), "auth": request.headers.get("authorization"),
                      "body": json.loads(request.content) if request.content else None})
        return responses.pop(0)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(wispr, "http", lambda: client)
    monkeypatch.setenv("WISPR_API_KEY", "fl-test")
    from app.config import reset_settings_cache

    reset_settings_cache()
    yield calls, responses
    monkeypatch.undo()
    reset_settings_cache()


async def test_wispr_request_shape_and_response(wispr_http):
    calls, responses = wispr_http
    responses.append(httpx.Response(200, json={"id": "abc", "text": "வணக்கம் class", "detected_language": "ta",
                                               "total_time": 432, "generated_tokens": 9}))
    res = await wispr.WisprProvider().transcribe(speech_wav(1), ["ta", "en"], {"app": {"name": "NotesMate", "type": "other"},
                                                                         "dictionary_context": ["கர்ணம்"]})
    assert res.text == "வணக்கம் class" and res.latency_ms == 432 and res.request_id == "abc"
    c = calls[0]
    assert c["url"] == f"{get_settings().wispr_base_url}/api"
    assert c["auth"] == "Bearer fl-test"
    assert c["body"]["language"] == ["ta", "en"] and "properties" not in c["body"]
    assert audio.parse_wav(__import__("base64").b64decode(c["body"]["audio"])).sample_rate == 16000


async def test_wispr_400_retries_with_legacy_properties(wispr_http):
    calls, responses = wispr_http
    responses += [httpx.Response(400, json={"detail": "properties required"}),
                  httpx.Response(200, json={"id": "x", "text": "ok", "detected_language": "en", "total_time": 300})]
    res = await wispr.WisprProvider().transcribe(speech_wav(1), ["en"], {"app": {"type": "ai"}, "dictionary_context": ["NotesMate"]})
    assert res.text == "ok"
    assert calls[1]["body"]["properties"] == {"language": "en", "app_type": "ai", "dictionary": ["NotesMate"],
                                              "before_text": "", "selected_text": "", "after_text": ""}


async def test_wispr_401_is_auth_error(wispr_http):
    from app.voice.types import ProviderAuthError

    _, responses = wispr_http
    responses.append(httpx.Response(401, json={"detail": "Unauthorized"}))
    with pytest.raises(ProviderAuthError):
        await wispr.WisprProvider().transcribe(speech_wav(1), ["en"], {})
    assert wispr.last_auth_error

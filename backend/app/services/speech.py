"""Shared "utterance_id | audio" handling for every endpoint that acts on speech (plan §3.6)."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, UploadFile
from sqlmodel import Session

from app.config import get_settings
from app.models import User, Utterance
from app.services.voice_context import load_materials
from app.voice import router as voice_router
from app.voice.types import AudioTooLong, Purpose, SttError, TranscribeExtra, Transcript


@dataclass
class Heard:
    text: str
    lang: str | None
    utterance_id: str
    transcript: Transcript | None = None


def ensure_voice_consent(user: User) -> None:
    if user.role == "student" and user.consent_at is None:
        raise HTTPException(403, "A parent needs to give consent before voice features can be used.")


async def transcribe_to_utterance(session: Session, user: User, purpose: Purpose, audio_bytes: bytes | None,
                                  context_ref: str | None = None, mock_fixture: str | None = None) -> tuple[Utterance, Transcript]:
    ensure_voice_consent(user)
    if not audio_bytes:
        if not mock_fixture:
            raise HTTPException(400, "No audio received")
        audio_bytes = voice_router.silence_wav(800)  # fixture-driven demo step: mock provider supplies the text
    materials = load_materials(session, purpose, user, context_ref)
    extra = TranscribeExtra(materials=materials, mock_fixture=mock_fixture if get_settings().demo_mode else None)
    try:
        tr = await voice_router.transcribe(audio_bytes, purpose, user, extra)
    except AudioTooLong as e:
        raise HTTPException(413, e.user_message) from e
    except SttError as e:
        raise HTTPException(502, e.user_message) from e
    utt = Utterance(user_id=user.id, purpose=purpose.value, context_ref=context_ref, text=tr.text,
                    detected_language=tr.detected_language, provider=tr.provider, voice_log_id=tr.voice_log_id)
    session.add(utt)
    session.commit()
    return utt, tr


async def resolve_speech(session: Session, user: User, purpose: Purpose, *, utterance_id: str | None,
                         audio: UploadFile | None, context_ref: str | None = None,
                         mock_fixture: str | None = None, text_override: str | None = None) -> Heard:
    if utterance_id:
        utt = session.get(Utterance, utterance_id)
        if not utt or utt.user_id != user.id:
            raise HTTPException(404, "Utterance not found")
        # the confirm chip lets the user fix what was heard before acting on it
        text = text_override.strip() if text_override and text_override.strip() else utt.text
        return Heard(text=text, lang=utt.detected_language, utterance_id=utt.id)
    data = await audio.read() if audio is not None else None
    if not data and text_override and text_override.strip():
        # typed fallback (no microphone / accessibility): no STT involved
        utt = Utterance(user_id=user.id, purpose=purpose.value, context_ref=context_ref, text=text_override.strip(),
                        provider="typed")
        session.add(utt)
        session.commit()
        return Heard(text=utt.text, lang=None, utterance_id=utt.id)
    utt, tr = await transcribe_to_utterance(session, user, purpose, data, context_ref, mock_fixture)
    return Heard(text=utt.text, lang=utt.detected_language, utterance_id=utt.id, transcript=tr)


def transcript_meta(tr: Transcript | None) -> dict | None:
    if tr is None:
        return None
    return {"provider": tr.provider, "provider_latency_ms": tr.provider_latency_ms, "roundtrip_ms": tr.roundtrip_ms,
            "audio_ms": tr.audio_ms, "fallback_used": tr.fallback_used, "detected_language": tr.detected_language,
            "language_requested": tr.language_requested, "quality_warning": tr.quality_warning}

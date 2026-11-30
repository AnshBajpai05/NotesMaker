"""Parents, circulars, debug."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import current_user, require_role
from app.config import get_settings, redact
from app.db import get_session, iso
from app.models import Circular, LlmLog, User, VoiceLog
from app.services import circulars, parents
from app.services.common import get_or_404
from app.services.speech import resolve_speech, transcript_meta
from app.voice import wispr
from app.voice.router import active_chain_summary
from app.voice.types import Purpose

router = APIRouter(prefix="/api", tags=["people"])


@router.get("/parents/{parent_id}/inbox")
async def parent_inbox(parent_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    if user.id != parent_id:
        raise HTTPException(403, "Parents only see their own inbox")
    return {"inbox": parents.inbox(session, user), "child": parents.child_summary(session, user)}


@router.get("/me/inbox")
async def my_inbox(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    return parents.inbox(session, user)


class Consent(BaseModel):
    granted: bool


@router.post("/parents/consent")
async def consent(body: Consent, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "parent")
    return parents.set_consent(session, user, body.granted)


@router.post("/parents/question")
async def parent_question(utterance_id: str | None = Form(None), audio: UploadFile | None = File(None),
                          text: str | None = Form(None),
                          x_mock_fixture: str | None = Header(None), user: User = Depends(current_user),
                          session: Session = Depends(get_session)) -> dict:
    require_role(user, "parent")
    heard = await resolve_speech(session, user, Purpose.PARENT_QUESTION, utterance_id=utterance_id, audio=audio,
                                 mock_fixture=x_mock_fixture, text_override=text)
    return {"heard": heard.text, "meta": transcript_meta(heard.transcript), **await parents.ask_teacher(session, user, heard.text)}


# ---- circulars --------------------------------------------------------------------------------
@router.post("/circulars/voice")
async def circular_voice(utterance_id: str | None = Form(None), audio: UploadFile | None = File(None),
                         text: str | None = Form(None), x_mock_fixture: str | None = Header(None),
                         user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "principal", "teacher")
    heard = await resolve_speech(session, user, Purpose.CIRCULAR, utterance_id=utterance_id, audio=audio,
                                 mock_fixture=x_mock_fixture, text_override=text)
    view = await circulars.create(session, user, heard.text)
    return {"heard": heard.text, "meta": transcript_meta(heard.transcript), "circular": view}


@router.post("/circulars/{circular_id}/send")
async def circular_send(circular_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "principal", "teacher")
    circ = get_or_404(session, Circular, circular_id)
    if circ.school_id != user.school_id:
        raise HTTPException(403, "Not your school")
    return await circulars.send(session, circ)


@router.get("/circulars")
async def list_circulars(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    require_role(user, "principal", "teacher")
    rows = session.exec(select(Circular).where(Circular.school_id == user.school_id).order_by(Circular.created_at.desc()).limit(10))  # type: ignore[union-attr]
    return [{"id": c.id, "title": c.title, "status": c.status, "created_at": iso(c.created_at), "sent_at": iso(c.sent_at),
             "recipients": c.recipients} for c in rows]


# ---- debug / observability (plan §3.10) ---------------------------------------------------------
@router.get("/debug/voice")
async def debug_voice(user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    if not get_settings().demo_mode and user.role not in ("teacher", "principal"):
        raise HTTPException(403, "Teachers/admins only")
    rows = session.exec(select(VoiceLog).order_by(VoiceLog.created_at.desc()).limit(50))  # type: ignore[union-attr]
    llm = session.exec(select(LlmLog).order_by(LlmLog.created_at.desc()).limit(30))  # type: ignore[union-attr]
    return {
        "chains": active_chain_summary(), "wispr_configured": bool(get_settings().wispr_api_key),
        "wispr_last_auth_error": redact(wispr.last_auth_error),
        "voice": [{"id": r.id, "purpose": r.purpose, "provider": r.provider, "lang_requested": r.lang_requested,
                   "detected_language": r.detected_language, "audio_ms": r.audio_ms,
                   "provider_latency_ms": r.provider_latency_ms, "roundtrip_ms": r.roundtrip_ms,
                   "fallback_used": r.fallback_used, "error": redact(r.error), "attempts": r.attempts,
                   "created_at": iso(r.created_at)} for r in rows],
        "llm": [{"prompt": r.prompt_name, "provider": r.provider, "model": r.model, "latency_ms": r.latency_ms, "ok": r.ok,
                 "retried": r.retried, "fell_back_to_mock": r.fell_back_to_mock, "error": redact(r.error or "")[:300],
                 "created_at": iso(r.created_at)} for r in llm],
    }

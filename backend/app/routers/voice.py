from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlmodel import Session

from app.auth import current_user
from app.config import get_settings
from app.db import get_session
from app.models import User
from app.services.speech import transcribe_to_utterance, transcript_meta
from app.voice import wispr
from app.voice.types import PURPOSE_MAX_MS, PURPOSE_ROLES, Purpose

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.post("/warmup")
@router.get("/warmup")
async def warmup(user: User = Depends(current_user)) -> dict:
    """Called on button press so the first Wispr request isn't cold (at most once per 60 s)."""
    return {"warmed": await wispr.warmup()}


@router.get("/purposes")
async def purposes() -> dict:
    return {p.value: {"max_ms": PURPOSE_MAX_MS[p], "roles": sorted(PURPOSE_ROLES[p])} for p in Purpose}


@router.post("/transcribe")
async def transcribe(audio: UploadFile | None = File(None), purpose: str = Form(...), context_ref: str | None = Form(None),
                     x_mock_fixture: str | None = Header(None), mock_fixture: str | None = Form(None),
                     user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    try:
        p = Purpose(purpose)
    except ValueError as e:
        raise HTTPException(400, f"Unknown purpose {purpose}") from e
    allowed = PURPOSE_ROLES[p]
    if user.role == "parent" and "student" in allowed and "parent" not in allowed:
        from app.auth import as_student

        user = as_student(session, user)  # family app: the child speaks on the parent's phone
    elif user.role == "principal" and "teacher" in allowed:
        pass  # a principal is a teacher with admin rights
    elif user.role not in allowed:
        raise HTTPException(403, f"{user.role} accounts can't use {purpose}")
    data = await audio.read() if audio else None
    utt, tr = await transcribe_to_utterance(session, user, p, data, context_ref, x_mock_fixture or mock_fixture)
    return {"utterance_id": utt.id, "text": tr.text, "detected_language": tr.detected_language, "provider": tr.provider,
            "provider_latency_ms": tr.provider_latency_ms, "roundtrip_ms": tr.roundtrip_ms, "meta": transcript_meta(tr)}


@router.post("/client-token")
async def client_token(user: User = Depends(current_user)) -> dict:
    """Phase 9: short-lived Wispr client JWT for the browser WebSocket path. The org key stays here."""
    if not get_settings().wispr_api_key:
        raise HTTPException(503, "Wispr is not configured")
    tok = await wispr.generate_access_token(client_id=user.id, duration_secs=900)
    return {"access_token": tok.get("access_token"), "expires_in": tok.get("expires_in")}

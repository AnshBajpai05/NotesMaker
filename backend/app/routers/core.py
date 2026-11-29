from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app import sse
from app.auth import current_user
from app.config import get_settings
from app.db import get_session, iso, utcnow
from app.llm.client import active_provider
from app.models import Chapter, Concept, Lecture, School, Section, User
from app.services.common import chapter_concepts, section_students
from app.tts.service import _chain as tts_chain
from app.voice.router import active_chain_summary

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict:
    return {"ok": True}


@router.get("/api/time")
async def server_time() -> dict:
    return {"now": iso(utcnow())}


@router.get("/api/config")
async def config() -> dict:
    s = get_settings()
    return {"demo_mode": s.demo_mode, "stt_chain": active_chain_summary(), "llm_provider": active_provider(),
            "tts_chain": tts_chain(), "wispr_configured": bool(s.wispr_api_key),
            "audio_retention_hours": s.audio_retention_hours}


PERSONA_ORDER = ["teacher", "kavya", "arjun", "arjun_father", "kavya_mother", "principal", "rahul_mother"]


@router.get("/api/personas")
async def personas(session: Session = Depends(get_session)) -> list[dict]:
    users = list(session.exec(select(User).where(User.persona != None)))  # noqa: E711
    users.sort(key=lambda u: PERSONA_ORDER.index(u.persona) if u.persona in PERSONA_ORDER else 99)
    out = []
    for u in users:
        child = session.get(User, u.child_id) if u.child_id else None
        out.append({"id": u.id, "persona": u.persona, "role": u.role, "first_name": u.first_name,
                    "last_name": u.last_name, "lang": u.lang, "relation": u.relation,
                    "child": {"id": child.id, "first_name": child.first_name} if child else None})
    return out


@router.get("/api/me")
async def me(user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    section = session.get(Section, user.section_id) if user.section_id else None
    child = session.get(User, user.child_id) if user.child_id else None
    school = session.get(School, user.school_id) if user.school_id else None
    if child and not section and child.section_id:
        section = session.get(Section, child.section_id)
    live = None
    if section:
        lec = session.exec(select(Lecture).where(Lecture.section_id == section.id, Lecture.status == "recording")
                           .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
        if lec:
            live = {"id": lec.id, "started_at": iso(lec.started_at), "chapter_id": lec.chapter_id}
    return {"id": user.id, "role": user.role, "first_name": user.first_name, "last_name": user.last_name,
            "lang": user.lang, "relation": user.relation, "persona": user.persona, "names": user.names or {},
            "consent": user.consent_at is not None if user.role == "student" else None,
            "section": {"id": section.id, "name": section.name, "grade": section.grade,
                        "lecture_langs": section.lecture_langs} if section else None,
            "school": {"id": school.id, "name": school.name} if school else None,
            "child": {"id": child.id, "first_name": child.first_name, "last_name": child.last_name,
                      "lang": child.lang, "consent": child.consent_at is not None} if child else None,
            "live_lecture": live}


@router.patch("/api/me")
async def update_me(body: dict, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lang = body.get("lang")
    if lang:
        if lang not in ("en", "ta", "hi", "te", "kn", "ml"):
            raise HTTPException(400, "Unsupported language")
        user.lang = lang
        session.add(user)
        session.commit()
    return {"lang": user.lang}


@router.get("/api/sections/{section_id}")
async def section_info(section_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    section = session.get(Section, section_id)
    if not section:
        raise HTTPException(404, "Section not found")
    roster = section_students(session, section_id) if user.role in ("teacher", "principal") else []
    chapters = list(session.exec(select(Chapter).where(Chapter.grade == section.grade)))
    return {"id": section.id, "name": section.name, "grade": section.grade, "lecture_langs": section.lecture_langs,
            "roster": [{"id": s.id, "first_name": s.first_name, "last_name": s.last_name, "lang": s.lang} for s in roster],
            "chapters": [{"id": c.id, "title": c.title, "subject": c.subject, "number": c.number} for c in chapters]}


@router.get("/api/chapters/{chapter_id}/concepts")
async def concepts(chapter_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    return [{"id": c.id, "key": c.key, "name": c.name, "description": c.description,
             "ideas": [{"key": i["key"], "text": i.get("text")} for i in c.key_ideas or []]}
            for c in chapter_concepts(session, chapter_id)]


@router.get("/api/concepts/{concept_id}")
async def concept(concept_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    c = session.get(Concept, concept_id)
    if not c:
        raise HTTPException(404, "Concept not found")
    return {"id": c.id, "key": c.key, "name": c.name, "description": c.description, "chapter_id": c.chapter_id,
            "ideas": [{"key": i["key"], "text": i.get("text")} for i in c.key_ideas or []]}


@router.post("/api/tts")
async def tts(body: dict, user: User = Depends(current_user)) -> dict:
    """Read-aloud for any note point / revise box (cached by text+lang+voice)."""
    from app.tts.service import synthesize

    text = str(body.get("text") or "")[:1500]
    lang = str(body.get("lang") or user.lang or "en")
    res = await synthesize(text, lang)
    return {"url": res.url, "provider": res.provider}


@router.get("/api/stream")
async def stream(request: Request, channels: str = Query(...), user: User = Depends(current_user),
                 session: Session = Depends(get_session)) -> StreamingResponse:
    allowed = []
    for ch in [c for c in channels.split(",") if c]:
        kind, _, cid = ch.partition(":")
        if kind == "user" and cid != user.id:
            continue
        if kind == "lecture":
            lec = session.get(Lecture, cid)
            if not lec:
                continue
            from app.auth import ensure_lecture_access

            try:
                ensure_lecture_access(session, user, lec)
            except HTTPException:
                continue
        allowed.append(ch)
    session.close()
    return StreamingResponse(sse.stream(allowed), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})

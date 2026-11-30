"""Voice circulars (spec §11): principal speaks once -> every parent gets a voice note in their language."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from app.db import iso, utcnow
from app.i18n import t
from app.llm.client import call_tool
from app.llm.schemas import CircularOut
from app.models import Circular, School, User
from app.services.delivery import deliver
from app.tts.service import synthesize


def school_parents(session: Session, school_id: str) -> list[User]:
    """One recipient per family phone: a family with two children gets the circular once."""
    students = {s.id for s in session.exec(select(User).where(User.role == "student", User.school_id == school_id))}
    out: list[User] = []
    phones: set[str] = set()
    for p in session.exec(select(User).where(User.role == "parent")):
        if p.child_id not in students or (p.phone and p.phone in phones):
            continue
        if p.phone:
            phones.add(p.phone)
        out.append(p)
    return out


async def create(session: Session, author: User, transcript: str) -> dict[str, Any]:
    if not author.school_id:
        raise HTTPException(400, "Author has no school")
    school = session.get(School, author.school_id)
    parents = school_parents(session, author.school_id)
    langs = list(dict.fromkeys(["en", *sorted({p.lang for p in parents})]))
    out = await call_tool("circular_rewrite", {"transcript": transcript, "school_name": school.name if school else ""},
                          CircularOut, langs)
    circ = Circular(school_id=author.school_id, author_id=author.id, transcript=transcript, title=out.title,
                    content=out.text, langs=langs)
    session.add(circ)
    session.commit()
    return await view(session, circ)


async def view(session: Session, circ: Circular) -> dict[str, Any]:
    parents = school_parents(session, circ.school_id)
    counts: dict[str, int] = {}
    for p in parents:
        counts[p.lang] = counts.get(p.lang, 0) + 1
    previews = []
    for lang in circ.langs:
        tts = await synthesize(circ.content.get(lang, ""), lang)
        previews.append({"lang": lang, "title": circ.title.get(lang), "text": circ.content.get(lang),
                         "audio_url": tts.url, "tts_provider": tts.provider, "parents": counts.get(lang, 0)})
    return {"id": circ.id, "status": circ.status, "transcript": circ.transcript, "title": circ.title,
            "previews": previews, "created_at": iso(circ.created_at), "sent_at": iso(circ.sent_at),
            "recipients": circ.recipients, "total_parents": len(parents)}


async def send(session: Session, circ: Circular) -> dict[str, Any]:
    if circ.status == "sent":
        return await view(session, circ)
    parents = school_parents(session, circ.school_id)
    audio = {lang: await synthesize(circ.content.get(lang, ""), lang) for lang in circ.langs}
    for p in parents:
        lang = p.lang if p.lang in circ.content else "en"
        tts = audio.get(lang)
        deliver(session, p, "circular", lang=lang, ref_id=circ.id, commit=False,
                title={lg: circ.title.get(lg) or t("title_circular", lg) for lg in dict.fromkeys([lang, "en"])},
                text=circ.content.get(lang, ""), audio_url=tts.url if tts else None,
                tts_provider=tts.provider if tts else None)
    circ.status, circ.sent_at, circ.recipients = "sent", utcnow(), len(parents)
    session.add(circ)
    session.commit()
    return await view(session, circ)

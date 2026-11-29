"""Voice search over published notes (4.8) and the "What should I study today?" assistant."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from sqlmodel import Session, select

from app.db import iso, utcnow
from app.i18n import pick
from app.llm.client import call_tool
from app.llm.schemas import AssistantOut, SearchRerankOut
from app.models import Concept, Lecture, Note, ReviseItem, User
from app.services.common import iter_points

WORD = re.compile(r"[\w஀-௿ऀ-ॿ²]+")


def _tokens(s: str) -> set[str]:
    return {w for w in WORD.findall((s or "").lower()) if len(w) > 2}


def _since(query: str):
    q = query.lower()
    if "yesterday" in q or "நேற்று" in q:
        return utcnow() - timedelta(days=2)
    if "last week" in q or "போன வாரம்" in q or "this week" in q:
        return utcnow() - timedelta(days=8)
    if "today" in q or "இன்று" in q or "இன்னைக்கு" in q:
        return utcnow() - timedelta(days=1)
    return None


def published_points(session: Session, student: User, since=None) -> list[dict[str, Any]]:
    q = select(Note, Lecture).where(Note.lecture_id == Lecture.id, Lecture.section_id == student.section_id,
                                    Note.status == "published")
    if since is not None:
        q = q.where(Lecture.started_at >= since)
    out = []
    for note, lecture in session.exec(q):
        for p in iter_points(note.content):
            out.append({"note_id": note.id, "lecture_id": lecture.id, "date": iso(lecture.started_at), "point": p,
                        "title": note.content.get("title")})
    return out


async def search(session: Session, student: User, query: str) -> dict[str, Any]:
    since = _since(query)
    cands = published_points(session, student, since) or published_points(session, student)
    concepts = list(session.exec(select(Concept)))
    qt = _tokens(query)
    alias_hit = {c.key for c in concepts if any(a.lower() in query.lower() for a in (c.aliases or []))}
    scored = []
    for c in cands:
        text = " ".join((c["point"].get("text") or {}).values())
        score = len(qt & _tokens(text)) + 3 * len(alias_hit & set(c["point"].get("concept_keys") or []))
        if score:
            scored.append((score, c))
    scored.sort(key=lambda x: -x[0])
    top = [c for _, c in scored[:20]]
    if not top:
        return {"query": query, "results": []}
    lang = student.lang
    rer = await call_tool("search_rerank", {"query": query, "candidates": [
        {"id": f"{c['note_id']}:{c['point']['id']}", "text": pick(c["point"].get("text"), lang)} for c in top]},
        SearchRerankOut, ["en"])
    by_id = {f"{c['note_id']}:{c['point']['id']}": c for c in top}
    ranked = [by_id[i] for i in rer.point_ids if i in by_id] or top[:3]
    return {"query": query, "results": [{"note_id": c["note_id"], "lecture_id": c["lecture_id"], "date": c["date"],
                                         "title": c["title"], "point_id": c["point"]["id"], "text": c["point"]["text"],
                                         "source_start_ms": c["point"].get("source_start_ms")} for c in ranked[:3]]}


async def assistant(session: Session, student: User, question: str) -> dict[str, Any]:
    points = published_points(session, student)
    open_items = list(session.exec(select(ReviseItem).where(ReviseItem.student_id == student.id,
                                                            ReviseItem.resolved_at == None)))  # noqa: E711
    gaps = []
    for r in open_items:
        c = session.get(Concept, r.concept_id) if r.concept_id else None
        if c and all(g["concept_key"] != c.key for g in gaps):
            gaps.append({"concept_key": c.key, "name": c.name, "revise": c.revise})
    langs = list(dict.fromkeys([student.lang, "en"]))
    out = await call_tool("assistant_answer", {"question": question, "gaps": gaps,
                                               "points": [{"id": f"{p['note_id']}:{p['point']['id']}",
                                                           "text": p["point"]["text"],
                                                           "concept_keys": p["point"].get("concept_keys", [])}
                                                          for p in points[:60]]}, AssistantOut, langs)
    return {"question": question, **out.model_dump(), "gaps": gaps}

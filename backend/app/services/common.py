from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine, Iterator
from typing import Any, TypeVar

from fastapi import HTTPException
from sqlmodel import Session, SQLModel, select

from app.models import Chapter, Concept, Lecture, Note, School, Section, User

log = logging.getLogger("notesmate")
M = TypeVar("M", bound=SQLModel)

_tasks: set[asyncio.Task] = set()


def spawn(coro: Coroutine[Any, Any, Any], name: str = "task") -> asyncio.Task:
    """Fire-and-forget background work that is kept referenced and logs its failures."""
    task = asyncio.create_task(coro, name=name)
    _tasks.add(task)

    def _done(t: asyncio.Task) -> None:
        _tasks.discard(t)
        if not t.cancelled() and t.exception() is not None:
            log.error("background task %s failed", name, exc_info=t.exception())

    task.add_done_callback(_done)
    return task


async def drain_tasks(timeout: float = 30.0) -> None:
    """Tests: wait for background work spawned so far (and anything it spawns)."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while _tasks and loop.time() < deadline:
        await asyncio.wait(list(_tasks), timeout=max(0.01, deadline - loop.time()))


def get_or_404(session: Session, model: type[M], id_: str | None, what: str | None = None) -> M:
    obj = session.get(model, id_) if id_ else None
    if obj is None:
        raise HTTPException(404, f"{what or model.__name__} not found")
    return obj


def chapter_concepts(session: Session, chapter_id: str | None) -> list[Concept]:
    if not chapter_id:
        return []
    return list(session.exec(select(Concept).where(Concept.chapter_id == chapter_id).order_by(Concept.order)))


def concepts_by_key(session: Session, chapter_id: str | None) -> dict[str, Concept]:
    return {c.key: c for c in chapter_concepts(session, chapter_id)}


def section_students(session: Session, section_id: str) -> list[User]:
    return list(session.exec(select(User).where(User.section_id == section_id, User.role == "student")
                             .order_by(User.first_name)))


def parents_of(session: Session, student_id: str) -> list[User]:
    return list(session.exec(select(User).where(User.role == "parent", User.child_id == student_id)))


def school_of(session: Session, section: Section) -> School | None:
    return session.get(School, section.school_id)


def latest_published_note(session: Session, section_id: str, chapter_id: str | None = None) -> tuple[Note, Lecture] | None:
    q = (select(Note, Lecture).where(Note.lecture_id == Lecture.id, Lecture.section_id == section_id,
                                     Note.status == "published"))
    if chapter_id:
        q = q.where(Lecture.chapter_id == chapter_id)
    row = session.exec(q.order_by(Note.published_at.desc())).first()  # type: ignore[union-attr]
    return (row[0], row[1]) if row else None


def concept_payload(c: Concept) -> dict[str, Any]:
    return {"key": c.key, "name": c.name, "aliases": c.aliases, "cues": c.cues, "description": c.description,
            "confusion_summary": c.confusion_summary, "revise": c.revise, "follow_up": c.follow_up}


def iter_points(content: dict[str, Any]) -> Iterator[dict[str, Any]]:
    for sec in content.get("sections", []):
        yield from sec.get("points", [])


def find_point(content: dict[str, Any], point_id: str | None) -> dict[str, Any] | None:
    if not point_id:
        return None
    return next((p for p in iter_points(content) if p.get("id") == point_id), None)


def best_point_for_concept(content: dict[str, Any], concept_key: str, prefer_also: str | None = None) -> dict | None:
    """Pick the note point a Revise box should attach to."""
    candidates = [p for p in iter_points(content) if concept_key in (p.get("concept_keys") or [])]
    if prefer_also:
        both = [p for p in candidates if prefer_also in (p.get("concept_keys") or [])]
        if both:
            return both[0]
    if candidates:
        return candidates[0]
    if prefer_also:
        alt = [p for p in iter_points(content) if prefer_also in (p.get("concept_keys") or [])]
        if alt:
            return alt[0]
    return None


def point_for_offset(content: dict[str, Any], offset_ms: int) -> dict | None:
    best, best_d = None, None
    for p in iter_points(content):
        s, e = p.get("source_start_ms"), p.get("source_end_ms")
        if s is None or e is None:
            continue
        if s <= offset_ms <= e:
            return p
        d = min(abs(offset_ms - s), abs(offset_ms - e))
        if best_d is None or d < best_d:
            best, best_d = p, d
    return best


def note_langs(session: Session, section: Section) -> list[str]:
    """Languages a lecture's notes are written in: the section's lecture languages, then any
    student or parent language in the section (cap 4)."""
    langs: list[str] = list(section.lecture_langs or ["en"])
    for s in section_students(session, section.id):
        for lang in [s.lang] + [p.lang for p in parents_of(session, s.id)]:
            if lang and lang not in langs:
                langs.append(lang)
    if "en" not in langs:
        langs.append("en")
    return langs[:4]


def local_name(u: User, lang: str) -> str:
    """The user's first name written in `lang`'s script when we have it (TTS reads it naturally)."""
    return (u.names or {}).get(lang) or u.first_name


def user_brief(u: User) -> dict[str, Any]:
    return {"id": u.id, "first_name": u.first_name, "last_name": u.last_name, "role": u.role, "lang": u.lang}


def chapter_brief(ch: Chapter | None) -> dict[str, Any] | None:
    if not ch:
        return None
    return {"id": ch.id, "title": ch.title, "subject": ch.subject, "grade": ch.grade, "board": ch.board,
            "number": ch.number, "textbook_pages": ch.textbook_pages}

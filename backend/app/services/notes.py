"""Living Notes: structure (4.1), publish gate, viewer-safe reads, voice edits (4.2)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from app import sse
from app.db import iso, new_session, utcnow
from app.llm.client import call_tool
from app.llm.schemas import EditNotesOut, NotesDocOut
from app.models import Chapter, Lecture, Note, ReviseItem, Section, TranscriptSegment, User
from app.services.common import (
    chapter_brief,
    chapter_concepts,
    concept_payload,
    get_or_404,
    iter_points,
    note_langs,
    spawn,
)
from app.services.lectures import lecture_channel, transcript_lines

log = logging.getLogger("notesmate.notes")


def _seg_id(seq: int) -> str:
    return f"S{seq + 1:02d}"


async def build_draft(lecture_id: str) -> Note:
    with new_session() as session:
        lecture = get_or_404(session, Lecture, lecture_id)
        section = get_or_404(session, Section, lecture.section_id)
        chapter = session.get(Chapter, lecture.chapter_id) if lecture.chapter_id else None
        concepts = chapter_concepts(session, lecture.chapter_id)
        segs = list(session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture_id,
                                                                 TranscriptSegment.status == "done")
                                 .order_by(TranscriptSegment.seq)))
        langs = note_langs(session, section)
        payload = {
            "chapter": chapter_brief(chapter),
            "concepts": [concept_payload(c) for c in concepts],
            "segments": [{"id": _seg_id(s.seq), "start_ms": s.offset_ms, "end_ms": s.offset_ms + s.duration_ms,
                          "text": s.text} for s in segs if s.text],
            "transcript": transcript_lines(segs),
        }
    doc = await call_tool("structure_notes", payload, NotesDocOut, langs)
    content = postprocess(doc.model_dump(), segs, {c.key for c in concepts}, chapter, langs)
    with new_session() as session:
        lecture = get_or_404(session, Lecture, lecture_id)
        prev = session.exec(select(Note).where(Note.lecture_id == lecture_id).order_by(Note.version.desc())).first()
        from app.llm.client import active_provider

        note = Note(lecture_id=lecture_id, version=(prev.version + 1) if prev else 1, langs=langs, content=content,
                    status="draft", llm_provider=active_provider())
        lecture.status = "draft"
        lecture.error = None
        session.add(note)
        session.add(lecture)
        session.commit()
        return note


def postprocess(doc: dict[str, Any], segs: list[TranscriptSegment], concept_keys: set[str],
                chapter: Chapter | None, langs: list[str]) -> dict[str, Any]:
    """Map source segments -> ms ranges (replay links, doubt pinning); keep only known concept keys;
    make point ids unique."""
    spans = {_seg_id(s.seq): (s.offset_ms, s.offset_ms + s.duration_ms, s.seq) for s in segs}
    seen: set[str] = set()
    n = 0
    for sec in doc.get("sections", []):
        for p in sec.get("points", []):
            n += 1
            pid = p.get("id") or f"p{n}"
            while pid in seen:
                pid = f"p{n}_{len(seen)}"
            seen.add(pid)
            p["id"] = pid
            p["concept_keys"] = [k for k in p.get("concept_keys", []) if k in concept_keys]
            _attach_span(p, spans)
    for f in doc.get("formulas", []):
        _attach_span(f, spans)
    doc["langs"] = langs
    doc["chapter"] = chapter_brief(chapter)
    return doc


def _attach_span(item: dict[str, Any], spans: dict[str, tuple[int, int, int]]) -> None:
    hits = [spans[s] for s in item.get("source_segments", []) if s in spans]
    if hits:
        item["source_start_ms"] = min(h[0] for h in hits)
        item["source_end_ms"] = max(h[1] for h in hits)
        item["source_seq"] = min(h[2] for h in hits)
    else:
        item["source_start_ms"] = item["source_end_ms"] = item["source_seq"] = None


def latest_note(session: Session, lecture_id: str) -> Note | None:
    return session.exec(select(Note).where(Note.lecture_id == lecture_id).order_by(Note.version.desc())).first()


def publish(session: Session, lecture: Lecture) -> Note:
    note = latest_note(session, lecture.id)
    if not note:
        raise HTTPException(409, "There is no draft to publish yet")
    now = utcnow()
    # older published versions are superseded so students always see exactly one version
    for old in session.exec(select(Note).where(Note.lecture_id == lecture.id, Note.status == "published",
                                               Note.id != note.id)):
        old.status = "superseded"
        session.add(old)
    note.status, note.published_at = "published", now
    lecture.status, lecture.published_at = "published", now
    session.add(note)
    session.add(lecture)
    session.commit()

    from app.services import catchup, doubts
    from app.services import homework as hw_service

    doubts.on_publish(session, lecture, note)
    hw = note.content.get("homework") or {}
    if hw.get("present") and hw.get("text"):
        teacher = session.get(User, lecture.teacher_id)
        hw_service.record(session, lecture.section_id, lecture.subject, hw["text"], teacher=teacher, lecture_id=lecture.id,
                          due_date=hw_service.due_from_text(" ".join(hw["text"].values())), source="notes")
    sse.publish(lecture_channel(lecture.id), "published", {"note_id": note.id, "published_at": iso(now)})
    sse.publish(f"section:{lecture.section_id}", "notes_published", {"lecture_id": lecture.id, "note_id": note.id})
    spawn(catchup.run(lecture.id), name=f"catchup-{lecture.id}")
    return note


def _ml_paths(obj: Any, path: tuple = ()) -> list[tuple[tuple, dict]]:
    """Every multilingual {lang: text} dict inside a notes document, with its path."""
    from app import langs as _langs

    out: list[tuple[tuple, dict]] = []
    if isinstance(obj, dict):
        if obj and "en" in obj and all(isinstance(v, str) for v in obj.values()) and all(_langs.is_supported(k) for k in obj):
            return [(path, obj)]
        for k, v in obj.items():
            out += _ml_paths(v, (*path, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += _ml_paths(v, (*path, i))
    return out


_translate_failed: dict[tuple[str, str], float] = {}


async def ensure_language(session: Session, note: Note, lang: str) -> Note:
    """Notes are written in the class languages + English at the bell; any other family language is
    translated the first time someone opens the note, then cached on the note."""
    from copy import deepcopy

    from app import langs as _langs
    from app.llm.client import active_provider, call_tool
    from app.llm.schemas import TranslateOut

    if not _langs.is_supported(lang) or lang in (note.langs or []) or not note.content:
        return note
    if active_provider() == "mock":
        return note  # offline: English fallback (the UI shows English for missing languages)
    import time

    if time.monotonic() - _translate_failed.get((note.id, lang), -1e9) < 600:
        return note  # failed recently: don't make every page open wait on it again
    content = deepcopy(note.content)
    paths = _ml_paths(content)
    items = [{"key": str(i), "text": ml.get("en", "")} for i, (_, ml) in enumerate(paths) if ml.get("en")]
    if not items:
        return note
    try:
        out = await call_tool("translate_note", {"target_language": _langs.get(lang).name_en, "target_code": lang,
                                                 "items": items}, TranslateOut, ["en"])
    except Exception:  # noqa: BLE001 - translation is best-effort; English stays available
        log.warning("translating note %s to %s failed", note.id, lang)
        _translate_failed[(note.id, lang)] = time.monotonic()
        return note
    got = {i.key: i.text for i in out.items if i.text.strip()}
    for i, (_, ml) in enumerate(paths):
        if str(i) in got:
            ml[lang] = got[str(i)]
    note.content = content
    note.langs = [*(note.langs or []), lang]
    session.add(note)
    session.commit()
    session.refresh(note)
    return note


def note_view(session: Session, note: Note, viewer: User) -> dict[str, Any]:
    """Students/parents only ever get published notes (enforced in the query). Teachers also see drafts."""
    lecture = get_or_404(session, Lecture, note.lecture_id)
    if viewer.role in ("student", "parent") and note.status != "published":
        raise HTTPException(404, "Note not found")
    student_id = viewer.id if viewer.role == "student" else viewer.child_id if viewer.role == "parent" else None
    revise: list[dict[str, Any]] = []
    if student_id:
        items = session.exec(select(ReviseItem).where(ReviseItem.student_id == student_id, ReviseItem.note_id == note.id)
                             .order_by(ReviseItem.created_at))
        revise = [revise_dict(r) for r in items]
    teacher = session.get(User, lecture.teacher_id)
    return {"id": note.id, "lecture_id": note.lecture_id, "version": note.version, "status": note.status,
            "langs": note.langs, "content": note.content, "published_at": iso(note.published_at),
            "created_at": iso(note.created_at), "lecture": {"id": lecture.id, "started_at": iso(lecture.started_at),
                                                             "ended_at": iso(lecture.ended_at), "subject": lecture.subject},
            "teacher": {"first_name": teacher.first_name, "last_name": teacher.last_name} if teacher else None,
            "revise_items": revise, "llm_provider": note.llm_provider}


def revise_dict(r: ReviseItem) -> dict[str, Any]:
    return {"id": r.id, "note_id": r.note_id, "point_id": r.point_id, "concept_id": r.concept_id, "source": r.source,
            "title": r.title, "text": r.text, "created_at": iso(r.created_at), "resolved_at": iso(r.resolved_at)}


def student_notes(session: Session, student: User) -> list[dict[str, Any]]:
    rows = session.exec(select(Note, Lecture).where(Note.lecture_id == Lecture.id, Lecture.section_id == student.section_id,
                                                    Note.status == "published").order_by(Note.published_at.desc()))  # type: ignore[union-attr]
    out = []
    for note, lecture in rows:
        open_revise = len(list(session.exec(select(ReviseItem.id).where(
            ReviseItem.student_id == student.id, ReviseItem.note_id == note.id, ReviseItem.resolved_at == None))))  # noqa: E711
        out.append({"note_id": note.id, "lecture_id": lecture.id, "title": note.content.get("title"),
                    "chapter": note.content.get("chapter"), "published_at": iso(note.published_at),
                    "started_at": iso(lecture.started_at), "open_revise": open_revise,
                    "points": sum(1 for _ in iter_points(note.content))})
    return out


async def apply_voice_edit(session: Session, lecture: Lecture, command: str, selected_point_id: str | None) -> dict[str, Any]:
    note = latest_note(session, lecture.id)
    if not note or note.status != "draft":
        raise HTTPException(409, "Only draft notes can be edited by voice")
    points = [{"id": p["id"], "n": i, "text": p["text"]} for i, p in enumerate(iter_points(note.content), start=1)]
    out = await call_tool("edit_notes", {"command": command, "points": points, "selected_point_id": selected_point_id},
                          EditNotesOut, note.langs)
    changed = []
    content = note.content
    for op in out.ops:
        for p in iter_points(content):
            if p["id"] == op.point_id:
                p["text"] = {**p["text"], **op.new_text}
                changed.append(op.point_id)
    if changed:
        from sqlalchemy.orm.attributes import flag_modified

        note.content = content
        flag_modified(note, "content")
        note.version += 1
        session.add(note)
        session.commit()
    return {"changed_point_ids": changed, "explanation": out.explanation, "version": note.version}

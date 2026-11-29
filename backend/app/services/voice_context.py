"""Loads the raw material `voice.context.build()` chooses from. `context_ref` comes from the
frontend (a lecture / concept / note id); the frontend never builds the Wispr context itself."""

from __future__ import annotations

from sqlmodel import Session, select

from app.content.pythagoras import FORMULA_WORDS
from app.models import Chapter, Concept, Lecture, Note, School, Section, TranscriptSegment, User
from app.services.common import chapter_concepts, iter_points, latest_published_note, section_students
from app.voice.types import ContextMaterials, Purpose

SUBJECT_WORDS = {"maths": ["maths", "mathematics", "triangle", "theorem", "formula", "square", "square root"],
                 "science": ["science", "experiment"]}


def _concept_terms(concepts: list[Concept]) -> tuple[list[str], list[str]]:
    names: list[str] = []
    aliases: list[str] = []
    for c in concepts:
        names += [v for v in (c.name or {}).values() if v]
        aliases += c.aliases or []
    return names, aliases


def _parse_ref(ref: str | None) -> tuple[str | None, str | None, str | None]:
    """'lecture:<id>' | 'concept:<id>' | 'note:<id>[:<point>]' | bare id -> (kind, id, point)."""
    if not ref:
        return None, None, None
    parts = ref.split(":")
    if len(parts) >= 2 and parts[0] in ("lecture", "concept", "note", "chapter", "quiz"):
        return parts[0], parts[1], parts[2] if len(parts) > 2 else None
    return None, ref, None


def recent_transcript(session: Session, lecture: Lecture, window_ms: int = 120_000) -> str:
    segs = list(session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture.id,
                                                             TranscriptSegment.status == "done")
                             .order_by(TranscriptSegment.seq)))
    if not segs:
        return ""
    end = max(s.offset_ms + s.duration_ms for s in segs)
    return " ".join(s.text for s in segs if s.offset_ms + s.duration_ms >= end - window_ms)


def load_materials(session: Session, purpose: Purpose, speaker: User, context_ref: str | None = None) -> ContextMaterials:
    m = ContextMaterials()
    kind, ref_id, point_id = _parse_ref(context_ref)
    lecture: Lecture | None = None
    chapter: Chapter | None = None
    note: Note | None = None

    if ref_id and kind in (None, "lecture"):
        lecture = session.get(Lecture, ref_id)
    if ref_id and kind in (None, "note") and lecture is None:
        note = session.get(Note, ref_id)
        if note:
            lecture = session.get(Lecture, note.lecture_id)
    if ref_id and kind in (None, "concept") and lecture is None and note is None:
        concept = session.get(Concept, ref_id)
        if concept:
            chapter = session.get(Chapter, concept.chapter_id)
    if ref_id and kind == "chapter":
        chapter = session.get(Chapter, ref_id)
    if lecture and not chapter and lecture.chapter_id:
        chapter = session.get(Chapter, lecture.chapter_id)

    section = session.get(Section, speaker.section_id) if speaker.section_id else None
    if speaker.role == "parent" and speaker.child_id:
        child = session.get(User, speaker.child_id)
        if child:
            m.child_name = child.first_name
            section = session.get(Section, child.section_id) if child.section_id else None
    if chapter is None and section is not None:
        latest = latest_published_note(session, section.id)
        if latest and latest[1].chapter_id:
            chapter = session.get(Chapter, latest[1].chapter_id)
    if chapter is None:
        chapter = session.exec(select(Chapter)).first()

    concepts = chapter_concepts(session, chapter.id) if chapter else []
    m.concept_names, m.concept_aliases = _concept_terms(concepts)
    m.formula_words = list(FORMULA_WORDS)
    subject = chapter.subject if chapter else "maths"
    m.subject_words = SUBJECT_WORDS.get(subject, [subject])
    if chapter:
        m.chapter_title = (chapter.title or {}).get("en")
        m.textbook_sections = [f"exercise {chapter.number}.{i}" for i in range(1, 5)] + [f"page {chapter.textbook_pages}"]
    if section:
        m.lecture_langs = list(section.lecture_langs or [])
        if speaker.role in ("teacher", "principal"):
            m.roster_names = [s.full_name for s in section_students(session, section.id)]
        school = session.get(School, section.school_id)
        m.school_name = school.name if school else None
    if speaker.role == "principal" and speaker.school_id:
        school = session.get(School, speaker.school_id)
        m.school_name = school.name if school else m.school_name
        m.staff_names = [u.full_name for u in session.exec(
            select(User).where(User.school_id == speaker.school_id, User.role.in_(["teacher", "principal"])))]
    if speaker.role == "parent" and section:
        teacher = session.exec(select(User).where(User.role == "teacher", User.section_id == section.id)).first()
        m.teacher_name = teacher.full_name if teacher else None

    if lecture:
        if lecture.section_id and not m.lecture_langs:
            sec = session.get(Section, lecture.section_id)
            m.lecture_langs = list(sec.lecture_langs or []) if sec else None
        if purpose == Purpose.DOUBT:
            m.recent_transcript = recent_transcript(session, lecture)
    if purpose == Purpose.VOICE_EDIT and (note or lecture):
        note = note or session.exec(select(Note).where(Note.lecture_id == lecture.id)  # type: ignore[union-attr]
                                    .order_by(Note.version.desc())).first()
        if note:
            lang = speaker.lang if speaker.lang in (note.langs or []) else "en"
            lines = []
            for i, p in enumerate(iter_points(note.content), start=1):
                text = (p.get("text") or {}).get(lang) or (p.get("text") or {}).get("en", "")
                lines.append(f"{i}. {text}")
                if p.get("id") == point_id:
                    m.selected_text = text
            m.content_text = "\n".join(lines)
    return m

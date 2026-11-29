"""ConceptEvidence (single source for the dashboard) and "Revise this" boxes."""

from __future__ import annotations

from sqlmodel import Session, select

from app import sse
from app.i18n import t
from app.models import Concept, ConceptEvidence, Note, ReviseItem, User
from app.services.common import best_point_for_concept, latest_published_note


def add_evidence(session: Session, student_id: str, concept_id: str, source: str, source_id: str | None,
                 outcome: str) -> ConceptEvidence:
    ev = ConceptEvidence(student_id=student_id, concept_id=concept_id, source=source, source_id=source_id,
                         outcome=outcome)
    session.add(ev)
    return ev


def evidence_for_ideas(session: Session, student_id: str, concepts_by_key: dict[str, Concept], hit_keys: list[str],
                       miss_keys: list[str], source: str, source_id: str | None) -> None:
    """One row per concept; a miss on any idea of a concept beats a hit on another."""
    outcome: dict[str, str] = {}
    for k in hit_keys:
        if k in concepts_by_key:
            outcome.setdefault(concepts_by_key[k].id, "hit")
    for k in miss_keys:
        if k in concepts_by_key:
            outcome[concepts_by_key[k].id] = "miss"
    for cid, o in outcome.items():
        add_evidence(session, student_id, cid, source, source_id, o)


def target_note(session: Session, student: User, chapter_id: str | None, note_id: str | None = None) -> Note | None:
    if note_id:
        note = session.get(Note, note_id)
        return note if note and note.status == "published" else None
    if not student.section_id:
        return None
    found = latest_published_note(session, student.section_id, chapter_id)
    return found[0] if found else None


def add_revise(session: Session, student: User, *, concept: Concept | None, source: str, source_id: str | None,
               text: dict[str, str], note: Note | None, point_id: str | None = None,
               prefer_also_key: str | None = None) -> ReviseItem:
    if note is not None and point_id is None and concept is not None:
        point = best_point_for_concept(note.content, concept.key, prefer_also_key)
        point_id = point["id"] if point else None
    existing = session.exec(select(ReviseItem).where(
        ReviseItem.student_id == student.id, ReviseItem.note_id == (note.id if note else None),
        ReviseItem.point_id == point_id, ReviseItem.concept_id == (concept.id if concept else None),
        ReviseItem.resolved_at == None)).first()  # noqa: E711
    langs = list(dict.fromkeys([student.lang, "en", *text.keys()]))
    title = {lang: t(f"revise_title_{source}", lang) for lang in langs}
    if existing:
        existing.text, existing.source, existing.source_id, existing.title = text, source, source_id, title
        item = existing
    else:
        item = ReviseItem(student_id=student.id, note_id=note.id if note else None, point_id=point_id,
                          concept_id=concept.id if concept else None, source=source, source_id=source_id,
                          title=title, text=text)
    session.add(item)
    sse.publish(f"user:{student.id}", "revise_added", {"id": item.id, "note_id": item.note_id, "point_id": point_id})
    return item

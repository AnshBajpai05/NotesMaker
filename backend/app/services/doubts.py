"""Doubts, asked at home on the notes / recording ("I didn't get this" on a note point).

Students don't have phones in class, and a silent class proves nothing, so doubts are raised while
revising. Each doubt is pinned to the point's moment in the lecture, answered at once in the student's
language (a Revise box at that spot), and grouped for the teacher ("6 students: which side is the
hypotenuse? at 12:05"). Anonymous to classmates; the teacher's view carries no names."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlmodel import Session, select

from app import sse
from app.config import get_settings
from app.db import new_session
from app.i18n import t
from app.llm.client import call_tool
from app.llm.schemas import DoubtClustersOut
from app.models import Concept, Doubt, DoubtCluster, Lecture, Note, Section, User
from app.services.common import (
    best_point_for_concept,
    chapter_concepts,
    concept_payload,
    get_or_404,
    point_for_offset,
    spawn,
)
from app.services.lectures import lecture_channel
from app.services.revise import add_revise
from app.services.voice_context import recent_transcript

log = logging.getLogger("notesmate.doubts")
_loops: set[str] = set()
_dirty: set[str] = set()


def create(session: Session, lecture: Lecture, student: User, text: str, lang: str | None, offset_ms: int) -> Doubt:
    offset_ms = max(0, int(offset_ms))
    d = Doubt(lecture_id=lecture.id, student_id=student.id, offset_ms=offset_ms, text=text.strip(), lang=lang)
    session.add(d)
    session.commit()
    _dirty.add(lecture.id)
    # Anonymous: the teacher's map gets the moment and the text, never the student.
    sse.publish(lecture_channel(lecture.id), "doubt", {"offset_ms": offset_ms, "minute": offset_ms // 60000,
                                                        "text": d.text})
    if lecture.status == "recording" and lecture.id not in _loops:
        spawn(_cluster_loop(lecture.id), name=f"doubt-loop-{lecture.id}")
    return d


async def _cluster_loop(lecture_id: str) -> None:
    _loops.add(lecture_id)
    try:
        while True:
            await asyncio.sleep(get_settings().doubt_cluster_interval_s)
            with new_session() as session:
                lecture = session.get(Lecture, lecture_id)
                if not lecture or lecture.status != "recording":
                    return
            if lecture_id in _dirty:
                await cluster(lecture_id)
    finally:
        _loops.discard(lecture_id)


async def cluster(lecture_id: str) -> list[DoubtCluster]:
    _dirty.discard(lecture_id)
    with new_session() as session:
        lecture = session.get(Lecture, lecture_id)
        if not lecture:
            return []
        doubts = list(session.exec(select(Doubt).where(Doubt.lecture_id == lecture_id).order_by(Doubt.offset_ms)))
        if not doubts:
            return []
        concepts = chapter_concepts(session, lecture.chapter_id)
        section = get_or_404(session, Section, lecture.section_id)
        langs = list(dict.fromkeys([*(section.lecture_langs or []), "en"]))
        payload = {"doubts": [{"id": d.id, "offset_ms": d.offset_ms, "text": d.text} for d in doubts],
                   "concepts": [concept_payload(c) for c in concepts],
                   "transcript_window": recent_transcript(session, lecture, window_ms=10 ** 9)[-6000:]}
    out = await call_tool("cluster_doubts", payload, DoubtClustersOut, langs)
    with new_session() as session:
        by_key = {c.key: c for c in chapter_concepts(session, lecture.chapter_id)}
        valid = {d.id for d in doubts}
        for old in session.exec(select(DoubtCluster).where(DoubtCluster.lecture_id == lecture_id)):
            session.delete(old)
        flagged = set(out.flagged_doubt_ids) & valid
        rows: list[DoubtCluster] = []
        assigned: dict[str, str] = {}
        for c in out.clusters:
            ids = [i for i in c.doubt_ids if i in valid and i not in flagged and i not in assigned]
            if not ids:
                continue
            offs = [d.offset_ms for d in doubts if d.id in ids]
            concept = by_key.get(c.concept_key)
            row = DoubtCluster(lecture_id=lecture_id, start_ms=min(offs), end_ms=max(offs), summary=c.summary,
                               simpler_explanation=c.simpler_explanation, concept_id=concept.id if concept else None,
                               count=len(ids))
            rows.append(row)
            session.add(row)
            for i in ids:
                assigned[i] = row.id
        for d in session.exec(select(Doubt).where(Doubt.lecture_id == lecture_id)):
            d.cluster_id = assigned.get(d.id)
            d.flagged = d.id in flagged
            session.add(d)
        session.commit()
        view = confusion(session, session.get(Lecture, lecture_id))  # type: ignore[arg-type]
    sse.publish(lecture_channel(lecture_id), "clusters", view)
    return rows


_clustering: set[str] = set()


def schedule_cluster(lecture_id: str) -> None:
    """Re-group a lecture's doubts soon. Many doubts arriving together trigger one run at a time
    (concurrent runs would delete each other's clusters)."""
    _dirty.add(lecture_id)
    if lecture_id not in _clustering:
        spawn(_cluster_debounced(lecture_id), name=f"doubt-cluster-{lecture_id}")


async def _cluster_debounced(lecture_id: str) -> None:
    _clustering.add(lecture_id)
    try:
        while lecture_id in _dirty:
            await asyncio.sleep(1.0)
            await cluster(lecture_id)
    finally:
        _clustering.discard(lecture_id)


async def ask_at_home(session: Session, student: User, note: Note, lecture: Lecture, point_id: str | None,
                      text: str, lang: str | None) -> dict[str, Any]:
    """A doubt asked on the published notes: pin, answer, add a Revise box, re-cluster for the teacher."""
    from app.services.common import find_point, iter_points
    from app.services.search import assistant

    point = find_point(note.content, point_id) or next(iter_points(note.content), None)
    offset_ms = int((point or {}).get("source_start_ms") or 0)
    question = text.strip() or "I didn't get this part"
    d = Doubt(lecture_id=lecture.id, student_id=student.id, offset_ms=offset_ms, text=question, lang=lang,
              note_id=note.id, point_id=point["id"] if point else None)
    session.add(d)
    session.commit()
    context = ""
    if point:
        context = (point.get("text") or {}).get(student.lang) or (point.get("text") or {}).get("en", "")
    answer = await assistant(session, student, f"{question}\n(About this part of the notes: {context})" if context else question)
    concept = None
    keys = (point or {}).get("concept_keys") or []
    if keys:
        concept = next((c for c in chapter_concepts(session, lecture.chapter_id) if c.key in keys), None)
    item = add_revise(session, student, concept=concept, source="doubt", source_id=d.id, text=answer["answer"],
                      note=note, point_id=d.point_id)
    session.commit()
    schedule_cluster(lecture.id)
    sse.publish(lecture_channel(lecture.id), "doubt", {"offset_ms": offset_ms, "text": question})
    return {"id": d.id, "offset_ms": offset_ms, "point_id": d.point_id, "answer": answer["answer"],
            "steps": answer.get("steps", []), "revise_id": item.id}


def confusion(session: Session, lecture: Lecture) -> dict[str, Any]:
    doubts = list(session.exec(select(Doubt).where(Doubt.lecture_id == lecture.id, Doubt.flagged == False)))  # noqa: E712
    minutes: dict[int, int] = {}
    for d in doubts:
        minutes[d.offset_ms // 60000] = minutes.get(d.offset_ms // 60000, 0) + 1
    clusters = list(session.exec(select(DoubtCluster).where(DoubtCluster.lecture_id == lecture.id)
                                 .order_by(DoubtCluster.count.desc())))  # type: ignore[attr-defined]
    section = session.get(Section, lecture.section_id)
    langs = list(dict.fromkeys([*((section.lecture_langs if section else None) or []), "en"]))
    out_clusters = []
    for c in clusters:
        minute = c.start_ms // 60000 + 1  # human minute ("minute 12")
        out_clusters.append({"id": c.id, "start_ms": c.start_ms, "end_ms": c.end_ms, "count": c.count,
                             "summary": c.summary, "simpler_explanation": c.simpler_explanation,
                             "concept_id": c.concept_id, "point_id": c.point_id, "minute": minute,
                             "label": {lang: t("doubt_spike" if c.count != 1 else "doubt_spike_one", lang, n=c.count, minute=minute,
                                               summary=c.summary.get(lang) or c.summary.get("en", ""))
                                       for lang in langs}})
    max_ms = max([d.offset_ms for d in doubts], default=0)
    return {"minutes": [{"minute": m, "count": n} for m, n in sorted(minutes.items())], "total": len(doubts),
            "clusters": out_clusters, "max_minute": max_ms // 60000,
            "recent": [{"offset_ms": d.offset_ms, "text": d.text} for d in sorted(doubts, key=lambda d: d.created_at)[-8:]]}


def on_publish(session: Session, lecture: Lecture, note: Note) -> int:
    """Attach each cluster to the note point covering that moment, and give every student in the
    cluster a Revise box with the simpler explanation in their language."""
    clusters = list(session.exec(select(DoubtCluster).where(DoubtCluster.lecture_id == lecture.id)))
    n = 0
    for c in clusters:
        concept = session.get(Concept, c.concept_id) if c.concept_id else None
        point = point_for_offset(note.content, c.start_ms)
        if concept and (not point or concept.key not in (point.get("concept_keys") or [])):
            point = best_point_for_concept(note.content, concept.key) or point
        c.point_id = point["id"] if point else None
        session.add(c)
        for d in session.exec(select(Doubt).where(Doubt.cluster_id == c.id)):
            student = session.get(User, d.student_id)
            if not student:
                continue
            add_revise(session, student, concept=concept, source="doubt", source_id=c.id, text=c.simpler_explanation,
                       note=note, point_id=c.point_id)
            n += 1
    session.commit()
    return n

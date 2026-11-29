"""Understanding dashboard: built ONLY from ConceptEvidence (latest outcome per student x concept)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlmodel import Session, select

from app.db import iso, utcnow
from app.i18n import t
from app.llm.client import call_tool
from app.llm.schemas import RecapOut
from app.models import (
    Attendance,
    Chapter,
    Concept,
    ConceptEvidence,
    Delivery,
    Doubt,
    DoubtCluster,
    Lecture,
    Note,
    Section,
    User,
)
from app.services.common import chapter_concepts, get_or_404, section_students


def latest_outcomes(session: Session, student_ids: list[str], concept_ids: list[str]) -> dict[tuple[str, str], ConceptEvidence]:
    if not student_ids or not concept_ids:
        return {}
    rows = session.exec(select(ConceptEvidence).where(ConceptEvidence.student_id.in_(student_ids),  # type: ignore[attr-defined]
                                                      ConceptEvidence.concept_id.in_(concept_ids))  # type: ignore[attr-defined]
                        .order_by(ConceptEvidence.created_at))
    latest: dict[tuple[str, str], ConceptEvidence] = {}
    for ev in rows:
        latest[(ev.student_id, ev.concept_id)] = ev  # later rows overwrite earlier
    return latest


def concept_stats(students: list[User], concepts: list[Concept], latest: dict) -> list[dict[str, Any]]:
    total = len(students)
    out = []
    for c in concepts:
        hits = sum(1 for s in students if (e := latest.get((s.id, c.id))) and e.outcome == "hit")
        misses = sum(1 for s in students if (e := latest.get((s.id, c.id))) and e.outcome == "miss")
        langs = list(dict.fromkeys([*c.name.keys(), "en"]))
        out.append({"concept_id": c.id, "key": c.key, "name": c.name, "hits": hits, "misses": misses,
                    "unknown": total - hits - misses, "total": total,
                    "mastery_pct": round(100 * hits / (hits + misses)) if hits + misses else None,
                    "headline": {lang: t("headline", lang, n=misses, total=total, gap=c.gap_phrase.get(lang) or
                                         c.gap_phrase.get("en", "")) for lang in langs} if misses else None})
    return out


def section_dashboard(session: Session, section_id: str, chapter_id: str | None) -> dict[str, Any]:
    section = get_or_404(session, Section, section_id)
    if not chapter_id:
        lec = session.exec(select(Lecture).where(Lecture.section_id == section_id, Lecture.chapter_id != None)  # noqa: E711
                           .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
        chapter_id = lec.chapter_id if lec else (session.exec(select(Chapter)).first() or Chapter(grade=0, subject="", number=0)).id
    chapter = session.get(Chapter, chapter_id)
    students = section_students(session, section_id)
    concepts = chapter_concepts(session, chapter_id)
    latest = latest_outcomes(session, [s.id for s in students], [c.id for c in concepts])
    stats = concept_stats(students, concepts, latest)
    matrix = [{"student": {"id": s.id, "first_name": s.first_name, "last_name": s.last_name},
               "cells": {c.id: (latest[(s.id, c.id)].outcome if (s.id, c.id) in latest else None) for c in concepts},
               "misses": sum(1 for c in concepts if (e := latest.get((s.id, c.id))) and e.outcome == "miss")}
              for s in students]
    matrix.sort(key=lambda r: (-r["misses"], r["student"]["first_name"]))
    headlines = [s for s in sorted(stats, key=lambda s: -s["misses"]) if s["misses"]][:3]
    return {"section": {"id": section.id, "name": section.name, "grade": section.grade},
            "chapter": {"id": chapter.id, "title": chapter.title} if chapter else None,
            "concepts": stats, "matrix": matrix, "headlines": headlines, "total_students": len(students),
            "evidence_count": len(latest)}


def concept_students(session: Session, section_id: str, concept_id: str) -> dict[str, Any]:
    concept = get_or_404(session, Concept, concept_id)
    students = section_students(session, section_id)
    latest = latest_outcomes(session, [s.id for s in students], [concept_id])
    missing = [{"id": s.id, "first_name": s.first_name, "last_name": s.last_name,
                "source": latest[(s.id, concept_id)].source, "at": iso(latest[(s.id, concept_id)].created_at)}
               for s in students if (s.id, concept_id) in latest and latest[(s.id, concept_id)].outcome == "miss"]
    return {"concept": {"id": concept.id, "key": concept.key, "name": concept.name, "gap_phrase": concept.gap_phrase,
                        "revise": concept.revise}, "missing": missing, "total": len(students)}


async def recap(session: Session, section_id: str, chapter_id: str | None) -> dict[str, Any]:
    dash = section_dashboard(session, section_id, chapter_id)
    section = get_or_404(session, Section, section_id)
    lec = session.exec(select(Lecture).where(Lecture.section_id == section_id).order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
    clusters = list(session.exec(select(DoubtCluster).where(DoubtCluster.lecture_id == lec.id)
                                 .order_by(DoubtCluster.count.desc()))) if lec else []  # type: ignore[attr-defined]
    concepts = {c.id: c for c in chapter_concepts(session, dash["chapter"]["id"] if dash["chapter"] else None)}
    gaps = [{"concept_key": s["key"], "name": s["name"], "missing_count": s["misses"],
             "revise": concepts[s["concept_id"]].revise} for s in dash["headlines"]]
    langs = list(dict.fromkeys([*(section.lecture_langs or []), "en"]))
    out = await call_tool("next_class_recap", {"clusters": [{"summary": c.summary, "count": c.count} for c in clusters[:3]],
                                               "gaps": gaps, "chapter_title": dash["chapter"]["title"] if dash["chapter"] else {}},
                          RecapOut, langs)
    return out.model_dump()


def school_overview(session: Session, school_id: str) -> dict[str, Any]:
    sections = list(session.exec(select(Section).where(Section.school_id == school_id).order_by(Section.name)))
    week_ago = utcnow() - timedelta(days=7)
    two_weeks = utcnow() - timedelta(days=14)
    out_sections = []
    trend: dict[str, dict[str, Any]] = {}
    at_risk: list[dict[str, Any]] = []
    totals = {"notes_published": 0, "deliveries": 0, "doubts": 0, "avg_catchup_s": None}
    catchup_secs: list[float] = []
    for sec in sections:
        students = section_students(session, sec.id)
        lectures = list(session.exec(select(Lecture).where(Lecture.section_id == sec.id)))
        published = [lec for lec in lectures if lec.status == "published"]
        totals["notes_published"] += len(published)
        chapter_ids = list(dict.fromkeys(lec.chapter_id for lec in lectures if lec.chapter_id))
        mastery = []
        for ch_id in chapter_ids[:1]:
            concepts = chapter_concepts(session, ch_id)
            latest = latest_outcomes(session, [s.id for s in students], [c.id for c in concepts])
            mastery = concept_stats(students, concepts, latest)
        for lec in published:
            if lec.catchup_started_at and lec.ended_at:
                first = session.exec(select(Delivery).where(Delivery.lecture_id == lec.id)
                                     .order_by(Delivery.created_at)).first()  # type: ignore[arg-type]
                if first:
                    catchup_secs.append((first.created_at - lec.ended_at).total_seconds())
        lecture_ids = [lec.id for lec in lectures]
        if lecture_ids:
            totals["doubts"] += len(list(session.exec(select(Doubt.id).where(Doubt.lecture_id.in_(lecture_ids)))))  # type: ignore[attr-defined]
            totals["deliveries"] += len(list(session.exec(select(Delivery.id).where(Delivery.lecture_id.in_(lecture_ids)))))  # type: ignore[attr-defined]
            for cl in session.exec(select(DoubtCluster).where(DoubtCluster.lecture_id.in_(lecture_ids),  # type: ignore[attr-defined]
                                                              DoubtCluster.created_at >= week_ago)):
                if not cl.concept_id:
                    continue
                c = session.get(Concept, cl.concept_id)
                entry = trend.setdefault(cl.concept_id, {"concept_id": cl.concept_id, "name": c.name if c else {},
                                                         "sections": set(), "doubts": 0})
                entry["sections"].add(sec.name)
                entry["doubts"] += cl.count
        for s in students:
            absences = len(set(session.exec(select(Attendance.date).where(
                Attendance.student_id == s.id, Attendance.status == "absent",
                Attendance.date >= two_weeks.date().isoformat()))))
            misses = len([1 for ev in latest_outcomes(session, [s.id], [m["concept_id"] for m in mastery]).values()
                          if ev.outcome == "miss"]) if mastery else 0
            if absences >= 2 or misses >= 3:
                at_risk.append({"id": s.id, "first_name": s.first_name, "last_name": s.last_name, "section": sec.name,
                                "absences_14d": absences, "concepts_missed": misses})
        out_sections.append({"id": sec.id, "name": sec.name, "grade": sec.grade, "students": len(students),
                             "lectures": len(lectures), "published": len(published), "mastery": mastery,
                             "last_taught": max((iso(lec.started_at) for lec in lectures), default=None)})
    if catchup_secs:
        totals["avg_catchup_s"] = round(sum(catchup_secs) / len(catchup_secs), 1)
    trends = sorted(({**v, "sections": sorted(v["sections"]), "section_count": len(v["sections"])} for v in trend.values()),
                    key=lambda v: (-v["section_count"], -v["doubts"]))
    coverage = []
    for ch in session.exec(select(Chapter)):
        taught = [s["name"] for s in out_sections
                  if any(lec.chapter_id == ch.id and lec.status == "published"
                         for lec in session.exec(select(Lecture).where(Lecture.section_id == s["id"])))]
        coverage.append({"chapter_id": ch.id, "title": ch.title, "grade": ch.grade, "subject": ch.subject,
                         "sections_taught": taught})
    notes_count = len(list(session.exec(select(Note.id).where(Note.status == "published"))))
    return {"sections": out_sections, "trends": trends, "at_risk": sorted(at_risk, key=lambda r: -r["concepts_missed"]),
            "totals": totals | {"notes_published": notes_count}, "coverage": coverage}

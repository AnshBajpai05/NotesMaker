"""Missed-class catch-up on publish (spec §7, plan Phase 3).

Absent students first: notes + voice summary (one TTS per language, shared) + homework + a
3-question catch-up quiz. Their parents get an absence alert voice note. Then everyone else:
present students get the notes, their parents the daily "what was taught" voice note.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from sqlmodel import Session, select

from app import sse
from app.db import iso, new_session, utcnow
from app.i18n import pick, t
from app.models import Attendance, Delivery, Lecture, Note, Quiz, QuizAttempt, Section, User
from app.services.common import get_or_404, local_name, parents_of, section_students
from app.services.delivery import deliver
from app.services.lectures import lecture_channel
from app.tts.service import synthesize

log = logging.getLogger("notesmate.catchup")


def absent_ids(session: Session, lecture_id: str) -> set[str]:
    rows = list(session.exec(select(Attendance).where(Attendance.lecture_id == lecture_id)))
    if not rows:  # attendance is taken once a day: reuse today's register for this section
        lec = session.get(Lecture, lecture_id)
        if lec:
            from app.services.attendance import day_rows

            rows = list(day_rows(session, lec.section_id, lec.date).values())
    return {a.student_id for a in rows if a.status == "absent"}


def spoken_lang(note: Note, lang: str, template: str | None = None) -> str:
    """The language a voice note can honestly be spoken in: the family's language when the notes (and the
    message template, if any) exist in it, else English. Never a Bengali voice reading English text."""
    from app.i18n import T

    if lang not in (note.langs or []):
        return "en"
    if template and lang not in T[template]:
        return "en"
    return lang


def _note_title(note: Note, lang: str) -> str:
    return pick(note.content.get("title"), lang)


def _parent_line(note: Note, lang: str, child: str) -> str:
    return pick(note.content.get("parent_line"), lang).replace("{child}", child)


async def run(lecture_id: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    with new_session() as session:
        lecture = get_or_404(session, Lecture, lecture_id)
        note = session.exec(select(Note).where(Note.lecture_id == lecture_id, Note.status == "published")).first()
        if not note:
            return {}
        lecture.catchup_started_at = utcnow()
        session.add(lecture)
        session.commit()
        section = get_or_404(session, Section, lecture.section_id)
        students = section_students(session, section.id)
        absent = absent_ids(session, lecture_id)
        # Absent children's families hear the catch-up in their own language: translate the notes into those
        # languages first (needs an AI key; offline they fall back to English, and the voice speaks English).
        # Every other family's language is translated the first time they open the notes.
        from app.services.notes import ensure_language

        absent_kids = [s for s in students if s.id in absent]
        family_langs = {s.lang for s in absent_kids} | {p.lang for s in absent_kids for p in parents_of(session, s.id)}
        for fl in sorted(x for x in family_langs if x and x not in (note.langs or []))[:3]:
            note = await ensure_language(session, note, fl)
        ordered = sorted(students, key=lambda s: s.id not in absent)  # absent first
        total = len(students) + sum(len(parents_of(session, s.id)) for s in students)
        done = 0
        hw = note.content.get("homework") or {}

        def progress() -> None:
            sse.publish(lecture_channel(lecture_id), "catchup_progress",
                        {"done": done, "total": total, "elapsed_ms": int((time.perf_counter() - t0) * 1000)})

        # Voice summary: one TTS per language (the same for every student who uses it).
        langs = sorted({spoken_lang(note, s.lang) for s in students} | {"en"})
        summaries = dict(zip(langs, await asyncio.gather(
            *(synthesize(pick(note.content.get("voice_summary_script"), lang), lang) for lang in langs)), strict=True))

        catchup_quiz_id = None
        if absent:
            catchup_quiz_id = await _make_catchup_quiz(lecture_id)

        for s in ordered:
            is_absent = s.id in absent
            title_key = "title_missed_class" if is_absent else "title_notes"
            deliver(session, s, "notes", lang=s.lang, lecture_id=lecture_id, ref_id=note.id, commit=False,
                    title={lang: t(title_key, lang, title=_note_title(note, lang)) for lang in (s.lang, "en")},
                    text=pick(note.content.get("title"), s.lang), meta={"absent": is_absent})
            sl = spoken_lang(note, s.lang)
            vs = summaries.get(sl) or summaries["en"]
            deliver(session, s, "voice_summary", lang=sl, lecture_id=lecture_id, ref_id=note.id, commit=False,
                    title={lang: t("title_voice_summary", lang) for lang in (s.lang, "en")},
                    text=pick(note.content.get("voice_summary_script"), sl), audio_url=vs.url,
                    tts_provider=vs.provider, meta={"absent": is_absent})
            if is_absent and hw.get("present"):
                deliver(session, s, "homework", lang=s.lang, lecture_id=lecture_id, commit=False,
                        title={lang: t("title_homework", lang) for lang in (s.lang, "en")},
                        text=pick(hw.get("text"), s.lang))
            if is_absent and catchup_quiz_id:
                deliver(session, s, "catchup_quiz", lang=s.lang, lecture_id=lecture_id, ref_id=catchup_quiz_id,
                        commit=False, title={lang: t("title_catchup_quiz", lang) for lang in (s.lang, "en")})
            session.commit()
            done += 1
            if is_absent:
                await _notify_parents(session, s, note, lecture_id, absent=True)
                done += len(parents_of(session, s.id))
                progress()
        progress()
        # Present students' parents: personalised daily line (child's name), TTS in parallel.
        present_parents = [(p, s) for s in ordered if s.id not in absent for p in parents_of(session, s.id)]
        sem = asyncio.Semaphore(8)

        async def one(parent: User, child: User):
            async with sem:
                pl = spoken_lang(note, parent.lang)
                text = _parent_line(note, pl, local_name(child, pl))
                return parent, child, text, await synthesize(text, pl), pl

        for parent, child, text, tts, pl in await asyncio.gather(*(one(p, s) for p, s in present_parents)):
            deliver(session, parent, "parent_daily", lang=pl, lecture_id=lecture_id, ref_id=note.id,
                    commit=False, title={lang: t("title_parent_daily", lang, child=local_name(child, lang))
                                         for lang in (parent.lang, "en")},
                    text=text, audio_url=tts.url, tts_provider=tts.provider, meta={"child_id": child.id})
            done += 1
        session.commit()
        lecture = get_or_404(session, Lecture, lecture_id)
        lecture.catchup_done_at = utcnow()
        session.add(lecture)
        session.commit()
        elapsed = int((time.perf_counter() - t0) * 1000)
        log.info("catch-up for %s: %d deliveries in %d ms (%d absent)", lecture_id, done, elapsed, len(absent))
        sse.publish(lecture_channel(lecture_id), "catchup_done", {"elapsed_ms": elapsed, "absent": len(absent),
                                                                   "deliveries": done})
        return {"elapsed_ms": elapsed, "absent": len(absent), "deliveries": done}


async def _notify_parents(session: Session, child: User, note: Note, lecture_id: str, absent: bool) -> None:
    for parent in parents_of(session, child.id):
        pl = spoken_lang(note, parent.lang, template="absence_alert" if absent else None)
        name = local_name(child, pl)
        summary = _parent_line(note, pl, name)
        text = t("absence_alert", pl, child=name, summary=summary) if absent else summary
        tts = await synthesize(text, pl)
        deliver(session, parent, "absence_alert" if absent else "parent_daily", lang=pl, lecture_id=lecture_id,
                ref_id=note.id, title={lang: t("title_absence_alert", lang, child=local_name(child, lang))
                                       for lang in (parent.lang, "en")},
                text=text, audio_url=tts.url, tts_provider=tts.provider, meta={"child_id": child.id})


async def _make_catchup_quiz(lecture_id: str) -> str | None:
    from app.services import quiz

    try:
        return await quiz.make_catchup_quiz(lecture_id)
    except Exception:  # noqa: BLE001 - the notes + voice summary matter more than the quiz
        log.exception("catch-up quiz failed for %s", lecture_id)
        return None


def status(session: Session, lecture: Lecture) -> dict[str, Any]:
    absent = absent_ids(session, lecture.id)
    catch_quiz = session.exec(select(Quiz).where(Quiz.lecture_id == lecture.id, Quiz.kind == "catchup")).first()
    rows = []
    for sid in absent:
        s = session.get(User, sid)
        if not s:
            continue
        notes_d = session.exec(select(Delivery).where(Delivery.user_id == sid, Delivery.lecture_id == lecture.id,
                                                      Delivery.kind.in_(["notes", "voice_summary"]))).all()  # type: ignore[attr-defined]
        first = min((d.created_at for d in notes_d), default=None)
        opened = any(d.opened_at for d in notes_d)
        quiz_done = bool(catch_quiz and session.exec(select(QuizAttempt).where(
            QuizAttempt.quiz_id == catch_quiz.id, QuizAttempt.student_id == sid)).first())
        delay_s = (first - lecture.ended_at).total_seconds() if first and lecture.ended_at else None
        rows.append({"student": {"id": s.id, "first_name": s.first_name, "last_name": s.last_name},
                     "delivered_at": iso(first), "seconds_after_bell": round(delay_s, 1) if delay_s is not None else None,
                     "opened_notes": opened, "quiz_done": quiz_done, "caught_up": opened and quiz_done})
    rows.sort(key=lambda r: r["student"]["first_name"])
    return {"absent": rows, "caught_up": sum(1 for r in rows if r["caught_up"]), "total_absent": len(rows),
            "catchup_started_at": iso(lecture.catchup_started_at), "catchup_done_at": iso(lecture.catchup_done_at),
            "catchup_quiz_id": catch_quiz.id if catch_quiz else None}

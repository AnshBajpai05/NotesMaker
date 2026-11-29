"""Homework (spec §9): from voice ("exercise 6.2, questions 1 to 5, due Friday"), the teacher's form, or
the homework the teacher set during class (found in the notes). Students see it in the portal; parents
also get a voice note in their language."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlmodel import Session, select

from app.i18n import pick, t
from app.llm.client import call_tool
from app.llm.schemas import HomeworkParseOut
from app.models import Homework, Section, User
from app.school import school_date
from app.services.common import get_or_404, note_langs, parents_of, section_students
from app.services.delivery import deliver
from app.tts.service import synthesize

WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
            "திங்கள்": 0, "செவ்வாய்": 1, "புதன்": 2, "வியாழன்": 3, "வெள்ளி": 4, "சனி": 5}


def due_from_text(text: str, today: date | None = None) -> str | None:
    """'Friday' / 'tomorrow' / '2026-12-04' -> ISO date (next occurrence)."""
    today = today or school_date()
    low = (text or "").lower()
    if not low:
        return None
    try:
        return date.fromisoformat(low.strip()[:10]).isoformat()
    except ValueError:
        pass
    if "tomorrow" in low or "நாளை" in low:
        return (today + timedelta(days=1)).isoformat()
    for name, wd in WEEKDAYS.items():
        if name in low:
            ahead = (wd - today.weekday()) % 7 or 7
            return (today + timedelta(days=ahead)).isoformat()
    return None


async def parse(session: Session, section_id: str, text: str) -> dict[str, Any]:
    section = get_or_404(session, Section, section_id)
    out = await call_tool("homework_parse", {"transcript": text}, HomeworkParseOut, note_langs(session, section))
    return out.model_dump()


def record(session: Session, section_id: str, subject: str, text: dict[str, str], *, teacher: User | None,
           lecture_id: str | None, due_date: str | None, source: str) -> Homework:
    if lecture_id:
        existing = session.exec(select(Homework).where(Homework.lecture_id == lecture_id)).first()
        if existing:
            return existing
    hw = Homework(section_id=section_id, subject=subject, teacher_id=teacher.id if teacher else None, lecture_id=lecture_id,
                  text=text, due_date=due_date, source=source)
    session.add(hw)
    session.commit()
    return hw


async def send(session: Session, section_id: str, hw: dict[str, Any], lecture_id: str | None, *, subject: str | None = None,
               teacher: User | None = None, due_date: str | None = None, source: str = "voice") -> dict[str, Any]:
    text: dict[str, str] = hw.get("text") or {}
    subject = subject or ((teacher.subjects or ["maths"])[0] if teacher else "maths")
    due = due_date or due_from_text(hw.get("due") or "") or due_from_text(" ".join(text.values()))
    row = record(session, section_id, subject, text, teacher=teacher, lecture_id=lecture_id, due_date=due, source=source)
    students = section_students(session, section_id)
    audio = {}
    for s in students:
        deliver(session, s, "homework", lang=s.lang, lecture_id=lecture_id, ref_id=row.id, commit=False,
                title={lg: t("title_homework", lg) for lg in (s.lang, "en")}, text=pick(text, s.lang),
                meta={"exercise": hw.get("exercise"), "questions": hw.get("questions"), "due": due, "subject": subject})
        for p in parents_of(session, s.id):
            if p.lang not in audio:
                audio[p.lang] = await synthesize(pick(text, p.lang), p.lang)
            a = audio[p.lang]
            deliver(session, p, "homework", lang=p.lang, lecture_id=lecture_id, ref_id=row.id, commit=False,
                    title={lg: t("title_homework", lg) for lg in (p.lang, "en")}, text=pick(text, p.lang),
                    audio_url=a.url, tts_provider=a.provider, meta={"child_id": s.id, "due": due, "subject": subject})
    session.commit()
    return {"homework_id": row.id, "due_date": due, "students": len(students),
            "parents": sum(len(parents_of(session, s.id)) for s in students)}

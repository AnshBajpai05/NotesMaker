"""Timetable: today's periods (with the demo clock shift), live/next detection, per-period class status."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlmodel import Session, select

from app.config import get_settings
from app.db import aware, iso, utcnow
from app.models import Lecture, Note, School, Section, TimetableSlot, User
from app.school import DAYS, SUBJECTS, at, school_date, school_weekday


def _shift(session: Session, section_id: str) -> int:
    if not get_settings().demo_mode:
        return 0
    sec = session.get(Section, section_id)
    school = session.get(School, sec.school_id) if sec else None
    return school.demo_shift_min if school else 0


def slot_window_today(session: Session, slot: TimetableSlot, d: date | None = None) -> tuple[datetime, datetime]:
    d = d or school_date()
    shift = _shift(session, slot.section_id)
    return at(d, slot.start, shift), at(d, slot.end, shift)


def slot_dict(session: Session, slot: TimetableSlot, d: date | None = None, *, with_lecture: bool = True,
              viewer_is_student: bool = False) -> dict[str, Any]:
    start, end = slot_window_today(session, slot, d)
    now = utcnow()
    teacher = session.get(User, slot.teacher_id) if slot.teacher_id else None
    sec = session.get(Section, slot.section_id)
    out: dict[str, Any] = {
        "id": slot.id, "period": slot.period, "subject": slot.subject, "subject_name": SUBJECTS.get(slot.subject, {}),
        # printed times stay the school's own; the demo clock only moves when the bell actually rings
        "color": SUBJECTS.get(slot.subject, {}).get("color"), "start": slot.start, "end": slot.end,
        "start_at": iso(start), "end_at": iso(end), "section_id": slot.section_id, "section": sec.name if sec else None,
        "teacher": f"{teacher.first_name} {teacher.last_name}" if teacher else None,
        "state": "live" if start <= now < end else "done" if now >= end else "upcoming",
    }
    if with_lecture:
        day = (d or school_date()).isoformat()
        lec = session.exec(select(Lecture).where(Lecture.slot_id == slot.id, Lecture.date == day)
                           .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
        if lec:
            note = session.exec(select(Note).where(Note.lecture_id == lec.id, Note.status == "published")).first()
            out["lecture"] = {"id": lec.id, "status": lec.status, "note_id": note.id if note else None}
            if viewer_is_student and lec.status != "published":
                out["lecture"]["note_id"] = None
    return out


def today_for_section(session: Session, section_id: str, viewer_is_student: bool = False) -> list[dict[str, Any]]:
    wd = school_weekday(demo=get_settings().demo_mode)
    if wd > 5:
        return []
    slots = session.exec(select(TimetableSlot).where(TimetableSlot.section_id == section_id, TimetableSlot.day == wd)
                         .order_by(TimetableSlot.period))
    return [slot_dict(session, s, viewer_is_student=viewer_is_student) for s in slots]


def today_for_teacher(session: Session, teacher: User) -> list[dict[str, Any]]:
    wd = school_weekday(demo=get_settings().demo_mode)
    if wd > 5:
        return []
    slots = session.exec(select(TimetableSlot).where(TimetableSlot.teacher_id == teacher.id, TimetableSlot.day == wd)
                         .order_by(TimetableSlot.period))
    return [slot_dict(session, s) for s in slots]


def week_for_section(session: Session, section_id: str) -> dict[str, Any]:
    slots = list(session.exec(select(TimetableSlot).where(TimetableSlot.section_id == section_id)
                              .order_by(TimetableSlot.day, TimetableSlot.period)))
    grid = [[{"period": s.period, "subject": s.subject, "subject_name": SUBJECTS.get(s.subject, {}),
              "color": SUBJECTS.get(s.subject, {}).get("color"), "start": s.start, "end": s.end,
              "teacher_id": s.teacher_id} for s in slots if s.day == d] for d in range(6)]
    teachers = {u.id: f"{u.first_name} {u.last_name}" for u in session.exec(select(User).where(User.role == "teacher"))}
    for day in grid:
        for c in day:
            c["teacher"] = teachers.get(c.pop("teacher_id"))
    return {"days": DAYS, "grid": grid, "today": school_weekday(demo=get_settings().demo_mode)}


def is_live(lecture: Lecture) -> bool:
    return lecture.status == "recording" and (lecture.scheduled_end_at is None or aware(lecture.scheduled_end_at) > utcnow())

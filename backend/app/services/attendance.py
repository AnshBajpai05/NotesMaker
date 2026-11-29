"""Voice attendance (4.6): "All present except Ravi and Meena" -> confirm chips -> register."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from app import sse
from app.llm.client import call_tool
from app.llm.schemas import AttendanceOut
from app.models import Attendance, Lecture, Section
from app.services.common import get_or_404, section_students
from app.services.lectures import lecture_channel


async def parse(session: Session, lecture: Lecture, text: str) -> dict[str, Any]:
    section = get_or_404(session, Section, lecture.section_id)
    roster = section_students(session, section.id)
    out = await call_tool("parse_attendance", {"transcript": text, "roster": [
        {"id": s.id, "first": s.first_name, "last": s.last_name} for s in roster]}, AttendanceOut, ["en"])
    by_id = {s.id: s for s in roster}
    absent = [by_id[i] for i in out.absent_ids if i in by_id]
    return {"absent": [{"id": s.id, "first_name": s.first_name, "last_name": s.last_name} for s in absent],
            "unmatched_names": out.unmatched_names, "confidence": out.confidence,
            "needs_confirm": bool(out.unmatched_names) or out.confidence < 0.7,
            "present_count": len(roster) - len(absent), "total": len(roster)}


def confirm(session: Session, lecture: Lecture, absent_ids: list[str], source: str = "voice") -> dict[str, Any]:
    roster = section_students(session, lecture.section_id)
    absent = set(absent_ids)
    existing = {a.student_id: a for a in session.exec(select(Attendance).where(Attendance.lecture_id == lecture.id))}
    from app.models import TimetableSlot

    slot = session.get(TimetableSlot, lecture.slot_id) if lecture.slot_id else None
    for s in roster:
        status = "absent" if s.id in absent else "present"
        row = existing.get(s.id) or Attendance(lecture_id=lecture.id, student_id=s.id, status=status, source=source)
        row.status, row.source = status, source
        row.section_id, row.date, row.subject = lecture.section_id, lecture.date, lecture.subject
        row.period = slot.period if slot else None
        session.add(row)
    session.commit()
    result = register(session, lecture)
    sse.publish(lecture_channel(lecture.id), "attendance", result)
    return result


def register(session: Session, lecture: Lecture) -> dict[str, Any]:
    rows = {a.student_id: a for a in session.exec(select(Attendance).where(Attendance.lecture_id == lecture.id))}
    roster = section_students(session, lecture.section_id)
    students = [{"id": s.id, "first_name": s.first_name, "last_name": s.last_name,
                 "status": rows[s.id].status if s.id in rows else None} for s in roster]
    return {"taken": bool(rows), "students": students,
            "absent": [s for s in students if s["status"] == "absent"],
            "present_count": sum(1 for s in students if s["status"] == "present"), "total": len(students)}

"""School LMS endpoints: student/parent portal + teacher timetable, homework, gradebook, attendance."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import current_user, require_role, teaches_section
from app.db import get_session, iso
from app.models import (
    Assessment,
    Attendance,
    Homework,
    HomeworkStatus,
    Lecture,
    Mark,
    Section,
    TimetableSlot,
    User,
)
from app.school import SUBJECTS, school_date
from app.services import portal, timetable
from app.services.common import get_or_404, section_students

router = APIRouter(prefix="/api", tags=["school"])


# ---- portal (student / parent) -------------------------------------------------------------------
@router.get("/portal/home")
async def portal_home(student_id: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    student = portal.resolve_student(session, user, student_id)
    return portal.home(session, user, student)


@router.get("/portal/notes")
async def portal_notes(student_id: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    student = portal.resolve_student(session, user, student_id)
    notes = portal.notes_by_subject(session, student)
    subjects = defaultdict(int)
    for n in notes:
        subjects[n["subject"]] += 1
    return {"notes": notes, "subjects": [{"subject": k, "subject_name": SUBJECTS.get(k, {}), "color": SUBJECTS.get(k, {}).get("color"),
                                          "count": v} for k, v in subjects.items()]}


@router.get("/portal/homework")
async def portal_homework(student_id: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    return portal.homework(session, portal.resolve_student(session, user, student_id))


class Done(BaseModel):
    done: bool = True


@router.post("/portal/homework/{homework_id}/done")
async def portal_homework_done(homework_id: str, body: Done, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "student", "parent")
    return portal.set_homework_done(session, portal.resolve_student(session, user), homework_id, body.done)


@router.get("/portal/grades")
async def portal_grades(student_id: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    return portal.grades(session, portal.resolve_student(session, user, student_id))


@router.get("/portal/attendance")
async def portal_attendance(student_id: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    return portal.attendance(session, portal.resolve_student(session, user, student_id))


@router.get("/portal/timetable")
async def portal_timetable(student_id: str | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    student = portal.resolve_student(session, user, student_id)
    return timetable.week_for_section(session, student.section_id) | {
        "today_slots": timetable.today_for_section(session, student.section_id, viewer_is_student=True)}


@router.get("/portal/notices")
async def portal_notices(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    return portal.notices(session, user)


# ---- teacher -------------------------------------------------------------------------------------------
def _teacher_sections(session: Session, teacher: User) -> list[dict]:
    seen: dict[tuple[str, str], dict] = {}
    for slot in session.exec(select(TimetableSlot).where(TimetableSlot.teacher_id == teacher.id)):
        key = (slot.section_id, slot.subject)
        if key not in seen:
            sec = session.get(Section, slot.section_id)
            seen[key] = {"section_id": slot.section_id, "section": sec.name if sec else "", "subject": slot.subject,
                         "subject_name": SUBJECTS.get(slot.subject, {}), "color": SUBJECTS.get(slot.subject, {}).get("color"),
                         "students": len(section_students(session, slot.section_id))}
    return sorted(seen.values(), key=lambda x: (x["section"], x["subject"]))


@router.get("/teacher/today")
async def teacher_today(user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher")
    live = session.exec(select(Lecture).where(Lecture.teacher_id == user.id, Lecture.status == "recording")
                        .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
    return {"date": school_date().isoformat(), "slots": timetable.today_for_teacher(session, user),
            "classes": _teacher_sections(session, user), "auto_publish": user.auto_publish,
            "live": {"id": live.id, "section_id": live.section_id, "subject": live.subject,
                     "scheduled_end_at": iso(live.scheduled_end_at)} if live else None}


class Settings(BaseModel):
    auto_publish: bool


@router.patch("/teacher/settings")
async def teacher_settings(body: Settings, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher")
    user.auto_publish = body.auto_publish
    session.add(user)
    session.commit()
    return {"auto_publish": user.auto_publish}


@router.get("/teacher/classes")
async def teacher_classes(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    require_role(user, "teacher")
    return _teacher_sections(session, user)


def _ensure_section(session: Session, user: User, section_id: str) -> Section:
    require_role(user, "teacher", "principal")
    sec = get_or_404(session, Section, section_id)
    if user.role == "teacher" and not teaches_section(session, user, section_id):
        raise HTTPException(403, "Not your class")
    return sec


@router.get("/teacher/students")
async def teacher_students(section_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    sec = _ensure_section(session, user, section_id)
    kids = section_students(session, section_id)
    since = (school_date() - timedelta(days=30)).isoformat()
    att: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for a in session.exec(select(Attendance).where(Attendance.section_id == section_id, Attendance.date >= since)):
        att[a.student_id][1] += 1
        att[a.student_id][0] += int(a.status == "present")
    marks: dict[str, list[float]] = defaultdict(list)
    tests = {a.id: a for a in session.exec(select(Assessment).where(Assessment.section_id == section_id))}
    if tests:
        for m in session.exec(select(Mark).where(Mark.assessment_id.in_(list(tests)))):  # type: ignore[attr-defined]
            marks[m.student_id].append(100 * m.marks / tests[m.assessment_id].max_marks)
    hws = [h.id for h in session.exec(select(Homework).where(Homework.section_id == section_id))]
    done: dict[str, int] = defaultdict(int)
    if hws:
        for st in session.exec(select(HomeworkStatus).where(HomeworkStatus.homework_id.in_(hws))):  # type: ignore[attr-defined]
            done[st.student_id] += 1
    today = school_date().isoformat()
    absent_today = {a.student_id for a in session.exec(select(Attendance).where(
        Attendance.section_id == section_id, Attendance.date == today, Attendance.status == "absent"))}
    rows = []
    for s in kids:
        p, t = att[s.id]
        rows.append({"id": s.id, "roll_no": s.roll_no, "first_name": s.first_name, "last_name": s.last_name, "lang": s.lang,
                     "attendance_pct": round(100 * p / t) if t else None,
                     "avg_pct": round(sum(marks[s.id]) / len(marks[s.id])) if marks[s.id] else None,
                     "homework_done": done[s.id], "homework_total": len(hws), "absent_today": s.id in absent_today})
    return {"section": {"id": sec.id, "name": sec.name}, "students": rows}


@router.get("/teacher/students/{student_id}")
async def teacher_student(student_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher", "principal")
    student = portal.resolve_student(session, user, student_id)
    parent = session.exec(select(User).where(User.role == "parent", User.child_id == student.id)).first()
    return {"student": {"id": student.id, "first_name": student.first_name, "last_name": student.last_name,
                        "roll_no": student.roll_no, "lang": student.lang},
            "parent": {"first_name": parent.first_name, "relation": parent.relation, "lang": parent.lang,
                       "phone": f"{parent.phone[:2]}******{parent.phone[-2:]}" if parent and parent.phone else None} if parent else None,
            "attendance": portal.attendance(session, student), "grades": portal.grades(session, student),
            "homework": portal.homework(session, student)}


# homework ------------------------------------------------------------------------------------------------
@router.get("/teacher/homework")
async def teacher_homework(section_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    _ensure_section(session, user, section_id)
    total = len(section_students(session, section_id))
    out = []
    for h in session.exec(select(Homework).where(Homework.section_id == section_id).order_by(Homework.created_at.desc())):  # type: ignore[union-attr]
        n = len(list(session.exec(select(HomeworkStatus.id).where(HomeworkStatus.homework_id == h.id))))
        out.append({"id": h.id, "subject": h.subject, "subject_name": SUBJECTS.get(h.subject, {}),
                    "color": SUBJECTS.get(h.subject, {}).get("color"), "text": h.text, "due_date": h.due_date,
                    "source": h.source, "done": n, "total": total, "created_at": iso(h.created_at)})
    return out


class NewHomework(BaseModel):
    section_id: str
    subject: str
    text: str
    due_date: str | None = None


@router.post("/teacher/homework")
async def create_homework(body: NewHomework, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    from app.services import homework as hw_service

    _ensure_section(session, user, body.section_id)
    sec = session.get(Section, body.section_id)
    # Typed homework is in whatever language the teacher typed; show it as-is in every class language.
    hw = {"text": {lang: body.text for lang in dict.fromkeys([*((sec.lecture_langs if sec else None) or []), "en"])},
          "exercise": "", "questions": "", "due": body.due_date or ""}
    sent = await hw_service.send(session, body.section_id, hw, None, subject=body.subject, teacher=user,
                                 due_date=body.due_date, source="form")
    return sent


# gradebook -------------------------------------------------------------------------------------------------
@router.get("/teacher/gradebook")
async def gradebook(section_id: str, subject: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    _ensure_section(session, user, section_id)
    tests = list(session.exec(select(Assessment).where(Assessment.section_id == section_id, Assessment.subject == subject)
                              .order_by(Assessment.date)))
    kids = section_students(session, section_id)
    marks: dict[tuple[str, str], float] = {}
    if tests:
        for m in session.exec(select(Mark).where(Mark.assessment_id.in_([t.id for t in tests]))):  # type: ignore[attr-defined]
            marks[(m.assessment_id, m.student_id)] = m.marks
    return {"assessments": [{"id": t.id, "title": t.title, "kind": t.kind, "max_marks": t.max_marks, "date": t.date,
                             "avg": round(sum(v for (a, _), v in marks.items() if a == t.id) /
                                          max(1, sum(1 for (a, _) in marks if a == t.id)), 1)} for t in tests],
            "students": [{"id": s.id, "roll_no": s.roll_no, "first_name": s.first_name, "last_name": s.last_name,
                          "marks": {t.id: marks.get((t.id, s.id)) for t in tests}} for s in kids]}


class NewAssessment(BaseModel):
    section_id: str
    subject: str
    title: str
    kind: str = "unit_test"
    max_marks: float = 25
    date: str | None = None


@router.post("/teacher/assessments")
async def new_assessment(body: NewAssessment, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    _ensure_section(session, user, body.section_id)
    a = Assessment(section_id=body.section_id, subject=body.subject, title=body.title, kind=body.kind,
                   max_marks=body.max_marks, date=body.date or school_date().isoformat(), created_by=user.id)
    session.add(a)
    session.commit()
    return {"id": a.id}


class MarksIn(BaseModel):
    marks: dict[str, float | None]


@router.put("/teacher/assessments/{assessment_id}/marks")
async def save_marks(assessment_id: str, body: MarksIn, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    a = get_or_404(session, Assessment, assessment_id)
    _ensure_section(session, user, a.section_id)
    existing = {m.student_id: m for m in session.exec(select(Mark).where(Mark.assessment_id == a.id))}
    n = 0
    for sid, v in body.marks.items():
        if v is None:
            if sid in existing:
                session.delete(existing[sid])
            continue
        v = max(0.0, min(float(v), a.max_marks))
        m = existing.get(sid) or Mark(assessment_id=a.id, student_id=sid, marks=v)
        m.marks = v
        session.add(m)
        n += 1
    session.commit()
    return {"saved": n}


# attendance ------------------------------------------------------------------------------------------------
@router.get("/teacher/attendance")
async def teacher_attendance(section_id: str, date: str | None = None, user: User = Depends(current_user),
                             session: Session = Depends(get_session)) -> dict:
    _ensure_section(session, user, section_id)
    day = date or school_date().isoformat()
    rows = list(session.exec(select(Attendance).where(Attendance.section_id == section_id, Attendance.date == day)))
    kids = section_students(session, section_id)
    periods: dict[int, dict] = {}
    for r in rows:
        p = periods.setdefault(r.period or 0, {"period": r.period, "subject": r.subject, "present": 0, "absent": []})
        if r.status == "present":
            p["present"] += 1
        else:
            st = next((k for k in kids if k.id == r.student_id), None)
            if st:
                p["absent"].append(st.first_name)
    recent = []
    for d in sorted({r.date for r in session.exec(select(Attendance).where(Attendance.section_id == section_id))}, reverse=True)[:12]:
        day_rows = list(session.exec(select(Attendance).where(Attendance.section_id == section_id, Attendance.date == d)))
        absent_kids = {r.student_id for r in day_rows if r.status == "absent"}
        recent.append({"date": d, "absent": len(absent_kids), "total": len(kids)})
    return {"date": day, "periods": sorted(periods.values(), key=lambda p: p["period"] or 0), "recent": recent,
            "total": len(kids)}

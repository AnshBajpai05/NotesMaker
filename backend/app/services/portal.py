"""Student / parent portal (the school LMS): notes by subject, homework, grades, attendance, notices."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from app.db import iso, utcnow
from app.models import (
    Assessment,
    Attendance,
    Delivery,
    Homework,
    HomeworkStatus,
    Lecture,
    Mark,
    Note,
    Quiz,
    QuizAttempt,
    ReviseItem,
    User,
)
from app.school import SUBJECTS, school_date
from app.services.common import iter_points


def resolve_student(session: Session, viewer: User, student_id: str | None = None) -> User:
    """Students see themselves; parents see their child; staff can open any student in their school."""
    if viewer.role == "student":
        return viewer
    if viewer.role == "parent":
        child = session.get(User, viewer.child_id) if viewer.child_id else None
        if not child:
            raise HTTPException(404, "No child linked to this account")
        return child
    s = session.get(User, student_id) if student_id else None
    if not s or s.role != "student" or s.school_id != viewer.school_id:
        raise HTTPException(404, "Student not found")
    return s


def notes_by_subject(session: Session, student: User) -> list[dict[str, Any]]:
    rows = session.exec(select(Note, Lecture).where(Note.lecture_id == Lecture.id, Lecture.section_id == student.section_id,
                                                    Note.status == "published")
                        .order_by(Note.published_at.desc()))  # type: ignore[union-attr]
    out = []
    for note, lec in rows:
        open_revise = len(list(session.exec(select(ReviseItem.id).where(
            ReviseItem.student_id == student.id, ReviseItem.note_id == note.id, ReviseItem.resolved_at == None))))  # noqa: E711
        out.append({"note_id": note.id, "lecture_id": lec.id, "subject": lec.subject,
                    "subject_name": SUBJECTS.get(lec.subject, {}), "color": SUBJECTS.get(lec.subject, {}).get("color"),
                    "title": note.content.get("title"), "chapter": note.content.get("chapter"),
                    "published_at": iso(note.published_at), "date": lec.date, "open_revise": open_revise,
                    "points": sum(1 for _ in iter_points(note.content)),
                    "has_voice_summary": bool(note.content.get("voice_summary_script"))})
    return out


def homework(session: Session, student: User) -> list[dict[str, Any]]:
    rows = list(session.exec(select(Homework).where(Homework.section_id == student.section_id)
                             .order_by(Homework.due_date.desc())))  # type: ignore[union-attr]
    done = {h.homework_id: h for h in session.exec(select(HomeworkStatus).where(HomeworkStatus.student_id == student.id))}
    today = school_date().isoformat()
    out = []
    for h in rows:
        st = done.get(h.id)
        state = "done" if st else ("overdue" if h.due_date and h.due_date < today else "pending")
        out.append({"id": h.id, "subject": h.subject, "subject_name": SUBJECTS.get(h.subject, {}),
                    "color": SUBJECTS.get(h.subject, {}).get("color"), "text": h.text, "due_date": h.due_date,
                    "source": h.source, "lecture_id": h.lecture_id, "state": state, "done_at": iso(st.done_at) if st else None,
                    "created_at": iso(h.created_at)})
    order = {"overdue": 0, "pending": 1, "done": 2}
    out.sort(key=lambda r: (order[r["state"]], r["due_date"] or ""))
    return out


def set_homework_done(session: Session, student: User, homework_id: str, done: bool) -> dict[str, Any]:
    hw = session.get(Homework, homework_id)
    if not hw or hw.section_id != student.section_id:
        raise HTTPException(404, "Homework not found")
    existing = session.exec(select(HomeworkStatus).where(HomeworkStatus.homework_id == homework_id,
                                                          HomeworkStatus.student_id == student.id)).first()
    if done and not existing:
        session.add(HomeworkStatus(homework_id=homework_id, student_id=student.id))
    if not done and existing:
        session.delete(existing)
    session.commit()
    return {"id": homework_id, "done": done}


def grades(session: Session, student: User) -> dict[str, Any]:
    assessments = list(session.exec(select(Assessment).where(Assessment.section_id == student.section_id)
                                    .order_by(Assessment.date)))
    marks = {m.assessment_id: m for m in session.exec(select(Mark).where(Mark.student_id == student.id))}
    all_marks: dict[str, list[float]] = defaultdict(list)
    ids = [a.id for a in assessments]
    if ids:
        for m in session.exec(select(Mark).where(Mark.assessment_id.in_(ids))):  # type: ignore[attr-defined]
            all_marks[m.assessment_id].append(m.marks)
    by_subject: dict[str, dict[str, Any]] = {}
    tests = []
    for a in assessments:
        m = marks.get(a.id)
        cls = all_marks.get(a.id) or []
        item = {"id": a.id, "subject": a.subject, "title": a.title, "kind": a.kind, "date": a.date,
                "max_marks": a.max_marks, "marks": m.marks if m else None,
                "pct": round(100 * m.marks / a.max_marks) if m else None,
                "class_avg_pct": round(100 * sum(cls) / len(cls) / a.max_marks) if cls else None}
        tests.append(item)
        if m:
            subj = by_subject.setdefault(a.subject, {"subject": a.subject, "subject_name": SUBJECTS.get(a.subject, {}),
                                                     "color": SUBJECTS.get(a.subject, {}).get("color"), "pcts": []})
            subj["pcts"].append(item["pct"])
    subjects = []
    for subj in by_subject.values():
        pcts = subj.pop("pcts")
        subj["avg_pct"] = round(sum(pcts) / len(pcts)) if pcts else None
        subj["trend"] = pcts[-3:]
        subj["grade"] = _grade(subj["avg_pct"])
        subjects.append(subj)
    quizzes = []
    for att, quiz in session.exec(select(QuizAttempt, Quiz).where(QuizAttempt.quiz_id == Quiz.id,
                                                                  QuizAttempt.student_id == student.id)
                                  .order_by(QuizAttempt.created_at.desc())):  # type: ignore[union-attr]
        quizzes.append({"quiz_id": quiz.id, "title": quiz.title, "kind": quiz.kind, "score": att.score, "total": att.total,
                        "date": iso(att.created_at)})
    overall = [s["avg_pct"] for s in subjects if s["avg_pct"] is not None]
    return {"subjects": sorted(subjects, key=lambda s: s["subject"]), "tests": list(reversed(tests)), "quizzes": quizzes,
            "overall_pct": round(sum(overall) / len(overall)) if overall else None,
            "overall_grade": _grade(round(sum(overall) / len(overall)) if overall else None)}


def _grade(pct: int | None) -> str | None:
    if pct is None:
        return None
    for cut, g in ((91, "A1"), (81, "A2"), (71, "B1"), (61, "B2"), (51, "C1"), (41, "C2"), (33, "D")):
        if pct >= cut:
            return g
    return "E"


def attendance(session: Session, student: User, days: int = 30) -> dict[str, Any]:
    since = (school_date() - timedelta(days=days)).isoformat()
    rows = list(session.exec(select(Attendance).where(Attendance.student_id == student.id, Attendance.date >= since)
                             .order_by(Attendance.date.desc(), Attendance.period)))  # type: ignore[union-attr]
    total = len(rows)
    present = sum(1 for r in rows if r.status == "present")
    by_subject: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_day: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        by_subject[r.subject or "other"][1] += 1
        by_day[r.date or ""][1] += 1
        if r.status == "present":
            by_subject[r.subject or "other"][0] += 1
            by_day[r.date or ""][0] += 1
    days_list = [{"date": d, "present": p, "total": t, "status": "present" if p == t else "absent" if p == 0 else "partial"}
                 for d, (p, t) in sorted(by_day.items(), reverse=True)]
    return {"pct": round(100 * present / total) if total else None, "present": present, "total": total,
            "days_absent": sum(1 for d in days_list if d["status"] == "absent"),
            "by_subject": [{"subject": k, "subject_name": SUBJECTS.get(k, {}), "color": SUBJECTS.get(k, {}).get("color"),
                            "pct": round(100 * p / t) if t else None, "present": p, "total": t}
                           for k, (p, t) in sorted(by_subject.items())],
            "days": days_list[:30]}


def notices(session: Session, viewer: User) -> list[dict[str, Any]]:
    uid = viewer.id
    rows = session.exec(select(Delivery).where(Delivery.user_id == uid, Delivery.kind.in_(["circular", "homework"]))  # type: ignore[attr-defined]
                        .order_by(Delivery.created_at.desc()).limit(30))
    from app.services.delivery import delivery_dict

    return [delivery_dict(d) for d in rows]


def home(session: Session, viewer: User, student: User) -> dict[str, Any]:
    from app.services.timetable import today_for_section

    notes = notes_by_subject(session, student)
    today = school_date().isoformat()
    hw = homework(session, student)
    att = attendance(session, student)
    gr = grades(session, student)
    live = session.exec(select(Lecture).where(Lecture.section_id == student.section_id, Lecture.status == "recording")
                        .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
    inbox_rows = session.exec(select(Delivery).where(Delivery.user_id == viewer.id)
                              .order_by(Delivery.created_at.desc()).limit(20))
    from app.services.delivery import delivery_dict

    quizzes = []
    for q in session.exec(select(Quiz).where(Quiz.section_id == student.section_id, Quiz.status == "assigned")
                          .order_by(Quiz.assigned_at.desc())):  # type: ignore[union-attr]
        if q.kind == "catchup" and not session.exec(select(Delivery).where(Delivery.user_id == student.id,
                                                                            Delivery.ref_id == q.id)).first():
            continue
        done = session.exec(select(QuizAttempt).where(QuizAttempt.quiz_id == q.id, QuizAttempt.student_id == student.id)).first()
        quizzes.append({"id": q.id, "title": q.title, "kind": q.kind, "done": bool(done)})
    open_revise = len(list(session.exec(select(ReviseItem.id).where(ReviseItem.student_id == student.id,
                                                                    ReviseItem.resolved_at == None))))  # noqa: E711
    missed_today = session.exec(select(Attendance).where(Attendance.student_id == student.id, Attendance.date == today,
                                                         Attendance.status == "absent")).first() is not None
    return {
        "student": {"id": student.id, "first_name": student.first_name, "last_name": student.last_name,
                    "names": student.names or {}, "roll_no": student.roll_no, "lang": student.lang,
                    "consent": student.consent_at is not None},
        "today": today_for_section(session, student.section_id, viewer_is_student=True) if student.section_id else [],
        "live_lecture": {"id": live.id, "subject": live.subject, "scheduled_end_at": iso(live.scheduled_end_at)} if live else None,
        "new_notes": [n for n in notes if n["date"] == today] or notes[:3],
        "notes_today": sum(1 for n in notes if n["date"] == today),
        "homework_due": [h for h in hw if h["state"] != "done"][:4],
        "homework_pending": sum(1 for h in hw if h["state"] != "done"),
        "attendance": {"pct": att["pct"], "days_absent": att["days_absent"]},
        "grades": {"overall_pct": gr["overall_pct"], "overall_grade": gr["overall_grade"], "latest": gr["tests"][:3]},
        "quizzes": [q for q in quizzes if not q["done"]],
        "open_revise": open_revise, "missed_today": missed_today,
        "inbox": [delivery_dict(d) for d in inbox_rows],
        "now": iso(utcnow()),
    }

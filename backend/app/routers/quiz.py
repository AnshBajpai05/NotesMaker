from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import current_user, require_role, teaches_section
from app.db import get_session
from app.models import Quiz, User
from app.services import dashboard, quiz
from app.services.common import get_or_404
from app.services.speech import resolve_speech, transcript_meta
from app.voice.types import Purpose

router = APIRouter(prefix="/api", tags=["quiz"])


@router.post("/quizzes/voice")
async def quiz_by_voice(section_id: str = Form(...), chapter_id: str = Form(...), utterance_id: str | None = Form(None),
                        audio: UploadFile | None = File(None), text: str | None = Form(None),
                        x_mock_fixture: str | None = Header(None),
                        user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher")
    if not teaches_section(session, user, section_id):
        raise HTTPException(403, "Not your section")
    heard = await resolve_speech(session, user, Purpose.QUIZ_REQUEST, utterance_id=utterance_id, audio=audio,
                                 context_ref=f"chapter:{chapter_id}", mock_fixture=x_mock_fixture, text_override=text)
    q = await quiz.create_from_request(session, user, section_id, chapter_id, heard.text)
    return {"heard": heard.text, "meta": transcript_meta(heard.transcript), "quiz": quiz.quiz_view(session, q, user)}


@router.post("/homework/voice")
async def homework_by_voice(section_id: str = Form(...), utterance_id: str | None = Form(None),
                            audio: UploadFile | None = File(None), text: str | None = Form(None),
                            lecture_id: str | None = Form(None), x_mock_fixture: str | None = Header(None),
                            user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    """Parse spoken homework and send it. The response carries the parse so the UI can show what went out."""
    from app.services import homework

    require_role(user, "teacher")
    if not teaches_section(session, user, section_id):
        raise HTTPException(403, "Not your section")
    heard = await resolve_speech(session, user, Purpose.HOMEWORK, utterance_id=utterance_id, audio=audio,
                                 context_ref=f"lecture:{lecture_id}" if lecture_id else None,
                                 mock_fixture=x_mock_fixture, text_override=text)
    hw = await homework.parse(session, section_id, heard.text)
    sent = await homework.send(session, section_id, hw, lecture_id, teacher=user, source="voice")
    return {"heard": heard.text, "meta": transcript_meta(heard.transcript), "homework": hw, **sent}


@router.get("/quizzes/{quiz_id}")
async def get_quiz(quiz_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    if user.role == "parent":
        from app.auth import as_student

        user = as_student(session, user)  # the child takes the quiz on the family phone
    q = get_or_404(session, Quiz, quiz_id)
    return quiz.quiz_view(session, q, user)


@router.post("/quizzes/{quiz_id}/assign")
async def assign(quiz_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher")
    q = get_or_404(session, Quiz, quiz_id)
    if q.section_id and not teaches_section(session, user, q.section_id):
        raise HTTPException(403, "Not your section")
    return quiz.assign(session, q) | {"quiz": quiz.quiz_view(session, q, user)}


class Attempt(BaseModel):
    answers: list[dict]


@router.post("/quizzes/{quiz_id}/attempts")
async def attempt(quiz_id: str, body: Attempt, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    from app.auth import as_student

    user = as_student(session, user)
    q = get_or_404(session, Quiz, quiz_id)
    return quiz.submit_attempt(session, user, q, body.answers)


@router.get("/teacher/quizzes")
async def teacher_quizzes(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    require_role(user, "teacher")
    rows = session.exec(select(Quiz).where(Quiz.created_by == user.id, Quiz.kind == "class")
                        .order_by(Quiz.created_at.desc()).limit(10))  # type: ignore[union-attr]
    return [quiz.quiz_view(session, q, user) for q in rows]


@router.get("/dashboard/section/{section_id}")
async def section_dashboard(section_id: str, chapter_id: str | None = None, user: User = Depends(current_user),
                            session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher", "principal")
    if user.role == "teacher" and not teaches_section(session, user, section_id):
        raise HTTPException(403, "Not your section")
    return dashboard.section_dashboard(session, section_id, chapter_id)


@router.get("/dashboard/section/{section_id}/concept/{concept_id}")
async def concept_drilldown(section_id: str, concept_id: str, user: User = Depends(current_user),
                            session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher", "principal")
    return dashboard.concept_students(session, section_id, concept_id)


@router.post("/dashboard/section/{section_id}/recap")
async def recap(section_id: str, chapter_id: str | None = None, user: User = Depends(current_user),
                session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher", "principal")
    return await dashboard.recap(session, section_id, chapter_id)


@router.get("/dashboard/school/{school_id}")
async def school_dashboard(school_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "principal", "teacher")
    if user.school_id != school_id:
        raise HTTPException(403, "Not your school")
    return dashboard.school_overview(session, school_id)

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlmodel import Session, select

from app.auth import as_student, current_user, ensure_can_view_student
from app.db import get_session, iso, utcnow
from app.models import Concept, Delivery, Lecture, Note, Quiz, QuizAttempt, ReviseItem, User
from app.services import explain_back, notes, search, teach_amma
from app.services.common import get_or_404, latest_published_note
from app.services.parents import inbox
from app.services.speech import resolve_speech, transcript_meta
from app.voice.types import Purpose

router = APIRouter(prefix="/api", tags=["students"])


@router.get("/students/{student_id}/home")
async def student_home(student_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    student = get_or_404(session, User, student_id, "Student")
    ensure_can_view_student(session, user, student)
    live = session.exec(select(Lecture).where(Lecture.section_id == student.section_id, Lecture.status == "recording")
                        .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
    open_revise = list(session.exec(select(ReviseItem).where(ReviseItem.student_id == student.id,
                                                             ReviseItem.resolved_at == None)))  # noqa: E711
    quizzes = []
    for q in session.exec(select(Quiz).where(Quiz.section_id == student.section_id, Quiz.status == "assigned")
                          .order_by(Quiz.assigned_at.desc())):  # type: ignore[union-attr]
        done = session.exec(select(QuizAttempt).where(QuizAttempt.quiz_id == q.id, QuizAttempt.student_id == student.id)).first()
        if q.kind == "catchup":
            got = session.exec(select(Delivery).where(Delivery.user_id == student.id, Delivery.ref_id == q.id)).first()
            if not got:
                continue
        quizzes.append({"id": q.id, "title": q.title, "kind": q.kind, "done": bool(done),
                        "score": done.score if done else None, "total": done.total if done else None})
    latest = latest_published_note(session, student.section_id) if student.section_id else None
    return {"student": {"id": student.id, "first_name": student.first_name, "lang": student.lang,
                        "consent": student.consent_at is not None},
            "live_lecture": {"id": live.id, "started_at": iso(live.started_at)} if live else None,
            "inbox": inbox(session, student, 30), "notes": notes.student_notes(session, student),
            "quizzes": quizzes, "open_revise": len(open_revise),
            "latest_note": {"note_id": latest[0].id, "lecture_id": latest[1].id} if latest else None}


@router.get("/students/{student_id}/notes")
async def student_notes(student_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    student = get_or_404(session, User, student_id, "Student")
    ensure_can_view_student(session, user, student)
    return notes.student_notes(session, student)


@router.get("/notes/{note_id}")
async def get_note(note_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    note = get_or_404(session, Note, note_id)
    lec = get_or_404(session, Lecture, note.lecture_id)
    if user.role in ("student", "parent"):
        section_id = user.section_id
        if user.role == "parent" and user.child_id:
            child = session.get(User, user.child_id)
            section_id = child.section_id if child else None
        if lec.section_id != section_id or note.status != "published":
            raise HTTPException(404, "Note not found")
        reader = as_student(session, user)
        for lang in dict.fromkeys([reader.lang, user.lang]):
            note = await notes.ensure_language(session, note, lang)
    else:
        from app.auth import ensure_lecture_access

        ensure_lecture_access(session, user, lec)
    return notes.note_view(session, note, user)


@router.post("/notes/{note_id}/doubts")
async def ask_on_notes(note_id: str, point_id: str | None = Form(None), utterance_id: str | None = Form(None),
                       audio: UploadFile | None = File(None), text: str | None = Form(None),
                       x_mock_fixture: str | None = Header(None),
                       user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    """"I didn't get this" on a note point, at home: tap only, or hold and say the doubt."""
    from app.services import doubts

    student = as_student(session, user)
    note = get_or_404(session, Note, note_id)
    lec = get_or_404(session, Lecture, note.lecture_id)
    if note.status != "published" or lec.section_id != student.section_id:
        raise HTTPException(404, "Note not found")
    from datetime import timedelta

    from app.models import Doubt

    recent = session.exec(select(Doubt).where(Doubt.student_id == student.id,
                                              Doubt.created_at >= utcnow() - timedelta(minutes=1))).all()
    if len(recent) >= 5:  # a child tapping again and again: one answer is enough
        raise HTTPException(429, "Please wait a minute before asking again.")
    heard_text, lang, meta = (text or "").strip(), student.lang, None
    if utterance_id or audio is not None or x_mock_fixture:
        heard = await resolve_speech(session, student, Purpose.DOUBT, utterance_id=utterance_id, audio=audio,
                                     context_ref=f"lecture:{lec.id}", mock_fixture=x_mock_fixture, text_override=text)
        heard_text, lang, meta = heard.text, heard.lang or student.lang, transcript_meta(heard.transcript)
    out = await doubts.ask_at_home(session, student, note, lec, point_id, heard_text, lang)
    from app.i18n import pick
    from app.tts.service import synthesize

    tts = await synthesize(pick(out["answer"], student.lang), student.lang)
    return {**out, "heard": heard_text, "audio_url": tts.url, "meta": meta}


@router.post("/revise/{item_id}/resolve")
async def resolve_revise(item_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    item = get_or_404(session, ReviseItem, item_id)
    if item.student_id != as_student(session, user).id:
        raise HTTPException(403, "Not yours")
    item.resolved_at = utcnow()
    session.add(item)
    session.commit()
    return {"id": item.id, "resolved_at": iso(item.resolved_at)}


@router.post("/deliveries/{delivery_id}/open")
async def open_delivery(delivery_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    d = get_or_404(session, Delivery, delivery_id)
    if d.user_id != user.id:
        raise HTTPException(403, "Not yours")
    if not d.opened_at:
        d.opened_at = utcnow()
        session.add(d)
        session.commit()
        if d.lecture_id:
            from app import sse

            sse.publish(f"lecture:{d.lecture_id}", "delivery_opened", {"kind": d.kind})
    return {"id": d.id, "opened_at": iso(d.opened_at)}


@router.post("/explain-back")
async def post_explain_back(concept_id: str = Form(...), utterance_id: str | None = Form(None),
                            audio: UploadFile | None = File(None), text: str | None = Form(None),
                            x_mock_fixture: str | None = Header(None),
                            user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    user = as_student(session, user)
    concept = get_or_404(session, Concept, concept_id)
    heard = await resolve_speech(session, user, Purpose.EXPLAIN_BACK, utterance_id=utterance_id, audio=audio,
                                 context_ref=f"concept:{concept_id}", mock_fixture=x_mock_fixture, text_override=text)
    result = await explain_back.run(session, user, concept, heard.text, heard.lang)
    return {**result, "heard": heard.text, "meta": transcript_meta(heard.transcript)}


@router.post("/teach-amma")
async def post_teach_amma(lecture_id: str | None = Form(None), utterance_id: str | None = Form(None),
                          audio: UploadFile | None = File(None), text: str | None = Form(None),
                          x_mock_fixture: str | None = Header(None),
                          user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    user = as_student(session, user)
    if lecture_id:
        lec = get_or_404(session, Lecture, lecture_id)
        note = session.exec(select(Note).where(Note.lecture_id == lec.id, Note.status == "published")).first()
    else:
        found = latest_published_note(session, user.section_id) if user.section_id else None
        note, lec = (found if found else (None, None))
    if not note or not lec or lec.section_id != user.section_id:
        raise HTTPException(404, "No published lesson to teach yet")
    heard = await resolve_speech(session, user, Purpose.TEACH_AMMA, utterance_id=utterance_id, audio=audio,
                                 context_ref=f"lecture:{lec.id}", mock_fixture=x_mock_fixture, text_override=text)
    result = await teach_amma.run(session, user, lec, note, heard.text, heard.lang)
    return {**result, "heard": heard.text, "meta": transcript_meta(heard.transcript)}


@router.post("/search/voice")
async def voice_search(utterance_id: str | None = Form(None), audio: UploadFile | None = File(None),
                       text: str | None = Form(None), x_mock_fixture: str | None = Header(None),
                       user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    user = as_student(session, user)
    if text and not utterance_id and audio is None:
        query = text
        meta = None
    else:
        heard = await resolve_speech(session, user, Purpose.VOICE_SEARCH, utterance_id=utterance_id, audio=audio,
                                     mock_fixture=x_mock_fixture, text_override=text)
        query, meta = heard.text, transcript_meta(heard.transcript)
    return {**await search.search(session, user, query), "meta": meta}


@router.post("/assistant")
async def assistant(utterance_id: str | None = Form(None), audio: UploadFile | None = File(None),
                    text: str | None = Form(None), x_mock_fixture: str | None = Header(None),
                    user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    user = as_student(session, user)
    if text and not utterance_id and audio is None:
        question, meta = text, None
    else:
        heard = await resolve_speech(session, user, Purpose.ASSISTANT, utterance_id=utterance_id, audio=audio,
                                     mock_fixture=x_mock_fixture, text_override=text)
        question, meta = heard.text, transcript_meta(heard.transcript)
    result = await search.assistant(session, user, question)
    from app.i18n import pick
    from app.tts.service import synthesize

    tts = await synthesize(pick(result["answer"], user.lang), user.lang)
    return {**result, "audio_url": tts.url, "tts_provider": tts.provider, "meta": meta}

"""Speak-to-quiz (4.4), catch-up quiz, attempts -> evidence + Revise boxes."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from app import sse
from app.db import iso, new_session, utcnow
from app.i18n import pick, t
from app.llm.client import call_tool
from app.llm.schemas import QuizOut
from app.models import Lecture, Note, Quiz, QuizAnswer, QuizAttempt, QuizQuestion, Section, User
from app.services.common import (
    chapter_concepts,
    concept_payload,
    concepts_by_key,
    get_or_404,
    iter_points,
    latest_published_note,
    section_students,
)
from app.services.delivery import deliver
from app.services.revise import add_evidence, add_revise, target_note


def _langs(session: Session, section: Section) -> list[str]:
    langs = list(section.lecture_langs or ["en"])
    for s in section_students(session, section.id):
        if s.lang not in langs:
            langs.append(s.lang)
    if "en" not in langs:
        langs.append("en")
    return langs[:3]


def _save(session: Session, out: QuizOut, quiz: Quiz) -> Quiz:
    by_key = concepts_by_key(session, quiz.chapter_id)
    session.add(quiz)
    for i, q in enumerate(out.questions):
        if len(q.options) < 2:
            continue
        session.add(QuizQuestion(quiz_id=quiz.id, seq=i, concept_id=by_key[q.concept_key].id if q.concept_key in by_key else None,
                                 difficulty=q.difficulty, prompt=q.prompt, options=list(q.options),
                                 answer_index=max(0, min(q.answer_index, len(q.options) - 1)), explanation=q.explanation))
    session.commit()
    return quiz


async def create_from_request(session: Session, teacher: User, section_id: str, chapter_id: str, text: str) -> Quiz:
    section = get_or_404(session, Section, section_id)
    concepts = chapter_concepts(session, chapter_id)
    latest = latest_published_note(session, section_id, chapter_id)
    points = [pick(p.get("text"), "en") for p in iter_points(latest[0].content)] if latest else []
    langs = _langs(session, section)
    out = await call_tool("make_quiz", {"request": text, "count": 5, "kind": "class", "seed": text,
                                        "concepts": [concept_payload(c) for c in concepts], "notes_points": points},
                          QuizOut, langs)
    quiz = Quiz(chapter_id=chapter_id, section_id=section_id, created_by=teacher.id, kind="class", status="draft",
                langs=langs, title=out.title, request_text=text, lecture_id=latest[1].id if latest else None)
    return _save(session, out, quiz)


async def make_catchup_quiz(lecture_id: str) -> str | None:
    with new_session() as session:
        lecture = get_or_404(session, Lecture, lecture_id)
        existing = session.exec(select(Quiz).where(Quiz.lecture_id == lecture_id, Quiz.kind == "catchup")).first()
        if existing:
            return existing.id
        note = session.exec(select(Note).where(Note.lecture_id == lecture_id, Note.status == "published")).first()
        if not note or not lecture.chapter_id:
            return None
        taught = {k for p in iter_points(note.content) for k in p.get("concept_keys", [])}
        concepts = [c for c in chapter_concepts(session, lecture.chapter_id) if not taught or c.key in taught]
        section = get_or_404(session, Section, lecture.section_id)
        langs = _langs(session, section)
        out = await call_tool("make_quiz", {"request": "3 questions on today's class: 1 easy, 1 medium, 1 hard",
                                            "count": 3, "kind": "catchup", "seed": lecture_id,
                                            "concepts": [concept_payload(c) for c in concepts],
                                            "notes_points": [pick(p.get("text"), "en") for p in iter_points(note.content)]},
                              QuizOut, langs)
        quiz = Quiz(chapter_id=lecture.chapter_id, section_id=lecture.section_id, created_by=lecture.teacher_id,
                    kind="catchup", status="assigned", langs=langs, title=out.title, lecture_id=lecture_id,
                    assigned_at=utcnow(), request_text="catch-up")
        _save(session, out, quiz)
        return quiz.id


def assign(session: Session, quiz: Quiz) -> dict[str, Any]:
    if quiz.status == "assigned":
        return {"assigned": 0}
    quiz.status, quiz.assigned_at = "assigned", utcnow()
    session.add(quiz)
    students = section_students(session, quiz.section_id) if quiz.section_id else []
    for s in students:
        deliver(session, s, "quiz", lang=s.lang, ref_id=quiz.id, lecture_id=quiz.lecture_id, commit=False,
                title={lang: t("title_quiz", lang, title=pick(quiz.title, lang)) for lang in (s.lang, "en")})
    session.commit()
    sse.publish(f"section:{quiz.section_id}", "quiz_assigned", {"quiz_id": quiz.id})
    return {"assigned": len(students)}


def questions(session: Session, quiz_id: str) -> list[QuizQuestion]:
    return list(session.exec(select(QuizQuestion).where(QuizQuestion.quiz_id == quiz_id).order_by(QuizQuestion.seq)))


def quiz_view(session: Session, quiz: Quiz, viewer: User) -> dict[str, Any]:
    attempt = None
    if viewer.role == "student":
        if quiz.status != "assigned" or (quiz.section_id and quiz.section_id != viewer.section_id):
            raise HTTPException(404, "Quiz not found")
        attempt = session.exec(select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id,
                                                         QuizAttempt.student_id == viewer.id)).first()
    reveal = viewer.role != "student" or attempt is not None
    qs = []
    for q in questions(session, quiz.id):
        item = {"id": q.id, "seq": q.seq, "concept_id": q.concept_id, "difficulty": q.difficulty, "prompt": q.prompt,
                "options": q.options}
        if reveal:
            item |= {"answer_index": q.answer_index, "explanation": q.explanation}
        qs.append(item)
    return {"id": quiz.id, "title": quiz.title, "kind": quiz.kind, "status": quiz.status, "langs": quiz.langs,
            "request_text": quiz.request_text, "created_at": iso(quiz.created_at), "assigned_at": iso(quiz.assigned_at),
            "questions": qs, "attempt": attempt_dict(session, attempt) if attempt else None,
            "attempts_count": len(list(session.exec(select(QuizAttempt.id).where(QuizAttempt.quiz_id == quiz.id))))}


def attempt_dict(session: Session, attempt: QuizAttempt) -> dict[str, Any]:
    answers = session.exec(select(QuizAnswer).where(QuizAnswer.attempt_id == attempt.id))
    return {"id": attempt.id, "score": attempt.score, "total": attempt.total, "created_at": iso(attempt.created_at),
            "answers": [{"question_id": a.question_id, "chosen_index": a.chosen_index, "correct": a.correct} for a in answers]}


def submit_attempt(session: Session, student: User, quiz: Quiz, answers: list[dict[str, Any]]) -> dict[str, Any]:
    if quiz.status != "assigned" or (quiz.section_id and quiz.section_id != student.section_id):
        raise HTTPException(404, "Quiz not found")
    if session.exec(select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id, QuizAttempt.student_id == student.id)).first():
        raise HTTPException(409, "You already took this quiz")
    qs = {q.id: q for q in questions(session, quiz.id)}
    chosen = {a["question_id"]: int(a["chosen_index"]) for a in answers if a.get("question_id") in qs}
    kind = "catchup" if quiz.kind == "catchup" else "normal"
    source = "catchup_quiz" if quiz.kind == "catchup" else "quiz"
    attempt = QuizAttempt(quiz_id=quiz.id, student_id=student.id, kind=kind, total=len(qs))
    session.add(attempt)
    by_id = {c.id: c for c in concepts_by_key(session, quiz.chapter_id).values()}
    note = target_note(session, student, quiz.chapter_id)
    missed_concepts: dict[str, QuizQuestion] = {}
    outcome: dict[str, str] = {}
    for qid, q in qs.items():
        idx = chosen.get(qid, -1)
        correct = idx == q.answer_index
        attempt.score += int(correct)
        session.add(QuizAnswer(attempt_id=attempt.id, question_id=qid, chosen_index=idx, correct=correct))
        if q.concept_id:
            if not correct:
                outcome[q.concept_id] = "miss"
                missed_concepts.setdefault(q.concept_id, q)
            else:
                outcome.setdefault(q.concept_id, "hit")
    for cid, o in outcome.items():
        add_evidence(session, student.id, cid, source, attempt.id, o)
    for cid, q in missed_concepts.items():
        concept = by_id.get(cid)
        text = {lang: f"{pick(q.explanation, lang)} {pick(concept.revise, lang) if concept else ''}".strip()
                for lang in dict.fromkeys([student.lang, "en"])}
        add_revise(session, student, concept=concept, source=source, source_id=attempt.id, text=text, note=note)
    session.commit()
    sse.publish(f"section:{quiz.section_id}", "quiz_attempt", {"quiz_id": quiz.id})
    return {"attempt": attempt_dict(session, attempt), "quiz": quiz_view(session, quiz, student)}

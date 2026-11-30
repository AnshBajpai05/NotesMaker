"""Demo controller (DEMO_MODE only, plan Phase 10).

Each step of the 2-minute story (spec §16) runs from fixtures with one click, through the SAME
pipeline as the live path: fixture audio ids go through `voice.router.transcribe()` (mock provider),
segments through the lecture pipeline, notes through the LLM layer, deliveries through catch-up.
"""

from __future__ import annotations

import asyncio
import random
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app import seed, sse
from app.config import get_settings
from app.db import get_session, iso, new_session
from app.models import Concept, ConceptEvidence, Lecture, Note, Quiz, Section, User
from app.services import attendance, circulars, doubts, explain_back, lectures, notes, quiz, teach_amma
from app.services.common import get_or_404, section_students, spawn
from app.services.speech import transcribe_to_utterance
from app.voice import router as voice_router
from app.voice.mock import fixtures
from app.voice.types import Purpose

router = APIRouter(prefix="/api/demo", tags=["demo"])
DOUBT_FIXTURES = ["doubt_hypotenuse", "doubt_ladder", "doubt_which_c", "doubt_opposite", "doubt_longest"]
SEGMENT_MS = 75_000


def _require_demo() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Not found")


def _persona(session: Session, name: str) -> User:
    u = session.exec(select(User).where(User.persona == name)).first()
    if not u:
        raise HTTPException(409, "Demo data missing. Reset the demo first.")
    return u


def _current_lecture(session: Session, section_id: str) -> Lecture | None:
    return session.exec(select(Lecture).where(Lecture.section_id == section_id)
                        .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]


@router.post("/reset")
async def reset() -> dict:
    _require_demo()
    summary = seed.reset(full=True)
    sse.publish("demo", "reset", {})
    return summary


class Clock(BaseModel):
    end_in_s: float = 300


@router.post("/clock")
async def demo_clock(body: Clock, session: Session = Depends(get_session)) -> dict:
    """Shift today's bell schedule so 8B's live period (P4) ends `end_in_s` seconds from now (whole minutes)."""
    _require_demo()
    import math

    from app.models import School
    from app.school import BELL, now_school

    school = session.exec(select(School)).first()
    now = now_school()
    h, m = (int(x) for x in next(e for p, _s, e in BELL if p == 4).split(":"))
    base_end = now.replace(hour=h, minute=m, second=0, microsecond=0)
    school.demo_shift_min = math.ceil(((now - base_end).total_seconds() + body.end_in_s) / 60)
    session.add(school)
    session.commit()
    from datetime import timedelta

    end = base_end + timedelta(minutes=school.demo_shift_min)
    return {"demo_shift_min": school.demo_shift_min, "p4_ends_at": end.strftime("%H:%M:%S"),
            "seconds_left": round((end - now).total_seconds())}


@router.get("/state")
async def state(session: Session = Depends(get_session)) -> dict:
    _require_demo()
    teacher = _persona(session, "teacher")
    lec = _current_lecture(session, teacher.section_id)  # type: ignore[arg-type]
    is_today = lec is not None and lec.status in ("recording", "processing", "draft") or (
        lec is not None and lec.published_at is not None and lec.ended_at is not None and lec.catchup_started_at is not None)
    note = notes.latest_note(session, lec.id) if lec and is_today else None
    from app.models import Circular, ExplainBackAttempt

    kavya = _persona(session, "kavya")
    return {
        "lecture": {"id": lec.id, "status": lec.status, "started_at": iso(lec.started_at)} if lec and is_today else None,
        "note": {"id": note.id, "status": note.status} if note else None,
        "explain_back_done": bool(session.exec(select(ExplainBackAttempt).where(
            ExplainBackAttempt.student_id == kavya.id, ExplainBackAttempt.mode == "explain_back")).first()),
        "teach_amma_done": bool(session.exec(select(ExplainBackAttempt).where(
            ExplainBackAttempt.student_id == kavya.id, ExplainBackAttempt.mode == "teach_amma")).first()),
        "quiz": bool(session.exec(select(Quiz).where(Quiz.kind == "class")).first()),
        "circular_sent": bool(session.exec(select(Circular).where(Circular.status == "sent")).first()),
        "fixtures": sorted(fixtures().keys()),
    }


class LectureStep(BaseModel):
    seconds_per_segment: float = 1.4
    segments: int = 12


@router.post("/step/lecture")
async def step_lecture(body: LectureStep, session: Session = Depends(get_session)) -> dict:
    """Start class, take voice attendance, then stream the fixture lecture in as segments."""
    _require_demo()
    teacher = _persona(session, "teacher")
    section = get_or_404(session, Section, teacher.section_id)
    from app.models import Chapter

    chapter = session.exec(select(Chapter)).first()
    lec = lectures.start_lecture(session, teacher, section.id, chapter.id if chapter else None, "maths")
    utt, _ = await transcribe_to_utterance(session, teacher, Purpose.ATTENDANCE, None, f"lecture:{lec.id}", "attendance")
    parsed = await attendance.parse(session, lec, utt.text)
    attendance.confirm(session, lec, [a["id"] for a in parsed["absent"]], "voice")
    spawn(_feed_segments(lec.id, body.segments, body.seconds_per_segment), name=f"demo-feed-{lec.id}")
    return {"lecture_id": lec.id, "attendance_heard": utt.text, "absent": parsed["absent"]}


async def _feed_segments(lecture_id: str, n: int, gap_s: float) -> None:
    for seq in range(n):
        with new_session() as session:
            lec = session.get(Lecture, lecture_id)
            if not lec or lec.status != "recording":
                return
            await lectures.add_segment(session, lec, seq, seq * SEGMENT_MS, SEGMENT_MS, voice_router.silence_wav(400),
                                       mock_fixture=f"lecture_pythagoras#{seq}")
        await asyncio.sleep(gap_s)


@router.post("/step/doubts")
async def step_doubts(session: Session = Depends(get_session)) -> dict:
    """Evening, at home: five students tap "I didn't get this" on the hypotenuse part of the notes and
    say their doubt; one asks about a + b = c. Each gets an answer at once; the teacher sees them grouped."""
    _require_demo()
    teacher = _persona(session, "teacher")
    lec = _current_lecture(session, teacher.section_id)  # type: ignore[arg-type]
    if not lec or lec.status != "published":
        raise HTTPException(409, "Publish the notes first: doubts are asked at home, on the notes")
    from app.models import Note
    from app.services.catchup import absent_ids
    from app.services.common import point_for_offset

    note = session.exec(select(Note).where(Note.lecture_id == lec.id, Note.status == "published")).first()
    if not note:
        raise HTTPException(409, "No published notes yet")
    absent = absent_ids(session, lec.id)
    kavya = _persona(session, "kavya")
    pool = [s for s in section_students(session, lec.section_id) if s.id not in absent and s.id != kavya.id]
    rng = random.Random(lec.id)
    chosen = [kavya] + rng.sample(pool, 4)
    created = []
    for i, (student, fx) in enumerate(zip(chosen, DOUBT_FIXTURES, strict=False)):
        utt, _ = await transcribe_to_utterance(session, student, Purpose.DOUBT, None, f"lecture:{lec.id}", fx)
        point = point_for_offset(note.content, 11 * 60000 + 15000 + i * 17000)
        r = await doubts.ask_at_home(session, student, note, lec, point["id"] if point else None, utt.text,
                                     utt.detected_language)
        created.append({"offset_ms": r["offset_ms"], "text": utt.text})
    student = rng.choice(pool)
    utt, _ = await transcribe_to_utterance(session, student, Purpose.DOUBT, None, f"lecture:{lec.id}", "doubt_formula")
    point = point_for_offset(note.content, 4 * 60000 + 40000)
    await doubts.ask_at_home(session, student, note, lec, point["id"] if point else None, utt.text, utt.detected_language)
    while lec.id in doubts._clustering:  # let the scheduled run finish, then group once more
        await asyncio.sleep(0.2)
    await doubts.cluster(lec.id)
    return {"doubts": created, "confusion": doubts.confusion(session, session.get(Lecture, lec.id))}


@router.post("/step/bell")
async def step_bell(session: Session = Depends(get_session)) -> dict:
    """The bell rings: End class. Notes are drafted; the teacher still taps Publish (approval gate)."""
    _require_demo()
    teacher = _persona(session, "teacher")
    lec = _current_lecture(session, teacher.section_id)  # type: ignore[arg-type]
    if not lec or lec.status != "recording":
        raise HTTPException(409, "No class is running")
    from app.models import TranscriptSegment

    n = len(list(session.exec(select(TranscriptSegment.id).where(TranscriptSegment.lecture_id == lec.id))))
    lectures.end_lecture(session, lec, n)
    return {"lecture_id": lec.id, "expected_segments": n}


@router.post("/step/publish")
async def step_publish(session: Session = Depends(get_session)) -> dict:
    _require_demo()
    teacher = _persona(session, "teacher")
    lec = _current_lecture(session, teacher.section_id)  # type: ignore[arg-type]
    if not lec:
        raise HTTPException(409, "No lecture")
    for _ in range(360):  # wait for the draft if End was just pressed (real LLM: ~50 s)
        session.refresh(lec)
        if lec.status in ("draft", "published"):
            break
        await asyncio.sleep(0.5)
    if lec.status == "published":
        return {"already": True}
    if lec.status != "draft":
        raise HTTPException(409, "Draft not ready yet")
    note = notes.publish(session, lec)
    return {"note_id": note.id}


@router.post("/step/explain")
async def step_explain(session: Session = Depends(get_session)) -> dict:
    _require_demo()
    kavya = _persona(session, "kavya")
    concept = session.exec(select(Concept).where(Concept.key == "pythagoras_formula")).first()
    utt, tr = await transcribe_to_utterance(session, kavya, Purpose.EXPLAIN_BACK, None, f"concept:{concept.id}",
                                            "kavya_explain")
    return await explain_back.run(session, kavya, concept, utt.text, utt.detected_language)


@router.post("/step/quiz")
async def step_quiz(session: Session = Depends(get_session)) -> dict:
    """Teacher asks for a quiz by voice, assigns it; classmates take it (synthetic, consistent with history)."""
    _require_demo()
    teacher = _persona(session, "teacher")
    from app.models import Chapter

    chapter = session.exec(select(Chapter)).first()
    utt, _ = await transcribe_to_utterance(session, teacher, Purpose.QUIZ_REQUEST, None, f"chapter:{chapter.id}",
                                           "quiz_request")
    q = await quiz.create_from_request(session, teacher, teacher.section_id, chapter.id, utt.text)  # type: ignore[arg-type]
    quiz.assign(session, q)
    taken = _synthetic_attempts(session, q, exclude={_persona(session, "kavya").id, _persona(session, "arjun").id})
    return {"heard": utt.text, "quiz_id": q.id, "synthetic_attempts": taken}


def _synthetic_attempts(session: Session, q: Quiz, exclude: set[str]) -> int:
    rng = random.Random(q.id)
    qs = quiz.questions(session, q.id)
    n = 0
    for s in section_students(session, q.section_id):  # type: ignore[arg-type]
        if s.id in exclude or rng.random() < 0.3:
            continue
        answers = []
        for qq in qs:
            ev = session.exec(select(ConceptEvidence).where(ConceptEvidence.student_id == s.id,
                                                            ConceptEvidence.concept_id == qq.concept_id)
                              .order_by(ConceptEvidence.created_at.desc())).first()  # type: ignore[union-attr]
            knows = (ev.outcome == "hit") if ev else True  # consistent with history: headline stays "12 of 40"
            wrong = next(i for i in range(len(qq.options)) if i != qq.answer_index)
            answers.append({"question_id": qq.id, "chosen_index": qq.answer_index if knows else wrong})
        quiz.submit_attempt(session, s, q, answers)
        n += 1
    return n


@router.post("/step/circular")
async def step_circular(session: Session = Depends(get_session)) -> dict:
    _require_demo()
    principal = _persona(session, "principal")
    utt, _ = await transcribe_to_utterance(session, principal, Purpose.CIRCULAR, None, None, "circular_ptm")
    view = await circulars.create(session, principal, utt.text)
    from app.models import Circular

    circ = get_or_404(session, Circular, view["id"])
    return await circulars.send(session, circ)


@router.post("/step/teach_amma")
async def step_teach_amma(session: Session = Depends(get_session)) -> dict:
    _require_demo()
    kavya = _persona(session, "kavya")
    found = session.exec(select(Note, Lecture).where(Note.lecture_id == Lecture.id, Lecture.section_id == kavya.section_id,
                                                     Note.status == "published")
                         .order_by(Note.published_at.desc())).first()  # type: ignore[union-attr]
    if not found:
        raise HTTPException(409, "Publish today's notes first")
    note, lec = found
    utt, _ = await transcribe_to_utterance(session, kavya, Purpose.TEACH_AMMA, None, f"lecture:{lec.id}", "teach_amma_kavya")
    return await teach_amma.run(session, kavya, lec, note, utt.text, utt.detected_language)


@router.post("/run-all")
async def run_all(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Whole story, unattended (rehearsal / smoke test)."""
    _require_demo()
    out: dict[str, Any] = {}
    out["lecture"] = await step_lecture(LectureStep(seconds_per_segment=0.05), session)
    await asyncio.sleep(1.5)
    out["bell"] = await step_bell(session)
    out["publish"] = await step_publish(session)
    out["doubts"] = (await step_doubts(session))["doubts"]
    out["explain"] = {"misses": [m["key"] for m in (await step_explain(session))["misses"]]}
    out["quiz"] = await step_quiz(session)
    out["circular"] = {"recipients": (await step_circular(session))["recipients"]}
    out["teach_amma"] = {"misses": [m["key"] for m in (await step_teach_amma(session))["misses"]]}
    return out

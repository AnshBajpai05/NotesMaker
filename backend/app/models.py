"""Data model (plan §2). Flat and boring. ids are hex UUIDs, timestamps naive UTC.

Multilingual text is `dict[str, str]` keyed by ISO 639-1 code.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.db import utcnow


def uid() -> str:
    return uuid.uuid4().hex


def _json(default: Any = None) -> Any:
    factory = (lambda: dict()) if default is dict else (lambda: list()) if default is list else None
    if factory:
        return Field(default_factory=factory, sa_column=Column(JSON))
    return Field(default=None, sa_column=Column(JSON))


class School(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    name: str
    board: str = "state"  # state | cbse | icse
    city: str = ""
    demo_shift_min: int = 0  # DEMO_MODE: today's bell schedule shifted so a period is live now


class Section(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    school_id: str = Field(index=True)
    name: str  # "8B"
    grade: int
    lecture_langs: list[str] = _json(list)


class User(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    role: str = Field(index=True)  # student | teacher | parent | principal
    first_name: str
    last_name: str = ""
    lang: str = "en"
    school_id: str | None = Field(default=None, index=True)
    section_id: str | None = Field(default=None, index=True)
    child_id: str | None = Field(default=None, index=True)  # parents
    phone: str | None = None
    relation: str | None = None  # parents: "Amma", "Appa", "Mother", "Father"
    consent_at: datetime | None = None  # students under 18 need parental consent for voice
    persona: str | None = None  # demo persona tag (e.g. "kavya")
    names: dict = _json(dict)  # first name in other scripts, e.g. {"ta": "அர்ஜுன்"} for voice notes
    staff_id: str | None = Field(default=None, index=True)  # teachers / principal log in with this
    password_hash: str | None = None
    roll_no: int | None = None
    subjects: list[str] = _json(list)  # teachers: subjects they teach
    auto_publish: bool = True  # teachers: publish notes the moment the period ends
    is_admin: bool = False  # a teacher with principal rights (school overview, circulars)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class Chapter(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    board: str = "state"
    grade: int
    subject: str
    number: int
    title: dict = _json(dict)
    textbook_pages: str = ""


class Concept(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    chapter_id: str = Field(index=True)
    key: str = Field(index=True)
    order: int = 0
    name: dict = _json(dict)
    aliases: list[str] = _json(list)
    description: dict = _json(dict)
    gap_phrase: dict = _json(dict)  # "don't know which side is the hypotenuse"
    confusion_summary: dict = _json(dict)  # used to label doubt spikes
    revise: dict = _json(dict)  # simpler explanation used for Revise boxes
    follow_up: dict = _json(dict)
    key_ideas: list[dict] = _json(list)  # [{key, concept_key, text{}, cues[], revise{}, follow_up{}}]
    cues: list[str] = _json(list)  # keyword cues (both scripts) for mock grading/search


class Lecture(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    section_id: str = Field(index=True)
    teacher_id: str = Field(index=True)
    subject: str = "maths"
    chapter_id: str | None = None
    status: str = "recording"  # recording | processing | draft | published
    started_at: datetime = Field(default_factory=utcnow)
    ended_at: datetime | None = None
    published_at: datetime | None = None
    expected_segments: int | None = None
    outline: list[dict] = _json(list)
    catchup_started_at: datetime | None = None
    catchup_done_at: datetime | None = None
    error: str | None = None
    slot_id: str | None = None  # timetable period this class belongs to
    scheduled_end_at: datetime | None = None  # NotesMaker stops recording here
    auto_publish: bool = True
    date: str | None = None  # YYYY-MM-DD (school timezone)


class TranscriptSegment(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    lecture_id: str = Field(index=True)
    seq: int
    offset_ms: int
    duration_ms: int
    text: str = ""
    detected_language: str | None = None
    provider: str | None = None
    provider_request_id: str | None = None
    provider_latency_ms: int | None = None
    roundtrip_ms: int | None = None
    status: str = "queued"  # queued | done | failed
    audio_path: str | None = None
    replay_path: str | None = None  # compressed lecture audio kept LECTURE_AUDIO_RETENTION_DAYS for replay
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class Note(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    lecture_id: str = Field(index=True)
    version: int = 1
    langs: list[str] = _json(list)
    content: dict = _json(dict)  # NotesDoc
    status: str = "draft"  # draft | published
    created_at: datetime = Field(default_factory=utcnow)
    published_at: datetime | None = None
    llm_provider: str | None = None


class ReviseItem(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    student_id: str = Field(index=True)
    note_id: str | None = Field(default=None, index=True)
    point_id: str | None = None
    concept_id: str | None = None
    source: str  # explain_back | quiz | doubt | teach_amma | catchup_quiz
    source_id: str | None = None
    title: dict = _json(dict)
    text: dict = _json(dict)
    created_at: datetime = Field(default_factory=utcnow)
    resolved_at: datetime | None = None


class Attendance(SQLModel, table=True):
    """Period-wise register. Live classes link a lecture; history rows only carry date/subject/period."""

    id: str = Field(default_factory=uid, primary_key=True)
    lecture_id: str | None = Field(default=None, index=True)
    student_id: str = Field(index=True)
    section_id: str | None = Field(default=None, index=True)
    date: str | None = Field(default=None, index=True)  # YYYY-MM-DD (school timezone)
    subject: str | None = None
    period: int | None = None
    status: str  # present | absent
    source: str = "voice"  # voice | tap | seed


class Delivery(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True)
    lecture_id: str | None = Field(default=None, index=True)
    # notes | voice_summary | parent_daily | absence_alert | circular | homework | quiz | weekly
    # | teach_amma | catchup_quiz | parent_question
    kind: str
    lang: str = "en"
    channel: str = "app"
    title: dict = _json(dict)
    text: str = ""
    audio_url: str | None = None
    tts_provider: str | None = None
    ref_id: str | None = None
    meta: dict = _json(dict)
    status: str = "delivered"
    created_at: datetime = Field(default_factory=utcnow)
    delivered_at: datetime | None = None
    opened_at: datetime | None = None


class Doubt(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    lecture_id: str = Field(index=True)
    student_id: str = Field(index=True)
    offset_ms: int
    text: str
    lang: str | None = None
    cluster_id: str | None = None
    flagged: bool = False
    note_id: str | None = None  # home doubts: asked on the published notes
    point_id: str | None = None  # ...on this point of the notes
    created_at: datetime = Field(default_factory=utcnow)


class DoubtCluster(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    lecture_id: str = Field(index=True)
    start_ms: int
    end_ms: int
    summary: dict = _json(dict)
    simpler_explanation: dict = _json(dict)
    concept_id: str | None = None
    point_id: str | None = None
    count: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class Quiz(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    lecture_id: str | None = None
    chapter_id: str
    section_id: str | None = None
    created_by: str
    kind: str = "class"  # class | catchup
    status: str = "draft"  # draft | assigned
    langs: list[str] = _json(list)
    title: dict = _json(dict)
    request_text: str = ""
    for_student_id: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    assigned_at: datetime | None = None


class QuizQuestion(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    quiz_id: str = Field(index=True)
    seq: int = 0
    concept_id: str | None = None
    difficulty: str = "easy"
    prompt: dict = _json(dict)
    options: list[dict] = _json(list)
    answer_index: int = 0
    explanation: dict = _json(dict)


class QuizAttempt(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    quiz_id: str = Field(index=True)
    student_id: str = Field(index=True)
    kind: str = "normal"  # normal | catchup
    score: int = 0
    total: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class QuizAnswer(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    attempt_id: str = Field(index=True)
    question_id: str
    chosen_index: int
    correct: bool


class ExplainBackAttempt(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    student_id: str = Field(index=True)
    concept_id: str | None = None
    lecture_id: str | None = None
    mode: str = "explain_back"  # explain_back | teach_amma
    transcript: str = ""
    lang: str | None = None
    result: dict = _json(dict)
    created_at: datetime = Field(default_factory=utcnow)


class ConceptEvidence(SQLModel, table=True):
    """Single source of truth for the understanding dashboard."""

    id: str = Field(default_factory=uid, primary_key=True)
    student_id: str = Field(index=True)
    concept_id: str = Field(index=True)
    source: str  # explain_back | quiz | catchup_quiz | teach_amma | doubt | seed
    source_id: str | None = None
    outcome: str  # hit | miss
    created_at: datetime = Field(default_factory=utcnow)


class Circular(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    school_id: str
    author_id: str
    transcript: str
    title: dict = _json(dict)
    content: dict = _json(dict)
    langs: list[str] = _json(list)
    status: str = "draft"  # draft | sent
    created_at: datetime = Field(default_factory=utcnow)
    sent_at: datetime | None = None
    recipients: int = 0


class Utterance(SQLModel, table=True):
    """A transcribed short utterance; endpoints that act on speech accept its id."""

    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True)
    purpose: str
    context_ref: str | None = None
    text: str
    detected_language: str | None = None
    provider: str | None = None
    voice_log_id: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class VoiceLog(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    purpose: str
    user_id: str | None = None
    provider: str | None = None
    lang_requested: list[str] = _json(list)
    detected_language: str | None = None
    audio_ms: int = 0
    provider_latency_ms: int | None = None
    roundtrip_ms: int | None = None
    fallback_used: bool = False
    provider_request_id: str | None = None
    attempts: list[dict] = _json(list)
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class LlmLog(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    prompt_name: str
    provider: str
    model: str | None = None
    latency_ms: int = 0
    ok: bool = True
    retried: bool = False
    fell_back_to_mock: bool = False
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class AuthSession(SQLModel, table=True):
    token: str = Field(primary_key=True)
    user_id: str | None = Field(default=None, index=True)  # None = OTP verified, profile not chosen yet
    phone: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    expires_at: datetime


class OtpCode(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    phone: str = Field(index=True)
    code: str
    created_at: datetime = Field(default_factory=utcnow)
    expires_at: datetime
    used: bool = False
    attempts: int = 0


class TimetableSlot(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    section_id: str = Field(index=True)
    day: int  # 0 = Monday ... 5 = Saturday
    period: int
    start: str  # "09:00" school time
    end: str
    subject: str
    teacher_id: str | None = Field(default=None, index=True)


class Homework(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    section_id: str = Field(index=True)
    subject: str
    teacher_id: str | None = None
    lecture_id: str | None = None
    text: dict = _json(dict)
    due_date: str | None = None  # YYYY-MM-DD
    source: str = "form"  # form | voice | notes
    created_at: datetime = Field(default_factory=utcnow)


class HomeworkStatus(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    homework_id: str = Field(index=True)
    student_id: str = Field(index=True)
    done_at: datetime = Field(default_factory=utcnow)


class Assessment(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    section_id: str = Field(index=True)
    subject: str
    title: str
    kind: str = "unit_test"  # unit_test | exam | quiz | assignment
    max_marks: float = 25
    date: str  # YYYY-MM-DD
    created_by: str | None = None
    quiz_id: str | None = None


class Mark(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    assessment_id: str = Field(index=True)
    student_id: str = Field(index=True)
    marks: float

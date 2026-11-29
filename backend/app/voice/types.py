from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Purpose(StrEnum):
    LECTURE_SEGMENT = "lecture_segment"
    ATTENDANCE = "attendance"
    VOICE_EDIT = "voice_edit"
    QUIZ_REQUEST = "quiz_request"
    HOMEWORK = "homework"
    CIRCULAR = "circular"
    EXPLAIN_BACK = "explain_back"
    DOUBT = "doubt"
    VOICE_SEARCH = "voice_search"
    TEACH_AMMA = "teach_amma"
    STUDENT_RECAP = "student_recap"
    PARENT_QUESTION = "parent_question"
    ASSISTANT = "assistant"


# Max audio per purpose (plan §3.4). Lecture segments are split instead of rejected.
PURPOSE_MAX_MS: dict[Purpose, int] = {
    Purpose.LECTURE_SEGMENT: 90_000,
    Purpose.ATTENDANCE: 20_000,
    Purpose.VOICE_EDIT: 30_000,
    Purpose.QUIZ_REQUEST: 30_000,
    Purpose.HOMEWORK: 30_000,
    Purpose.CIRCULAR: 180_000,
    Purpose.EXPLAIN_BACK: 180_000,
    Purpose.DOUBT: 30_000,
    Purpose.VOICE_SEARCH: 15_000,
    Purpose.ASSISTANT: 30_000,
    Purpose.TEACH_AMMA: 330_000,
    Purpose.STUDENT_RECAP: 120_000,
    Purpose.PARENT_QUESTION: 120_000,
}

# Roles allowed to use each purpose (server-side check in the transcribe endpoint).
PURPOSE_ROLES: dict[Purpose, set[str]] = {
    Purpose.LECTURE_SEGMENT: {"teacher"},
    Purpose.ATTENDANCE: {"teacher"},
    Purpose.VOICE_EDIT: {"teacher"},
    Purpose.QUIZ_REQUEST: {"teacher"},
    Purpose.HOMEWORK: {"teacher"},
    Purpose.CIRCULAR: {"principal", "teacher"},
    Purpose.EXPLAIN_BACK: {"student"},
    Purpose.DOUBT: {"student"},
    Purpose.VOICE_SEARCH: {"student"},
    Purpose.ASSISTANT: {"student"},
    Purpose.TEACH_AMMA: {"student"},
    Purpose.STUDENT_RECAP: {"student"},
    Purpose.PARENT_QUESTION: {"parent"},
}

# Hard cap on a single REST request to Wispr (their limit is 6 min / 25 MB).
WISPR_MAX_REQUEST_MS = 330_000


@dataclass
class ContextMaterials:
    """Raw material that `context.build()` picks from per purpose. Loaded from the DB by
    `app.services.voice_context.load_materials()`; never sent to the frontend."""

    lecture_langs: list[str] | None = None
    concept_names: list[str] = field(default_factory=list)
    concept_aliases: list[str] = field(default_factory=list)
    formula_words: list[str] = field(default_factory=list)
    roster_names: list[str] = field(default_factory=list)
    staff_names: list[str] = field(default_factory=list)
    subject_words: list[str] = field(default_factory=list)
    chapter_title: str | None = None
    textbook_sections: list[str] = field(default_factory=list)
    school_name: str | None = None
    child_name: str | None = None
    teacher_name: str | None = None
    prev_text: str | None = None  # lecture continuity
    recent_transcript: str | None = None  # doubts: last 2 minutes of lecture
    selected_text: str | None = None  # voice edit: the point being edited
    content_text: str | None = None  # voice edit: full draft notes as plain text


@dataclass
class TranscribeExtra:
    materials: ContextMaterials = field(default_factory=ContextMaterials)
    mock_fixture: str | None = None  # X-Mock-Fixture (DEMO_MODE / tests / replay)
    seq: int | None = None  # lecture segment number (mock lecture uses it)
    force_chain: list[str] | None = None  # e.g. ["sarvam"] for a literal re-check
    purpose: Purpose | None = None  # filled in by the router


@dataclass
class ProviderResult:
    text: str
    detected_language: str | None
    request_id: str | None = None
    latency_ms: int | None = None  # provider-reported processing time (Wispr total_time)


@dataclass
class Transcript:
    text: str
    detected_language: str | None
    provider: str
    provider_request_id: str | None
    provider_latency_ms: int | None
    roundtrip_ms: int
    audio_ms: int
    fallback_used: bool
    voice_log_id: str | None = None
    quality_warning: str | None = None
    language_requested: list[str] = field(default_factory=list)


class SttError(Exception):
    """Every provider failed. The UI shows "Couldn't hear that, tap to retry"."""

    def __init__(self, message: str, *, user_message: str = "Couldn't hear that. Tap to retry."):
        super().__init__(message)
        self.user_message = user_message


class AudioTooLong(SttError):
    pass


class ProviderUnavailable(Exception):
    """Provider not configured (no key). Skipped silently."""


class ProviderError(Exception):
    def __init__(self, message: str, *, status: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.status = status
        self.retryable = retryable


class ProviderAuthError(ProviderError):
    pass


class PayloadTooLarge(ProviderError):
    pass


class BadRequest(ProviderError):
    pass

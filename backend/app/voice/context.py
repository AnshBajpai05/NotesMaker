"""Builds the Wispr Flow request `language` + `context` per purpose (plan §3.4).

This is the ONLY place where those two fields are decided. Other STT adapters (Sarvam, Groq)
derive their own hints (keyterms / prompt) from the same output, so behaviour stays consistent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.voice.types import ContextMaterials, Purpose, TranscribeExtra

if TYPE_CHECKING:
    from app.models import User

APP_NAME = "NotesMate"
DICTIONARY_CAP = 100
BEFORE_TEXT_CHARS = 300
CONTENT_TEXT_CHARS = 4000

APP_TYPE: dict[Purpose, str] = {
    Purpose.LECTURE_SEGMENT: "other",
    Purpose.ATTENDANCE: "other",
    Purpose.VOICE_EDIT: "ai",
    Purpose.QUIZ_REQUEST: "ai",
    Purpose.HOMEWORK: "other",
    Purpose.CIRCULAR: "email",
    Purpose.EXPLAIN_BACK: "other",
    Purpose.DOUBT: "ai",
    Purpose.VOICE_SEARCH: "ai",
    Purpose.ASSISTANT: "ai",
    Purpose.TEACH_AMMA: "other",
    Purpose.STUDENT_RECAP: "other",
    Purpose.PARENT_QUESTION: "email",
}

GENERIC_MATHS_WORDS = ["a squared", "b squared", "c squared", "square root", "hypotenuse", "theorem",
                       "triangle", "right angle", "exercise"]
CIRCULAR_EVENT_WORDS = ["PTM", "parent-teacher meeting", "sports day", "fees", "report card",
                        "holiday", "annual day", "exam timetable", "uniform"]
HOMEWORK_WORDS = ["exercise", "questions", "due", "Friday", "Monday", "worksheet", "textbook"]


def _dedupe(langs: list[str | None]) -> list[str]:
    out: list[str] = []
    for lang in langs:
        if lang and lang not in out:
            out.append(lang)
    return out


def student_langs(student: User) -> list[str]:
    """Phase 0 decision point (docs/wispr_spike.md). Default per plan: [student.lang, "en"].

    Switch to `[student.lang]` alone if the live spike shows Flow drifting into English for
    Tamil speech when "en" is also passed.
    """
    return _dedupe([student.lang or "en", "en"])


def teacher_command_langs(user: User) -> list[str]:
    return _dedupe([user.lang or "en", "en"])


def build_dictionary(*groups: list[str]) -> list[str]:
    """Priority order is the argument order. Case-insensitive dedupe, capped at 100 terms."""
    seen: set[str] = set()
    out: list[str] = []
    for group in groups:
        for term in group:
            t = (term or "").strip()
            if not t or t.lower() in seen:
                continue
            seen.add(t.lower())
            out.append(t)
            if len(out) >= DICTIONARY_CAP:
                return out
    return out


def build(purpose: Purpose, speaker: User, extra: TranscribeExtra | None = None) -> tuple[list[str], dict[str, Any]]:
    """Return `(language, context)` for a Wispr REST request."""
    m: ContextMaterials = extra.materials if extra else ContextMaterials()
    ctx: dict[str, Any] = {
        "app": {"name": APP_NAME, "type": APP_TYPE[purpose]},
        "user_identifier": speaker.id,  # internal id only: never phone or email
        "user_first_name": speaker.first_name,
        "user_last_name": speaker.last_name or "",
    }
    language: list[str]
    dictionary: list[str]

    if purpose == Purpose.LECTURE_SEGMENT:
        language = _dedupe(list(m.lecture_langs or [speaker.lang or "en", "en"]))
        dictionary = build_dictionary(m.concept_names, m.concept_aliases, m.formula_words,
                                      [speaker.full_name] if speaker.full_name else [])
        if m.prev_text:
            ctx["textbox_contents"] = {"before_text": m.prev_text[-BEFORE_TEXT_CHARS:], "selected_text": "",
                                       "after_text": ""}
    elif purpose == Purpose.ATTENDANCE:
        language = teacher_command_langs(speaker)
        dictionary = build_dictionary(m.roster_names)
    elif purpose == Purpose.VOICE_EDIT:
        language = teacher_command_langs(speaker)
        dictionary = build_dictionary(m.concept_names, m.concept_aliases, m.subject_words)
        ctx["textbox_contents"] = {"before_text": "", "selected_text": (m.selected_text or "")[:1000],
                                   "after_text": ""}
        if m.content_text:
            ctx["content_text"] = m.content_text[:CONTENT_TEXT_CHARS]
    elif purpose == Purpose.QUIZ_REQUEST:
        language = teacher_command_langs(speaker)
        dictionary = build_dictionary([m.chapter_title] if m.chapter_title else [], m.concept_names)
    elif purpose == Purpose.HOMEWORK:
        language = teacher_command_langs(speaker)
        dictionary = build_dictionary([m.chapter_title] if m.chapter_title else [], m.textbook_sections,
                                      HOMEWORK_WORDS)
    elif purpose == Purpose.CIRCULAR:
        language = teacher_command_langs(speaker)
        dictionary = build_dictionary([m.school_name] if m.school_name else [], m.staff_names,
                                      CIRCULAR_EVENT_WORDS)
    elif purpose in (Purpose.EXPLAIN_BACK, Purpose.TEACH_AMMA):
        language = student_langs(speaker)
        dictionary = build_dictionary(m.concept_names, m.concept_aliases)
    elif purpose == Purpose.DOUBT:
        language = student_langs(speaker)
        dictionary = build_dictionary(m.concept_names, m.concept_aliases, m.subject_words)
        if m.recent_transcript:
            ctx["content_text"] = m.recent_transcript[-CONTENT_TEXT_CHARS:]
    elif purpose == Purpose.VOICE_SEARCH:
        language = student_langs(speaker)
        dictionary = build_dictionary(m.concept_names, m.concept_aliases)
    elif purpose == Purpose.ASSISTANT:
        language = student_langs(speaker)
        dictionary = build_dictionary(m.concept_names, m.concept_aliases, m.subject_words)
    elif purpose == Purpose.STUDENT_RECAP:
        language = student_langs(speaker)
        dictionary = build_dictionary(m.concept_names, m.concept_aliases, m.subject_words)
    elif purpose == Purpose.PARENT_QUESTION:
        language = _dedupe([speaker.lang or "en"])
        dictionary = build_dictionary([m.child_name] if m.child_name else [],
                                      [m.teacher_name] if m.teacher_name else [], m.subject_words)
    else:  # pragma: no cover - enum is exhaustive
        raise ValueError(f"unknown purpose {purpose}")

    ctx["dictionary_context"] = dictionary
    return language, ctx


def hint_terms(context: dict[str, Any], limit: int = 50) -> list[str]:
    """Dictionary terms for providers that take keyword hints (Sarvam keyterms, Whisper prompt)."""
    return [t for t in context.get("dictionary_context", []) if len(t) <= 64][:limit]

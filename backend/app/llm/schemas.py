"""Pydantic models for every LLM output. Multilingual fields use `ML`.

`ML` validates as `dict[str, str]`, but its JSON schema carries an `x-ml` marker. At call time
`client.py` replaces each marker with an object that has one *required* string property per
requested language (e.g. {"ta": ..., "en": ...}). Every provider then has to produce every language,
and no provider ever sees `additionalProperties`.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, WithJsonSchema

ML = Annotated[dict[str, str], WithJsonSchema({"type": "object", "x-ml": True})]


# ---- 4.1 structure_notes ------------------------------------------------------------------
class NotePointOut(BaseModel):
    id: str = Field(description="Stable id like p1, p2, ... unique across the whole document")
    text: ML
    source_segments: list[str] = Field(description="Segment ids this point came from, e.g. ['S07','S08']")
    concept_keys: list[str] = Field(description="Keys of the chapter concepts this point teaches")


class NoteSectionOut(BaseModel):
    heading: ML
    points: list[NotePointOut]


class FormulaOut(BaseModel):
    latex: str = Field(description="KaTeX-compatible LaTeX, e.g. a^2 + b^2 = c^2")
    spoken: ML = Field(description="How the formula is read aloud")
    source_segments: list[str]


class KeyTermOut(BaseModel):
    term: ML
    definition: ML


class HomeworkOut(BaseModel):
    present: bool = Field(description="True only if the teacher actually set homework")
    text: ML


class NotesDocOut(BaseModel):
    title: ML
    sections: list[NoteSectionOut]
    formulas: list[FormulaOut]
    key_terms: list[KeyTermOut]
    homework: HomeworkOut
    voice_summary_script: ML = Field(description="<=250 words, friendly, spoken summary for absent students")
    parent_line: ML = Field(description="One sentence on what was taught + one question to ask the child. "
                                        "Use the literal placeholder {child} for the child's first name.")


class OutlineOut(BaseModel):
    headings: list[ML] = Field(description="2-6 short headings covering what has been taught so far")


# ---- 4.3 grade_explanation -------------------------------------------------------------------
class MisconceptionOut(BaseModel):
    idea_key: str
    said: str = Field(description="Short quote of what the student actually said")
    why_wrong: ML


class ReviseOut(BaseModel):
    idea_key: str
    text: ML = Field(description="Simpler explanation of the missed idea, 1-3 sentences")


class GradeOut(BaseModel):
    ideas_hit: list[str]
    ideas_missed: list[str]
    misconceptions: list[MisconceptionOut]
    feedback: ML = Field(description="Warm, specific, 2 sentences: what they got right, what they missed")
    follow_up_question: ML
    revise: list[ReviseOut] = Field(description="One entry per missed idea or misconception")


class TeachAmmaOut(GradeOut):
    parent_summary: ML = Field(description="2-3 short sentences for the parent, spoken aloud")
    question_for_child: ML = Field(description="One simple question the parent can ask the child")


# ---- 4.4 make_quiz -----------------------------------------------------------------------------
class QuizQuestionOut(BaseModel):
    concept_key: str
    difficulty: Literal["easy", "medium", "hard"]
    prompt: ML
    options: list[ML] = Field(description="Exactly 4 options")
    answer_index: int = Field(description="0-based index of the correct option")
    explanation: ML


class QuizOut(BaseModel):
    title: ML
    questions: list[QuizQuestionOut]


# ---- 4.5 cluster_doubts ------------------------------------------------------------------------
class DoubtClusterOut(BaseModel):
    doubt_ids: list[str]
    start_ms: int
    end_ms: int
    concept_key: str = Field(description="Concept key the confusion is about, or '' if none fits")
    summary: ML = Field(description="One sentence naming the confusion, e.g. 'Which side is the hypotenuse?'")
    simpler_explanation: ML


class DoubtClustersOut(BaseModel):
    clusters: list[DoubtClusterOut]
    flagged_doubt_ids: list[str] = Field(description="Abusive / off-topic / unsafe doubts to hide")


# ---- 4.6 parse_attendance ----------------------------------------------------------------------
class AttendanceOut(BaseModel):
    absent_ids: list[str]
    unmatched_names: list[str]
    confidence: float = Field(description="0..1")


# ---- 4.9 small prompts -----------------------------------------------------------------------------
class CircularOut(BaseModel):
    title: ML
    text: ML = Field(description="Clean announcement, <= 60 seconds when read aloud")


class RecapOut(BaseModel):
    title: ML
    steps: list[ML]
    opening_question: ML


class AssistantOut(BaseModel):
    answer: ML
    steps: list[ML]
    related_point_ids: list[str]


class HomeworkParseOut(BaseModel):
    exercise: str
    questions: str
    due: str
    text: ML


class EditOpOut(BaseModel):
    point_id: str
    new_text: ML


class EditNotesOut(BaseModel):
    ops: list[EditOpOut]
    explanation: str


class SearchRerankOut(BaseModel):
    point_ids: list[str] = Field(description="Best first, at most 3")


class ParentQuestionOut(BaseModel):
    translated: ML = Field(description="The parent's question, in the teacher's language(s)")
    topic: str


class WeeklyParentOut(BaseModel):
    text: ML


# ---- translate_note (notes on demand in a family's language) -------------------------------------------
class TranslatedText(BaseModel):
    key: str = Field(description="The key exactly as given in the input")
    text: str = Field(description="The text fully written in the target language")


class TranslateOut(BaseModel):
    items: list[TranslatedText]

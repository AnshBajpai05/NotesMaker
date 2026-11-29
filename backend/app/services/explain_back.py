"""Explain it back (4.3): student explains a concept aloud -> graded on meaning -> evidence + Revise boxes."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session

from app.db import iso
from app.i18n import pick
from app.llm.client import call_tool
from app.llm.schemas import GradeOut
from app.models import Concept, ExplainBackAttempt, User
from app.services.common import concepts_by_key
from app.services.revise import add_revise, evidence_for_ideas, target_note
from app.tts.service import synthesize


def idea_payloads(concept: Concept, by_key: dict[str, Concept]) -> list[dict[str, Any]]:
    out = []
    for idea in concept.key_ideas or []:
        target = by_key.get(idea.get("concept_key", concept.key)) or concept
        out.append({"key": idea["key"], "concept_key": target.key, "text": idea.get("text"), "label": idea.get("label"),
                    "cues": idea.get("cues", []), "misconception_patterns": idea.get("misconception_patterns", []),
                    "revise": idea.get("revise") or target.revise, "follow_up": target.follow_up})
    return out


async def run(session: Session, student: User, concept: Concept, transcript: str, lang: str | None) -> dict[str, Any]:
    by_key = concepts_by_key(session, concept.chapter_id)
    ideas = idea_payloads(concept, by_key)
    langs = list(dict.fromkeys([student.lang or "en", "en"]))
    payload = {"concept": {"key": concept.key, "name": concept.name, "description": concept.description,
                           "follow_up": concept.follow_up},
               "key_ideas": [{k: v for k, v in i.items() if k != "concept_key"} | {"concept_key": i["concept_key"]}
                             for i in ideas],
               "transcript": transcript, "student_lang": student.lang, "student_first_name": student.first_name}
    out = await call_tool("grade_explanation", payload, GradeOut, langs)
    return await record(session, student, concept, transcript, lang, out, ideas, by_key, mode="explain_back")


async def record(session: Session, student: User, concept: Concept | None, transcript: str, lang: str | None,
                 out: GradeOut, ideas: list[dict[str, Any]], by_key: dict[str, Concept], *, mode: str,
                 lecture_id: str | None = None, note_id: str | None = None) -> dict[str, Any]:
    idea_by_key = {i["key"]: i for i in ideas}
    valid = set(idea_by_key)
    hits = [k for k in out.ideas_hit if k in valid]
    missed = [k for k in out.ideas_missed if k in valid and k not in hits]
    missed += [k for k in valid if k not in hits and k not in missed]  # every idea graded exactly once

    attempt = ExplainBackAttempt(student_id=student.id, concept_id=concept.id if concept else None,
                                 lecture_id=lecture_id, mode=mode, transcript=transcript, lang=lang,
                                 result=out.model_dump())
    session.add(attempt)
    concept_key_of = {k: idea_by_key[k]["concept_key"] for k in valid}
    evidence_for_ideas(session, student.id, by_key, [concept_key_of[k] for k in hits],
                       [concept_key_of[k] for k in missed], mode, attempt.id)

    note = target_note(session, student, concept.chapter_id if concept else None, note_id)
    revise_text = {r.idea_key: r.text for r in out.revise}
    revise_items = []
    for k in missed:
        idea = idea_by_key[k]
        target_concept = by_key.get(idea["concept_key"])
        text = revise_text.get(k) or idea.get("revise") or (target_concept.revise if target_concept else {})
        item = add_revise(session, student, concept=target_concept, source=mode, source_id=attempt.id, text=text,
                          note=note, prefer_also_key=concept.key if concept else None)
        revise_items.append({"id": item.id, "note_id": item.note_id, "point_id": item.point_id,
                             "idea_key": k, "text": text})
    session.commit()

    spoken = f"{pick(out.feedback, student.lang)} {pick(out.follow_up_question, student.lang)}"
    tts = await synthesize(spoken, student.lang)

    def idea_view(k: str) -> dict[str, Any]:
        i = idea_by_key[k]
        return {"key": k, "label": i.get("label") or i.get("text"), "text": i.get("text")}

    return {"attempt_id": attempt.id, "created_at": iso(attempt.created_at),
            "hits": [idea_view(k) for k in hits], "misses": [idea_view(k) for k in missed],
            "misconceptions": [m.model_dump() for m in out.misconceptions],
            "feedback": out.feedback, "follow_up_question": out.follow_up_question,
            "feedback_audio_url": tts.url, "tts_provider": tts.provider, "spoken_text": spoken,
            "revise_items": revise_items, "note_id": note.id if note else None, "transcript": transcript}

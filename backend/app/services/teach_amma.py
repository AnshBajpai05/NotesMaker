"""Teach Amma (spec §12): the student teaches today's lesson to a parent; the app grades it, adds
gaps to the notes, and sends the parent a voice summary + a question to ask, in the parent's language."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session

from app.i18n import pick, t
from app.llm.client import call_tool
from app.llm.schemas import TeachAmmaOut
from app.models import Lecture, Note, User
from app.services.common import chapter_concepts, concepts_by_key, iter_points, local_name, parents_of
from app.services.delivery import deliver
from app.services.explain_back import record
from app.tts.service import synthesize


async def run(session: Session, student: User, lecture: Lecture, note: Note, transcript: str,
              lang: str | None) -> dict[str, Any]:
    by_key = concepts_by_key(session, lecture.chapter_id)
    taught = {k for p in iter_points(note.content) for k in p.get("concept_keys", [])}
    concepts = [c for c in chapter_concepts(session, lecture.chapter_id) if not taught or c.key in taught]
    ideas = [{"key": c.key, "concept_key": c.key, "text": c.description, "label": c.name,
              "cues": list(dict.fromkeys((c.cues or []) + (c.aliases or []))), "misconception_patterns": [],
              "revise": c.revise, "follow_up": c.follow_up} for c in concepts]
    for c in concepts:  # carry over misconception checks (e.g. "a + b = c") from the concept's own ideas
        for idea in c.key_ideas or []:
            if idea.get("misconception_patterns"):
                target = next((i for i in ideas if i["key"] == idea.get("concept_key")), None)
                if target is not None:
                    target["misconception_patterns"] += idea["misconception_patterns"]
    parents = parents_of(session, student.id)
    parent = parents[0] if parents else None
    langs = list(dict.fromkeys([student.lang or "en", parent.lang if parent else "en", "en"]))
    payload = {"key_ideas": ideas, "transcript": transcript, "student_lang": student.lang,
               "child_name": local_name(student, parent.lang if parent else "en"),
               "child_names": {lg: local_name(student, lg) for lg in langs}, "parent_lang": parent.lang if parent else "en",
               "parent_relation": parent.relation if parent else None}
    out = await call_tool("teach_amma_summary", payload, TeachAmmaOut, langs)
    result = await record(session, student, None, transcript, lang, out, ideas, by_key, mode="teach_amma",
                          lecture_id=lecture.id, note_id=note.id)
    sent = []
    for p in parents:
        text = f"{pick(out.parent_summary, p.lang)} {pick(out.question_for_child, p.lang)}"
        tts = await synthesize(text, p.lang)
        deliver(session, p, "teach_amma", lang=p.lang, lecture_id=lecture.id, ref_id=result["attempt_id"],
                title={lg: t("title_teach_amma", lg, child=local_name(student, lg)) for lg in (p.lang, "en")},
                text=text, audio_url=tts.url, tts_provider=tts.provider, meta={"child_id": student.id})
        sent.append({"parent_id": p.id, "first_name": p.first_name, "relation": p.relation, "lang": p.lang})
    result |= {"parent_summary": out.parent_summary, "question_for_child": out.question_for_child,
               "parents_notified": sent}
    return result

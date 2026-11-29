from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from app.db import iso, utcnow
from app.i18n import pick
from app.llm.client import call_tool
from app.llm.schemas import ParentQuestionOut
from app.models import ConceptEvidence, Delivery, ExplainBackAttempt, QuizAttempt, User
from app.services.delivery import deliver, delivery_dict


def inbox(session: Session, user: User, limit: int = 60) -> list[dict[str, Any]]:
    rows = session.exec(select(Delivery).where(Delivery.user_id == user.id).order_by(Delivery.created_at.desc()).limit(limit))  # type: ignore[union-attr]
    return [delivery_dict(d) for d in rows]


def set_consent(session: Session, parent: User, granted: bool) -> dict[str, Any]:
    child = session.get(User, parent.child_id) if parent.child_id else None
    if not child:
        return {"consent": False}
    child.consent_at = utcnow() if granted else None
    session.add(child)
    session.commit()
    return {"consent": child.consent_at is not None, "consent_at": iso(child.consent_at)}


def child_summary(session: Session, parent: User) -> dict[str, Any] | None:
    child = session.get(User, parent.child_id) if parent.child_id else None
    if not child:
        return None
    attempts = len(list(session.exec(select(ExplainBackAttempt.id).where(ExplainBackAttempt.student_id == child.id))))
    quizzes = len(list(session.exec(select(QuizAttempt.id).where(QuizAttempt.student_id == child.id))))
    misses = len(list(session.exec(select(ConceptEvidence.id).where(ConceptEvidence.student_id == child.id,
                                                                    ConceptEvidence.outcome == "miss"))))
    return {"id": child.id, "first_name": child.first_name, "last_name": child.last_name, "lang": child.lang,
            "consent": child.consent_at is not None, "consent_at": iso(child.consent_at),
            "explain_backs": attempts, "quizzes": quizzes, "gaps_logged": misses}


async def ask_teacher(session: Session, parent: User, transcript: str) -> dict[str, Any]:
    child = session.get(User, parent.child_id) if parent.child_id else None
    teacher = session.exec(select(User).where(User.role == "teacher", User.section_id == child.section_id)).first() if child else None
    if not teacher:
        return {"sent": False}
    langs = list(dict.fromkeys([teacher.lang, "en"]))
    out = await call_tool("parent_question", {"transcript": transcript, "child_name": child.first_name if child else "",
                                              "parent_lang": parent.lang}, ParentQuestionOut, langs)
    d = deliver(session, teacher, "parent_question", lang=teacher.lang,
                title={"en": f"Question from {child.first_name}'s {parent.relation or 'parent'}",
                       "ta": f"{child.first_name}-இன் {parent.relation or 'பெற்றோர்'} கேள்வி"},
                text=pick(out.translated, teacher.lang), meta={"original": transcript, "parent_id": parent.id,
                                                                "child_id": child.id if child else None,
                                                                "translated": out.translated, "topic": out.topic})
    return {"sent": True, "delivery_id": d.id, "translated": out.translated}

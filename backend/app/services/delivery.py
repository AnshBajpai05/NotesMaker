from __future__ import annotations

from typing import Any

from sqlmodel import Session

from app import sse
from app.db import iso, utcnow
from app.models import Delivery, User


def deliver(session: Session, user: User, kind: str, *, lang: str, title: dict[str, str] | None = None, text: str = "",
            audio_url: str | None = None, tts_provider: str | None = None, lecture_id: str | None = None,
            ref_id: str | None = None, meta: dict[str, Any] | None = None, commit: bool = True) -> Delivery:
    now = utcnow()
    d = Delivery(user_id=user.id, lecture_id=lecture_id, kind=kind, lang=lang, title=title or {}, text=text,
                 audio_url=audio_url, tts_provider=tts_provider, ref_id=ref_id, meta=meta or {},
                 created_at=now, delivered_at=now)
    session.add(d)
    if commit:
        session.commit()
    sse.publish(f"user:{user.id}", "delivery", delivery_dict(d))
    return d


def delivery_dict(d: Delivery) -> dict[str, Any]:
    return {"id": d.id, "kind": d.kind, "lang": d.lang, "title": d.title, "text": d.text, "audio_url": d.audio_url,
            "tts_provider": d.tts_provider, "lecture_id": d.lecture_id, "ref_id": d.ref_id, "meta": d.meta,
            "created_at": iso(d.created_at), "opened_at": iso(d.opened_at), "channel": d.channel}

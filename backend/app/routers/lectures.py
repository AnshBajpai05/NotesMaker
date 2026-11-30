from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from app import sse
from app.auth import current_user, ensure_lecture_access, require_role, teaches_section
from app.db import get_session, iso, utcnow
from app.models import Chapter, Doubt, Lecture, Note, Section, TranscriptSegment, User
from app.services import attendance, catchup, doubts, lectures, notes
from app.services.common import get_or_404, spawn
from app.services.speech import resolve_speech, transcript_meta
from app.voice.types import Purpose

router = APIRouter(prefix="/api", tags=["lectures"])


class StartLecture(BaseModel):
    section_id: str
    chapter_id: str | None = None
    subject: str = "maths"
    slot_id: str | None = None  # timetable period
    duration_min: float | None = None  # or an extra session of N minutes
    auto_publish: bool | None = None


class Extend(BaseModel):
    minutes: float = 5


class EndLecture(BaseModel):
    expected_segments: int | None = None


def lecture_dict(session: Session, lec: Lecture, *, with_segments: bool = True) -> dict:
    chapter = session.get(Chapter, lec.chapter_id) if lec.chapter_id else None
    section = session.get(Section, lec.section_id)
    note = notes.latest_note(session, lec.id)
    out = {"id": lec.id, "status": lec.status, "section_id": lec.section_id, "teacher_id": lec.teacher_id,
           "section": {"id": section.id, "name": section.name, "lecture_langs": section.lecture_langs} if section else None,
           "subject": lec.subject, "chapter": {"id": chapter.id, "title": chapter.title} if chapter else None,
           "started_at": iso(lec.started_at), "ended_at": iso(lec.ended_at), "published_at": iso(lec.published_at),
           "outline": lec.outline, "error": lec.error, "expected_segments": lec.expected_segments,
           "note": {"id": note.id, "status": note.status, "version": note.version} if note else None,
           "catchup_done_at": iso(lec.catchup_done_at), "scheduled_end_at": iso(lec.scheduled_end_at),
           "auto_publish": lec.auto_publish, "slot_id": lec.slot_id, "date": lec.date}
    if with_segments:
        segs = session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lec.id)
                            .order_by(TranscriptSegment.seq))
        out["segments"] = [lectures.segment_dict(s) for s in segs]
    return out


@router.post("/lectures")
async def start(body: StartLecture, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "teacher")
    if not teaches_section(session, user, body.section_id):
        raise HTTPException(403, "Not your section")
    lec = lectures.start_lecture(session, user, body.section_id, body.chapter_id, body.subject, slot_id=body.slot_id,
                                 duration_min=body.duration_min, auto_publish=body.auto_publish)
    return {"id": lec.id, "started_at": iso(lec.started_at), "scheduled_end_at": iso(lec.scheduled_end_at)}


@router.post("/lectures/{lecture_id}/extend")
async def extend(lecture_id: str, body: Extend, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    lec = lectures.extend_lecture(session, lec, body.minutes)
    return {"scheduled_end_at": iso(lec.scheduled_end_at)}


@router.get("/teacher/lectures")
async def teacher_lectures(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    require_role(user, "teacher")
    rows = session.exec(select(Lecture).where(Lecture.teacher_id == user.id).order_by(Lecture.started_at.desc()).limit(20))  # type: ignore[union-attr]
    return [lecture_dict(session, lec, with_segments=False) for lec in rows]


@router.get("/teacher/doubts")
async def teacher_doubts(user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    """Doubts students asked at home on the notes, grouped per lecture (anonymous: no names)."""
    require_role(user, "teacher")
    lecture_ids = {d.lecture_id for d in session.exec(select(Doubt).where(Doubt.flagged == False))}  # noqa: E712
    out = []
    for lec in session.exec(select(Lecture).where(Lecture.teacher_id == user.id).order_by(Lecture.started_at.desc()).limit(30)):  # type: ignore[union-attr]
        if lec.id not in lecture_ids:
            continue
        note = session.exec(select(Note).where(Note.lecture_id == lec.id)).first()
        section = session.get(Section, lec.section_id)
        view = doubts.confusion(session, lec)
        out.append({"lecture_id": lec.id, "note_id": note.id if note else None, "section": section.name if section else "",
                    "subject": lec.subject, "title": (note.content or {}).get("title") if note else None,
                    "started_at": iso(lec.started_at), "total": view["total"], "clusters": view["clusters"],
                    "recent": view["recent"]})
    return out


@router.get("/lectures/{lecture_id}")
async def get_lecture(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec)
    data = lecture_dict(session, lec, with_segments=user.role in ("teacher", "principal"))
    if user.role not in ("teacher", "principal"):
        data["note"] = data["note"] if data["note"] and data["note"]["status"] == "published" else None
    return data


@router.post("/lectures/{lecture_id}/segments", status_code=202)
async def upload_segment(lecture_id: str, seq: int = Form(...), offset_ms: int = Form(...), duration_ms: int = Form(...),
                         audio: UploadFile = File(...), x_mock_fixture: str | None = Header(None),
                         user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    seg = await lectures.add_segment(session, lec, seq, offset_ms, duration_ms, await audio.read(), x_mock_fixture)
    return {"id": seg.id, "seq": seg.seq, "status": seg.status}


@router.post("/lectures/{lecture_id}/segments/{seq}/retry")
async def retry_segment(lecture_id: str, seq: int, user: User = Depends(current_user),
                        session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    seg = await lectures.retry_segment(session, lec, seq)
    return {"seq": seg.seq, "status": seg.status}


@router.get("/lectures/{lecture_id}/segments/{seq}/audio")
async def segment_audio(lecture_id: str, seq: int, user: User = Depends(current_user),
                        session: Session = Depends(get_session)) -> FileResponse:
    """Replay a lecture moment. Only exists while AUDIO_RETENTION_HOURS > 0; students only after publish."""
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec)
    if user.role in ("student", "parent") and lec.status != "published":
        raise HTTPException(404, "Not available")
    seg = session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture_id,
                                                       TranscriptSegment.seq == seq)).first()
    if seg and seg.replay_path and Path(seg.replay_path).exists():
        return FileResponse(seg.replay_path, media_type="audio/ogg")
    if not seg or not seg.audio_path or not Path(seg.audio_path).exists():
        raise HTTPException(404, "Audio was deleted after transcription (privacy setting)")
    return FileResponse(seg.audio_path, media_type="audio/wav")


@router.get("/lectures/{lecture_id}/moment")
async def lecture_moment(lecture_id: str, ms: int = 0, user: User = Depends(current_user),
                         session: Session = Depends(get_session)) -> dict:
    """"Play this part": which recorded segment covers this moment, and where in it to start."""
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec)
    if user.role in ("student", "parent") and lec.status != "published":
        raise HTTPException(404, "Not available")
    segs = list(session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture_id)
                             .order_by(TranscriptSegment.seq)))
    playable = [s for s in segs if (s.replay_path and Path(s.replay_path).exists())
                or (s.audio_path and Path(s.audio_path).exists())]
    if not playable:
        return {"available": False}
    seg = next((s for s in playable if s.offset_ms <= ms < s.offset_ms + s.duration_ms), None)
    seg = seg or min(playable, key=lambda s: abs(s.offset_ms - ms))
    return {"available": True, "url": f"/api/lectures/{lecture_id}/segments/{seg.seq}/audio",
            "start_s": max(0, (ms - seg.offset_ms) / 1000), "seq": seg.seq,
            "next": [f"/api/lectures/{lecture_id}/segments/{s.seq}/audio" for s in playable if s.seq > seg.seq][:3]}


@router.post("/lectures/{lecture_id}/end")
async def end(lecture_id: str, body: EndLecture, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    lec = lectures.end_lecture(session, lec, body.expected_segments)
    return {"status": lec.status, "ended_at": iso(lec.ended_at)}


@router.get("/lectures/{lecture_id}/stream")
async def lecture_stream(lecture_id: str, request: Request, user: User = Depends(current_user),
                         session: Session = Depends(get_session)) -> StreamingResponse:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec)
    session.close()
    return StreamingResponse(sse.stream([lectures.lecture_channel(lecture_id)]), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/lectures/{lecture_id}/draft")
async def draft(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    note = notes.latest_note(session, lecture_id)
    if not note:
        raise HTTPException(404, "No draft yet")
    return notes.note_view(session, note, user)


@router.post("/lectures/{lecture_id}/draft/rebuild")
async def rebuild_draft(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    if lec.status == "published":
        raise HTTPException(409, "Already published")
    spawn(lectures.finalize(lec.id), name=f"rebuild-{lec.id}")
    return {"ok": True}


@router.post("/lectures/{lecture_id}/draft/edit")
async def edit_draft(lecture_id: str, utterance_id: str | None = Form(None), audio: UploadFile | None = File(None),
                     text: str | None = Form(None), point_id: str | None = Form(None),
                     x_mock_fixture: str | None = Header(None),
                     user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    note = notes.latest_note(session, lecture_id)
    ref = f"note:{note.id}:{point_id}" if note and point_id else f"lecture:{lecture_id}"
    heard = await resolve_speech(session, user, Purpose.VOICE_EDIT, utterance_id=utterance_id, audio=audio,
                                 context_ref=ref, mock_fixture=x_mock_fixture, text_override=text)
    result = await notes.apply_voice_edit(session, lec, heard.text, point_id)
    return {"heard": heard.text, **result, "note": notes.note_view(session, notes.latest_note(session, lecture_id), user)}


@router.post("/lectures/{lecture_id}/publish")
async def publish(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    if lec.status == "published":
        note = notes.latest_note(session, lecture_id)
        return {"note_id": note.id if note else None, "already": True}
    note = notes.publish(session, lec)
    return {"note_id": note.id, "published_at": iso(note.published_at)}


@router.get("/lectures/{lecture_id}/catchup")
async def catchup_status(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    return catchup.status(session, lec)


@router.get("/lectures/{lecture_id}/confusion")
async def confusion(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    return doubts.confusion(session, lec)


@router.post("/lectures/{lecture_id}/cluster")
async def cluster_now(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    await doubts.cluster(lecture_id)
    return doubts.confusion(session, lec)


# ---- attendance -----------------------------------------------------------------------------
@router.post("/attendance/voice")
async def attendance_voice(lecture_id: str = Form(...), utterance_id: str | None = Form(None),
                           audio: UploadFile | None = File(None), text: str | None = Form(None),
                           x_mock_fixture: str | None = Header(None),
                           user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    heard = await resolve_speech(session, user, Purpose.ATTENDANCE, utterance_id=utterance_id, audio=audio,
                                 context_ref=f"lecture:{lecture_id}", mock_fixture=x_mock_fixture, text_override=text)
    parsed = await attendance.parse(session, lec, heard.text)
    return {"heard": heard.text, "utterance_id": heard.utterance_id, "meta": transcript_meta(heard.transcript), **parsed}


class ConfirmAttendance(BaseModel):
    lecture_id: str
    absent_ids: list[str]
    source: str = "voice"


@router.post("/attendance/confirm")
async def attendance_confirm(body: ConfirmAttendance, user: User = Depends(current_user),
                             session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, body.lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    return attendance.confirm(session, lec, body.absent_ids, body.source if body.source in ("voice", "tap") else "tap")


@router.get("/lectures/{lecture_id}/attendance")
async def attendance_register(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    return attendance.register(session, lec)


# ---- doubts (Didn't Get It) -----------------------------------------------------------------------
@router.post("/doubts")
async def post_doubt(lecture_id: str = Form(...), client_ts: str | None = Form(None), offset_ms: int | None = Form(None),
                     utterance_id: str | None = Form(None), audio: UploadFile | None = File(None),
                     text: str | None = Form(None), x_mock_fixture: str | None = Header(None),
                     user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    require_role(user, "student")
    lec = get_or_404(session, Lecture, lecture_id)
    ensure_lecture_access(session, user, lec)
    if lec.status not in ("recording", "processing"):
        raise HTTPException(409, "This class has ended")
    heard = await resolve_speech(session, user, Purpose.DOUBT, utterance_id=utterance_id, audio=audio,
                                 context_ref=f"lecture:{lecture_id}", mock_fixture=x_mock_fixture, text_override=text)
    from app.config import get_settings

    if offset_ms is None or not get_settings().demo_mode:
        # client_ts is the moment the button was PRESSED (skew-corrected via /api/time), not upload time.
        offset_ms = _offset_from_client_ts(lec, client_ts)
    d = doubts.create(session, lec, user, heard.text, heard.lang, offset_ms)
    return {"id": d.id, "offset_ms": d.offset_ms, "heard": heard.text, "meta": transcript_meta(heard.transcript)}


def _offset_from_client_ts(lec: Lecture, client_ts: str | None) -> int:
    from datetime import datetime

    from app.db import aware

    ts = None
    if client_ts:
        try:
            ts = aware(datetime.fromisoformat(client_ts.replace("Z", "+00:00")))
        except ValueError:
            ts = None
    ts = ts or utcnow()
    return max(0, int((ts - aware(lec.started_at)).total_seconds() * 1000))


@router.get("/lectures/{lecture_id}/my-doubts")
async def my_doubts(lecture_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> list[dict]:
    rows = session.exec(select(Doubt).where(Doubt.lecture_id == lecture_id, Doubt.student_id == user.id))
    return [{"id": d.id, "offset_ms": d.offset_ms, "text": d.text} for d in rows]


@router.get("/notes/{note_id}/teacher")
async def note_for_teacher(note_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)) -> dict:
    note = get_or_404(session, Note, note_id)
    lec = get_or_404(session, Lecture, note.lecture_id)
    ensure_lecture_access(session, user, lec, write=True)
    return notes.note_view(session, note, user)

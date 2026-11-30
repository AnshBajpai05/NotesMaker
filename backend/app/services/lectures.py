"""Lecture capture pipeline (plan §3.5): segments -> transcripts -> (rolling outline) -> draft notes."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException
from sqlmodel import Session, select

from app import sse
from app.config import get_settings, redact
from app.db import aware, iso, new_session, utcnow
from app.llm.client import call_tool
from app.llm.schemas import OutlineOut
from app.models import Chapter, Lecture, Section, TranscriptSegment, User
from app.services.common import chapter_concepts, concept_payload, spawn
from app.services.voice_context import load_materials
from app.voice import router as voice_router
from app.voice.types import Purpose, SttError, TranscribeExtra

log = logging.getLogger("notesmate.lectures")
OUTLINE_EVERY = 3


def lecture_channel(lecture_id: str) -> str:
    return f"lecture:{lecture_id}"


def segment_dict(s: TranscriptSegment) -> dict:
    return {"id": s.id, "seq": s.seq, "offset_ms": s.offset_ms, "duration_ms": s.duration_ms, "text": s.text,
            "status": s.status, "provider": s.provider, "provider_latency_ms": s.provider_latency_ms,
            "roundtrip_ms": s.roundtrip_ms, "detected_language": s.detected_language, "error": s.error,
            "has_audio": bool((s.audio_path and Path(s.audio_path).exists()) or (s.replay_path and Path(s.replay_path).exists()))}


def start_lecture(session: Session, teacher: User, section_id: str, chapter_id: str | None, subject: str,
                  *, slot_id: str | None = None, end_at: datetime | None = None, duration_min: float | None = None,
                  auto_publish: bool | None = None) -> Lecture:
    from app.models import TimetableSlot
    from app.school import today_str

    section = session.get(Section, section_id)
    if not section:
        raise HTTPException(404, "Section not found")
    if chapter_id and not session.get(Chapter, chapter_id):
        raise HTTPException(404, "Chapter not found")
    slot = session.get(TimetableSlot, slot_id) if slot_id else None
    if slot:
        subject = slot.subject
    if end_at is None and duration_min:
        end_at = utcnow() + timedelta(minutes=float(duration_min))
    if end_at is None and slot:
        from app.services.timetable import slot_window_today

        end_at = slot_window_today(session, slot)[1]
        if end_at <= utcnow():  # teaching a past period now: give it a full period length
            end_at = utcnow() + timedelta(minutes=40)
    if chapter_id is None:
        chapter_id = current_chapter_id(session, section_id, subject)
    # one live lecture per section at a time
    for old in session.exec(select(Lecture).where(Lecture.section_id == section_id, Lecture.status == "recording")):
        old.status = "processing" if old.ended_at else "draft"
        old.ended_at = old.ended_at or utcnow()
        session.add(old)
    lecture = Lecture(section_id=section_id, teacher_id=teacher.id, chapter_id=chapter_id, subject=subject,
                      slot_id=slot.id if slot else None, scheduled_end_at=end_at, date=today_str(),
                      auto_publish=teacher.auto_publish if auto_publish is None else auto_publish)
    session.add(lecture)
    session.commit()
    sse.publish(f"section:{section_id}", "lecture_started", {"lecture_id": lecture.id, "subject": subject})
    return lecture


def current_chapter_id(session: Session, section_id: str, subject: str) -> str | None:
    """The chapter this section is on for a subject: the latest lecture's, else the first chapter."""
    last = session.exec(select(Lecture).where(Lecture.section_id == section_id, Lecture.subject == subject,
                                              Lecture.chapter_id != None)  # noqa: E711
                        .order_by(Lecture.started_at.desc())).first()  # type: ignore[union-attr]
    if last:
        return last.chapter_id
    ch = session.exec(select(Chapter).where(Chapter.subject == subject).order_by(Chapter.number)).first()
    return ch.id if ch else None


def extend_lecture(session: Session, lecture: Lecture, minutes: float) -> Lecture:
    base = aware(lecture.scheduled_end_at) if lecture.scheduled_end_at else utcnow()
    lecture.scheduled_end_at = max(base, utcnow()) + timedelta(minutes=minutes)
    session.add(lecture)
    session.commit()
    sse.publish(lecture_channel(lecture.id), "rescheduled", {"scheduled_end_at": iso(lecture.scheduled_end_at)})
    return lecture


BELL_GRACE_S = 20  # the teacher's device normally ends the class itself; the server bell is the backstop


async def bell_loop() -> None:
    """Server-side bell: end any class whose period is over (laptop closed, network gone...)."""
    while True:
        try:
            with new_session() as session:
                due = [lec for lec in session.exec(select(Lecture).where(Lecture.status == "recording",
                                                                           Lecture.scheduled_end_at != None))  # noqa: E711
                       if (utcnow() - aware(lec.scheduled_end_at)).total_seconds() > BELL_GRACE_S]
                for lec in due:
                    log.info("server bell: ending lecture %s at its scheduled time", lec.id)
                    end_lecture(session, lec, None)
        except Exception:  # noqa: BLE001
            log.exception("bell loop failed")
        await asyncio.sleep(5)


async def add_segment(session: Session, lecture: Lecture, seq: int, offset_ms: int, duration_ms: int,
                      wav_bytes: bytes, mock_fixture: str | None = None) -> TranscriptSegment:
    existing = session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture.id,
                                                            TranscriptSegment.seq == seq)).first()
    if existing:  # offline queue retry: idempotent
        return existing
    if lecture.status not in ("recording", "processing"):
        raise HTTPException(409, f"Lecture is {lecture.status}; it no longer accepts audio")
    seg_dir = get_settings().audio_path / "lectures" / lecture.id
    seg_dir.mkdir(parents=True, exist_ok=True)
    path = seg_dir / f"{seq:04d}.wav"
    wav = await voice_router.audio.ensure_wav16k_mono(wav_bytes)
    path.write_bytes(wav)
    seg = TranscriptSegment(lecture_id=lecture.id, seq=seq, offset_ms=offset_ms, duration_ms=duration_ms,
                            audio_path=str(path))
    session.add(seg)
    session.commit()
    sse.publish(lecture_channel(lecture.id), "segment_queued", {"seq": seq, "offset_ms": offset_ms})
    spawn(transcribe_segment(seg.id, mock_fixture), name=f"stt-{lecture.id}-{seq}")
    return seg


async def transcribe_segment(segment_id: str, mock_fixture: str | None = None) -> None:
    with new_session() as session:
        seg = session.get(TranscriptSegment, segment_id)
        if not seg or not seg.audio_path:
            return
        lecture = session.get(Lecture, seg.lecture_id)
        teacher = session.get(User, lecture.teacher_id) if lecture else None
        if not lecture or not teacher:
            return
        materials = load_materials(session, Purpose.LECTURE_SEGMENT, teacher, f"lecture:{lecture.id}")
        prev = session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture.id,
                                                            TranscriptSegment.seq == seg.seq - 1,
                                                            TranscriptSegment.status == "done")).first()
        materials.prev_text = prev.text if prev else None
        wav = Path(seg.audio_path).read_bytes()
        try:
            tr = await voice_router.transcribe(wav, Purpose.LECTURE_SEGMENT, teacher,
                                               TranscribeExtra(materials=materials, mock_fixture=mock_fixture, seq=seg.seq))
        except SttError as e:
            seg.status, seg.error = "failed", redact(str(e))[:500]
            session.add(seg)
            session.commit()
            sse.publish(lecture_channel(lecture.id), "segment_failed", {"seq": seg.seq, "error": e.user_message})
            return
        seg.text, seg.detected_language, seg.provider = tr.text, tr.detected_language, tr.provider
        seg.provider_request_id, seg.provider_latency_ms, seg.roundtrip_ms = tr.provider_request_id, tr.provider_latency_ms, tr.roundtrip_ms
        seg.status, seg.error = "done", None
        if get_settings().lecture_audio_retention_days > 0 and not seg.replay_path:
            from app.voice.audio import compress_for_replay

            m4a = str(Path(seg.audio_path).with_suffix(".m4a"))
            try:
                if await asyncio.to_thread(compress_for_replay, seg.audio_path, m4a):
                    seg.replay_path = m4a
            except Exception:  # noqa: BLE001 - replay is a nice-to-have; never fail the transcript
                log.warning("could not keep replay audio for segment %s", seg.id)
        if get_settings().audio_retention_hours <= 0:
            Path(seg.audio_path).unlink(missing_ok=True)
            seg.audio_path = None
        session.add(seg)
        session.commit()
        sse.publish(lecture_channel(lecture.id), "segment_done", segment_dict(seg))
        n_done = len(list(session.exec(select(TranscriptSegment.id).where(
            TranscriptSegment.lecture_id == lecture.id, TranscriptSegment.status == "done"))))
        if lecture.status == "recording" and n_done % OUTLINE_EVERY == 0:
            spawn(rolling_outline(lecture.id), name=f"outline-{lecture.id}")


async def retry_segment(session: Session, lecture: Lecture, seq: int) -> TranscriptSegment:
    seg = session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture.id,
                                                       TranscriptSegment.seq == seq)).first()
    if not seg:
        raise HTTPException(404, "Segment not found")
    if seg.status != "failed" or not seg.audio_path or not Path(seg.audio_path).exists():
        raise HTTPException(409, "Only failed segments with audio can be retried")
    seg.status = "queued"
    session.add(seg)
    session.commit()
    spawn(transcribe_segment(seg.id), name=f"stt-retry-{seq}")
    return seg


def transcript_lines(segs: list[TranscriptSegment]) -> str:
    return "\n".join(f"[S{s.seq + 1:02d} {_mmss(s.offset_ms)}–{_mmss(s.offset_ms + s.duration_ms)}] {s.text}"
                     for s in segs if s.text)


def _mmss(ms: int) -> str:
    return f"{ms // 60000:02d}:{(ms // 1000) % 60:02d}"


async def rolling_outline(lecture_id: str) -> None:
    with new_session() as session:
        lecture = session.get(Lecture, lecture_id)
        if not lecture:
            return
        segs = list(session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture_id,
                                                                 TranscriptSegment.status == "done")
                                 .order_by(TranscriptSegment.seq)))
        section = session.get(Section, lecture.section_id)
        langs = list(dict.fromkeys((section.lecture_langs if section else None) or ["en"]))
        concepts = chapter_concepts(session, lecture.chapter_id)
        out = await call_tool("rolling_outline", {"concepts": [concept_payload(c) for c in concepts],
                                                  "transcript": transcript_lines(segs)}, OutlineOut, langs)
        lecture.outline = [h for h in out.headings]
        session.add(lecture)
        session.commit()
        sse.publish(lecture_channel(lecture_id), "outline", {"headings": lecture.outline})


def end_lecture(session: Session, lecture: Lecture, expected_segments: int | None) -> Lecture:
    if lecture.status != "recording":
        return lecture
    lecture.ended_at = utcnow()
    lecture.status = "processing"
    lecture.expected_segments = expected_segments
    session.add(lecture)
    session.commit()
    sse.publish(lecture_channel(lecture.id), "lecture_ended", {"expected_segments": expected_segments})
    sse.publish(f"section:{lecture.section_id}", "lecture_ended", {"lecture_id": lecture.id})
    spawn(finalize(lecture.id), name=f"finalize-{lecture.id}")
    return lecture


async def wait_for_segments(lecture_id: str, expected: int | None, timeout_s: float) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_s
    while loop.time() < deadline:
        with new_session() as session:
            segs = list(session.exec(select(TranscriptSegment).where(TranscriptSegment.lecture_id == lecture_id)))
        settled = [s for s in segs if s.status in ("done", "failed")]
        if (expected is None or len(segs) >= expected) and len(settled) == len(segs):
            return
        await asyncio.sleep(0.4)


async def finalize(lecture_id: str) -> None:
    from app.services import doubts, notes

    with new_session() as session:
        lecture = session.get(Lecture, lecture_id)
        expected = lecture.expected_segments if lecture else None
    await wait_for_segments(lecture_id, expected, get_settings().end_wait_timeout_s)
    await doubts.cluster(lecture_id)
    try:
        note = await notes.build_draft(lecture_id)
    except Exception as e:
        log.exception("notes structuring failed for %s", lecture_id)
        with new_session() as session:
            lecture = session.get(Lecture, lecture_id)
            if lecture:
                lecture.error = redact(f"Notes failed: {e!r}")[:500]
                lecture.status = "draft"
                session.add(lecture)
                session.commit()
        sse.publish(lecture_channel(lecture_id), "draft_failed", {"error": "Couldn't build notes. Tap to retry."})
        return
    sse.publish(lecture_channel(lecture_id), "draft_ready", {"note_id": note.id})
    with new_session() as session:
        lecture = session.get(Lecture, lecture_id)
        if lecture and lecture.auto_publish and lecture.status == "draft":
            # NotesMaker: the period is over, so the notes go straight to every student's portal
            notes.publish(session, lecture)
            log.info("auto-published notes for %s", lecture_id)

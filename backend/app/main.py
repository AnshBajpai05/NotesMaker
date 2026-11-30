from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from app.config import get_settings
from app.db import get_engine, init_db, new_session
from app.models import TranscriptSegment, User
from app.routers import auth, core, demo, lectures, people, quiz, school, students, voice
from app.voice.base import close_http

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("notesmate")


async def _retention_loop() -> None:
    """Enforce AUDIO_RETENTION_HOURS for raw lecture audio (TTS output isn't personal and is kept)."""
    while True:
        try:
            hours = get_settings().audio_retention_hours
            if hours > 0:
                cutoff = time.time() - hours * 3600
                with new_session() as session:
                    for seg in session.exec(select(TranscriptSegment).where(TranscriptSegment.audio_path != None)):  # noqa: E711
                        p = Path(seg.audio_path or "")
                        if seg.status == "done" and (not p.exists() or p.stat().st_mtime < cutoff):
                            p.unlink(missing_ok=True)
                            seg.audio_path = None
                            session.add(seg)
                    session.commit()
            days = get_settings().lecture_audio_retention_days
            cutoff = time.time() - days * 86400
            with new_session() as session:
                for seg in session.exec(select(TranscriptSegment).where(TranscriptSegment.replay_path != None)):  # noqa: E711
                    p = Path(seg.replay_path or "")
                    if not p.exists() or p.stat().st_mtime < cutoff:
                        p.unlink(missing_ok=True)
                        seg.replay_path = None
                        session.add(seg)
                session.commit()
        except Exception:  # noqa: BLE001
            log.exception("retention sweep failed")
        await asyncio.sleep(600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    s = get_settings()
    if s.demo_mode:
        with Session(get_engine()) as session:
            empty = session.exec(select(User)).first() is None
        if empty:
            from app import seed

            log.info("empty database in DEMO_MODE: seeding demo data")
            seed.reset(full=True)
    from app.llm.client import active_provider
    from app.tts.service import _chain
    from app.voice.router import active_chain_summary

    log.info("STT chains %s | LLM %s | TTS %s", active_chain_summary(), active_provider(), _chain())
    from app.services.lectures import bell_loop

    tasks = [asyncio.create_task(_retention_loop()), asyncio.create_task(bell_loop())]
    yield
    for task in tasks:
        task.cancel()
    await close_http()


app = FastAPI(title="NotesMate", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[get_settings().frontend_origin, "http://localhost:4173",
                                                  "http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, core.router, voice.router, lectures.router, students.router, quiz.router, people.router,
          school.router, demo.router):
    app.include_router(r)

_media = get_settings().audio_path / "tts"
_media.mkdir(parents=True, exist_ok=True)
app.mount("/media/tts", StaticFiles(directory=_media), name="tts")


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


# ---- serve the built frontend (single-container deploy) ---------------------------------------------
_dist = get_settings().resolve_path(get_settings().frontend_dist)
if (_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith(("api/", "media/")):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (_dist / full_path).resolve()
        if full_path and candidate.is_file() and _dist in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")

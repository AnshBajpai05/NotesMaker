from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="notesmate-test-"))
os.environ.update({
    "DATABASE_URL": f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    "AUDIO_DIR": str(_TMP / "audio"),
    "LLM_PROVIDER": "mock",
    "STT_PROVIDER_CHAIN_DEFAULT": "mock",
    "TTS_PROVIDER": "mock",
    "MOCK_LATENCY_MIN_MS": "0",
    "MOCK_LATENCY_MAX_MS": "0",
    "END_WAIT_TIMEOUT_S": "5",
    "DEMO_MODE": "true",
    "AUDIO_RETENTION_HOURS": "0",
    "WISPR_API_KEY": "",
    "SARVAM_API_KEY": "",
    "GROQ_API_KEY": "",
    "ANTHROPIC_API_KEY": "",
    "GEMINI_API_KEY": "",
})

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.config import reset_settings_cache  # noqa: E402
from app.db import reset_engine  # noqa: E402

reset_settings_cache()
reset_engine()


@pytest.fixture
def seeded():
    from app import seed

    return seed.reset(full=True)


@pytest.fixture
async def client(seeded):
    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def persona_id(name: str) -> str:
    from sqlmodel import select

    from app.db import new_session
    from app.models import User

    with new_session() as s:
        return s.exec(select(User).where(User.persona == name)).one().id


def as_(name: str) -> dict[str, str]:
    return {"X-Demo-User": persona_id(name)}


def pytest_sessionfinish(session, exitstatus):
    reset_engine()
    shutil.rmtree(_TMP, ignore_errors=True)

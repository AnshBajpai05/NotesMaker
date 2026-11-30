"""Settings. Everything is optional: with no keys at all the app runs fully on mock providers."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
FIXTURES_DIR = BACKEND_DIR / "fixtures"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # --- Speech-to-text ---------------------------------------------------------------
    wispr_api_key: str = ""
    wispr_base_url: str = "https://platform-api.wisprflow.ai/api/v1/dash"
    sarvam_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_stt_model: str = "whisper-large-v3"
    # "auto" = every configured real provider in order wispr, sarvam, groq; else mock.
    stt_provider_chain_default: str = "auto"
    stt_provider_chain_ta: str = ""
    stt_provider_chain_hi: str = ""
    stt_provider_chain_en: str = ""
    stt_provider_chain_te: str = ""
    stt_provider_chain_kn: str = ""
    stt_provider_chain_ml: str = ""
    stt_max_concurrency: int = 4
    stt_timeout_s: float = 30.0

    # --- LLM ----------------------------------------------------------------------------
    # auto | anthropic | gemini | groq | openai_compat | mock
    llm_provider: str = "auto"
    llm_fallback_to_mock: bool = True
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    gemini_api_key: str = ""
    # comma-separated: tried in order on 404 / 429 / 5xx / timeout
    gemini_model: str = "gemini-3.5-flash-lite,gemini-3-flash-preview,gemini-flash-lite-latest"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    groq_llm_model: str = "openai/gpt-oss-120b"
    openai_compat_base_url: str = ""
    openai_compat_api_key: str = ""
    openai_compat_model: str = ""
    llm_timeout_s: float = 75.0

    # --- TTS ----------------------------------------------------------------------------
    # auto (= edge, falls back to mock) | edge | sarvam | mock
    tts_provider: str = "auto"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "kavitha"

    # --- Storage / runtime --------------------------------------------------------------
    database_url: str = "sqlite:///./data/notesmate.db"
    audio_dir: str = "./data/audio"
    audio_retention_hours: float = 0  # raw audio (lecture WAVs + every student/parent voice)
    # The teacher's lecture is kept as compressed AAC for "Play this part" and doubts on the recording.
    lecture_audio_retention_days: float = 30
    demo_mode: bool = True
    # Temporary, for judges: one-tap / keyword login on the login page ("rahul", "lakshmi"...) without OTP.
    # Only works while DEMO_MODE is also on. Set DEMO_QUICK_LOGIN=false to switch it off; OTP is unchanged.
    demo_quick_login: bool = True
    frontend_origin: str = "http://localhost:5173"
    frontend_dist: str = "../frontend/dist"
    mock_latency_min_ms: int = 300
    mock_latency_max_ms: int = 600
    # Wait this long after End for outstanding segments before structuring notes anyway.
    end_wait_timeout_s: float = 60.0
    doubt_cluster_interval_s: float = 60.0

    # ------------------------------------------------------------------------------------
    def resolve_path(self, p: str) -> Path:
        path = Path(p)
        return path if path.is_absolute() else (BACKEND_DIR / path).resolve()

    @property
    def audio_path(self) -> Path:
        path = self.resolve_path(self.audio_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def db_url(self) -> str:
        url = self.database_url
        if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
            rel = url.removeprefix("sqlite:///")
            if rel and not rel.startswith(":") and not Path(rel).is_absolute():
                path = (BACKEND_DIR / rel).resolve()
                path.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{path.as_posix()}"
        return url

    @model_validator(mode="after")
    def _strip_keys(self) -> Settings:
        # Keys pasted into a hosting dashboard often carry a trailing newline, which breaks the Authorization header.
        for name in type(self).model_fields:
            if name.endswith("_api_key"):
                setattr(self, name, (getattr(self, name) or "").strip())
        return self

    def stt_chain_override(self, lang: str | None) -> str:
        if not lang:
            return ""
        value = getattr(self, f"stt_provider_chain_{lang}", "") or os.environ.get(
            f"STT_PROVIDER_CHAIN_{lang.upper()}", ""
        )
        return value.strip()


_SECRET_RE = re.compile(r"(Bearer\s+)\S+|\b(?:gsk_|AIza|sk-ant-|sk-|sk_)[A-Za-z0-9_.\-]{8,}|\bAQ\.[A-Za-z0-9_.\-]{8,}")


def redact(text: str | None) -> str | None:
    """Remove API keys from text that gets stored or shown (provider errors can echo the Authorization header)."""
    if not text:
        return text
    s = get_settings()
    for name in type(s).model_fields:
        value = getattr(s, name) if name.endswith("_api_key") else ""
        if value and len(value) >= 8:
            text = text.replace(value, "***")
    return _SECRET_RE.sub(lambda m: (m.group(1) or "") + "***", text)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()

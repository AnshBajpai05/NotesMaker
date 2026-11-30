"""API keys never break requests (pasted newlines) and never appear in stored or shown errors."""

from app.config import get_settings, redact, reset_settings_cache


def test_keys_are_stripped_and_redacted(monkeypatch):
    fake = "gsk_" + "A1b2C3d4" * 6
    monkeypatch.setenv("GROQ_API_KEY", fake + "\n")
    monkeypatch.setenv("GEMINI_API_KEY", "  AQ.Ab12Cd34Ef56Gh78Ij90  \r\n")
    reset_settings_cache()
    try:
        s = get_settings()
        assert s.groq_api_key == fake
        assert s.gemini_api_key == "AQ.Ab12Cd34Ef56Gh78Ij90"
        err = f"groq/openai/gpt-oss-120b: Illegal header value b'Bearer {fake}\n'"
        out = redact(err)
        assert fake not in out and "Bearer ***" in out
        assert "Ab12Cd34" not in redact("key=AQ.Ab12Cd34Ef56Gh78Ij90 failed")
        assert redact("sk-ant-api03-abcdefghijklmnop rejected") == "*** rejected"
        assert redact(None) is None and redact("plain error") == "plain error"
    finally:
        monkeypatch.undo()
        reset_settings_cache()

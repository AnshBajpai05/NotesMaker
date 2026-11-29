# CLAUDE.md: NotesMate

Voice-first learning platform for schools. Product spec: `docs/SPEC.md`. **Build plan: `IMPLEMENTATION_PLAN.md`. Follow it phase by phase.** Log every core decision/deviation in `DECISIONS.md`.

## How to work
- Do one phase at a time. When a phase's acceptance checks pass, tick it in the plan's Progress list and stop for review.
- If the plan and reality disagree (an API behaves differently, a library is missing), stop, explain it, propose the change, and update the plan once the change is agreed.
- Prefer a thin working slice over a wide half-built one.

## Hard rules
- **All speech-to-text goes through `backend/app/voice/router.py::transcribe()`.** Nothing else calls Wispr Flow, Sarvam or any STT.
- **The Wispr org API key (`WISPR_API_KEY`) never goes to the frontend.** Browser → our backend → Wispr. (Phase 9 may mint short-lived client tokens. Still never the org key.)
- The Wispr request `language` and `context` are built only in `backend/app/voice/context.py`, following the per-purpose table in plan §3.4.
- Audio sent to Wispr: base64 WAV, 16 kHz, mono, PCM16, ≤ 5 min 30 s per REST request.
- The mock STT/LLM/TTS providers must keep working. `STT_PROVIDER_CHAIN_DEFAULT=mock TTS_PROVIDER=mock` runs the whole demo offline.
- LLM calls use forced tool use + Pydantic validation (`backend/app/llm/client.py::call_tool`), whichever provider is active (Gemini/Groq free tier, Claude, or the offline mock; see DECISIONS.md D3). No free-text parsing.
- Free tier only: the app must start with zero keys (all `auto` settings fall back to mocks).
- Students and parents only ever see `published` notes. Enforce this in queries.
- Delete raw audio after transcription unless `AUDIO_RETENTION_HOURS > 0`.
- Never put secrets in code or commits. Use `backend/.env` (gitignored) and keep `.env.example` current.

## Commands
```
# backend (if `uv` isn't on PATH: pip install uv, then `python -m uv ...`)
cd backend && uv sync && uv run uvicorn app.main:app --reload
uv run pytest
uv run python scripts/wispr_smoke.py          # Phase 0 spike
uv run python scripts/seed_demo.py --full
uv run python scripts/replay_lecture.py fixtures/audio/lecture_pythagoras.wav --speed 8 --end
uv run python scripts/make_fixtures.py --audio   # regenerate mock transcripts + synthetic fixture audio

# frontend
cd frontend && npm install && npm run dev
npm run build && npm run preview
```

## Conventions
- Python: type hints everywhere, `ruff` + `pytest`. Async FastAPI routes.
- Multilingual text is `dict[str, str]` keyed by ISO 639-1 code (`{"en": ..., "ta": ...}`).
- Frontend: TypeScript strict, Tailwind, mobile-first (test at 360 px wide). Big touch targets for voice buttons.
- Test on a real low-end Android phone before calling any recording feature done.

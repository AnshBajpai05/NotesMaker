# NotesMate

**Every class becomes bilingual notes the moment the bell rings, for every student, including the ones who
were absent, and as a voice note for parents who can't read the notebook.**

Voice-first learning platform for Indian schools. Built for *India Runs on Voice* (Wispr Flow × Scaler),
Education track. Speech-to-text runs on the **Wispr Flow API**. The app itself was built by dictating to
Claude Code with Wispr Flow.

| Teacher, live class | Arjun (home sick) | Arjun's Appa | Understanding dashboard |
|---|---|---|---|
| ![](docs/media/screens/02_teacher_live.png) | ![](docs/media/screens/06_arjun_home.png) | ![](docs/media/screens/07_arjun_father.png) | ![](docs/media/screens/11_dashboard.png) |

## Log in (demo school)
| Who | How |
|---|---|
| Teacher Lakshmi (Maths) | Staff ID **T101**, password **demo123** (T102–T105: Science, English, Tamil, Social; **P001** principal) |
| Kavya (student) or her mother | Parent's number **98400 11001** → OTP (shown on screen as a demo SMS) → pick profile |
| Arjun (student, absent today) or his father | **98400 11002** |

In DEMO_MODE, resetting the demo (`/demo` → Reset) shifts today's bell schedule so **8B Maths is the live period right now**.

## NotesMaker: the core
The teacher opens **Today**, sees the timetable, and presses **ON** on the current period (or starts an extra class of
2–40 min). NotesMate records the whole session. **When the period ends, recording stops by itself**; a server-side bell
covers a closed laptop. Tamil + English notes are written and land in every student's portal immediately. Absent
students get them first, with a voice summary; every parent gets a voice note in their language.
A teacher who prefers to review first flips one switch.

Around it sits a complete school LMS: notes by subject, homework (set by voice, form, or from what was said in class)
with done-tracking, a gradebook, period-wise attendance, timetable, notices, and an understanding dashboard per concept.

## The 2-minute story
1. **Ma'am teaches Pythagoras in Tanglish.** Her phone listens. A transcript and live outline fill in while she teaches.
2. **Minute 12:** five students privately whisper *"hypotenuse na enna?"* (**Didn't Get It**). Her screen spikes:
   *"5 students confused at minute 12: Which side is the hypotenuse?"* Nobody knows who asked.
3. **The bell rings.** Bilingual notes (Tamil + English, KaTeX formulas, key terms, homework) are drafted from
   what she actually said. She reviews, edits by voice if needed, and taps **Publish**.
4. **Arjun, home sick**, gets the notes, a Tamil voice summary, the homework and a 3-question catch-up quiz
   within seconds. His father hears, in Tamil: *"Arjun was absent today… Ask him: which side is the longest?"*
5. **Kavya explains it back** out loud in Tanglish. She's graded on meaning: ✓ right-angled, ✓ a²+b²=c²,
   ✗ *c must be the hypotenuse*. A **Revise this** box appears in her notes at the exact point.
6. **"Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English."** The class takes the quiz, and the
   dashboard says **"12 of 40 don't know which side is the hypotenuse"**, a concept rather than a mark.
7. **The principal speaks one circular**, and every parent gets a voice note in Tamil, English or Hindi.
8. **Teach Amma** (evening): Kavya teaches her mother the lesson. Amma gets a Tamil voice note with a question
   to ask, and Kavya's gap lands in her notes.

## Run it (no keys needed)
```bash
# backend (Python 3.11). If `uv` isn't on PATH: pip install uv, then use `python -m uv ...`
cd backend
uv sync
uv run uvicorn app.main:app --reload          # seeds the demo school on first start

# frontend
cd frontend
npm install
npm run dev                                   # http://localhost:5173 (proxies /api to :8000)
```
Open http://localhost:5173 and log in with the demo accounts above, or open **/demo** to run each story step with one click.
With no keys, speech, notes and grading run on deterministic offline mocks, voice notes use free Microsoft
Edge neural voices (or the phone's own voice when offline), and everything still works end to end.

Single-origin mode (what the deploy runs): `cd frontend && npm run build`, then the backend serves the PWA at :8000.

### Add free-tier keys (`backend/.env`, see `.env.example`)
| What | Key | Free? |
|---|---|---|
| Speech-to-text, primary | `WISPR_API_KEY` | hackathon access (approval-based) |
| Speech-to-text fallback | `GROQ_API_KEY` (Whisper large-v3) · `SARVAM_API_KEY` (saaras:v4, Tanglish `codemix`) | free tier / signup credits |
| Notes, grading, quizzes, translation | `GEMINI_API_KEY` (or `GROQ_API_KEY`, `ANTHROPIC_API_KEY`) | Gemini free tier |
| Voice notes | none (Edge neural voices); `SARVAM_API_KEY` optional | free |

`/dev/voice` shows the live provider chain and a log of every speech and LLM call (provider, requested vs
detected language, Wispr `total_time`, round trip, fallbacks).

## How Wispr Flow is used
- **One entry point.** Everything calls `backend/app/voice/router.py::transcribe(audio, purpose, speaker)`.
  It normalises audio to 16 kHz mono PCM16 WAV, builds the request, runs the provider chain (Wispr → Sarvam/Groq
  on failure **or** when a cheap quality check fails), and logs every call.
- **Context per purpose.** `voice/context.py` builds Wispr's `language` + `context` for 13 purposes:
  a lecture segment gets the chapter's concept names in Tamil and English plus the last 300 characters of the
  previous segment (`textbox_contents.before_text`); attendance gets the full roster as `dictionary_context`;
  a doubt gets the last 2 minutes of the lecture as `content_text`, so *"hypotenuse na enna"* is heard
  right; a circular is `app.type=email`; and so on. Tamil is always passed explicitly (Flow doesn't
  auto-detect it).
- **Lecture capture = segmented REST.** The phone cuts audio at natural pauses (after 45 s, at the first
  300 ms of silence; hard cut at 90 s), queues segments in IndexedDB (works offline and survives airplane mode),
  and uploads them. Segments give us timestamps for replay and doubt pinning.
- **Warm-up** on every button press (`warmup_dash`, at most once per 60 s, on a shared keep-alive client).
- **413** → split on the nearest silence and join. **400** → retry with the legacy `properties` block.
  **401** → surfaced on `/dev/voice`. The org key never reaches the browser; client tokens are minted
  server-side (`/api/voice/client-token`).

## Architecture
```
Phone / laptop (React PWA)                      FastAPI (single container)
 AudioWorklet → 16 kHz PCM → segmenter ──┐       voice/router.transcribe ── Wispr Flow ─┐ fallback
 VoiceButton (hold / tap) ───────────────┼─────▶  context.py (per-purpose recipe)       ├─ Sarvam / Groq
 IndexedDB offline queue ────────────────┘       quality.py, VoiceLog               └─ mock
 SSE: transcript, outline, confusion map  ◀────  llm/client.call_tool (forced tool use + Pydantic)
 KaTeX bilingual notes, Revise boxes              ├─ Gemini / Groq / Claude / mock
 Audio player (TTS file or phone voice)           services: notes, catch-up, attendance, explain-back,
                                                  quiz, dashboard, doubts, circulars, teach-amma, search
                                                  tts: Edge neural / Sarvam / phone voice · SQLite
```
Every data-changing LLM output is schema-validated. Multilingual fields are `{lang: text}` with every
requested language **required** in the tool schema (see `DECISIONS.md` D4).

## Privacy
Parental consent gate on all student voice features · teacher approval before anything reaches students
(enforced in queries) · raw audio deleted right after transcription · anonymous doubts with an abuse
filter · role-based access on the server. Details in [docs/privacy.md](docs/privacy.md).

## Tests
```bash
cd backend && uv run pytest        # 47 tests: context recipes, audio, quality checks, provider fallback,
                                   # 413 split, Wispr request shape, LLM schema/retry, full flows
```

## Deploy (free)
`Dockerfile` builds the PWA and serves it from FastAPI. On **Render**, use the blueprint in `render.yaml`
(free web service) and add keys as secrets in the dashboard. On **Hugging Face Spaces** (Docker), set `PORT=7860`.
The demo database seeds itself on boot.

## Repo map
`IMPLEMENTATION_PLAN.md` (build plan + progress) · `DECISIONS.md` (every core decision and deviation) ·
`docs/SPEC.md` (product spec) · `docs/wispr_spike.md` (Phase 0) · `docs/demo_runbook.md` ·
`backend/app/{voice,llm,tts,services,routers}` · `frontend/src/{audio,hooks,components,pages}`.

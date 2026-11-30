# NotesMate

**Every class becomes notes in each family's language + English the moment the bell rings, for every child,
including the ones who were absent, and a voice note for parents who can't read the notebook.**

**Live demo: https://notesmate-cjaf.onrender.com** (tap a "Demo shortcuts" keyword on the login page: `lakshmi`
for the teacher, `rahul` / `kavya` / `arjun` for families, `principal`). Free hosting: if it was idle, the first load
can take up to a minute.

Voice-first learning platform for Indian schools, in **all 22 scheduled Indian languages + English**. Built for
*India Runs on Voice* (Wispr Flow × Scaler), Education track. The app itself was built by dictating to
Claude Code with Wispr Flow.

**Speech-to-text:** the Wispr Flow API integration is built and tested against the documented API, but our API
key wasn't approved in time. Without it, the app uses whichever free keys are set: Sarvam (`saaras:v4`, all 22
languages), then Groq Whisper. **With no keys at all** (what `docker compose up` runs), speech, notes and grading use
deterministic offline mocks, so every screen and flow still works. Add `WISPR_API_KEY` and Wispr becomes the first
choice for the languages it handles (see "Languages" below).

**Made simple on purpose.** Users are teachers, young children and parents who may not read: three roles only,
big buttons, a voice note on the first screen, press-and-hold any button to hear what it does, and nothing that
needs typing.

| Teacher, live class | Arjun (home sick) | Arjun's Appa | Understanding dashboard |
|---|---|---|---|
| ![](docs/media/screens/02_teacher_live.png) | ![](docs/media/screens/06_arjun_home.png) | ![](docs/media/screens/07_arjun_father.png) | ![](docs/media/screens/11_dashboard.png) |

## Log in (demo school)
Three roles: **Teacher**, **Principal** (a teacher with admin rights: same app + a School tab), **Family**
(parent and child on the same phone; no separate student login).

| Who | How |
|---|---|
| Teacher Lakshmi (Maths) | Teacher tab: ID **T101**, password **demo123** (T102–T105: Science, English, Tamil, Social; **P001** principal) |
| Kavya's family | Family tab: **98400 11001** → OTP (shown on screen as a demo SMS) → straight in |
| Arjun's family (Arjun is absent today) | **98400 11002** |
| Rahul's family (mother reads Hindi) | **98400 11006** |

**Fastest (judges):** the login page has a **Demo shortcuts · no OTP** panel. Type or tap a keyword: `rahul`,
`kavya`, `arjun` (families), `lakshmi` (Maths teacher, class 8B), `principal`. This is a temporary demo
switch (`DEMO_QUICK_LOGIN`, needs `DEMO_MODE`); OTP and password login work as before.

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
1. **Ma'am clips on a ₹400 mic and presses ON** (phone in her pocket, or the smart board). She taps Arjun as
   absent (once a day; everyone else is present) and teaches Pythagoras in Tanglish, facing the board.
2. **The bell rings.** Notes in Tamil + English (KaTeX formulas, key terms, homework) are written from what she
   actually said and go out automatically (or after her review, if she prefers).
3. **Arjun's father**, who can't read, opens the app: one big ▶ on the first screen. He hears, in Tamil, what Arjun
   missed and a question to ask him. A Bengali or Marathi family in the same class gets it in their language.
4. **Evening, at home:** Arjun replays the hypotenuse part of the lecture and taps **"I didn't get this"**, says his
   doubt in Tanglish, and gets an answer as a Revise box in his notes. Next morning ma'am sees
   *"5 students: which side is the hypotenuse? (11:15)"*, with that part of her lecture to replay. No names.
5. **Kavya explains it back** out loud in Tanglish. She's graded on meaning: ✓ right-angled, ✓ a²+b²=c²,
   ✗ *c must be the hypotenuse*. A **Revise this** box appears in her notes at the exact point.
6. **"Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English."** The class takes the quiz, and the
   dashboard says **"12 of 40 don't know which side is the hypotenuse"**, a concept rather than a mark.
7. **The principal speaks one circular**, and every parent gets a voice note in Tamil, English or Hindi.
8. **Teach Amma** (evening): Kavya teaches her mother the lesson. Amma gets a Tamil voice note with a question
   to ask, and Kavya's gap lands in her notes.

## Run it (no keys needed)
**One command (Docker):**
```bash
docker compose up --build        # then open http://localhost:8000
```
No `.env` file and no keys are needed: the demo school seeds itself and every provider falls back to an offline
mock. To switch on real providers, copy `.env.example` to `.env` and paste free-tier keys (blank = mock).
A GitHub Actions job (`.github/workflows/docker.yml`) runs exactly this on every push and checks the page and logins.

**Without Docker (dev mode):**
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

## Languages (all 22 scheduled Indian languages + English)
One registry, `backend/app/langs.py` (generated into `frontend/src/lib/langs.ts`), drives everything:
- **Speech-to-text per language:** Wispr first only where its help docs confirm the language (English, Hindi /
  Hinglish, Tamil, Bengali, Urdu; at most one "must select" language per request); **Sarvam `saaras:v4`** first
  for the rest (it covers all 22); Groq Whisper only for languages Whisper knows; then the offline mock.
- **Voice notes:** Sarvam Bulbul (11 languages) → Edge neural voices → a nearby language's voice (e.g. Konkani →
  Marathi, Sindhi → Urdu, labelled) → the phone's own voice. Never an English voice reading Indian text.
- **Notes:** written in the class languages + English at the bell; any other family language is translated the
  first time it's opened and cached (needs an LLM key; offline it shows English).
- **Pickers:** big tiles in each language's own script with a 🔊 that says the name; fonts for every script and
  right-to-left layout for Urdu, Kashmiri and Sindhi.

## Recording without holding the phone
"How will you record?": a wired clip-on mic (recommended, ₹300–800, teacher can face the board), Bluetooth
earphones, the smart board / class PC, or the phone on the table (warned if too far). The app remembers the mic,
prefers a plugged-in one, has a 5-second mic check, and shows "we can barely hear you" if the level stays low.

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
cd backend && uv run pytest        # 69 tests: context recipes, audio, quality checks, provider fallback,
                                   # 413 split, Wispr request shape, LLM schema/retry, logins, key redaction, full flows
```

## Deploy (free)
`Dockerfile` builds the PWA and serves it from FastAPI on port 8000 (runs as any user; all writes go to `/data`).
On **Render** (free web service, no card): open
`https://render.com/deploy?repo=https://github.com/AnshBajpai05/NotesMaker`, which reads `render.yaml`; leave any
key blank to keep its mock. Free instances sleep after 15 idle minutes, so `.github/workflows/keepalive.yml` pings
`/healthz` every 10 minutes once the repo variable `LIVE_URL` is set. Any other Docker host works the same way
(Hugging Face Docker Spaces need a PRO plan: `app_port: 8000`). The demo database seeds itself on boot.
Deploys run from CI: once the smoke test and tests pass on `main`, `.github/workflows/docker.yml` calls the Render
deploy hook stored in the `RENDER_DEPLOY_HOOK` repository secret.

## Repo map
`IMPLEMENTATION_PLAN.md` (build plan + progress) · `DECISIONS.md` (every core decision and deviation) ·
`docs/SPEC.md` (product spec) · `docs/wispr_spike.md` (Phase 0) · `docs/demo_runbook.md` ·
`backend/app/{voice,llm,tts,services,routers}` · `frontend/src/{audio,hooks,components,pages}`.

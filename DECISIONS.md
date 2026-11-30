# NotesMate: decision log

Core decisions made while building, newest last. Each says what was decided, why, and what it changes
relative to `IMPLEMENTATION_PLAN.md`. If a decision is reversed, add a new entry instead of editing the old one.

---

### D1 · Build continuously, not phase-by-phase stop-and-review
**Context:** `CLAUDE.md` says "stop for review" after each phase. The submission window closes 30 Nov,
11:59 pm, and the team asked for an end-to-end build "to the extent that we win".
**Decision:** Build all phases in one pass, keeping each phase's acceptance checks as automated tests
where possible. Phases are ticked in the plan's Progress list with a note on any check that needs a
real phone or a live key.

### D2 · Free tier only (team instruction)
**Decision:** Every external service must have a free path, and the app must start with **zero keys**
(the submission rule says the GitHub code "starts without any secret keys").
- `STT_PROVIDER_CHAIN_DEFAULT=auto`, `LLM_PROVIDER=auto`, `TTS_PROVIDER=auto` pick whatever keys exist and
  fall back to the offline mocks.
- Wispr Flow stays the primary STT (hackathon sponsor; key is approval-based).

### D3 · LLM behind a provider interface; Gemini free tier is the recommended free option
**Plan said:** Claude only. **Reality:** Claude has no free tier.
**Decision:** `llm/client.py` keeps the contract exactly (forced tool use, Pydantic validation, one retry
with the validation error), and adds providers: `anthropic` (Claude, forced `tool_choice`), `gemini` /
`groq` / `openai_compat` (OpenAI-compatible tool calling with a single tool + `tool_choice:"required"`,
which is equivalent to forcing it), and `mock`. Gemini is recommended because its Tamil is strong.
Still no free-text parsing anywhere.

### D4 · Multilingual schema fields have explicit, required language keys
**Problem:** `dict[str,str]` becomes `additionalProperties` in JSON Schema, which several providers
reject or ignore, and nothing forces the model to write every language.
**Decision:** Pydantic models use an `ML` type (validates as `dict[str,str]`, carries an `x-ml` marker).
At call time the schema is expanded to `{ta: string, en: string, ...}` with every requested language
**required**, `$ref`s are inlined, and `title`/`default` are stripped. After validation, any missing
language is filled from English so the UI never breaks. The convention (`dict[str,str]` keyed by ISO
639-1) is unchanged everywhere else.

### D5 · A real offline mock LLM, not canned strings
**Decision:** `llm/mock.py` implements every prompt deterministically. The grader checks each key idea's
cue words (Tamil script and Latin) and misconception regexes (e.g. "a plus b equals c"). Attendance
fuzzy-matches names phonetically (Ravee→Ravi). Doubts cluster by concept and a 3-minute window.
Notes come from curated bilingual chapter content (`app/content/pythagoras.py`), located in whatever
transcript arrives by cue words. **Why:** the demo's safety net has to tell the same story
as the live path, and tests need deterministic LLM output.

### D6 · TTS: Microsoft Edge neural voices (free) → Sarvam (if key) → phone speech
**Plan said:** Sarvam or Google Cloud TTS. Google needs billing; Sarvam needs a key.
**Decision:** `tts/service.py` chain: `sarvam` (when keyed) → `edge` (`edge-tts`, free, no key,
`ta-IN-PallaviNeural`, `hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`) → `mock`. Mock returns no file, and
the frontend speaks the text with the phone's `speechSynthesis` (Android ships Tamil voices).
Cached by SHA-1 of (provider, voice, lang, text). Measured: 80 personalised deliveries in about 73 s
with real neural audio; absent students' notes go out in the first few seconds.

### D7 · Free STT fallback: Groq Whisper added alongside Sarvam
**Decision:** `voice/groq.py` (whisper-large-v3, free tier: about 20 req/min, 2,000/day). It gets the same
dictionary terms as a Whisper `prompt`. Sarvam (`saaras:v4`) uses `mode=codemix` when the request is
Tamil+English (Tanglish), and the plan's "drop the context" became "derive `keyterms` from the same
`dictionary_context`". Both are only reached through `voice/router.py::transcribe()`.

### D8 · Wispr API details confirmed from the official docs (api-docs.wisprflow.ai)
REST `POST {base}/api` (Bearer org key), `client_api` (Bearer JWT), `GET warmup_dash`,
`POST generate_access_token {client_id, duration_secs, metadata}`; body `{audio, language[], context{}}`;
response `{id, text, detected_language, total_time, generated_tokens}`; errors `{detail}` with
400/401/413/500. The OpenAPI block still marks legacy `properties` as required, so on 400/422 we retry
once with `properties` (tested against a mocked Wispr). Tamil is not listed anywhere in the docs, so it
is always passed explicitly. **Open until a key arrives:** the Phase 0 live spike
(`scripts/wispr_smoke.py`), see `docs/wispr_spike.md`.

### D9 · Timezone-aware UTC everywhere
The installed SQLModel stores `UTCDateTime` and rejects naive datetimes. All timestamps are aware UTC,
serialised as `…Z`.

### D10 · Demo: segment length 15–30 s in DEMO_MODE, 45–90 s otherwise
**Why:** with 45/90 s the first transcript line appears after about 50 s, which is too slow for a 2-minute
demo video. The same rule runs on the phone (`segmenter.ts`) and the server (`audio.segment_pcm`,
used by `replay_lecture.py`), so both stay in step.

### D11 · Mock STT walks the fixture lecture by segment number
Hash matching can't survive re-segmentation of a long recording, so the mock returns
`lecture_pythagoras` segment N for upload N. Live mic recording in offline mode shows the scripted
lesson filling in. Short utterances match by `X-Mock-Fixture`, then by PCM SHA-1, then a per-purpose default.

### D12 · Fixture audio is synthetic for now
The team-recorded clips from plan Phase 0 don't exist yet, so `scripts/make_fixtures.py --audio`
synthesises them with Edge neural voices: a 4-minute Tanglish lecture plus 18 short clips, which gives
the replay script, the smoke test and the hash matcher real speech. **Replace them with real phone
recordings before the live spike**, because TTS speech is cleaner than a classroom.

### D13 · Demo controller runs the real pipeline from fixtures
`/demo` runs each story step through the same code as the live path. Fixture ids go through
`voice.router.transcribe()` (mock provider), silent WAVs go through the segment pipeline, and notes,
catch-up, grading and circulars are untouched. Every voice button also has a "use demo sample" link
in DEMO_MODE as a per-step fallback. The quiz step's synthetic classmates answer consistently with
their history, so the headline stays "12 of 40 don't know which side is the hypotenuse".

### D14 · One persona per browser tab
Demo login is stored in `sessionStorage` first, and `?as=<persona>` opens a tab as that person. One
laptop can show teacher, Arjun and Arjun's father side by side. Server-side role checks are unchanged.

### D15 · Names in the parent's script for voice notes
Students carry `names: {"ta": "அர்ஜுன்"}`. Tamil and Hindi voice notes and titles use the native-script
name, so the neural voice pronounces it naturally. English UI keeps the Latin name.

### D16 · Typed fallback skips STT
Every speech endpoint accepts `text` with no audio (accessibility, and broken mics), stored as an
`Utterance(provider="typed")`. The confirm chip can also correct what was heard before acting
(`text` + `utterance_id`).

### D17 · Single-container deploy that serves the built SPA from FastAPI
One origin means no CORS, and SSE and `/media` work behind one proxy. It fits free hosts (Render free web
service / Hugging Face Spaces). On an empty database in DEMO_MODE the app seeds itself on boot (free
hosts have ephemeral disks). The schema has no migrations: in DEMO_MODE a column drift rebuilds the
demo DB automatically.

### D18 · Chromium `scrollIntoView` returns a Promise
An arrow-bodied `useEffect(() => el.scrollIntoView())` returned that Promise as the effect cleanup and
crashed the live-class page ("destroy is not a function"). All effects use block bodies now. Found by
the Playwright screenshot pass on the system Edge.

### D19 · "Type, or dictate with Wispr Flow" on every voice button
**Context:** the team has the Wispr Flow *desktop app*, but no API key yet. The desktop app types into
any focused text box. It can't transcribe audio for our backend, and its login is not an API key.
**Decision:** every VoiceButton gets a text box. On a laptop, hold the Flow hotkey, speak, and the text goes
to the same endpoint as `text` (stored as `Utterance(provider="typed")`, no STT call). The `router.transcribe()`
rule is untouched; this path just has no audio. Phones and lecture capture still need `WISPR_API_KEY`
(REST API), so getting the key remains priority one.

---
## LMS rebuild (team feedback, 29 Nov, late)

### D20 · From feature demo to a school LMS, with NotesMaker as the USP
**Feedback:** "the current version understates what we've built: build an end-to-end product: teacher logs in
with a teacher ID, students log in with the parent's number + OTP, each lands on their own page, like a school LMS
(notes, homework, grades, attendance…) with the NotesMaker as the key feature."
**Decision:** The persona picker is gone from `/`. It's now a login page. Teachers get Today / Notes / Homework /
Gradebook / Students / Understanding / Quiz. Students and parents share a `/portal` (Home, Notes by subject,
Homework, Grades, Attendance, Timetable, Notices; students also get Practice, parents Voice notes).
New tables: `TimetableSlot`, `Homework`/`HomeworkStatus`, `Assessment`/`Mark`, period-wise `Attendance`
(date/subject/period), `AuthSession`, `OtpCode`.

### D21 · NotesMaker = press ON for a timetable period; the bell publishes
The teacher picks the period (or an extra class of 2–40 min) and presses ON. The laptop/phone records the whole
session. At the period's end time the client stops, flushes and ends the class; a **server bell** (`bell_loop`,
every 5 s, 20 s grace) ends it anyway if the device died. After the notes are written they are **auto-published**
(`Lecture.auto_publish`, default from `User.auto_publish=True`) and catch-up runs: absent students and parents first.
**This reverses plan rule 5 ("nothing reaches students unreviewed") by default, on the team's explicit product
call** ("exactly after the slot ends the students' portal gets the notes, no loss of time"). A per-teacher switch
("I'll review notes before they're sent") restores the approval gate, and published notes are still the only
thing students and parents can query.

### D22 · Logins
Staff: staff ID + password (PBKDF2, stdlib). Families: the parent's mobile number → 6-digit OTP (5 min, 5 tries,
20 s resend throttle) → choose profile (the child or the parent) → 30-day bearer session. **No SMS gateway on the
free tier:** in DEMO_MODE the OTP is returned to the client and shown as a "demo SMS"; otherwise it is only
logged. `X-Demo-User`/`?as=` still work in DEMO_MODE for tests and the demo controller.

### D23 · Demo clock
In DEMO_MODE the seed stores `School.demo_shift_min` so that today's bell schedule is shifted to put 8B's Maths
period (P4) at the moment of reset. Whenever you reset before recording, a Maths period is live "now". Sunday
borrows Monday's timetable. Off in production.

### D24 · Real providers wired and measured (keys added)
- **STT:** auto chain = Sarvam (`saaras:v4`, `codemix`) → Groq Whisper. On the Tanglish fixtures Sarvam returned in
  about 1 s and **kept the student's mistake verbatim** ("a + b = c"); Groq "tidied" it to "a² plus b equals c". That's
  the grading risk the plan warned about, so Sarvam stays first for Tamil. Two live API constraints found and fixed:
  Sarvam rejects keyterms containing commas; Groq caps the Whisper prompt length.
- **LLM:** `gemini-2.5-*` are no longer available to new keys; `gemini-3.5-flash` was overloaded (503) and timed
  out. Measured: `gemini-3.5-flash-lite` writes full trilingual notes in about 6–9 s, `gemini-3-flash-preview` (with
  `reasoning_effort=low`) about 10 s. Chain: 3.5-flash-lite → 3-flash-preview → flash-lite-latest → Groq gpt-oss-120b
  (fails on very large JSON) → mock. Per-model timeouts 25 s (60 s notes, 40 s quiz) so a stuck model costs seconds,
  not minutes. Whole demo story: 8.5 min → about 3 min.
- **TTS:** Sarvam `bulbul:v3` first (key present), Edge neural voices as free fallback.

### D25 · Multi-subject seed notes come from the real pipeline
`scripts/gen_seed_notes.py` ran short Science / English / Tamil / Social classroom transcripts through
`structure_notes` on Gemini once and stored the output in `fixtures/seed_notes/`. The offline demo shows real
model output for every subject, and the repo still starts with no keys.

### D26 · End-to-end verified through a real browser
Headless Edge with `--use-file-for-fake-audio-capture=lecture_pythagoras.wav` used as the microphone. The teacher
logs in → presses ON → takes voice attendance → about 75 s of class audio → Sarvam transcripts appear live (0.4–0.8 s
each) with a Gemini outline → End → notes auto-published. Kavya then logs in with the OTP and sees "Notes ready" on
P4, and Arjun's father sees "Arjun missed class today. The notes are already here." with the Tamil voice note.

---

### D27 · Three roles: teacher, principal (= teacher + admin), family
**Context:** team review (30 Nov): four profile types plus a "who's using?" picker is too much for
low-literacy families, and children in our target schools don't have their own phone.
**Decision:** family login (parent phone + OTP) goes straight into the family app; the child uses the same
phone and login. Student rows stay as data; `auth.as_student()` records child actions (explain-back, quiz,
doubts, Revise boxes) for the parent's child. A family with two children switches with one tap
(`/api/auth/switch-child`, one parent row per child, same phone). The principal uses the teacher app plus a
School tab; `require_role` treats a principal as a teacher and a teacher with `is_admin` as a principal.
Family sessions last 90 days.

### D28 · Attendance once a day, everyone present by default
**Decision:** absentees are tapped (or read out by voice) once per section per day; later periods reuse it
(`attendance.day_rows`, `catchup.absent_ids`). No per-period register on the teacher's screen.

### D29 · Doubts move from the live class to home
**Context:** students don't have phones in class, and a silent class says nothing about doubts.
**Decision:** removed the live "Didn't Get It" screen and the live confusion map. Each note point has
"I didn't get this" (tap, or hold and say it) → `POST /api/notes/{id}/doubts` pins it to that point's moment,
answers at once in the child's language as a Revise box, and re-clusters for the teacher
(`GET /api/teacher/doubts`, anonymous). The legacy in-class endpoint stays for old clients and tests.

### D30 · Keep the teacher's lecture (compressed) for "Play this part"
**Decision:** after a segment is transcribed, a 32 kbps mono AAC (.m4a, plays on Android and iPhone) copy is kept for
`LECTURE_AUDIO_RETENTION_DAYS` (default 30); the raw WAV is still deleted when `AUDIO_RETENTION_HOURS=0`,
and students' and parents' voices are never kept. `GET /api/lectures/{id}/moment?ms=` finds the segment.

### D31 · One language registry: 22 scheduled Indian languages + English
**Decision:** `backend/app/langs.py` is the only place languages are listed (generated into
`frontend/src/lib/langs.ts` by `scripts/gen_langs_ts.py`). It drives STT routing, TTS voices, pickers and
validation. Wispr is first only for languages its help docs confirm (en, hi/Hinglish, ta, bn, ur), with at
most one "must select" language per request; Sarvam `saaras:v4` is first for everything else; Groq only for
languages Whisper knows. TTS follows `tts_fallback` links (e.g. Konkani → Marathi voice) and never reads
Indian text with an English voice; with no server voice, the phone's own voice in the right language.
Notes are written in the class languages + English at the bell and translated into any other family
language the first time it's opened (`notes.ensure_language`, cached on the note; needs a real LLM). Absent children's family languages are translated before their catch-up voice notes go out.
UI copy for the family app is drafted in 14 languages (`frontend/src/lib/locales.ts`); others fall back to
English text. **To check before a pilot:** native-speaker review of the copy; run `wispr_smoke.py` when a key
arrives and update `wispr` per language; verify Edge voices with `edge-tts --list-voices`.

### D32 · Mic setup instead of holding the phone
**Decision:** a one-time "How will you record?" screen (clip-on mic recommended, Bluetooth, smart board,
phone on table), a remembered mic choice that prefers a plugged-in mic, a 5-second mic check, and a calm
"we can barely hear you" banner after 40 s of low level while recording.

### D33 · Wispr API skipped for the hackathon submission
No API key was granted in time. The Wispr adapter and its tests stay; the live demo runs on Sarvam. The README
says so plainly. The app itself was built by voice with Wispr Flow.

### D34 · Timetables show the school's printed period times, even with the demo clock
The demo clock moves the bell so a period can start "now", but cards used to show the shifted times (a Maths period
at 11:15 read "19:30"). `slot_dict` now returns the timetable's own start/end; the countdown and auto-stop still use
the shifted absolute times. Also brought over from main: the near-silence guard (D27 on main) and the demo-clock
endpoint. Found while recording the demo film.

### D35 · Temporary keyword login for judges (no OTP)
Judges should not wait for an OTP, even a demo one. The login page shows a "Demo shortcuts · no OTP" panel: type or
tap a keyword (`rahul`, `kavya`, `arjun` for families; a staff first name such as `lakshmi`, or `teacher` /
`principal`) and `POST /api/auth/demo-login` issues the same session that OTP or password login would. It only works
while `DEMO_MODE` and `DEMO_QUICK_LOGIN` are both true (default on for the hackathon). `DEMO_QUICK_LOGIN=false`
removes the panel and the endpoint returns 404. The OTP and staff-password logins are unchanged.

### D36 · One-command Docker start, and a hosted copy on Hugging Face Spaces
Judges start the app with `docker compose up --build` (port 8000), with no `.env` and no keys: every provider falls
back to its mock and the demo school seeds itself. `.github/workflows/docker.yml` runs exactly that on each push and
checks the page, a teacher login and a family login. The image now runs as any user (Hugging Face Spaces uses uid
1000): `/data` is world-writable and uvicorn starts straight from the built virtualenv, so nothing needs `uv` at run
time. The live link is a free Render web service built from the same commit
(Hugging Face now needs PRO for Docker Spaces); a scheduled workflow pings it so it never sleeps during judging. The mock attendance line now names Rahul
(the film's absent child) instead of Ravi, so the sick-day story also works offline; still four absent, 36 present.

### D37 · iPhone mic, pasted keys, and keys in error logs (found on the live link)
Real-phone tests on the Render deploy found three problems. (1) On iPhones every browser is WebKit, and WebKit gives
a silent stream, with no error, when the mic feeds an AudioContext at a non-native rate (we asked for 16 kHz). The
mic check said "too quiet" and a whole class came back as silence. `openMic()` now uses the device rate on WebKit and
our own resampler (checked with an iPhone user agent: the clip is heard, not flagged as silence). (2) A key pasted
into the hosting dashboard kept its trailing newline, so every Groq call failed with "Illegal header value". Settings
now strip every `*_api_key`. (3) That error text echoed the Authorization header into `LlmLog`, which `/dev/voice`
shows to staff. `config.redact()` now removes configured key values and key-shaped strings wherever provider errors
are stored or shown (LLM log, STT attempts, segment and lecture errors, the debug endpoint). The team kept the
Groq key (the old log rows were wiped by the redeploy, which starts a fresh database).

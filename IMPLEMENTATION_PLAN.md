# NotesMate: Implementation Plan for Claude Code

> **How to use this file:** put it at the repo root next to `CLAUDE.md`. Work one phase at a time. At the end of each phase, run its acceptance checks, tick its box in the Progress section and stop for review.
> The product spec is in `docs/SPEC.md`, the original NotesMate feature specification. This plan says **how** to build it. The spec says **what** and **why**.

---

## Progress

- [x] Phase 0: Repo scaffold + Wispr Flow spike (language decision). *Adapter + smoke script done, tested against a mocked Wispr API. **Live run pending `WISPR_API_KEY`**; current defaults recorded in `docs/wispr_spike.md`.*
- [x] Phase 1: Voice core (one recorder, one `/voice/transcribe`, provider chain). *Tests pass; `/dev/voice` works offline on mock. **Real Android + live Wispr check pending.***
- [x] Phase 2: Living Notes (lecture → segments → transcript → bilingual notes → publish). *Replay of a 4-min Tanglish lecture → 6 silence-cut segments → draft. **Airplane-mode test on a phone pending.***
- [x] Phase 3: Voice attendance + missed-class catch-up + TTS + parent inbox. *Absent students' notes go out seconds after publish; 80 deliveries with real neural audio in about 73 s.*
- [x] Phase 4: Explain it back + "Revise this" boxes. *`student_wrong` → miss on `hypotenuse_is_c` + Revise box under the theorem point (mock path; live Wispr pending key).*
- [x] Phase 5: Speak-to-quiz + understanding dashboard. *Headline matches an independent SQL count in a test; heatmap scrolls at 360 px.*
- [x] Phase 6: Voice circulars. *One English recording → Tamil, English and Hindi voice notes.*
- [x] Phase 7: "Didn't Get It" (doubts pinned to the lecture moment, confusion map). *5 doubts at minute 12 → spike + summary; after publish those 5 students have the Revise box.*
- [x] Phase 8: Teach Amma. *Tanglish explanation → Tamil parent voice note + gap (`finding_missing_side`).*
- [~] Phase 9: Stretch. *Done: voice-edit drafts, voice search, homework by voice, client-token endpoint. Not done: WebSocket push-to-talk (REST path is used), accessibility mode, exam pack.*
- [~] Phase 10: Demo hardening. *Done: `seed_demo.py --full`, `/demo` controller with per-step fixture fallback, replay script, runbook. **Pending (team):** rehearsal on real phones over mobile data, build-by-voice clip.*

- [x] **LMS rebuild** (team feedback): real logins (staff ID / parent phone + OTP), NotesMaker launched from the timetable with auto-stop at the bell and auto-publish, student/parent portal (notes by subject, homework, grades, attendance, timetable, notices), teacher gradebook/homework/students. See DECISIONS D20–D26.

> Deviations from this plan (free-tier LLM/TTS providers, explicit-language schemas, auto-publish, etc.) are logged in `DECISIONS.md`.

---

## 0. Ground rules (read before writing code)

1. **All speech goes through one backend module:** `backend/app/voice/`. No other code calls Wispr Flow, Sarvam or any STT directly. Everything else calls `transcribe(audio, purpose, speaker)` and gets back a `Transcript`.
2. **The Wispr org API key never reaches the browser.** The frontend sends audio to our backend. A later optional upgrade (Phase 9) has the backend mint short-lived **client tokens** for the browser. The org key itself is still never shipped.
3. **A mock STT provider must always work.** With `STT_PROVIDER_CHAIN_DEFAULT=mock` the whole demo runs from fixture transcripts with no keys and no network. Never break this. It is the demo's safety net.
4. **Strict JSON from the LLM.** Every LLM call uses Claude tool use with a forced `tool_choice` and a JSON schema. Validate the result with Pydantic and retry once on validation failure.
5. **Nothing reaches students unreviewed.** A lecture's notes are a `draft` until the teacher taps Publish. This is in the spec's privacy section, so a minimal one-tap publish is part of Phase 2 even though the spec's priority table lists "Teacher review and publish" as stretch. Voice editing of the draft stays in Phase 9.
6. Keep each phase shippable. Prefer a working thin slice over a half-built wide one.

---

## 1. Stack and repo layout

| Layer | Choice | Notes |
|---|---|---|
| Backend | Python 3.11, FastAPI, SQLModel, SQLite | `DATABASE_URL` env so Supabase Postgres can be swapped in later |
| Background work | `asyncio` tasks + FastAPI `BackgroundTasks` | No Celery for the hackathon. Global semaphore for STT concurrency |
| Live updates | Server-Sent Events (SSE) | Transcript progress, confusion map, delivery status |
| Speech-to-text | **Wispr Flow API** (primary), Sarvam (Tamil/Indic fallback), Mock | See §3, the core of this plan |
| LLM | Anthropic Claude via `anthropic` SDK | `ANTHROPIC_MODEL` env, default `claude-sonnet-5-5` |
| TTS | Sarvam or Google Cloud TTS behind a `TTSProvider` interface, plus Mock | Cache audio by `(text_hash, lang, voice)` |
| Audio tooling | `ffmpeg` on the backend (Docker image), Web Audio API + AudioWorklet on the frontend | |
| Frontend | React + Vite + TypeScript, installable PWA (`vite-plugin-pwa`), Tailwind | Must run on a low-end Android Chrome |
| Offline | IndexedDB (`idb-keyval`) queue for recorded audio segments, cached published notes | |
| Deploy | Render (Docker, persistent disk for SQLite + audio) + Vercel (frontend) | |

```
notesmate/
├── CLAUDE.md
├── IMPLEMENTATION_PLAN.md
├── docs/
│   ├── SPEC.md                 # the product spec
│   └── wispr_spike.md          # Phase 0 results (written by you)
├── backend/
│   ├── Dockerfile              # python:3.11-slim + apt-get install ffmpeg
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py  config.py  db.py  models.py  sse.py
│   │   ├── voice/
│   │   │   ├── types.py        # Transcript, Purpose, Speaker, SttError
│   │   │   ├── audio.py        # validate/normalize to 16 kHz mono PCM16 WAV (ffmpeg), split, duration
│   │   │   ├── context.py      # builds the Wispr `context` + `language` per purpose (§3.4)
│   │   │   ├── wispr.py        # Wispr Flow REST client (+ token minting, warm-up)
│   │   │   ├── sarvam.py       # Sarvam STT adapter (fallback)
│   │   │   ├── mock.py         # fixture-driven provider
│   │   │   ├── quality.py      # "is this transcript plausible?" checks that trigger fallback
│   │   │   └── router.py       # transcribe(): provider chain, retries, logging
│   │   ├── llm/
│   │   │   ├── client.py       # call_tool(prompt_name, input, schema) -> validated model
│   │   │   ├── schemas.py      # Pydantic models for every LLM output
│   │   │   └── prompts/*.md    # one prompt file per task
│   │   ├── tts/  base.py sarvam.py google.py mock.py cache.py
│   │   ├── services/
│   │   │   lectures.py notes.py attendance.py catchup.py delivery.py explain_back.py
│   │   │   quiz.py dashboard.py circulars.py doubts.py teach_amma.py revise.py
│   │   └── routers/  voice.py lectures.py notes.py attendance.py students.py
│   │                 quiz.py dashboard.py circulars.py doubts.py parents.py debug.py
│   ├── scripts/
│   │   ├── wispr_smoke.py      # Phase 0 spike runner
│   │   ├── seed_demo.py        # Class 8B, 40 students, Pythagoras chapter
│   │   └── replay_lecture.py   # feeds a recorded lecture through the live pipeline
│   ├── fixtures/
│   │   ├── audio/              # short WAV clips recorded by the team (see Phase 0)
│   │   └── transcripts/        # mock provider outputs keyed by fixture id
│   └── tests/
└── frontend/
    └── src/
        ├── audio/
        │   ├── recorder-worklet.js   # AudioWorkletProcessor: posts Float32 frames
        │   ├── pcm.ts                # resample to 16 kHz, Float32 -> Int16, RMS
        │   ├── wav.ts                # 44-byte RIFF header + PCM16 -> Blob
        │   ├── segmenter.ts          # silence-aware lecture segmentation (§3.5)
        │   └── offlineQueue.ts       # IndexedDB upload queue with retry
        ├── hooks/ useVoiceInput.ts  useLectureRecorder.ts  useSSE.ts
        ├── components/ VoiceButton.tsx BilingualNote.tsx ReviseBox.tsx
        │               ConfusionMap.tsx AudioPlayer.tsx RoleSwitcher.tsx
        └── pages/ teacher/ student/ parent/ principal/
```

### Environment variables (`backend/.env.example`)

```
WISPR_API_KEY=fl-...
WISPR_BASE_URL=https://platform-api.wisprflow.ai/api/v1/dash
STT_PROVIDER_CHAIN_DEFAULT=wispr          # wispr | sarvam | mock, comma-separated chain
STT_PROVIDER_CHAIN_TA=wispr,sarvam        # per-language override, set after Phase 0
STT_MAX_CONCURRENCY=4
SARVAM_API_KEY=
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-sonnet-5-5
TTS_PROVIDER=sarvam                       # sarvam | google | mock
GOOGLE_APPLICATION_CREDENTIALS=
DATABASE_URL=sqlite:///./data/notesmate.db
AUDIO_DIR=./data/audio
AUDIO_RETENTION_HOURS=0                   # 0 = delete raw audio as soon as its transcript is stored
DEMO_MODE=true                            # enables role switcher, replay, seeded clock
FRONTEND_ORIGIN=http://localhost:5173
```

---

## 2. Data model (SQLModel)

Keep it flat and boring. All ids are UUID strings. Timestamps are UTC. `lang` values are ISO 639-1 codes (`ta`, `en`, `hi`, `te`, `kn`, `ml`, …).

| Table | Key fields |
|---|---|
| `School` | id, name, board (`state`/`cbse`/`icse`) |
| `Section` | id, school_id, name (`8B`), grade, lecture_langs (JSON, e.g. `["ta","en"]`) |
| `User` | id, role (`student`/`teacher`/`parent`/`principal`), first_name, last_name, lang, section_id?, child_id? (parents), phone? |
| `Chapter` | id, board, grade, subject, number, title_en, title_ta, textbook_pages |
| `Concept` | id, chapter_id, key (`hypotenuse_identification`), name_en, name_ta, aliases (JSON, both languages, used for Wispr dictionary) |
| `Lecture` | id, section_id, teacher_id, subject, chapter_id, status (`recording`/`processing`/`draft`/`published`), started_at, ended_at, published_at |
| `TranscriptSegment` | id, lecture_id, seq, offset_ms, duration_ms, text, detected_language, provider, provider_request_id, provider_latency_ms, status (`queued`/`done`/`failed`) |
| `Note` | id, lecture_id, version, content (JSON = `NotesDoc`, §4.1), status, published_at |
| `ReviseItem` | id, student_id, note_id, point_id?, concept_id, source (`explain_back`/`quiz`/`doubt`/`teach_amma`/`catchup_quiz`), text (JSON `{lang: text}`), resolved_at? |
| `Attendance` | id, lecture_id, student_id, status (`present`/`absent`), source (`voice`/`tap`) |
| `Delivery` | id, user_id, lecture_id?, kind (`notes`/`voice_summary`/`parent_daily`/`absence_alert`/`circular`/`homework`/`weekly`), lang, channel (`app`/`whatsapp_link`), text, audio_path, status, created_at, delivered_at |
| `Doubt` | id, lecture_id, student_id, offset_ms, text, lang, cluster_id? |
| `DoubtCluster` | id, lecture_id, start_ms, end_ms, summary (JSON `{lang}`), point_id?, count |
| `Quiz` / `QuizQuestion` | quiz: id, lecture_id?, chapter_id, created_by, langs; question: id, quiz_id, concept_id, difficulty, prompt (JSON), options (JSON), answer_index, explanation (JSON) |
| `QuizAttempt` / `QuizAnswer` | attempt: id, quiz_id, student_id, kind (`normal`/`catchup`); answer: attempt_id, question_id, chosen_index, correct |
| `ExplainBackAttempt` | id, student_id, concept_id, mode (`explain_back`/`teach_amma`), transcript, result (JSON) |
| `ConceptEvidence` | id, student_id, concept_id, source, source_id, outcome (`hit`/`miss`), created_at. **Single source for the dashboard.** |
| `Circular` | id, school_id, author_id, transcript, content (JSON `{lang: text}`), created_at |
| `VoiceLog` | id, purpose, user_id, provider, lang_requested, detected_language, audio_ms, provider_latency_ms, roundtrip_ms, fallback_used, error? |

---

## 3. Wispr Flow: exactly how it is used

This section is the contract for every piece of speech in the product. Anything not stated here should be verified in Phase 0 and written up in `docs/wispr_spike.md`.

### 3.1 What we rely on from the Wispr Flow API (as documented)

| Item | Value |
|---|---|
| Access | API access is approval-only. Keys are created at `https://platform.wisprflow.ai` → API Keys (shown once). Get the key **before** the build starts |
| Base URL | `https://platform-api.wisprflow.ai/api/v1/dash` |
| REST transcribe (server key) | `POST {base}/api`, header `Authorization: Bearer <WISPR_API_KEY>` |
| REST transcribe (client token) | `POST {base}/client_api`, header `Authorization: Bearer <JWT>` |
| Mint client token | `POST {base}/generate_access_token`, org key as Bearer. Body `{"client_id": str, "duration_secs": int, "metadata": {}}` → `{"access_token": jwt, "expires_in": int}` |
| WebSocket | `wss://.../dash/ws?api_key=Bearer%20<KEY>` or (recommended) `wss://.../dash/client_ws?client_key=Bearer%20<JWT>` |
| Warm-up | `GET {base}/warmup_dash` at the start of a dictation session, again after ~60 s idle |
| REST audio | Base64-encoded **WAV, 16 kHz**. We always send **mono, 16-bit PCM**. Limit 25 MB / 6 minutes per request; **we cap requests at 5 min 30 s** |
| REST body | `{"audio": "<b64>", "language": ["ta"], "context": {...}}` |
| `language` | Array of ISO 639-1 codes. One code forces that language. Omitting it means auto-detect (less accurate) |
| `context` | `app {name, type: email\|ai\|other}`, `dictionary_context [str]`, `user_identifier`, `user_first_name`, `user_last_name`, `textbox_contents {before_text, selected_text, after_text}`, `content_text`, `content_html`, `screenshot`, `conversation` |
| REST response | `{"id", "text", "detected_language", "total_time" (ms), "generated_tokens"}` |
| Errors | 400 bad request, 401 unauthorized/expired token, 413 payload too large, 500 server error |
| Rate limits | None published. We enforce our own concurrency limit (`STT_MAX_CONCURRENCY`) |

**Known doc inconsistencies to check in Phase 0:**
- The REST OpenAPI spec marks the legacy `properties` object as required, while the prose calls it deprecated (and ignored when `context` is present). If a request without `properties` returns 400/422, also send `"properties": {"language": "<first lang>", "app_type": "<type>", "dictionary": [...]}`.
- In the WebSocket quickstart, each `append` packet is **raw PCM16 (no WAV header)**, base64-encoded, even though `audio_encoding` is `"wav"`. Confirm before building the Phase 9 WebSocket path.
- **Tamil and most Indic languages other than Hindi are not auto-detected by Flow from speech.** They must be passed explicitly in `language`. There is no documented "Tanglish" mode (Hinglish has one in the consumer app). Phase 0 decides the exact `language` array per speaker type.

**Behaviour to remember:** Flow is tuned for dictation. It removes filler words and tidies phrasing. That is good for lecture notes. For **grading** (explain-back, Teach Amma) we need to be sure it does not "fix" a student's conceptual mistake. Phase 0 tests this explicitly.

### 3.2 Why REST for most things (and where WebSocket fits)

- **Lecture capture uses segmented REST, not one long WebSocket.** A 40-minute class exceeds the 6-minute REST cap, and WebSocket interim results arrive only about every 30 s, so streaming doesn't give us faster notes. Short self-contained segments give us: offline resilience (segments queue in IndexedDB and upload later), natural **timestamps** for "timestamped to the lecture" and "Didn't Get It", easy retries, and progressive notes during class.
- **Short utterances (doubts, commands, attendance, explain-back) use REST via our backend** in Phases 1–8. Simple, key stays server-side, one code path.
- **Phase 9 (optional):** push-to-talk upgrades to the **client-token WebSocket** (`client_ws`), streaming while the button is held and sending `commit` on release. The final text then arrives right after release instead of after an upload. Do this only once everything else works.

### 3.3 The single entry point

```python
# backend/app/voice/types.py
class Purpose(str, Enum):
    LECTURE_SEGMENT = "lecture_segment"
    ATTENDANCE = "attendance"
    VOICE_EDIT = "voice_edit"
    QUIZ_REQUEST = "quiz_request"
    HOMEWORK = "homework"
    CIRCULAR = "circular"
    EXPLAIN_BACK = "explain_back"
    DOUBT = "doubt"
    VOICE_SEARCH = "voice_search"
    TEACH_AMMA = "teach_amma"
    STUDENT_RECAP = "student_recap"
    PARENT_QUESTION = "parent_question"
    ASSISTANT = "assistant"          # "What should I study today?", "Why is it a²+b²=c²?"

@dataclass
class Transcript:
    text: str
    detected_language: str | None
    provider: str                    # "wispr" | "sarvam" | "mock"
    provider_request_id: str | None
    provider_latency_ms: int | None  # Wispr's total_time
    roundtrip_ms: int
    audio_ms: int
    fallback_used: bool

# backend/app/voice/router.py
async def transcribe(wav_bytes: bytes, purpose: Purpose, speaker: User,
                     extra: TranscribeExtra | None = None) -> Transcript: ...
```

`router.transcribe` does, in order:
1. `audio.ensure_wav16k_mono(wav_bytes)`: parse the header and pass through if already 16 kHz/mono/PCM16, otherwise `ffmpeg -i - -ac 1 -ar 16000 -sample_fmt s16 -f wav -`. Reject audio over the purpose's max length (table below), except lecture segments, which get split.
2. `context.build(purpose, speaker, extra)` → `(language: list[str], context: dict)` (§3.4).
3. Pick the provider chain: `STT_PROVIDER_CHAIN_<LANG>` for the first requested language, else `STT_PROVIDER_CHAIN_DEFAULT`.
4. For each provider: call it under the global semaphore with a 30 s timeout and **one** retry with backoff on timeout/5xx. On success, run `quality.check(transcript, audio_ms, language)`. If it passes, return. If not, fall through to the next provider and set `fallback_used=True`.
5. Write a `VoiceLog` row (always, including failures).
6. If every provider fails, raise `SttError`. The UI shows "Couldn't hear that, tap to retry" and keeps the audio so the user doesn't have to record again.

Error handling specific to Wispr:
- **401** → log loudly and surface on `/api/debug/voice` (bad/expired key). Don't retry.
- **413** → split the WAV in half on the nearest silence (`audio.split_on_silence`), transcribe both halves, join with a space.
- **400** → retry once with the legacy `properties` block added (see §3.1). Log the response body.

`quality.check` (cheap heuristics, no LLM):
- empty or whitespace text while RMS shows speech → fail
- fewer than 0.3 words per second of voiced audio for audio over 5 s → fail
- `detected_language` not in the requested list **and** the requested list has one entry → fail
- for `ta` requests: zero Tamil-script characters **and** zero recognizable English words → fail (gibberish guard)

### 3.4 Per-purpose Wispr request recipe

`context.build()` implements this table exactly. `app.name` is always `"NotesMate"`. `user_first_name`/`user_last_name` are always the speaker's. `user_identifier` is our internal user id, never a phone number or email.

| Purpose | Who speaks | Max audio | `language` | `app.type` | `dictionary_context` | Other `context` fields | What happens to the text next |
|---|---|---|---|---|---|---|---|
| `lecture_segment` | Teacher | 90 s (segmenter) | `section.lecture_langs` (Phase 0 decides, e.g. `["ta","en"]`) | `other` | Chapter concept names + aliases (en + ta), formula words ("a squared", "hypotenuse"), teacher's own name | `textbox_contents.before_text` = last 300 chars of the previous segment's transcript (if already done) for casing/continuity | Stored as `TranscriptSegment` → notes structuring at end of class |
| `attendance` | Teacher | 20 s | `[teacher.lang, "en"]` deduped | `other` | **Full roster**: every student's first + last name | — | LLM maps names to roster ids (§4.6) |
| `voice_edit` | Teacher | 30 s | `[teacher.lang, "en"]` | `ai` | Chapter terms | `textbox_contents.selected_text` = the note point being edited, `content_text` = full draft notes (plain text, trimmed to ~4k chars) | LLM applies the edit to the draft JSON |
| `quiz_request` | Teacher | 30 s | `[teacher.lang, "en"]` | `ai` | Chapter + concept names | — | LLM quiz generator |
| `homework` | Teacher | 30 s | `[teacher.lang, "en"]` | `other` | Chapter title, "exercise", textbook section numbers | — | LLM parses `{exercise, questions, due}` |
| `circular` | Principal | 3 min | `[principal.lang, "en"]` | `email` | School name, staff names, event words (PTM, sports day, fees) | — | LLM cleans up + translates per parent language → TTS |
| `explain_back` | Student | 3 min | `student_langs(student)` | `other` | The target concept's names + aliases | — | LLM grader (§4.3) |
| `doubt` | Student | 30 s | `student_langs(student)` | `ai` | Chapter terms | `content_text` = lecture transcript from the last 2 minutes (so "hypotenuse na enna?" is heard correctly) | Stored as `Doubt` with `offset_ms` → clustering |
| `voice_search` | Student | 15 s | `student_langs(student)` | `ai` | All concept names in the student's subjects | — | Search over published notes (§4.8) |
| `assistant` | Student | 30 s | `student_langs(student)` | `ai` | Chapter terms | — | LLM answer from the student's notes + gaps |
| `teach_amma` | Student | 5 min 30 s | `student_langs(student)` | `other` | Concept names + aliases for that day's lecture | — | LLM grader + parent summary (§4.7) |
| `student_recap` | Student | 2 min | `student_langs(student)` | `other` | Chapter terms | — | Notes structuring (student-only notes) |
| `parent_question` | Parent | 2 min | `[parent.lang]` | `email` | Child's name, teacher's name, subject names | — | LLM translates into the teacher's language |

`student_langs(student)` = `[student.lang, "en"]` deduped, **unless Phase 0 shows that `["ta","en"]` makes Flow drift into English for Tamil speech**. In that case use `[student.lang]` alone and let the LLM handle code-mixing. The decision is recorded in `docs/wispr_spike.md` and implemented as one function.

Cap `dictionary_context` at 100 terms. Priority: concept names → aliases → roster names → generic subject words.

### 3.5 Lecture capture (frontend → backend → Wispr)

**Frontend (`useLectureRecorder` + `segmenter.ts`):**
1. `getUserMedia({audio: {channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true}})` → `AudioContext` → `AudioWorkletNode(recorder-worklet.js)`. The worklet posts Float32 frames.
2. Resample to 16 kHz in `pcm.ts`. Use an `OfflineAudioContext` per chunk (as in Wispr's own quickstart) or a simple windowed-average decimator for 48k→16k. Convert to Int16 (clamp to [-1, 1]; negatives × 32768, positives × 32767).
3. Work in **50 ms frames** (800 samples at 16 kHz). Compute RMS per frame.
4. **Segmentation rule:** after at least **45 s** of audio, cut at the first run of **≥300 ms** (6 frames) where RMS is below `max(0.01, 0.25 × median RMS of the last 30 s)`. Hard cut at **90 s** if there's no silence. This avoids cutting words in half.
5. Each segment becomes `{lecture_id, seq, offset_ms, duration_ms, wav: Blob}`, where `offset_ms` is computed from the sample count since `Start class` (sample-accurate, not wall clock). The WAV is built by `wav.ts` (44-byte RIFF header, PCM16, mono, 16000 Hz).
6. Push to `offlineQueue` (IndexedDB) → upload `POST /api/lectures/{id}/segments` (multipart) with exponential backoff. Delete from IndexedDB on 2xx. A badge shows "3 segments waiting for network".
7. `End class` flushes the current partial segment (even if it's under 45 s) and calls `POST /api/lectures/{id}/end` **after** the queue drains, or immediately with `expected_segments=N` so the backend waits for them.

**Backend:**
1. `POST /segments` saves the WAV to `AUDIO_DIR`, inserts `TranscriptSegment(status=queued)`, returns 202 and schedules `transcribe_segment`.
2. `transcribe_segment` calls `voice.transcribe(wav, LECTURE_SEGMENT, teacher, extra={lecture, prev_text})`, stores the text, provider, Wispr `id` and `total_time`, emits SSE `segment_done {seq, offset_ms, text}`, then deletes the WAV if `AUDIO_RETENTION_HOURS=0`.
3. The teacher's live screen shows the transcript filling in, about 1 minute behind live. Optional: every 3 segments, run a cheap LLM "rolling outline" so headings appear during class (this is the "notes appear as the teacher teaches" moment in the demo).
4. `POST /end` waits until all expected segments are `done` or `failed` (timeout 60 s), then runs notes structuring (§4.1) → `Note(status=draft)` → SSE `draft_ready`.

### 3.6 Short utterances (`useVoiceInput` + `VoiceButton`)

- Press-and-hold (or tap-to-toggle in accessibility mode). Same worklet + resampler, accumulate Int16 in memory, enforce the purpose's max length client-side with a visible countdown.
- On press: fire `GET /api/voice/warmup` (the backend calls Wispr `warmup_dash` at most once per 60 s) so the first request isn't cold.
- On release: build the WAV and `POST /api/voice/transcribe` with multipart `{audio, purpose, context_ref}`. `context_ref` is an id the backend uses to load context (lecture id, note id, concept id). **The frontend never builds the Wispr `context` itself.**
- Response: `{utterance_id, text, detected_language, provider, provider_latency_ms, roundtrip_ms}`. Show the text in an editable chip ("Heard: …") with a confirm tick for commands that change data (attendance, homework, circular, edits). Auto-submit for doubts, search and explain-back.
- Endpoints that act on speech (e.g. `POST /api/attendance/voice`) accept **either** an `utterance_id` from a previous transcribe call **or** raw audio. That way the confirm-chip flow and the one-shot flow share code.

### 3.7 Parent voice questions from WhatsApp (Phase 9, roadmap-ready)

WhatsApp voice notes are OGG/Opus. `audio.ensure_wav16k_mono` handles them through ffmpeg, then `voice.transcribe(..., PARENT_QUESTION, parent)`. For the hackathon the parent records in the app's Parent view instead, which uses the same code path.

### 3.8 Fallback to Sarvam

- `sarvam.py` implements the same `SttProvider.transcribe(wav, language, context) -> Transcript` interface. Look up Sarvam's current STT API docs when implementing it; don't guess endpoints. Map our ISO codes to Sarvam's locale codes (`ta` → `ta-IN`, etc.).
- Sarvam ignores the Wispr-specific `context`. The adapter drops it.
- It's used only when the chain for that language includes it **and** Wispr fails or `quality.check` fails. `VoiceLog.fallback_used` lets us report this honestly.

### 3.9 Mock provider (always on in tests, optional in demo)

- `fixtures/transcripts/*.json`: `{ "fixture_id": "...", "purpose": "...", "text": "...", "detected_language": "ta" }`.
- Matching order: (1) `X-Mock-Fixture` request header (used by the replay script and demo buttons), (2) SHA-1 of the WAV bytes → fixture id map, (3) a per-purpose default.
- Simulate latency of 300–600 ms so the UI behaves realistically.

### 3.10 Observability

`GET /api/debug/voice` (teacher/admin only, DEMO_MODE) lists recent `VoiceLog` rows: purpose, provider, requested vs detected language, audio length, **Wispr `total_time`**, round-trip time, fallback flag. A small badge on the teacher screen shows "Transcribed by Wispr Flow in 0.4 s". It's useful for judges and essential for debugging.

---

## 4. LLM tasks (Claude, forced tool use, Pydantic-validated)

`llm/client.py` exposes `await call_tool(prompt_name, user_payload: dict, output_model: type[BaseModel]) -> BaseModel`. It loads `prompts/<prompt_name>.md` as the system prompt, defines one tool whose `input_schema` is `output_model.model_json_schema()`, sets `tool_choice={"type": "tool", "name": ...}`, validates, and retries once with the validation error appended. Every multilingual field is `dict[str, str]` keyed by language code (`{"en": "...", "ta": "..."}`), and the prompt is told exactly which language keys to produce.

### 4.1 `structure_notes`: transcript → bilingual notes

Input: chapter (title, textbook pages, board), concept list (`id`, names), `langs` (`["ta","en"]`), and transcript segments as lines `[S07 06:00–07:12] text…`.

Output `NotesDoc`:
```json
{
  "title": {"en": "...", "ta": "..."},
  "sections": [{
    "heading": {"en": "...", "ta": "..."},
    "points": [{
      "id": "p1",
      "text": {"en": "...", "ta": "..."},
      "source_segments": ["S07", "S08"],
      "concept_ids": ["..."]
    }]
  }],
  "formulas": [{"latex": "a^2 + b^2 = c^2", "spoken": {"en": "...", "ta": "..."}, "source_segments": ["S09"]}],
  "key_terms": [{"term": {"en": "hypotenuse", "ta": "கர்ணம்"}, "definition": {"en": "...", "ta": "..."}}],
  "homework": {"text": {"en": "...", "ta": "..."}} ,
  "voice_summary_script": {"en": "≤250 words", "ta": "≤250 words"},
  "parent_line": {"en": "One sentence on what was taught + one question to ask the child", "ta": "..."}
}
```
After validation, the backend converts `source_segments` → `source_start_ms`/`source_end_ms` on each point (needed for replay links and doubt pinning). Rules in the prompt: only content that was actually said; formulas in LaTeX; render `a² + b² = c²` on the frontend with KaTeX; Tamil uses Tamil script with standard textbook terms; no invented examples.

### 4.2 `edit_notes` (Phase 9): voice command + draft → patched draft
Output: `{ "point_id": "...", "new_text": {...} }` or a list of such ops. Apply server-side and bump `Note.version`.

### 4.3 `grade_explanation`: explain-back and Teach Amma
Input: concept (names, key ideas as a checklist from the chapter seed), the transcript, the student's language.
Output:
```json
{ "ideas_hit": ["right_angled_triangle", "formula"],
  "ideas_missed": ["hypotenuse_is_c"],
  "misconceptions": [],
  "feedback": {"ta": "...", "en": "..."},
  "follow_up_question": {"ta": "...", "en": "..."},
  "revise_box": {"ta": "simpler explanation of the missed idea", "en": "..."} }
```
Grade **meaning, not wording**. Accept Tanglish. Never mark a hit for an idea that was only implied. Each hit/miss becomes a `ConceptEvidence` row. Each miss becomes a `ReviseItem` attached to the most relevant note point.

### 4.4 `make_quiz`
Input: the teacher's spoken request text, chapter concepts, latest published notes. Output: questions with `concept_id`, `difficulty`, `prompt{}`, `options{}[]`, `answer_index`, `explanation{}`. Also used for the 3-question catch-up quiz (input: today's notes only).

### 4.5 `cluster_doubts`
Input: doubts in a time window (`offset_ms`, text) + the transcript around that window. Output: clusters `{start_ms, end_ms, doubt_ids, summary{en,ta}, related_point_id, simpler_explanation{...}}`.

### 4.6 `parse_attendance`
Input: the transcript ("All present except Ravi and Meena") + roster `[{id, first, last}]`. Output: `{absent_ids: [...], unmatched_names: [...], confidence}`. If there are unmatched names or confidence is low, the UI asks the teacher to tap-confirm.

### 4.7 `teach_amma_summary`
Uses `grade_explanation`, plus `{parent_summary{parent_lang}, question_for_child{parent_lang}}`.

### 4.8 Voice search
No vector DB. Do a keyword + concept-alias match over published `NotesDoc` points in the student's languages, then an LLM rerank of the top 20 → return the top 3 with replay offsets. Parse relative time ("last week") with `dateparser`.

### 4.9 Other small prompts
`homework_parse`, `circular_rewrite` (clean up + translate to each parent language, ≤60 s spoken), `weekly_parent_update`, `next_class_recap`, `assistant_answer`.

---

## 5. TTS and delivery

- `TTSProvider.synthesize(text, lang, voice?) -> mp3 path`. Cache by SHA-1 of `(provider, voice, lang, text)` under `AUDIO_DIR/tts/`. Serve via `/media/...`.
- **Catch-up speed trick:** the voice summary is the same for every absent student who uses the same language, so synthesize it **once per language** at publish time. Parent lines include the child's name, so synthesize them in parallel (`asyncio.gather`, limit 4).
- Channels for the hackathon: `app` (in-app inbox with audio player) and `whatsapp_link` (a "Share on WhatsApp" button opening `https://wa.me/?text=` with the summary text and a link to the notes PDF/page). The real WhatsApp Business Cloud API is roadmap.
- PDF export: render the published note page to PDF with the browser's print stylesheet (Phase 9) or WeasyPrint server-side.

---

## 6. API surface

```
POST /api/voice/warmup
POST /api/voice/transcribe                 multipart: audio, purpose, context_ref → Transcript + utterance_id

POST /api/lectures                         {section_id, subject, chapter_id} → {id, started_at}
POST /api/lectures/{id}/segments           multipart: seq, offset_ms, duration_ms, audio → 202
POST /api/lectures/{id}/end                {expected_segments}
GET  /api/lectures/{id}/stream             SSE: segment_done, outline, draft_ready, doubt, cluster, published
GET  /api/lectures/{id}/draft
POST /api/lectures/{id}/draft/edit         {utterance_id | audio}          (Phase 9)
POST /api/lectures/{id}/publish            → triggers catch-up

POST /api/attendance/voice                 {lecture_id, utterance_id | audio} → parsed result to confirm
POST /api/attendance/confirm               {lecture_id, absent_ids}

GET  /api/students/{id}/notes              list (by chapter)
GET  /api/notes/{note_id}?student_id=      NotesDoc + that student's ReviseItems merged in
POST /api/explain-back                     {student_id, concept_id, utterance_id | audio}
POST /api/doubts                           {lecture_id, student_id, client_ts, utterance_id | audio}
GET  /api/lectures/{id}/confusion          histogram per minute + clusters

POST /api/quizzes/voice                    {teacher_id, chapter_id, utterance_id | audio}
POST /api/quizzes/{id}/attempts            answers
GET  /api/dashboard/section/{id}?chapter_id=
GET  /api/dashboard/school/{id}

POST /api/circulars/voice                  {author_id, utterance_id | audio} → preview per language
POST /api/circulars/{id}/send
POST /api/teach-amma                       {student_id, lecture_id, utterance_id | audio}
GET  /api/parents/{id}/inbox
GET  /api/debug/voice
```

Auth for the hackathon: a `X-Demo-User` header set by the RoleSwitcher (DEMO_MODE only). Role checks are still enforced server-side per §8, so the model is real even if login is faked.

---

## 7. Phases

Hour estimates are for one developer with Claude Code. Each phase lists its acceptance checks. Don't start a phase until the previous one's checks pass.

### Phase 0: Scaffold + Wispr Flow spike (≈2 h)
- Scaffold backend (FastAPI, SQLModel, `/healthz`), frontend (Vite React TS PWA, Tailwind), Dockerfile with ffmpeg, `.env.example`, `CLAUDE.md`.
- Implement `voice/audio.py` and `voice/wispr.py` (REST transcribe + `generate_access_token` + warm-up) only.
- `scripts/wispr_smoke.py`: for each WAV in `fixtures/audio/spike/` and each language config in `[["ta"], ["ta","en"], ["en"], None]`, call Wispr and print/save `text`, `detected_language`, `total_time`, round-trip time.
- **Fixtures the team records** (16 kHz mono WAV, 10–40 s each):
  1. `teacher_en.wav`: the Pythagoras explanation in English
  2. `teacher_ta.wav`: the same in Tamil
  3. `teacher_tanglish.wav`: mixed, the way it's really taught
  4. `doubt_tanglish.wav`: "hypotenuse na enna?"
  5. `student_wrong.wav`: a student explanation that **leaves out** that c is the hypotenuse and **wrongly** says "a plus b equals c"
  6. `attendance.wav`: "All present except Ravi and Meena"
  7. `parent_ta.wav`: a parent question in Tamil
- Write `docs/wispr_spike.md` with a results table and these decisions:
  - the `language` array for teacher lectures, student speech and parent speech
  - whether `properties` is needed
  - whether Flow's cleanup ever corrected `student_wrong.wav` (if it did, the grader prompt must be told, and explain-back may need the Sarvam path)
  - typical latency
  - whether `STT_PROVIDER_CHAIN_TA` should include Sarvam
- **Accept:** smoke script runs end to end; spike doc committed; decisions encoded in `.env.example` and `voice/context.py` stubs.

### Phase 1: Voice core (≈3 h)
- `voice/types.py`, `context.py` (full table from §3.4), `quality.py`, `router.py`, `mock.py`, `sarvam.py` (adapter can be a stub that raises until the key exists).
- `VoiceLog` model, `/api/voice/warmup`, `/api/voice/transcribe`, `/api/debug/voice`.
- Frontend: `recorder-worklet.js`, `pcm.ts`, `wav.ts`, `useVoiceInput`, `VoiceButton` with countdown and "Heard: …" chip. A scratch page `/dev/voice` with a purpose dropdown.
- Tests: `context.build` snapshot per purpose; router fallback (Wispr 500 → Sarvam mock); 413 split path; quality check cases; WAV header round-trip.
- **Accept:** on a real Android phone, hold button → speak Tamil → correct text in under 2 s on Wi-Fi; `VoiceLog` row shows `provider=wispr` and `total_time`; with `STT_PROVIDER_CHAIN_DEFAULT=mock` the same page works offline.

### Phase 2: Living Notes (≈6 h)
- `seed_demo.py` (minimal now: school, section 8B with `lecture_langs`, teacher, 40 students incl. Arjun and Kavya with parents, chapter "Triangles: Pythagoras theorem" with 5 concepts + aliases in en/ta + key-idea checklist).
- Frontend `useLectureRecorder`, `segmenter.ts`, `offlineQueue.ts`. Teacher "Live class" page: Start/End, timer, live transcript via SSE, pending-uploads badge.
- Backend segment pipeline (§3.5), `structure_notes` (§4.1), draft page with **Publish** button.
- Student note view: `BilingualNote` side by side (stacked on narrow screens with a toggle), KaTeX formulas, key-term chips, "▶ from 06:00" replay link per point (plays the stored segment audio if retention > 0, otherwise hidden), read-aloud button (TTS per point, cached).
- `replay_lecture.py`: splits a long WAV with the same segmentation rule and posts segments at N× speed. Used for testing and as the demo fallback.
- **Accept:** a real 5–8 minute spoken Pythagoras mini-lesson produces a correct bilingual draft within 60 s of End; publish makes it visible to every student in their language; airplane-mode test: record 2 min offline, reconnect, segments upload and the transcript completes.

### Phase 3: Attendance + missed-class catch-up + parent inbox (≈4 h)
- Voice attendance on the live-class page (`attendance` purpose → `parse_attendance` → confirm chips). Tap-grid fallback.
- TTS providers + cache. `catchup.py` on publish: for each absent student → `Delivery(notes)`, `Delivery(voice_summary)` (one TTS per language), homework if present, 3-question catch-up quiz (`make_quiz`); for each absent student's parent → `Delivery(absence_alert)` voice note; for present students' parents → `Delivery(parent_daily)`. Absent students go first.
- Student inbox + parent inbox pages (big play buttons, minimal text, parent's language). "Share on WhatsApp" link.
- Teacher view: "Caught up: 3/4 absent students" (opened notes + finished the catch-up quiz).
- Catch-up quiz misses → `ReviseItem(source=catchup_quiz)` + `ConceptEvidence`.
- **Accept:** publish → Arjun's inbox has notes + Tamil voice summary, and his father's inbox has the Tamil absence alert, in under 60 s in mock-TTS mode and under 2 min with real TTS. Timings are logged.

### Phase 4: Explain it back + "Revise this" (≈3 h)
- Student page per concept: prompt in their language, VoiceButton (3 min), result card: hits ✓, misses ✗, spoken feedback (TTS), follow-up question, "Added to your notes" link.
- `grade_explanation` → `ExplainBackAttempt`, `ConceptEvidence`, `ReviseItem`.
- `ReviseBox` renders inside the note at the attached point, in the student's language, with "Got it now" → `resolved_at`.
- **Accept:** `student_wrong.wav` (via the mock fixture **and** live Wispr) produces a miss on `hypotenuse_is_c` and a Revise box under the formula point in Kavya's notes.

### Phase 5: Speak-to-quiz + understanding dashboard (≈4 h)
- Teacher says "Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English" → preview → assign. Students take the quiz (tap answers; optional read-aloud of questions).
- Dashboard from `ConceptEvidence` only: students × concepts heatmap (latest outcome per pair), headline sentences ("12 of 40 don't know which side is the hypotenuse"), click a concept → list of students + "Make a recap" button (`next_class_recap`).
- Seed script adds synthetic quiz results for the other 38 students so the dashboard looks real.
- **Accept:** headline numbers match a SQL query in a test; the heatmap renders on a 360 px wide screen.

### Phase 6: Voice circulars (≈2 h)
- Principal page: speak → `circular_rewrite` → preview per parent language (text + play) → Send → `Delivery(circular)` for every parent in their language.
- **Accept:** one English or Tamil recording produces a Tamil voice note in a Tamil-speaking parent's inbox and an English one for an English-speaking parent.

### Phase 7: "Didn't Get It" (≈3–4 h)
- During a live lecture, the student's lecture page shows a big **Didn't Get It** button (30 s whisper). `POST /doubts` computes `offset_ms = server_receive_time − lecture.started_at − upload_lag_estimate` (use `client_ts` against `started_at` from the start response; correct for clock skew with a `/time` call when the page loads).
- Teacher's live page: `ConfusionMap`, a per-minute bar strip updated over SSE, with spikes labelled with the cluster summary ("9 students confused at minute 12: which side is the hypotenuse?").
- Every 60 s (and at End), `cluster_doubts` runs over new doubts. Each cluster attaches to the note point whose `source_start_ms..end_ms` covers it. When the notes are published, every student in the cluster gets a `ReviseItem(source=doubt)` with the simpler explanation in their language.
- Anonymity: other students never see who asked. The teacher sees counts and text but **not names** by default (there's a toggle per school policy). Run an abuse/profanity filter (LLM flag in the same cluster call) and drop flagged doubts from the teacher view.
- Admin trend: "Hypotenuse confused 3 sections this week" from `DoubtCluster` joined to concepts.
- **Accept:** in replay mode, firing 5 mock doubts at minute 12 produces a spike + summary on the teacher screen within 60 s, and after publish those 5 students have the Revise box.

### Phase 8: Teach Amma (≈2–3 h)
- Student evening page: "Teach today's lesson to Amma/Appa". Recording up to 5:30 (`teach_amma` purpose). Longer recordings fall back to the lecture segmenter + join.
- `teach_amma_summary` → student gets a gaps card + Revise boxes. The parent gets a short voice summary + a question to ask, in the parent's language, in their inbox.
- **Accept:** a Tanglish explanation produces a Tamil parent voice note and at least one correct gap.

### Phase 9: Stretch (pick in this order as time allows)
1. Voice editing of the draft (`voice_edit` purpose with `selected_text`/`content_text`, `edit_notes`).
2. Voice search over notes (§4.8).
3. Homework by voice (`homework` purpose → students + parent voice note).
4. **WebSocket push-to-talk:** backend `POST /api/voice/client-token` mints a Wispr client token (`client_id` = our user id, `duration_secs=900`) → browser connects to `client_ws`, sends `auth` (with the same `language` + `context` from `context.build`, fetched from `GET /api/voice/context?purpose=&context_ref=`), streams `append` messages (equal-duration packets, `position` incrementing, one RMS volume per packet, `byte_encoding: "base64"`), sends `commit {total_packets}` on release, takes the `final: true` text, then POSTs it to our API as `{text, purpose, context_ref}` so the server logs it. Behind a feature flag. Falls back to REST on any socket error.
5. Accessibility mode (large text, OpenDyslexic, full read-aloud, captions from transcript segments).
6. Exam revision pack, weekly parent update, substitute handover.

### Phase 10: Demo hardening (≈3 h)
- `seed_demo.py --full`: all demo users, a published "yesterday" lecture, synthetic history.
- **Demo controller** (DEMO_MODE): a hidden panel that runs each step of the 2-minute story (spec §16) on cue, using live Wispr when available and mock fixtures (`X-Mock-Fixture`) as a one-click fallback per step.
- Pre-warm: call Wispr warm-up, pre-generate TTS for the demo lecture, preload pages.
- Rehearse the 6 demo steps on the actual phones over mobile data. Record timings in `docs/demo_runbook.md`.
- Record the **build-by-voice clip** (§9).
- **Accept:** the full demo runs 3 times in a row without touching a keyboard on the demo devices. With Wi-Fi off on the backend host (mock chain), it still completes.

---

## 8. Privacy and safety (build these in, don't bolt them on)

- **Consent:** `User.consent_at` for every student under 18 (recorded by the parent in the app, in their language). No voice features for a student without consent. They can still read published notes.
- **Teacher approval gate:** only `published` notes are visible to students and parents. Enforce this in queries, not just the UI.
- **Audio retention:** raw audio is deleted once its transcript is stored (`AUDIO_RETENTION_HOURS=0` default; a school can set a retention period). A nightly cleanup task enforces it. TTS outputs aren't personal audio and can be kept.
- **Third-party processors:** the Wispr Flow API docs don't cover data retention. Before a real pilot, confirm Wispr's (and Sarvam's) retention/training terms in the contract and record them in `docs/privacy.md`. We send Wispr only first/last names and internal ids in `context`, never phone numbers.
- **Role-based access** (server-side): students see their own notes, revise items and progress. Parents see only their child. Teachers see their sections. Principals see aggregates and class-level views.
- **Doubts:** anonymous to classmates, names hidden from the teacher by default, abuse filter.
- The student voice data is never used to train anything of ours.

---

## 9. Building it by voice with Wispr Flow (for the submission)

The team builds NotesMate by **dictating prompts to Claude Code with the Wispr Flow desktop app**:
- Install Wispr Flow on the dev machine. Hold its dictation hotkey, speak the prompt into the Claude Code terminal, release.
- Add project words to Flow's personal dictionary so they come out right: NotesMate, FastAPI, SQLModel, Supabase, Sarvam, AudioWorklet, IndexedDB, KaTeX, Pythagoras, hypotenuse, Tanglish, Kavya, Arjun, "Didn't Get It", Teach Amma.
- Suggested spoken prompts, one per phase: "Read IMPLEMENTATION_PLAN.md and CLAUDE.md, then do Phase 0 only and stop for review." / "Phase 0 checks pass. Start Phase 1." / and so on.
- **Record a 30–60 s screen + mic clip** of one real prompt being dictated and Claude Code acting on it (ideally the Phase 7 "Didn't Get It" prompt). Put it in `docs/media/`.

---

## 10. Testing checklist

- Unit: `context.build` per purpose (snapshot), quality checks, segmentation rule (synthetic RMS arrays), WAV encode/decode, `parse_attendance` against tricky names, `NotesDoc` → offset mapping, dashboard counts.
- Integration (mock STT + mock LLM fixtures): full lecture → draft → publish → catch-up deliveries; doubt → cluster → Revise box; explain-back → evidence → dashboard.
- Live smoke (manual, needs keys): `wispr_smoke.py`; one real lecture of 5 minutes; one Tamil explain-back; one circular.
- Device: low-end Android Chrome (2–3 GB RAM). Recording 10 minutes must not crash the tab. Keep audio in IndexedDB, not memory.

---

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| No Wispr API key in time (access is approval-only) | Apply on day 0. Mock + Sarvam chain keeps building unblocked |
| Tamil/Tanglish accuracy | Phase 0 measures it; explicit `language` (Tamil isn't auto-detected); rich `dictionary_context`; Sarvam fallback via `quality.check` |
| Flow's cleanup hides a student's mistake | Phase 0 test with `student_wrong.wav`; if it happens, route `explain_back`/`teach_amma` to a more literal provider for that language |
| Words cut at segment boundaries | Silence-aware cuts + `before_text` continuity context |
| Classroom noise | Clip-on mic for the teacher; `noiseSuppression: true`; teacher-only capture (we don't transcribe students in the room) |
| Demo network failure | Per-step mock fallback in the demo controller; pre-generated TTS; replay script |
| LLM JSON drift | Forced tool use + Pydantic + one retry; fixtures for tests |

# Phase 0: Wispr Flow spike

Status: **adapter built and tested against a mocked Wispr API; live run pending a `WISPR_API_KEY`.**
API access is approval-only. When the key arrives:

```
cd backend
echo WISPR_API_KEY=fl-... >> .env
uv run python scripts/wispr_smoke.py            # writes docs/wispr_spike_results.json
uv run python scripts/wispr_smoke.py --provider sarvam   # same matrix, for comparison (needs SARVAM_API_KEY)
```

Clips in `backend/fixtures/audio/spike/` are **synthetic** (Edge neural TTS, see DECISIONS D12). Before
the run, replace them with real phone recordings of the team (16 kHz mono WAV, 10–40 s):
`teacher_en`, `teacher_ta`, `teacher_tanglish`, `doubt_tanglish`, `student_wrong`, `attendance`, `parent_ta`.

## What the docs confirm (api-docs.wisprflow.ai, read 29 Nov 2026)

| Item | Value |
|---|---|
| REST, org key | `POST https://platform-api.wisprflow.ai/api/v1/dash/api`, `Authorization: Bearer <key>` |
| REST, client JWT | `POST …/client_api`, `Authorization: Bearer <jwt>` |
| Client token | `POST …/generate_access_token` `{client_id, duration_secs, metadata}` → `{access_token, expires_in}` |
| Warm-up | `GET …/warmup_dash`, keep-alive about 60 s |
| Body | `{audio: base64 16 kHz WAV, language: [ISO 639-1], context: {app, dictionary_context, user_*, textbox_contents, content_text, …}}` |
| Limits | 25 MB or 6 min per request (we cap at 5 min 30 s) |
| Response | `{id, text, detected_language, total_time (ms), generated_tokens}` |
| Errors | `{"detail": …}` with 400 / 401 / 413 / 500 |
| Inconsistency | OpenAPI marks legacy `properties` **required**; prose says deprecated. We omit it and retry once with it on 400/422 (unit-tested). |
| Tamil | Not mentioned anywhere in the docs. Always pass `language` explicitly. |

## Results table (fill from `wispr_spike_results.json`)

| Clip | `["ta"]` | `["ta","en"]` | `["en"]` | auto | total_time | notes |
|---|---|---|---|---|---|---|
| teacher_tanglish | | | | | | |
| teacher_ta | | | | | | |
| doubt_tanglish | | | | | | |
| student_wrong | | | | | | does Flow keep "a plus b equals c"? |
| attendance | | | | | | names spelled right with the roster dictionary? |
| parent_ta | | | | | | |

## Decisions (current defaults, revisit after the run)

| Question | Default now | Where it lives | Change it if… |
|---|---|---|---|
| Teacher lecture `language` | `section.lecture_langs` = `["ta","en"]` | `voice/context.py` (LECTURE_SEGMENT) | `["ta","en"]` drifts into English on Tamil sentences → use `["ta"]` |
| Student `language` | `[student.lang, "en"]` | `context.student_langs()` | same drift → `[student.lang]` only, let the LLM handle code-mixing |
| Parent `language` | `[parent.lang]` | `context.build` (PARENT_QUESTION) | n/a |
| Send `properties`? | No; auto-retry with it on 400/422 | `voice/wispr.py` | the API always 400s without it → send always |
| Flow "fixes" student mistakes? | Grader prompt is told to grade the written transcript literally | `llm/prompts/grade_explanation.md` | `kept_mistake=false` for `student_wrong` → set `force_chain=["sarvam"]` (Sarvam `mode=verbatim`) for `explain_back`/`teach_amma` |
| `STT_PROVIDER_CHAIN_TA` | unset (= auto: wispr, sarvam, groq as configured) | `.env` | Wispr Tamil fails the quality check often → `wispr,sarvam` explicitly |
| Typical latency | (measure) | badge on every voice result | n/a |

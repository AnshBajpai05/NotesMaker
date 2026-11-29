# Privacy and safety (as built)

| Rule | How it's enforced |
|---|---|
| Parental consent for every student under 18 (DPDP Act 2023) | `User.consent_at`; parents toggle it in their inbox. Every voice endpoint calls `ensure_voice_consent()` → 403 without it. Students can still read published notes. |
| Nothing reaches students unreviewed | Notes are `draft` until the teacher taps Publish. Student/parent reads filter `Note.status == "published"` **in the query** (`/api/notes/{id}`, notes lists, search), not just in the UI. |
| Raw audio deleted after transcription | `AUDIO_RETENTION_HOURS=0` (default): each lecture segment's WAV is deleted the moment its transcript is stored; short utterances are never written to disk. With a retention period, a 10-minute sweep enforces it. TTS output isn't personal audio and is cached. |
| What goes to Wispr / Sarvam / Groq | Audio + first/last name + our internal user id (`user_identifier`). Never phone numbers or emails. The Wispr org key never leaves the backend; Phase 9 browser streaming uses short-lived client tokens. |
| Doubts | Anonymous to classmates. The teacher's live map shows counts and text, never names (the confusion endpoint carries no student ids). The clustering call flags abusive or off-topic doubts, which are hidden. |
| Role-based access | Server-side in `app/auth.py`: students see their own notes and Revise boxes; parents only their child; teachers their sections; principals their school. Tested in `test_roles_enforced`. |
| Student voice never trains anything of ours | We don't store audio, and transcripts are only used for the features above. |

**Before a real pilot:** confirm Wispr's, Sarvam's and Groq's data-retention and training terms in writing
and record them here. The Wispr API docs don't cover retention. Demo login (`X-Demo-User`) must be replaced
with real auth when `DEMO_MODE=false`; the server already refuses demo headers then.

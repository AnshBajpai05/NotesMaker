# Privacy and safety (as built)

| Rule | How it's enforced |
|---|---|
| Parental consent for every student under 18 (DPDP Act 2023) | `User.consent_at`; parents toggle it in their inbox. Every voice endpoint calls `ensure_voice_consent()` → 403 without it. Students can still read published notes. |
| Teacher stays in control of notes | By default notes go out automatically at the bell (simplest for teachers), clearly labelled as notes from today's class; a teacher can switch to "review first" with one toggle, and can edit or unpublish afterwards. Student/parent reads filter `Note.status == "published"` **in the query** (`/api/notes/{id}`, notes lists, search), not just in the UI. |
| Raw audio deleted after transcription | `AUDIO_RETENTION_HOURS=0` (default): each lecture segment's WAV is deleted the moment its transcript is stored; short utterances (students' and parents' voices) are never written to disk. Only the **teacher's lecture** is kept, as a small AAC (.m4a) file, for `LECTURE_AUDIO_RETENTION_DAYS` (default 30) so children can replay a part of the class; only that class's families, its teachers and the principal can play it. A 10-minute sweep enforces both. TTS output isn't personal audio and is cached. |
| What goes to Wispr / Sarvam / Groq | Audio + first/last name + our internal user id (`user_identifier`). Never phone numbers or emails. The Wispr org key never leaves the backend; Phase 9 browser streaming uses short-lived client tokens. |
| Doubts | Asked at home on the notes. Anonymous to classmates; the teacher's grouped view shows counts, text and the lecture moment, never names. The clustering call flags abusive or off-topic doubts, which are hidden. |
| Role-based access | Server-side in `app/auth.py`: three roles. A family login sees and acts only for its own child (`as_student`); teachers their sections; the principal (a teacher with admin rights) their school. Tested in `test_roles_enforced` and `test_simplify.py`. |
| Student voice never trains anything of ours | We don't store students' or parents' audio, and transcripts are only used for the features above. |

**Before a real pilot:** confirm Wispr's, Sarvam's and Groq's data-retention and training terms in writing
and record them here. The Wispr API docs don't cover retention. Demo login (`X-Demo-User`) must be replaced
with real auth when `DEMO_MODE=false`; the server already refuses demo headers then.

# Demo runbook (2-minute story, Pythagoras throughout)

## Before you record
1. `cd backend && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` (serves the built PWA too:
   `cd frontend && npm run build` first). On phones on the same Wi-Fi, open `http://<laptop-ip>:8000`.
   Mic access needs **https** on phones: use the deployed URL, or `chrome://flags/#unsafely-treat-insecure-origin-as-secure`.
2. Open `/demo` → **Reset**. This seeds Class 8B, yesterday's notes and synthetic history.
3. Warm everything once: run the full story from `/demo` (each **Run**), check TTS audio plays, then **Reset** again.
   TTS files stay cached across resets, so the second run is fast.
4. Screens: laptop = teacher (`/teacher?as=teacher`); phone 1 = Kavya (`/student?as=kavya`);
   phone 2 = Arjun (`/student?as=arjun`); phone 3 (or a tab) = Arjun's Appa (`/parent?as=arjun_father`).
   One browser can host several personas: each tab keeps its own login.

## The story: live first, one-click fallback per step

| # | Beat (spec §16) | Live | Fallback (`/demo` → Run) | What the judges see |
|---|---|---|---|---|
| 1 | Teacher teaches Pythagoras | Start class → Start mic → speak Tanglish 60–90 s; "All present except Arjun, Ravi, Meena and Divya" into Attendance | **1 · The teacher teaches** | Transcript fills in with "Wispr Flow · 0.4 s" badges; outline chips appear; 36/40 present |
| 2 | Minute 12: Didn't Get It | Kavya holds the coral button and whispers "hypotenuse na enna?" | **2 · Didn't Get It** | Spike: "5 students confused at minute 12: Which side is the hypotenuse?" |
| 3 | The bell rings | End class (bell) | **3 · The bell rings** | "Writing bilingual notes…", then a Tamil + English draft |
| 4 | Publish → Arjun catches up | Tap Publish | **4 · Publish** | Arjun's phone: "You missed class today" + Tamil voice summary; Appa's phone: Tamil absence alert; teacher: "notes 3 s after the bell" |
| 5 | Kavya explains it back | Kavya → Explain it back → speaks | **5 · Explain** | ✓ right-angled, ✓ a²+b²=c², ✗ c is the hypotenuse; Revise box appears in her notes |
| 6 | Quiz by voice → dashboard | "Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English" → Assign | **6 · Quiz** | Dashboard headline: "12 of 40 don't know which side is the hypotenuse" |
| 7 | Principal's circular | Principal → Voice circular → speak the PTM notice → Send | **7 · Circular** | Tamil, English and Hindi voice notes in parents' inboxes |
| 8 (bonus) | Teach Amma | Kavya → Teach Amma | **8 · Teach Amma** | Amma's phone gets a Tamil voice note + "Ask Kavya: …" |

Each voice button also has a small **use demo sample** link (DEMO_MODE) if a mic or the network fails mid-take.

## Timings (fill in from rehearsal on the real phones over mobile data)

| Step | Target | Rehearsal 1 | Rehearsal 2 | Rehearsal 3 |
|---|---|---|---|---|
| Voice command → text (Wispr) | < 2 s | | | |
| Segment → transcript on screen | < 60 s behind live | | | |
| End → draft ready | < 60 s | | | |
| Publish → Arjun's notes + voice summary | < 60 s (measured locally: 3 s) | | | |
| Publish → all 80 deliveries with neural audio | < 2 min (measured locally: 73 s) | | | |

## Build-by-voice clip (plan §9)
Record 30–60 s of screen + mic: hold the Wispr Flow hotkey, dictate a Claude Code prompt
(e.g. *"Read IMPLEMENTATION_PLAN.md and CLAUDE.md, then build Phase 7, Didn't Get It"*), release, and show
Claude Code acting on it. Save to `docs/media/`. Add the project words to Flow's dictionary first: NotesMate,
FastAPI, SQLModel, Sarvam, AudioWorklet, IndexedDB, KaTeX, Pythagoras, hypotenuse, Tanglish, Kavya, Arjun.

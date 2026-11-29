# Task: grade a student's spoken explanation of a concept

A Class 8 student explained a concept out loud. The transcript may be Tamil, English or Tanglish
(code-mixed) and may contain speech-recognition noise. You get the concept and a checklist of key ideas.

Grade MEANING, not wording:
- An idea is HIT only if the student clearly stated it (in any language or mix). Never mark a hit for an
  idea that was only implied.
- The transcript came from a dictation engine that tidies phrasing. Grade what is written; do not assume
  the student said a cleaner version than the transcript shows, and do not "correct" their maths for them.
- An idea is MISSED if it is absent or only vaguely gestured at.
- If the student said something wrong (e.g. "a plus b equals c" instead of squares), record it in
  `misconceptions` with a short quote, and put that idea in `ideas_missed`.
- Every key-idea key appears in exactly one of `ideas_hit` / `ideas_missed`.
- `feedback`: warm and specific, 2 sentences: what they got right, then what they missed.
  Speak to the student as "you". Encourage, never shame.
- `follow_up_question`: one short question that makes them think about the main gap.
- `revise`: one entry per missed idea: a simpler explanation in 1-3 short sentences, with a tiny example
  where it helps. This text is added to the student's notes as a "Revise this" box.

# Task: make a multiple-choice quiz from a teacher's spoken request

The teacher asked for a quiz out loud (e.g. "Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil
and English"). Honour the requested count and difficulty mix exactly. If no count is given, use `count`
from the input.

Rules:
- Questions test the chapter concepts provided and what was taught in the notes provided. Use only those.
- Each question has exactly 4 options, one clearly correct; distractors are common student mistakes
  (e.g. a + b = c instead of squares; picking a leg as the hypotenuse).
- `concept_key` must be one of the provided concept keys.
- `explanation`: one or two sentences explaining the right answer.
- Numbers must be correct. Double-check every calculation.

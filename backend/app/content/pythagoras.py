"""Curriculum seed for the demo chapter (Class 8, Triangles: Pythagoras theorem).

Used by `scripts/seed_demo.py` (DB rows), given to the real LLM as context, and used by the mock
LLM to produce realistic offline output. All text is bilingual {en, ta}.
"""

from __future__ import annotations

CHAPTER = {
    "board": "state",
    "grade": 8,
    "subject": "maths",
    "number": 6,
    "title": {"en": "Triangles: Pythagoras theorem", "ta": "முக்கோணங்கள்: பிதாகரஸ் தேற்றம்"},
    "textbook_pages": "112-121",
}

FORMULA_WORDS = ["a squared", "b squared", "c squared", "a squared plus b squared equals c squared",
                 "square root", "centimetre", "degrees"]

_RT_REVISE = {
    "en": "A right-angled triangle has one corner that is a perfect 'L' shape: exactly 90°. "
          "Pythagoras' theorem works only for these triangles.",
    "ta": "செங்கோண முக்கோணத்தில் ஒரு மூலை சரியாக 'L' வடிவில், அதாவது 90° ஆக இருக்கும். "
          "பிதாகரஸ் தேற்றம் இந்த முக்கோணங்களுக்கு மட்டுமே பொருந்தும்.",
}
_HYP_REVISE = {
    "en": "Find the 90° corner first. The side that does NOT touch that corner is the hypotenuse (c). "
          "It is always the longest side. In the ladder example, the ladder is the hypotenuse.",
    "ta": "முதலில் 90° மூலையைக் கண்டுபிடி. அந்த மூலையைத் தொடாத பக்கமே கர்ணம் (c). அதுவே எப்போதும் "
          "மிக நீளமான பக்கம். ஏணி உதாரணத்தில், ஏணிதான் கர்ணம்.",
}
_FORMULA_REVISE = {
    "en": "Square each short side, add them, and you get the square of the long side: "
          "3² + 4² = 9 + 16 = 25 = 5². Adding the sides directly (3 + 4 = 7) does not give 5.",
    "ta": "ஒவ்வொரு சிறிய பக்கத்தையும் வர்க்கம் செய்து கூட்டினால், நீளமான பக்கத்தின் வர்க்கம் கிடைக்கும்: "
          "3² + 4² = 9 + 16 = 25 = 5². பக்கங்களை நேரடியாகக் கூட்டினால் (3 + 4 = 7) 5 வராது.",
}
_MISSING_REVISE = {
    "en": "Looking for the longest side? Add the squares. Already know the longest side? Subtract: "
          "10² − 6² = 100 − 36 = 64, and √64 = 8.",
    "ta": "நீளமான பக்கத்தைத் தேடுகிறாயா? வர்க்கங்களைக் கூட்டு. நீளமான பக்கம் ஏற்கனவே தெரியுமா? கழி: "
          "10² − 6² = 100 − 36 = 64, √64 = 8.",
}
_TRIPLET_REVISE = {
    "en": "A triplet is three whole numbers where the two smaller squares add up to the biggest square. "
          "3, 4, 5 works because 9 + 16 = 25.",
    "ta": "மும்மை என்பது மூன்று முழு எண்கள்: சிறிய இரண்டின் வர்க்கங்களைக் கூட்டினால் பெரியதின் வர்க்கம் வரும். "
          "3, 4, 5 சரி, ஏனெனில் 9 + 16 = 25.",
}

RT_CUES = ["right angle", "right-angle", "right angled", "right-angled", "90 degree", "90°", "செங்கோண", "90 டிகிரி"]
HYP_CUES = ["hypotenuse", "கர்ணம்", "longest side", "நீளமான", "opposite", "எதிர்"]
FORMULA_CUES = ["a squared plus b squared", "a² + b²", "a^2 + b^2", "a2 + b2", "sum of the squares",
                "sum of squares", "squares-ஐ கூட்ட", "square-ஐ கூட்ட", "வர்க்கங்களின் கூடுதல்"]
MISSING_CUES = ["minus", "subtract", "கழி", "square root", "வர்க்கமூலம்", "missing side", "unknown side"]
TRIPLET_CUES = ["triplet", "3, 4, 5", "3 4 5", "5, 12, 13", "மும்மை"]

# a + b = c said without squares
A_PLUS_B_PATTERN = r"\ba\s*(\+|plus)\s*b\s*(=|equals?|is|சமம்)\s*c\b(?!\s*(squared|²|\^\s*2|square))"

CONCEPTS: list[dict] = [
    {
        "key": "right_triangle",
        "order": 1,
        "name": {"en": "Right-angled triangle", "ta": "செங்கோண முக்கோணம்"},
        "aliases": ["right-angled triangle", "right angle triangle", "right triangle", "90 degrees",
                    "செங்கோண முக்கோணம்", "செங்கோணம்"],
        "description": {"en": "A triangle with one angle of exactly 90°.",
                        "ta": "ஒரு கோணம் சரியாக 90° ஆக உள்ள முக்கோணம்."},
        "gap_phrase": {"en": "can't spot a right-angled triangle",
                       "ta": "செங்கோண முக்கோணத்தை அடையாளம் காணத் தெரியவில்லை"},
        "confusion_summary": {"en": "What makes a triangle right-angled?",
                              "ta": "செங்கோண முக்கோணம் என்றால் என்ன?"},
        "revise": _RT_REVISE,
        "follow_up": {"en": "Can Pythagoras' theorem be used on a triangle with angles 60°, 60° and 60°? Why?",
                      "ta": "60°, 60°, 60° கோணங்கள் உள்ள முக்கோணத்தில் பிதாகரஸ் தேற்றத்தைப் பயன்படுத்தலாமா? ஏன்?"},
        "cues": RT_CUES,
        "key_ideas": [
            {"key": "one_90_angle", "concept_key": "right_triangle",
             "text": {"en": "It has exactly one 90° angle", "ta": "அதில் ஒரு கோணம் 90°"},
             "cues": RT_CUES, "revise": _RT_REVISE},
            {"key": "legs_and_hypotenuse", "concept_key": "hypotenuse_identification",
             "text": {"en": "Its sides are two legs and the hypotenuse",
                      "ta": "அதன் பக்கங்கள்: இரண்டு சிறிய பக்கங்களும் கர்ணமும்"},
             "cues": ["legs", "base", "height", "hypotenuse", "கர்ணம்", "அடிப்பக்கம்"], "revise": _HYP_REVISE},
        ],
    },
    {
        "key": "hypotenuse_identification",
        "order": 2,
        "name": {"en": "Identifying the hypotenuse", "ta": "கர்ணத்தைக் கண்டறிதல்"},
        "aliases": ["hypotenuse", "longest side", "opposite the right angle", "கர்ணம்", "நீளமான பக்கம்"],
        "description": {"en": "The hypotenuse is the side opposite the right angle. It is always the longest side.",
                        "ta": "செங்கோணத்திற்கு எதிரே உள்ள பக்கமே கர்ணம். அதுவே எப்போதும் மிக நீளமான பக்கம்."},
        "gap_phrase": {"en": "don't know which side is the hypotenuse",
                       "ta": "எந்தப் பக்கம் கர்ணம் என்று தெரியவில்லை"},
        "confusion_summary": {"en": "Which side is the hypotenuse?", "ta": "எந்தப் பக்கம் கர்ணம்?"},
        "revise": _HYP_REVISE,
        "follow_up": {"en": "In a right triangle with sides 6, 8 and 10, which side is the hypotenuse, and how do you know?",
                      "ta": "6, 8, 10 பக்கங்கள் உள்ள செங்கோண முக்கோணத்தில் எது கர்ணம்? எப்படித் தெரியும்?"},
        "cues": HYP_CUES + ["ladder", "ஏணி", "which side", "எந்த side", "c-னு"],
        "key_ideas": [
            {"key": "opposite_right_angle", "concept_key": "hypotenuse_identification",
             "text": {"en": "The hypotenuse is opposite the right angle", "ta": "கர்ணம் செங்கோணத்திற்கு எதிரே இருக்கும்"},
             "cues": ["opposite", "எதிர்", "எதிரே", "எதிர்ல"], "revise": _HYP_REVISE},
            {"key": "longest_side", "concept_key": "hypotenuse_identification",
             "text": {"en": "It is the longest side", "ta": "அதுவே மிக நீளமான பக்கம்"},
             "cues": ["longest", "நீளமான", "biggest side", "பெரிய side"], "revise": _HYP_REVISE},
        ],
    },
    {
        "key": "pythagoras_formula",
        "order": 3,
        "name": {"en": "Pythagoras' theorem: a² + b² = c²", "ta": "பிதாகரஸ் தேற்றம்: a² + b² = c²"},
        "aliases": ["Pythagoras theorem", "Pythagoras", "a squared plus b squared equals c squared",
                    "a² + b² = c²", "பிதாகரஸ் தேற்றம்", "பிதாகரஸ்"],
        "description": {"en": "In a right-angled triangle, the square of the hypotenuse equals the sum of the "
                              "squares of the other two sides.",
                        "ta": "செங்கோண முக்கோணத்தில், கர்ணத்தின் வர்க்கம் மற்ற இரண்டு பக்கங்களின் வர்க்கங்களின் "
                              "கூடுதலுக்குச் சமம்."},
        "gap_phrase": {"en": "mix up the formula (add the sides instead of the squares)",
                       "ta": "சூத்திரத்தில் குழப்பம் (வர்க்கங்களுக்குப் பதில் பக்கங்களைக் கூட்டுகிறார்கள்)"},
        "confusion_summary": {"en": "Why do we add the squares and not the sides?",
                              "ta": "பக்கங்களை ஏன் கூட்டக் கூடாது, வர்க்கங்களை ஏன் கூட்ட வேண்டும்?"},
        "revise": _FORMULA_REVISE,
        "follow_up": {"en": "If a = 6 and b = 8, what is c? Show the squares.",
                      "ta": "a = 6, b = 8 என்றால் c என்ன? வர்க்கங்களைக் காட்டு."},
        "cues": FORMULA_CUES + ["pythagoras", "பிதாகரஸ்", "a plus b", "squared", "square"],
        "key_ideas": [
            {"key": "right_angled_triangle", "concept_key": "right_triangle",
             "label": {"en": "it works only for right-angled triangles", "ta": "இது செங்கோண முக்கோணத்திற்கு மட்டும்"},
             "text": {"en": "It works only for right-angled triangles",
                      "ta": "இது செங்கோண முக்கோணங்களுக்கு மட்டுமே பொருந்தும்"},
             "cues": RT_CUES, "revise": _RT_REVISE},
            {"key": "formula", "concept_key": "pythagoras_formula",
             "label": {"en": "a² + b² = c²", "ta": "a² + b² = c²"},
             "text": {"en": "a² + b² = c²: add the squares, not the sides",
                      "ta": "a² + b² = c²: பக்கங்களை அல்ல, வர்க்கங்களைக் கூட்ட வேண்டும்"},
             "cues": FORMULA_CUES, "misconception_patterns": [A_PLUS_B_PATTERN], "revise": _FORMULA_REVISE},
            {"key": "hypotenuse_is_c", "concept_key": "hypotenuse_identification",
             "label": {"en": "that c must be the hypotenuse (the longest side, opposite the right angle)",
                       "ta": "c என்பது கர்ணம் (செங்கோணத்திற்கு எதிரே உள்ள நீளமான பக்கம்)"},
             "text": {"en": "c must be the hypotenuse: the longest side, opposite the right angle",
                      "ta": "c என்பது கர்ணமாக இருக்க வேண்டும்: செங்கோணத்திற்கு எதிரே உள்ள நீளமான பக்கம்"},
             "cues": ["hypotenuse", "கர்ணம்", "longest side", "நீளமான"], "revise": _HYP_REVISE},
        ],
    },
    {
        "key": "finding_missing_side",
        "order": 4,
        "name": {"en": "Finding a missing side", "ta": "தெரியாத பக்கத்தைக் கண்டறிதல்"},
        "aliases": ["missing side", "unknown side", "square root", "c squared minus a squared", "வர்க்கமூலம்"],
        "description": {"en": "To find the hypotenuse, add the squares and take the square root. To find a "
                              "shorter side, subtract: b² = c² − a².",
                        "ta": "கர்ணத்தைக் கண்டுபிடிக்க வர்க்கங்களைக் கூட்டி வர்க்கமூலம் எடு. சிறிய பக்கத்தைக் "
                              "கண்டுபிடிக்க கழி: b² = c² − a²."},
        "gap_phrase": {"en": "can't find a missing side", "ta": "தெரியாத பக்கத்தைக் கண்டுபிடிக்கத் தெரியவில்லை"},
        "confusion_summary": {"en": "When do we add and when do we subtract?",
                              "ta": "எப்போது கூட்ட வேண்டும், எப்போது கழிக்க வேண்டும்?"},
        "revise": _MISSING_REVISE,
        "follow_up": {"en": "The hypotenuse is 13 cm and one side is 5 cm. Find the other side.",
                      "ta": "கர்ணம் 13 செ.மீ., ஒரு பக்கம் 5 செ.மீ. மற்ற பக்கத்தைக் கண்டுபிடி."},
        "cues": MISSING_CUES,
        "key_ideas": [
            {"key": "subtract_for_leg", "concept_key": "finding_missing_side",
             "text": {"en": "If the hypotenuse is known, subtract the squares",
                      "ta": "கர்ணம் தெரிந்தால் வர்க்கங்களைக் கழிக்க வேண்டும்"},
             "cues": ["minus", "subtract", "கழி"], "revise": _MISSING_REVISE},
            {"key": "square_root", "concept_key": "finding_missing_side",
             "text": {"en": "Take the square root at the end", "ta": "இறுதியில் வர்க்கமூலம் எடுக்க வேண்டும்"},
             "cues": ["square root", "root", "வர்க்கமூலம்", "√"], "revise": _MISSING_REVISE},
        ],
    },
    {
        "key": "pythagorean_triplets",
        "order": 5,
        "name": {"en": "Pythagorean triplets", "ta": "பிதாகரஸ் மும்மைகள்"},
        "aliases": ["Pythagorean triplets", "triplet", "3, 4, 5", "5, 12, 13", "பிதாகரஸ் மும்மைகள்", "மும்மை"],
        "description": {"en": "Three whole numbers that fit a² + b² = c², like (3, 4, 5) and (5, 12, 13).",
                        "ta": "a² + b² = c² ஐப் பூர்த்தி செய்யும் மூன்று முழு எண்கள், எ.கா. (3, 4, 5), (5, 12, 13)."},
        "gap_phrase": {"en": "don't recognise Pythagorean triplets",
                       "ta": "பிதாகரஸ் மும்மைகளை அடையாளம் காணத் தெரியவில்லை"},
        "confusion_summary": {"en": "What is a Pythagorean triplet?", "ta": "பிதாகரஸ் மும்மை என்றால் என்ன?"},
        "revise": _TRIPLET_REVISE,
        "follow_up": {"en": "Is (6, 8, 10) a Pythagorean triplet? Check it.",
                      "ta": "(6, 8, 10) ஒரு பிதாகரஸ் மும்மையா? சரிபார்."},
        "cues": TRIPLET_CUES,
        "key_ideas": [
            {"key": "triplet_definition", "concept_key": "pythagorean_triplets",
             "text": {"en": "Three whole numbers that satisfy a² + b² = c²",
                      "ta": "a² + b² = c² ஐப் பூர்த்தி செய்யும் மூன்று முழு எண்கள்"},
             "cues": TRIPLET_CUES, "revise": _TRIPLET_REVISE},
        ],
    },
]

# Curated notes for the mock structurer. `cues` locate the source segments in any transcript.
NOTES = {
    "title": {"en": "Pythagoras' theorem", "ta": "பிதாகரஸ் தேற்றம்"},
    "sections": [
        {
            "heading": {"en": "Right-angled triangle and the hypotenuse", "ta": "செங்கோண முக்கோணமும் கர்ணமும்"},
            "points": [
                {"id": "p1", "concept_keys": ["right_triangle"], "cues": ["right-angled triangle", "90 degree", "செங்கோண"],
                 "text": {"en": "A triangle with one angle of 90° is a right-angled triangle.",
                          "ta": "ஒரு கோணம் 90° ஆக உள்ள முக்கோணம் செங்கோண முக்கோணம் ஆகும்."}},
                {"id": "p2", "concept_keys": ["hypotenuse_identification", "right_triangle"], "cues": ["hypotenuse", "கர்ணம்", "legs"],
                 "text": {"en": "The side opposite the 90° angle is the hypotenuse. It is always the longest side. "
                                "The other two sides are the legs (base and height).",
                          "ta": "90° கோணத்திற்கு எதிரே உள்ள பக்கம் கர்ணம். அதுவே எப்போதும் மிக நீளமான பக்கம். "
                                "மற்ற இரண்டு பக்கங்கள் அடிப்பக்கமும் உயரமும் ஆகும்."}},
                {"id": "p3", "concept_keys": ["hypotenuse_identification"], "cues": ["ABC", "side AC", "board"],
                 "text": {"en": "In triangle ABC with ∠B = 90°, the hypotenuse is AC. The hypotenuse is never next to "
                                "the right angle.",
                          "ta": "முக்கோணம் ABC-யில் ∠B = 90° என்றால், கர்ணம் AC. கர்ணம் ஒருபோதும் செங்கோணத்தின் "
                                "அருகில் இருக்காது."}},
            ],
        },
        {
            "heading": {"en": "Pythagoras' theorem", "ta": "பிதாகரஸ் தேற்றம்"},
            "points": [
                {"id": "p4", "concept_keys": ["pythagoras_formula", "hypotenuse_identification"],
                 "cues": ["squared plus", "கூட்டுத்தொகை", "இங்க c தான்"],
                 "text": {"en": "In a right-angled triangle, the square of the hypotenuse equals the sum of the squares "
                                "of the other two sides: a² + b² = c², where c is the hypotenuse.",
                          "ta": "செங்கோண முக்கோணத்தில், கர்ணத்தின் வர்க்கம் மற்ற இரண்டு பக்கங்களின் வர்க்கங்களின் "
                                "கூடுதலுக்குச் சமம்: a² + b² = c². இங்கு c என்பது கர்ணம்."}},
                {"id": "p5", "concept_keys": ["pythagoras_formula"], "cues": ["mistake", "a plus b equals c", "தப்பு"],
                 "text": {"en": "Common mistake: a + b = c is wrong. Add the squares of the sides, not the sides.",
                          "ta": "பொதுவான தவறு: a + b = c என்பது தவறு. பக்கங்களை அல்ல, பக்கங்களின் வர்க்கங்களைக் "
                                "கூட்ட வேண்டும்."}},
            ],
        },
        {
            "heading": {"en": "Worked example and Pythagorean triplets", "ta": "எடுத்துக்காட்டும் பிதாகரஸ் மும்மைகளும்"},
            "points": [
                {"id": "p6", "concept_keys": ["pythagoras_formula", "finding_missing_side"],
                 "cues": ["3 centimetre", "16", "25"],
                 "text": {"en": "Base 3 cm, height 4 cm: 3² + 4² = 9 + 16 = 25, and √25 = 5, so the hypotenuse is 5 cm.",
                          "ta": "அடிப்பக்கம் 3 செ.மீ., உயரம் 4 செ.மீ.: 3² + 4² = 9 + 16 = 25, √25 = 5. எனவே கர்ணம் "
                                "5 செ.மீ."}},
                {"id": "p7", "concept_keys": ["pythagorean_triplets"], "cues": ["triplet", "மும்மை", "5, 12, 13"],
                 "text": {"en": "Whole numbers that fit a² + b² = c² are Pythagorean triplets, e.g. (3, 4, 5) and "
                                "(5, 12, 13): 25 + 144 = 169 = 13².",
                          "ta": "a² + b² = c² ஐப் பூர்த்தி செய்யும் முழு எண்கள் பிதாகரஸ் மும்மைகள். எ.கா. (3, 4, 5), "
                                "(5, 12, 13): 25 + 144 = 169 = 13²."}},
            ],
        },
        {
            "heading": {"en": "Finding a missing side", "ta": "தெரியாத பக்கத்தைக் கண்டறிதல்"},
            "points": [
                {"id": "p8", "concept_keys": ["finding_missing_side"], "cues": ["unknown side", "minus", "64"],
                 "text": {"en": "If the hypotenuse is known, subtract: hypotenuse 10 cm, one side 6 cm → "
                                "10² − 6² = 100 − 36 = 64, √64 = 8, so the other side is 8 cm.",
                          "ta": "கர்ணம் தெரிந்தால் கழிக்க வேண்டும்: கர்ணம் 10 செ.மீ., ஒரு பக்கம் 6 செ.மீ. → "
                                "10² − 6² = 100 − 36 = 64, √64 = 8. எனவே மற்ற பக்கம் 8 செ.மீ."}},
                {"id": "p9", "concept_keys": ["finding_missing_side"], "cues": ["கழிக்கணும்", "கூட்டணும்", "confuse"],
                 "text": {"en": "To find the hypotenuse, add the squares. To find a shorter side, subtract. "
                                "Don't mix them up.",
                          "ta": "கர்ணத்தைக் கண்டுபிடிக்க வர்க்கங்களைக் கூட்டு. சிறிய பக்கத்தைக் கண்டுபிடிக்க கழி. "
                                "இரண்டையும் குழப்பிக்கொள்ளாதே."}},
            ],
        },
        {
            "heading": {"en": "Real life: the ladder", "ta": "அன்றாட வாழ்க்கையில்: ஏணி"},
            "points": [
                {"id": "p10", "concept_keys": ["hypotenuse_identification", "finding_missing_side"],
                 "cues": ["ladder", "சுவர்"],
                 "text": {"en": "A ladder leaning on a wall makes a right-angled triangle, and the ladder is the "
                                "hypotenuse. Ladder 13 m, foot 5 m from the wall → height = √(169 − 25) = √144 = 12 m.",
                          "ta": "சுவரில் சாய்ந்த ஏணி ஒரு செங்கோண முக்கோணத்தை உருவாக்குகிறது; ஏணிதான் கர்ணம். ஏணி "
                                "13 மீ., அதன் அடி சுவரிலிருந்து 5 மீ. → உயரம் = √(169 − 25) = √144 = 12 மீ."}},
                {"id": "p11", "concept_keys": ["hypotenuse_identification"], "cues": ["shortcut", "longest side"],
                 "text": {"en": "Shortcut: the longest side is always the hypotenuse, so call it c, however the "
                                "triangle is drawn.",
                          "ta": "சுருக்கவழி: மிக நீளமான பக்கமே எப்போதும் கர்ணம்; முக்கோணம் எப்படி வரையப்பட்டாலும் "
                                "அதை c என்று எடுத்துக்கொள்."}},
            ],
        },
    ],
    "formulas": [
        {"latex": "a^2 + b^2 = c^2", "cues": ["squared plus"],
         "spoken": {"en": "a squared plus b squared equals c squared",
                    "ta": "a வர்க்கம் கூட்டல் b வர்க்கம் சமம் c வர்க்கம்"}},
        {"latex": "b = \\sqrt{c^2 - a^2}", "cues": ["minus"],
         "spoken": {"en": "b equals the square root of c squared minus a squared",
                    "ta": "b சமம் c வர்க்கம் கழித்தல் a வர்க்கத்தின் வர்க்கமூலம்"}},
    ],
    "key_terms": [
        {"term": {"en": "Hypotenuse", "ta": "கர்ணம்"},
         "definition": {"en": "The side opposite the right angle; the longest side.",
                        "ta": "செங்கோணத்திற்கு எதிரே உள்ள பக்கம்; மிக நீளமான பக்கம்."}},
        {"term": {"en": "Right-angled triangle", "ta": "செங்கோண முக்கோணம்"},
         "definition": {"en": "A triangle with one 90° angle.", "ta": "ஒரு கோணம் 90° ஆக உள்ள முக்கோணம்."}},
        {"term": {"en": "Pythagorean triplet", "ta": "பிதாகரஸ் மும்மை"},
         "definition": {"en": "Three whole numbers with a² + b² = c², e.g. 3, 4, 5.",
                        "ta": "a² + b² = c² ஆக உள்ள மூன்று முழு எண்கள், எ.கா. 3, 4, 5."}},
        {"term": {"en": "Square root", "ta": "வர்க்கமூலம்"},
         "definition": {"en": "The number that, multiplied by itself, gives the square: √25 = 5.",
                        "ta": "தன்னைத்தானே பெருக்கினால் அந்த வர்க்கம் வரும் எண்: √25 = 5."}},
    ],
    "homework": {"present": True, "cues": ["homework", "exercise 6.2"],
                 "text": {"en": "Exercise 6.2, questions 1 to 5. Submit by Friday.",
                          "ta": "பயிற்சி 6.2, கேள்விகள் 1 முதல் 5 வரை. வெள்ளிக்கிழமைக்குள் சமர்ப்பிக்கவும்."}},
    "voice_summary_script": {
        "en": "Hi! Here is today's maths class in two minutes. We learnt Pythagoras' theorem. It works only for a "
              "right-angled triangle, a triangle with one ninety degree angle. The side opposite that angle is "
              "the hypotenuse, and it is always the longest side. The theorem says: a squared plus b squared "
              "equals c squared, where c is the hypotenuse. Remember, we add the squares, not the sides. For "
              "example, if the two short sides are three and four, nine plus sixteen is twenty five, so the "
              "hypotenuse is five. Three, four, five is called a Pythagorean triplet. If you already know the "
              "hypotenuse, subtract instead: ten squared minus six squared is sixty four, so the other side is "
              "eight. Ma'am also showed a ladder leaning on a wall: the ladder is the hypotenuse. Your homework "
              "is exercise six point two, questions one to five, due Friday. The full notes are in your app.",
        "ta": "வணக்கம்! இன்றைய கணக்கு வகுப்பை இரண்டு நிமிடத்தில் கேளுங்கள். இன்று நாம் பிதாகரஸ் தேற்றம் "
              "கற்றோம். இது செங்கோண முக்கோணத்திற்கு மட்டுமே பொருந்தும், அதாவது ஒரு கோணம் தொண்ணூறு டிகிரி "
              "உள்ள முக்கோணம். அந்தக் கோணத்திற்கு எதிரே உள்ள பக்கம் கர்ணம், அதுவே எப்போதும் மிக நீளமான பக்கம். "
              "தேற்றம் சொல்வது: a வர்க்கம் கூட்டல் b வர்க்கம் சமம் c வர்க்கம், இங்கு c என்பது கர்ணம். "
              "நினைவில் வை, பக்கங்களை அல்ல, வர்க்கங்களைத்தான் கூட்ட வேண்டும். உதாரணமாக, இரண்டு சிறிய "
              "பக்கங்கள் மூன்றும் நான்கும் என்றால், ஒன்பதும் பதினாறும் சேர்த்து இருபத்தைந்து, எனவே கர்ணம் ஐந்து. "
              "மூன்று, நான்கு, ஐந்து என்பது ஒரு பிதாகரஸ் மும்மை. கர்ணம் ஏற்கனவே தெரிந்தால் கழிக்க வேண்டும். "
              "ஏணி உதாரணத்தில் ஏணிதான் கர்ணம். வீட்டுப்பாடம்: பயிற்சி ஆறு புள்ளி இரண்டு, கேள்விகள் ஒன்று முதல் "
              "ஐந்து வரை, வெள்ளிக்கிழமைக்குள். முழு குறிப்புகளும் உங்கள் செயலியில் உள்ளன.",
    },
    "parent_line": {
        "en": "Today in maths, Class 8B learnt Pythagoras' theorem. Ask {child}: which side of a right-angled "
              "triangle is the longest?",
        "ta": "இன்று கணக்கு வகுப்பில் 8B மாணவர்கள் பிதாகரஸ் தேற்றம் கற்றார்கள். {child}-இடம் கேளுங்கள்: "
              "செங்கோண முக்கோணத்தில் எந்தப் பக்கம் மிக நீளமானது?",
    },
}

# Bilingual question bank for the mock quiz maker (answer_index 0 here; the mock shuffles).
QUESTION_BANK: list[dict] = [
    {"concept_key": "right_triangle", "difficulty": "easy",
     "prompt": {"en": "A triangle has angles 90°, 60° and 30°. What kind of triangle is it?",
                "ta": "ஒரு முக்கோணத்தின் கோணங்கள் 90°, 60°, 30°. இது எந்த வகை முக்கோணம்?"},
     "options": [{"en": "Right-angled", "ta": "செங்கோண முக்கோணம்"}, {"en": "Equilateral", "ta": "சமபக்க முக்கோணம்"},
                 {"en": "Obtuse-angled", "ta": "விரிகோண முக்கோணம்"}, {"en": "Isosceles", "ta": "இருசமபக்க முக்கோணம்"}],
     "explanation": {"en": "It has a 90° angle, so it is right-angled.",
                     "ta": "இதில் 90° கோணம் உள்ளது, எனவே இது செங்கோண முக்கோணம்."}},
    {"concept_key": "hypotenuse_identification", "difficulty": "easy",
     "prompt": {"en": "In a right-angled triangle, the hypotenuse is…", "ta": "செங்கோண முக்கோணத்தில் கர்ணம் என்பது…"},
     "options": [{"en": "the side opposite the right angle", "ta": "செங்கோணத்திற்கு எதிரே உள்ள பக்கம்"},
                 {"en": "the shortest side", "ta": "மிகச் சிறிய பக்கம்"},
                 {"en": "the side next to the right angle", "ta": "செங்கோணத்தின் அருகில் உள்ள பக்கம்"},
                 {"en": "always the base", "ta": "எப்போதும் அடிப்பக்கம்"}],
     "explanation": {"en": "The hypotenuse is opposite the 90° angle and is the longest side.",
                     "ta": "கர்ணம் 90° கோணத்திற்கு எதிரே இருக்கும்; அதுவே மிக நீளமான பக்கம்."}},
    {"concept_key": "hypotenuse_identification", "difficulty": "hard",
     "prompt": {"en": "In triangle PQR, ∠Q = 90°. Which side is the hypotenuse?",
                "ta": "முக்கோணம் PQR-இல் ∠Q = 90°. எந்தப் பக்கம் கர்ணம்?"},
     "options": [{"en": "PR", "ta": "PR"}, {"en": "PQ", "ta": "PQ"}, {"en": "QR", "ta": "QR"},
                 {"en": "None of them", "ta": "எதுவுமில்லை"}],
     "explanation": {"en": "PR is the only side that does not touch Q, the right angle.",
                     "ta": "செங்கோணம் Q-ஐத் தொடாத ஒரே பக்கம் PR."}},
    {"concept_key": "hypotenuse_identification", "difficulty": "medium",
     "prompt": {"en": "A right triangle has sides 6 cm, 8 cm and 10 cm. Which one is the hypotenuse?",
                "ta": "ஒரு செங்கோண முக்கோணத்தின் பக்கங்கள் 6 செ.மீ., 8 செ.மீ., 10 செ.மீ. எது கர்ணம்?"},
     "options": [{"en": "10 cm", "ta": "10 செ.மீ."}, {"en": "8 cm", "ta": "8 செ.மீ."}, {"en": "6 cm", "ta": "6 செ.மீ."},
                 {"en": "Can't tell", "ta": "சொல்ல முடியாது"}],
     "explanation": {"en": "The hypotenuse is always the longest side: 10 cm.",
                     "ta": "கர்ணமே எப்போதும் மிக நீளமான பக்கம்: 10 செ.மீ."}},
    {"concept_key": "pythagoras_formula", "difficulty": "easy",
     "prompt": {"en": "Which is Pythagoras' theorem? (c is the hypotenuse)",
                "ta": "பிதாகரஸ் தேற்றம் எது? (c = கர்ணம்)"},
     "options": [{"en": "a² + b² = c²", "ta": "a² + b² = c²"}, {"en": "a + b = c", "ta": "a + b = c"},
                 {"en": "a² − b² = c²", "ta": "a² − b² = c²"}, {"en": "a × b = c", "ta": "a × b = c"}],
     "explanation": {"en": "The square of the hypotenuse equals the sum of the squares of the other two sides.",
                     "ta": "கர்ணத்தின் வர்க்கம் மற்ற இரண்டு பக்கங்களின் வர்க்கங்களின் கூடுதலுக்குச் சமம்."}},
    {"concept_key": "pythagoras_formula", "difficulty": "hard",
     "prompt": {"en": "The two shorter sides are 6 cm and 8 cm. Find the hypotenuse.",
                "ta": "இரண்டு சிறிய பக்கங்கள் 6 செ.மீ., 8 செ.மீ. கர்ணத்தைக் கண்டுபிடி."},
     "options": [{"en": "10 cm", "ta": "10 செ.மீ."}, {"en": "14 cm", "ta": "14 செ.மீ."}, {"en": "12 cm", "ta": "12 செ.மீ."},
                 {"en": "48 cm", "ta": "48 செ.மீ."}],
     "explanation": {"en": "6² + 8² = 36 + 64 = 100, and √100 = 10.", "ta": "6² + 8² = 36 + 64 = 100, √100 = 10."}},
    {"concept_key": "pythagoras_formula", "difficulty": "medium",
     "prompt": {"en": "Ravi says a + b = c. For sides 3 and 4 he gets 7. What is the correct hypotenuse?",
                "ta": "ரவி a + b = c என்கிறான். 3, 4 பக்கங்களுக்கு 7 என்கிறான். சரியான கர்ணம் எது?"},
     "options": [{"en": "5", "ta": "5"}, {"en": "7", "ta": "7"}, {"en": "12", "ta": "12"}, {"en": "25", "ta": "25"}],
     "explanation": {"en": "3² + 4² = 25 and √25 = 5. Adding the sides is the mistake.",
                     "ta": "3² + 4² = 25, √25 = 5. பக்கங்களைக் கூட்டுவதுதான் தவறு."}},
    {"concept_key": "finding_missing_side", "difficulty": "hard",
     "prompt": {"en": "The hypotenuse is 13 cm and one side is 5 cm. Find the other side.",
                "ta": "கர்ணம் 13 செ.மீ., ஒரு பக்கம் 5 செ.மீ. மற்ற பக்கத்தைக் கண்டுபிடி."},
     "options": [{"en": "12 cm", "ta": "12 செ.மீ."}, {"en": "8 cm", "ta": "8 செ.மீ."}, {"en": "18 cm", "ta": "18 செ.மீ."},
                 {"en": "14 cm", "ta": "14 செ.மீ."}],
     "explanation": {"en": "13² − 5² = 169 − 25 = 144, and √144 = 12.", "ta": "13² − 5² = 169 − 25 = 144, √144 = 12."}},
    {"concept_key": "finding_missing_side", "difficulty": "hard",
     "prompt": {"en": "A 10 m ladder leans on a wall with its foot 6 m from the wall. How high does it reach?",
                "ta": "10 மீ. ஏணி சுவரில் சாய்ந்துள்ளது; அதன் அடி சுவரிலிருந்து 6 மீ. தூரம். ஏணி எவ்வளவு உயரம் எட்டும்?"},
     "options": [{"en": "8 m", "ta": "8 மீ."}, {"en": "4 m", "ta": "4 மீ."}, {"en": "16 m", "ta": "16 மீ."},
                 {"en": "12 m", "ta": "12 மீ."}],
     "explanation": {"en": "The ladder is the hypotenuse: 10² − 6² = 64, √64 = 8.",
                     "ta": "ஏணிதான் கர்ணம்: 10² − 6² = 64, √64 = 8."}},
    {"concept_key": "finding_missing_side", "difficulty": "medium",
     "prompt": {"en": "You know the hypotenuse and want a shorter side. You should…",
                "ta": "கர்ணம் தெரியும், சிறிய பக்கம் வேண்டும். நீ செய்ய வேண்டியது…"},
     "options": [{"en": "subtract the squares", "ta": "வர்க்கங்களைக் கழிக்க வேண்டும்"},
                 {"en": "add the squares", "ta": "வர்க்கங்களைக் கூட்ட வேண்டும்"},
                 {"en": "add the sides", "ta": "பக்கங்களைக் கூட்ட வேண்டும்"},
                 {"en": "multiply the sides", "ta": "பக்கங்களைப் பெருக்க வேண்டும்"}],
     "explanation": {"en": "b² = c² − a²: subtract, then take the square root.",
                     "ta": "b² = c² − a²: கழித்து, பின் வர்க்கமூலம் எடு."}},
    {"concept_key": "pythagorean_triplets", "difficulty": "easy",
     "prompt": {"en": "Which of these is a Pythagorean triplet?", "ta": "இவற்றில் எது பிதாகரஸ் மும்மை?"},
     "options": [{"en": "(3, 4, 5)", "ta": "(3, 4, 5)"}, {"en": "(2, 3, 4)", "ta": "(2, 3, 4)"},
                 {"en": "(4, 5, 6)", "ta": "(4, 5, 6)"}, {"en": "(1, 2, 3)", "ta": "(1, 2, 3)"}],
     "explanation": {"en": "9 + 16 = 25, so (3, 4, 5) fits a² + b² = c².",
                     "ta": "9 + 16 = 25, எனவே (3, 4, 5) a² + b² = c² ஐப் பூர்த்தி செய்கிறது."}},
    {"concept_key": "pythagorean_triplets", "difficulty": "medium",
     "prompt": {"en": "Is (5, 12, 13) a Pythagorean triplet?", "ta": "(5, 12, 13) ஒரு பிதாகரஸ் மும்மையா?"},
     "options": [{"en": "Yes: 25 + 144 = 169", "ta": "ஆம்: 25 + 144 = 169"},
                 {"en": "No: 5 + 12 ≠ 13", "ta": "இல்லை: 5 + 12 ≠ 13"},
                 {"en": "No: 13 is odd", "ta": "இல்லை: 13 ஒற்றைப்படை எண்"},
                 {"en": "Yes: 5 + 12 = 17", "ta": "ஆம்: 5 + 12 = 17"}],
     "explanation": {"en": "5² + 12² = 25 + 144 = 169 = 13².", "ta": "5² + 12² = 25 + 144 = 169 = 13²."}},
]

CIRCULAR_PTM = {
    "match": ["parent-teacher", "parent teacher", "ptm", "report card"],
    "title": {"en": "Parent-teacher meeting this Saturday", "ta": "இந்த சனிக்கிழமை பெற்றோர்-ஆசிரியர் கூட்டம்",
              "hi": "इस शनिवार अभिभावक-शिक्षक बैठक"},
    "text": {
        "en": "Dear parents, the parent-teacher meeting for Classes 6 to 10 is this Saturday, 5 December, from 10 am "
              "to 1 pm in the school hall. Please bring your child's report card. Sports day practice starts next Monday.",
        "ta": "அன்புள்ள பெற்றோர்களே, 6 முதல் 10 ஆம் வகுப்பு வரையிலான பெற்றோர்-ஆசிரியர் கூட்டம் இந்த சனிக்கிழமை, "
              "டிசம்பர் 5 அன்று, காலை 10 மணி முதல் மதியம் 1 மணி வரை பள்ளி அரங்கத்தில் நடைபெறும். உங்கள் "
              "குழந்தையின் மதிப்பெண் அட்டையைக் கொண்டு வாருங்கள். விளையாட்டு தினப் பயிற்சி அடுத்த திங்கள்கிழமை தொடங்குகிறது.",
        "hi": "प्रिय अभिभावकों, कक्षा 6 से 10 की अभिभावक-शिक्षक बैठक इस शनिवार, 5 दिसंबर को सुबह 10 बजे से दोपहर "
              "1 बजे तक स्कूल हॉल में होगी। कृपया अपने बच्चे का रिपोर्ट कार्ड साथ लाएँ। खेल दिवस का अभ्यास अगले "
              "सोमवार से शुरू होगा।",
    },
}

"""School life for the demo LMS: subject chapters, weekly timetable, attendance history, homework,
unit tests / exams with marks, and seeded notes for other subjects (fixtures/seed_notes/*.json)."""

from __future__ import annotations

import json
import random
from datetime import timedelta
from typing import Any

from sqlalchemy import insert
from sqlmodel import Session

from app.config import FIXTURES_DIR
from app.models import (
    Assessment,
    Attendance,
    Chapter,
    Concept,
    Homework,
    HomeworkStatus,
    Lecture,
    Mark,
    Note,
    Section,
    TimetableSlot,
    User,
    uid,
)
from app.school import BELL, at, school_date, school_days_back

S = ["maths", "science", "english", "tamil", "social"]
# 8B's week (indices into S); Maths is always period 4 so the demo clock can anchor on it.
WEEK_8B = [
    [2, 1, 3, 0, 4, 1, 2, 3],
    [1, 2, 4, 0, 3, 4, 1, 2],
    [3, 4, 2, 0, 1, 2, 3, 4],
    [2, 3, 1, 0, 4, 1, 2, 3],
    [4, 1, 2, 0, 3, 1, 4, 2],
    [1, 3, 4, 0, 2, 3, 1, 4],
]
SECTION_OFFSET = {"8B": 0, "8A": 1, "8C": 2}  # shift keeps every period clash-free for teachers

OTHER_CHAPTERS: dict[str, dict[str, Any]] = {
    "science": {"number": 10, "title": {"en": "Light: Reflection", "ta": "ஒளி: எதிரொளிப்பு"}, "pages": "142-158",
                "concepts": [("laws_of_reflection", {"en": "Laws of reflection", "ta": "எதிரொளிப்பு விதிகள்"},
                              ["angle of incidence", "angle of reflection", "படுகோணம்", "எதிரொளிப்புக் கோணம்"]),
                             ("plane_mirror_image", {"en": "Image in a plane mirror", "ta": "சமதள ஆடியில் பிம்பம்"},
                              ["plane mirror", "virtual image", "lateral inversion", "சமதள ஆடி"])]},
    "english": {"number": 3, "title": {"en": "Grammar: Simple past tense", "ta": "இலக்கணம்: இறந்த காலம்"},
                "pages": "46-53",
                "concepts": [("past_tense_regular", {"en": "Regular verbs (-ed)", "ta": "ஒழுங்கு வினைகள் (-ed)"},
                              ["walked", "played", "-ed"]),
                             ("past_tense_irregular", {"en": "Irregular verbs", "ta": "ஒழுங்கற்ற வினைகள்"},
                              ["went", "ate", "wrote", "irregular"])]},
    "tamil": {"number": 4, "title": {"en": "Grammar: Case markers (Vetrumai)", "ta": "இலக்கணம்: வேற்றுமை"},
              "pages": "61-70",
              "concepts": [("vetrumai_urubu", {"en": "Case suffixes", "ta": "வேற்றுமை உருபுகள்"},
                            ["ஐ", "ஆல்", "கு", "இன்", "அது", "கண்", "வேற்றுமை"])]},
    "social": {"number": 2, "title": {"en": "Resources and their types", "ta": "வளங்களும் அவற்றின் வகைகளும்"},
               "pages": "22-35",
               "concepts": [("renewable", {"en": "Renewable resources", "ta": "புதுப்பிக்கத்தக்க வளங்கள்"},
                             ["solar", "wind", "renewable", "புதுப்பிக்கத்தக்க"]),
                            ("non_renewable", {"en": "Non-renewable resources", "ta": "புதுப்பிக்க இயலாத வளங்கள்"},
                             ["coal", "petroleum", "non-renewable", "நிலக்கரி"])]},
}

HOMEWORK = [  # subject, days from today for due, text, share done
    ("maths", -1, {"en": "Exercise 6.1, questions 1 to 6.", "ta": "பயிற்சி 6.1, கேள்விகள் 1 முதல் 6 வரை."}, 0.85),
    ("science", 1, {"en": "Draw the ray diagram for reflection in a plane mirror and label the angles.",
                    "ta": "சமதள ஆடியில் எதிரொளிப்புக்கான கதிர் வரைபடம் வரைந்து கோணங்களைக் குறிக்கவும்."}, 0.5),
    ("english", 2, {"en": "Write five sentences about your weekend in the simple past tense.",
                    "ta": "உங்கள் வார இறுதியைப் பற்றி இறந்த காலத்தில் ஐந்து வாக்கியங்கள் எழுதுக."}, 0.2),
    ("tamil", 3, {"en": "Write ten examples using the eight case markers.", "ta": "எட்டு வேற்றுமை உருபுகளுக்கும் பத்து எடுத்துக்காட்டுகள் எழுதுக."}, 0.1),
    ("social", 0, {"en": "List five renewable and five non-renewable resources found in Tamil Nadu.",
                   "ta": "தமிழ்நாட்டில் உள்ள ஐந்து புதுப்பிக்கத்தக்க, ஐந்து புதுப்பிக்க இயலாத வளங்களைப் பட்டியலிடுக."}, 0.4),
]
ASSESSMENTS = [  # title, kind, max, days ago
    ("Quarterly Exam", "exam", 100, 42),
    ("Unit Test 1", "unit_test", 25, 21),
    ("Unit Test 2", "unit_test", 25, 7),
]
# persona ability (0..1), the rest are random
ABILITY = {"Kavya": 0.86, "Arjun": 0.72, "Rahul": 0.78, "Ravi": 0.55, "Meena": 0.6, "Divya": 0.68}
ABSENT_DAYS = {"Ravi": 3, "Meena": 2, "Divya": 1}


def add_school_life(session: Session, sections: dict[str, Section], teachers: dict[str, User],
                    students_by_section: dict[str, list[User]], maths_chapter: Chapter) -> dict[str, Any]:
    rng = random.Random(7)
    today = school_date()
    chapters = {"maths": maths_chapter}
    for subj, spec in OTHER_CHAPTERS.items():
        ch = Chapter(board="state", grade=8, subject=subj, number=spec["number"], title=spec["title"],
                     textbook_pages=spec["pages"])
        session.add(ch)
        chapters[subj] = ch
        for i, (key, name, aliases) in enumerate(spec["concepts"]):
            session.add(Concept(chapter_id=ch.id, key=key, order=i + 1, name=name, aliases=aliases, cues=aliases,
                                description=name, gap_phrase={"en": f"are unsure about {name['en'].lower()}",
                                                              "ta": f"{name['ta']} பற்றி தெளிவில்லை"},
                                confusion_summary={"en": f"What is {name['en'].lower()}?", "ta": f"{name['ta']} என்றால் என்ன?"},
                                revise=name, follow_up={"en": f"Give one example of {name['en'].lower()}.",
                                                        "ta": f"{name['ta']} ஒரு உதாரணம் சொல்."}))

    # ---- weekly timetable for every section -----------------------------------------------------
    slots_8b: dict[tuple[int, int], TimetableSlot] = {}
    for sec_name, sec in sections.items():
        off = SECTION_OFFSET.get(sec_name, 0)
        for day, row in enumerate(WEEK_8B):
            for (period, start, end), idx in zip(BELL, row, strict=True):
                subj = S[(idx + off) % len(S)]
                slot = TimetableSlot(section_id=sec.id, day=day, period=period, start=start, end=end, subject=subj,
                                     teacher_id=teachers[subj].id)
                session.add(slot)
                if sec_name == "8B":
                    slots_8b[(day, period)] = slot

    # ---- 12 school days of period-wise attendance for 8B -------------------------------------------
    sec8b = sections["8B"]
    kids = students_by_section["8B"]
    days = school_days_back(12, today)
    absent_on: dict[str, set[str]] = {}
    for s in kids:
        n = ABSENT_DAYS.get(s.first_name, 1 if rng.random() < 0.25 else 0)
        absent_on[s.id] = {d.isoformat() for d in rng.sample(days, n)} if n else set()
    rows = []
    for d in days:
        row = WEEK_8B[d.weekday()]
        for (period, _s, _e), idx in zip(BELL, row, strict=True):
            subj = S[idx]
            for s in kids:
                absent = d.isoformat() in absent_on[s.id] or rng.random() < 0.005
                rows.append({"id": uid(), "lecture_id": None, "student_id": s.id, "section_id": sec8b.id,
                             "date": d.isoformat(), "subject": subj, "period": period,
                             "status": "absent" if absent else "present", "source": "seed"})
    session.execute(insert(Attendance), rows)

    # ---- homework ------------------------------------------------------------------------------------
    for subj, due_in, text, share in HOMEWORK:
        hw = Homework(section_id=sec8b.id, subject=subj, teacher_id=teachers[subj].id, text=text,
                      due_date=(today + timedelta(days=due_in)).isoformat(), source="form",
                      created_at=at(today - timedelta(days=2 if due_in <= 0 else 1), "15:00"))
        session.add(hw)
        for s in kids:
            done = rng.random() < share
            if s.first_name == "Kavya":
                done = due_in <= 1
            if s.first_name == "Arjun":
                done = due_in < 0
            if done:
                session.add(HomeworkStatus(homework_id=hw.id, student_id=s.id, done_at=at(today - timedelta(days=1), "19:30")))

    # ---- assessments with marks -------------------------------------------------------------------------
    ability = {s.id: ABILITY.get(s.first_name, rng.uniform(0.45, 0.95)) for s in kids}
    for title, kind, max_marks, ago in ASSESSMENTS:
        for subj in S:
            a = Assessment(section_id=sec8b.id, subject=subj, title=title, kind=kind, max_marks=max_marks,
                           date=(today - timedelta(days=ago)).isoformat(), created_by=teachers[subj].id)
            session.add(a)
            bias = rng.uniform(-0.08, 0.08)
            for s in kids:
                score = max(0.15, min(1.0, ability[s.id] + bias + rng.gauss(0, 0.07)))
                session.add(Mark(assessment_id=a.id, student_id=s.id, marks=round(score * max_marks * 2) / 2))

    # ---- earlier notes in other subjects (generated once with the real LLM, stored as fixtures) ----------
    seeded_notes = 0
    notes_dir = FIXTURES_DIR / "seed_notes"
    if notes_dir.exists():
        for i, f in enumerate(sorted(notes_dir.glob("*.json"))):
            data = json.loads(f.read_text(encoding="utf-8"))
            subj = data["subject"]
            d = days[-1 - (i % 3)]
            period = next((p for (dd, p), sl in slots_8b.items() if dd == d.weekday() and sl.subject == subj), 2)
            start = at(d, BELL[period - 1][1])
            lec = Lecture(section_id=sec8b.id, teacher_id=teachers[subj].id, subject=subj, chapter_id=chapters[subj].id,
                          status="published", started_at=start, ended_at=start + timedelta(minutes=40),
                          published_at=start + timedelta(minutes=41), date=d.isoformat(),
                          slot_id=slots_8b.get((d.weekday(), period)).id if slots_8b.get((d.weekday(), period)) else None)
            session.add(lec)
            content = data["content"]
            content["chapter"] = {"id": chapters[subj].id, "title": chapters[subj].title,
                                  "textbook_pages": chapters[subj].textbook_pages}
            session.add(Note(lecture_id=lec.id, langs=content.get("langs", ["ta", "en"]), content=content,
                             status="published", published_at=lec.published_at, llm_provider=data.get("provider", "seed")))
            seeded_notes += 1
    session.commit()
    return {"chapters": {k: v.id for k, v in chapters.items()}, "seeded_notes": seeded_notes,
            "attendance_rows": len(rows)}

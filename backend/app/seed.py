"""Demo seed: one school, Class 8B (40 students incl. Arjun and Kavya, with parents), the
Pythagoras chapter. `full=True` adds a published "yesterday" lecture, synthetic quiz history
(so the dashboard looks real) and two more sections with this week's doubt clusters (admin trends)."""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Any

from sqlmodel import Session, SQLModel

from app.config import get_settings
from app.content import pythagoras as content
from app.db import get_engine, utcnow
from app.models import (
    Chapter,
    Concept,
    ConceptEvidence,
    DoubtCluster,
    Lecture,
    Note,
    School,
    Section,
    User,
)
from app.school import demo_shift_for_now, hash_password, school_date
from app.seed_school import add_school_life

STUDENTS_8B = [
    # (first, last, lang, parent_first, relation, parent_lang)
    ("Kavya", "Selvam", "ta", "Selvi", "Amma", "ta"),
    ("Arjun", "Kumar", "ta", "Murugan", "Appa", "ta"),
    ("Ravi", "Shankar", "ta", "Lakshmanan", "Appa", "ta"),
    ("Meena", "Raj", "ta", "Valli", "Amma", "ta"),
    ("Divya", "Prakash", "ta", "Prakash", "Appa", "ta"),
    ("Rahul", "Sharma", "en", "Sunita", "Mother", "hi"),
    ("Aadhya", "Nair", "en", "Rekha", "Mother", "en"),
    ("Bharath", "Kannan", "ta", "Kannan", "Appa", "ta"),
    ("Charan", "Velu", "ta", "Velu", "Appa", "ta"),
    ("Deepika", "Mohan", "ta", "Shanthi", "Amma", "ta"),
    ("Eswar", "Rajan", "ta", "Rajan", "Appa", "ta"),
    ("Fathima", "Begum", "ta", "Ayesha", "Amma", "ta"),
    ("Ganesh", "Murthy", "ta", "Murthy", "Appa", "ta"),
    ("Harini", "Sekar", "ta", "Kalaivani", "Amma", "ta"),
    ("Ilakkiya", "Durai", "ta", "Durai", "Appa", "ta"),
    ("Jeeva", "Anand", "ta", "Anand", "Appa", "ta"),
    ("Karthik", "Subramani", "ta", "Subramani", "Appa", "ta"),
    ("Lavanya", "Ganesan", "ta", "Mala", "Amma", "ta"),
    ("Madhan", "Raju", "ta", "Raju", "Appa", "ta"),
    ("Nandhini", "Bala", "ta", "Bala", "Appa", "ta"),
    ("Pooja", "Venkat", "ta", "Geetha", "Amma", "ta"),
    ("Priya", "Arumugam", "ta", "Arumugam", "Appa", "ta"),
    ("Sakthi", "Vel", "ta", "Muthu", "Appa", "ta"),
    ("Sangeetha", "Ravi", "ta", "Jaya", "Amma", "ta"),
    ("Surya", "Prakasam", "ta", "Prakasam", "Appa", "ta"),
    ("Tamilselvi", "Mani", "ta", "Mani", "Appa", "ta"),
    ("Uma", "Shankar", "ta", "Kamala", "Amma", "ta"),
    ("Vasanth", "Kumar", "ta", "Kumar", "Appa", "ta"),
    ("Vignesh", "Raman", "ta", "Raman", "Appa", "ta"),
    ("Yamini", "Siva", "ta", "Siva", "Appa", "ta"),
    ("Yuvan", "Karthi", "ta", "Karthi", "Appa", "ta"),
    ("Abdul", "Rahman", "ta", "Rahman", "Appa", "ta"),
    ("Anitha", "Pandian", "ta", "Pandian", "Appa", "ta"),
    ("Balaji", "Srinivasan", "en", "Srinivasan", "Father", "en"),
    ("Dhanush", "Ilango", "ta", "Ilango", "Appa", "ta"),
    ("Gokul", "Natarajan", "ta", "Natarajan", "Appa", "ta"),
    ("Hema", "Chandran", "ta", "Chandran", "Appa", "ta"),
    ("Iniya", "Vasan", "ta", "Vasan", "Appa", "ta"),
    ("Keerthana", "Moorthy", "ta", "Moorthy", "Appa", "ta"),
    ("Naveen", "Joseph", "en", "Mary", "Mother", "en"),
]
PERSONAS = {"Kavya": "kavya", "Arjun": "arjun"}
# First names in Tamil / Hindi script so Tamil and Hindi voice notes pronounce them naturally.
LOCAL_NAMES = {
    "Kavya": "கவ்யா", "Arjun": "அர்ஜுன்", "Ravi": "ரவி", "Meena": "மீனா", "Divya": "திவ்யா", "Rahul": "ராகுல்",
    "Aadhya": "ஆத்யா", "Bharath": "பரத்", "Charan": "சரண்", "Deepika": "தீபிகா", "Eswar": "ஈஸ்வர்",
    "Fathima": "பாத்திமா", "Ganesh": "கணேஷ்", "Harini": "ஹரிணி", "Ilakkiya": "இலக்கியா", "Jeeva": "ஜீவா",
    "Karthik": "கார்த்திக்", "Lavanya": "லாவண்யா", "Madhan": "மதன்", "Nandhini": "நந்தினி", "Pooja": "பூஜா",
    "Priya": "பிரியா", "Sakthi": "சக்தி", "Sangeetha": "சங்கீதா", "Surya": "சூர்யா", "Tamilselvi": "தமிழ்செல்வி",
    "Uma": "உமா", "Vasanth": "வசந்த்", "Vignesh": "விக்னேஷ்", "Yamini": "யாமினி", "Yuvan": "யுவன்",
    "Abdul": "அப்துல்", "Anitha": "அனிதா", "Balaji": "பாலாஜி", "Dhanush": "தனுஷ்", "Gokul": "கோகுல்",
    "Hema": "ஹேமா", "Iniya": "இனியா", "Keerthana": "கீர்த்தனா", "Naveen": "நவீன்",
}
HINDI_NAMES = {"Rahul": "राहुल"}
PARENT_PERSONAS = {"Murugan": "arjun_father", "Selvi": "kavya_mother", "Sunita": "rahul_mother"}
OTHER_SECTIONS = [("8A", 30, ["ta", "en"]), ("8C", 28, ["en", "ta"])]
# subject teachers: (first, last, staff id, subject, class-teacher-of)
STAFF = [("Lakshmi", "Raman", "T101", "maths", "8B"), ("Suresh", "Babu", "T102", "science", "8A"),
         ("Anita", "Joseph", "T103", "english", "8C"), ("Kalaiselvi", "Ramasamy", "T104", "tamil", None),
         ("Prakash", "Mani", "T105", "social", None)]
DEMO_PASSWORD = "demo123"
EXTRA_NAMES = ["Akash", "Bhavani", "Chitra", "Dinesh", "Elango", "Gayathri", "Hari", "Indhu", "Jagan", "Kala",
               "Logesh", "Mithra", "Nithya", "Oviya", "Prabhu", "Ramya", "Saravanan", "Thenmozhi", "Udhay",
               "Vijay", "Yazhini", "Aravind", "Brinda", "Dharani", "Esakki", "Gowtham", "Janani", "Kishore",
               "Monika", "Pradeep"]
EXTRA_SURNAMES = ["Kumar", "Devi", "Raj", "Selvan", "Priya", "Murugan", "Rani", "Babu", "Lakshmi", "Pandi"]

# Target latest-miss counts in 8B for the 38 non-persona students (Kavya's live miss makes hypotenuse 12/40).
MISS_TARGETS = {"hypotenuse_identification": 11, "finding_missing_side": 9, "pythagoras_formula": 6,
                "pythagorean_triplets": 4, "right_triangle": 2}


def reset(full: bool = True) -> dict[str, Any]:
    engine = get_engine()
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        return seed(session, full=full)


def seed(session: Session, full: bool = True) -> dict[str, Any]:
    rng = random.Random(42)
    now = utcnow()
    school = School(name="Government High School, Thirumalai Nagar", board="state", city="Tiruvallur")
    session.add(school)
    sec = Section(school_id=school.id, name="8B", grade=8, lecture_langs=["ta", "en"])
    session.add(sec)
    ch = Chapter(**content.CHAPTER)
    session.add(ch)
    concepts = []
    for c in content.CONCEPTS:
        row = Concept(chapter_id=ch.id, key=c["key"], order=c["order"], name=c["name"], aliases=c["aliases"],
                      description=c["description"], gap_phrase=c["gap_phrase"], confusion_summary=c["confusion_summary"],
                      revise=c["revise"], follow_up=c["follow_up"], key_ideas=c["key_ideas"], cues=c["cues"])
        concepts.append(row)
        session.add(row)
    pw = hash_password(DEMO_PASSWORD)
    school.demo_shift_min = demo_shift_for_now() if get_settings().demo_mode else 0
    sections = {"8B": sec}
    for name, _n, langs in OTHER_SECTIONS:
        sections[name] = Section(school_id=school.id, name=name, grade=8, lecture_langs=langs)
        session.add(sections[name])
    teachers: dict[str, User] = {}
    for first, last, sid, subj, cls in STAFF:
        t = User(role="teacher", first_name=first, last_name=last, lang="ta" if subj != "english" else "en",
                 school_id=school.id, section_id=sections[cls].id if cls else None, staff_id=sid, password_hash=pw,
                 subjects=[subj], persona="teacher" if sid == "T101" else None)
        teachers[subj] = t
        session.add(t)
    teacher = teachers["maths"]
    principal = User(role="principal", first_name="Meenakshi", last_name="Sundaram", lang="en", school_id=school.id,
                     persona="principal", staff_id="P001", password_hash=pw)
    session.add(principal)
    students: list[User] = []
    for i, (first, last, lang, pfirst, rel, plang) in enumerate(STUDENTS_8B):
        s = User(role="student", first_name=first, last_name=last, lang=lang, school_id=school.id, section_id=sec.id,
                 consent_at=now - timedelta(days=30), persona=PERSONAS.get(first), roll_no=i + 1,
                 names={k: v for k, v in (("ta", LOCAL_NAMES.get(first)), ("hi", HINDI_NAMES.get(first))) if v})
        students.append(s)
        session.add(s)
        session.add(User(role="parent", first_name=pfirst, last_name=last, lang=plang, school_id=school.id, child_id=s.id,
                         relation=rel, persona=PARENT_PERSONAS.get(pfirst), phone=f"98400{11001 + i}"))
    session.commit()

    summary: dict[str, Any] = {"school_id": school.id, "section_id": sec.id, "chapter_id": ch.id, "teacher_id": teacher.id,
                               "students": len(students)}
    if not full:
        return summary

    by_key = {c.key: c for c in concepts}
    # --- yesterday's published lecture (intro to right-angled triangles) -----------------------
    y_start = now - timedelta(days=1, hours=1)
    yesterday = Lecture(section_id=sec.id, teacher_id=teacher.id, chapter_id=ch.id, status="published",
                        started_at=y_start, ended_at=y_start + timedelta(minutes=40),
                        published_at=y_start + timedelta(minutes=42),
                        date=(school_date() - timedelta(days=1)).isoformat())
    session.add(yesterday)
    first_section = content.NOTES["sections"][0]
    y_doc = {"title": {"en": "Right-angled triangles", "ta": "செங்கோண முக்கோணங்கள்"},
             "sections": [{"heading": first_section["heading"],
                           "points": [{"id": p["id"], "text": p["text"], "concept_keys": p["concept_keys"],
                                       "source_segments": [], "source_start_ms": None, "source_end_ms": None,
                                       "source_seq": None} for p in first_section["points"]]}],
             "formulas": [], "key_terms": content.NOTES["key_terms"][:2],
             "homework": {"present": False, "text": {"en": "", "ta": ""}},
             "voice_summary_script": {"en": "Yesterday we met right-angled triangles and the hypotenuse.",
                                      "ta": "நேற்று செங்கோண முக்கோணமும் கர்ணமும் அறிமுகம் செய்தோம்."},
             "parent_line": {"en": "Ask {child}: what is a right angle?", "ta": "{child}-இடம் கேளுங்கள்: செங்கோணம் என்றால் என்ன?"},
             "langs": ["ta", "en", "hi"], "chapter": {"id": ch.id, "title": ch.title, "textbook_pages": ch.textbook_pages}}
    session.add(Note(lecture_id=yesterday.id, langs=["ta", "en", "hi"], content=y_doc, status="published",
                     published_at=yesterday.published_at, llm_provider="seed"))

    # --- synthetic quiz history for 38 students (not the two demo personas) ------------------
    others = [s for s in students if s.persona is None]
    t_hist = now - timedelta(days=1)
    for key, n_miss in MISS_TARGETS.items():
        concept = by_key[key]
        missers = set(rng.sample(range(len(others)), n_miss))
        for i, s in enumerate(others):
            if rng.random() < 0.15 and i not in missers:
                continue  # some students simply have no evidence yet
            session.add(ConceptEvidence(student_id=s.id, concept_id=concept.id, source="quiz", source_id="seed",
                                        outcome="miss" if i in missers else "hit",
                                        created_at=t_hist + timedelta(minutes=rng.randint(0, 600))))

    # --- two more sections, with this week's doubt clusters on the hypotenuse -----------------
    hyp = by_key["hypotenuse_identification"]
    name_i = 0
    students_by_section = {"8B": students}
    for name, n, langs in OTHER_SECTIONS:
        s2 = sections[name]
        t2 = teacher  # Lakshmi ma'am teaches maths in all three sections
        sec_students = []
        for _ in range(n):
            first = EXTRA_NAMES[name_i % len(EXTRA_NAMES)]
            name_i += 1
            st = User(role="student", first_name=first, last_name=EXTRA_SURNAMES[name_i % len(EXTRA_SURNAMES)],
                      lang=langs[0], school_id=school.id,
                      section_id=s2.id, consent_at=now - timedelta(days=20), roll_no=len(sec_students) + 1)
            sec_students.append(st)
            session.add(st)
        students_by_section[name] = sec_students
        if name == "8A" and sec_students:
            # Kavya's younger brother is in 8A: one family phone, two children (tap to switch in the family app)
            bro = sec_students[0]
            bro.first_name, bro.last_name, bro.lang = "Karthik", "Selvam", "ta"
            session.add(User(role="parent", first_name="Selvi", last_name="Selvam", lang="ta", school_id=school.id,
                             child_id=bro.id, relation="Amma", phone="9840011001"))
        started = now - timedelta(days=rng.randint(2, 4), hours=2)
        lec = Lecture(section_id=s2.id, teacher_id=t2.id, chapter_id=ch.id, status="published", started_at=started,
                      ended_at=started + timedelta(minutes=40), published_at=started + timedelta(minutes=45))
        session.add(lec)
        session.add(Note(lecture_id=lec.id, langs=langs, content=y_doc, status="published", published_at=lec.published_at,
                         llm_provider="seed"))
        cnt = rng.randint(4, 7)
        session.add(DoubtCluster(lecture_id=lec.id, start_ms=11 * 60000, end_ms=12 * 60000 + 30000,
                                 summary=hyp.confusion_summary, simpler_explanation=hyp.revise, concept_id=hyp.id,
                                 count=cnt, created_at=started + timedelta(minutes=13)))
        for c in concepts:
            for st in sec_students:
                if rng.random() < 0.8:
                    miss_p = 0.35 if c.key == "hypotenuse_identification" else 0.18
                    session.add(ConceptEvidence(student_id=st.id, concept_id=c.id, source="quiz", source_id="seed",
                                                outcome="miss" if rng.random() < miss_p else "hit",
                                                created_at=started + timedelta(hours=3)))
    session.commit()
    summary["yesterday_lecture_id"] = yesterday.id
    summary |= add_school_life(session, sections, teachers, students_by_section, ch)
    return summary

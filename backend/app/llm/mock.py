"""Deterministic offline LLM. Same inputs and output models as the real prompts.

Not a toy: the grader really checks the transcript against each key idea's cues (both scripts),
attendance really fuzzy-matches the roster, doubts really cluster by concept and time. Where
real language generation is needed (notes, translation), curated bilingual content for the demo
chapter is used, located in the transcript by cue words.
"""

from __future__ import annotations

import difflib
import hashlib
import random
import re
from typing import Any

from pydantic import BaseModel

from app.content import pythagoras as content
from app.i18n import join_list, pick, t
from app.llm import schemas as S


def handle(prompt_name: str, payload: dict[str, Any], output_model: type[BaseModel], langs: list[str]) -> Any:
    from app.llm.client import _base_schema, fill_langs

    fn = HANDLERS.get(prompt_name)
    if fn is None:
        raise ValueError(f"mock LLM has no handler for {prompt_name}")
    raw = fn(payload, langs)
    raw = fill_langs(_base_schema(output_model), raw, langs)
    return output_model.model_validate(raw)


def _ml(d: dict[str, str] | None, langs: list[str]) -> dict[str, str]:
    d = d or {}
    return {lang: d.get(lang) or d.get("en") or next(iter(d.values()), "") for lang in langs}


def _same(text: str, langs: list[str]) -> dict[str, str]:
    return {lang: text for lang in langs}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower())


def _has_any(text: str, cues: list[str]) -> bool:
    low = _norm(text)
    return any(c and _norm(c) in low for c in cues)


# ---- structure_notes ---------------------------------------------------------------------------
TOPIC_CUES = ["pythagoras", "பிதாகரஸ்", "hypotenuse", "கர்ணம்", "a squared", "right angle", "right-angled"]


def structure_notes(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    segs: list[dict] = p.get("segments", [])
    full = " ".join(s.get("text", "") for s in segs)
    if not segs:
        return {"title": _same("Class notes", langs), "sections": [], "formulas": [], "key_terms": [],
                "homework": {"present": False, "text": _same("", langs)},
                "voice_summary_script": _same("No transcript was captured for this class.", langs),
                "parent_line": _same("Ask {child} what they learnt in class today.", langs)}
    if not _has_any(full, TOPIC_CUES):
        return _generic_notes(segs, langs)

    ids = [s["id"] for s in segs]
    n_points = sum(len(sec["points"]) for sec in content.NOTES["sections"])

    def locate(cues: list[str], position: float) -> list[str]:
        """Segment with the most cue hits; ties go to the one nearest the point's place in the notes."""
        expected = position * len(ids)
        scored = []
        for i, s in enumerate(segs):
            low = _norm(s.get("text", ""))
            score = sum(1 for c in cues if c and _norm(c) in low)
            if score:
                scored.append((-score, abs(i - expected), s["id"]))
        if scored:
            return [min(scored)[2]]
        return [ids[min(len(ids) - 1, int(position * len(ids)))]]

    sections = []
    k = 0
    for sec in content.NOTES["sections"]:
        points = []
        for pt in sec["points"]:
            points.append({"id": pt["id"], "text": _ml(pt["text"], langs),
                           "source_segments": locate(pt["cues"], k / max(1, n_points)),
                           "concept_keys": pt["concept_keys"]})
            k += 1
        sections.append({"heading": _ml(sec["heading"], langs), "points": points})
    formulas = [{"latex": f["latex"], "spoken": _ml(f["spoken"], langs), "source_segments": locate(f["cues"], 0.3)}
                for f in content.NOTES["formulas"]]
    hw = content.NOTES["homework"]
    hw_present = _has_any(full, ["homework", "exercise", "வீட்டுப்பாடம்"])
    return {
        "title": _ml(content.NOTES["title"], langs),
        "sections": sections,
        "formulas": formulas,
        "key_terms": [{"term": _ml(kt["term"], langs), "definition": _ml(kt["definition"], langs)}
                      for kt in content.NOTES["key_terms"]],
        "homework": {"present": hw_present, "text": _ml(hw["text"], langs) if hw_present else _same("", langs)},
        "voice_summary_script": _ml(content.NOTES["voice_summary_script"], langs),
        "parent_line": _ml(content.NOTES["parent_line"], langs),
    }


def _generic_notes(segs: list[dict], langs: list[str]) -> dict[str, Any]:
    sections = []
    for i in range(0, len(segs), 3):
        chunk = segs[i : i + 3]
        sections.append({
            "heading": {lang: (f"பகுதி {i // 3 + 1}" if lang == "ta" else f"Part {i // 3 + 1}") for lang in langs},
            "points": [{"id": f"p{i + j + 1}", "text": _same(s.get("text", "")[:400], langs),
                        "source_segments": [s["id"]], "concept_keys": []} for j, s in enumerate(chunk)],
        })
    first = segs[0].get("text", "")[:200]
    return {"title": _same("Class notes", langs), "sections": sections, "formulas": [], "key_terms": [],
            "homework": {"present": False, "text": _same("", langs)},
            "voice_summary_script": _same(f"Today's class: {first}", langs),
            "parent_line": _same("Ask {child} what they learnt in class today.", langs)}


def rolling_outline(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    text = p.get("transcript", "")
    found = []
    for c in p.get("concepts", []):
        cues = (c.get("aliases") or []) + (c.get("cues") or [])
        positions = [_norm(text).find(_norm(cue)) for cue in cues if cue and _norm(cue) in _norm(text)]
        if positions:
            found.append((min(positions), c))
    found.sort(key=lambda x: x[0])
    return {"headings": [_ml(c["name"], langs) for _, c in found[:6]]}


# ---- grading -------------------------------------------------------------------------------------
def _grade(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    transcript = p.get("transcript", "")
    ideas: list[dict] = p.get("key_ideas", [])
    hit, missed, misconceptions, revise = [], [], [], []
    for idea in ideas:
        wrong = None
        for pat in idea.get("misconception_patterns") or []:
            m = re.search(pat, transcript, flags=re.IGNORECASE)
            if m:
                wrong = m.group(0)
                break
        if wrong:
            missed.append(idea["key"])
            misconceptions.append({"idea_key": idea["key"], "said": wrong.strip(),
                                   "why_wrong": _ml({"en": "We add the squares of the sides, not the sides.",
                                                     "ta": "பக்கங்களை அல்ல, பக்கங்களின் வர்க்கங்களைக் கூட்ட வேண்டும்.",
                                                     "hi": "भुजाओं को नहीं, उनके वर्गों को जोड़ते हैं।"}, langs)})
        elif _has_any(transcript, idea.get("cues") or []):
            hit.append(idea["key"])
        else:
            missed.append(idea["key"])
    by_key = {i["key"]: i for i in ideas}
    for key in missed:
        idea = by_key[key]
        revise.append({"idea_key": key, "text": _ml(idea.get("revise") or idea.get("text"), langs)})

    def label(key: str, lang: str) -> str:
        idea = by_key[key]
        return pick(idea.get("label") or idea.get("text"), lang)

    feedback = {}
    for lang in langs:
        parts = [t("fb_hit", lang, hits=join_list([label(k, lang) for k in hit], lang)) if hit else t("fb_none_hit", lang)]
        if misconceptions:
            mc = misconceptions[0]
            parts.append(t("fb_misconception", lang, said=mc["said"], why=mc["why_wrong"][lang]))
        if missed:
            parts.append(t("fb_missed", lang, missed=join_list([label(k, lang) for k in missed], lang)))
        else:
            parts.append(t("fb_all", lang))
        feedback[lang] = " ".join(parts)

    first_missed = by_key[missed[0]] if missed else None
    follow = (first_missed or {}).get("follow_up") or (p.get("concept") or {}).get("follow_up") or {
        "en": "Can you give me one example of this?", "ta": "இதற்கு ஒரு உதாரணம் சொல்ல முடியுமா?"}
    return {"ideas_hit": hit, "ideas_missed": missed, "misconceptions": misconceptions,
            "feedback": feedback, "follow_up_question": _ml(follow, langs), "revise": revise}


def grade_explanation(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    return _grade(p, langs)


def teach_amma_summary(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    out = _grade(p, langs)
    child = p.get("child_name") or "Your child"
    by_key = {i["key"]: i for i in p.get("key_ideas", [])}
    summary, question = {}, {}
    for lang in langs:
        child = (p.get("child_names") or {}).get(lang) or p.get("child_name") or "Your child"
        hits = join_list([pick(by_key[k].get("label") or by_key[k]["text"], lang) for k in out["ideas_hit"]], lang)
        missed = join_list([pick(by_key[k].get("label") or by_key[k]["text"], lang) for k in out["ideas_missed"]], lang)
        if out["ideas_missed"]:
            summary[lang] = t("parent_summary", lang, child=child, hits=hits or "—", missed=missed)
        else:
            summary[lang] = t("parent_summary_all", lang, child=child)
        q = pick(out["follow_up_question"], lang)
        question[lang] = t("question_for_child", lang, child=child, question=q)
    out["parent_summary"] = summary
    out["question_for_child"] = question
    return out


# ---- make_quiz ---------------------------------------------------------------------------------------
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "ஒன்று": 1, "இரண்டு": 2, "மூன்று": 3, "நான்கு": 4, "ஐந்து": 5}


def _num(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return NUM_WORDS.get(token.lower())


def make_quiz(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    req = _norm(p.get("request", ""))
    count = p.get("count") or 5
    m = re.search(r"(\w+)\s+(questions|question|கேள்வி)", req)
    if m and _num(m.group(1)):
        count = _num(m.group(1)) or count
    mix: dict[str, int] = {}
    for level in ("easy", "medium", "hard"):
        mm = re.search(rf"(\w+)\s+{level}", req)
        if mm and _num(mm.group(1)):
            mix[level] = _num(mm.group(1)) or 0
    allowed = {c["key"] for c in p.get("concepts", [])}
    bank = [q for q in content.QUESTION_BANK if not allowed or q["concept_key"] in allowed]
    seed = p.get("seed") or req
    rng = random.Random(hashlib.sha1(seed.encode()).hexdigest())
    chosen: list[dict] = []
    if mix:
        for level, n in mix.items():
            pool = [q for q in bank if q["difficulty"] == level and q not in chosen]
            if len(pool) < n:  # medium can stand in for a missing level
                pool += [q for q in bank if q["difficulty"] == "medium" and q not in pool and q not in chosen]
            chosen += pool[:n]
    focus = [c["key"] for c in p.get("concepts", []) if _has_any(req, (c.get("cues") or [])[:4])]
    rest = sorted([q for q in bank if q not in chosen], key=lambda q: (q["concept_key"] not in focus, rng.random()))
    # round-robin over concepts so a short quiz still covers the chapter
    by_concept: dict[str, list[dict]] = {}
    for q in rest:
        by_concept.setdefault(q["concept_key"], []).append(q)
    while len(chosen) < count and any(by_concept.values()):
        for key in list(by_concept):
            if by_concept[key] and len(chosen) < count:
                chosen.append(by_concept[key].pop(0))
    order = {"easy": 0, "medium": 1, "hard": 2}
    chosen.sort(key=lambda q: order[q["difficulty"]])
    questions = []
    for q in chosen[:count]:
        opts = list(range(4))
        rng.shuffle(opts)
        questions.append({
            "concept_key": q["concept_key"], "difficulty": q["difficulty"], "prompt": _ml(q["prompt"], langs),
            "options": [_ml(q["options"][i], langs) for i in opts], "answer_index": opts.index(0),
            "explanation": _ml(q["explanation"], langs)})
    title = {"en": f"Pythagoras quiz ({len(questions)} questions)",
             "ta": f"பிதாகரஸ் வினாடி வினா ({len(questions)} கேள்விகள்)",
             "hi": f"पाइथागोरस क्विज़ ({len(questions)} प्रश्न)"}
    if p.get("kind") == "catchup":
        title = {"en": "Catch-up quiz: today's class", "ta": "மீள்பார்வை வினாடி வினா: இன்றைய வகுப்பு",
                 "hi": "कैच-अप क्विज़: आज की कक्षा"}
    return {"title": _ml(title, langs), "questions": questions}


# ---- cluster_doubts ------------------------------------------------------------------------------------
BAD_WORDS = ["idiot", "stupid", "shut up", "hate you", "முட்டாள்", "loose", "porukki", "kill"]
CLUSTER_GAP_MS = 180_000


def _doubt_concept(text: str, concepts: list[dict]) -> dict | None:
    best, best_score = None, 0
    for c in concepts:
        cues = (c.get("cues") or []) + (c.get("aliases") or [])
        score = sum(1 for cue in cues if cue and _norm(cue) in _norm(text))
        # "which side / ladder / c" style doubts are about the hypotenuse
        if c["key"] == "hypotenuse_identification":
            score += sum(1 for cue in ["which side", "எந்த side", "ladder", "ஏணி", "longest", "எது c", "c-னு",
                                       "எதிர்", "opposite", "பக்கத்து"] if cue in _norm(text))
        if score > best_score:
            best, best_score = c, score
    return best


def cluster_doubts(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    doubts = sorted(p.get("doubts", []), key=lambda d: d["offset_ms"])
    concepts = p.get("concepts", [])
    flagged = [d["id"] for d in doubts if _has_any(d["text"], BAD_WORDS)]
    clusters: list[dict] = []
    for d in doubts:
        if d["id"] in flagged:
            continue
        c = _doubt_concept(d["text"], concepts)
        key = c["key"] if c else ""
        target = None
        for cl in clusters:
            if cl["concept_key"] == key and d["offset_ms"] - cl["end_ms"] <= CLUSTER_GAP_MS:
                target = cl
                break
        if target is None:
            target = {"doubt_ids": [], "start_ms": d["offset_ms"], "end_ms": d["offset_ms"], "concept_key": key,
                      "summary": _ml(c["confusion_summary"], langs) if c else _same(d["text"][:120], langs),
                      "simpler_explanation": _ml(c["revise"], langs) if c else _same(
                          "Ask your teacher to explain this part again.", langs)}
            clusters.append(target)
        target["doubt_ids"].append(d["id"])
        target["end_ms"] = max(target["end_ms"], d["offset_ms"])
    return {"clusters": clusters, "flagged_doubt_ids": flagged}


# ---- attendance ----------------------------------------------------------------------------------------
def _phon(name: str) -> str:
    """Rough phonetic key for Indian names as speech-to-text spells them (Ravee/Ravi, Meenaa/Meena)."""
    s = name.lower()
    for a, b in (("ee", "i"), ("aa", "a"), ("oo", "u"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("y", "i"), ("w", "v")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


STOP = {"all", "present", "except", "and", "absent", "today", "attendance", "everyone", "is", "are", "the",
        "students", "everybody", "but", "only", "not", "here", "ma'am", "sir", "also", "both", "class"}


def parse_attendance(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    text = p.get("transcript", "")
    roster = p.get("roster", [])
    low = _norm(text)
    if re.search(r"\b(all|everyone|everybody)\s+(is\s+|are\s+)?present\b", low) and not re.search(
            r"\b(except|absent|but|not)\b", low):
        return {"absent_ids": [], "unmatched_names": [], "confidence": 0.95}
    tail = re.split(r"\b(?:except|absent(?:ees)? (?:are|is)?|absent:|but)\b", text, maxsplit=1, flags=re.I)
    names_part = tail[1] if len(tail) > 1 else text
    tokens = [tok for tok in re.split(r"[\s,.;:&]+|\band\b|\bமற்றும்\b", names_part, flags=re.I) if tok]
    firsts = {_phon(r["first"]): r for r in roster}
    absent, unmatched = [], []
    for tok in tokens:
        tl = tok.lower().strip("'\"")
        if len(tl) < 3 or tl in STOP:
            continue
        key = _phon(tl)
        scored = sorted(((difflib.SequenceMatcher(None, key, f).ratio(), f) for f in firsts), reverse=True)
        best = scored[0] if scored else (0.0, "")
        runner = scored[1][0] if len(scored) > 1 else 0.0
        if best[0] >= 0.72 and best[0] - runner >= 0.1:
            rid = firsts[best[1]]["id"]
            if rid not in absent:
                absent.append(rid)
        elif tok[:1].isupper() and tl.isalpha():
            unmatched.append(tok)
    confidence = 0.95 if not unmatched else 0.6
    return {"absent_ids": absent, "unmatched_names": unmatched, "confidence": confidence}


# ---- circulars & small prompts ----------------------------------------------------------------------------
def circular_rewrite(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    text = p.get("transcript", "")
    if _has_any(text, content.CIRCULAR_PTM["match"]):
        return {"title": _ml(content.CIRCULAR_PTM["title"], langs), "text": _ml(content.CIRCULAR_PTM["text"], langs)}
    cleaned = re.sub(r"\b(um+|uh+|you know|like)\b[,]?\s*", "", text, flags=re.I).strip()
    return {"title": _ml({"en": "School announcement", "ta": "பள்ளி அறிவிப்பு", "hi": "स्कूल की सूचना"}, langs),
            "text": _same(cleaned, langs)}


def next_class_recap(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    clusters = p.get("clusters", [])
    gaps = p.get("gaps", [])
    top = clusters[0]["summary"] if clusters else (gaps[0]["name"] if gaps else {"en": "today's lesson"})
    steps = []
    for g in gaps[:3]:
        steps.append(_ml(g.get("revise") or g.get("name"), langs))
    if not steps:
        steps.append(_ml({"en": "Re-draw a right-angled triangle and label the hypotenuse.",
                          "ta": "ஒரு செங்கோண முக்கோணத்தை மீண்டும் வரைந்து கர்ணத்தைக் குறிக்கவும்."}, langs))
    steps.append(_ml({"en": "Ask 3 students to point to the hypotenuse on a rotated triangle.",
                      "ta": "திருப்பி வரைந்த முக்கோணத்தில் கர்ணத்தைக் காட்டச் சொல்லி 3 மாணவர்களிடம் கேளுங்கள்."}, langs))
    return {"title": {lang: f"5-min recap: {pick(top, lang)}" if lang != "ta" else f"5 நிமிட மீள்பார்வை: {pick(top, lang)}"
                      for lang in langs},
            "steps": steps,
            "opening_question": _ml({"en": "If I turn this triangle upside down, is the hypotenuse still the same side?",
                                     "ta": "இந்த முக்கோணத்தைத் தலைகீழாகத் திருப்பினால், கர்ணம் அதே பக்கமா?"}, langs)}


def assistant_answer(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    q = p.get("question", "")
    gaps = p.get("gaps", [])
    if _has_any(q, ["study", "revise", "படிக்க", "என்ன படி", "what should"]) and gaps:
        g = gaps[0]
        answer = {lang: (f"Start with {pick(g['name'], lang)}. " if lang != "ta" else f"முதலில் {pick(g['name'], lang)} படி. ")
                  + pick(g.get("revise"), lang) for lang in langs}
        return {"answer": answer, "steps": [_ml(x.get("revise"), langs) for x in gaps[1:3]], "related_point_ids": []}
    points = p.get("points", [])
    scored = sorted(points, key=lambda pt: -_overlap(q, " ".join(pt["text"].values())))
    best = scored[0] if scored else None
    if best is None:
        return {"answer": _same("I couldn't find that in your notes yet.", langs), "steps": [], "related_point_ids": []}
    return {"answer": _ml(best["text"], langs),
            "steps": [_ml(content.CONCEPTS[2]["revise"], langs)] if _has_any(q, ["why", "ஏன்"]) else [],
            "related_point_ids": [best["id"]]}


def _overlap(a: str, b: str) -> int:
    ta = {w for w in re.findall(r"[\w஀-௿²]+", _norm(a)) if len(w) > 2}
    tb = {w for w in re.findall(r"[\w஀-௿²]+", _norm(b)) if len(w) > 2}
    return len(ta & tb)


def homework_parse(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    text = p.get("transcript", "")
    ex = re.search(r"exercise\s*([\d.]+)", text, re.I)
    qs = re.search(r"questions?\s*([\d]+\s*(?:to|-|–)\s*[\d]+|[\d,\s]+)", text, re.I)
    due = re.search(r"(monday|tuesday|wednesday|thursday|friday|saturday|tomorrow)", text, re.I)
    exercise, questions, due_s = (ex.group(1) if ex else ""), (qs.group(1).strip() if qs else ""), (due.group(1).title() if due else "")
    en = f"Exercise {exercise}, questions {questions}. Due {due_s}.".replace("  ", " ")
    ta = f"பயிற்சி {exercise}, கேள்விகள் {questions}. {due_s}-க்குள் சமர்ப்பிக்கவும்."
    return {"exercise": exercise, "questions": questions, "due": due_s, "text": _ml({"en": en, "ta": ta}, langs)}


def edit_notes(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    cmd = p.get("command", "")
    points = p.get("points", [])
    target = None
    m = re.search(r"point\s*(\d+)", cmd, re.I)
    if m:
        n = int(m.group(1))
        target = next((pt for pt in points if pt.get("n") == n), None)
    if target is None and p.get("selected_point_id"):
        target = next((pt for pt in points if pt["id"] == p["selected_point_id"]), None)
    if target is None:
        return {"ops": [], "explanation": "Couldn't tell which point to change."}
    new_m = re.search(r"\bto\b\s*[:,]?\s*(.+)$", cmd, re.I)
    if re.search(r"simpl", cmd, re.I):
        new = {lang: re.split(r"(?<=[.!?।])\s", v)[0] for lang, v in target["text"].items()}
    elif re.search(r"example|உதாரண", cmd, re.I):
        new = {lang: v + (" உதாரணம்: 3, 4, 5 → 9 + 16 = 25." if lang == "ta" else " Example: 3, 4, 5 → 9 + 16 = 25.")
               for lang, v in target["text"].items()}
    elif new_m:
        new = _same(new_m.group(1).strip(), langs)
    else:
        return {"ops": [], "explanation": "Couldn't understand the edit."}
    return {"ops": [{"point_id": target["id"], "new_text": _ml(new, langs)}], "explanation": "Applied."}


def search_rerank(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    q = p.get("query", "")
    cands = p.get("candidates", [])
    scored = sorted(cands, key=lambda c: -_overlap(q, c["text"]))
    return {"point_ids": [c["id"] for c in scored[:3] if _overlap(q, c["text"]) > 0]}


PARENT_TA_EN = ("Hello ma'am, Arjun couldn't do his homework because he is unwell. Can he submit it by Friday?")


def parent_question(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    text = p.get("transcript", "")
    en = PARENT_TA_EN if "அர்ஜுன்" in text or "homework" in text.lower() else text
    return {"translated": _ml({"en": en, "ta": text}, langs), "topic": "homework" if "homework" in text.lower() else "question"}


def weekly_parent_update(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    child = p.get("child_name", "Your child")
    days = p.get("days_practised", 0)
    und = ", ".join(p.get("understood", [])) or "the lessons"
    rev = ", ".join(p.get("revise", [])) or "nothing urgent"
    return {"text": _ml({"en": f"{child} practised {days} days this week and understood {und}. {child} should revise {rev}.",
                         "ta": f"{child} இந்த வாரம் {days} நாட்கள் பயிற்சி செய்தார், {und} புரிந்துகொண்டார். {rev} மீண்டும் படிக்க வேண்டும்."},
                        langs)}


def translate_note(p: dict[str, Any], langs: list[str]) -> dict[str, Any]:
    """Offline: no translator. Keep the English (the UI labels it), so nothing breaks without keys."""
    return {"items": [{"key": i["key"], "text": i["text"]} for i in p.get("items", [])]}


HANDLERS = {
    "translate_note": translate_note,
    "structure_notes": structure_notes,
    "rolling_outline": rolling_outline,
    "grade_explanation": grade_explanation,
    "teach_amma_summary": teach_amma_summary,
    "make_quiz": make_quiz,
    "cluster_doubts": cluster_doubts,
    "parse_attendance": parse_attendance,
    "circular_rewrite": circular_rewrite,
    "next_class_recap": next_class_recap,
    "assistant_answer": assistant_answer,
    "homework_parse": homework_parse,
    "edit_notes": edit_notes,
    "search_rerank": search_rerank,
    "parent_question": parent_question,
    "weekly_parent_update": weekly_parent_update,
}

_ = S  # schemas imported for type reference in handlers' contracts

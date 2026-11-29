"""Generate seed notes for the other subjects with the REAL notes pipeline (structure_notes on the configured
LLM) from short classroom transcripts, and store them in fixtures/seed_notes/ so the offline demo has them.

    uv run python scripts/gen_seed_notes.py      # needs an LLM key (e.g. GEMINI_API_KEY)
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import init_db  # noqa: E402
from app.llm.client import active_provider, call_tool  # noqa: E402
from app.llm.schemas import NotesDocOut  # noqa: E402
from app.seed_school import OTHER_CHAPTERS  # noqa: E402

TRANSCRIPTS = {
    "science": [
        "Good morning. இன்னைக்கு light chapter-ல reflection பார்க்கப் போறோம். Smooth-ஆன shiny surface, like a mirror, மேல light விழுந்தா அது திரும்பி வரும். இதுதான் reflection, தமிழ்ல எதிரொளிப்பு.",
        "Reflection-க்கு ரெண்டு laws இருக்கு. First law: angle of incidence equals angle of reflection. படுகோணம் சமம் எதிரொளிப்புக் கோணம். Second law: incident ray, reflected ray, normal மூணும் ஒரே plane-ல இருக்கும்.",
        "Plane mirror-ல வர்ற image virtual, erect, same size. அதோட lateral inversion இருக்கும், அதாவது வலது இடது மாறி தெரியும். அதனால தான் ambulance-ல AMBULANCE reverse-ஆ எழுதி இருப்பாங்க, rear-view mirror-ல correct-ஆ தெரியணும்.",
        "Homework: plane mirror-ல reflection-க்கு ray diagram வரைஞ்சு angles-ஐ label பண்ணுங்க. நாளைக்கு concave mirror பார்ப்போம்.",
    ],
    "english": [
        "Good morning class. Today we will learn the simple past tense. We use the simple past for actions that are finished in the past, like yesterday, last week or in 2019.",
        "Regular verbs take -ed: walk becomes walked, play becomes played, clean becomes cleaned. Irregular verbs change their form: go becomes went, eat becomes ate, write becomes wrote, see becomes saw.",
        "For negatives we use did not with the base form: I did not go to school on Sunday. For questions we start with did: Did you finish your homework? Notice the verb goes back to the base form.",
        "Homework: write five sentences about your weekend in the simple past tense. Use at least two irregular verbs.",
    ],
    "tamil": [
        "இன்று நாம் வேற்றுமை பற்றிப் படிக்கப் போகிறோம். பெயர்ச்சொல்லின் பொருளை வேறுபடுத்திக் காட்டுவது வேற்றுமை. தமிழில் மொத்தம் எட்டு வேற்றுமைகள் உள்ளன.",
        "இரண்டாம் வேற்றுமை உருபு ஐ: கண்ணனை அழைத்தேன். மூன்றாம் வேற்றுமை உருபு ஆல்: கத்தியால் வெட்டினான். நான்காம் வேற்றுமை உருபு கு: அவனுக்குக் கொடுத்தான்.",
        "ஐந்தாம் வேற்றுமை உருபு இன்: மலையின் வீழ் அருவி. ஆறாம் வேற்றுமை உருபு அது: எனது புத்தகம். ஏழாம் வேற்றுமை உருபு கண்: வீட்டின்கண் இருந்தான். எட்டாம் வேற்றுமை விளி வேற்றுமை: கண்ணா, வா.",
        "வீட்டுப்பாடம்: எட்டு வேற்றுமை உருபுகளுக்கும் பத்து எடுத்துக்காட்டுகள் எழுதி வாருங்கள்.",
    ],
    "social": [
        "Good morning. இன்னைக்கு resources பத்தி பார்ப்போம். Human needs-ஐ satisfy பண்ற எதுவுமே ஒரு resource, தமிழ்ல வளம்.",
        "Renewable resources இயற்கையா மறுபடியும் கிடைக்கும்: solar energy, wind, water, forests. Non-renewable resources limited-ஆ தான் இருக்கும்: coal, petroleum, natural gas. ஒரு தடவை use பண்ணா மறுபடி உருவாக லட்சக்கணக்கான வருஷம் ஆகும்.",
        "நம்ம Tamil Nadu-ல wind energy நிறைய இருக்கு. Kanyakumari பக்கத்துல Muppandal wind farm, Asia-லயே பெரிய wind farms-ல ஒண்ணு. Resources-ஐ கவனமா use பண்ணணும், இதுக்கு sustainable development-னு பேரு.",
        "Homework: Tamil Nadu-ல இருக்கிற அஞ்சு renewable, அஞ்சு non-renewable resources list பண்ணுங்க.",
    ],
}


async def main() -> None:
    init_db()
    provider = active_provider()
    if provider == "mock":
        print("No LLM key configured; these fixtures should come from a real model. Aborting.")
        return
    out_dir = ROOT / "fixtures" / "seed_notes"
    out_dir.mkdir(parents=True, exist_ok=True)
    for subject, lines in TRANSCRIPTS.items():
        spec = OTHER_CHAPTERS[subject]
        segs = [{"id": f"S{i + 1:02d}", "start_ms": i * 600_000, "end_ms": (i + 1) * 600_000, "text": t} for i, t in enumerate(lines)]
        payload = {"chapter": {"title": spec["title"], "subject": subject, "grade": 8, "textbook_pages": spec["pages"]},
                   "concepts": [{"key": k, "name": n, "aliases": a} for k, n, a in spec["concepts"]], "segments": segs,
                   "transcript": "\n".join(f"[{s['id']} {i * 10:02d}:00] {s['text']}" for i, s in enumerate(segs))}
        doc = (await call_tool("structure_notes", payload, NotesDocOut, ["ta", "en", "hi"])).model_dump()
        for sec in doc["sections"]:
            for p in sec["points"]:
                p.update({"source_start_ms": None, "source_end_ms": None, "source_seq": None})
        doc["langs"] = ["ta", "en", "hi"]
        (out_dir / f"{subject}.json").write_text(json.dumps({"subject": subject, "provider": provider, "content": doc},
                                                            ensure_ascii=False, indent=1), encoding="utf-8")
        print("wrote", subject, "-", doc["title"].get("en"))


if __name__ == "__main__":
    asyncio.run(main())

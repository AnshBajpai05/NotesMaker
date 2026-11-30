"""Writes mock-STT transcript fixtures and (optionally) synthesises matching audio.

    uv run python scripts/make_fixtures.py            # transcripts only (offline)
    uv run python scripts/make_fixtures.py --audio    # + WAVs via edge-tts (needs internet)

The audio is synthetic (neural TTS) so the replay script, the Wispr smoke test and the mock
hash-matcher have real speech to work with before the team records the real clips listed in
plan Phase 0. Re-run with --audio after editing any text here.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TRANSCRIPTS = ROOT / "fixtures" / "transcripts"
AUDIO = ROOT / "fixtures" / "audio"

VOICE = {"ta": "ta-IN-PallaviNeural", "en": "en-IN-NeerjaNeural", "ta_m": "ta-IN-ValluvarNeural",
         "en_m": "en-IN-PrabhatNeural"}

# A 15-minute Class 8B maths lesson, Tanglish as it is really taught, in 12 x 75 s segments.
LECTURE = [
    "Good morning children. எல்லாரும் உட்காருங்க. இன்னைக்கு நாம ஒரு ரொம்ப important theorem பார்க்கப் போறோம், "
    "Pythagoras theorem. Textbook page 112 open பண்ணுங்க. முதல்ல ஒரு question: ஒரு triangle-ல ஒரு angle "
    "90 degrees இருந்தா அதுக்கு என்ன பேரு? சரி, அதுதான் right-angled triangle, தமிழ்ல செங்கோண முக்கோணம்.",
    "Right-angled triangle-ல மூணு sides இருக்கு. 90 degree angle-க்கு எதிர்ல இருக்கிற side தான் hypotenuse, "
    "தமிழ்ல கர்ணம். இதுதான் triangle-லயே ரொம்ப நீளமான side. மத்த ரெண்டு sides-ஐ legs-னு சொல்லுவோம், "
    "இல்லன்னா base and height.",
    "Board-ஐ பாருங்க. இந்த triangle ABC-ல angle B தான் 90 degrees. அப்போ angle B-க்கு opposite-ஆ இருக்கிற side AC "
    "தான் hypotenuse. Hypotenuse எப்பவுமே right angle-க்கு எதிர்ல தான் இருக்கும், பக்கத்துல இருக்காது. "
    "இதை நல்லா ஞாபகம் வெச்சுக்கோங்க.",
    "இப்போ theorem-ஐ சொல்றேன். ஒரு right-angled triangle-ல, hypotenuse-ஓட square, மத்த ரெண்டு sides-ஓட "
    "squares-ஓட கூட்டுத்தொகைக்கு சமம். Formula: a squared plus b squared equals c squared. இங்க c தான் hypotenuse.",
    "ஒரு mistake நிறைய பேர் பண்ணுவாங்க: a plus b equals c-னு எழுதுவாங்க. அது தப்பு. Sides-ஐ கூட்டக் கூடாது, "
    "sides-ஓட squares-ஐ தான் கூட்டணும். a squared plus b squared equals c squared.",
    "ஒரு example பார்ப்போம். Base 3 centimetre, height 4 centimetre. 3 squared 9, 4 squared 16. 9 plus 16 equals 25. "
    "25-ஓட square root 5. So hypotenuse 5 centimetre. இதுதான் famous 3, 4, 5 triangle.",
    "3, 4, 5 மாதிரி numbers-க்கு Pythagorean triplets-னு பேரு, தமிழ்ல பிதாகரஸ் மும்மைகள். இன்னொரு triplet: "
    "5, 12, 13. Check பண்ணுங்க: 25 plus 144 equals 169, அது 13 squared.",
    "இப்போ unknown side கண்டுபிடிக்கிறது எப்படி-னு பார்ப்போம். Hypotenuse 10 centimetre, ஒரு side 6 centimetre. "
    "மத்த side என்ன? c squared minus a squared: 100 minus 36 equals 64. 64-ஓட square root 8. So மத்த side 8 centimetre.",
    "Hypotenuse தெரிஞ்சா கழிக்கணும். Hypotenuse கண்டுபிடிக்கணும்னா கூட்டணும். இந்த ரெண்டையும் confuse பண்ணிக்காதீங்க.",
    "நம்ம வீட்டு பக்கத்துல ஒரு ladder சுவர்ல சாய்ச்சு வெச்சிருக்காங்கன்னு வெச்சுக்கோங்க. Ladder தான் hypotenuse. "
    "சுவரும் தரையும் 90 degrees-ல சந்திக்குது. Ladder 13 metre, சுவர்லேர்ந்து அடி 5 metre தூரம். எவ்வளவு உயரம் "
    "ladder போகும்? 169 minus 25 equals 144, square root 12 metre.",
    "சரி, ஒரு shortcut: longest side எப்பவுமே hypotenuse. அதை c-னு எடுத்துக்கோங்க. Triangle-ஐ எப்படி திருப்பி "
    "வரைஞ்சாலும் right angle-க்கு எதிர் side தான் hypotenuse.",
    "Homework: exercise 6.2, questions 1 to 5. Friday-க்குள்ள submit பண்ணணும். நாளைக்கு Pythagoras converse "
    "பார்ப்போம். Thank you children.",
]

SHORT: dict[str, dict] = {
    "attendance": {"purpose": "attendance", "lang": "en", "voice": "ta",
                   "text": "Attendance: all present except Arjun, Rahul, Meena and Divya."},
    "doubt_hypotenuse": {"purpose": "doubt", "lang": "ta", "voice": "ta_m",
                         "text": "Ma'am, hypotenuse-னா என்ன? எந்த side-னு புரியல."},
    "doubt_ladder": {"purpose": "doubt", "lang": "ta", "voice": "ta",
                     "text": "Ladder ஏன் hypotenuse? சுவர் தானே பெருசா இருக்கு?"},
    "doubt_which_c": {"purpose": "doubt", "lang": "ta", "voice": "ta_m",
                      "text": "எந்த side-ஐ c-னு எடுக்கணும்? எப்படி தெரியும்?"},
    "doubt_opposite": {"purpose": "doubt", "lang": "ta", "voice": "ta",
                       "text": "Right angle-க்கு எதிர் side-ஆ பக்கத்து side-ஆ? confuse ஆகுது."},
    "doubt_longest": {"purpose": "doubt", "lang": "en", "voice": "en_m",
                      "text": "Which side is the longest one? I didn't understand the ladder example."},
    "doubt_formula": {"purpose": "doubt", "lang": "ta", "voice": "ta_m",
                      "text": "a plus b equals c ஏன் தப்பு? புரியல."},
    "kavya_explain": {"purpose": "explain_back", "lang": "ta", "voice": "ta",
                      "text": "Pythagoras theorem right angle triangle-க்கு மட்டும் தான் work ஆகும். a squared plus b squared "
                              "equals c squared. அதாவது ரெண்டு sides-ஓட squares-ஐ கூட்டினா மூணாவது side-ஓட square கிடைக்கும். "
                              "3, 4, 5 ஒரு example."},
    "student_wrong": {"purpose": "explain_back", "lang": "ta", "voice": "ta_m",
                      "text": "Pythagoras theorem-ல right angle triangle எடுத்துக்கணும். அதுல a plus b equals c. அதாவது "
                              "ரெண்டு சின்ன sides-ஐ சேர்த்தா மூணாவது side கிடைக்கும்."},
    "teach_amma_kavya": {"purpose": "teach_amma", "lang": "ta", "voice": "ta",
                         "text": "அம்மா, இன்னைக்கு Pythagoras theorem படிச்சோம். ஒரு triangle-ல ஒரு angle 90 degree இருந்தா அது "
                                 "right-angled triangle. அதுல நீளமான side-க்கு hypotenuse-னு பேரு, அது 90 degree-க்கு எதிர்ல "
                                 "இருக்கும். a squared plus b squared equals c squared. உதாரணம் 3, 4, 5. 9 plus 16 equals 25. "
                                 "இந்த மாதிரி numbers-க்கு triplets-னு பேரு."},
    "circular_ptm": {"purpose": "circular", "lang": "en", "voice": "en",
                     "text": "Dear parents, um, the parent-teacher meeting for classes 6 to 10 will be held this Saturday, "
                             "December 5th, from 10 am to 1 pm in the school hall. Please bring your child's report card. "
                             "And sports day practice starts next Monday."},
    "parent_ta": {"purpose": "parent_question", "lang": "ta", "voice": "ta_m",
                  "text": "வணக்கம் ma'am, அர்ஜுன் homework பண்ண முடியல, உடம்பு சரியில்லை. Friday-க்குள்ள submit பண்ணலாமா?"},
    "quiz_request": {"purpose": "quiz_request", "lang": "en", "voice": "ta",
                     "text": "Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English."},
    "homework": {"purpose": "homework", "lang": "en", "voice": "ta",
                 "text": "Homework: exercise 6.2, questions 1 to 5, due Friday."},
    "search_hypotenuse": {"purpose": "voice_search", "lang": "ta", "voice": "ta",
                          "text": "Ma'am hypotenuse பத்தி என்ன சொன்னாங்க?"},
    "assistant_study": {"purpose": "assistant", "lang": "en", "voice": "en",
                        "text": "What should I study today?"},
    "edit_simpler": {"purpose": "voice_edit", "lang": "en", "voice": "ta",
                     "text": "Make point 4 simpler."},
    "recap_kavya": {"purpose": "student_recap", "lang": "ta", "voice": "ta",
                    "text": "இன்னைக்கு Pythagoras theorem படிச்சோம். a squared plus b squared equals c squared."},
}


def write_transcripts() -> None:
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    lecture = {"fixture_id": "lecture_pythagoras", "purpose": "lecture_segment", "detected_language": "ta",
               "segment_ms": 75000,
               "segments": [{"seq": i, "text": t, "detected_language": "ta"} for i, t in enumerate(LECTURE)]}
    (TRANSCRIPTS / "lecture_pythagoras.json").write_text(json.dumps(lecture, ensure_ascii=False, indent=2), encoding="utf-8")
    for fid, fx in SHORT.items():
        data = {"fixture_id": fid, "purpose": fx["purpose"], "text": fx["text"], "detected_language": fx["lang"]}
        (TRANSCRIPTS / f"{fid}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(SHORT) + 1} transcript fixtures to {TRANSCRIPTS}")


def _to_wav16k(src: Path, dst: Path, pad_ms: int = 0) -> None:
    filt = ["-af", f"apad=pad_dur={pad_ms / 1000}"] if pad_ms else []
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), *filt, "-ac", "1", "-ar", "16000",
                    "-sample_fmt", "s16", str(dst)], check=True)


async def _tts(text: str, voice: str, out: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(text, voice, rate="-8%").save(str(out))


async def write_audio() -> None:
    import tempfile

    AUDIO.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    for fid, fx in SHORT.items():
        mp3 = tmp / f"{fid}.mp3"
        await _tts(fx["text"], VOICE[fx["voice"]], mp3)
        _to_wav16k(mp3, AUDIO / f"{fid}.wav")
        print("audio", fid)
    # the lecture: each segment synthesised, padded with ~1.2 s of silence, concatenated
    parts = []
    for i, text in enumerate(LECTURE):
        mp3 = tmp / f"lec_{i:02d}.mp3"
        await _tts(text, VOICE["ta"], mp3)
        wav = tmp / f"lec_{i:02d}.wav"
        _to_wav16k(mp3, wav, pad_ms=1200)
        parts.append(wav)
        print("lecture part", i)
    listfile = tmp / "list.txt"
    listfile.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listfile),
                    "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", str(AUDIO / "lecture_pythagoras.wav")], check=True)
    # Phase 0 spike set (plan names) as copies
    spike = AUDIO / "spike"
    spike.mkdir(exist_ok=True)
    for name, src in {"teacher_tanglish": parts[3], "doubt_tanglish": AUDIO / "doubt_hypotenuse.wav",
                      "student_wrong": AUDIO / "student_wrong.wav", "attendance": AUDIO / "attendance.wav",
                      "parent_ta": AUDIO / "parent_ta.wav"}.items():
        (spike / f"{name}.wav").write_bytes(Path(src).read_bytes())
    print("wrote audio to", AUDIO)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", action="store_true", help="also synthesise WAVs with edge-tts (needs internet + ffmpeg)")
    args = ap.parse_args()
    write_transcripts()
    if args.audio:
        asyncio.run(write_audio())


if __name__ == "__main__":
    main()

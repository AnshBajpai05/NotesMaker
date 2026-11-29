"""context.build per purpose, audio helpers, quality checks."""

from __future__ import annotations

import numpy as np
import pytest

from app.models import User
from app.voice import audio, context, quality
from app.voice.types import ContextMaterials, Purpose, TranscribeExtra

TEACHER = User(id="t1", role="teacher", first_name="Lakshmi", last_name="Raman", lang="ta")
STUDENT = User(id="s1", role="student", first_name="Kavya", last_name="Selvam", lang="ta")
PARENT = User(id="p1", role="parent", first_name="Murugan", last_name="Kumar", lang="ta")
PRINCIPAL = User(id="h1", role="principal", first_name="Meenakshi", last_name="Sundaram", lang="en")

MAT = ContextMaterials(
    lecture_langs=["ta", "en"], concept_names=["Hypotenuse", "கர்ணம்"], concept_aliases=["longest side", "hypotenuse"],
    formula_words=["a squared"], roster_names=["Arjun Kumar", "Ravi Shankar"], staff_names=["Lakshmi Raman"],
    subject_words=["maths"], chapter_title="Triangles", textbook_sections=["exercise 6.2"], school_name="GHS",
    child_name="Arjun", teacher_name="Lakshmi Raman", prev_text="x" * 500, recent_transcript="ladder is the hypotenuse",
    selected_text="point four", content_text="1. a\n2. b",
)


def build(purpose: Purpose, user: User):
    return context.build(purpose, user, TranscribeExtra(materials=MAT))


def test_every_purpose_has_app_and_identity():
    for p in Purpose:
        user = {"teacher": TEACHER, "student": STUDENT, "parent": PARENT, "principal": PRINCIPAL}[
            next(iter(sorted(__import__("app.voice.types", fromlist=["PURPOSE_ROLES"]).PURPOSE_ROLES[p])))]
        lang, ctx = build(p, user)
        assert ctx["app"]["name"] == "NotesMate"
        assert ctx["app"]["type"] == context.APP_TYPE[p]
        assert ctx["user_identifier"] == user.id  # never a phone number or email
        assert ctx["user_first_name"] == user.first_name
        assert lang and all(len(code) == 2 for code in lang)
        assert len(ctx["dictionary_context"]) <= 100


def test_lecture_segment_recipe():
    lang, ctx = build(Purpose.LECTURE_SEGMENT, TEACHER)
    assert lang == ["ta", "en"]
    assert ctx["dictionary_context"][:2] == ["Hypotenuse", "கர்ணம்"]  # concept names first
    assert "longest side" in ctx["dictionary_context"]
    assert "Lakshmi Raman" in ctx["dictionary_context"]
    assert ctx["textbox_contents"]["before_text"] == "x" * 300
    # aliases dedupe case-insensitively against names
    assert sum(1 for t in ctx["dictionary_context"] if t.lower() == "hypotenuse") == 1


def test_attendance_uses_full_roster():
    lang, ctx = build(Purpose.ATTENDANCE, TEACHER)
    assert lang == ["ta", "en"]
    assert ctx["dictionary_context"] == ["Arjun Kumar", "Ravi Shankar"]


def test_doubt_gets_recent_transcript():
    lang, ctx = build(Purpose.DOUBT, STUDENT)
    assert lang == ["ta", "en"]
    assert ctx["content_text"] == "ladder is the hypotenuse"
    assert ctx["app"]["type"] == "ai"


def test_voice_edit_selected_and_content():
    _, ctx = build(Purpose.VOICE_EDIT, TEACHER)
    assert ctx["textbox_contents"]["selected_text"] == "point four"
    assert ctx["content_text"].startswith("1. a")


def test_parent_question_single_language():
    lang, ctx = build(Purpose.PARENT_QUESTION, PARENT)
    assert lang == ["ta"]
    assert ctx["dictionary_context"][:2] == ["Arjun", "Lakshmi Raman"]
    assert ctx["app"]["type"] == "email"


def test_circular_dictionary():
    lang, ctx = build(Purpose.CIRCULAR, PRINCIPAL)
    assert lang == ["en"]
    assert ctx["dictionary_context"][0] == "GHS"
    assert "PTM" in ctx["dictionary_context"]


def test_dictionary_cap():
    terms = [f"t{i}" for i in range(300)]
    assert len(context.build_dictionary(terms)) == 100


# ---- audio -------------------------------------------------------------------------------------
def tone(seconds: float, sr: int = 16000, amp: float = 0.3) -> np.ndarray:
    t = np.arange(int(seconds * sr)) / sr
    return (amp * np.sin(2 * np.pi * 220 * t) * 32767).astype(np.int16)


def test_wav_roundtrip():
    pcm = tone(1.0)
    wav = audio.build_wav(pcm)
    assert len(wav) == 44 + len(pcm) * 2
    info = audio.parse_wav(wav)
    assert info and info.sample_rate == 16000 and info.channels == 1 and info.bits == 16
    assert np.array_equal(audio.pcm16(wav), pcm)
    assert audio.duration_ms(wav) == 1000


def test_resample_stereo_48k_to_16k_mono():
    sr = 48000
    t = np.arange(sr) / sr
    x = (0.2 * np.sin(2 * np.pi * 300 * t) * 32767).astype("<i2")
    stereo = np.stack([x, x], axis=1).reshape(-1)
    import struct

    raw = stereo.tobytes()
    hdr = b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVE" + b"fmt " + struct.pack(
        "<IHHIIHH", 16, 1, 2, sr, sr * 4, 4, 16) + b"data" + struct.pack("<I", len(raw))
    out = audio.ensure_wav16k_mono_sync(hdr + raw)
    info = audio.parse_wav(out)
    assert info and info.sample_rate == 16000 and info.channels == 1
    assert abs(audio.duration_ms(out) - 1000) <= 2


def test_split_on_silence_cuts_in_the_gap():
    pcm = np.concatenate([tone(4), np.zeros(8000, dtype=np.int16), tone(4)])
    a, b = audio.split_on_silence(audio.build_wav(pcm))
    da, db = audio.duration_ms(a), audio.duration_ms(b)
    assert 4000 <= da <= 4500 and da + db == audio.duration_ms(audio.build_wav(pcm))


def test_segmenter_rule():
    # 50 s speech, 0.5 s silence, 50 s speech -> cut right after the silence (>= 45 s rule)
    pcm = np.concatenate([tone(50), np.zeros(8000, dtype=np.int16), tone(50)])
    segs = audio.segment_pcm(pcm)
    assert len(segs) == 2
    assert 50_000 <= segs[1][0] <= 50_600
    # no silence -> hard cut at 90 s
    segs = audio.segment_pcm(tone(100))
    assert segs[0][1].shape[0] == 90 * 16000 and segs[1][0] == 90_000


# ---- quality ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,audio_ms,voiced,lang,detected,ok", [
    ("", 4000, 3000, ["ta"], None, False),
    ("hello", 20000, 18000, ["en"], "en", False),  # 1 word for 18 s of speech
    ("இன்னைக்கு Pythagoras theorem பார்க்கப் போறோம்", 4000, 3500, ["ta", "en"], "ta", True),
    ("Pythagoras theorem", 3000, 2500, ["ta"], "en", False),  # single forced lang, detected other
    ("xqz vbn", 3000, 2000, ["ta", "en"], "ta", False),  # no Tamil script, no English words
    ("the hypotenuse is the longest side", 3000, 2500, ["ta", "en"], "ta", True),
])
def test_quality(text, audio_ms, voiced, lang, detected, ok):
    assert quality.check(text, audio_ms, voiced, lang, detected)[0] is ok

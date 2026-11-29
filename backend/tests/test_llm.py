"""LLM layer: schema transform, language filling, validation retry, and the mock heuristics."""

from __future__ import annotations

import json

import pytest

from app.content import pythagoras as content
from app.llm import client
from app.llm.schemas import AttendanceOut, DoubtClustersOut, GradeOut, NotesDocOut, QuizOut
from app.voice.mock import fixtures


def test_tool_schema_has_required_language_keys_and_no_refs():
    schema = client.tool_schema(NotesDocOut, ["ta", "en", "hi"])
    text = json.dumps(schema)
    assert "$ref" not in text and "x-ml" not in text and "additionalProperties" not in text
    title = schema["properties"]["title"]
    assert title["required"] == ["ta", "en", "hi"]


def test_fill_langs_patches_missing_language():
    base = client._base_schema(GradeOut)
    raw = {"ideas_hit": [], "ideas_missed": ["x"], "misconceptions": [], "feedback": {"en": "Good"},
           "follow_up_question": {"en": "Why?", "ta": "ஏன்?"}, "revise": [{"idea_key": "x", "text": {"en": "Look"}}]}
    out = client.fill_langs(base, raw, ["ta", "en"])
    assert out["feedback"] == {"en": "Good", "ta": "Good"}
    assert out["revise"][0]["text"]["ta"] == "Look"
    GradeOut.model_validate(out)


async def test_validation_retry_then_success(monkeypatch, seeded):
    monkeypatch.setattr(client, "active_provider", lambda: "anthropic")
    monkeypatch.setattr(client, "provider_chain", lambda: [("anthropic", "test-model")])
    calls = []

    async def fake_raw(provider, model, system, user, tool_name, schema, timeout_s=None):
        calls.append(user)
        if len(calls) == 1:
            return {"absent_ids": "not-a-list", "unmatched_names": [], "confidence": 1}
        return {"absent_ids": ["a"], "unmatched_names": [], "confidence": 0.9}

    monkeypatch.setattr(client, "_raw_call", fake_raw)
    out = await client.call_tool("parse_attendance", {"transcript": "x", "roster": []}, AttendanceOut, ["en"])
    assert out.absent_ids == ["a"] and len(calls) == 2
    assert "failed validation" in calls[1]


async def test_provider_failure_falls_back_to_mock(monkeypatch, seeded):
    monkeypatch.setattr(client, "active_provider", lambda: "gemini")
    monkeypatch.setattr(client, "provider_chain", lambda: [("gemini", "m1"), ("groq", "m2")])
    seen = []

    async def boom(provider, model, *a, **k):
        seen.append(model)
        raise client.LlmError("429 rate limited")

    monkeypatch.setattr(client, "_raw_call", boom)
    out = await client.call_tool("parse_attendance", {"transcript": "All present", "roster": []}, AttendanceOut, ["en"])
    assert out.absent_ids == []
    assert seen == ["m1", "m1", "m2", "m2"]  # each model retried once, then next model, then mock


def _theorem_payload(text: str) -> dict:
    by_key = {c["key"]: c for c in content.CONCEPTS}
    theorem = by_key["pythagoras_formula"]
    ideas = [dict(i, follow_up=by_key[i["concept_key"]]["follow_up"]) for i in theorem["key_ideas"]]
    return {"concept": {"key": "pythagoras_formula", "follow_up": theorem["follow_up"]}, "key_ideas": ideas,
            "transcript": text}


async def test_mock_grader_catches_the_wrong_explanation(seeded):
    out = await client.call_tool("grade_explanation", _theorem_payload(fixtures()["student_wrong"]["text"]), GradeOut, ["ta", "en"])
    assert "right_angled_triangle" in out.ideas_hit
    assert {"formula", "hypotenuse_is_c"} <= set(out.ideas_missed)
    assert out.misconceptions and "plus b" in out.misconceptions[0].said
    assert out.feedback["ta"] and out.feedback["en"]


async def test_mock_grader_kavya_misses_only_hypotenuse(seeded):
    out = await client.call_tool("grade_explanation", _theorem_payload(fixtures()["kavya_explain"]["text"]), GradeOut, ["ta", "en"])
    assert set(out.ideas_hit) == {"right_angled_triangle", "formula"}
    assert out.ideas_missed == ["hypotenuse_is_c"]
    assert "hypotenuse" in out.feedback["en"]


@pytest.mark.parametrize("text,expected", [
    ("Attendance: all present except Arjun, Ravi, Meena and Divya.", {"Arjun", "Ravi", "Meena", "Divya"}),
    ("All present except Ravee and Meenaa", {"Ravi", "Meena"}),  # STT misspellings
    ("Everyone is present today", set()),
])
async def test_mock_attendance(seeded, text, expected):
    roster = [{"id": n, "first": n, "last": "X"} for n in ["Arjun", "Ravi", "Meena", "Divya", "Kavya", "Rahul"]]
    out = await client.call_tool("parse_attendance", {"transcript": text, "roster": roster}, AttendanceOut, ["en"])
    assert set(out.absent_ids) == expected


async def test_mock_quiz_honours_count_and_mix(seeded):
    concepts = [{"key": c["key"], "cues": c["cues"], "name": c["name"]} for c in content.CONCEPTS]
    out = await client.call_tool("make_quiz", {"request": fixtures()["quiz_request"]["text"], "concepts": concepts},
                                 QuizOut, ["ta", "en"])
    assert len(out.questions) == 5
    assert [q.difficulty for q in out.questions].count("easy") == 2
    assert [q.difficulty for q in out.questions].count("hard") == 3
    for q in out.questions:
        assert len(q.options) == 4 and 0 <= q.answer_index < 4 and q.prompt["ta"]


async def test_mock_doubt_clustering(seeded):
    concepts = [{"key": c["key"], "cues": c["cues"], "aliases": c["aliases"], "confusion_summary": c["confusion_summary"],
                 "revise": c["revise"]} for c in content.CONCEPTS]
    fx = fixtures()
    doubts = [{"id": f"d{i}", "offset_ms": 680_000 + i * 15_000, "text": fx[k]["text"]}
              for i, k in enumerate(["doubt_hypotenuse", "doubt_ladder", "doubt_which_c", "doubt_opposite", "doubt_longest"])]
    doubts.append({"id": "bad", "offset_ms": 700_000, "text": "you are stupid"})
    out = await client.call_tool("cluster_doubts", {"doubts": doubts, "concepts": concepts}, DoubtClustersOut, ["ta", "en"])
    assert out.flagged_doubt_ids == ["bad"]
    big = max(out.clusters, key=lambda c: len(c.doubt_ids))
    assert big.concept_key == "hypotenuse_identification" and len(big.doubt_ids) == 5
    assert big.summary["en"] == "Which side is the hypotenuse?"

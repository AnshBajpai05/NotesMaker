"""The simplification + all-Indian-languages changes: 3 roles / family app, once-a-day attendance,
doubts at home, lecture replay, language registry and per-language speech routing."""

from __future__ import annotations

from sqlmodel import select

from app import langs
from app.db import new_session
from app.models import Attendance, Doubt, Lecture, Note, User
from app.services.common import drain_tasks
from tests.conftest import as_, persona_id


# ---- language registry ------------------------------------------------------------------------
def test_registry_has_all_scheduled_languages():
    scheduled = {"as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai", "ml", "mni", "mr", "ne", "or",
                 "pa", "sa", "sat", "sd", "ta", "te", "ur"}
    assert scheduled <= set(langs.CODES) and "en" in langs.CODES and len(langs.CODES) == 23
    assert all(lang.sarvam_stt for lang in langs.LANGS)  # Sarvam covers every one
    assert langs.get("or").sarvam_stt == "od-IN"


def test_wispr_one_explicit_language_per_request():
    assert langs.wispr_language_list(["ta", "en"]) == ["ta", "en"]
    assert langs.wispr_language_list(["ta", "bn", "en"]) == ["ta", "en"]  # two "must select" -> keep the first
    assert langs.wispr_language_list(["ur", "hi"]) == ["ur", "hi"]
    assert langs.wispr_language_list(["mr", "en"]) == ["en"]  # Marathi not confirmed for Wispr


def test_stt_chain_per_language(monkeypatch):
    from app.config import reset_settings_cache
    from app.voice.router import auto_order

    assert auto_order("ta")[0] == "wispr"
    assert auto_order("mr") == ["sarvam", "groq"]  # Sarvam first; Wispr skipped until tested
    assert auto_order("or") == ["sarvam"]  # Whisper has no Odia
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    monkeypatch.setenv("STT_PROVIDER_CHAIN_DEFAULT", "auto")
    reset_settings_cache()
    try:
        from app.voice.router import chain_for

        assert chain_for("sat") == ["sarvam"]
    finally:
        monkeypatch.undo()
        reset_settings_cache()


def test_tts_fallback_voice_reads_the_same_script():
    for lang in langs.LANGS:
        if lang.tts_fallback:
            assert langs.get(lang.tts_fallback).script == lang.script, lang.code


def test_tts_never_english_voice_for_indian_text():
    from app.tts.service import EDGE_VOICES

    for lang in langs.LANGS:
        if lang.code == "en":
            continue
        voice = langs.tts_voice_lang(lang.code, lambda c: c in EDGE_VOICES)
        assert voice != "en"


async def test_langs_endpoint_and_any_language_choice(client):
    r = await client.get("/api/langs")
    assert r.status_code == 200 and len(r.json()) == 23
    F = as_("arjun_father")
    r = await client.patch("/api/me", json={"lang": "or"}, headers=F)
    assert r.status_code == 200 and r.json()["lang"] == "or"
    with new_session() as s:  # the child follows the family language
        assert s.get(User, persona_id("arjun")).lang == "or"
    assert (await client.patch("/api/me", json={"lang": "xx"}, headers=F)).status_code == 400
    await client.patch("/api/me", json={"lang": "ta"}, headers=F)


# ---- roles ----------------------------------------------------------------------------------------
async def test_family_acts_for_child_and_principal_is_teacher(client):
    F = as_("arjun_father")
    me = (await client.get("/api/me", headers=F)).json()
    assert me["role"] == "parent" and me["child"]["first_name"] == "Arjun"
    r = await client.post("/api/teach-amma", headers=F | {"X-Mock-Fixture": "teach_amma_kavya"})
    assert r.status_code == 200, r.text  # the child's practice works from the family login
    P = as_("principal")
    assert (await client.get("/api/teacher/today", headers=P)).status_code == 200
    assert (await client.get("/api/me", headers=P)).json()["is_admin"] is True


# ---- attendance once a day -----------------------------------------------------------------------
async def test_attendance_once_a_day_reused_by_later_periods(client):
    T = as_("teacher")
    sec = (await client.get("/api/me", headers=T)).json()["section"]["id"]
    l1 = (await client.post("/api/lectures", json={"section_id": sec, "subject": "maths", "duration_min": 5}, headers=T)).json()
    arjun = persona_id("arjun")
    r = await client.post("/api/attendance/confirm", json={"lecture_id": l1["id"], "absent_ids": [arjun], "source": "tap"}, headers=T)
    assert r.status_code == 200 and r.json()["present_count"] == r.json()["total"] - 1
    await client.post(f"/api/lectures/{l1['id']}/end", json={"expected_segments": 0}, headers=T)
    l2 = (await client.post("/api/lectures", json={"section_id": sec, "subject": "maths", "duration_min": 5}, headers=T)).json()
    reg = (await client.get(f"/api/lectures/{l2['id']}/attendance", headers=T)).json()
    assert reg["taken"] and reg["from_today"] and [a["first_name"] for a in reg["absent"]] == ["Arjun"]
    from app.services.catchup import absent_ids

    with new_session() as s:
        assert absent_ids(s, l2["id"]) == {arjun}
        assert not list(s.exec(select(Attendance).where(Attendance.lecture_id == l2["id"])))
    await client.post(f"/api/lectures/{l2['id']}/end", json={"expected_segments": 0}, headers=T)
    await drain_tasks()


# ---- doubts at home ---------------------------------------------------------------------------------
async def test_doubt_at_home_on_notes(client):
    with new_session() as s:
        kavya = s.get(User, persona_id("kavya"))
        note = s.exec(select(Note).join(Lecture, Note.lecture_id == Lecture.id)
                      .where(Note.status == "published", Lecture.section_id == kavya.section_id)).first()
        point = note.content["sections"][0]["points"][0]
        note_id = note.id
    F = as_("kavya_mother")  # the child asks on the family phone
    r = await client.post(f"/api/notes/{note_id}/doubts", data={"point_id": point["id"], "text": "hypotenuse na enna?"}, headers=F)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"]["en"] and body["point_id"] == point["id"]
    # tap only, no words
    r = await client.post(f"/api/notes/{note_id}/doubts", data={"point_id": point["id"]}, headers=F)
    assert r.status_code == 200
    await drain_tasks()
    with new_session() as s:
        ds = list(s.exec(select(Doubt).where(Doubt.note_id == note_id)))
        assert len(ds) == 2 and all(d.student_id == persona_id("kavya") for d in ds)
    view = (await client.get(f"/api/notes/{note_id}", headers=F)).json()
    assert any(rv["point_id"] == point["id"] for rv in view["revise_items"])  # answer landed in the notes
    T = as_("teacher")
    rows = (await client.get("/api/teacher/doubts", headers=T)).json()
    assert any(r["note_id"] == note_id and r["total"] >= 2 for r in rows)
    assert "kavya" not in str(rows).lower()  # anonymous for the teacher's grouped view


async def test_family_with_two_children_switches(client):
    from tests.test_lms import otp_token

    H, prof = await otp_token(client, "9840011001", "parent")
    me = (await client.get("/api/me", headers=H)).json()
    kids = {c["first_name"]: c for c in me["children"]}
    assert set(kids) == {"Kavya", "Karthik"}
    r = await client.post("/api/auth/switch-child", json={"parent_id": kids["Karthik"]["parent_id"]}, headers=H)
    assert r.status_code == 200
    H2 = {"Authorization": f"Bearer {r.json()['token']}"}
    me2 = (await client.get("/api/me", headers=H2)).json()
    assert me2["child"]["first_name"] == "Karthik" and me2["section"]["name"] == "8A"
    other = persona_id("arjun_father")  # not this family's
    assert (await client.post("/api/auth/switch-child", json={"parent_id": other}, headers=H2)).status_code == 403


async def test_note_translated_on_first_open(client, monkeypatch):
    """With an AI provider, a family language the notes aren't in is translated once and cached."""
    from app.llm import client as llm_client
    from app.llm.schemas import TranslateOut

    calls = []

    async def fake_call_tool(name, payload, model, langs=None):
        calls.append(name)
        assert name == "translate_note" and payload["target_code"] == "bn"
        return TranslateOut(items=[{"key": i["key"], "text": "বাংলা " + i["text"]} for i in payload["items"]])

    monkeypatch.setattr(llm_client, "active_provider", lambda: "gemini")
    monkeypatch.setattr(llm_client, "call_tool", fake_call_tool)
    F = as_("arjun_father")
    await client.patch("/api/me", json={"lang": "bn"}, headers=F)
    with new_session() as s:
        arjun = s.get(User, persona_id("arjun"))
        note = s.exec(select(Note).join(Lecture, Note.lecture_id == Lecture.id)
                      .where(Note.status == "published", Lecture.section_id == arjun.section_id)).first()
        note_id = note.id
    v = (await client.get(f"/api/notes/{note_id}", headers=F)).json()
    assert "bn" in v["langs"] and v["content"]["title"]["bn"].startswith("বাংলা")
    assert v["content"]["sections"][0]["points"][0]["text"]["bn"].startswith("বাংলা")
    v2 = (await client.get(f"/api/notes/{note_id}", headers=F)).json()
    assert v2["content"]["title"]["bn"] == v["content"]["title"]["bn"] and calls == ["translate_note"]  # cached
    await client.patch("/api/me", json={"lang": "ta"}, headers=F)

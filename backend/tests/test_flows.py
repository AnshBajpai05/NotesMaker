"""End-to-end flows on mock STT + mock LLM + mock TTS (the offline demo path)."""

from __future__ import annotations

import asyncio

import numpy as np
from sqlmodel import func, select

from app.db import new_session
from app.models import Concept, ConceptEvidence, Delivery, ReviseItem, User
from app.services.common import drain_tasks
from app.voice import audio
from tests.conftest import as_, persona_id


def wav(seconds: float = 2.0) -> bytes:
    t = np.arange(int(seconds * 16000)) / 16000
    return audio.build_wav((0.2 * np.sin(2 * np.pi * 180 * t) * 32767).astype(np.int16))


async def wait_status(client, lecture_id, status, headers, timeout=10.0):
    for _ in range(int(timeout / 0.1)):
        r = await client.get(f"/api/lectures/{lecture_id}", headers=headers)
        if r.json()["status"] == status:
            return r.json()
        await asyncio.sleep(0.1)
    raise AssertionError(f"lecture never reached {status}: {r.json()['status']}")


async def run_lecture(client, n_segments=4, absent=True):
    T = as_("teacher")
    me = (await client.get("/api/me", headers=T)).json()
    chapter_id = (await client.get(f"/api/sections/{me['section']['id']}", headers=T)).json()["chapters"][0]["id"]
    lec = (await client.post("/api/lectures", json={"section_id": me["section"]["id"], "chapter_id": chapter_id, "auto_publish": False},
                             headers=T)).json()
    lid = lec["id"]
    if absent:
        r = await client.post("/api/attendance/voice", data={"lecture_id": lid}, files={"audio": ("a.wav", wav(3), "audio/wav")},
                              headers=T | {"X-Mock-Fixture": "attendance"})
        assert r.status_code == 200, r.text
        parsed = r.json()
        assert {a["first_name"] for a in parsed["absent"]} == {"Arjun", "Rahul", "Meena", "Divya"}
        r = await client.post("/api/attendance/confirm", json={"lecture_id": lid, "absent_ids": [a["id"] for a in parsed["absent"]]},
                              headers=T)
        assert r.json()["present_count"] == 36
    for seq in range(n_segments):
        r = await client.post(f"/api/lectures/{lid}/segments", data={"seq": seq, "offset_ms": seq * 75000, "duration_ms": 75000},
                              files={"audio": ("s.wav", wav(), "audio/wav")}, headers=T)
        assert r.status_code == 202, r.text
    return lid, chapter_id


async def test_full_lecture_to_catchup(client):
    T = as_("teacher")
    lid, _ = await run_lecture(client, n_segments=12)
    # students can't see anything yet
    r = await client.post(f"/api/lectures/{lid}/end", json={"expected_segments": 12}, headers=T)
    assert r.status_code == 200
    data = await wait_status(client, lid, "draft", T)
    assert len(data["segments"]) == 12 and all(s["status"] == "done" for s in data["segments"])
    with new_session() as sess:  # raw WAV deleted (retention 0); only the compressed teacher replay is kept
        from app.models import TranscriptSegment as _TS

        segs = list(sess.exec(select(_TS).where(_TS.lecture_id == lid)))
        assert all(sg.audio_path is None for sg in segs)
    draft = (await client.get(f"/api/lectures/{lid}/draft", headers=T)).json()
    content = draft["content"]
    assert content["title"]["ta"] and content["title"]["en"]
    points = [p for s in content["sections"] for p in s["points"]]
    assert all(p["source_start_ms"] is not None for p in points)
    assert content["formulas"][0]["latex"] == "a^2 + b^2 = c^2"

    # approval gate: draft is invisible to students
    K = as_("kavya")
    r = await client.get(f"/api/notes/{draft['id']}", headers=K)
    assert r.status_code == 404

    r = await client.post(f"/api/lectures/{lid}/publish", headers=T)
    assert r.status_code == 200
    await drain_tasks()

    r = await client.get(f"/api/notes/{draft['id']}", headers=K)
    assert r.status_code == 200 and r.json()["status"] == "published"

    # Arjun (absent): notes + voice summary + homework + catch-up quiz; his father: absence alert in Tamil
    A = as_("arjun")
    home = (await client.get(f"/api/students/{persona_id('arjun')}/home", headers=A)).json()
    kinds = {d["kind"] for d in home["inbox"]}
    assert {"notes", "voice_summary", "homework", "catchup_quiz"} <= kinds
    F = as_("arjun_father")
    inbox = (await client.get(f"/api/parents/{persona_id('arjun_father')}/inbox", headers=F)).json()["inbox"]
    alert = next(d for d in inbox if d["kind"] == "absence_alert")
    assert alert["lang"] == "ta" and "அர்ஜுன்" in alert["text"]
    assert "செங்கோண" in alert["text"]

    # teacher catch-up status: 4 absent, none caught up yet
    st = (await client.get(f"/api/lectures/{lid}/catchup", headers=T)).json()
    assert st["total_absent"] == 4 and st["caught_up"] == 0
    # Arjun opens notes and finishes the catch-up quiz -> caught up
    notes_d = next(d for d in home["inbox"] if d["kind"] == "notes")
    await client.post(f"/api/deliveries/{notes_d['id']}/open", headers=A)
    quiz_id = next(d for d in home["inbox"] if d["kind"] == "catchup_quiz")["ref_id"]
    qv = (await client.get(f"/api/quizzes/{quiz_id}", headers=A)).json()
    assert len(qv["questions"]) == 3 and "answer_index" not in qv["questions"][0]
    r = await client.post(f"/api/quizzes/{quiz_id}/attempts", json={"answers": [
        {"question_id": q["id"], "chosen_index": 0} for q in qv["questions"]]}, headers=A)
    assert r.status_code == 200
    st = (await client.get(f"/api/lectures/{lid}/catchup", headers=T)).json()
    arjun = next(r for r in st["absent"] if r["student"]["first_name"] == "Arjun")
    assert arjun["caught_up"] and arjun["seconds_after_bell"] is not None and arjun["seconds_after_bell"] < 60

    # present students' parents got the daily line with their child's name
    with new_session() as s:
        daily = s.exec(select(Delivery).where(Delivery.kind == "parent_daily")).all()
        assert len(daily) == 36


async def test_explain_back_revise_box_under_formula_point(client):
    T = as_("teacher")
    lid, _ = await run_lecture(client, n_segments=12, absent=False)
    await client.post(f"/api/lectures/{lid}/end", json={"expected_segments": 12}, headers=T)
    await wait_status(client, lid, "draft", T)
    await client.post(f"/api/lectures/{lid}/publish", headers=T)
    await drain_tasks()
    K = as_("kavya")
    with new_session() as s:
        concept = s.exec(select(Concept).where(Concept.key == "pythagoras_formula")).one()
    r = await client.post("/api/explain-back", data={"concept_id": concept.id}, files={"audio": ("e.wav", wav(6), "audio/wav")},
                          headers=K | {"X-Mock-Fixture": "student_wrong"})
    assert r.status_code == 200, r.text
    res = r.json()
    assert "hypotenuse_is_c" in [m["key"] for m in res["misses"]]
    assert res["misconceptions"]
    item = next(i for i in res["revise_items"] if i["idea_key"] == "hypotenuse_is_c")
    assert item["point_id"] == "p4"  # the theorem / formula point
    note = (await client.get(f"/api/notes/{item['note_id']}", headers=K)).json()
    assert any(ri["point_id"] == "p4" for ri in note["revise_items"])
    # another student never sees Kavya's revise box
    other = (await client.get(f"/api/notes/{item['note_id']}", headers=as_("arjun"))).json()
    assert other["revise_items"] == []


async def test_dashboard_headline_matches_sql(client):
    K = as_("kavya")
    with new_session() as s:
        concept = s.exec(select(Concept).where(Concept.key == "pythagoras_formula")).one()
        hyp = s.exec(select(Concept).where(Concept.key == "hypotenuse_identification")).one()
    await client.post("/api/explain-back", data={"concept_id": concept.id}, headers=K | {"X-Mock-Fixture": "kavya_explain"})
    T = as_("teacher")
    me = (await client.get("/api/me", headers=T)).json()
    dash = (await client.get(f"/api/dashboard/section/{me['section']['id']}", headers=T)).json()
    top = dash["headlines"][0]
    assert top["key"] == "hypotenuse_identification"
    assert top["headline"]["en"] == "12 of 40 don't know which side is the hypotenuse"
    # independent SQL count of latest outcome per student
    with new_session() as s:
        students = s.exec(select(User.id).where(User.section_id == me["section"]["id"], User.role == "student")).all()
        misses = 0
        for sid in students:
            ev = s.exec(select(ConceptEvidence).where(ConceptEvidence.student_id == sid, ConceptEvidence.concept_id == hyp.id)
                        .order_by(ConceptEvidence.created_at.desc())).first()
            misses += int(bool(ev and ev.outcome == "miss"))
    assert misses == top["misses"] == 12


async def test_doubts_spike_and_revise_after_publish(client):
    T = as_("teacher")
    lid, _ = await run_lecture(client, n_segments=12, absent=False)
    students = ["kavya"]
    with new_session() as s:
        others = s.exec(select(User).where(User.role == "student", User.persona == None).limit(4)).all()  # noqa: E711
    headers = [as_("kavya")] + [{"X-Demo-User": o.id} for o in others]
    for i, h in enumerate(headers):
        r = await client.post("/api/doubts", data={"lecture_id": lid, "offset_ms": 11 * 60000 + i * 10000},
                              headers=h | {"X-Mock-Fixture": ["doubt_hypotenuse", "doubt_ladder", "doubt_which_c",
                                                              "doubt_opposite", "doubt_longest"][i]})
        assert r.status_code == 200, r.text
    conf = (await client.post(f"/api/lectures/{lid}/cluster", headers=T)).json()
    assert conf["minutes"] == [{"minute": 11, "count": 5}]
    top = conf["clusters"][0]
    assert top["count"] == 5 and top["minute"] == 12
    assert top["label"]["en"] == "5 students confused at minute 12: Which side is the hypotenuse?"
    # teacher view carries no student identity
    assert "student_id" not in str(conf)
    await client.post(f"/api/lectures/{lid}/end", json={"expected_segments": 12}, headers=T)
    await wait_status(client, lid, "draft", T)
    await client.post(f"/api/lectures/{lid}/publish", headers=T)
    await drain_tasks()
    with new_session() as s:
        n = s.exec(select(func.count()).select_from(ReviseItem).where(ReviseItem.source == "doubt")).one()
    assert n == 5
    del students


async def test_circular_reaches_parents_in_their_language(client):
    P = as_("principal")
    r = await client.post("/api/circulars/voice", headers=P | {"X-Mock-Fixture": "circular_ptm"},
                          files={"audio": ("c.wav", wav(10), "audio/wav")})
    assert r.status_code == 200, r.text
    circ = r.json()["circular"]
    assert {p["lang"] for p in circ["previews"]} == {"en", "ta", "hi"}
    sent = (await client.post(f"/api/circulars/{circ['id']}/send", headers=P)).json()
    assert sent["recipients"] == 40
    ta_inbox = (await client.get(f"/api/parents/{persona_id('arjun_father')}/inbox", headers=as_("arjun_father"))).json()["inbox"]
    hi_inbox = (await client.get(f"/api/parents/{persona_id('rahul_mother')}/inbox", headers=as_("rahul_mother"))).json()["inbox"]
    assert next(d for d in ta_inbox if d["kind"] == "circular")["lang"] == "ta"
    hi = next(d for d in hi_inbox if d["kind"] == "circular")
    assert hi["lang"] == "hi" and "अभिभावक" in hi["text"]


async def test_teach_amma_sends_parent_voice_note_and_finds_gap(client):
    r = await client.post("/api/teach-amma", headers=as_("kavya") | {"X-Mock-Fixture": "teach_amma_kavya"})
    assert r.status_code == 200, r.text  # yesterday's seeded lecture is published
    res = r.json()
    assert res["parents_notified"] and res["parents_notified"][0]["lang"] == "ta"
    inbox = (await client.get(f"/api/parents/{persona_id('kavya_mother')}/inbox", headers=as_("kavya_mother"))).json()["inbox"]
    note = next(d for d in inbox if d["kind"] == "teach_amma")
    assert "கவ்யா" in note["text"]


async def test_roles_enforced(client):
    A = as_("arjun")
    r = await client.post("/api/lectures", json={"section_id": "x"}, headers=A)
    assert r.status_code == 403
    r = await client.get(f"/api/parents/{persona_id('arjun_father')}/inbox", headers=as_("kavya_mother"))
    assert r.status_code == 403
    r = await client.get(f"/api/students/{persona_id('kavya')}/home", headers=as_("arjun_father"))
    assert r.status_code == 403
    r = await client.get(f"/api/students/{persona_id('arjun')}/home", headers=as_("arjun_father"))
    assert r.status_code == 200


async def test_consent_gate(client):
    F = as_("arjun_father")
    await client.post("/api/parents/consent", json={"granted": False}, headers=F)
    r = await client.post("/api/voice/transcribe", data={"purpose": "doubt"}, headers=as_("arjun") | {"X-Mock-Fixture": "doubt_ladder"})
    assert r.status_code == 403
    await client.post("/api/parents/consent", json={"granted": True}, headers=F)
    r = await client.post("/api/voice/transcribe", data={"purpose": "doubt"}, headers=as_("arjun") | {"X-Mock-Fixture": "doubt_ladder"})
    assert r.status_code == 200 and r.json()["provider"] == "mock"


async def test_demo_run_all(client):
    r = await client.post("/api/demo/run-all")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["explain"]["misses"] == ["hypotenuse_is_c"]
    assert out["circular"]["recipients"] == 40
    assert "finding_missing_side" in out["teach_amma"]["misses"]
    await drain_tasks()


async def test_homework_by_voice_reaches_students_and_parents(client):
    T = as_("teacher")
    me = (await client.get("/api/me", headers=T)).json()
    r = await client.post("/api/homework/voice", data={"section_id": me["section"]["id"]}, headers=T | {"X-Mock-Fixture": "homework"})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["homework"]["exercise"] == "6.2" and res["homework"]["due"] == "Friday"
    assert res["students"] == 40 and res["parents"] == 40
    inbox = (await client.get(f"/api/parents/{persona_id('arjun_father')}/inbox", headers=as_("arjun_father"))).json()["inbox"]
    hw = next(d for d in inbox if d["kind"] == "homework")
    assert hw["lang"] == "ta" and "6.2" in hw["text"]


async def test_demo_quiz_keeps_headline(client):
    await client.post("/api/demo/step/lecture", json={"seconds_per_segment": 0.01})
    await asyncio.sleep(0.5)
    await client.post("/api/demo/step/bell")
    await client.post("/api/demo/step/publish")
    await client.post("/api/demo/step/explain")
    await client.post("/api/demo/step/quiz")
    await drain_tasks()
    T = as_("teacher")
    me = (await client.get("/api/me", headers=T)).json()
    dash = (await client.get(f"/api/dashboard/section/{me['section']['id']}", headers=T)).json()
    assert dash["headlines"][0]["headline"]["en"] == "12 of 40 don't know which side is the hypotenuse"


async def test_dictated_text_skips_stt(client):
    """Wispr Flow desktop dictation (or typing) goes straight to the same endpoint, no audio, no STT."""
    with new_session() as s:
        concept = s.exec(select(Concept).where(Concept.key == "pythagoras_formula")).one()
    r = await client.post("/api/explain-back", data={"concept_id": concept.id,
                          "text": "It is for right angle triangles and a plus b equals c"}, headers=as_("kavya"))
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["heard"].startswith("It is for right angle") and res["meta"] is None
    assert "formula" in [m["key"] for m in res["misses"]] and res["misconceptions"]

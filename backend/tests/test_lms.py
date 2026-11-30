"""School LMS: logins, NotesMaker auto-end + auto-publish, portal pages, gradebook, homework."""

from __future__ import annotations

import asyncio
from datetime import timedelta

import numpy as np
from sqlmodel import select

from app.db import new_session, utcnow
from app.models import Lecture, TimetableSlot, User
from app.services.common import drain_tasks
from app.voice import audio


def wav(seconds: float = 2.0) -> bytes:
    t = np.arange(int(seconds * 16000)) / 16000
    return audio.build_wav((0.2 * np.sin(2 * np.pi * 180 * t) * 32767).astype(np.int16))


async def staff_token(client, staff_id="T101"):
    r = await client.post("/api/auth/staff", json={"staff_id": staff_id, "password": "demo123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


async def otp_token(client, phone: str, pick: str):
    r = await client.post("/api/auth/otp/request", json={"phone": phone})
    assert r.status_code == 200, r.text
    code = r.json()["demo_otp"]
    bad = await client.post("/api/auth/otp/verify", json={"phone": phone, "code": "000000"})
    assert bad.status_code == 400
    r = await client.post("/api/auth/otp/verify", json={"phone": phone, "code": code})
    assert r.status_code == 200, r.text
    prof = r.json()["user"]
    assert prof["role"] == "parent"  # family app: no profile picker, the child uses the parent's login
    return {"Authorization": f"Bearer {r.json()['token']}"}, prof


async def test_demo_keyword_login(client, monkeypatch):
    demo = (await client.get("/api/auth/demo-accounts")).json()
    assert {"rahul", "kavya", "lakshmi"} <= {q["keyword"] for q in demo["quick"]}
    for kw, role, name in [("Rahul", "parent", "Sunita"), ("lakshmi", "teacher", "Lakshmi"), ("t101", "teacher", "Lakshmi"),
                           ("principal", "principal", None)]:
        r = await client.post("/api/auth/demo-login", json={"keyword": kw})
        assert r.status_code == 200, r.text
        me = (await client.get("/api/me", headers={"Authorization": f"Bearer {r.json()['token']}"})).json()
        assert me["role"] == role and (name is None or me["first_name"] == name)
    assert (await client.post("/api/auth/demo-login", json={"keyword": "nobody"})).status_code == 404
    monkeypatch.setenv("DEMO_QUICK_LOGIN", "false")
    from app.config import reset_settings_cache

    reset_settings_cache()
    try:
        assert (await client.post("/api/auth/demo-login", json={"keyword": "rahul"})).status_code == 404
        assert (await client.get("/api/auth/demo-accounts")).json()["quick"] == []
        assert (await client.post("/api/auth/otp/request", json={"phone": "9840011006"})).status_code == 200  # OTP unchanged
    finally:
        monkeypatch.undo()
        reset_settings_cache()


async def test_logins(client):
    bad = await client.post("/api/auth/staff", json={"staff_id": "T101", "password": "nope"})
    assert bad.status_code == 401
    T = await staff_token(client)
    assert (await client.get("/api/me", headers=T)).json()["first_name"] == "Lakshmi"
    with new_session() as s:
        arjun = s.exec(select(User).where(User.first_name == "Arjun", User.role == "student")).one()
        dad = s.exec(select(User).where(User.child_id == arjun.id)).one()
    S, prof = await otp_token(client, dad.phone, "parent")
    assert prof["child"] == "Arjun"
    me = (await client.get("/api/me", headers=S)).json()
    assert me["role"] == "parent" and me["child"]["first_name"] == "Arjun"
    # the child's actions work from the family login (acting for the child)
    notes = await client.get(f"/api/students/{me['child']['id']}/notes", headers=S)
    assert notes.status_code == 200
    await asyncio.sleep(0)
    with new_session() as s:  # allow a second OTP right away in the test
        from app.models import OtpCode

        for o in s.exec(select(OtpCode)):
            o.created_at = utcnow() - timedelta(minutes=1)
            s.add(o)
        s.commit()
    P, _ = await otp_token(client, "+91 " + dad.phone, "parent")
    assert (await client.get("/api/me", headers=P)).json()["first_name"] == dad.first_name
    r = await client.post("/api/auth/otp/request", json={"phone": "9999999999"})
    assert r.status_code == 404
    await client.post("/api/auth/logout", headers=S)
    assert (await client.get("/api/me", headers=S)).status_code == 401


async def test_notesmaker_slot_auto_end_and_publish(client):
    """Teacher presses ON for a period; the server bell ends it; notes reach the portal with no click."""
    T = await staff_token(client)
    today = (await client.get("/api/teacher/today", headers=T)).json()
    assert today["slots"], "demo clock: today always has periods"
    live = next(s for s in today["slots"] if s["state"] == "live")
    assert live["subject"] == "maths" and live["section"] == "8B"
    lec = (await client.post("/api/lectures", json={"section_id": live["section_id"], "slot_id": live["id"]},
                             headers=T)).json()
    assert lec["scheduled_end_at"]
    for seq in range(12):
        await client.post(f"/api/lectures/{lec['id']}/segments", data={"seq": seq, "offset_ms": seq * 75000, "duration_ms": 75000},
                          files={"audio": ("s.wav", wav(), "audio/wav")}, headers=T)
    from app.services.lectures import bell_loop

    with new_session() as s:  # fast-forward the clock past the period's end
        row = s.get(Lecture, lec["id"])
        row.scheduled_end_at = utcnow() - timedelta(seconds=60)
        s.add(row)
        s.commit()
    task = asyncio.create_task(bell_loop())
    for _ in range(150):
        await asyncio.sleep(0.1)
        with new_session() as s:
            if s.get(Lecture, lec["id"]).status == "published":
                break
    task.cancel()
    await drain_tasks()
    with new_session() as s:
        assert s.get(Lecture, lec["id"]).status == "published"
        kavya = s.exec(select(User).where(User.first_name == "Kavya", User.role == "student")).one()
    home = (await client.get("/api/portal/home", headers={"X-Demo-User": kavya.id})).json()
    assert home["notes_today"] >= 1
    slot_today = next(x for x in home["today"] if x["id"] == live["id"])
    assert slot_today["lecture"]["note_id"]
    hw = (await client.get("/api/portal/homework", headers={"X-Demo-User": kavya.id})).json()
    assert any(h["source"] == "notes" for h in hw)  # homework set in class became a portal item


async def test_portal_pages_for_student_and_parent(client):
    with new_session() as s:
        kavya = s.exec(select(User).where(User.first_name == "Kavya", User.role == "student")).one()
        mum = s.exec(select(User).where(User.child_id == kavya.id)).one()
    hw = []
    for h in ({"X-Demo-User": kavya.id}, {"X-Demo-User": mum.id}):
        g = (await client.get("/api/portal/grades", headers=h)).json()
        assert g["overall_pct"] and len(g["subjects"]) == 5 and g["tests"][0]["class_avg_pct"]
        a = (await client.get("/api/portal/attendance", headers=h)).json()
        assert a["total"] > 0 and a["pct"] is not None
        hw = (await client.get("/api/portal/homework", headers=h)).json()
        assert len(hw) >= 5
        tt = (await client.get("/api/portal/timetable", headers=h)).json()
        assert len(tt["grid"]) == 6 and len(tt["grid"][0]) == 8
    pending = next(x for x in hw if x["state"] != "done")
    r = await client.post(f"/api/portal/homework/{pending['id']}/done", json={"done": True}, headers={"X-Demo-User": kavya.id})
    assert r.status_code == 200
    hw2 = (await client.get("/api/portal/homework", headers={"X-Demo-User": kavya.id})).json()
    assert next(x for x in hw2 if x["id"] == pending["id"])["state"] == "done"


async def test_teacher_gradebook_and_homework(client):
    T = await staff_token(client)
    classes = (await client.get("/api/teacher/classes", headers=T)).json()
    c8b = next(c for c in classes if c["section"] == "8B")
    gb = (await client.get(f"/api/teacher/gradebook?section_id={c8b['section_id']}&subject=maths", headers=T)).json()
    assert len(gb["assessments"]) == 3 and len(gb["students"]) == 40
    a = (await client.post("/api/teacher/assessments", json={"section_id": c8b["section_id"], "subject": "maths",
                                                             "title": "Pythagoras quiz", "max_marks": 10}, headers=T)).json()
    sid = gb["students"][0]["id"]
    r = await client.put(f"/api/teacher/assessments/{a['id']}/marks",
                         json={"marks": {sid: 9, gb["students"][1]["id"]: 12}}, headers=T)
    assert r.json()["saved"] == 2
    gb = (await client.get(f"/api/teacher/gradebook?section_id={c8b['section_id']}&subject=maths", headers=T)).json()
    assert gb["students"][1]["marks"][a["id"]] == 10  # clamped to max
    r = await client.post("/api/teacher/homework", json={"section_id": c8b["section_id"], "subject": "maths",
                                                         "text": "Exercise 6.2 questions 1 to 5", "due_date": "2026-12-04"},
                          headers=T)
    assert r.json()["students"] == 40
    hw = (await client.get(f"/api/teacher/homework?section_id={c8b['section_id']}", headers=T)).json()
    assert hw[0]["due_date"] == "2026-12-04" and hw[0]["total"] == 40
    st = (await client.get(f"/api/teacher/students?section_id={c8b['section_id']}", headers=T)).json()
    assert len(st["students"]) == 40 and st["students"][0]["attendance_pct"] is not None
    with new_session() as s:
        assert s.exec(select(TimetableSlot)).first() is not None

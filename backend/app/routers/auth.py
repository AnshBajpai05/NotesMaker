"""Login. Staff: staff ID + password. Families: the parent's phone number + OTP, straight into the family
app (the child uses the same phone and login; no profile picker). SMS is not wired on the free tier: in DEMO_MODE the
OTP is returned to the client (shown as a "demo SMS"); otherwise it is only logged server-side."""

from __future__ import annotations

import logging
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import current_user
from app.config import get_settings
from app.db import aware, get_session, utcnow
from app.models import AuthSession, OtpCode, Section, User
from app.school import normalize_phone, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
log = logging.getLogger("notesmate.auth")
SESSION_DAYS = 90  # families stay logged in on their phone


def _new_session(session: Session, user_id: str | None, phone: str | None = None, minutes: int | None = None) -> str:
    token = secrets.token_urlsafe(32)
    exp = utcnow() + (timedelta(minutes=minutes) if minutes else timedelta(days=SESSION_DAYS))
    session.add(AuthSession(token=token, user_id=user_id, phone=phone, expires_at=exp))
    session.commit()
    return token


def _brief(session: Session, u: User) -> dict:
    sec_id = u.section_id
    child = session.get(User, u.child_id) if u.child_id else None
    if child:
        sec_id = child.section_id
    sec = session.get(Section, sec_id) if sec_id else None
    return {"id": u.id, "role": u.role, "first_name": u.first_name, "last_name": u.last_name, "relation": u.relation,
            "section": sec.name if sec else None, "child": child.first_name if child else None}


class StaffLogin(BaseModel):
    staff_id: str
    password: str


@router.post("/staff")
async def staff_login(body: StaffLogin, session: Session = Depends(get_session)) -> dict:
    user = session.exec(select(User).where(User.staff_id == body.staff_id.strip().upper())).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Staff ID or password is wrong")
    return {"token": _new_session(session, user.id), "user": _brief(session, user)}


class OtpRequest(BaseModel):
    phone: str


def _family(session: Session, phone: str) -> list[User]:
    parents = list(session.exec(select(User).where(User.role == "parent", User.phone == phone)))
    people: list[User] = []
    for p in parents:
        child = session.get(User, p.child_id) if p.child_id else None
        if child:
            people.append(child)
        people.append(p)
    return people


@router.post("/otp/request")
async def otp_request(body: OtpRequest, request: Request, session: Session = Depends(get_session)) -> dict:
    phone = normalize_phone(body.phone)
    if len(phone) != 10:
        raise HTTPException(400, "Enter the 10-digit mobile number")
    if not _family(session, phone):
        raise HTTPException(404, "This number isn't registered with the school. Ask the class teacher to add it.")
    recent = session.exec(select(OtpCode).where(OtpCode.phone == phone).order_by(OtpCode.created_at.desc())).first()
    if recent and (utcnow() - aware(recent.created_at)).total_seconds() < 20:
        raise HTTPException(429, "Please wait a few seconds before asking for another code")
    code = f"{secrets.randbelow(900000) + 100000}"
    session.add(OtpCode(phone=phone, code=code, expires_at=utcnow() + timedelta(minutes=5)))
    session.commit()
    log.info("OTP for %s******: %s", phone[:4], code if get_settings().demo_mode else "(sent)")
    out = {"sent": True, "phone": f"{phone[:2]}******{phone[-2:]}", "expires_in": 300}
    if get_settings().demo_mode:
        out["demo_otp"] = code  # no SMS gateway on the free tier: shown as a "demo SMS"
    return out


class OtpVerify(BaseModel):
    phone: str
    code: str


@router.post("/otp/verify")
async def otp_verify(body: OtpVerify, session: Session = Depends(get_session)) -> dict:
    phone = normalize_phone(body.phone)
    otp = session.exec(select(OtpCode).where(OtpCode.phone == phone, OtpCode.used == False)  # noqa: E712
                       .order_by(OtpCode.created_at.desc())).first()
    if not otp or aware(otp.expires_at) < utcnow():
        raise HTTPException(400, "The code has expired. Ask for a new one.")
    otp.attempts += 1
    if otp.attempts > 5:
        otp.used = True
        session.add(otp)
        session.commit()
        raise HTTPException(429, "Too many tries. Ask for a new code.")
    if not secrets.compare_digest(otp.code, body.code.strip()):
        session.add(otp)
        session.commit()
        raise HTTPException(400, "That code is not right. Check the SMS and try again.")
    otp.used = True
    session.add(otp)
    session.commit()
    parent = next((u for u in _family(session, phone) if u.role == "parent"), None)
    if not parent:
        raise HTTPException(404, "This number isn't registered with the school. Ask the class teacher to add it.")
    return {"token": _new_session(session, parent.id, phone=phone), "user": _brief(session, parent)}


class SwitchChild(BaseModel):
    parent_id: str


@router.post("/switch-child")
async def switch_child(body: SwitchChild, request: Request, user: User = Depends(current_user),
                       session: Session = Depends(get_session)) -> dict:
    """A family with two children at the school: same phone, one parent row per child."""
    target = session.get(User, body.parent_id)
    if user.role != "parent" or not target or target.role != "parent" or not user.phone or target.phone != user.phone:
        raise HTTPException(403, "That child isn't linked to this number")
    return {"token": _new_session(session, target.id, phone=user.phone), "user": _brief(session, target)}


class Choose(BaseModel):
    ticket: str
    user_id: str


@router.post("/choose")
async def choose(body: Choose, session: Session = Depends(get_session)) -> dict:
    t = session.get(AuthSession, body.ticket)
    if not t or t.user_id is not None or not t.phone or aware(t.expires_at) < utcnow():
        raise HTTPException(401, "Please verify your number again")
    allowed = {u.id for u in _family(session, t.phone)}
    if body.user_id not in allowed:
        raise HTTPException(403, "That profile isn't linked to this number")
    session.delete(t)
    session.commit()
    user = session.get(User, body.user_id)
    return {"token": _new_session(session, body.user_id, phone=t.phone), "user": _brief(session, user)}


@router.post("/logout")
async def logout(request: Request, session: Session = Depends(get_session), user: User = Depends(current_user)) -> dict:
    auth = request.headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        t = session.get(AuthSession, auth[7:].strip())
        if t:
            session.delete(t)
            session.commit()
    return {"ok": True, "user_id": user.id}


QUICK_FAMILIES = ("rahul", "kavya", "arjun")
QUICK_ALIASES = {"teacher": "T101", "principal": "P001"}


def _quick_enabled() -> bool:
    s = get_settings()
    return s.demo_mode and s.demo_quick_login


def _student_parent(session: Session, first_name: str) -> tuple[User | None, User | None]:
    s = session.exec(select(User).where(User.role == "student", User.first_name.ilike(first_name))).first()  # type: ignore[attr-defined]
    p = session.exec(select(User).where(User.role == "parent", User.child_id == s.id)).first() if s else None
    return s, p


def _quick_accounts(session: Session) -> list[dict]:
    out = []
    for name in QUICK_FAMILIES:
        s, p = _student_parent(session, name)
        if s and p:
            out.append({"keyword": name, "role": "family", "label": f"{s.first_name}'s family · {p.first_name} ({p.relation})", "lang": p.lang})
    staff = session.exec(select(User).where(User.staff_id != None)).all()  # noqa: E711
    for u in sorted(staff, key=lambda u: (u.role == "principal", u.staff_id)):  # teachers first, T101 (the demo class) on top
        what = "Principal" if u.role == "principal" else (u.subjects or ["teacher"])[0].capitalize()
        out.append({"keyword": u.first_name.lower(), "role": u.role, "label": f"{u.full_name} · {what}", "lang": u.lang})
    return out


class DemoLogin(BaseModel):
    keyword: str


@router.post("/demo-login")
async def demo_login(body: DemoLogin, session: Session = Depends(get_session)) -> dict:
    """Temporary judge shortcut (DEMO_MODE + DEMO_QUICK_LOGIN): log in by keyword, no OTP or password.
    A staff ID / staff first name / "teacher" / "principal" opens that staff account; a student's first name opens
    that child's family. The session is the same one OTP or password login would create."""
    if not _quick_enabled():
        raise HTTPException(404, "Not found")
    k = body.keyword.strip().lower()
    if not k:
        raise HTTPException(400, "Type a demo keyword")
    sid = QUICK_ALIASES.get(k, k.upper())
    staff = session.exec(select(User).where(User.staff_id == sid)).first() or session.exec(
        select(User).where(User.staff_id != None, User.first_name.ilike(k))).first()  # type: ignore[attr-defined]  # noqa: E711
    if staff:
        log.info("demo quick login: staff %s", staff.staff_id)
        return {"token": _new_session(session, staff.id), "user": _brief(session, staff)}
    _, parent = _student_parent(session, k)
    if parent and parent.phone:
        log.info("demo quick login: family of %s", k)
        return {"token": _new_session(session, parent.id, phone=parent.phone), "user": _brief(session, parent)}
    raise HTTPException(404, "No demo account for that keyword. Try rahul, kavya or lakshmi.")


@router.get("/demo-accounts")
async def demo_accounts(session: Session = Depends(get_session)) -> dict:
    """DEMO_MODE helper for the login page: which IDs / numbers to try (+ keyword shortcuts while enabled)."""
    if not get_settings().demo_mode:
        raise HTTPException(404, "Not found")
    staff = [{"staff_id": u.staff_id, "name": u.full_name, "role": u.role, "subjects": u.subjects}
             for u in session.exec(select(User).where(User.staff_id != None)).all()]  # noqa: E711
    fam = []
    for persona in ("kavya", "arjun", "rahul"):
        s = session.exec(select(User).where(User.role == "student", User.first_name.ilike(persona))).first()  # type: ignore[attr-defined]
        if s:
            p = session.exec(select(User).where(User.role == "parent", User.child_id == s.id)).first()
            if p and p.phone:
                fam.append({"phone": p.phone, "student": s.first_name, "parent": f"{p.first_name} ({p.relation})"})
    return {"staff": staff, "password": "demo123", "families": fam,
            "quick": _quick_accounts(session) if _quick_enabled() else []}

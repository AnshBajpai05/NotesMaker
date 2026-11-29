"""Demo auth: the RoleSwitcher sets `X-Demo-User` (or `?as=` for EventSource/audio URLs).

Login is faked for the hackathon, but every role / ownership rule is enforced here, server-side (plan §8).
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from app.config import get_settings
from app.db import aware, get_session, utcnow
from app.models import AuthSession, Lecture, Section, User


def _token(request: Request) -> str | None:
    auth = request.headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.query_params.get("token")  # EventSource / <audio> can't set headers


def current_user(request: Request, session: Session = Depends(get_session)) -> User:
    token = _token(request)
    if token:
        sess = session.get(AuthSession, token)
        if not sess or not sess.user_id or aware(sess.expires_at) < utcnow():
            raise HTTPException(401, "Your session has expired. Please log in again.")
        user = session.get(User, sess.user_id)
        if not user:
            raise HTTPException(401, "Account not found")
        return user
    uid = request.headers.get("X-Demo-User") or request.query_params.get("as")
    if not uid:
        raise HTTPException(401, "Please log in")
    if not get_settings().demo_mode:
        raise HTTPException(401, "Demo login is disabled (DEMO_MODE=false)")
    user = session.get(User, uid)
    if not user:
        raise HTTPException(401, "Unknown demo user. Reset the demo or log in again.")
    return user


def require_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(403, f"This needs a {' or '.join(roles)} account")


def can_view_student(session: Session, viewer: User, student: User) -> bool:
    if viewer.id == student.id:
        return True
    if viewer.role == "parent":
        return viewer.child_id == student.id
    if viewer.role == "teacher":
        return student.section_id is not None and teaches_section(session, viewer, student.section_id)
    if viewer.role == "principal":
        return viewer.school_id is not None and viewer.school_id == student.school_id
    return False


def ensure_can_view_student(session: Session, viewer: User, student: User) -> None:
    if not can_view_student(session, viewer, student):
        raise HTTPException(403, "You can't see this student's data")


def teaches_section(session: Session, teacher: User, section_id: str) -> bool:
    if teacher.role != "teacher":
        return False
    if teacher.section_id == section_id:
        return True
    section = session.get(Section, section_id)
    return bool(section and section.school_id == teacher.school_id)


def ensure_lecture_access(session: Session, user: User, lecture: Lecture, *, write: bool = False) -> None:
    """Teachers of the section read/write; students of the section read; principals read."""
    if user.role == "teacher" and teaches_section(session, user, lecture.section_id):
        return
    if write:
        raise HTTPException(403, "Only the class teacher can change this lecture")
    if user.role == "student" and user.section_id == lecture.section_id:
        return
    if user.role == "principal":
        section = session.get(Section, lecture.section_id)
        if section and section.school_id == user.school_id:
            return
    if user.role == "parent" and user.child_id:
        child = session.get(User, user.child_id)
        if child and child.section_id == lecture.section_id:
            return
    raise HTTPException(403, "You can't see this lecture")

"""School time, subjects, the bell schedule and password hashing."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))  # India has no DST

SUBJECTS: dict[str, dict[str, str]] = {
    "maths": {"en": "Maths", "ta": "கணக்கு", "hi": "गणित", "color": "#2D3E8C"},
    "science": {"en": "Science", "ta": "அறிவியல்", "hi": "विज्ञान", "color": "#2F8F6B"},
    "english": {"en": "English", "ta": "ஆங்கிலம்", "hi": "अंग्रेज़ी", "color": "#B0569B"},
    "tamil": {"en": "Tamil", "ta": "தமிழ்", "hi": "तमिल", "color": "#D9822B"},
    "social": {"en": "Social Science", "ta": "சமூக அறிவியல்", "hi": "सामाजिक विज्ञान", "color": "#3C8DBC"},
}

# period, start, end (school time)
BELL: list[tuple[int, str, str]] = [
    (1, "09:00", "09:40"), (2, "09:40", "10:20"), (3, "10:20", "11:00"), (4, "11:15", "11:55"),
    (5, "11:55", "12:35"), (6, "13:20", "14:00"), (7, "14:00", "14:40"), (8, "14:40", "15:20"),
]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def now_school() -> datetime:
    return datetime.now(UTC).astimezone(IST)


def school_date(dt: datetime | None = None) -> date:
    return (dt.astimezone(IST) if dt else now_school()).date()


def today_str() -> str:
    return school_date().isoformat()


def school_weekday(d: date | None = None, demo: bool = False) -> int:
    """0=Mon..5=Sat. Sunday has no timetable; in demo mode it borrows Monday's."""
    wd = (d or school_date()).weekday()
    return 0 if (wd == 6 and demo) else wd


def at(d: date, hhmm: str, shift_min: int = 0) -> datetime:
    h, m = (int(x) for x in hhmm.split(":"))
    local = datetime(d.year, d.month, d.day, h, m, tzinfo=IST) + timedelta(minutes=shift_min)
    return local.astimezone(UTC)


def hhmm(dt: datetime) -> str:
    return dt.astimezone(IST).strftime("%H:%M")


def demo_shift_for_now(anchor_period: int = 4) -> int:
    """Minutes to shift today's bell schedule so `anchor_period` starts now (rounded down to 5 min)."""
    now = now_school()
    start = next(s for p, s, _ in BELL if p == anchor_period)
    h, m = (int(x) for x in start.split(":"))
    target = now.replace(minute=now.minute - now.minute % 5, second=0, microsecond=0)
    return int((target - now.replace(hour=h, minute=m, second=0, microsecond=0)).total_seconds() // 60)


def school_days_back(n: int, until: date | None = None) -> list[date]:
    """The last n school days (Mon-Sat) strictly before `until`."""
    d = until or school_date()
    out: list[date] = []
    while len(out) < n:
        d -= timedelta(days=1)
        if d.weekday() < 6:
            out.append(d)
    return list(reversed(out))


# ---- passwords (PBKDF2, stdlib only) -------------------------------------------------------------
def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("pbkdf2$"):
        return False
    _, salt, digest = stored.split("$", 2)
    calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return hmac.compare_digest(calc, digest)


def normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits

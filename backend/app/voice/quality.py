"""Cheap "is this transcript plausible?" heuristics that trigger provider fallback (plan §3.3)."""

from __future__ import annotations

import re

TAMIL_RE = re.compile(r"[஀-௿]")
# Unicode block per script, for every language in the registry (app/langs.py).
_SCRIPT_BLOCK = {
    "Tamil": r"[\u0B80-\u0BFF]", "Devanagari": r"[\u0900-\u097F]", "Telugu": r"[\u0C00-\u0C7F]",
    "Kannada": r"[\u0C80-\u0CFF]", "Malayalam": r"[\u0D00-\u0D7F]", "Bengali": r"[\u0980-\u09FF]",
    "Gujarati": r"[\u0A80-\u0AFF]", "Gurmukhi": r"[\u0A00-\u0A7F]", "Oriya": r"[\u0B00-\u0B7F]",
    "Arabic": r"[\u0600-\u06FF\u0750-\u077F]", "Ol Chiki": r"[\u1C50-\u1C7F]",
    "Meetei Mayek": r"[\uABC0-\uABFF\u0980-\u09FF]",  # Manipuri is also written in Bengali script
}


def _script_ranges() -> dict[str, str]:
    from app import langs

    return {lang.code: _SCRIPT_BLOCK[lang.script] for lang in langs.LANGS if lang.script in _SCRIPT_BLOCK}


SCRIPT_RANGES = _script_ranges()
WORD_RE = re.compile(r"[A-Za-z]+")

# Small common-English + classroom vocabulary for the gibberish guard.
COMMON_EN = set(
    """a about after all also am an and any are as at be because been before but by can class
    come could day did do does doesn don done each even every for from get give go good had has have
    he her here him his how i if in into is it its just know like look make me more most my no not
    now of on one only or other our out over please right said same see she should so some such take
    than that the their them then there these they this to today too two three four five up us very
    want was we well were what when where which who why will with would yes you your ma'am maam sir
    teacher students children answer question homework exercise page book read write square squared
    root plus minus equals equal side sides triangle angle degree degrees theorem formula hypotenuse
    longest base height length example number numbers find value okay ok thank thanks good morning
    understand understood didn't didnt confused doubt explain again""".split()
)


def words(text: str) -> list[str]:
    return [w for w in re.split(r"\s+", text.strip()) if w]


def check(text: str, audio_ms: int, voiced_ms: int, language: list[str], detected: str | None) -> tuple[bool, str | None]:
    """Returns (ok, reason)."""
    stripped = (text or "").strip()
    if not stripped:
        if voiced_ms > 400:
            return False, "empty transcript but speech detected"
        return False, "empty transcript"
    n_words = len(words(stripped))
    if audio_ms > 5000 and voiced_ms > 3000:
        wps = n_words / (voiced_ms / 1000)
        if wps < 0.3:
            return False, f"too few words ({n_words} for {voiced_ms / 1000:.1f}s of speech)"
    if len(language) == 1 and detected and detected != language[0]:
        return False, f"detected {detected}, requested {language[0]}"
    for lang, rng in SCRIPT_RANGES.items():
        if language and language[0] == lang:
            has_script = re.search(rng, stripped) is not None
            en_words = sum(1 for w in WORD_RE.findall(stripped) if w.lower() in COMMON_EN)
            if not has_script and en_words == 0:
                return False, f"no {lang} script and no recognisable English words"
    return True, None

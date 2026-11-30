"""The one language registry: India's 22 scheduled languages + English.

Every other module (STT routing, TTS voices, UI pickers, validation) reads from here. Do not hardcode
language lists anywhere else.

Provider facts (checked 30 Nov 2026; re-check before trusting a new language):
- Wispr Flow help docs name only Hindi (auto-detected), Hinglish, Urdu, Tamil and Bengali (must be
  selected explicitly) among Indian languages. Flow picks ONE language per dictation, and only one
  "must select" language should be sent per request. Everything else is "untested" until the spike
  (scripts/wispr_smoke.py) proves it.
- Sarvam saaras:v4 STT: all 22 scheduled languages + English, `codemix` mode for mixed speech.
- Sarvam Bulbul v3 TTS: hi, bn, ta, te, kn, ml, mr, gu, pa, od, en.
- Edge neural voices: verify with `uv run edge-tts --list-voices | grep -- '-IN-'`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Lang:
    code: str  # our key: ISO 639-1 where it exists, else ISO 639-3
    name_en: str
    name_native: str
    script: str
    rtl: bool = False
    wispr: str = "untested"  # auto | explicit | untested | no
    sarvam_stt: str | None = None
    sarvam_tts: str | None = None
    edge_voice: str | None = None
    browser_tts: str | None = None  # BCP-47 tag for the phone's speechSynthesis
    tts_fallback: str | None = None  # language whose voice can read this one aloud
    tier: int = 1  # 1 full support · 2 good · 3 beta (low-resource)
    mix_name: str | None = None  # name of the code-mixed-with-English mode, if common


LANGS: list[Lang] = [
    Lang("en", "English", "English", "Latin", wispr="auto", sarvam_stt="en-IN", sarvam_tts="en-IN",
         edge_voice="en-IN-NeerjaNeural", browser_tts="en-IN"),
    Lang("hi", "Hindi", "हिन्दी", "Devanagari", wispr="auto", sarvam_stt="hi-IN", sarvam_tts="hi-IN",
         edge_voice="hi-IN-SwaraNeural", browser_tts="hi-IN", mix_name="Hinglish"),
    Lang("bn", "Bengali", "বাংলা", "Bengali", wispr="explicit", sarvam_stt="bn-IN", sarvam_tts="bn-IN",
         edge_voice="bn-IN-TanishaaNeural", browser_tts="bn-IN"),
    Lang("ta", "Tamil", "தமிழ்", "Tamil", wispr="explicit", sarvam_stt="ta-IN", sarvam_tts="ta-IN",
         edge_voice="ta-IN-PallaviNeural", browser_tts="ta-IN", mix_name="Tanglish"),
    Lang("te", "Telugu", "తెలుగు", "Telugu", sarvam_stt="te-IN", sarvam_tts="te-IN",
         edge_voice="te-IN-ShrutiNeural", browser_tts="te-IN", mix_name="Tenglish"),
    Lang("mr", "Marathi", "मराठी", "Devanagari", sarvam_stt="mr-IN", sarvam_tts="mr-IN",
         edge_voice="mr-IN-AarohiNeural", browser_tts="mr-IN", tts_fallback="hi"),
    Lang("gu", "Gujarati", "ગુજરાતી", "Gujarati", sarvam_stt="gu-IN", sarvam_tts="gu-IN",
         edge_voice="gu-IN-DhwaniNeural", browser_tts="gu-IN"),
    Lang("kn", "Kannada", "ಕನ್ನಡ", "Kannada", sarvam_stt="kn-IN", sarvam_tts="kn-IN",
         edge_voice="kn-IN-SapnaNeural", browser_tts="kn-IN"),
    Lang("ml", "Malayalam", "മലയാളം", "Malayalam", sarvam_stt="ml-IN", sarvam_tts="ml-IN",
         edge_voice="ml-IN-SobhanaNeural", browser_tts="ml-IN"),
    Lang("ur", "Urdu", "اردو", "Arabic", rtl=True, wispr="explicit", sarvam_stt="ur-IN",
         edge_voice="ur-IN-GulNeural", browser_tts="ur-IN", tts_fallback="hi"),
    Lang("pa", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi", sarvam_stt="pa-IN", sarvam_tts="pa-IN",
         browser_tts="pa-IN", tts_fallback="hi"),
    Lang("or", "Odia", "ଓଡ଼ିଆ", "Oriya", sarvam_stt="od-IN", sarvam_tts="od-IN",
         browser_tts="or-IN", tts_fallback="bn"),
    Lang("as", "Assamese", "অসমীয়া", "Bengali", sarvam_stt="as-IN", browser_tts="as-IN",
         tts_fallback="bn", tier=2),
    Lang("ne", "Nepali", "नेपाली", "Devanagari", sarvam_stt="ne-IN", browser_tts="ne-NP",
         tts_fallback="hi", tier=2),
    Lang("sa", "Sanskrit", "संस्कृतम्", "Devanagari", sarvam_stt="sa-IN", tts_fallback="hi", tier=2),
    Lang("kok", "Konkani", "कोंकणी", "Devanagari", sarvam_stt="kok-IN", tts_fallback="mr", tier=3),
    Lang("mai", "Maithili", "मैथिली", "Devanagari", sarvam_stt="mai-IN", tts_fallback="hi", tier=3),
    Lang("doi", "Dogri", "डोगरी", "Devanagari", sarvam_stt="doi-IN", tts_fallback="hi", tier=3),
    Lang("brx", "Bodo", "बड़ो", "Devanagari", sarvam_stt="brx-IN", tts_fallback="hi", tier=3),
    Lang("ks", "Kashmiri", "کٲشُر", "Arabic", rtl=True, sarvam_stt="ks-IN", tts_fallback="ur", tier=3),
    Lang("sd", "Sindhi", "سنڌي", "Arabic", rtl=True, sarvam_stt="sd-IN", tts_fallback="ur", tier=3),
    Lang("mni", "Manipuri (Meitei)", "ꯃꯤꯇꯩꯂꯣꯟ", "Meetei Mayek", sarvam_stt="mni-IN",
         tts_fallback="bn", tier=3),
    Lang("sat", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "Ol Chiki", sarvam_stt="sat-IN", tier=3),
]

BY_CODE: dict[str, Lang] = {lang.code: lang for lang in LANGS}
CODES: list[str] = [lang.code for lang in LANGS]
WISPR_OK = {"auto", "explicit"}


def get(code: str | None) -> Lang | None:
    return BY_CODE.get((code or "").strip().lower())


def is_supported(code: str | None) -> bool:
    return get(code) is not None


def ensure(code: str | None, default: str = "en") -> str:
    """Return a valid language code (unknown -> default)."""
    lang = get(code)
    return lang.code if lang else default


def native_name(code: str) -> str:
    lang = get(code)
    return lang.name_native if lang else code


def wispr_supported(code: str | None) -> bool:
    lang = get(code)
    return bool(lang and lang.wispr in WISPR_OK)


def wispr_language_list(langs: list[str]) -> list[str]:
    """Wispr rule: at most one 'explicit' (not identifiable from speech) language per request.

    Keep the first explicit one plus any auto-detectable ones (e.g. ["ta","en"] is fine,
    ["ta","bn"] becomes ["ta"]); drop languages Wispr isn't known to support.
    """
    out: list[str] = []
    explicit_used = False
    for code in langs:
        lang = get(code)
        if not lang or lang.wispr not in WISPR_OK or code in out:
            continue
        if lang.wispr == "explicit":
            if explicit_used:
                continue
            explicit_used = True
        out.append(code)
    return out


def tts_voice_lang(code: str, has_voice) -> str | None:
    """Follow tts_fallback links until `has_voice(lang)` is true. Never falls back to English for
    non-English text (an English voice reading Indian script is unusable)."""
    seen: set[str] = set()
    cur: str | None = code
    while cur and cur not in seen:
        seen.add(cur)
        if has_voice(cur):
            return cur
        lang = get(cur)
        cur = lang.tts_fallback if lang else None
    return None


def as_dicts() -> list[dict]:
    return [asdict(lang) for lang in LANGS]

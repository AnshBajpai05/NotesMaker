"""Server-side message templates (en / ta / hi). LLM output covers lesson content; these cover the
fixed product copy that wraps it (absence alerts, delivery titles, grading feedback scaffolding)."""

from __future__ import annotations

from app import langs as _langs  # noqa: E402

LANG_NAMES = {lang.code: lang.name_native for lang in _langs.LANGS}

T: dict[str, dict[str, str]] = {
    "absence_alert": {
        "en": "{child} was absent today. The notes and a voice summary are already in {child}'s app. {summary}",
        "ta": "இன்று {child} பள்ளிக்கு வரவில்லை. குறிப்புகளும் குரல் சுருக்கமும் ஏற்கனவே {child}-இன் செயலியில் உள்ளன. {summary}",
        "hi": "आज {child} स्कूल नहीं आया/आई। नोट्स और आवाज़ में सारांश {child} के ऐप में भेज दिए गए हैं। {summary}",
    },
    "title_notes": {"en": "Today's notes: {title}", "ta": "இன்றைய குறிப்புகள்: {title}", "hi": "आज के नोट्स: {title}"},
    "title_voice_summary": {"en": "Voice summary of today's class", "ta": "இன்றைய வகுப்பின் குரல் சுருக்கம்",
                            "hi": "आज की कक्षा का आवाज़ सारांश"},
    "title_missed_class": {"en": "You missed class today: catch up in 5 minutes",
                           "ta": "இன்று வகுப்பைத் தவறவிட்டாய்: 5 நிமிடத்தில் தெரிந்துகொள்",
                           "hi": "आज की कक्षा छूट गई: 5 मिनट में पूरी करें"},
    "title_parent_daily": {"en": "What {child} learnt today", "ta": "இன்று {child} கற்றது",
                           "hi": "आज {child} ने क्या सीखा"},
    "title_absence_alert": {"en": "{child} missed class today", "ta": "இன்று {child} வகுப்பைத் தவறவிட்டார்",
                            "hi": "आज {child} की कक्षा छूट गई"},
    "title_homework": {"en": "Homework", "ta": "வீட்டுப்பாடம்", "hi": "गृहकार्य"},
    "title_catchup_quiz": {"en": "3-question catch-up quiz", "ta": "3 கேள்வி மீள்பார்வை வினாடி வினா",
                           "hi": "3 प्रश्नों की कैच-अप क्विज़"},
    "title_quiz": {"en": "New quiz: {title}", "ta": "புதிய வினாடி வினா: {title}", "hi": "नई क्विज़: {title}"},
    "title_circular": {"en": "School announcement", "ta": "பள்ளி அறிவிப்பு", "hi": "स्कूल की सूचना"},
    "title_teach_amma": {"en": "{child} taught you today's lesson", "ta": "{child} இன்றைய பாடத்தை உங்களுக்குக் கற்றுக்கொடுத்தார்",
                         "hi": "{child} ने आपको आज का पाठ सिखाया"},
    "revise_title_explain_back": {"en": "Revise this (from your explain-back)", "ta": "இதை மீண்டும் படி (நீ விளக்கியதிலிருந்து)",
                                  "hi": "इसे दोहराएँ (आपकी व्याख्या से)"},
    "revise_title_quiz": {"en": "Revise this (from the quiz)", "ta": "இதை மீண்டும் படி (வினாடி வினாவிலிருந்து)",
                          "hi": "इसे दोहराएँ (क्विज़ से)"},
    "revise_title_catchup_quiz": {"en": "Revise this (from the catch-up quiz)", "ta": "இதை மீண்டும் படி (மீள்பார்வை வினாடி வினாவிலிருந்து)",
                                  "hi": "इसे दोहराएँ (कैच-अप क्विज़ से)"},
    "revise_title_doubt": {"en": "Your doubt, answered", "ta": "உன் சந்தேகத்திற்கான விளக்கம்", "hi": "आपके सवाल का जवाब"},
    "revise_title_teach_amma": {"en": "Revise this (from teaching Amma)", "ta": "இதை மீண்டும் படி (அம்மாவுக்குக் கற்றுக்கொடுத்ததிலிருந்து)",
                                "hi": "इसे दोहराएँ (माँ को सिखाते समय से)"},
    # grading scaffolding used by the mock grader
    "fb_hit": {"en": "Well done! You explained {hits}.", "ta": "நன்று! நீ சரியாக விளக்கியது: {hits}.",
               "hi": "शाबाश! आपने सही समझाया: {hits}।"},
    "fb_none_hit": {"en": "Good try! Let's build this up together.", "ta": "நல்ல முயற்சி! இதைச் சேர்ந்து புரிந்துகொள்வோம்.",
                    "hi": "अच्छी कोशिश! इसे साथ में समझते हैं।"},
    "fb_missed": {"en": "You missed: {missed}.", "ta": "விட்டுப்போனது: {missed}.", "hi": "छूट गया: {missed}।"},
    "fb_all": {"en": "You covered every key idea.", "ta": "எல்லா முக்கியக் கருத்துகளையும் சொல்லிவிட்டாய்.",
               "hi": "आपने हर मुख्य बात बताई।"},
    "fb_misconception": {"en": "Careful: you said \"{said}\". {why}", "ta": "கவனி: நீ \"{said}\" என்று சொன்னாய். {why}",
                         "hi": "ध्यान दें: आपने कहा \"{said}\"। {why}"},
    "parent_summary": {
        "en": "{child} explained today's lesson to you. {child} explained {hits} well. {child} should practise {missed}.",
        "ta": "{child} இன்றைய பாடத்தை உங்களுக்கு விளக்கினார். {hits} நன்றாக விளக்கினார். {missed} மீண்டும் பயிற்சி செய்ய வேண்டும்.",
        "hi": "{child} ने आज का पाठ आपको समझाया। {hits} अच्छे से समझाया। {missed} का अभ्यास करना है।",
    },
    "parent_summary_all": {
        "en": "{child} explained today's lesson to you and covered every key idea. Well done to {child}!",
        "ta": "{child} இன்றைய பாடத்தை உங்களுக்கு விளக்கி, எல்லா முக்கியக் கருத்துகளையும் சொன்னார். பாராட்டுங்கள்!",
        "hi": "{child} ने आज का पाठ आपको समझाया और हर मुख्य बात बताई। शाबाश {child}!",
    },
    "question_for_child": {
        "en": "Ask {child}: {question}", "ta": "{child}-இடம் கேளுங்கள்: {question}", "hi": "{child} से पूछें: {question}",
    },
    "and": {"en": " and ", "ta": " மற்றும் ", "hi": " और "},
    "headline": {"en": "{n} of {total} {gap}", "ta": "{total} பேரில் {n} பேருக்கு {gap}",
                 "hi": "{total} में से {n} छात्र: {gap}"},
    "doubt_spike_one": {"en": "1 student confused at minute {minute}: {summary}",
                        "ta": "{minute}-ஆம் நிமிடத்தில் 1 மாணவர் குழப்பம்: {summary}",
                        "hi": "मिनट {minute} पर 1 छात्र उलझन में: {summary}"},
    "doubt_spike": {"en": "{n} students confused at minute {minute}: {summary}",
                    "ta": "{minute}-ஆம் நிமிடத்தில் {n} மாணவர்கள் குழப்பம்: {summary}",
                    "hi": "मिनट {minute} पर {n} छात्र उलझन में: {summary}"},
}


def t(key: str, lang: str, **kw: object) -> str:
    table = T[key]
    template = table.get(lang) or table["en"]
    return template.format(**kw)


def tl(key: str, langs: list[str], **kw: object) -> dict[str, str]:
    return {lang: t(key, lang, **kw) for lang in langs}


def pick(ml: dict[str, str] | None, lang: str, fallback: str = "en") -> str:
    if not ml:
        return ""
    return ml.get(lang) or ml.get(fallback) or next(iter(ml.values()), "")


def join_list(items: list[str], lang: str) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + t("and", lang) + items[-1]

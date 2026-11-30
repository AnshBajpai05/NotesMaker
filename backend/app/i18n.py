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


# Parent-facing messages in more Indian languages (machine-drafted; have a native speaker check before a pilot).
_MORE: dict[str, dict[str, str]] = {
    "absence_alert": {
        "bn": "আজ {child} স্কুলে আসেনি। নোট আর ভয়েস সারাংশ {child}-এর অ্যাপে চলে গেছে। {summary}",
        "te": "ఈరోజు {child} బడికి రాలేదు. నోట్స్, వాయిస్ సారాంశం ఇప్పటికే {child} యాప్‌లో ఉన్నాయి. {summary}",
        "mr": "आज {child} शाळेत आले नाही. नोट्स आणि आवाजातील सारांश {child}च्या ॲपमध्ये आधीच आहेत. {summary}",
        "gu": "આજે {child} શાળાએ આવ્યા નથી. નોંધ અને અવાજમાં સારાંશ {child}ની એપમાં આવી ગયા છે. {summary}",
        "kn": "ಇಂದು {child} ಶಾಲೆಗೆ ಬರಲಿಲ್ಲ. ಟಿಪ್ಪಣಿಗಳು ಮತ್ತು ಧ್ವನಿ ಸಾರಾಂಶ ಈಗಾಗಲೇ {child} ಅವರ ಆ್ಯಪ್‌ನಲ್ಲಿವೆ. {summary}",
        "ml": "ഇന്ന് {child} സ്കൂളിൽ വന്നില്ല. കുറിപ്പുകളും ശബ്ദ സംഗ്രഹവും {child}യുടെ ആപ്പിൽ ഇതിനകം ഉണ്ട്. {summary}",
        "ur": "آج {child} اسکول نہیں آئے۔ نوٹس اور آواز میں خلاصہ {child} کی ایپ میں پہنچ گئے ہیں۔ {summary}",
        "pa": "ਅੱਜ {child} ਸਕੂਲ ਨਹੀਂ ਆਏ। ਨੋਟਸ ਅਤੇ ਆਵਾਜ਼ ਵਿੱਚ ਸਾਰ {child} ਦੀ ਐਪ ਵਿੱਚ ਆ ਗਏ ਹਨ। {summary}",
        "or": "ଆଜି {child} ସ୍କୁଲ ଆସିନାହାନ୍ତି। ନୋଟ୍ସ ଓ ଭଏସ୍ ସାରାଂଶ {child}ଙ୍କ ଆପରେ ପହଞ୍ଚିଗଲାଣି। {summary}",
    },
    "title_absence_alert": {
        "bn": "আজ {child} ক্লাসে আসেনি", "te": "ఈరోజు {child} క్లాస్‌కు రాలేదు", "mr": "आज {child}चा वर्ग चुकला",
        "gu": "આજે {child} વર્ગમાં ન હતા", "kn": "ಇಂದು {child} ತರಗತಿಗೆ ಬರಲಿಲ್ಲ", "ml": "ഇന്ന് {child} ക്ലാസിൽ വന്നില്ല",
        "ur": "آج {child} کی کلاس چھوٹ گئی", "pa": "ਅੱਜ {child} ਦੀ ਕਲਾਸ ਛੁੱਟ ਗਈ", "or": "ଆଜି {child}ଙ୍କ କ୍ଲାସ ଛାଡ଼ିଗଲା",
    },
    "title_parent_daily": {
        "bn": "আজ {child} কী শিখল", "te": "ఈరోజు {child} ఏమి నేర్చుకున్నారు", "mr": "आज {child} काय शिकले",
        "gu": "આજે {child} શું શીખ્યા", "kn": "ಇಂದು {child} ಏನು ಕಲಿತರು", "ml": "ഇന്ന് {child} എന്ത് പഠിച്ചു",
        "ur": "آج {child} نے کیا سیکھا", "pa": "ਅੱਜ {child} ਨੇ ਕੀ ਸਿੱਖਿਆ", "or": "ଆଜି {child} କଣ ଶିଖିଲେ",
    },
    "title_circular": {
        "bn": "স্কুলের ঘোষণা", "te": "పాఠశాల ప్రకటన", "mr": "शाळेची सूचना", "gu": "શાળાની સૂચના", "kn": "ಶಾಲೆಯ ಪ್ರಕಟಣೆ",
        "ml": "സ്കൂൾ അറിയിപ്പ്", "ur": "اسکول کا اعلان", "pa": "ਸਕੂਲ ਦੀ ਸੂਚਨਾ", "or": "ବିଦ୍ୟାଳୟ ସୂଚନା",
    },
    "title_voice_summary": {
        "bn": "আজকের ক্লাসের ভয়েস সারাংশ", "te": "ఈరోజు క్లాస్ వాయిస్ సారాంశం", "mr": "आजच्या वर्गाचा आवाजातील सारांश",
        "gu": "આજના વર્ગનો અવાજ સારાંશ", "kn": "ಇಂದಿನ ತರಗತಿಯ ಧ್ವನಿ ಸಾರಾಂಶ", "ml": "ഇന്നത്തെ ക്ലാസിന്റെ ശബ്ദ സംഗ്രഹം",
        "ur": "آج کی کلاس کا آواز میں خلاصہ", "pa": "ਅੱਜ ਦੀ ਕਲਾਸ ਦਾ ਆਵਾਜ਼ ਸਾਰ", "or": "ଆଜିର କ୍ଲାସର ଭଏସ୍ ସାରାଂଶ",
    },
    "title_notes": {
        "bn": "আজকের নোট: {title}", "te": "ఈరోజు నోట్స్: {title}", "mr": "आजच्या नोट्स: {title}", "gu": "આજની નોંધ: {title}",
        "kn": "ಇಂದಿನ ಟಿಪ್ಪಣಿಗಳು: {title}", "ml": "ഇന്നത്തെ കുറിപ്പുകൾ: {title}", "ur": "آج کے نوٹس: {title}",
        "pa": "ਅੱਜ ਦੇ ਨੋਟਸ: {title}", "or": "ଆଜିର ନୋଟ୍ସ: {title}",
    },
    "question_for_child": {
        "bn": "{child}-কে জিজ্ঞাসা করুন: {question}", "te": "{child}ని అడగండి: {question}", "mr": "{child}ला विचारा: {question}",
        "gu": "{child}ને પૂછો: {question}", "kn": "{child} ಅವರನ್ನು ಕೇಳಿ: {question}", "ml": "{child}യോട് ചോദിക്കൂ: {question}",
        "ur": "{child} سے پوچھیں: {question}", "pa": "{child} ਨੂੰ ਪੁੱਛੋ: {question}", "or": "{child}ଙ୍କୁ ପଚାରନ୍ତୁ: {question}",
    },
}
for _k, _v in _MORE.items():
    for _lang, _text in _v.items():
        T[_k].setdefault(_lang, _text)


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

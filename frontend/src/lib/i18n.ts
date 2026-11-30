import { browserVoiceTag, LANGS } from "./langs";
import { UI_MORE } from "./locales";
import type { ML } from "./types";

/** Native names for all 23 languages (22 scheduled Indian languages + English), from the registry. */
export const LANG_LABEL: Record<string, string> = Object.fromEntries(LANGS.map((l) => [l.code, l.native]));
/** Phone-voice tag per language, following the registry's fallbacks; never an English voice for Indian text. */
export const SPEECH_LANG: Record<string, string> = Object.fromEntries(
  LANGS.map((l) => [l.code, browserVoiceTag(l.code)]).filter((x): x is [string, string] => !!x[1]),
);

/** Speak text with the phone's own voice in the right language (used when no server voice exists). */
export function speakWithPhone(text: string, lang: string): boolean {
  if (!window.speechSynthesis) return false;
  const tag = SPEECH_LANG[lang];
  if (!tag) return false; // no voice for this script on phones (e.g. Santali): never read it with an English voice
  const u = new SpeechSynthesisUtterance(text);
  u.lang = tag;
  const v = window.speechSynthesis.getVoices().find((x) => x.lang.toLowerCase().replace("_", "-").startsWith(tag.toLowerCase().slice(0, 2)));
  if (v) u.voice = v;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(u);
  return true;
}

export function pick(ml: ML | null | undefined, lang: string, fallback = "en"): string {
  if (!ml) return "";
  return ml[lang] || ml[fallback] || Object.values(ml)[0] || "";
}

/** UI copy for student / parent surfaces (teachers and principals get English chrome). */
const UI: Record<string, ML> = {
  hold_to_speak: { en: "Hold to speak", ta: "அழுத்திப் பேசுங்கள்", hi: "दबाकर बोलें" },
  tap_to_speak: { en: "Tap to speak", ta: "தட்டிப் பேசுங்கள்", hi: "टैप करके बोलें" },
  listening: { en: "Listening…", ta: "கேட்கிறது…", hi: "सुन रहा है…" },
  thinking: { en: "Understanding…", ta: "புரிந்துகொள்கிறது…", hi: "समझ रहा है…" },
  heard: { en: "Heard", ta: "கேட்டது", hi: "सुना" },
  retry: { en: "Couldn't hear that. Tap to retry.", ta: "சரியாகக் கேட்கவில்லை. மீண்டும் தட்டவும்.", hi: "सुनाई नहीं दिया। फिर से टैप करें।" },
  play: { en: "Play", ta: "கேளுங்கள்", hi: "सुनें" },
  pause: { en: "Pause", ta: "நிறுத்து", hi: "रोकें" },
  your_messages: { en: "Messages from school", ta: "பள்ளியிலிருந்து செய்திகள்", hi: "स्कूल से संदेश" },
  ask_teacher: { en: "Ask the teacher", ta: "ஆசிரியரிடம் கேளுங்கள்", hi: "शिक्षक से पूछें" },
  consent: { en: "Allow voice features for my child", ta: "என் குழந்தைக்குக் குரல் வசதிகளை அனுமதிக்கிறேன்", hi: "मेरे बच्चे के लिए आवाज़ सुविधा की अनुमति" },
  notes: { en: "Notes", ta: "குறிப்புகள்", hi: "नोट्स" },
  revise_this: { en: "Revise this", ta: "இதை மீண்டும் படி", hi: "इसे दोहराएँ" },
  got_it: { en: "Got it now", ta: "இப்போது புரிந்தது", hi: "अब समझ आया" },
  read_aloud: { en: "Read aloud", ta: "சத்தமாகப் படி", hi: "पढ़कर सुनाएँ" },
  didnt_get_it: { en: "Didn't get it", ta: "புரியல", hi: "समझ नहीं आया" },
  whisper_doubt: { en: "Hold and whisper your doubt. Nobody in class will know it was you.", ta: "அழுத்தி உன் சந்தேகத்தை மெதுவாகச் சொல். யார் கேட்டார்கள் என்று வகுப்பில் யாருக்கும் தெரியாது.", hi: "दबाकर अपना सवाल धीरे से बोलें। कक्षा में किसी को पता नहीं चलेगा।" },
  doubt_sent: { en: "Sent to ma'am, privately", ta: "ஆசிரியருக்கு ரகசியமாக அனுப்பப்பட்டது", hi: "शिक्षक को गुप्त रूप से भेजा गया" },
  explain_it_back: { en: "Explain it back", ta: "நீயே விளக்கு", hi: "खुद समझाओ" },
  teach_amma: { en: "Teach Amma", ta: "அம்மாவுக்குக் கற்றுக்கொடு", hi: "माँ को सिखाओ" },
  ask: { en: "Ask by voice", ta: "குரலில் கேள்", hi: "बोलकर पूछो" },
  you_got: { en: "You got", ta: "சரியாகச் சொன்னது", hi: "सही बताया" },
  you_missed: { en: "You missed", ta: "விட்டுப்போனது", hi: "छूट गया" },
  added_to_notes: { en: "Added to your notes", ta: "உன் குறிப்புகளில் சேர்க்கப்பட்டது", hi: "आपके नोट्स में जोड़ा गया" },
  open_notes: { en: "Open notes", ta: "குறிப்புகளைத் திற", hi: "नोट्स खोलें" },
  live_now: { en: "Class is live", ta: "வகுப்பு நடக்கிறது", hi: "कक्षा चल रही है" },
  missed_class: { en: "You missed class today", ta: "இன்று வகுப்பைத் தவறவிட்டாய்", hi: "आज की कक्षा छूट गई" },
  catch_up: { en: "Catch up in 5 minutes", ta: "5 நிமிடத்தில் தெரிந்துகொள்", hi: "5 मिनट में पूरा करें" },
  start_quiz: { en: "Start quiz", ta: "வினாடி வினா தொடங்கு", hi: "क्विज़ शुरू करें" },
  submit: { en: "Submit", ta: "சமர்ப்பி", hi: "जमा करें" },
  key_terms: { en: "Key terms", ta: "முக்கியச் சொற்கள்", hi: "मुख्य शब्द" },
  formulas: { en: "Formulas", ta: "சூத்திரங்கள்", hi: "सूत्र" },
  homework: { en: "Homework", ta: "வீட்டுப்பாடம்", hi: "गृहकार्य" },
  replay: { en: "Replay", ta: "மீண்டும் கேள்", hi: "फिर सुनें" },
  follow_up: { en: "Think about this", ta: "இதை யோசி", hi: "इस पर सोचो" },
};

export function ui(key: keyof typeof UI | string, lang: string): string {
  return pick({ ...UI_MORE[key], ...UI[key] }, lang);
}

export function mmss(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "";
  const s = Math.max(0, Math.round(ms / 1000));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = (Date.now() - new Date(iso).getTime()) / 1000;
  if (d < 45) return "just now";
  if (d < 3600) return `${Math.round(d / 60)} min ago`;
  if (d < 86400) return `${Math.round(d / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export function clock(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

/** The class's own teaching language (first non-English lecture language), for teacher screens. */
export function classLang(langs?: string[] | null): string {
  return (langs ?? []).find((l) => l !== "en") ?? "en";
}

/** Current teacher's class language (falls back to the language of whatever is on screen). */
let _teacherClassLang = "ta";
export function setTeacherClassLang(l: string) {
  _teacherClassLang = l;
}
export function teacherClassLang(): string {
  return _teacherClassLang;
}

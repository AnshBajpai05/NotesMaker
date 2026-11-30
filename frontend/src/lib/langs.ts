// Generated from backend/app/langs.py (the one language registry). Regenerate with:
//   cd backend && uv run python scripts/gen_langs_ts.py
// 22 scheduled Indian languages + English.

export type LangInfo = { code: string; name_en: string; native: string; script: string; rtl: boolean;
  browser_tts: string | null; tts_fallback: string | null; tier: number; mix: string | null };

export const LANGS: LangInfo[] = [
 {
  "code": "en",
  "name_en": "English",
  "native": "English",
  "script": "Latin",
  "rtl": false,
  "browser_tts": "en-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "hi",
  "name_en": "Hindi",
  "native": "हिन्दी",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": "hi-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": "Hinglish"
 },
 {
  "code": "bn",
  "name_en": "Bengali",
  "native": "বাংলা",
  "script": "Bengali",
  "rtl": false,
  "browser_tts": "bn-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "ta",
  "name_en": "Tamil",
  "native": "தமிழ்",
  "script": "Tamil",
  "rtl": false,
  "browser_tts": "ta-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": "Tanglish"
 },
 {
  "code": "te",
  "name_en": "Telugu",
  "native": "తెలుగు",
  "script": "Telugu",
  "rtl": false,
  "browser_tts": "te-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": "Tenglish"
 },
 {
  "code": "mr",
  "name_en": "Marathi",
  "native": "मराठी",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": "mr-IN",
  "tts_fallback": "hi",
  "tier": 1,
  "mix": null
 },
 {
  "code": "gu",
  "name_en": "Gujarati",
  "native": "ગુજરાતી",
  "script": "Gujarati",
  "rtl": false,
  "browser_tts": "gu-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "kn",
  "name_en": "Kannada",
  "native": "ಕನ್ನಡ",
  "script": "Kannada",
  "rtl": false,
  "browser_tts": "kn-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "ml",
  "name_en": "Malayalam",
  "native": "മലയാളം",
  "script": "Malayalam",
  "rtl": false,
  "browser_tts": "ml-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "ur",
  "name_en": "Urdu",
  "native": "اردو",
  "script": "Arabic",
  "rtl": true,
  "browser_tts": "ur-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "pa",
  "name_en": "Punjabi",
  "native": "ਪੰਜਾਬੀ",
  "script": "Gurmukhi",
  "rtl": false,
  "browser_tts": "pa-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "or",
  "name_en": "Odia",
  "native": "ଓଡ଼ିଆ",
  "script": "Oriya",
  "rtl": false,
  "browser_tts": "or-IN",
  "tts_fallback": null,
  "tier": 1,
  "mix": null
 },
 {
  "code": "as",
  "name_en": "Assamese",
  "native": "অসমীয়া",
  "script": "Bengali",
  "rtl": false,
  "browser_tts": "as-IN",
  "tts_fallback": "bn",
  "tier": 2,
  "mix": null
 },
 {
  "code": "ne",
  "name_en": "Nepali",
  "native": "नेपाली",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": "ne-NP",
  "tts_fallback": "hi",
  "tier": 2,
  "mix": null
 },
 {
  "code": "sa",
  "name_en": "Sanskrit",
  "native": "संस्कृतम्",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": "hi",
  "tier": 2,
  "mix": null
 },
 {
  "code": "kok",
  "name_en": "Konkani",
  "native": "कोंकणी",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": "mr",
  "tier": 3,
  "mix": null
 },
 {
  "code": "mai",
  "name_en": "Maithili",
  "native": "मैथिली",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": "hi",
  "tier": 3,
  "mix": null
 },
 {
  "code": "doi",
  "name_en": "Dogri",
  "native": "डोगरी",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": "hi",
  "tier": 3,
  "mix": null
 },
 {
  "code": "brx",
  "name_en": "Bodo",
  "native": "बड़ो",
  "script": "Devanagari",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": "hi",
  "tier": 3,
  "mix": null
 },
 {
  "code": "ks",
  "name_en": "Kashmiri",
  "native": "کٲشُر",
  "script": "Arabic",
  "rtl": true,
  "browser_tts": null,
  "tts_fallback": "ur",
  "tier": 3,
  "mix": null
 },
 {
  "code": "sd",
  "name_en": "Sindhi",
  "native": "سنڌي",
  "script": "Arabic",
  "rtl": true,
  "browser_tts": null,
  "tts_fallback": "ur",
  "tier": 3,
  "mix": null
 },
 {
  "code": "mni",
  "name_en": "Manipuri (Meitei)",
  "native": "ꯃꯤꯇꯩꯂꯣꯟ",
  "script": "Meetei Mayek",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": null,
  "tier": 3,
  "mix": null
 },
 {
  "code": "sat",
  "name_en": "Santali",
  "native": "ᱥᱟᱱᱛᱟᱲᱤ",
  "script": "Ol Chiki",
  "rtl": false,
  "browser_tts": null,
  "tts_fallback": null,
  "tier": 3,
  "mix": null
 }
];

export const LANG_BY_CODE: Record<string, LangInfo> = Object.fromEntries(LANGS.map((l) => [l.code, l]));

/** Native name for the language (falls back to the code). */
export const langName = (code: string) => LANG_BY_CODE[code]?.native ?? code;

export const isRtl = (code: string) => !!LANG_BY_CODE[code]?.rtl;

/** BCP-47 tag for the phone's own voice, following fallbacks (never English for Indian text). */
export function browserVoiceTag(code: string): string | null {
  const seen = new Set<string>();
  let cur: string | null = code;
  while (cur && !seen.has(cur)) {
    seen.add(cur);
    const l: LangInfo | undefined = LANG_BY_CODE[cur];
    if (!l) return null;
    if (l.browser_tts) return l.browser_tts;
    cur = l.tts_fallback;
  }
  return null;
}

"""Regenerate frontend/src/lib/langs.ts from app/langs.py (the one language registry)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.langs import LANGS  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "langs.ts"
HEAD, _, TAIL = OUT.read_text(encoding="utf-8").partition("export const LANGS: LangInfo[] = ")
_, _, TAIL = TAIL.partition("];\n")
rows = [{"code": lang.code, "name_en": lang.name_en, "native": lang.name_native, "script": lang.script,
         "rtl": lang.rtl, "browser_tts": lang.browser_tts, "tts_fallback": lang.tts_fallback, "tier": lang.tier,
         "mix": lang.mix_name} for lang in LANGS]
OUT.write_text(HEAD + "export const LANGS: LangInfo[] = " + json.dumps(rows, ensure_ascii=False, indent=1)[:-1] + "];\n" + TAIL,
               encoding="utf-8")
print(f"wrote {OUT} ({len(rows)} languages)")

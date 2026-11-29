"""Phase 0 spike: how does Wispr Flow handle Tamil, Tanglish and our grading clips?

    uv run python scripts/wispr_smoke.py                       # needs WISPR_API_KEY in backend/.env
    uv run python scripts/wispr_smoke.py --provider sarvam     # same matrix on another adapter

For each WAV in fixtures/audio/spike/ and each language config in [["ta"], ["ta","en"], ["en"], None]
it calls the provider adapter directly (this script IS the spike, plan Phase 0), prints text,
detected_language, total_time and round-trip time, and writes docs/wispr_spike_results.json.
Then fill the decisions into docs/wispr_spike.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.voice import audio  # noqa: E402
from app.voice.groq import GroqProvider  # noqa: E402
from app.voice.sarvam import SarvamProvider  # noqa: E402
from app.voice.types import ProviderError  # noqa: E402
from app.voice.wispr import WisprProvider, warmup  # noqa: E402

LANG_CONFIGS: list[list[str] | None] = [["ta"], ["ta", "en"], ["en"], None]
DICTIONARY = ["Pythagoras", "hypotenuse", "கர்ணம்", "a squared", "b squared", "c squared", "right-angled triangle",
              "Arjun", "Ravi", "Meena", "Divya", "Kavya", "NotesMate"]


def context_for(name: str) -> dict:
    app_type = "ai" if name.startswith("doubt") else "email" if name.startswith("parent") else "other"
    return {"app": {"name": "NotesMate", "type": app_type}, "dictionary_context": DICTIONARY,
            "user_identifier": "spike", "user_first_name": "Spike", "user_last_name": "Test"}


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="wispr", choices=["wispr", "sarvam", "groq"])
    ap.add_argument("--dir", default=str(ROOT / "fixtures" / "audio" / "spike"))
    args = ap.parse_args()
    provider = {"wispr": WisprProvider, "sarvam": SarvamProvider, "groq": GroqProvider}[args.provider]()
    if not provider.available():
        print(f"{args.provider} is not configured. Put its key in backend/.env first.")
        return
    if args.provider == "wispr":
        print("warmup:", await warmup(force=True))
    rows = []
    for f in sorted(Path(args.dir).glob("*.wav")):
        wav = audio.ensure_wav16k_mono_sync(f.read_bytes())
        for langs in LANG_CONFIGS:
            t0 = time.perf_counter()
            try:
                r = await provider.transcribe(wav, langs or [], context_for(f.stem), None)
                row = {"file": f.name, "language": langs, "text": r.text, "detected_language": r.detected_language,
                       "total_time_ms": r.latency_ms, "roundtrip_ms": int((time.perf_counter() - t0) * 1000),
                       "audio_ms": audio.duration_ms(wav)}
            except ProviderError as e:
                row = {"file": f.name, "language": langs, "error": str(e), "status": e.status}
            if f.stem == "student_wrong" and "text" in row:
                t = row["text"].lower()
                row["kept_mistake"] = ("a plus b" in t or "a + b" in t) and "squared" not in t
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False))
    out = ROOT.parent / "docs" / f"{args.provider}_spike_results.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    asyncio.run(main())

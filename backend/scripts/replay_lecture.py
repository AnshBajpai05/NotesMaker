"""Feed a recorded lecture through the LIVE pipeline, as if the teacher's phone were recording it.

    uv run python scripts/replay_lecture.py fixtures/audio/lecture_pythagoras.wav --speed 8
    uv run python scripts/replay_lecture.py class.m4a --speed 4 --end --publish --base http://localhost:8000

Splits the audio with the same silence-aware rule as the phone (frontend segmenter.ts), starts a
lecture as the demo teacher, and POSTs each segment at N x real time. The backend transcribes
each segment through the normal provider chain (Wispr when configured, mock otherwise).
Also the demo fallback if the classroom mic fails.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.voice import audio  # noqa: E402


def _req(base: str, path: str, user: str, body: dict | None = None, method: str = "POST") -> dict:
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(base + path, data=data, method=method,
                               headers={"Content-Type": "application/json", "X-Demo-User": user})
    return json.loads(urllib.request.urlopen(r, timeout=120).read() or b"{}")


def _multipart(base: str, path: str, user: str, fields: dict, wav: bytes) -> int:
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="audio"; filename="seg.wav"\r\n'
                 f"Content-Type: audio/wav\r\n\r\n".encode() + wav + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    r = urllib.request.Request(base + path, data=b"".join(parts), method="POST",
                               headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Demo-User": user})
    return urllib.request.urlopen(r, timeout=120).status


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio_file")
    ap.add_argument("--speed", type=float, default=8.0, help="x real time (0 = as fast as possible)")
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--persona", default="teacher")
    ap.add_argument("--min", type=float, default=45.0, dest="min_s")
    ap.add_argument("--max", type=float, default=90.0, dest="max_s")
    ap.add_argument("--end", action="store_true", help="press End class after the last segment")
    ap.add_argument("--publish", action="store_true", help="publish once the draft is ready (implies --end)")
    args = ap.parse_args()

    wav = audio.ensure_wav16k_mono_sync(Path(args.audio_file).read_bytes())
    pcm = audio.pcm16(wav)
    segments = audio.segment_pcm(pcm, args.min_s, args.max_s)
    print(f"{len(pcm) / 16000:.0f}s of audio -> {len(segments)} segments")

    personas = json.loads(urllib.request.urlopen(args.base + "/api/personas").read())
    teacher = next(p for p in personas if p["persona"] == args.persona)["id"]
    me = _req(args.base, "/api/me", teacher, method="GET")
    section = _req(args.base, f"/api/sections/{me['section']['id']}", teacher, method="GET")
    lec = _req(args.base, "/api/lectures", teacher, {"section_id": me["section"]["id"],
                                                     "chapter_id": section["chapters"][0]["id"], "subject": "maths"})
    print(f"lecture {lec['id']}  ->  open {args.base}/teacher/live/{lec['id']}?as={args.persona}")

    for seq, (offset_ms, chunk) in enumerate(segments):
        dur_ms = int(len(chunk) / 16)
        status = _multipart(args.base, f"/api/lectures/{lec['id']}/segments", teacher,
                            {"seq": seq, "offset_ms": offset_ms, "duration_ms": dur_ms}, audio.build_wav(chunk))
        print(f"  S{seq + 1:02d} {offset_ms / 1000:7.1f}s +{dur_ms / 1000:.1f}s -> {status}")
        if args.speed > 0:
            time.sleep(dur_ms / 1000 / args.speed)

    if args.end or args.publish:
        _req(args.base, f"/api/lectures/{lec['id']}/end", teacher, {"expected_segments": len(segments)})
        print("ended; waiting for the draft...")
        for _ in range(240):
            st = _req(args.base, f"/api/lectures/{lec['id']}", teacher, method="GET")["status"]
            if st == "draft":
                break
            time.sleep(0.5)
        print("draft ready:", f"{args.base}/teacher/lecture/{lec['id']}?as={args.persona}")
        if args.publish:
            print(_req(args.base, f"/api/lectures/{lec['id']}/publish", teacher))


if __name__ == "__main__":
    main()

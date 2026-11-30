"""Audio helpers. Everything sent to an STT provider is a 16 kHz, mono, PCM16 WAV."""

from __future__ import annotations

import asyncio
import hashlib
import shutil
import struct
import subprocess
from dataclasses import dataclass

import numpy as np

from app.voice.types import SttError

TARGET_SR = 16_000
FRAME = 800  # 50 ms at 16 kHz


@dataclass
class WavInfo:
    sample_rate: int
    channels: int
    bits: int
    format_tag: int
    data_offset: int
    data_len: int


def parse_wav(data: bytes) -> WavInfo | None:
    """Parse a RIFF/WAVE header, skipping unknown chunks. Returns None if not a WAV."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return None
    pos = 12
    fmt: tuple[int, int, int, int] | None = None
    while pos + 8 <= len(data):
        cid = data[pos : pos + 4]
        size = struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        body = pos + 8
        if cid == b"fmt ":
            tag, ch, sr = struct.unpack("<HHI", data[body : body + 8])
            bits = struct.unpack("<H", data[body + 14 : body + 16])[0]
            if tag == 0xFFFE and size >= 26:  # WAVE_FORMAT_EXTENSIBLE: real tag in subformat
                tag = struct.unpack("<H", data[body + 24 : body + 26])[0]
            fmt = (tag, ch, sr, bits)
        elif cid == b"data":
            if fmt is None:
                return None
            # Streaming writers sometimes leave size 0 / 0xFFFFFFFF: use the rest of the file.
            if size == 0 or body + size > len(data):
                size = len(data) - body
            return WavInfo(fmt[2], fmt[1], fmt[3], fmt[0], body, size)
        pos = body + size + (size & 1)
    return None


def build_wav(pcm: np.ndarray | bytes, sample_rate: int = TARGET_SR) -> bytes:
    """44-byte RIFF header + mono PCM16."""
    raw = pcm.astype("<i2").tobytes() if isinstance(pcm, np.ndarray) else pcm
    header = b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVE"
    header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
    header += b"data" + struct.pack("<I", len(raw))
    return header + raw


def is_wav16k_mono_pcm16(info: WavInfo | None) -> bool:
    return bool(info and info.format_tag == 1 and info.channels == 1 and info.sample_rate == TARGET_SR and info.bits == 16)


def pcm16(wav: bytes) -> np.ndarray:
    info = parse_wav(wav)
    if not is_wav16k_mono_pcm16(info):
        raise ValueError("expected a 16 kHz mono PCM16 WAV")
    assert info
    n = info.data_len // 2
    return np.frombuffer(wav, dtype="<i2", count=n, offset=info.data_offset).copy()


def _decode_wav_numpy(data: bytes, info: WavInfo) -> np.ndarray | None:
    """Pure-numpy decode of PCM WAVs (8/16/32-bit int, 32-bit float) to mono float32 at 16 kHz."""
    raw = data[info.data_offset : info.data_offset + info.data_len]
    if info.format_tag == 1 and info.bits == 16:
        x = np.frombuffer(raw[: len(raw) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
    elif info.format_tag == 1 and info.bits == 8:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif info.format_tag == 1 and info.bits == 32:
        x = np.frombuffer(raw[: len(raw) // 4 * 4], dtype="<i4").astype(np.float32) / 2147483648.0
    elif info.format_tag == 3 and info.bits == 32:
        x = np.frombuffer(raw[: len(raw) // 4 * 4], dtype="<f4").astype(np.float32)
    else:
        return None
    if info.channels > 1:
        x = x[: len(x) // info.channels * info.channels].reshape(-1, info.channels).mean(axis=1)
    return resample(x, info.sample_rate, TARGET_SR)


def resample(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    """Box-filtered linear resampler. Good enough for speech going to an ASR model."""
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32)
    ratio = sr_in / sr_out
    if ratio > 1:  # downsampling: moving-average low-pass first
        k = max(1, int(round(ratio)))
        if k > 1:
            x = np.convolve(x, np.ones(k, dtype=np.float32) / k, mode="same")
    n_out = int(len(x) / ratio)
    src = np.arange(n_out, dtype=np.float64) * ratio
    return np.interp(src, np.arange(len(x)), x).astype(np.float32)


def float_to_pcm16(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, -1.0, 1.0)
    return np.where(x < 0, x * 32768.0, x * 32767.0).astype("<i2")


def _ffmpeg_convert(data: bytes) -> bytes:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SttError("ffmpeg not installed and audio is not a PCM WAV", user_message="Unsupported audio format.")
    proc = subprocess.run(
        [exe, "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(TARGET_SR),
         "-sample_fmt", "s16", "-f", "wav", "pipe:1"],
        input=data, capture_output=True, timeout=120,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise SttError(f"ffmpeg failed: {proc.stderr.decode(errors='ignore')[:300]}",
                       user_message="Couldn't read that audio. Try recording again.")
    info = parse_wav(proc.stdout)
    if not info:
        raise SttError("ffmpeg produced no WAV")
    # ffmpeg writes a LIST chunk / streaming sizes when piping; rebuild a clean 44-byte header.
    return build_wav(proc.stdout[info.data_offset : info.data_offset + info.data_len])


def ensure_wav16k_mono_sync(data: bytes) -> bytes:
    if not data:
        raise SttError("empty audio", user_message="No audio recorded. Hold the button while you speak.")
    info = parse_wav(data)
    if info and is_wav16k_mono_pcm16(info):
        return build_wav(data[info.data_offset : info.data_offset + info.data_len])
    if info:
        x = _decode_wav_numpy(data, info)
        if x is not None:
            return build_wav(float_to_pcm16(x))
    return _ffmpeg_convert(data)  # webm/ogg/mp3/m4a, e.g. WhatsApp voice notes


async def ensure_wav16k_mono(data: bytes) -> bytes:
    info = parse_wav(data)
    if info and is_wav16k_mono_pcm16(info):
        return ensure_wav16k_mono_sync(data)
    # ffmpeg via a thread: asyncio subprocesses don't work on Windows selector loops.
    return await asyncio.to_thread(ensure_wav16k_mono_sync, data)


def compress_for_replay(wav_path: str, out_path: str) -> bool:
    """Keep the teacher's lecture for replay as small mono AAC/M4A (~14 MB/hour; plays on Android and iPhone).
    Students' voices are never kept."""
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        return False
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-ac", "1", "-c:a", "aac",
                        "-b:a", "32k", "-movflags", "+faststart", out_path], capture_output=True, timeout=60)
    return r.returncode == 0


def duration_ms(wav: bytes) -> int:
    info = parse_wav(wav)
    if not info:
        return 0
    bytes_per_s = info.sample_rate * info.channels * max(1, info.bits // 8)
    return int(info.data_len * 1000 / bytes_per_s)


def frame_rms(pcm: np.ndarray, frame: int = FRAME) -> np.ndarray:
    if len(pcm) < frame:
        return np.array([float(np.sqrt(np.mean((pcm.astype(np.float32) / 32768.0) ** 2)))]) if len(pcm) else np.zeros(0)
    n = len(pcm) // frame
    x = pcm[: n * frame].astype(np.float32).reshape(n, frame) / 32768.0
    return np.sqrt(np.mean(x * x, axis=1))


def voiced_ms(pcm: np.ndarray) -> int:
    rms = frame_rms(pcm)
    if len(rms) == 0:
        return 0
    thr = max(0.012, 0.3 * float(np.median(rms)))
    return int(np.sum(rms > thr) * FRAME * 1000 / TARGET_SR)


def pcm_sha1(wav: bytes) -> str:
    """Hash of the PCM payload only, so header differences don't change the fixture id."""
    info = parse_wav(wav)
    payload = wav[info.data_offset : info.data_offset + info.data_len] if info else wav
    return hashlib.sha1(payload).hexdigest()


def split_on_silence(wav: bytes) -> tuple[bytes, bytes]:
    """Split near the middle at the quietest 300 ms window (used on 413 / provider limits)."""
    pcm = pcm16(wav)
    rms = frame_rms(pcm)
    n = len(rms)
    if n < 10:
        mid = len(pcm) // 2
    else:
        lo, hi = int(n * 0.35), int(n * 0.65)
        window = 6
        best, best_i = 1e9, n // 2
        for i in range(lo, max(lo + 1, hi - window)):
            v = float(np.mean(rms[i : i + window]))
            if v < best:
                best, best_i = v, i + window // 2
        mid = best_i * FRAME
    return build_wav(pcm[:mid]), build_wav(pcm[mid:])


def split_to_max(wav: bytes, max_ms: int) -> list[bytes]:
    if duration_ms(wav) <= max_ms:
        return [wav]
    a, b = split_on_silence(wav)
    return split_to_max(a, max_ms) + split_to_max(b, max_ms)


def segment_pcm(pcm: np.ndarray, min_s: float = 45.0, max_s: float = 90.0,
                silence_frames: int = 6) -> list[tuple[int, np.ndarray]]:
    """Same rule as frontend/src/audio/segmenter.ts (plan §3.5).

    After at least `min_s` seconds, cut at the first run of >= 300 ms below
    max(0.01, 0.25 x median RMS of the last 30 s). Hard cut at `max_s`.
    Returns [(offset_ms, pcm_chunk)].
    """
    rms = frame_rms(pcm)
    frames_min = int(min_s * 20)
    frames_max = int(max_s * 20)
    out: list[tuple[int, np.ndarray]] = []
    start = 0
    i = start
    quiet = 0
    n = len(rms)
    while i < n:
        seg_len = i - start + 1
        hist = rms[max(start, i - 600) : i + 1]
        thr = max(0.01, 0.25 * float(np.median(hist))) if len(hist) else 0.01
        quiet = quiet + 1 if rms[i] < thr else 0
        cut = None
        if seg_len >= frames_min and quiet >= silence_frames:
            cut = i + 1
        elif seg_len >= frames_max:
            cut = i + 1
        if cut is not None:
            out.append((start * 50, pcm[start * FRAME : cut * FRAME]))
            start = cut
            quiet = 0
        i += 1
    if start * FRAME < len(pcm):
        out.append((start * 50, pcm[start * FRAME :]))
    return out

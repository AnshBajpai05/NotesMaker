import { useCallback, useEffect, useRef, useState } from "react";
import { openMic, type MicHandle } from "../audio/mic";
import { concatInt16, rms } from "../audio/pcm";
import { encodeWav } from "../audio/wav";
import { authHeaders } from "../lib/api";

export type VoiceState = "idle" | "starting" | "recording" | "error";

let lastWarm = 0;
function warmup() {
  // the backend calls Wispr warmup_dash at most once per 60 s
  if (Date.now() - lastWarm < 50_000) return;
  lastWarm = Date.now();
  fetch("/api/voice/warmup", { method: "POST", headers: authHeaders() }).catch(() => {});
}

/** Press-to-talk capture: accumulates 16 kHz Int16 in memory, enforces the purpose's max length. */
export function useVoiceInput(maxMs: number, onDone: (wav: Blob, durationMs: number) => void) {
  const [state, setState] = useState<VoiceState>("idle");
  const [elapsed, setElapsed] = useState(0);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const mic = useRef<MicHandle | null>(null);
  const chunks = useRef<Int16Array[]>([]);
  const samples = useRef(0);
  const stopping = useRef(false);
  const doneRef = useRef(onDone);
  doneRef.current = onDone;

  const stop = useCallback(async () => {
    if (!mic.current || stopping.current) return;
    stopping.current = true;
    const m = mic.current;
    mic.current = null;
    await m.close();
    const pcm = concatInt16(chunks.current);
    chunks.current = [];
    setState("idle");
    setLevel(0);
    stopping.current = false;
    const ms = Math.round((pcm.length / 16000) * 1000);
    if (ms < 300) {
      setError("Hold the button while you speak.");
      return;
    }
    doneRef.current(encodeWav(pcm), ms);
  }, []);

  const start = useCallback(async () => {
    if (mic.current || state === "starting") return;
    setError(null);
    setElapsed(0);
    setState("starting");
    warmup();
    chunks.current = [];
    samples.current = 0;
    try {
      mic.current = await openMic((pcm) => {
        chunks.current.push(pcm);
        samples.current += pcm.length;
        const ms = (samples.current / 16000) * 1000;
        setElapsed(ms);
        setLevel(Math.min(1, rms(pcm) * 6));
        if (ms >= maxMs) void stop();
      });
      setState("recording");
    } catch (e) {
      setState("error");
      setError(e instanceof Error && e.name === "NotAllowedError" ? "Microphone permission is blocked." : (e as Error).message);
    }
  }, [maxMs, state, stop]);

  useEffect(() => () => void mic.current?.close(), []);
  return { state, elapsed, level, error, start, stop, setError };
}

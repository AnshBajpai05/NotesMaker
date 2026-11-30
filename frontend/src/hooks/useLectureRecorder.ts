import { useCallback, useEffect, useRef, useState } from "react";
import { openMic, type MicHandle } from "../audio/mic";
import { enqueue, onPending } from "../audio/offlineQueue";
import { Segmenter } from "../audio/segmenter";
import { encodeWav } from "../audio/wav";

/**
 * Whole-class capture: mic -> 16 kHz -> silence-aware segments -> IndexedDB queue -> upload.
 * Audio never piles up in memory (each segment is handed to IndexedDB), so a 40-minute class is
 * safe on a 2 GB phone. A screen wake lock keeps the phone from sleeping mid-class.
 */
export function useLectureRecorder(opts: { minS: number; maxS: number }) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [level, setLevel] = useState(0);
  const [segments, setSegments] = useState(0);
  const [pending, setPending] = useState(0);
  const [error, setError] = useState<string | null>(null);
  /** true when the teacher has been hard to hear for 40 s (phone too far, mic not clipped on) */
  const [tooQuiet, setTooQuiet] = useState(false);
  const lastLoud = useRef(0);
  const mic = useRef<MicHandle | null>(null);
  const seg = useRef<Segmenter | null>(null);
  const lock = useRef<{ release: () => Promise<void> } | null>(null);

  useEffect(() => {
    const off = onPending(setPending);
    return () => {
      off();
    };
  }, []);

  const start = useCallback(
    async (lectureId: string) => {
      setError(null);
      const s = new Segmenter(
        (segment) => {
          setSegments(segment.seq + 1);
          void enqueue({ lectureId, seq: segment.seq, offsetMs: segment.offsetMs, durationMs: segment.durationMs, wav: encodeWav(segment.pcm) });
        },
        opts.minS,
        opts.maxS,
      );
      let lastLevel = 0;
      lastLoud.current = performance.now();
      s.onLevel = (r) => {
        const now = performance.now();
        if (r > 0.02) lastLoud.current = now; // a voice at a normal distance is well above this
        const quiet = now - lastLoud.current > 40000; // 40 s: writing on the board in silence is normal
        setTooQuiet((q) => (q === quiet ? q : quiet));
        if (now - lastLevel > 120) {
          lastLevel = now;
          setLevel(Math.min(1, r * 6));
          setElapsed(s.elapsedMs);
        }
      };
      seg.current = s;
      try {
        mic.current = await openMic((pcm) => s.push(pcm));
        setRecording(true);
        try {
          lock.current = (await (navigator as any).wakeLock?.request("screen")) ?? null;
        } catch {
          lock.current = null;
        }
      } catch (e) {
        setError(e instanceof Error && e.name === "NotAllowedError" ? "Microphone permission is blocked." : (e as Error).message);
      }
    },
    [opts.minS, opts.maxS],
  );

  /** Flushes the partial segment; returns the total number of segments (for `expected_segments`). */
  const stop = useCallback(async (): Promise<number> => {
    const s = seg.current;
    const m = mic.current;
    mic.current = null;
    if (m) await m.close();
    const total = s ? s.flush() : 0;
    setSegments(total);
    setRecording(false);
    setLevel(0);
    setTooQuiet(false);
    await lock.current?.release().catch(() => {});
    lock.current = null;
    return total;
  }, []);

  useEffect(() => () => void mic.current?.close(), []);
  return { recording, elapsed, level, segments, pending, error, tooQuiet, start, stop };
}

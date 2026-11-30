import { useEffect, useRef, useState } from "react";
import { listMics, openMic, savedMicId, saveMicId } from "../audio/mic";
import { Mic, X } from "./icons";
import { Button, cx } from "./ui";

const SETUP_KEY = "nm_mic_setup";
type SetupKind = "clip" | "bluetooth" | "board" | "table";

const SETUPS: { kind: SetupKind; emoji: string; title: string; sub: string; best?: boolean }[] = [
  { kind: "clip", emoji: "🎙️", title: "Clip-on mic", sub: "Wired mic (₹300–800) on your collar, phone in pocket. Face the board freely.", best: true },
  { kind: "bluetooth", emoji: "🎧", title: "Bluetooth earphones", sub: "Neckband or earbuds with a mic." },
  { kind: "board", emoji: "🖥️", title: "Smart board / class PC", sub: "Open NotesMate on the board. Add a clip-on mic if you can." },
  { kind: "table", emoji: "📱", title: "Phone on the table", sub: "Works within about 2 metres. We'll warn you if it's too far." },
];

export function savedSetup(): SetupKind | null {
  try {
    return (localStorage.getItem(SETUP_KEY) as SetupKind) || null;
  } catch {
    return null;
  }
}

/**
 * "How will you record?" + mic chooser + 5-second mic check. The teacher never has to hold the phone.
 */
export function MicSetup({ onClose }: { onClose: () => void }) {
  const [kind, setKind] = useState<SetupKind | null>(savedSetup());
  const [mics, setMics] = useState<MediaDeviceInfo[]>([]);
  const [micId, setMicId] = useState<string>(savedMicId() ?? "");
  const [checking, setChecking] = useState(false);
  const [level, setLevel] = useState(0);
  const [result, setResult] = useState<"good" | "quiet" | "noisy" | null>(null);
  const stopRef = useRef<(() => Promise<void>) | null>(null);

  useEffect(() => {
    void listMics().then(setMics).catch(() => {});
    return () => void stopRef.current?.();
  }, []);

  function choose(k: SetupKind) {
    setKind(k);
    try {
      localStorage.setItem(SETUP_KEY, k);
    } catch {
      /* storage blocked */
    }
  }

  async function check() {
    setResult(null);
    setChecking(true);
    const levels: number[] = [];
    try {
      const h = await openMic((pcm) => {
        let sum = 0;
        for (let i = 0; i < pcm.length; i++) sum += (pcm[i] / 32768) ** 2;
        const rms = Math.sqrt(sum / Math.max(1, pcm.length));
        levels.push(rms);
        setLevel(Math.min(1, rms * 6));
      }, { deviceId: micId || undefined }); // same mic the class recording will use
      stopRef.current = h.close;
      void listMics().then(setMics).catch(() => {}); // labels appear after permission
      await new Promise((r) => setTimeout(r, 5000));
      await h.close();
      stopRef.current = null;
      const sorted = [...levels].sort((a, b) => a - b);
      const loud = sorted[Math.floor(sorted.length * 0.9)] ?? 0; // speaking level
      const floor = sorted[Math.floor(sorted.length * 0.2)] ?? 0; // background level
      setResult(loud < 0.03 ? "quiet" : floor > 0.5 * loud ? "noisy" : "good");
    } catch {
      setResult("quiet");
    } finally {
      setChecking(false);
      setLevel(0);
    }
  }

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-ink/40" onClick={onClose}>
      <div className="mx-auto mt-10 max-w-lg rounded-3xl bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-xl font-extrabold">How will you record?</h2>
          <button onClick={onClose} className="rounded-full p-1 hover:bg-ink/5" aria-label="Close"><X /></button>
        </div>
        <p className="mb-3 text-sm text-ink-soft">You never need to hold the phone. Pick what you have; you can change it any time.</p>
        <div className="grid gap-2">
          {SETUPS.map((s) => (
            <button key={s.kind} onClick={() => choose(s.kind)}
              className={cx("flex items-start gap-3 rounded-2xl border-2 p-3 text-left", kind === s.kind ? "border-ink bg-paper" : "border-line")}>
              <span className="text-3xl leading-none">{s.emoji}</span>
              <span className="flex-1">
                <span className="block font-extrabold">{s.title}{s.best && <span className="ml-2 rounded-full bg-leaf px-2 py-0.5 text-[10px] font-bold text-white">BEST</span>}</span>
                <span className="block text-xs text-ink-soft">{s.sub}</span>
              </span>
            </button>
          ))}
        </div>

        {mics.length > 1 && (
          <label className="mt-4 block text-sm font-semibold">Microphone
            <select value={micId} onChange={(e) => { setMicId(e.target.value); saveMicId(e.target.value || null); }}
              className="mt-1 h-11 w-full rounded-xl border border-line bg-paper px-2 text-sm">
              <option value="">Automatic (prefer a plugged-in mic)</option>
              {mics.map((m, i) => <option key={m.deviceId || i} value={m.deviceId}>{m.label || `Microphone ${i + 1}`}</option>)}
            </select>
          </label>
        )}

        <div className="mt-4 rounded-2xl bg-paper p-4">
          <div className="font-extrabold">5-second mic check</div>
          <p className="text-sm text-ink-soft">Stand where you teach and say "Good morning, class".</p>
          <div className="mt-3 flex items-center gap-3">
            <div className={cx("relative grid size-12 place-items-center rounded-full", checking ? "bg-coral text-white" : "bg-white ring-1 ring-line")}>
              {checking && <span className="absolute inset-0 rounded-full bg-coral/30" style={{ transform: `scale(${1 + level})` }} />}
              <Mic size={22} className="relative" />
            </div>
            <Button onClick={check} busy={checking}>{checking ? "Listening…" : "Start check"}</Button>
          </div>
          {result === "good" && <p className="mt-3 rounded-xl bg-leaf-soft p-2 text-sm font-bold text-leaf">✓ Good. We can hear you clearly.</p>}
          {result === "quiet" && <p className="mt-3 rounded-xl bg-coral-soft p-2 text-sm font-bold text-coral">Too quiet. Clip the mic on, or move the phone closer to where you stand.</p>}
          {result === "noisy" && <p className="mt-3 rounded-xl bg-marigold-soft p-2 text-sm font-bold text-[#9a5b00]">Lots of background noise. A clip-on mic will help a lot.</p>}
        </div>
        <Button className="mt-4 w-full" size="lg" onClick={onClose}>Done</Button>
      </div>
    </div>
  );
}

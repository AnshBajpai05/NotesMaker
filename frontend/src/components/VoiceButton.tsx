import { useRef, useState } from "react";
import { useVoiceInput } from "../hooks/useVoiceInput";
import { ui } from "../lib/i18n";
import { useMe } from "../lib/me";
import { Keyboard, Mic, Sparkle, Stop } from "./icons";
import { cx, Spinner } from "./ui";

type Props = {
  maxMs: number;
  lang: string;
  onAudio: (wav: Blob | null, fixture?: string) => Promise<void> | void;
  busy?: boolean;
  label?: string;
  hint?: string;
  fixture?: string;
  size?: "md" | "lg" | "xl";
  tone?: "ink" | "coral" | "marigold";
  disabled?: boolean;
  /** Typed / Wispr Flow desktop dictation fallback: text goes straight to the same endpoint, no audio. */
  onText?: (text: string) => Promise<void> | void;
};

const DICTATE: Record<string, string> = {
  en: "Type, or dictate with Wispr Flow",
  ta: "தட்டச்சு செய், அல்லது Wispr Flow-ல் சொல்",
  hi: "टाइप करें, या Wispr Flow से बोलें",
};
const SEND: Record<string, string> = { en: "Send", ta: "அனுப்பு", hi: "भेजें" };

function DictateBox({ lang, busy, onText }: { lang: string; busy?: boolean; onText: (t: string) => Promise<void> | void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="no-print -mt-1 inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold text-ink-soft hover:bg-ink/5">
        <Keyboard size={13} /> {DICTATE[lang] ?? DICTATE.en}
      </button>
    );
  }
  return (
    <form
      className="w-full max-w-md animate-rise"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!text.trim()) return;
        await onText(text.trim());
        setText("");
        setOpen(false);
      }}
    >
      <textarea autoFocus value={text} onChange={(e) => setText(e.target.value)} lang={lang} rows={3}
        placeholder="Hold your Wispr Flow hotkey and speak. It types here."
        className="w-full rounded-xl border border-line bg-white p-3 text-[15px] focus:border-ink-2 focus:outline-none" />
      <div className="mt-2 flex justify-end gap-2">
        <button type="button" onClick={() => setOpen(false)} className="h-9 rounded-lg px-3 text-sm font-semibold text-ink-soft hover:bg-ink/5">✕</button>
        <button type="submit" disabled={busy || !text.trim()} className="h-9 rounded-lg bg-ink px-4 text-sm font-bold text-white disabled:opacity-50">{SEND[lang] ?? SEND.en}</button>
      </div>
    </form>
  );
}

/**
 * Press-and-hold to talk; a quick tap toggles recording on (tap again to stop) for accessibility.
 * Shows a countdown ring for the purpose's max length. In DEMO_MODE a "use sample" link sends a
 * fixture id instead of audio (the backend's mock STT supplies the words).
 */
export function VoiceButton({ maxMs, lang, onAudio, busy, label, hint, fixture, size = "lg", tone = "ink", disabled, onText }: Props) {
  const { config } = useMe();
  const v = useVoiceInput(maxMs, (wav) => void onAudio(wav));
  const downAt = useRef(0);
  const [toggled, setToggled] = useState(false);
  const recording = v.state === "recording" || v.state === "starting";

  const onDown = (e: React.PointerEvent) => {
    if (disabled || busy) return;
    e.preventDefault();
    (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
    if (toggled) {
      setToggled(false);
      void v.stop();
      return;
    }
    downAt.current = Date.now();
    void v.start();
  };
  const onUp = () => {
    if (!recording || toggled) return;
    if (Date.now() - downAt.current < 350) setToggled(true); // quick tap: stay on
    else void v.stop();
  };

  const px = { md: 72, lg: 96, xl: 132 }[size];
  const ring = px + 18;
  const r = ring / 2 - 4;
  const circ = 2 * Math.PI * r;
  const frac = Math.min(1, v.elapsed / maxMs);
  const bg = { ink: "bg-ink", coral: "bg-coral", marigold: "bg-marigold" }[tone];
  const remaining = Math.max(0, Math.ceil((maxMs - v.elapsed) / 1000));

  return (
    <div className="flex flex-col items-center gap-3 select-none">
      <div className="relative grid place-items-center" style={{ width: ring, height: ring }}>
        {recording && (
          <>
            <span className={cx("absolute rounded-full opacity-40 animate-pulse-ring", bg)} style={{ width: px, height: px }} />
            <span className={cx("absolute rounded-full opacity-25", bg)} style={{ width: px + 10 + v.level * 40, height: px + 10 + v.level * 40, transition: "all 90ms" }} />
          </>
        )}
        <svg className="absolute inset-0 -rotate-90" width={ring} height={ring}>
          <circle cx={ring / 2} cy={ring / 2} r={r} stroke="var(--color-line)" strokeWidth="4" fill="none" />
          {recording && (
            <circle cx={ring / 2} cy={ring / 2} r={r} stroke="var(--color-marigold)" strokeWidth="4" fill="none" strokeLinecap="round"
              strokeDasharray={circ} strokeDashoffset={circ * (1 - frac)} />
          )}
        </svg>
        <button data-hold
          type="button"
          onPointerDown={onDown}
          onPointerUp={onUp}
          onPointerCancel={onUp}
          onContextMenu={(e) => e.preventDefault()}
          disabled={disabled}
          aria-label={label ?? ui("hold_to_speak", lang)}
          className={cx("relative grid touch-none place-items-center rounded-full text-white shadow-lg transition active:scale-95 disabled:opacity-40", bg, tone === "marigold" && "text-ink")}
          style={{ width: px, height: px }}
        >
          {busy ? <Spinner className="size-8" /> : recording ? <Stop size={px * 0.32} /> : <Mic size={px * 0.38} />}
        </button>
      </div>
      <div className="min-h-[2.75rem] text-center">
        <div className="text-[15px] font-semibold">
          {busy ? ui("thinking", lang) : recording ? `${ui("listening", lang)} ${remaining}s` : label ?? ui("hold_to_speak", lang)}
        </div>
        {!recording && !busy && hint && <div className="mx-auto mt-0.5 max-w-xs text-[13px] text-ink-soft">{hint}</div>}
        {v.error && <div className="mt-1 text-[13px] font-medium text-coral">{v.error}</div>}
      </div>
      {fixture && config?.demo_mode && !recording && (
        <button type="button" disabled={busy || disabled} onClick={() => void onAudio(null, fixture)}
          className="no-print -mt-1 inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold text-ink-soft hover:bg-ink/5">
          <Sparkle size={13} /> use demo sample
        </button>
      )}
      {onText && !recording && <DictateBox lang={lang} busy={busy} onText={onText} />}
    </div>
  );
}

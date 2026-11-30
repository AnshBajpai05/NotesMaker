import { useEffect, useRef, useState } from "react";
import { SPEECH_LANG, ui } from "../lib/i18n";
import { Pause, Play, Speaker } from "./icons";
import { cx } from "./ui";

let current: { stop: () => void } | null = null;

/** Plays a TTS file, or speaks the text with the phone's own voice when TTS ran offline (mock). */
export function AudioPlayer({ url, text, lang, size = "md", label, onPlay, className }: {
  url: string | null | undefined;
  text: string;
  lang: string;
  size?: "sm" | "md" | "lg";
  label?: string;
  onPlay?: () => void;
  className?: string;
}) {
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [slow, setSlow] = useState(() => {
    try {
      return localStorage.getItem("nm_slow_voice") === "1";
    } catch {
      return false;
    }
  });
  const audio = useRef<HTMLAudioElement | null>(null);
  const rate = slow ? 0.75 : 1;
  useEffect(() => {
    if (audio.current) audio.current.playbackRate = rate;
  }, [rate]);
  function toggleSlow() {
    setSlow((v) => {
      try {
        localStorage.setItem("nm_slow_voice", v ? "0" : "1");
      } catch {
        /* storage blocked */
      }
      return !v;
    });
  }

  useEffect(() => () => stop(), []);
  useEffect(() => {
    // a new voice note in the same player: drop the old audio element
    audio.current?.pause();
    audio.current = null;
    setPlaying(false);
    setProgress(0);
  }, [url, text]);

  function stop() {
    audio.current?.pause();
    if (!url) window.speechSynthesis?.cancel();
    setPlaying(false);
  }

  function play() {
    current?.stop();
    current = { stop };
    onPlay?.();
    if (url) {
      if (!audio.current) {
        audio.current = new Audio(url);
        audio.current.ontimeupdate = () => {
          const a = audio.current!;
          setProgress(a.duration ? a.currentTime / a.duration : 0);
        };
        audio.current.onended = () => {
          setPlaying(false);
          setProgress(0);
        };
      }
      audio.current.playbackRate = rate;
      void audio.current.play().catch(() => setPlaying(false));
      setPlaying(true);
    } else if ("speechSynthesis" in window && SPEECH_LANG[lang]) {
      const u = new SpeechSynthesisUtterance(text);
      if (SPEECH_LANG[lang]) u.lang = SPEECH_LANG[lang];
      const v = u.lang ? window.speechSynthesis.getVoices().find((x) => x.lang.toLowerCase().startsWith(u.lang.toLowerCase().slice(0, 2))) : undefined;
      if (v) u.voice = v;
      u.rate = slow ? 0.7 : 0.95;
      u.onend = () => setPlaying(false);
      u.onerror = () => setPlaying(false);
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
      setPlaying(true);
    }
  }

  const dims = { sm: "size-9", md: "size-12", lg: "size-16" }[size];
  const icon = { sm: 16, md: 20, lg: 28 }[size];
  return (
    <div className={cx("flex items-center gap-3", className)}>
      <button
        onClick={() => (playing ? stop() : play())}
        className={cx("relative grid shrink-0 place-items-center rounded-full bg-ink text-white shadow-md transition active:scale-95", dims)}
        aria-label={playing ? ui("pause", lang) : ui("play", lang)}
      >
        {playing ? <Pause size={icon} /> : <Play size={icon} className="translate-x-[1px]" />}
        {playing && <span className="absolute inset-0 animate-pulse-ring rounded-full bg-ink/40" />}
      </button>
      {size !== "sm" && (
        <div className="min-w-0 flex-1">
          {label && <div className="truncate text-sm font-semibold">{label}</div>}
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-paper-2">
            <div className={cx("h-full rounded-full bg-marigold transition-[width]", !url && playing && "w-full animate-pulse")} style={url ? { width: `${progress * 100}%` } : undefined} />
          </div>
          {!url && (
            <div className="mt-1 flex items-center gap-1 text-[11px] text-ink-soft">
              <Speaker size={11} /> {SPEECH_LANG[lang] ? "phone voice" : "no voice for this language yet: read the text"}
            </div>
          )}
        </div>
      )}
      {size !== "sm" && (
        <button onClick={toggleSlow} aria-pressed={slow} aria-label="Slower"
          className={cx("shrink-0 rounded-full px-2.5 py-1.5 text-xs font-bold ring-1 ring-line", slow ? "bg-marigold text-ink" : "bg-white text-ink-soft")}>
          🐢 {slow ? "0.75×" : "1×"}
        </button>
      )}
    </div>
  );
}

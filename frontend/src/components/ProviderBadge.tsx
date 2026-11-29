import type { TranscribeMeta } from "../lib/types";
import { Bolt } from "./icons";
import { cx } from "./ui";

const NAMES: Record<string, string> = { wispr: "Wispr Flow", sarvam: "Sarvam", groq: "Whisper (Groq)", mock: "Demo sample" };

/** "Transcribed by Wispr Flow in 0.4 s": useful for judges, essential for debugging. */
export function ProviderBadge({ meta, provider, latencyMs, className }: { meta?: TranscribeMeta | null; provider?: string | null; latencyMs?: number | null; className?: string }) {
  const p = meta?.provider ?? provider;
  if (!p) return null;
  const ms = meta ? (meta.provider_latency_ms ?? meta.roundtrip_ms) : latencyMs;
  const isWispr = p === "wispr";
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold",
        isWispr ? "bg-ink text-white" : p === "mock" ? "bg-paper-2 text-ink-soft" : "bg-sky text-ink-2",
        className,
      )}
      title={meta?.fallback_used ? "Fallback provider used" : undefined}
    >
      <Bolt size={11} />
      {NAMES[p] ?? p}
      {meta?.fallback_used && " (fallback)"}
      {ms ? ` · ${(ms / 1000).toFixed(ms < 10000 ? 1 : 0)} s` : ""}
    </span>
  );
}

import { pick } from "../lib/i18n";
import type { Confusion } from "../lib/types";
import { Users } from "./icons";
import { cx } from "./ui";

/** Live per-minute strip of anonymous "Didn't Get It" doubts with labelled spikes. */
export function ConfusionMap({ data, minutes = 15, lang = "en", compact }: { data: Confusion | null; minutes?: number; lang?: string; compact?: boolean }) {
  const span = Math.max(minutes, (data?.max_minute ?? 0) + 2);
  const counts = new Map((data?.minutes ?? []).map((m) => [m.minute, m.count]));
  const peak = Math.max(1, ...counts.values());
  const top = data?.clusters?.[0];
  const spikeMinute = top ? Math.floor(top.start_ms / 60000) : null;

  return (
    <div>
      <div className="flex items-end gap-[3px]" style={{ height: compact ? 64 : 96 }}>
        {Array.from({ length: span }, (_, m) => {
          const c = counts.get(m) ?? 0;
          const isSpike = spikeMinute !== null && Math.abs(m - spikeMinute) <= 1 && c > 0;
          return (
            <div key={m} className="group relative flex h-full flex-1 flex-col justify-end">
              <div
                className={cx("w-full rounded-t-md transition-all duration-500", c ? (isSpike ? "bg-coral" : "bg-marigold") : "bg-paper-2")}
                style={{ height: c ? `${18 + (c / peak) * 82}%` : "6%" }}
              />
              {c > 0 && <div className="absolute -top-5 left-1/2 -translate-x-1/2 text-[11px] font-bold text-ink">{c}</div>}
            </div>
          );
        })}
      </div>
      <div className="mt-1 flex justify-between text-[10px] font-semibold text-ink-soft">
        <span>0 min</span>
        <span>{Math.round(span / 2)}</span>
        <span>{span} min</span>
      </div>
      {top && (
        <div className="mt-3 flex animate-rise items-start gap-2 rounded-xl bg-coral-soft p-3 text-coral">
          <Users size={18} className="mt-0.5 shrink-0" />
          <div>
            <div className="text-[15px] font-bold leading-snug">{pick(top.label, "en")}</div>
            {lang !== "en" && <div className="text-[13px] font-medium" lang={lang}>{pick(top.label, lang)}</div>}
          </div>
        </div>
      )}
      {data && data.clusters.length > 1 && !compact && (
        <ul className="mt-2 space-y-1">
          {data.clusters.slice(1, 4).map((c) => (
            <li key={c.id} className="text-[13px] text-ink-soft">• {pick(c.label, "en")}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

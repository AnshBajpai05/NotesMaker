import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Check, ChevronRight } from "../../components/icons";
import { Card, cx } from "../../components/ui";
import { pick } from "../../lib/i18n";
import type { ML, PortalHomework, PortalNote } from "../../lib/types";

export function SubjectChip({ name, color, lang }: { name: ML; color: string; lang: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-bold" style={{ background: `${color}1A`, color }}>
      <span className="size-1.5 rounded-full" style={{ background: color }} />
      <span lang={lang}>{pick(name, lang)}</span>
    </span>
  );
}

export function StatCard({ label, value, sub, tone = "ink", to }: { label: string; value: ReactNode; sub?: ReactNode; tone?: "ink" | "leaf" | "coral" | "marigold"; to?: string }) {
  const color = { ink: "text-ink", leaf: "text-leaf", coral: "text-coral", marigold: "text-[#b86e00]" }[tone];
  const body = (
    <Card className="h-full p-4 transition hover:shadow-md">
      <div className="text-[11px] font-bold uppercase tracking-wider text-ink-soft">{label}</div>
      <div className={cx("mt-1 text-3xl font-extrabold", color)}>{value}</div>
      {sub && <div className="text-xs text-ink-soft">{sub}</div>}
    </Card>
  );
  return to ? <Link to={to}>{body}</Link> : body;
}

export function NoteRow({ n, lang }: { n: PortalNote; lang: string }) {
  return (
    <Link to={`/portal/notes/${n.note_id}`}>
      <Card className="flex items-center gap-3 p-3 hover:shadow-md">
        <span className="h-12 w-1.5 shrink-0 rounded-full" style={{ background: n.color }} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2"><SubjectChip name={n.subject_name} color={n.color} lang={lang} /><span className="text-[11px] text-ink-soft">{fmtDate(n.date)}</span></div>
          <div className="mt-0.5 truncate text-[15px] font-bold" lang={lang}>{pick(n.title, lang)}</div>
          {lang !== "en" && <div className="truncate text-xs text-ink-soft">{pick(n.title, "en")}</div>}
        </div>
        {n.open_revise > 0 && <span className="rounded-full bg-marigold-soft px-2 py-0.5 text-[11px] font-bold text-[#9a5b00]">{n.open_revise} to revise</span>}
        <ChevronRight className="shrink-0 text-ink-soft" />
      </Card>
    </Link>
  );
}

export function HomeworkRow({ h, lang, onToggle }: { h: PortalHomework; lang: string; onToggle?: (h: PortalHomework) => void }) {
  return (
    <Card className={cx("flex items-start gap-3 p-3", h.state === "done" && "opacity-70")}>
      <button disabled={!onToggle} onClick={() => onToggle?.(h)}
        className={cx("mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg border-2 transition", h.state === "done" ? "border-leaf bg-leaf text-white" : "border-line bg-white", onToggle && "hover:border-leaf")}
        aria-label={h.state === "done" ? "Mark not done" : "Mark done"}>
        {h.state === "done" && <Check size={16} />}
      </button>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <SubjectChip name={h.subject_name} color={h.color} lang={lang} />
          {h.due_date && <span className={cx("text-[11px] font-bold", h.state === "overdue" ? "text-coral" : "text-ink-soft")}>{h.state === "overdue" ? "Overdue · " : "Due "}{fmtDate(h.due_date)}</span>}
          {h.source === "notes" && <span className="text-[11px] font-semibold text-ink-soft">· set in class</span>}
        </div>
        <p className={cx("mt-1 text-[15px]", h.state === "done" && "line-through")} lang={lang}>{pick(h.text, lang)}</p>
      </div>
    </Card>
  );
}

export function fmtDate(d: string | null | undefined): string {
  if (!d) return "";
  const dt = new Date(`${d}T00:00:00`);
  const today = new Date();
  const diff = Math.round((dt.getTime() - new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime()) / 86400000);
  if (diff === 0) return "today";
  if (diff === 1) return "tomorrow";
  if (diff === -1) return "yesterday";
  return dt.toLocaleDateString(undefined, { weekday: diff > -7 && diff < 7 ? "short" : undefined, day: "numeric", month: "short" });
}

export function Ring({ pct, size = 96, color = "var(--color-leaf)" }: { pct: number | null; size?: number; color?: string }) {
  const r = size / 2 - 8;
  const c = 2 * Math.PI * r;
  return (
    <svg width={size} height={size} className="-rotate-90">
      <circle cx={size / 2} cy={size / 2} r={r} stroke="var(--color-paper-2)" strokeWidth="10" fill="none" />
      <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth="10" fill="none" strokeLinecap="round"
        strokeDasharray={c} strokeDashoffset={c * (1 - (pct ?? 0) / 100)} />
    </svg>
  );
}

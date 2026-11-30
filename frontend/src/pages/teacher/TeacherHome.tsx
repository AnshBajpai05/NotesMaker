import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Check, ChevronRight, Clock, Power, Question } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { LanguagePicker } from "../../components/LanguagePicker";
import { MicSetup } from "../../components/MicSetup";
import { Badge, Button, Card, cx, Empty, SectionTitle, useToast } from "../../components/ui";
import { get, patch, post } from "../../lib/api";
import { clock, LANG_LABEL, pick, timeAgo, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { Delivery, Lecture, ML } from "../../lib/types";

export type Slot = {
  id: string; period: number; subject: string; subject_name: ML; color: string; start: string; end: string;
  start_at: string; end_at: string; section_id: string; section: string; teacher: string | null;
  state: "live" | "done" | "upcoming"; lecture?: { id: string; status: string; note_id: string | null };
};
type Today = { date: string; slots: Slot[]; classes: { section_id: string; section: string; subject: string; subject_name: ML; color: string; students: number }[];
  auto_publish: boolean; live: { id: string; section_id: string; subject: string; scheduled_end_at: string | null } | null };

export default function TeacherHome() {
  const { me } = useMe();
  const navigate = useNavigate();
  const [today, setToday] = useState<Today | null>(null);
  const [lectures, setLectures] = useState<Lecture[]>([]);
  const [inbox, setInbox] = useState<Delivery[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [extra, setExtra] = useState(false);
  const [now, setNow] = useState(Date.now());
  const [micSetup, setMicSetup] = useState(false);
  const [langFor, setLangFor] = useState<string | null>(null);
  const toast = useToast();

  const load = useCallback(() => {
    get<Today>("/api/teacher/today").then(setToday);
    get<Lecture[]>("/api/teacher/lectures").then(setLectures);
    get<Delivery[]>("/api/me/inbox").then((d) => setInbox(d.filter((x) => x.kind === "parent_question")));
  }, []);
  useEffect(() => {
    load();
    const t = setInterval(() => setNow(Date.now()), 15000);
    return () => clearInterval(t);
  }, [load]);

  async function start(body: Record<string, unknown>, key: string) {
    setBusy(key);
    try {
      const r = await post<{ id: string }>("/api/lectures", body);
      navigate(`/teacher/live/${r.id}?autostart=1`);
    } finally {
      setBusy(null);
    }
  }

  const live = today?.slots.find((s) => s.state === "live" && !s.lecture);
  const nextUp = today?.slots.find((s) => s.state === "upcoming");
  const minsLeft = (iso: string) => Math.max(0, Math.round((new Date(iso).getTime() - now) / 60000));
  const dateLabel = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });

  return (
    <Shell wide>
      <PageTitle title={`${ui("hello", me?.lang ?? "en")}, ${me?.first_name ?? ""}`} sub={dateLabel} />

      {/* NotesMaker */}
      {today?.live ? (
        <Card className="overflow-hidden border-coral">
          <div className="flex flex-wrap items-center gap-4 bg-coral p-5 text-white">
            <span className="relative grid size-14 place-items-center rounded-full bg-white/20"><Power size={26} /><span className="absolute inset-0 animate-pulse-ring rounded-full bg-white/30" /></span>
            <div className="flex-1">
              <div className="text-xs font-bold uppercase tracking-widest">● Recording this class</div>
              <div className="text-xl font-extrabold">{pick(today.slots.find((s) => s.lecture?.id === today.live!.id)?.subject_name ?? { en: today.live.subject }, "en")} · Class {today.classes.find((c) => c.section_id === today.live!.section_id)?.section}</div>
              {today.live.scheduled_end_at && <div className="text-sm opacity-90">Ends at {clock(today.live.scheduled_end_at)} · {minsLeft(today.live.scheduled_end_at)} min left · notes go out automatically</div>}
            </div>
            <Button variant="secondary" size="lg" onClick={() => navigate(`/teacher/live/${today.live!.id}`)}>Open</Button>
          </div>
        </Card>
      ) : live ? (
        <Card className="overflow-hidden">
          <div className="grid gap-0 md:grid-cols-[1fr_auto]">
            <div className="bg-ink p-6 text-white">
              <div className="text-xs font-bold uppercase tracking-widest text-marigold">Now · Period {live.period}</div>
              <div className="mt-1 text-3xl font-extrabold">{pick(live.subject_name, "en")} · Class {live.section}</div>
              <div className="mt-1 flex items-center gap-2 text-white/80"><Clock size={16} /> {live.start}–{live.end} · {minsLeft(live.end_at)} min left in this period</div>
              <p className="mt-3 max-w-xl text-sm text-white/70">Press ON and teach. Recording stops at {live.end}; bilingual notes reach all {today?.classes.find((c) => c.section_id === live.section_id)?.students ?? ""} students and a voice note reaches every parent straight after.</p>
            </div>
            <button onClick={() => start({ section_id: live.section_id, slot_id: live.id }, live.id)} disabled={!!busy}
              className="group flex flex-col items-center justify-center gap-2 bg-marigold px-10 py-6 text-ink transition hover:brightness-105 disabled:opacity-60">
              <span className="grid size-24 place-items-center rounded-full bg-ink text-white shadow-xl transition group-active:scale-95"><Power size={44} /></span>
              <span className="text-lg font-extrabold">{busy === live.id ? "Starting…" : "ON"}</span>
              <span className="text-xs font-semibold">Start notes</span>
            </button>
          </div>
        </Card>
      ) : (
        <Card className="flex flex-wrap items-center gap-4 p-5">
          <span className="grid size-12 place-items-center rounded-full bg-paper-2"><Power size={22} /></span>
          <div className="flex-1">
            {(() => {
              const sent = today?.slots.find((s) => s.state === "live" && s.lecture?.status === "published");
              return (
                <div className="font-extrabold">
                  {sent ? `Period ${sent.period} · Class ${sent.section}: notes already sent to every student ✓` : "No class right now"}
                </div>
              );
            })()}
            <div className="text-sm text-ink-soft">{nextUp ? `Next: ${pick(nextUp.subject_name, "en")} · ${nextUp.section} at ${nextUp.start}` : "That's all for today."}</div>
          </div>
          <Button onClick={() => setExtra(true)}><Power size={18} /> Start an extra class</Button>
        </Card>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-3">
        <AutoPublish value={today?.auto_publish ?? true} onChange={async (v) => { await patch("/api/teacher/settings", { auto_publish: v }); load(); }} />
        <button onClick={() => setMicSetup(true)} className="rounded-full bg-white px-3 py-1.5 text-sm font-semibold ring-1 ring-line">🎙️ Mic setup</button>
        {today && today.classes.length > 0 && (
          <select value="" onChange={(e) => e.target.value && setLangFor(e.target.value)} className="rounded-full bg-white px-3 py-1.5 text-sm font-semibold ring-1 ring-line">
            <option value="">🌐 Class teaching language…</option>
            {[...new Map(today.classes.map((c) => [c.section_id, c])).values()].map((c) => <option key={c.section_id} value={c.section_id}>Class {c.section}</option>)}
          </select>
        )}
        {!extra && (today?.live || live) && <button onClick={() => setExtra(true)} className="text-sm font-semibold text-ink-2">+ Extra class</button>}
      </div>
      {extra && today && <ExtraClass classes={today.classes} busy={busy === "extra"} onCancel={() => setExtra(false)}
        onStart={(section_id, subject, minutes) => start({ section_id, subject, duration_min: minutes }, "extra")} />}

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.3fr_1fr]">
        <div>
          <SectionTitle>Today's timetable</SectionTitle>
          {today && today.slots.length === 0 && <Empty>No periods today.</Empty>}
          <div className="space-y-2">
            {today?.slots.map((s) => (
              <Card key={s.id} className={cx("flex items-center gap-3 p-3", s.state === "live" && "ring-2 ring-marigold")}>
                <div className="w-14 text-center"><div className="text-[11px] font-bold text-ink-soft">P{s.period}</div><div className="text-sm font-extrabold">{s.start}</div></div>
                <span className="h-10 w-1.5 rounded-full" style={{ background: s.color }} />
                <div className="min-w-0 flex-1">
                  <div className="font-bold">{pick(s.subject_name, "en")} · Class {s.section}</div>
                  <div className="text-xs text-ink-soft">{s.start}–{s.end}</div>
                </div>
                {s.lecture ? (
                  <Link to={s.lecture.status === "recording" ? `/teacher/live/${s.lecture.id}` : `/teacher/lecture/${s.lecture.id}`}>
                    <Badge tone={s.lecture.status === "published" ? "leaf" : s.lecture.status === "recording" ? "coral" : "marigold"}>
                      {s.lecture.status === "published" ? <><Check size={12} /> Notes sent</> : s.lecture.status === "recording" ? "● Recording" : "Writing notes…"}
                    </Badge>
                  </Link>
                ) : s.state === "live" ? (
                  <Badge tone="coral">Now</Badge>
                ) : (
                  <button disabled={!!busy || !!today.live} onClick={() => start({ section_id: s.section_id, slot_id: s.id }, s.id)}
                    className="rounded-full px-3 py-1 text-xs font-bold text-ink-2 hover:bg-sky disabled:opacity-40">Teach now</button>
                )}
              </Card>
            ))}
          </div>
        </div>
        <div>
          {inbox.length > 0 && (
            <>
              <SectionTitle>Parent questions</SectionTitle>
              <div className="space-y-2">
                {inbox.slice(0, 3).map((d) => (
                  <Card key={d.id} className="flex items-start gap-3 p-3">
                    <Question className="mt-0.5 shrink-0 text-marigold" />
                    <div><div className="text-sm font-bold">{pick(d.title, "en")}</div><div className="text-[14px]">{d.text}</div></div>
                  </Card>
                ))}
              </div>
            </>
          )}
          <SectionTitle action={<Link to="/teacher/notes" className="text-xs font-semibold text-ink-2">All notes →</Link>}>Recent classes</SectionTitle>
          {lectures.length === 0 && <Empty>Your class notes will appear here.</Empty>}
          <div className="space-y-2">
            {lectures.slice(0, 6).map((l) => (
              <Link key={l.id} to={l.status === "recording" ? `/teacher/live/${l.id}` : `/teacher/lecture/${l.id}`}>
                <Card className="flex items-center gap-3 p-3 hover:shadow-md">
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-bold">{l.chapter ? pick(l.chapter.title, "en") : l.subject}</div>
                    <div className="text-xs text-ink-soft">Class {l.section?.name} · {timeAgo(l.started_at)}</div>
                  </div>
                  <StatusBadge status={l.status} />
                  <ChevronRight className="text-ink-soft" />
                </Card>
              </Link>
            ))}
          </div>
        </div>
      </div>
      {micSetup && <MicSetup onClose={() => setMicSetup(false)} />}
      {langFor && (
        <LanguagePicker value={(me?.lang ?? "en")} title="Which language do you teach this class in?"
          onClose={() => setLangFor(null)}
          onPick={async (code) => {
            const langs = code === "en" ? ["en"] : [code, "en"];
            await patch(`/api/sections/${langFor}/langs`, { lecture_langs: langs });
            toast({ title: `Notes will be in ${langs.map((l) => LANG_LABEL[l] ?? l).join(" + ")}`, tone: "leaf" });
            setLangFor(null);
          }} />
      )}
    </Shell>
  );
}

function AutoPublish({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return (
    <button onClick={() => onChange(!value)} className="flex items-center gap-2 rounded-full bg-white px-3 py-1.5 text-sm font-semibold ring-1 ring-line">
      <span className={cx("relative h-5 w-9 rounded-full transition", value ? "bg-leaf" : "bg-line")}>
        <span className={cx("absolute top-0.5 size-4 rounded-full bg-white shadow transition", value ? "left-[18px]" : "left-0.5")} />
      </span>
      {value ? "Notes go to students the moment the period ends" : "I'll review notes before they're sent"}
    </button>
  );
}

function ExtraClass({ classes, onStart, onCancel, busy }: { classes: Today["classes"]; onStart: (section: string, subject: string, minutes: number) => void; onCancel: () => void; busy: boolean }) {
  const [pickIdx, setPickIdx] = useState(0);
  const [minutes, setMinutes] = useState(40);
  const c = classes[pickIdx];
  return (
    <Card className="mt-3 animate-rise p-4">
      <div className="font-extrabold">Extra class</div>
      <div className="mt-2 flex flex-wrap gap-2">
        {classes.map((cl, i) => (
          <button key={`${cl.section_id}${cl.subject}`} onClick={() => setPickIdx(i)} className={cx("rounded-full px-3 py-1.5 text-sm font-semibold ring-1", i === pickIdx ? "bg-ink text-white ring-ink" : "bg-white ring-line")}>
            {cl.section} · {pick(cl.subject_name, "en")}
          </button>
        ))}
      </div>
      <div className="mt-3 text-sm font-semibold">Length</div>
      <div className="mt-1 flex flex-wrap gap-2">
        {[2, 5, 10, 20, 40].map((m) => (
          <button key={m} onClick={() => setMinutes(m)} className={cx("rounded-full px-3 py-1.5 text-sm font-semibold ring-1", m === minutes ? "bg-marigold ring-marigold" : "bg-white ring-line")}>{m} min</button>
        ))}
      </div>
      <div className="mt-4 flex gap-2">
        <Button busy={busy} onClick={() => c && onStart(c.section_id, c.subject, minutes)}><Power size={18} /> ON · {minutes} min</Button>
        <Button variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </Card>
  );
}

export function StatusBadge({ status }: { status: Lecture["status"] }) {
  if (status === "recording") return <Badge tone="coral">● Recording</Badge>;
  if (status === "processing") return <Badge tone="marigold">Writing notes…</Badge>;
  if (status === "draft") return <Badge tone="marigold">Review & publish</Badge>;
  return <Badge tone="leaf">Sent to students</Badge>;
}

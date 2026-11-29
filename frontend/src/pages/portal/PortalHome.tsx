import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { Book, Check, ChevronRight, Question, Sparkle } from "../../components/icons";
import { Shell } from "../../components/Shell";
import { Card, cx, Empty, SectionTitle, Spinner, useToast } from "../../components/ui";
import { get, post } from "../../lib/api";
import { pick, timeAgo, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Delivery, ML, PortalHomework, PortalNote, PortalSlot } from "../../lib/types";
import { HomeworkRow, NoteRow, StatCard } from "./bits";

type Home = {
  student: { id: string; first_name: string; last_name: string; names: Record<string, string>; roll_no: number | null; lang: string };
  today: PortalSlot[];
  live_lecture: { id: string; subject: string; scheduled_end_at: string | null } | null;
  new_notes: PortalNote[];
  notes_today: number;
  homework_due: PortalHomework[];
  homework_pending: number;
  attendance: { pct: number | null; days_absent: number };
  grades: { overall_pct: number | null; overall_grade: string | null };
  quizzes: { id: string; title: ML; kind: string }[];
  open_revise: number;
  missed_today: boolean;
  inbox: Delivery[];
};

const HELLO: ML = { en: "Hello", ta: "வணக்கம்", hi: "नमस्ते" };
const DAY_OF: ML = { en: "'s day at school", ta: "-இன் இன்றைய பள்ளி நாள்", hi: " का आज का स्कूल" };

export default function PortalHome() {
  const { me } = useMe();
  const toast = useToast();
  const [home, setHome] = useState<Home | null>(null);
  const focusSlot = useRef<HTMLDivElement | null>(null);
  const parent = me?.role === "parent";
  const lang = me?.lang ?? "ta";
  const load = useCallback(() => get<Home>("/api/portal/home").then(setHome), []);
  useEffect(() => void load(), [load]);
  useSSE([me ? `user:${me.id}` : null, me?.section ? `section:${me.section.id}` : null], {
    delivery: (d: Delivery) => {
      if (["notes", "absence_alert", "parent_daily"].includes(d.kind)) toast({ title: pick(d.title, lang), body: d.text.slice(0, 120), tone: "leaf" });
      void load();
    },
    notes_published: () => void load(),
    lecture_started: () => void load(),
    lecture_ended: () => void load(),
    quiz_assigned: () => void load(),
  });

  useEffect(() => {
    // bring the period that matters (live now, or the latest with notes) into view
    void focusSlot.current?.scrollIntoView({ inline: "center", block: "nearest" });
  }, [home]);

  if (!home) return <Shell><div className="grid place-items-center py-20"><Spinner /></div></Shell>;
  const focusId = (home.today.find((s) => s.state === "live") ?? [...home.today].reverse().find((s) => s.lecture?.note_id))?.id;
  const childName = home.student.names?.[lang] ?? home.student.first_name;
  const today = new Date().toDateString();
  const missed = parent
    ? home.inbox.filter((d) => d.kind === "absence_alert" && new Date(d.created_at).toDateString() === today).slice(0, 1)
    : home.inbox.filter((d) => d.meta?.absent && ["notes", "voice_summary", "catchup_quiz"].includes(d.kind));
  const missedSummary = parent ? missed[0] : missed.find((d) => d.kind === "voice_summary");
  const missedNotes = parent ? missed[0] : missed.find((d) => d.kind === "notes");
  const catchQuiz = home.inbox.find((d) => d.kind === "catchup_quiz");
  const voiceNotes = home.inbox.filter((d) => d.audio_url || ["absence_alert", "parent_daily", "circular", "teach_amma", "homework"].includes(d.kind));
  const open = (d?: Delivery) => d && !d.opened_at && post(`/api/deliveries/${d.id}/open`).catch(() => {});

  return (
    <Shell>
      <div className="mb-4">
        <h1 className="text-2xl font-extrabold tracking-tight" lang={lang}>
          {parent ? <>{pick(HELLO, lang)}, {me?.first_name} · <span className="text-ink-soft">{childName}{pick(DAY_OF, lang)}</span></> : <>{pick(HELLO, lang)}, {childName}!</>}
        </h1>
        <div className="text-sm text-ink-soft">Class {me?.section?.name}{home.student.roll_no ? ` · Roll no. ${home.student.roll_no}` : ""}</div>
      </div>

      {home.live_lecture && !parent && (
        <Link to={`/portal/live/${home.live_lecture.id}`} className="mb-4 block">
          <div className="flex items-center gap-4 rounded-3xl bg-coral p-4 text-white shadow-lg">
            <div className="relative grid size-12 shrink-0 place-items-center rounded-full bg-white/20"><Question size={24} /><span className="absolute inset-0 animate-pulse-ring rounded-full bg-white/30" /></div>
            <div className="flex-1">
              <div className="text-xs font-bold uppercase tracking-widest">● {ui("live_now", lang)}</div>
              <div className="font-extrabold" lang={lang}>{ui("didnt_get_it", lang)}? · Whisper a doubt privately</div>
            </div>
            <ChevronRight />
          </div>
        </Link>
      )}

      {/* today's periods */}
      <SectionTitle>Today</SectionTitle>
      {home.today.length === 0 ? <Empty>No school today.</Empty> : (
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
          {home.today.map((s) => {
            const noteId = s.lecture?.note_id;
            const inner = (
              <div className={cx("w-36 shrink-0 rounded-2xl border bg-white p-3 transition", s.state === "live" ? "border-coral ring-2 ring-coral/30" : "border-line", noteId && "hover:shadow-md")}>
                <div className="flex items-center justify-between text-[11px] font-bold text-ink-soft"><span>P{s.period}</span><span>{s.start}</span></div>
                <div className="mt-1 h-1 rounded-full" style={{ background: s.color }} />
                <div className="mt-2 truncate text-sm font-extrabold" lang={lang}>{pick(s.subject_name, lang)}</div>
                <div className="mt-1 text-[11px] font-bold">
                  {noteId ? <span className="inline-flex items-center gap-1 text-leaf"><Check size={12} /> Notes ready</span>
                    : s.state === "live" ? <span className="text-coral">● Now</span>
                    : s.state === "done" ? <span className="text-ink-soft">Done</span>
                    : <span className="text-ink-soft">Upcoming</span>}
                </div>
              </div>
            );
            const ref = s.id === focusId ? focusSlot : undefined;
            return noteId ? <Link key={s.id} to={`/portal/notes/${noteId}`}><div ref={ref}>{inner}</div></Link> : <div key={s.id} ref={ref}>{inner}</div>;
          })}
        </div>
      )}

      {missed.length > 0 && (
        <Card className="mt-4 overflow-hidden border-marigold">
          <div className="bg-marigold-soft p-4">
            <div className="text-xs font-bold uppercase tracking-widest text-[#9a5b00]">{timeAgo(missed[0].created_at)}</div>
            <div className="mt-0.5 text-lg font-extrabold" lang={lang}>{parent ? `${childName} missed class today. The notes are already here.` : ui("missed_class", lang)}</div>
            {!parent && <div className="text-sm text-ink-soft" lang={lang}>{ui("catch_up", lang)}</div>}
          </div>
          <div className="space-y-3 p-4">
            {missedSummary && <AudioPlayer size="lg" url={missedSummary.audio_url} text={missedSummary.text} lang={missedSummary.lang} label={pick(missedSummary.title, lang)} onPlay={() => open(missedSummary)} />}
            <div className="grid grid-cols-2 gap-2">
              {missedNotes && <Link to={`/portal/notes/${missedNotes.ref_id}?d=${missedNotes.id}`} className="flex items-center gap-2 rounded-xl bg-ink px-3 py-3 text-sm font-bold text-white"><Book size={18} /> {ui("open_notes", lang)}</Link>}
              {catchQuiz && !parent && <Link to={`/portal/quiz/${catchQuiz.ref_id}`} className="flex items-center gap-2 rounded-xl bg-white px-3 py-3 text-sm font-bold ring-1 ring-line"><Sparkle size={18} /> {pick(catchQuiz.title, lang)}</Link>}
            </div>
          </div>
        </Card>
      )}

      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Attendance" value={home.attendance.pct !== null ? `${home.attendance.pct}%` : "–"} sub={`${home.attendance.days_absent} day${home.attendance.days_absent === 1 ? "" : "s"} absent (30 days)`} tone={(home.attendance.pct ?? 100) < 85 ? "coral" : "leaf"} to="/portal/attendance" />
        <StatCard label="Grade" value={home.grades.overall_grade ?? "–"} sub={home.grades.overall_pct !== null ? `${home.grades.overall_pct}% average` : ""} to="/portal/grades" />
        <StatCard label="Homework" value={home.homework_pending} sub="pending" tone={home.homework_pending ? "marigold" : "leaf"} to="/portal/homework" />
        <StatCard label={parent ? "To revise" : "Revise this"} value={home.open_revise} sub="boxes in the notes" tone={home.open_revise ? "marigold" : "leaf"} to="/portal/notes" />
      </div>

      {parent && voiceNotes.length > 0 && (
        <>
          <SectionTitle action={<Link to="/portal/messages" className="text-xs font-semibold text-ink-2">All voice notes →</Link>}><span lang={lang}>{ui("your_messages", lang)}</span></SectionTitle>
          <div className="space-y-2">
            {voiceNotes.slice(0, 2).map((d) => (
              <Card key={d.id} className="p-3">
                <div className="flex items-center gap-3">
                  <AudioPlayer size="md" url={d.audio_url} text={d.text} lang={d.lang} />
                  <div className="min-w-0 flex-1"><div className="font-bold" lang={d.lang}>{pick(d.title, d.lang)}</div><div className="text-xs text-ink-soft">{timeAgo(d.created_at)}</div></div>
                </div>
                <p className="mt-2 text-[14px] text-ink-soft" lang={d.lang}>{d.text}</p>
              </Card>
            ))}
          </div>
        </>
      )}

      <div className="mt-2 grid gap-x-6 lg:grid-cols-2">
        <div>
          <SectionTitle action={<Link to="/portal/notes" className="text-xs font-semibold text-ink-2">All notes →</Link>}>{home.notes_today ? `Today's notes (${home.notes_today})` : "Latest notes"}</SectionTitle>
          {home.new_notes.length === 0 ? <Empty>Notes appear here the moment the period ends.</Empty> : (
            <div className="space-y-2">{home.new_notes.slice(0, 4).map((n) => <NoteRow key={n.note_id} n={n} lang={lang} />)}</div>
          )}
        </div>
        <div>
          <SectionTitle action={<Link to="/portal/homework" className="text-xs font-semibold text-ink-2">All homework →</Link>}>Homework due</SectionTitle>
          {home.homework_due.length === 0 ? <Empty>All done!</Empty> : (
            <div className="space-y-2">{home.homework_due.map((h) => <HomeworkRow key={h.id} h={h} lang={lang} />)}</div>
          )}
          {!parent && home.quizzes.length > 0 && (
            <>
              <SectionTitle>Quizzes</SectionTitle>
              <div className="space-y-2">
                {home.quizzes.map((q) => (
                  <Link key={q.id} to={`/portal/quiz/${q.id}`}><Card className="flex items-center gap-3 p-3 hover:shadow-md"><Sparkle className="text-marigold" /><span className="flex-1 font-semibold" lang={lang}>{pick(q.title, lang)}</span><ChevronRight className="text-ink-soft" /></Card></Link>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </Shell>
  );
}

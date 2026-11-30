import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { Book, Check, Sparkle } from "../../components/icons";
import { LanguagePicker } from "../../components/LanguagePicker";
import { VoiceButton } from "../../components/VoiceButton";
import { Shell } from "../../components/Shell";
import { Card, cx, Empty, SectionTitle, Spinner, useToast } from "../../components/ui";
import { get, patch, post, postForm } from "../../lib/api";
import { pick, timeAgo, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Delivery, ML, PortalHomework, PortalNote, PortalSlot } from "../../lib/types";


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


export default function PortalHome() {
  const { me, refresh, loginWithToken } = useMe();
  const toast = useToast();
  const [asking, setAsking] = useState(false);
  const [asked, setAsked] = useState<string | null>(null);
  const [firstRun, setFirstRun] = useState(() => {
    try {
      return localStorage.getItem("nm_lang_chosen") !== "1";
    } catch {
      return false;
    }
  });
  const markChosen = () => {
    try {
      localStorage.setItem("nm_lang_chosen", "1");
    } catch {
      /* storage blocked */
    }
    setFirstRun(false);
  };
  async function ask(wav: Blob | null, fixture?: string, text?: string) {
    setAsking(true);
    try {
      const r = await postForm<{ heard: string }>("/api/parents/question", { audio: wav, text }, { mockFixture: fixture });
      setAsked(r.heard);
    } catch (e) {
      toast({ title: (e as Error).message, tone: "coral" });
    } finally {
      setAsking(false);
    }
  }
  async function switchChild(parentId: string) {
    const r = await post<{ token: string }>("/api/auth/switch-child", { parent_id: parentId });
    await loginWithToken(r.token);
  }
  const [home, setHome] = useState<Home | null>(null);
  const focusSlot = useRef<HTMLDivElement | null>(null);
  const parent = me?.role === "parent";
  const lang = me?.lang ?? "ta";
  // reload when the family switches child (a new login for the same phone)
  const load = useCallback(() => get<Home>("/api/portal/home").then(setHome), [me?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => void load(), [load]);
  useSSE([me ? `user:${me.id}` : null, me?.child ? `user:${me.child.id}` : null, me?.section ? `section:${me.section.id}` : null], {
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
  const missedNotes = parent ? missed[0] : missed.find((d) => d.kind === "notes");
  const catchQuiz = home.inbox.find((d) => d.kind === "catchup_quiz");
  const open = (d?: Delivery) => d && !d.opened_at && post(`/api/deliveries/${d.id}/open`).catch(() => {});

  const latestVoice = parent
    ? home.inbox.find((d) => ["absence_alert", "parent_daily"].includes(d.kind) && new Date(d.created_at).toDateString() === today)
      ?? home.inbox.find((d) => d.audio_url || ["parent_daily", "absence_alert", "circular", "teach_amma"].includes(d.kind))
    : home.inbox.find((d) => d.kind === "voice_summary");
  const latestNote = home.new_notes[0];
  const children = me?.children ?? [];

  return (
    <Shell>
      {/* who: the family's child (switch if more than one) */}
      <div className="mb-3 flex items-center gap-3">
        <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-marigold text-xl font-extrabold text-ink">{childName[0]}</span>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-2xl font-extrabold tracking-tight" lang={lang}>{ui("hello", lang)}, {parent ? me?.first_name : childName}</h1>
          <div className="text-sm text-ink-soft" lang={lang}>{childName} · Class {me?.section?.name}{home.student.roll_no ? ` · ${home.student.roll_no}` : ""}</div>
        </div>
      </div>
      {parent && children.length > 1 && (
        <div className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4">
          {children.map((c) => (
            <button key={c.id} onClick={() => switchChild(c.parent_id)} disabled={c.id === me?.child?.id}
              className={cx("shrink-0 rounded-full px-4 py-2 text-sm font-bold ring-1", c.id === me?.child?.id ? "bg-ink text-white ring-ink" : "bg-white ring-line")}>
              {c.first_name}{c.section ? ` · ${c.section}` : ""}
            </button>
          ))}
        </div>
      )}

      {/* 1. today's voice note: one big button */}
      <Card className="overflow-hidden border-ink">
        <div className="bg-ink p-5 text-white">
          <div className="text-xs font-bold uppercase tracking-widest text-marigold" lang={lang}>{ui("todays_voice_note", lang)}</div>
          {latestVoice ? (
            <>
              <div className="mt-1 text-lg font-extrabold" lang={latestVoice.lang}>{pick(latestVoice.title, latestVoice.lang || lang)}</div>
              <div className="mt-3 rounded-2xl bg-white p-3 text-ink">
                <AudioPlayer size="lg" url={latestVoice.audio_url} text={latestVoice.text} lang={latestVoice.lang || lang} label={timeAgo(latestVoice.created_at)} onPlay={() => open(latestVoice)} />
              </div>
            </>
          ) : <p className="mt-1 text-white/80" lang={lang}>{ui("no_voice_note_yet", lang)}</p>}
        </div>
      </Card>

      {missed.length > 0 && (
        <Card className="mt-3 overflow-hidden border-marigold">
          <div className="bg-marigold-soft p-4">
            <div className="text-xs font-bold uppercase tracking-widest text-[#9a5b00]">{timeAgo(missed[0].created_at)}</div>
            <div className="mt-0.5 text-lg font-extrabold" lang={lang}>{parent ? `${childName} ${ui("missed_today_parent", lang)}` : ui("missed_class", lang)}</div>
          </div>
          <div className="grid grid-cols-2 gap-2 p-3">
            {missedNotes && <Link to={`/portal/notes/${missedNotes.ref_id}?d=${missedNotes.id}`} className="flex items-center gap-2 rounded-xl bg-ink px-3 py-3 text-sm font-bold text-white"><Book size={18} /> <span lang={lang}>{ui("open_notes", lang)}</span></Link>}
            {catchQuiz && <Link to={`/portal/quiz/${catchQuiz.ref_id}`} className="flex items-center gap-2 rounded-xl bg-white px-3 py-3 text-sm font-bold ring-1 ring-line"><Sparkle size={18} /> <span lang={lang}>{pick(catchQuiz.title, lang)}</span></Link>}
          </div>
        </Card>
      )}

      {/* 2. three big cards */}
      <div className="mt-3 grid grid-cols-3 gap-2.5">
        <BigCard to={latestNote ? `/portal/notes/${latestNote.note_id}` : "/portal/notes"} emoji="📖" label={ui("notes", lang)} lang={lang}
          badge={home.notes_today ? String(home.notes_today) : undefined} tone="bg-white" />
        <BigCard to="/portal/homework" emoji="✏️" label={ui("homework", lang)} lang={lang}
          badge={home.homework_pending ? String(home.homework_pending) : undefined} tone="bg-white" />
        <BigCard to="/portal/practice" emoji="🎤" label={ui("practice", lang)} lang={lang}
          badge={home.quizzes.length ? String(home.quizzes.length) : undefined} tone="bg-marigold" />
      </div>

      {/* 3. ask the teacher by voice */}
      {parent && (
        <Card className="mt-3 p-4">
          <div className="mb-2 font-extrabold" lang={lang}>🙋 {ui("ask_teacher", lang)}</div>
          {asked ? (
            <div className="animate-rise text-center">
              <div className="mx-auto grid size-10 place-items-center rounded-full bg-leaf-soft text-leaf"><Check /></div>
              <p className="mt-1 text-sm italic text-ink-soft" lang={lang}>"{asked}"</p>
            </div>
          ) : (
            <VoiceButton size="md" maxMs={120000} lang={lang} busy={asking} onAudio={ask} fixture="parent_ta" onText={(t) => ask(null, undefined, t)} />
          )}
        </Card>
      )}

      {/* today's periods (for the curious; not needed to use the app) */}
      <SectionTitle>{clockDay()}</SectionTitle>
      {home.today.length === 0 ? <Empty>No school today.</Empty> : (
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
          {home.today.map((s) => {
            const noteId = s.lecture?.note_id;
            const inner = (
              <div className={cx("w-32 shrink-0 rounded-2xl border bg-white p-3 transition", noteId ? "border-leaf" : "border-line")}>
                <div className="flex items-center justify-between text-[11px] font-bold text-ink-soft"><span>P{s.period}</span><span>{s.start}</span></div>
                <div className="mt-1 h-1 rounded-full" style={{ background: s.color }} />
                <div className="mt-2 truncate text-sm font-extrabold" lang={lang}>{pick(s.subject_name, lang)}</div>
                <div className="mt-1 text-[11px] font-bold">{noteId ? <span className="inline-flex items-center gap-1 text-leaf"><Check size={12} /> 📖</span> : <span className="text-ink-soft">{s.state === "done" ? "✓" : s.start}</span>}</div>
              </div>
            );
            const ref = s.id === focusId ? focusSlot : undefined;
            return noteId ? <Link key={s.id} to={`/portal/notes/${noteId}`}><div ref={ref}>{inner}</div></Link> : <div key={s.id} ref={ref}>{inner}</div>;
          })}
        </div>
      )}

      {parent && me?.child && !me.child.consent && (
        <Card className="mt-4 flex items-center justify-between gap-3 p-4">
          <span className="text-sm font-semibold" lang={lang}>🎤 {ui("consent", lang)}</span>
          <button onClick={() => void post("/api/parents/consent", { granted: true }).then(() => refresh())} className="rounded-full bg-leaf px-4 py-2 text-sm font-bold text-white">OK</button>
        </Card>
      )}
      <p className="mt-6 text-center text-xs text-ink-soft" lang={lang}>{ui("hold_any_button", lang)}</p>
      {firstRun && me && <LanguagePicker value={me.lang} onPick={async (code) => { await patch("/api/me", { lang: code }); markChosen(); await refresh(); }} onClose={markChosen} />}
    </Shell>
  );
}

function clockDay() {
  return new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "short" });
}

function BigCard({ to, emoji, label, lang, badge, tone }: { to: string; emoji: string; label: string; lang: string; badge?: string; tone: string }) {
  return (
    <Link to={to} className={cx("relative flex min-h-28 flex-col items-center justify-center gap-1 rounded-3xl p-3 text-center shadow-sm ring-1 ring-line transition active:scale-[0.97]", tone)}>
      <span className="text-4xl leading-none">{emoji}</span>
      <span className="text-[15px] font-extrabold leading-tight" lang={lang}>{label}</span>
      {badge && <span className="absolute right-2 top-2 grid min-w-6 place-items-center rounded-full bg-coral px-1.5 text-xs font-extrabold text-white">{badge}</span>}
    </Link>
  );
}

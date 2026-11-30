import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Heart, Mic, Question, Sparkle } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Card, cx, Empty, SectionTitle, Spinner } from "../../components/ui";
import { get, post } from "../../lib/api";
import { pick, timeAgo, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { Delivery, ML, PortalHomework, PortalNote } from "../../lib/types";
import { HomeworkRow, NoteRow, Ring, SubjectChip, fmtDate } from "./bits";

const Loading = () => <div className="grid place-items-center py-20"><Spinner /></div>;

// ---- Notes, by subject ---------------------------------------------------------------------------
export function PortalNotes() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [data, setData] = useState<{ notes: PortalNote[]; subjects: { subject: string; subject_name: ML; color: string; count: number }[] } | null>(null);
  const [subject, setSubject] = useState<string | null>(null);
  useEffect(() => void get<typeof data>("/api/portal/notes").then(setData), []);
  const list = useMemo(() => (data?.notes ?? []).filter((n) => !subject || n.subject === subject), [data, subject]);
  return (
    <Shell>
      <PageTitle title={ui("notes", lang)} sub="Every class, written for you in your language and English, the moment the period ends." />
      {!data ? <Loading /> : (
        <>
          <div className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
            <button onClick={() => setSubject(null)} className={cx("shrink-0 rounded-full px-3 py-1.5 text-sm font-semibold ring-1", !subject ? "bg-ink text-white ring-ink" : "bg-white ring-line")}>All · {data.notes.length}</button>
            {data.subjects.map((s) => (
              <button key={s.subject} onClick={() => setSubject(s.subject)} className={cx("shrink-0 rounded-full px-3 py-1.5 text-sm font-semibold ring-1", subject === s.subject ? "text-white" : "bg-white ring-line")}
                style={subject === s.subject ? { background: s.color, borderColor: s.color } : undefined}>
                <span lang={lang}>{pick(s.subject_name, lang)}</span> · {s.count}
              </button>
            ))}
          </div>
          {list.length === 0 ? <Empty>No notes yet.</Empty> : <div className="space-y-2">{list.map((n) => <NoteRow key={n.note_id} n={n} lang={lang} />)}</div>}
        </>
      )}
    </Shell>
  );
}

// ---- Homework -----------------------------------------------------------------------------------------
export function PortalHomework() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [rows, setRows] = useState<PortalHomework[] | null>(null);
  const [tab, setTab] = useState<"todo" | "done">("todo");
  const load = useCallback(() => get<PortalHomework[]>("/api/portal/homework").then(setRows), []);
  useEffect(() => void load(), [load]);
  async function toggle(h: PortalHomework) {
    await post(`/api/portal/homework/${h.id}/done`, { done: h.state !== "done" });
    void load();
  }
  const todo = rows?.filter((r) => r.state !== "done") ?? [];
  const done = rows?.filter((r) => r.state === "done") ?? [];
  return (
    <Shell>
      <PageTitle title={ui("homework", lang)} sub={me?.role === "parent" ? "What your child has to do, and what's done." : "Tick it off when it's done."} />
      {!rows ? <Loading /> : (
        <>
          <div className="mb-3 flex rounded-full bg-paper-2 p-1 text-sm font-semibold">
            <button onClick={() => setTab("todo")} className={cx("flex-1 rounded-full py-2", tab === "todo" ? "bg-white shadow-sm" : "text-ink-soft")}>To do · {todo.length}</button>
            <button onClick={() => setTab("done")} className={cx("flex-1 rounded-full py-2", tab === "done" ? "bg-white shadow-sm" : "text-ink-soft")}>Done · {done.length}</button>
          </div>
          <div className="space-y-2">
            {(tab === "todo" ? todo : done).map((h) => <HomeworkRow key={h.id} h={h} lang={lang} onToggle={me?.role === "student" ? toggle : undefined} />)}
            {(tab === "todo" ? todo : done).length === 0 && <Empty>{tab === "todo" ? "Nothing pending. 🎉" : "Nothing marked done yet."}</Empty>}
          </div>
        </>
      )}
    </Shell>
  );
}

// ---- Grades -------------------------------------------------------------------------------------------------
type Grades = {
  subjects: { subject: string; subject_name: ML; color: string; avg_pct: number | null; trend: number[]; grade: string | null }[];
  tests: { id: string; subject: string; title: string; kind: string; date: string; max_marks: number; marks: number | null; pct: number | null; class_avg_pct: number | null }[];
  quizzes: { quiz_id: string; title: ML; kind: string; score: number; total: number; date: string }[];
  overall_pct: number | null;
  overall_grade: string | null;
};

export function PortalGrades() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [g, setG] = useState<Grades | null>(null);
  useEffect(() => void get<Grades>("/api/portal/grades").then(setG), []);
  const subj = useMemo(() => Object.fromEntries((g?.subjects ?? []).map((s) => [s.subject, s])), [g]);
  return (
    <Shell>
      <PageTitle title="Grades" sub="Marks from unit tests and exams, plus every quiz." />
      {!g ? <Loading /> : (
        <>
          <Card className="flex items-center gap-5 p-5">
            <div className="relative grid place-items-center"><Ring pct={g.overall_pct} size={104} color="var(--color-ink-2)" /><span className="absolute text-2xl font-extrabold">{g.overall_grade ?? "–"}</span></div>
            <div><div className="text-3xl font-extrabold">{g.overall_pct ?? "–"}%</div><div className="text-sm text-ink-soft">overall average across subjects</div></div>
          </Card>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {g.subjects.map((s) => (
              <Card key={s.subject} className="p-4">
                <div className="flex items-center justify-between"><SubjectChip name={s.subject_name} color={s.color} lang={lang} /><span className="text-lg font-extrabold">{s.grade}</span></div>
                <div className="mt-2 text-2xl font-extrabold">{s.avg_pct}%</div>
                <div className="mt-2 flex h-10 items-end gap-1">
                  {s.trend.map((v, i) => <div key={i} className="flex-1 rounded-t" style={{ height: `${Math.max(8, v)}%`, background: s.color, opacity: 0.4 + 0.2 * i }} />)}
                </div>
              </Card>
            ))}
          </div>
          <SectionTitle>Tests & exams</SectionTitle>
          <Card className="divide-y divide-line">
            {g.tests.map((t) => (
              <div key={t.id} className="flex items-center gap-3 p-3">
                {subj[t.subject] && <SubjectChip name={subj[t.subject].subject_name} color={subj[t.subject].color} lang={lang} />}
                <div className="min-w-0 flex-1"><div className="truncate text-sm font-bold">{t.title}</div><div className="text-[11px] text-ink-soft">{fmtDate(t.date)} · class avg {t.class_avg_pct}%</div></div>
                <div className="text-right"><div className="font-extrabold">{t.marks ?? "–"}<span className="text-xs font-semibold text-ink-soft">/{t.max_marks}</span></div>
                  <div className={cx("text-[11px] font-bold", (t.pct ?? 0) >= (t.class_avg_pct ?? 0) ? "text-leaf" : "text-coral")}>{t.pct}%</div></div>
              </div>
            ))}
          </Card>
          {g.quizzes.length > 0 && (
            <>
              <SectionTitle>Quizzes</SectionTitle>
              <Card className="divide-y divide-line">
                {g.quizzes.map((q) => (
                  <div key={q.quiz_id} className="flex items-center gap-3 p-3"><Sparkle size={16} className="text-marigold" /><div className="flex-1 text-sm font-semibold" lang={lang}>{pick(q.title, lang)}</div><div className="font-extrabold">{q.score}/{q.total}</div></div>
                ))}
              </Card>
            </>
          )}
        </>
      )}
    </Shell>
  );
}

// ---- Attendance ----------------------------------------------------------------------------------------------
type Att = { pct: number | null; present: number; total: number; days_absent: number;
  by_subject: { subject: string; subject_name: ML; color: string; pct: number | null; present: number; total: number }[];
  days: { date: string; present: number; total: number; status: "present" | "absent" | "partial" }[] };

export function PortalAttendance() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [a, setA] = useState<Att | null>(null);
  useEffect(() => void get<Att>("/api/portal/attendance").then(setA), []);
  return (
    <Shell>
      <PageTitle title="Attendance" sub="Taken every period, by voice, in class. Last 30 days." />
      {!a ? <Loading /> : (
        <>
          <Card className="flex items-center gap-5 p-5">
            <div className="relative grid place-items-center"><Ring pct={a.pct} size={104} color={(a.pct ?? 100) < 85 ? "var(--color-coral)" : "var(--color-leaf)"} /><span className="absolute text-xl font-extrabold">{a.pct ?? "–"}%</span></div>
            <div><div className="text-lg font-extrabold">{a.present} of {a.total} periods</div><div className="text-sm text-ink-soft">{a.days_absent} full day{a.days_absent === 1 ? "" : "s"} absent</div>
              {a.days_absent > 0 && <div className="mt-1 text-xs text-ink-soft">Missed days are never lost: the notes and a voice summary arrive anyway.</div>}</div>
          </Card>
          <SectionTitle>By subject</SectionTitle>
          <Card className="space-y-3 p-4">
            {a.by_subject.map((s) => (
              <div key={s.subject}>
                <div className="flex justify-between text-sm"><span className="font-semibold" lang={lang}>{pick(s.subject_name, lang)}</span><span className="text-ink-soft">{s.present}/{s.total} · {s.pct}%</span></div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-paper-2"><div className="h-full rounded-full" style={{ width: `${s.pct ?? 0}%`, background: s.color }} /></div>
              </div>
            ))}
          </Card>
          <SectionTitle>Day by day</SectionTitle>
          <div className="grid grid-cols-4 gap-2 sm:grid-cols-6">
            {a.days.map((d) => (
              <div key={d.date} className={cx("rounded-xl p-2 text-center text-xs font-bold", d.status === "present" ? "bg-leaf-soft text-leaf" : d.status === "absent" ? "bg-coral-soft text-coral" : "bg-marigold-soft text-[#9a5b00]")}>
                <div>{fmtDate(d.date)}</div><div className="text-[10px] font-semibold opacity-80">{d.status === "partial" ? `${d.present}/${d.total}` : d.status}</div>
              </div>
            ))}
          </div>
        </>
      )}
    </Shell>
  );
}

// ---- Timetable ---------------------------------------------------------------------------------------------------
type Week = { days: string[]; grid: { period: number; subject: string; subject_name: ML; color: string; start: string; end: string; teacher: string | null }[][]; today: number };

export function PortalTimetable() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [w, setW] = useState<Week | null>(null);
  const [day, setDay] = useState<number | null>(null);
  useEffect(() => void get<Week>("/api/portal/timetable").then((x) => { setW(x); setDay(Math.min(5, x.today)); }), []);
  return (
    <Shell wide>
      <PageTitle title="Timetable" sub={`Class ${me?.section?.name}`} />
      {!w || day === null ? <Loading /> : (
        <>
          <div className="mb-3 flex gap-1 rounded-full bg-paper-2 p-1 text-sm font-semibold md:hidden">
            {w.days.map((d, i) => <button key={d} onClick={() => setDay(i)} className={cx("flex-1 rounded-full py-1.5", i === day ? "bg-white shadow-sm" : "text-ink-soft")}>{d}</button>)}
          </div>
          <div className="space-y-2 md:hidden">
            {w.grid[day].map((c) => (
              <Card key={c.period} className="flex items-center gap-3 p-3">
                <div className="w-14 text-center"><div className="text-[11px] font-bold text-ink-soft">P{c.period}</div><div className="text-sm font-extrabold">{c.start}</div></div>
                <span className="h-10 w-1.5 rounded-full" style={{ background: c.color }} />
                <div><div className="font-bold" lang={lang}>{pick(c.subject_name, lang)}</div><div className="text-xs text-ink-soft">{c.teacher}</div></div>
              </Card>
            ))}
          </div>
          <Card className="hidden overflow-x-auto p-3 md:block">
            <table className="w-full border-separate border-spacing-1 text-xs">
              <thead><tr><th className="w-16" />{w.grid[0].map((c) => <th key={c.period} className="font-semibold text-ink-soft">P{c.period}<div className="font-normal">{c.start}</div></th>)}</tr></thead>
              <tbody>
                {w.grid.map((row, i) => (
                  <tr key={i}>
                    <td className={cx("font-extrabold", i === w.today && "text-ink-2")}>{w.days[i]}</td>
                    {row.map((c) => (
                      <td key={c.period} className={cx("rounded-lg p-2 text-center font-bold", i === w.today && "ring-2 ring-marigold")} style={{ background: `${c.color}1F`, color: c.color }}>
                        <span lang={lang}>{pick(c.subject_name, lang)}</span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </Shell>
  );
}

// ---- Practice hub (students) ------------------------------------------------------------------------------------
export function PortalPractice() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  // One main practice: tell what you learnt (a parent can listen and gets a voice note); then ask, or explain one idea.
  const items = [
    { to: "/portal/teach-amma", icon: <Heart size={30} />, title: ui("tell_what_you_learnt", lang), sub: "🎤 → ✓ ✗ · Amma/Appa can listen too", tone: "bg-ink text-white sm:col-span-3" },
    { to: "/portal/ask", icon: <Question size={26} />, title: ui("ask", lang), sub: "“What should I study today?”", tone: "bg-marigold text-ink" },
    { to: "/portal/explain", icon: <Mic size={26} />, title: ui("explain_it_back", lang), sub: "Explain one idea; get checked on meaning", tone: "bg-white text-ink ring-1 ring-line" },
  ];
  return (
    <Shell>
      <PageTitle title={<span lang={lang}>{ui("practice", lang)}</span>} sub="Learn by talking. Anything missed lands in the notes as a Revise box." />
      <div className="grid gap-3 sm:grid-cols-3">
        {items.map((i) => (
          <Link key={i.to} to={i.to} className={cx("flex min-h-40 flex-col justify-between rounded-3xl p-5 shadow-sm transition active:scale-[0.98]", i.tone)}>
            {i.icon}
            <div><div className="text-lg font-extrabold" lang={lang}>{i.title}</div><div className="text-sm opacity-80">{i.sub}</div></div>
          </Link>
        ))}
      </div>
    </Shell>
  );
}

// ---- Notices ---------------------------------------------------------------------------------------------------------
export function PortalNotices() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [rows, setRows] = useState<Delivery[] | null>(null);
  useEffect(() => void get<Delivery[]>("/api/portal/notices").then(setRows), []);
  return (
    <Shell>
      <PageTitle title="Notices" sub="School announcements and homework notices." />
      {!rows ? <Loading /> : rows.length === 0 ? <Empty>No notices yet.</Empty> : (
        <div className="space-y-2">
          {rows.map((d) => (
            <Card key={d.id} className="p-4">
              <div className="text-xs font-bold uppercase tracking-wider text-ink-soft">{d.kind === "circular" ? "Circular" : "Homework"} · {timeAgo(d.created_at)}</div>
              <div className="mt-1 font-extrabold" lang={d.lang}>{pick(d.title, d.lang || lang)}</div>
              <p className="mt-1 text-[15px]" lang={d.lang}>{d.text}</p>
            </Card>
          ))}
        </div>
      )}
    </Shell>
  );
}

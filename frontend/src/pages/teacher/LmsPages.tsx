import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Check, ChevronRight, Plus, X } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Badge, Button, Card, cx, Empty, ErrorNote, SectionTitle, Spinner } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { get, post, postForm, put } from "../../lib/api";
import { pick, teacherClassLang, timeAgo } from "../../lib/i18n";
import type { Lecture, ML } from "../../lib/types";
import { fmtDate, SubjectChip } from "../portal/bits";
import { StatusBadge } from "./TeacherHome";

type Klass = { section_id: string; section: string; subject: string; subject_name: ML; color: string; students: number };
const Loading = () => <div className="grid place-items-center py-16"><Spinner /></div>;
// A principal (or a teacher with no timetable yet) has no classes: say so instead of waiting for one forever.
const NoClasses = () => <Empty>No classes are assigned to you. Class pages appear once you teach a period.</Empty>;

function useClasses() {
  const [classes, setClasses] = useState<Klass[] | null>(null);
  useEffect(() => void get<Klass[]>("/api/teacher/classes").then(setClasses), []);
  return classes;
}

function ClassPicker({ classes, value, onChange, bySection }: { classes: Klass[]; value: number; onChange: (i: number) => void; bySection?: boolean }) {
  const items = bySection ? classes.filter((c, i) => classes.findIndex((x) => x.section_id === c.section_id) === i) : classes;
  return (
    <div className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1">
      {items.map((c) => {
        const i = classes.indexOf(c);
        return (
          <button key={`${c.section_id}${c.subject}`} onClick={() => onChange(i)}
            className={cx("shrink-0 rounded-full px-3 py-1.5 text-sm font-semibold ring-1", i === value ? "bg-ink text-white ring-ink" : "bg-white ring-line")}>
            Class {c.section}{bySection ? "" : ` · ${pick(c.subject_name, "en")}`}
          </button>
        );
      })}
    </div>
  );
}

// ---- Notes library --------------------------------------------------------------------------------
export function NotesLibrary() {
  const [lectures, setLectures] = useState<Lecture[] | null>(null);
  useEffect(() => void get<Lecture[]>("/api/teacher/lectures").then(setLectures), []);
  return (
    <Shell wide>
      <PageTitle title="Notes" sub="Every class you recorded, with its notes." />
      {!lectures ? <Loading /> : lectures.length === 0 ? <Empty>Press ON in a period and the notes appear here.</Empty> : (
        <div className="space-y-2">
          {lectures.map((l) => (
            <Link key={l.id} to={l.status === "recording" ? `/teacher/live/${l.id}` : `/teacher/lecture/${l.id}`}>
              <Card className="flex items-center gap-3 p-3 hover:shadow-md">
                <div className="w-20 shrink-0 text-xs font-bold text-ink-soft">{fmtDate(l.date ?? l.started_at.slice(0, 10))}</div>
                <div className="min-w-0 flex-1">
                  <div className="truncate font-bold">{l.chapter ? pick(l.chapter.title, "en") : l.subject}</div>
                  <div className="truncate text-xs text-ink-soft" lang={teacherClassLang()}>Class {l.section?.name} · {l.chapter ? pick(l.chapter.title, teacherClassLang()) : ""}</div>
                </div>
                <StatusBadge status={l.status} />
                <ChevronRight className="text-ink-soft" />
              </Card>
            </Link>
          ))}
        </div>
      )}
    </Shell>
  );
}

// ---- Homework -------------------------------------------------------------------------------------------
type Hw = { id: string; subject: string; subject_name: ML; color: string; text: ML; due_date: string | null; source: string; done: number; total: number; created_at: string };

export function TeacherHomework() {
  const classes = useClasses();
  const [idx, setIdx] = useState(0);
  const [rows, setRows] = useState<Hw[] | null>(null);
  const [text, setText] = useState("");
  const [due, setDue] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const c = classes?.[idx];
  const load = useCallback(() => c && get<Hw[]>(`/api/teacher/homework?section_id=${c.section_id}`).then(setRows), [c]);
  useEffect(() => void load(), [load]);

  async function create() {
    if (!c || !text.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await post("/api/teacher/homework", { section_id: c.section_id, subject: c.subject, text, due_date: due || null });
      setText("");
      setDue("");
      void load();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function byVoice(wav: Blob | null, fixture?: string, typed?: string) {
    if (!c) return;
    setBusy(true);
    setErr(null);
    try {
      await postForm("/api/homework/voice", { section_id: c.section_id, audio: wav, text: typed }, { mockFixture: fixture });
      void load();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell wide>
      <PageTitle title="Homework" sub="Set it by voice or by typing. Students see it in their portal; parents get a voice note." />
      {!classes ? <Loading /> : classes.length === 0 ? <NoClasses /> : (
        <>
          <ClassPicker classes={classes} value={idx} onChange={setIdx} />
          <div className="grid gap-4 lg:grid-cols-[1fr_1.4fr]">
            <Card className="p-4">
              <h2 className="font-extrabold">New homework · {c && pick(c.subject_name, "en")} · {c?.section}</h2>
              <div className="mt-3"><VoiceButton size="md" maxMs={30000} lang="en" busy={busy} onAudio={(w, f) => byVoice(w, f)} onText={(t) => byVoice(null, undefined, t)} fixture="homework"
                label="Hold and say the homework" hint={'"Exercise 6.2, questions 1 to 5, due Friday"'} /></div>
              <div className="my-3 text-center text-xs font-bold text-ink-soft">or type it</div>
              <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} placeholder="Exercise 6.2, questions 1 to 5"
                className="w-full rounded-xl border border-line bg-paper p-3 text-[15px] focus:border-ink-2 focus:outline-none" />
              <div className="mt-2 flex items-center gap-2">
                <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="h-10 flex-1 rounded-xl border border-line bg-paper px-3 text-sm" />
                <Button onClick={create} busy={busy} disabled={!text.trim()}><Plus size={16} /> Send</Button>
              </div>
              {err && <div className="mt-2"><ErrorNote>{err}</ErrorNote></div>}
            </Card>
            <div>
              <SectionTitle>Class {c?.section} · all subjects</SectionTitle>
              {!rows ? <Loading /> : rows.length === 0 ? <Empty>No homework yet.</Empty> : (
                <div className="space-y-2">
                  {rows.map((h) => (
                    <Card key={h.id} className="p-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <SubjectChip name={h.subject_name} color={h.color} lang="en" />
                        {h.due_date && <span className="text-[11px] font-bold text-ink-soft">Due {fmtDate(h.due_date)}</span>}
                        <Badge tone="muted">{h.source === "notes" ? "from class" : h.source}</Badge>
                      </div>
                      <p className="mt-1 text-[15px]">{pick(h.text, "en")}</p>
                      <div className="mt-2 flex items-center gap-2">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-paper-2"><div className="h-full rounded-full bg-leaf" style={{ width: `${(100 * h.done) / Math.max(1, h.total)}%` }} /></div>
                        <span className="text-xs font-bold text-ink-soft">{h.done}/{h.total} done</span>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </Shell>
  );
}

// ---- Gradebook --------------------------------------------------------------------------------------------------
type Book = { assessments: { id: string; title: string; kind: string; max_marks: number; date: string; avg: number }[];
  students: { id: string; roll_no: number | null; first_name: string; last_name: string; marks: Record<string, number | null> }[] };

export function Gradebook() {
  const classes = useClasses();
  const [idx, setIdx] = useState(0);
  const [book, setBook] = useState<Book | null>(null);
  const [edits, setEdits] = useState<Record<string, Record<string, string>>>({});
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [max, setMax] = useState("25");
  const [saving, setSaving] = useState(false);
  const c = classes?.[idx];
  const load = useCallback(() => c && get<Book>(`/api/teacher/gradebook?section_id=${c.section_id}&subject=${c.subject}`).then((b) => { setBook(b); setEdits({}); }), [c]);
  useEffect(() => void load(), [load]);
  const dirty = useMemo(() => Object.values(edits).some((m) => Object.keys(m).length), [edits]);

  async function save() {
    setSaving(true);
    for (const [aid, m] of Object.entries(edits)) {
      const marks = Object.fromEntries(Object.entries(m).map(([sid, v]) => [sid, v === "" ? null : Number(v)]));
      await put(`/api/teacher/assessments/${aid}/marks`, { marks });
    }
    setSaving(false);
    void load();
  }
  async function addTest() {
    if (!c || !title.trim()) return;
    await post("/api/teacher/assessments", { section_id: c.section_id, subject: c.subject, title, max_marks: Number(max) || 25 });
    setTitle("");
    setAdding(false);
    void load();
  }

  return (
    <Shell wide>
      <PageTitle title="Gradebook" sub="Enter marks once; students and parents see them in their portal."
        right={classes && classes.length > 0 ? <div className="flex gap-2">{dirty && <Button onClick={save} busy={saving}><Check size={16} /> Save marks</Button>}<Button variant="secondary" onClick={() => setAdding(true)}><Plus size={16} /> New test</Button></div> : undefined} />
      {!classes ? <Loading /> : classes.length === 0 ? <NoClasses /> : (
        <>
          <ClassPicker classes={classes} value={idx} onChange={setIdx} />
          {adding && (
            <Card className="mb-3 flex flex-wrap items-center gap-2 p-3">
              <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Unit Test 3" className="h-10 flex-1 rounded-xl border border-line bg-paper px-3 text-sm" />
              <input value={max} onChange={(e) => setMax(e.target.value)} className="h-10 w-20 rounded-xl border border-line bg-paper px-3 text-sm" aria-label="Max marks" />
              <Button onClick={addTest}>Add</Button><Button variant="ghost" onClick={() => setAdding(false)}><X size={16} /></Button>
            </Card>
          )}
          {!book ? <Loading /> : (
            <Card className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-sm">
                <thead className="bg-paper-2 text-xs text-ink-soft">
                  <tr><th className="px-3 py-2 text-left">Roll</th><th className="px-3 py-2 text-left">Student</th>
                    {book.assessments.map((a) => <th key={a.id} className="px-2 py-2 text-center">{a.title}<div className="font-normal">/{a.max_marks} · avg {a.avg}</div></th>)}</tr>
                </thead>
                <tbody>
                  {book.students.map((s) => (
                    <tr key={s.id} className="border-t border-line">
                      <td className="px-3 py-1.5 text-ink-soft">{s.roll_no}</td>
                      <td className="whitespace-nowrap px-3 py-1.5 font-semibold">{s.first_name} {s.last_name[0]}.</td>
                      {book.assessments.map((a) => {
                        const v = edits[a.id]?.[s.id] ?? (s.marks[a.id] ?? "").toString();
                        const pct = v === "" ? null : Number(v) / a.max_marks;
                        return (
                          <td key={a.id} className="px-2 py-1 text-center">
                            <input value={v} inputMode="decimal" onChange={(e) => setEdits((ed) => ({ ...ed, [a.id]: { ...(ed[a.id] ?? {}), [s.id]: e.target.value.replace(/[^\d.]/g, "") } }))}
                              className={cx("h-8 w-16 rounded-lg border text-center text-sm font-bold focus:border-ink-2 focus:outline-none", pct === null ? "border-line" : pct < 0.4 ? "border-coral bg-coral-soft" : "border-line bg-white", edits[a.id]?.[s.id] !== undefined && "ring-2 ring-marigold")} />
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </>
      )}
    </Shell>
  );
}

// ---- Students -----------------------------------------------------------------------------------------------------
type Roster = { section: { id: string; name: string }; students: { id: string; roll_no: number | null; first_name: string; last_name: string; attendance_pct: number | null; avg_pct: number | null; homework_done: number; homework_total: number; absent_today: boolean }[] };
type Profile = { student: { first_name: string; last_name: string; roll_no: number | null }; parent: { first_name: string; relation: string | null; lang: string; phone: string | null } | null;
  attendance: { pct: number | null; days_absent: number }; grades: { overall_pct: number | null; overall_grade: string | null; subjects: { subject: string; subject_name: ML; color: string; avg_pct: number | null; grade: string | null }[] };
  homework: { state: string }[] };

export function TeacherStudents() {
  const classes = useClasses();
  const [idx, setIdx] = useState(0);
  const [roster, setRoster] = useState<Roster | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const c = classes?.[idx];
  useEffect(() => {
    if (c) get<Roster>(`/api/teacher/students?section_id=${c.section_id}`).then(setRoster);
  }, [c]);
  return (
    <Shell wide>
      <PageTitle title="Students" sub="Attendance, marks and homework for each child, in one place." />
      {!classes ? <Loading /> : classes.length === 0 ? <NoClasses /> : (
        <>
          <ClassPicker classes={classes} value={idx} onChange={setIdx} bySection />
          {!roster ? <Loading /> : (
            <Card className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-sm">
                <thead className="bg-paper-2 text-xs text-ink-soft"><tr><th className="px-3 py-2 text-left">Roll</th><th className="px-3 py-2 text-left">Student</th><th className="px-3 py-2">Attendance</th><th className="px-3 py-2">Average</th><th className="px-3 py-2">Homework</th></tr></thead>
                <tbody>
                  {roster.students.map((s) => (
                    <tr key={s.id} className="cursor-pointer border-t border-line hover:bg-paper" onClick={async () => setProfile(await get<Profile>(`/api/teacher/students/${s.id}`))}>
                      <td className="px-3 py-2 text-ink-soft">{s.roll_no}</td>
                      <td className="px-3 py-2 font-semibold">{s.first_name} {s.last_name} {s.absent_today && <Badge tone="coral">absent today</Badge>}</td>
                      <td className={cx("px-3 py-2 text-center font-bold", (s.attendance_pct ?? 100) < 85 ? "text-coral" : "")}>{s.attendance_pct ?? "–"}%</td>
                      <td className={cx("px-3 py-2 text-center font-bold", (s.avg_pct ?? 100) < 50 ? "text-coral" : "")}>{s.avg_pct ?? "–"}%</td>
                      <td className="px-3 py-2 text-center text-ink-soft">{s.homework_done}/{s.homework_total}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </>
      )}
      {profile && (
        <div className="fixed inset-0 z-40 flex items-end justify-center bg-ink/40 sm:items-center sm:p-4" onClick={() => setProfile(null)}>
          <div className="max-h-[85vh] w-full max-w-lg animate-rise overflow-y-auto rounded-t-3xl bg-white p-5 sm:rounded-3xl" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between">
              <div><div className="text-xl font-extrabold">{profile.student.first_name} {profile.student.last_name}</div>
                <div className="text-sm text-ink-soft">Roll {profile.student.roll_no}{profile.parent ? ` · ${profile.parent.relation} ${profile.parent.first_name} (${profile.parent.lang}) · ${profile.parent.phone}` : ""}</div></div>
              <button onClick={() => setProfile(null)} className="rounded-full p-1 hover:bg-ink/5"><X /></button>
            </div>
            <div className="mt-4 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-xl bg-paper-2 p-3"><div className="text-2xl font-extrabold">{profile.attendance.pct}%</div><div className="text-[11px] text-ink-soft">attendance</div></div>
              <div className="rounded-xl bg-paper-2 p-3"><div className="text-2xl font-extrabold">{profile.grades.overall_grade}</div><div className="text-[11px] text-ink-soft">{profile.grades.overall_pct}% avg</div></div>
              <div className="rounded-xl bg-paper-2 p-3"><div className="text-2xl font-extrabold">{profile.homework.filter((h) => h.state !== "done").length}</div><div className="text-[11px] text-ink-soft">homework pending</div></div>
            </div>
            <SectionTitle>Subjects</SectionTitle>
            <div className="space-y-2">
              {profile.grades.subjects.map((s) => (
                <div key={s.subject} className="flex items-center gap-2"><SubjectChip name={s.subject_name} color={s.color} lang="en" /><div className="h-2 flex-1 overflow-hidden rounded-full bg-paper-2"><div className="h-full rounded-full" style={{ width: `${s.avg_pct ?? 0}%`, background: s.color }} /></div><span className="w-16 text-right text-xs font-bold">{s.avg_pct}% {s.grade}</span></div>
              ))}
            </div>
            <p className="mt-4 text-xs text-ink-soft">Updated {timeAgo(new Date().toISOString())}</p>
          </div>
        </div>
      )}
    </Shell>
  );
}

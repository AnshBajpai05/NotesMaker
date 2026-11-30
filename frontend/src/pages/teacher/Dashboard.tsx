import { useCallback, useEffect, useState } from "react";
import { Sparkle, X } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Button, Card, cx, Empty, SectionTitle, Spinner } from "../../components/ui";
import { authQuery, get, post } from "../../lib/api";
import { mmss, pick, teacherClassLang } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Confusion, ML } from "../../lib/types";

type Stat = { concept_id: string; key: string; name: ML; hits: number; misses: number; unknown: number; total: number; mastery_pct: number | null; headline: ML | null };
type Dash = {
  section: { id: string; name: string };
  chapter: { id: string; title: ML } | null;
  concepts: Stat[];
  headlines: Stat[];
  matrix: { student: { id: string; first_name: string; last_name: string }; cells: Record<string, string | null>; misses: number }[];
  total_students: number;
};
type Drill = { concept: { id: string; name: ML; gap_phrase: ML; revise: ML }; missing: { id: string; first_name: string; last_name: string; source: string }[]; total: number };
type Recap = { title: ML; steps: ML[]; opening_question: ML };

const SHORT: Record<string, string> = { right_triangle: "Right △", hypotenuse_identification: "Hypotenuse", pythagoras_formula: "a²+b²=c²", finding_missing_side: "Missing side", pythagorean_triplets: "Triplets" };

export function DashboardView({ sectionId, embedded }: { sectionId: string; embedded?: boolean }) {
  const [dash, setDash] = useState<Dash | null>(null);
  const [drill, setDrill] = useState<Drill | null>(null);
  const [recap, setRecap] = useState<Recap | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => get<Dash>(`/api/dashboard/section/${sectionId}`).then(setDash), [sectionId]);
  useEffect(() => void load(), [load]);
  useSSE([`section:${sectionId}`], { quiz_attempt: () => void load() });

  if (!dash) return <div className="grid place-items-center py-16"><Spinner /></div>;
  return (
    <div>
      <div className="grid gap-3 sm:grid-cols-3">
        {dash.headlines.map((h, i) => (
          <Card key={h.concept_id} className={cx("cursor-pointer p-4 transition hover:shadow-md", i === 0 && "border-coral bg-coral-soft/50")}
            onClick={async () => setDrill(await get<Drill>(`/api/dashboard/section/${sectionId}/concept/${h.concept_id}`))}>
            <div className={cx("text-4xl font-extrabold", i === 0 ? "text-coral" : "text-ink")}>{h.misses}<span className="text-lg font-bold text-ink-soft">/{h.total}</span></div>
            <div className="mt-1 text-[15px] font-bold leading-snug">{pick(h.headline, "en")}</div>
            <div className="mt-1 text-[13px] text-ink-soft" lang={teacherClassLang()}>{pick(h.headline, teacherClassLang())}</div>
          </Card>
        ))}
      </div>

      <SectionTitle>Concept mastery</SectionTitle>
      <Card className="space-y-3 p-4">
        {dash.concepts.map((c) => (
          <button key={c.concept_id} className="block w-full text-left" onClick={async () => setDrill(await get<Drill>(`/api/dashboard/section/${sectionId}/concept/${c.concept_id}`))}>
            <div className="flex justify-between text-sm"><span className="font-semibold">{pick(c.name, "en")}</span><span className="text-ink-soft">{c.mastery_pct ?? "–"}%</span></div>
            <div className="mt-1 flex h-2.5 overflow-hidden rounded-full bg-paper-2">
              <div className="bg-leaf" style={{ width: `${(100 * c.hits) / c.total}%` }} />
              <div className="bg-coral" style={{ width: `${(100 * c.misses) / c.total}%` }} />
            </div>
          </button>
        ))}
        <div className="flex gap-4 text-[11px] font-semibold text-ink-soft"><span><i className="mr-1 inline-block size-2 rounded-full bg-leaf" />understood</span><span><i className="mr-1 inline-block size-2 rounded-full bg-coral" />missed</span><span><i className="mr-1 inline-block size-2 rounded-full bg-paper-2" />no evidence yet</span></div>
      </Card>

      <SectionTitle>Students × concepts</SectionTitle>
      <Card className="overflow-x-auto p-3">
        <table className="w-full min-w-[340px] border-separate border-spacing-[3px] text-xs">
          <thead>
            <tr>
              <th className="text-left font-semibold text-ink-soft">Student</th>
              {dash.concepts.map((c) => <th key={c.concept_id} className="px-1 font-semibold text-ink-soft">{SHORT[c.key] ?? pick(c.name, "en")}</th>)}
            </tr>
          </thead>
          <tbody>
            {dash.matrix.slice(0, embedded ? 12 : 40).map((r) => (
              <tr key={r.student.id}>
                <td className="whitespace-nowrap pr-2 font-semibold">{r.student.first_name}</td>
                {dash.concepts.map((c) => {
                  const v = r.cells[c.concept_id];
                  return <td key={c.concept_id} className={cx("h-6 rounded", v === "hit" ? "bg-leaf/80" : v === "miss" ? "bg-coral" : "bg-paper-2")} title={`${r.student.first_name}: ${v ?? "no evidence"}`} />;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {drill && (
        <div className="fixed inset-0 z-40 flex items-end justify-center bg-ink/40 p-0 sm:items-center sm:p-4" onClick={() => setDrill(null)}>
          <div className="max-h-[85vh] w-full max-w-lg animate-rise overflow-y-auto rounded-t-3xl bg-white p-5 sm:rounded-3xl" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between">
              <div>
                <div className="text-lg font-extrabold">{pick(drill.concept.name, "en")}</div>
                <div className="text-sm text-coral">{drill.missing.length} of {drill.total} {pick(drill.concept.gap_phrase, "en")}</div>
              </div>
              <button onClick={() => setDrill(null)} className="rounded-full p-1 hover:bg-ink/5"><X /></button>
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {drill.missing.map((s) => <span key={s.id} className="rounded-full bg-coral-soft px-2.5 py-1 text-xs font-bold text-coral">{s.first_name} {s.last_name[0]}.</span>)}
            </div>
            <div className="mt-4 rounded-xl bg-paper-2 p-3 text-sm"><b>Their notes already show:</b> {pick(drill.concept.revise, "en")}</div>
            <Button className="mt-4 w-full" busy={busy} onClick={async () => { setBusy(true); setRecap(await post<Recap>(`/api/dashboard/section/${sectionId}/recap`)); setBusy(false); }}>
              <Sparkle size={16} /> Make a 5-minute recap for tomorrow
            </Button>
            {recap && (
              <div className="mt-3 rounded-xl bg-sky p-3">
                <div className="font-bold">{pick(recap.title, "en")}</div>
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm">{recap.steps.map((s, i) => <li key={i}>{pick(s, "en")}</li>)}</ol>
                <div className="mt-2 text-sm"><b>Open with:</b> {pick(recap.opening_question, "en")}</div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

type HomeDoubts = { lecture_id: string; note_id: string | null; section: string; subject: string; title: ML | null; started_at: string;
  total: number; clusters: Confusion["clusters"]; recent: Confusion["recent"] }[];

/** Doubts students asked at home ("I didn't get this" on the notes), grouped by moment. No names. */
function HomeDoubtsView() {
  const [rows, setRows] = useState<HomeDoubts | null>(null);
  useEffect(() => void get<HomeDoubts>("/api/teacher/doubts").then(setRows).catch(() => setRows([])), []);
  async function play(lectureId: string, ms: number) {
    const m = await get<{ available: boolean; url?: string; start_s?: number }>(`/api/lectures/${lectureId}/moment?ms=${ms}`);
    if (m.available && m.url) void new Audio(`${m.url}?${authQuery()}#t=${Math.floor(m.start_s ?? 0)}`).play().catch(() => {});
  }
  if (!rows) return <div className="grid place-items-center py-8"><Spinner /></div>;
  if (rows.length === 0) return <Empty>No doubts yet. Students ask them at home by tapping "I didn't get this" on the notes.</Empty>;
  return (
    <div className="space-y-3">
      {rows.map((r) => (
        <Card key={r.lecture_id} className="p-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div className="font-extrabold">Class {r.section} · {r.title ? pick(r.title, "en") : r.subject}</div>
            <div className="text-xs text-ink-soft">{new Date(r.started_at).toLocaleDateString()} · {r.total} doubt{r.total === 1 ? "" : "s"}</div>
          </div>
          <div className="mt-3 space-y-2">
            {(r.clusters.length ? r.clusters : r.recent.map((d, i) => ({ id: String(i), start_ms: d.offset_ms, count: 1, label: { en: d.text } as ML, simpler_explanation: {} as ML }))).map((c) => (
              <div key={c.id} className="flex items-start gap-3 rounded-xl bg-paper p-3">
                <span className="grid size-10 shrink-0 place-items-center rounded-full bg-coral text-lg font-extrabold text-white">{c.count}</span>
                <div className="min-w-0 flex-1">
                  <div className="text-[15px] font-bold">{pick(c.label, "en")}</div>
                  {pick(c.simpler_explanation, "en") && <div className="mt-1 text-xs text-ink-soft">Answer they got: {pick(c.simpler_explanation, "en")}</div>}
                </div>
                <Button size="sm" variant="secondary" onClick={() => play(r.lecture_id, c.start_ms)}>▶ {mmss(c.start_ms)}</Button>
              </div>
            ))}
          </div>
        </Card>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const { me } = useMe();
  return (
    <Shell wide>
      <PageTitle title="Doubts & understanding" sub={`Class ${me?.section?.name ?? ""} · doubts asked at home, then concepts from quizzes and explain-backs. Not marks: concepts.`} />
      <SectionTitle>Doubts from home</SectionTitle>
      <HomeDoubtsView />
      {me?.section && <><SectionTitle>Understanding by concept</SectionTitle><DashboardView sectionId={me.section.id} /></>}
    </Shell>
  );
}

import { useCallback, useEffect, useState } from "react";
import { Sparkle, X } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Button, Card, cx, SectionTitle, Spinner } from "../../components/ui";
import { get, post } from "../../lib/api";
import { pick } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { ML } from "../../lib/types";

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
            <div className="mt-1 text-[13px] text-ink-soft" lang="ta">{pick(h.headline, "ta")}</div>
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

export default function Dashboard() {
  const { me } = useMe();
  return (
    <Shell wide>
      <PageTitle title="Understanding" sub={`Class ${me?.section?.name} · from explain-backs, quizzes, doubts and Teach Amma. Not marks: concepts.`} />
      {me?.section && <DashboardView sectionId={me.section.id} />}
    </Shell>
  );
}

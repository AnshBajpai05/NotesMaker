import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Alert, Send, Users } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Badge, Button, Card, cx, SectionTitle, Spinner } from "../../components/ui";
import { get } from "../../lib/api";
import { pick, timeAgo } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { ML } from "../../lib/types";
import { DashboardView } from "../teacher/Dashboard";

type Overview = {
  sections: { id: string; name: string; students: number; lectures: number; published: number; mastery: { key: string; name: ML; mastery_pct: number | null; misses: number }[]; last_taught: string | null }[];
  trends: { concept_id: string; name: ML; sections: string[]; section_count: number; doubts: number }[];
  at_risk: { id: string; first_name: string; last_name: string; section: string; absences_14d: number; concepts_missed: number }[];
  totals: { notes_published: number; deliveries: number; doubts: number; avg_catchup_s: number | null };
  coverage: { chapter_id: string; title: ML; sections_taught: string[] }[];
};

export default function PrincipalHome() {
  const { me } = useMe();
  const [ov, setOv] = useState<Overview | null>(null);
  const [section, setSection] = useState<string | null>(null);
  useEffect(() => {
    if (me?.school) get<Overview>(`/api/dashboard/school/${me.school.id}`).then((o) => { setOv(o); setSection(o.sections.find((s) => s.name === "8B")?.id ?? o.sections[0]?.id ?? null); });
  }, [me?.school]);

  if (!ov) return <Shell wide><div className="grid place-items-center py-20"><Spinner /></div></Shell>;
  return (
    <Shell wide>
      <PageTitle title={me?.school?.name ?? "School"} sub="Live view of teaching and learning, not just exam results" right={<Link to="/principal/circular"><Button><Send size={16} /> Voice circular</Button></Link>} />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="Classes turned into notes" value={ov.totals.notes_published} />
        <Stat label="Deliveries to students & parents" value={ov.totals.deliveries} />
        <Stat label="Private doubts asked" value={ov.totals.doubts} />
        <Stat label="Absent student gets notes in" value={ov.totals.avg_catchup_s !== null ? `${Math.round(ov.totals.avg_catchup_s)} s` : "–"} />
      </div>

      {ov.trends.length > 0 && (
        <>
          <SectionTitle>Confusion trends this week</SectionTitle>
          <div className="space-y-2">
            {ov.trends.map((t) => (
              <Card key={t.concept_id} className={cx("flex items-center gap-3 p-4", t.section_count >= 3 && "border-coral bg-coral-soft/40")}>
                <Users className={t.section_count >= 3 ? "text-coral" : "text-ink-soft"} />
                <div className="flex-1">
                  <div className="font-extrabold">{pick(t.name, "en")} confused {t.section_count} section{t.section_count > 1 ? "s" : ""} this week</div>
                  <div className="text-sm text-ink-soft">{t.sections.join(", ")} · {t.doubts} doubt{t.doubts === 1 ? "" : "s"}</div>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}

      <SectionTitle>Concept mastery by section</SectionTitle>
      <Card className="overflow-x-auto p-3">
        <table className="w-full min-w-[420px] border-separate border-spacing-1 text-sm">
          <thead><tr><th className="text-left text-xs text-ink-soft">Section</th>{ov.sections[0]?.mastery.map((m) => <th key={m.key} className="text-xs font-semibold text-ink-soft">{pick(m.name, "en").split(":")[0]}</th>)}</tr></thead>
          <tbody>
            {ov.sections.map((s) => (
              <tr key={s.id} className="cursor-pointer" onClick={() => setSection(s.id)}>
                <td className="font-bold">{s.name} <span className="text-xs font-normal text-ink-soft">· {s.students}</span></td>
                {s.mastery.map((m) => {
                  const p = m.mastery_pct ?? 0;
                  return <td key={m.key} className="rounded-lg py-1.5 text-center text-xs font-bold" style={{ background: m.mastery_pct === null ? "var(--color-paper-2)" : `color-mix(in srgb, var(--color-leaf) ${p}%, var(--color-coral))`, color: "white" }}>{m.mastery_pct ?? "–"}%</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <div>
          <SectionTitle>At risk of falling behind</SectionTitle>
          <Card className="divide-y divide-line">
            {ov.at_risk.length === 0 && <div className="p-4 text-sm text-ink-soft">Nobody flagged right now.</div>}
            {ov.at_risk.slice(0, 8).map((s) => (
              <div key={s.id} className="flex items-center gap-3 p-3">
                <Alert size={18} className="text-coral" />
                <div className="flex-1 text-sm"><b>{s.first_name} {s.last_name}</b> · {s.section}</div>
                {s.absences_14d >= 2 && <Badge tone="coral">{s.absences_14d} absences</Badge>}
                {s.concepts_missed >= 3 && <Badge tone="marigold">{s.concepts_missed} concepts</Badge>}
              </div>
            ))}
          </Card>
        </div>
        <div>
          <SectionTitle>Syllabus coverage (from published notes)</SectionTitle>
          <Card className="divide-y divide-line">
            {ov.coverage.map((c) => (
              <div key={c.chapter_id} className="p-3 text-sm">
                <div className="font-bold">{pick(c.title, "en")}</div>
                <div className="mt-1 flex gap-1">{ov.sections.map((s) => <Badge key={s.id} tone={c.sections_taught.includes(s.name) ? "leaf" : "muted"}>{s.name}</Badge>)}</div>
              </div>
            ))}
            {ov.sections.map((s) => s.last_taught && <div key={s.id} className="p-3 text-xs text-ink-soft">{s.name}: last class {timeAgo(s.last_taught)}</div>)}
          </Card>
        </div>
      </div>

      {section && (
        <>
          <SectionTitle>Section detail · {ov.sections.find((s) => s.id === section)?.name}</SectionTitle>
          <DashboardView sectionId={section} embedded />
        </>
      )}
    </Shell>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <Card className="p-4">
      <div className="text-3xl font-extrabold">{value}</div>
      <div className="text-xs font-semibold text-ink-soft">{label}</div>
    </Card>
  );
}

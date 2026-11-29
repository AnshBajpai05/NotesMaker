import { useEffect, useState } from "react";
import { PageTitle, Shell } from "../../components/Shell";
import { Button, Card, cx, ErrorNote } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { get, postForm } from "../../lib/api";
import { pick } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { Concept, GradeResult, ML } from "../../lib/types";
import { GradeCard } from "./GradeCard";

const PROMPT: ML = {
  en: "Explain this out loud in your own words, in any language. I'll check the meaning, not the exact words.",
  ta: "உன் சொந்த வார்த்தைகளில், எந்த மொழியிலும் சத்தமாக விளக்கு. சரியான வார்த்தைகள் அல்ல, அர்த்தத்தைச் சரிபார்க்கிறேன்.",
  hi: "इसे अपने शब्दों में, किसी भी भाषा में, बोलकर समझाओ। शब्द नहीं, मतलब जाँचा जाएगा।",
};

export default function ExplainBack() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [concepts, setConcepts] = useState<Concept[]>([]);
  const [concept, setConcept] = useState<Concept | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<GradeResult | null>(null);

  useEffect(() => {
    if (!me?.section) return;
    get<{ chapters: { id: string }[] }>(`/api/sections/${me.section.id}`).then(async (s) => {
      const cs = await get<Concept[]>(`/api/chapters/${s.chapters[0].id}/concepts`);
      setConcepts(cs);
      setConcept(cs.find((c) => c.key === "pythagoras_formula") ?? cs[0]);
    });
  }, [me?.section]);

  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    if (!concept) return;
    setBusy(true);
    setErr(null);
    try {
      setResult(await postForm<GradeResult>("/api/explain-back", { concept_id: concept.id, audio: wav, text }, { mockFixture: fixture }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell>
      <PageTitle title={pick({ en: "Explain it back", ta: "நீயே விளக்கு", hi: "खुद समझाओ" }, lang)} sub={lang !== "en" ? "Explain it back" : undefined} />
      {!result && (
        <>
          <div className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
            {concepts.map((c) => (
              <button key={c.id} onClick={() => setConcept(c)} className={cx("shrink-0 rounded-full px-3 py-1.5 text-sm font-semibold", concept?.id === c.id ? "bg-ink text-white" : "bg-white ring-1 ring-line")}>
                <span lang={lang}>{pick(c.name, lang)}</span>
              </button>
            ))}
          </div>
          {concept && (
            <Card className="p-5">
              <div className="text-xs font-bold uppercase tracking-widest text-ink-soft">Explain</div>
              <div className="text-xl font-extrabold" lang={lang}>{pick(concept.name, lang)}</div>
              <p className="mt-1 text-[15px] text-ink-soft" lang={lang}>{pick(PROMPT, lang)}</p>
              <div className="mt-6">
                <VoiceButton size="xl" maxMs={180000} lang={lang} busy={busy} onAudio={onAudio} fixture="kavya_explain" onText={(t) => onAudio(null, undefined, t)} />
              </div>
              {err && <ErrorNote>{err}</ErrorNote>}
            </Card>
          )}
        </>
      )}
      {result && (
        <>
          <GradeCard result={result} lang={lang} />
          <Button variant="secondary" className="mt-3 w-full" onClick={() => setResult(null)}>Try again</Button>
        </>
      )}
    </Shell>
  );
}

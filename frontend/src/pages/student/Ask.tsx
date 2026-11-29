import { useState } from "react";
import { Link } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { ProviderBadge } from "../../components/ProviderBadge";
import { PageTitle, Shell } from "../../components/Shell";
import { Card, cx, ErrorNote } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { postForm } from "../../lib/api";
import { mmss, pick, timeAgo } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { ML, TranscribeMeta } from "../../lib/types";

type AssistantRes = { question: string; answer: ML; steps: ML[]; audio_url: string | null; meta: TranscribeMeta | null; gaps: { name: ML }[] };
type SearchRes = { query: string; meta: TranscribeMeta | null; results: { note_id: string; date: string; title: ML; point_id: string; text: ML; source_start_ms: number | null }[] };

export default function Ask() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [mode, setMode] = useState<"ask" | "find">("ask");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [answer, setAnswer] = useState<AssistantRes | null>(null);
  const [found, setFound] = useState<SearchRes | null>(null);

  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      if (mode === "ask") setAnswer(await postForm<AssistantRes>("/api/assistant", { audio: wav, text }, { mockFixture: fixture }));
      else setFound(await postForm<SearchRes>("/api/search/voice", { audio: wav, text }, { mockFixture: fixture }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell>
      <PageTitle title="Ask by voice" sub="Answers come from your own class notes and your gaps." />
      <div className="mb-3 flex rounded-full bg-paper-2 p-1 text-sm font-semibold">
        {(["ask", "find"] as const).map((m) => (
          <button key={m} onClick={() => setMode(m)} className={cx("flex-1 rounded-full py-2", mode === m ? "bg-white shadow-sm" : "text-ink-soft")}>
            {m === "ask" ? "Ask a question" : "Find in my notes"}
          </button>
        ))}
      </div>
      <Card className="p-6">
        <VoiceButton size="xl" maxMs={mode === "ask" ? 30000 : 15000} lang={lang} busy={busy} onAudio={onAudio}
          fixture={mode === "ask" ? "assistant_study" : "search_hypotenuse"} onText={(t) => onAudio(null, undefined, t)}
          hint={mode === "ask" ? '"What should I study today?" · "Why is it a² + b² = c²?"' : '"What did ma\'am say about the hypotenuse?"'} />
        {err && <ErrorNote>{err}</ErrorNote>}
      </Card>

      {mode === "ask" && answer && (
        <Card className="mt-4 animate-rise p-4">
          <div className="flex flex-wrap items-center gap-2 text-sm text-ink-soft"><span className="italic">"{answer.question}"</span> <ProviderBadge meta={answer.meta} /></div>
          <div className="mt-3 rounded-xl bg-paper-2 p-3">
            <AudioPlayer url={answer.audio_url} text={pick(answer.answer, lang)} lang={lang} label="Listen" />
            <p className="mt-2 text-[16px] leading-relaxed" lang={lang}>{pick(answer.answer, lang)}</p>
          </div>
          {answer.steps.length > 0 && <ol className="mt-3 list-decimal space-y-1 pl-5 text-[15px]">{answer.steps.map((s, i) => <li key={i} lang={lang}>{pick(s, lang)}</li>)}</ol>}
        </Card>
      )}
      {mode === "find" && found && (
        <div className="mt-4 space-y-2">
          <div className="flex flex-wrap items-center gap-2 text-sm text-ink-soft"><span className="italic">"{found.query}"</span> <ProviderBadge meta={found.meta} /></div>
          {found.results.length === 0 && <p className="text-sm text-ink-soft">Nothing found in your notes yet.</p>}
          {found.results.map((r) => (
            <Link key={`${r.note_id}${r.point_id}`} to={`/portal/notes/${r.note_id}`}>
              <Card className="animate-rise p-4 hover:shadow-md">
                <div className="text-xs font-bold text-ink-soft">{pick(r.title, lang)} · {timeAgo(r.date)}{r.source_start_ms !== null ? ` · at ${mmss(r.source_start_ms)}` : ""}</div>
                <p className="mt-1 text-[15px]" lang={lang}>{pick(r.text, lang)}</p>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </Shell>
  );
}

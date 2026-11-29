import { useState } from "react";
import { AudioPlayer } from "../../components/AudioPlayer";
import { Check, Send } from "../../components/icons";
import { ProviderBadge } from "../../components/ProviderBadge";
import { PageTitle, Shell } from "../../components/Shell";
import { Badge, Button, Card, ErrorNote } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { post, postForm } from "../../lib/api";
import { LANG_LABEL } from "../../lib/i18n";
import type { TranscribeMeta } from "../../lib/types";

type CircularView = {
  id: string;
  status: string;
  transcript: string;
  previews: { lang: string; title: string; text: string; audio_url: string | null; parents: number }[];
  recipients: number;
  total_parents: number;
};

export default function CircularPage() {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [circ, setCirc] = useState<CircularView | null>(null);
  const [meta, setMeta] = useState<TranscribeMeta | null>(null);
  const [sending, setSending] = useState(false);

  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      const r = await postForm<{ circular: CircularView; meta: TranscribeMeta | null }>("/api/circulars/voice", { audio: wav, text }, { mockFixture: fixture });
      setCirc(r.circular);
      setMeta(r.meta);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function send() {
    if (!circ) return;
    setSending(true);
    setCirc(await post<CircularView>(`/api/circulars/${circ.id}/send`));
    setSending(false);
  }

  return (
    <Shell>
      <PageTitle title="Voice circular" sub="Speak once. Every parent hears it in their own language." />
      {!circ && (
        <Card className="p-6">
          <VoiceButton size="xl" maxMs={180000} lang="en" busy={busy} onAudio={onAudio} fixture="circular_ptm"
            label="Hold and say the announcement" onText={(t) => onAudio(null, undefined, t)} hint="e.g. the PTM date, time, place and what to bring" />
          {err && <ErrorNote>{err}</ErrorNote>}
        </Card>
      )}
      {circ && (
        <div className="animate-rise space-y-3">
          <Card className="p-4">
            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-soft"><span className="font-semibold">You said</span> <ProviderBadge meta={meta} /></div>
            <p className="mt-1 text-[15px] italic text-ink-soft">"{circ.transcript}"</p>
          </Card>
          {circ.previews.map((p) => (
            <Card key={p.lang} className="p-4">
              <div className="mb-2 flex items-center justify-between">
                <Badge tone="sky">{LANG_LABEL[p.lang] ?? p.lang}</Badge>
                <span className="text-xs font-semibold text-ink-soft">{p.parents} parent{p.parents === 1 ? "" : "s"}</span>
              </div>
              <div className="font-extrabold" lang={p.lang}>{p.title}</div>
              <p className="mt-1 text-[15px] leading-relaxed" lang={p.lang}>{p.text}</p>
              <AudioPlayer className="mt-3" url={p.audio_url} text={p.text} lang={p.lang} label="Preview voice note" />
            </Card>
          ))}
          {circ.status === "sent" ? (
            <Card className="flex animate-pop items-center gap-3 border-leaf bg-leaf-soft p-4 font-bold text-leaf">
              <Check /> Sent as a voice note to {circ.recipients} parents, each in their language.
            </Card>
          ) : (
            <Button size="lg" className="w-full" onClick={send} busy={sending}><Send size={18} /> Send to {circ.total_parents} parents</Button>
          )}
          <Button variant="secondary" className="w-full" onClick={() => setCirc(null)}>New circular</Button>
        </div>
      )}
    </Shell>
  );
}

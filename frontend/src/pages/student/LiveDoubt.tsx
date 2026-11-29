import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Check, ChevronLeft, Users } from "../../components/icons";
import { ProviderBadge } from "../../components/ProviderBadge";
import { Shell } from "../../components/Shell";
import { Card, ErrorNote } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { get, postForm, serverNow, syncClock } from "../../lib/api";
import { mmss, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Lecture, TranscribeMeta } from "../../lib/types";

type Mine = { id: string; offset_ms: number; text: string; meta?: TranscribeMeta | null };

export default function LiveDoubt() {
  const { id = "" } = useParams();
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [mine, setMine] = useState<Mine[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ended, setEnded] = useState(false);

  useEffect(() => {
    void syncClock();
    get<Lecture>(`/api/lectures/${id}`).then((l) => {
      setLecture(l);
      setEnded(l.status !== "recording");
    });
    get<Mine[]>(`/api/lectures/${id}/my-doubts`).then(setMine);
  }, [id]);
  useSSE([me?.section ? `section:${me.section.id}` : null], { lecture_ended: (d) => d.lecture_id === id && setEnded(true) });

  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    // pin the doubt to when the student PRESSED, not when the upload finished
    const spokenMs = wav ? Math.max(0, ((wav.size - 44) / 32000) * 1000) : 0;
    const pressed = new Date(serverNow().getTime() - spokenMs).toISOString();
    try {
      const r = await postForm<{ id: string; offset_ms: number; heard: string; meta: TranscribeMeta | null }>("/api/doubts",
        { lecture_id: id, client_ts: pressed, audio: wav, text }, { mockFixture: fixture });
      setMine((m) => [...m, { id: r.id, offset_ms: r.offset_ms, text: r.heard, meta: r.meta }]);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell>
      <Link to="/portal" className="mb-2 inline-flex items-center gap-1 text-sm font-semibold text-ink-soft"><ChevronLeft size={16} /> Home</Link>
      <Card className="overflow-hidden">
        <div className="bg-coral p-4 text-center text-white">
          <div className="text-xs font-bold uppercase tracking-widest">{ended ? "Class ended" : `● ${ui("live_now", lang)}`}</div>
          <div className="text-lg font-extrabold">{lecture?.chapter?.title?.[lang] ?? lecture?.chapter?.title?.en ?? "Maths"}</div>
        </div>
        <div className="p-6">
          {!ended ? (
            <VoiceButton size="xl" tone="coral" maxMs={30000} lang={lang} busy={busy} onAudio={onAudio} fixture="doubt_hypotenuse"
              label={ui("didnt_get_it", lang)} hint={ui("whisper_doubt", lang)} onText={(t) => onAudio(null, undefined, t)} />
          ) : (
            <p className="text-center text-[15px]" lang={lang}>
              {mine.length ? "Your doubts are answered inside your notes, at the exact spot." : "The class has ended."}
            </p>
          )}
          {err && <ErrorNote>{err}</ErrorNote>}
          <div className="mt-4 flex items-center justify-center gap-1 text-xs font-semibold text-ink-soft"><Users size={13} /> Anonymous to classmates. Ma'am sees the question, not your name.</div>
        </div>
      </Card>
      {mine.length > 0 && (
        <div className="mt-4 space-y-2">
          {mine.map((d) => (
            <Card key={d.id} className="flex animate-rise items-start gap-3 p-3">
              <span className="grid size-8 shrink-0 place-items-center rounded-full bg-leaf-soft text-leaf"><Check size={16} /></span>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-bold text-leaf">{ui("doubt_sent", lang)} · {mmss(d.offset_ms)}</div>
                <div className="text-[15px]" lang={lang}>"{d.text}"</div>
                {d.meta && <ProviderBadge className="mt-1" meta={d.meta} />}
              </div>
            </Card>
          ))}
        </div>
      )}
    </Shell>
  );
}

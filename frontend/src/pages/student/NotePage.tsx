import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { BilingualNote } from "../../components/BilingualNote";
import { ChevronLeft, Download, Share } from "../../components/icons";
import { Shell } from "../../components/Shell";
import { Button, Card, ErrorNote, Spinner, useToast } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { authQuery, get, post, postForm } from "../../lib/api";
import { clock, pick, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { NotePoint, NoteView } from "../../lib/types";

export default function NotePage() {
  const { noteId = "" } = useParams();
  const [params] = useSearchParams();
  const { me, config } = useMe();
  const [note, setNote] = useState<NoteView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [summaryUrl, setSummaryUrl] = useState<string | null | undefined>(undefined);
  const lang = me?.role === "parent" ? (me.child?.lang ?? me.lang ?? "en") : (me?.lang ?? "en");
  const family = me?.role === "parent" || me?.role === "student";
  const [doubtFor, setDoubtFor] = useState<NotePoint | null>(null);
  const toast = useToast();

  const load = useCallback(() => get<NoteView>(`/api/notes/${noteId}`).then(setNote).catch((e) => setErr(e.message)), [noteId]);
  useEffect(() => void load(), [load]);
  useEffect(() => {
    const d = params.get("d");
    if (d && family) void post(`/api/deliveries/${d}/open`).catch(() => {});
  }, [params, me]);
  useSSE([me ? `user:${me.id}` : null, me?.child ? `user:${me.child.id}` : null], { revise_added: () => void load() });

  useEffect(() => {
    if (!note) return;
    const l = note.langs.includes(lang) ? lang : "en"; // never ask a Bengali voice to read English
    const text = pick(note.content.voice_summary_script, l);
    post<{ url: string | null }>("/api/tts", { text, lang: l }).then((r) => setSummaryUrl(r.url)).catch(() => setSummaryUrl(null));
  }, [note, lang]);

  async function resolve(id: string) {
    await post(`/api/revise/${id}/resolve`);
    void load();
  }

  async function replay(p: NotePoint) {
    if (!note || p.source_start_ms === null) return;
    try {
      const m = await get<{ available: boolean; url?: string; start_s?: number; next?: string[] }>(`/api/lectures/${note.lecture_id}/moment?ms=${p.source_start_ms}`);
      if (!m.available || !m.url) {
        toast({ title: "🔇 The recording of this class isn't available", tone: "ink" });
        return;
      }
      // Play from this moment, then carry on into the next recorded parts.
      const queue = [`${m.url}?${authQuery()}#t=${Math.floor(m.start_s ?? 0)}`, ...(m.next ?? []).map((u) => `${u}?${authQuery()}`)];
      const playNext = () => {
        const src = queue.shift();
        if (!src) return;
        const a = new Audio(src);
        a.onended = playNext;
        void a.play().catch(() => {});
      };
      playNext();
    } catch {
      /* replay not available */
    }
  }

  function share() {
    if (!note) return;
    const title = pick(note.content.title, lang);
    const summary = pick(note.content.voice_summary_script, lang).slice(0, 600);
    const url = `${window.location.origin}/portal/notes/${note.id}`;
    window.open(`https://wa.me/?text=${encodeURIComponent(`${title}\n\n${summary}\n\n${url}`)}`, "_blank");
  }

  if (err) return <Shell><ErrorNote>{err}</ErrorNote></Shell>;
  if (!note) return <Shell><div className="grid place-items-center py-20"><Spinner /></div></Shell>;
  const unresolved = note.revise_items.filter((r) => !r.resolved_at).length;
  const docLang = note.langs.includes(lang) ? lang : "en"; // not yet translated: show English, left to right

  return (
    <Shell>
      <Link to="/portal/notes" className="no-print mb-2 inline-flex items-center gap-1 text-sm font-semibold text-ink-soft"><ChevronLeft size={16} /> Back</Link>
      <Card className="ruled overflow-hidden">
        <div className="border-b border-line bg-white/90 p-4 sm:p-6">
          <div className="text-xs font-bold uppercase tracking-widest text-ink-soft">
            {note.content.chapter ? pick(note.content.chapter.title, "en") : ""}{note.content.chapter?.textbook_pages ? ` · pages ${note.content.chapter.textbook_pages}` : ""}
          </div>
          <h1 className="mt-1 text-2xl font-extrabold" lang={docLang}>{pick(note.content.title, docLang)}</h1>
          <div className="text-[15px] text-ink-soft">{docLang !== "en" && pick(note.content.title, "en")}</div>
          <div className="mt-1 text-xs text-ink-soft">{note.teacher ? `${note.teacher.first_name} ${note.teacher.last_name}` : ""} · {clock(note.lecture.started_at)} · {new Date(note.lecture.started_at).toLocaleDateString()}</div>
          {unresolved > 0 && <div className="mt-2 inline-block rounded-full bg-marigold-soft px-3 py-1 text-xs font-bold text-[#9a5b00]" lang={lang}>✨ {unresolved} · {ui("revise_this", lang)}</div>}
          {summaryUrl !== undefined && (
            <AudioPlayer className="no-print mt-4" url={summaryUrl} text={pick(note.content.voice_summary_script, docLang)} lang={docLang} label="🔊 2 min" />
          )}
          <div className="no-print mt-4 flex gap-2">
            <Button variant="secondary" size="sm" onClick={share}><Share size={15} /> WhatsApp</Button>
            <Button variant="secondary" size="sm" onClick={() => window.print()}><Download size={15} /> PDF</Button>
          </div>
        </div>
        <div className="bg-white/80 p-4 sm:p-6">
          <BilingualNote doc={note.content} lang={lang} revise={note.revise_items} onResolve={family ? resolve : undefined}
            canReplay={(config?.lecture_audio_retention_days ?? 0) > 0 || (config?.audio_retention_hours ?? 0) > 0} onReplay={replay}
            onDoubt={family ? setDoubtFor : undefined} />
        </div>
      </Card>
      {doubtFor && <DoubtSheet noteId={note.id} point={doubtFor} lang={lang} onClose={() => setDoubtFor(null)} onDone={() => void load()} />}
    </Shell>
  );
}

/** "I didn't get this": hold and say the doubt, or just tap Send. The answer comes back at once in the
 * child's language, lands as a Revise box at that spot, and the teacher sees it grouped. */
function DoubtSheet({ noteId, point, lang, onClose, onDone }: { noteId: string; point: NotePoint; lang: string; onClose: () => void; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [res, setRes] = useState<{ heard: string; answer: Record<string, string>; audio_url: string | null } | null>(null);
  async function send(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      const r = await postForm<{ heard: string; answer: Record<string, string>; audio_url: string | null }>(
        `/api/notes/${noteId}/doubts`, { point_id: point.id, audio: wav, text }, { mockFixture: fixture });
      setRes(r);
      onDone();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="fixed inset-0 z-40 bg-ink/40" onClick={onClose}>
      <div className="absolute inset-x-0 bottom-0 max-h-[85dvh] animate-rise overflow-y-auto rounded-t-3xl bg-white p-5 pb-[calc(env(safe-area-inset-bottom)+1.25rem)]" onClick={(e) => e.stopPropagation()}>
        <div className="mb-1 text-lg font-extrabold" lang={lang}>🙋 {ui("didnt_get_this", lang)}</div>
        <p className="mb-4 rounded-xl bg-paper-2 p-3 text-[15px]" lang={lang}>{pick(point.text, lang)}</p>
        {res ? (
          <div className="animate-rise space-y-3">
            {res.heard && <p className="text-sm italic text-ink-soft" lang={lang}>"{res.heard}"</p>}
            <div className="text-xs font-bold uppercase tracking-wider text-leaf" lang={lang}>{ui("answer", lang)}</div>
            <AudioPlayer size="md" url={res.audio_url} text={pick(res.answer, lang)} lang={lang} />
            <p className="text-[16px] leading-relaxed" lang={lang}>{pick(res.answer, lang)}</p>
            <p className="text-xs text-ink-soft" lang={lang}>✓ {ui("added_to_notes", lang)}</p>
            <Button className="w-full" size="lg" onClick={onClose}>OK</Button>
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-ink-soft" lang={lang}>{ui("say_your_doubt", lang)}</p>
            <VoiceButton size="lg" maxMs={30000} lang={lang} busy={busy} onAudio={send} fixture="doubt_hypotenuse" onText={(t) => send(null, undefined, t)} />
            <Button variant="secondary" size="lg" className="w-full" busy={busy} onClick={() => send(null, undefined, "")}>{ui("send", lang)} 🙋</Button>
            <p className="text-[11px] text-ink-soft" lang={lang}>{ui("teacher_will_see", lang)}</p>
            {err && <ErrorNote>{err}</ErrorNote>}
          </div>
        )}
      </div>
    </div>
  );
}

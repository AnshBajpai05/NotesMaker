import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { BilingualNote } from "../../components/BilingualNote";
import { ChevronLeft, Download, Share } from "../../components/icons";
import { Shell } from "../../components/Shell";
import { Button, Card, ErrorNote, Spinner } from "../../components/ui";
import { authQuery, get, post } from "../../lib/api";
import { clock, pick } from "../../lib/i18n";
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
  const lang = me?.role === "parent" ? (me.child?.lang ?? "ta") : (me?.lang ?? "ta");

  const load = useCallback(() => get<NoteView>(`/api/notes/${noteId}`).then(setNote).catch((e) => setErr(e.message)), [noteId]);
  useEffect(() => void load(), [load]);
  useEffect(() => {
    const d = params.get("d");
    if (d && me?.role === "student") void post(`/api/deliveries/${d}/open`).catch(() => {});
  }, [params, me]);
  useSSE([me ? `user:${me.id}` : null], { revise_added: () => void load() });

  useEffect(() => {
    if (!note) return;
    const text = pick(note.content.voice_summary_script, lang);
    post<{ url: string | null }>("/api/tts", { text, lang }).then((r) => setSummaryUrl(r.url)).catch(() => setSummaryUrl(null));
  }, [note, lang]);

  async function resolve(id: string) {
    await post(`/api/revise/${id}/resolve`);
    void load();
  }

  function replay(p: NotePoint) {
    if (p.source_seq === null || !note) return;
    void new Audio(`/api/lectures/${note.lecture_id}/segments/${p.source_seq}/audio?${authQuery()}`).play().catch(() => {});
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

  return (
    <Shell>
      <Link to="/portal/notes" className="no-print mb-2 inline-flex items-center gap-1 text-sm font-semibold text-ink-soft"><ChevronLeft size={16} /> Back</Link>
      <Card className="ruled overflow-hidden">
        <div className="border-b border-line bg-white/90 p-4 sm:p-6">
          <div className="text-xs font-bold uppercase tracking-widest text-ink-soft">
            {note.content.chapter ? pick(note.content.chapter.title, "en") : ""}{note.content.chapter?.textbook_pages ? ` · pages ${note.content.chapter.textbook_pages}` : ""}
          </div>
          <h1 className="mt-1 text-2xl font-extrabold" lang={lang}>{pick(note.content.title, lang)}</h1>
          <div className="text-[15px] text-ink-soft">{lang !== "en" && pick(note.content.title, "en")}</div>
          <div className="mt-1 text-xs text-ink-soft">{note.teacher ? `${note.teacher.first_name} ${note.teacher.last_name}` : ""} · {clock(note.lecture.started_at)} · {new Date(note.lecture.started_at).toLocaleDateString()}</div>
          {unresolved > 0 && <div className="mt-2 inline-block rounded-full bg-marigold-soft px-3 py-1 text-xs font-bold text-[#9a5b00]">{unresolved} "Revise this" box{unresolved > 1 ? "es" : ""} added just for you</div>}
          {summaryUrl !== undefined && (
            <AudioPlayer className="no-print mt-4" url={summaryUrl} text={pick(note.content.voice_summary_script, lang)} lang={lang} label="2-minute voice summary" />
          )}
          <div className="no-print mt-4 flex gap-2">
            <Button variant="secondary" size="sm" onClick={share}><Share size={15} /> WhatsApp</Button>
            <Button variant="secondary" size="sm" onClick={() => window.print()}><Download size={15} /> PDF</Button>
          </div>
        </div>
        <div className="bg-white/80 p-4 sm:p-6">
          <BilingualNote doc={note.content} lang={lang} revise={note.revise_items} onResolve={me?.role === "student" ? resolve : undefined}
            canReplay={(config?.audio_retention_hours ?? 0) > 0} onReplay={replay} />
        </div>
      </Card>
    </Shell>
  );
}

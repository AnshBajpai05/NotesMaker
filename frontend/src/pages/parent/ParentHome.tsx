import { useCallback, useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { Book, Check } from "../../components/icons";
import { Shell } from "../../components/Shell";
import { Card, cx, Empty, ErrorNote, SectionTitle, Spinner, useToast } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { get, post, postForm } from "../../lib/api";
import { pick, timeAgo, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Delivery, ML } from "../../lib/types";

type Inbox = { inbox: Delivery[]; child: { id: string; first_name: string; last_name: string; consent: boolean; explain_backs: number; quizzes: number } | null };

const KIND_TONE: Record<string, string> = { absence_alert: "bg-coral", parent_daily: "bg-ink", circular: "bg-ink-2", teach_amma: "bg-leaf", homework: "bg-marigold" };
const HELLO: ML = { en: "Hello", ta: "வணக்கம்", hi: "नमस्ते" };
const SENT: ML = { en: "Sent to the teacher, translated", ta: "மொழிபெயர்த்து ஆசிரியருக்கு அனுப்பப்பட்டது", hi: "अनुवाद करके शिक्षक को भेजा गया" };

export default function ParentHome() {
  const { me } = useMe();
  const toast = useToast();
  const lang = me?.lang ?? "ta";
  const [data, setData] = useState<Inbox | null>(null);
  const [busy, setBusy] = useState(false);
  const [asked, setAsked] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => me?.role === "parent" && get<Inbox>(`/api/parents/${me.id}/inbox`).then(setData), [me]);
  useEffect(() => void load(), [load]);
  useSSE([me ? `user:${me.id}` : null], {
    delivery: (d: Delivery) => {
      toast({ title: pick(d.title, lang), body: d.text });
      void load();
    },
  });

  async function ask(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      const r = await postForm<{ heard: string }>("/api/parents/question", { audio: wav, text }, { mockFixture: fixture });
      setAsked(r.heard);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function consent(granted: boolean) {
    await post("/api/parents/consent", { granted });
    void load();
  }

  if (me && me.role !== "parent") return <Navigate to="/portal" replace />;
  if (!data) return <Shell><div className="grid place-items-center py-20"><Spinner /></div></Shell>;
  const notesLink = data.inbox.find((d) => d.ref_id && ["absence_alert", "parent_daily"].includes(d.kind));

  return (
    <Shell>
      <h1 className="text-2xl font-extrabold" lang={lang}>{pick(HELLO, lang)}, {me?.first_name}</h1>
      <p className="text-[15px] text-ink-soft">{me?.relation} of <b>{data.child?.first_name}</b> · Class {me?.section?.name}</p>

      <SectionTitle><span lang={lang}>{ui("your_messages", lang)}</span></SectionTitle>
      {data.inbox.length === 0 && <Empty>Voice notes from school will appear here.</Empty>}
      <div className="space-y-3">
        {data.inbox.map((d, i) => (
          <Card key={d.id} className={cx("overflow-hidden", i === 0 && "animate-pop")}>
            <div className={cx("h-1.5", KIND_TONE[d.kind] ?? "bg-ink")} />
            <div className="p-4">
              <div className="flex items-start gap-3">
                <AudioPlayer size="lg" url={d.audio_url} text={d.text} lang={d.lang} />
                <div className="min-w-0 flex-1">
                  <div className="text-[16px] font-extrabold leading-snug" lang={d.lang}>{pick(d.title, d.lang)}</div>
                  <div className="text-xs text-ink-soft">{timeAgo(d.created_at)}</div>
                </div>
              </div>
              <p className="mt-3 text-[15px] leading-relaxed" lang={d.lang}>{d.text}</p>
            </div>
          </Card>
        ))}
      </div>

      {notesLink && (
        <Link to={`/portal/notes/${notesLink.ref_id}`} className="mt-4 flex items-center gap-3 rounded-2xl bg-white p-4 font-bold ring-1 ring-line">
          <Book /> <span lang={lang}>{data.child?.first_name} · {ui("notes", lang)}</span>
        </Link>
      )}

      <SectionTitle><span lang={lang}>{ui("ask_teacher", lang)}</span></SectionTitle>
      <Card className="p-5">
        {asked ? (
          <div className="animate-rise text-center">
            <div className="mx-auto grid size-12 place-items-center rounded-full bg-leaf-soft text-leaf"><Check /></div>
            <p className="mt-2 font-bold" lang={lang}>{pick(SENT, lang)}</p>
            <p className="mt-1 text-sm italic text-ink-soft" lang={lang}>"{asked}"</p>
          </div>
        ) : (
          <VoiceButton size="lg" maxMs={120000} lang={lang} busy={busy} onAudio={ask} fixture="parent_ta" onText={(t) => ask(null, undefined, t)} />
        )}
        {err && <ErrorNote>{err}</ErrorNote>}
      </Card>

      {data.child && (
        <Card className="mt-4 flex items-center justify-between gap-3 p-4">
          <span className="text-sm font-semibold" lang={lang}>{ui("consent", lang)}</span>
          <button onClick={() => consent(!data.child!.consent)} className={cx("relative h-7 w-12 shrink-0 rounded-full transition", data.child.consent ? "bg-leaf" : "bg-line")} aria-pressed={data.child.consent}>
            <span className={cx("absolute top-1 size-5 rounded-full bg-white shadow transition", data.child.consent ? "left-6" : "left-1")} />
          </button>
        </Card>
      )}
    </Shell>
  );
}

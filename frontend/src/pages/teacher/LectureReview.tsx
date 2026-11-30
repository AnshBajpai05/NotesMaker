import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { BilingualNote } from "../../components/BilingualNote";
import { ConfusionMap } from "../../components/ConfusionMap";
import { Check, Clock, Send, Sparkle } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Badge, Button, Card, cx, ErrorNote, SectionTitle, Spinner, useToast } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { authQuery, get, post, postForm } from "../../lib/api";
import { classLang, clock, pick, teacherClassLang } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Confusion, Lecture, ML, NotePoint, NoteView } from "../../lib/types";
import { StatusBadge } from "./TeacherHome";

type Catchup = {
  absent: { student: { id: string; first_name: string; last_name: string }; delivered_at: string | null; seconds_after_bell: number | null; opened_notes: boolean; quiz_done: boolean; caught_up: boolean }[];
  caught_up: number;
  total_absent: number;
  catchup_done_at: string | null;
};
type Recap = { title: ML; steps: ML[]; opening_question: ML };

function HomeworkCard({ sectionId, lectureId }: { sectionId: string; lectureId: string }) {
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<{ heard: string; homework: { exercise: string; questions: string; due: string; text: ML }; students: number; parents: number } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      setRes(await postForm("/api/homework/voice", { section_id: sectionId, lecture_id: lectureId, audio: wav, text }, { mockFixture: fixture }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="p-4">
      <h2 className="font-extrabold">Homework by voice</h2>
      {res ? (
        <div className="mt-2 animate-rise">
          <div className="text-sm italic text-ink-soft">"{res.heard}"</div>
          <div className="mt-2 rounded-xl bg-paper-2 p-3 text-sm">
            <div className="font-bold">{pick(res.homework.text, "en")}</div>
            <div lang={teacherClassLang()}>{pick(res.homework.text, teacherClassLang())}</div>
          </div>
          <div className="mt-2 flex items-center gap-1 text-sm font-semibold text-leaf"><Check size={16} /> Sent to {res.students} students · {res.parents} parents got a voice note</div>
        </div>
      ) : (
        <>
          <p className="mb-3 text-sm text-ink-soft">"Homework: exercise 6.2, questions 1 to 5, due Friday"</p>
          <VoiceButton size="md" maxMs={30000} lang="en" busy={busy} onAudio={onAudio} fixture="homework" label="Hold and say the homework" onText={(t) => onAudio(null, undefined, t)} />
        </>
      )}
      {err && <ErrorNote>{err}</ErrorNote>}
    </Card>
  );
}

export default function LectureReview() {
  const { id = "" } = useParams();
  const { me } = useMe();
  const toast = useToast();
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [note, setNote] = useState<NoteView | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [changed, setChanged] = useState<Set<string>>(new Set());
  const [editBusy, setEditBusy] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [progress, setProgress] = useState<{ done: number; total: number; elapsed_ms: number } | null>(null);
  const [catchup, setCatchup] = useState<Catchup | null>(null);
  const [confusion, setConfusion] = useState<Confusion | null>(null);
  const [recap, setRecap] = useState<Recap | null>(null);
  const [recapBusy, setRecapBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    const l = await get<Lecture>(`/api/lectures/${id}`);
    setLecture(l);
    if (l.note) setNote(await get<NoteView>(`/api/lectures/${id}/draft`));
    if (l.status === "published") get<Catchup>(`/api/lectures/${id}/catchup`).then(setCatchup);
    get<Confusion>(`/api/lectures/${id}/confusion`).then(setConfusion).catch(() => {});
  }, [id]);
  useEffect(() => void load(), [load]);

  useSSE([`lecture:${id}`], {
    draft_ready: () => void load(),
    draft_failed: (d) => setErr(d.error),
    catchup_progress: (d) => setProgress(d),
    catchup_done: (d) => {
      setProgress((p) => (p ? { ...p, done: p.total } : p));
      toast({ title: `Catch-up delivered in ${(d.elapsed_ms / 1000).toFixed(1)} s`, body: `${d.absent} absent students and every parent have it now.`, tone: "leaf" });
      get<Catchup>(`/api/lectures/${id}/catchup`).then(setCatchup);
    },
    delivery_opened: () => get<Catchup>(`/api/lectures/${id}/catchup`).then(setCatchup),
  });
  useSSE([me?.section ? `section:${me.section.id}` : null], {
    quiz_attempt: () => lecture?.status === "published" && get<Catchup>(`/api/lectures/${id}/catchup`).then(setCatchup),
  });

  async function publish() {
    setPublishing(true);
    try {
      await post(`/api/lectures/${id}/publish`);
      await load();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setPublishing(false);
    }
  }

  async function voiceEdit(wav: Blob | null, fixture?: string, text?: string) {
    setEditBusy(true);
    try {
      const r = await postForm<{ heard: string; changed_point_ids: string[]; explanation: string; note: NoteView }>(`/api/lectures/${id}/draft/edit`, { audio: wav, point_id: selected ?? undefined, text }, { mockFixture: fixture });
      setNote(r.note);
      setChanged(new Set(r.changed_point_ids));
      toast({ title: r.changed_point_ids.length ? "Edit applied" : "No change", body: `"${r.heard}"` });
    } catch (e) {
      toast({ title: "Couldn't apply that", body: (e as Error).message, tone: "coral" });
    } finally {
      setEditBusy(false);
    }
  }

  async function makeRecap() {
    if (!lecture) return;
    setRecapBusy(true);
    setRecap(await post<Recap>(`/api/dashboard/section/${lecture.section_id}/recap`));
    setRecapBusy(false);
  }

  if (!lecture) return <Shell><div className="grid place-items-center py-20"><Spinner /></div></Shell>;
  const isDraft = lecture.status === "draft";
  const published = lecture.status === "published";

  const cl = classLang(lecture.section?.lecture_langs);
  async function replayPoint(p: NotePoint) {
    if (p.source_start_ms === null) return;
    const m = await get<{ available: boolean; url?: string; start_s?: number }>(`/api/lectures/${lecture!.id}/moment?ms=${p.source_start_ms}`).catch(() => null);
    if (m?.available && m.url) void new Audio(`${m.url}?${authQuery()}#t=${Math.floor(m.start_s ?? 0)}`).play().catch(() => {});
  }
  return (
    <Shell wide>
      <PageTitle
        title={note ? pick(note.content.title, "en") : "Class notes"}
        sub={<span lang={cl}>{note ? pick(note.content.title, cl) : ""} · Class {lecture.section?.name} · {clock(lecture.started_at)}</span>}
        right={<StatusBadge status={lecture.status} />}
      />
      {err && <ErrorNote>{err}</ErrorNote>}
      {(lecture.status === "processing" || (!note && !err)) && (
        <Card className="flex items-center gap-3 p-5"><Spinner /><div className="font-bold">Writing bilingual notes from the transcript…</div></Card>
      )}

      <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <div>
          {note && (
            <Card className="p-4 sm:p-6">
              {isDraft && (
                <div className="mb-4 flex flex-wrap items-center gap-3 rounded-xl bg-marigold-soft p-3">
                  <div className="flex-1 text-sm">
                    <b>Draft.</b> Nothing reaches students until you publish. Tap a point, then say an edit, e.g. <i>"make point 4 simpler"</i>.
                  </div>
                  <Button size="lg" onClick={publish} busy={publishing}><Send size={18} /> Publish to Class {lecture.section?.name}</Button>
                </div>
              )}
              {published && (
                <div className="mb-4 flex items-center gap-2 rounded-xl bg-leaf-soft p-3 text-sm font-semibold text-leaf">
                  <Check size={18} /> Published {clock(lecture.published_at)}: every student has these notes in their language.
                </div>
              )}
              <BilingualNote doc={note.content} lang={cl} canReplay onReplay={replayPoint} numbered={isDraft} selectedPoint={isDraft ? selected : null} onSelectPoint={isDraft ? (p) => setSelected((s) => (s === p ? null : p)) : undefined} highlight={changed} />
              <div className="mt-2 text-right text-[11px] text-ink-soft">v{note.version} · notes by {note.llm_provider}</div>
            </Card>
          )}
        </div>

        <div className="space-y-4">
          {isDraft && note && (
            <Card className="p-4">
              <h2 className="font-extrabold">Edit by voice</h2>
              <p className="mb-3 text-sm text-ink-soft">{selected ? "Editing the selected point." : "Say the point number, or tap a point first."}</p>
              <VoiceButton size="md" maxMs={30000} lang="en" busy={editBusy} onAudio={voiceEdit} fixture="edit_simpler" label="Hold and say the change" onText={(t) => voiceEdit(null, undefined, t)} />
            </Card>
          )}

          {published && (
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <h2 className="font-extrabold">Missed-class catch-up</h2>
                {catchup && <Badge tone={catchup.caught_up === catchup.total_absent ? "leaf" : "marigold"}>Caught up {catchup.caught_up}/{catchup.total_absent}</Badge>}
              </div>
              {progress && progress.done < progress.total && (
                <div className="mt-3">
                  <div className="flex justify-between text-xs font-semibold text-ink-soft"><span>Delivering… absent students first</span><span>{progress.done}/{progress.total}</span></div>
                  <div className="mt-1 h-2 overflow-hidden rounded-full bg-paper-2"><div className="h-full rounded-full bg-leaf transition-all" style={{ width: `${(100 * progress.done) / Math.max(1, progress.total)}%` }} /></div>
                </div>
              )}
              <ul className="mt-3 space-y-2">
                {catchup?.absent.map((a) => (
                  <li key={a.student.id} className="flex items-center gap-3 rounded-xl bg-paper-2 px-3 py-2">
                    <span className="grid size-8 place-items-center rounded-full bg-white text-sm font-bold">{a.student.first_name[0]}</span>
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-bold">{a.student.first_name} {a.student.last_name}</div>
                      <div className="flex items-center gap-1 text-[11px] text-ink-soft"><Clock size={11} /> {a.seconds_after_bell !== null ? `notes + Tamil voice summary ${Math.round(a.seconds_after_bell)} s after the bell` : "queued"}</div>
                    </div>
                    <span className={cx("text-[11px] font-bold", a.opened_notes ? "text-leaf" : "text-ink-soft")}>{a.opened_notes ? "✓ read" : "unread"}</span>
                    <span className={cx("text-[11px] font-bold", a.quiz_done ? "text-leaf" : "text-ink-soft")}>{a.quiz_done ? "✓ quiz" : "quiz"}</span>
                  </li>
                ))}
                {catchup && catchup.total_absent === 0 && <li className="text-sm text-ink-soft">Everyone was present. Parents got today's voice note.</li>}
              </ul>
            </Card>
          )}

          {published && <HomeworkCard sectionId={lecture.section_id} lectureId={lecture.id} />}

          <Card className="p-4">
            <h2 className="mb-3 font-extrabold">Where the class got confused</h2>
            <ConfusionMap data={confusion} lang={cl} compact />
            {published && confusion?.clusters.length ? (
              <p className="mt-2 text-xs text-ink-soft"><Sparkle size={12} className="mr-1 inline" />Each confused student's notes now carry a simpler explanation at that spot.</p>
            ) : null}
            <Button variant="secondary" className="mt-3 w-full" onClick={makeRecap} busy={recapBusy}><Sparkle size={16} /> Tomorrow's 5-minute recap</Button>
            {recap && (
              <div className="mt-3 animate-rise rounded-xl bg-sky p-3">
                <div className="font-bold">{pick(recap.title, "en")}</div>
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm">{recap.steps.map((s, i) => <li key={i}>{pick(s, "en")}<div className="text-xs text-ink-soft" lang="ta">{pick(s, "ta")}</div></li>)}</ol>
                <div className="mt-2 text-sm"><b>Open with:</b> {pick(recap.opening_question, "en")}</div>
              </div>
            )}
          </Card>
          <SectionTitle>Next</SectionTitle>
          <div className="grid grid-cols-2 gap-2">
            <Link to="/teacher/quiz"><Button variant="secondary" className="w-full">Quiz by voice</Button></Link>
            <Link to="/teacher/dashboard"><Button variant="secondary" className="w-full">Understanding</Button></Link>
          </div>
        </div>
      </div>
    </Shell>
  );
}

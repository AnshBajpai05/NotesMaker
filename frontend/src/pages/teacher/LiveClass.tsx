import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { MicSetup } from "../../components/MicSetup";
import { Check, Clock, Mic, Power, Send, X } from "../../components/icons";
import { ProviderBadge } from "../../components/ProviderBadge";
import { Shell } from "../../components/Shell";
import { Badge, Button, Card, cx, ErrorNote, Spinner, useToast } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { useLectureRecorder } from "../../hooks/useLectureRecorder";
import { get, post, postForm } from "../../lib/api";
import { LANG_LABEL, mmss, pick } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { Lecture, ML, Segment, TranscribeMeta } from "../../lib/types";

type Parsed = { heard: string; absent: { id: string; first_name: string; last_name: string }[]; unmatched_names: string[]; needs_confirm: boolean; meta: TranscribeMeta | null; total: number };
type Register = { taken: boolean; from_today?: boolean; students: { id: string; first_name: string; last_name: string; status: string | null }[]; absent: { first_name: string }[]; present_count: number; total: number };

export default function LiveClass() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const { config } = useMe();
  const navigate = useNavigate();
  const toast = useToast();
  const fast = config?.demo_mode ?? true;
  const rec = useLectureRecorder(fast ? { minS: 15, maxS: 30 } : { minS: 45, maxS: 90 });
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [outline, setOutline] = useState<ML[]>([]);
  const [micSetup, setMicSetup] = useState(false);
  const [ending, setEnding] = useState(false);
  const [published, setPublished] = useState<{ note_id: string } | null>(null);
  const [delivered, setDelivered] = useState<{ done: number; total: number } | null>(null);
  const [endAt, setEndAt] = useState<string | null>(null);
  const [now, setNow] = useState(Date.now());
  const autoStarted = useRef(false);
  const autoEnded = useRef(false);
  const transcriptEnd = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    const l = await get<Lecture>(`/api/lectures/${id}`);
    setLecture(l);
    setSegments(l.segments ?? []);
    setOutline(l.outline ?? []);
    setEndAt(l.scheduled_end_at ?? null);
    if (l.status !== "recording") setEnding(true);
    if (l.status === "published" && l.note) setPublished({ note_id: l.note.id });
    if (l.status === "draft") navigate(`/teacher/lecture/${id}`, { replace: true });
  }, [id, navigate]);
  useEffect(() => void load(), [load]);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  useSSE([`lecture:${id}`], {
    segment_queued: (d) => setSegments((xs) => (xs.some((s) => s.seq === d.seq) ? xs : [...xs, { id: `q${d.seq}`, seq: d.seq, offset_ms: d.offset_ms, duration_ms: 0, text: "", status: "queued", provider: null, provider_latency_ms: null, roundtrip_ms: null, detected_language: null, has_audio: false }])),
    segment_done: (d: Segment) => setSegments((xs) => [...xs.filter((s) => s.seq !== d.seq), d].sort((a, b) => a.seq - b.seq)),
    segment_failed: (d) => setSegments((xs) => xs.map((s) => (s.seq === d.seq ? { ...s, status: "failed", error: d.error } : s))),
    outline: (d) => setOutline(d.headings),
    lecture_ended: () => setEnding(true),
    draft_ready: () => {
      if (lecture && !lecture.auto_publish) navigate(`/teacher/lecture/${id}`);
    },
    published: (d) => setPublished({ note_id: d.note_id }),
    catchup_progress: (d) => setDelivered({ done: d.done, total: d.total }),
    catchup_done: (d) => setDelivered({ done: d.deliveries, total: d.deliveries }),
    rescheduled: (d) => setEndAt(d.scheduled_end_at),
    draft_failed: (d) => toast({ title: "Notes failed", body: d.error, tone: "coral" }),
  });

  useEffect(() => {
    // braces matter: scrollIntoView returns a Promise in current Chromium, which must not become the cleanup
    void transcriptEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [segments.length]);

  const elapsedMs = rec.recording ? rec.elapsed : lecture ? now - new Date(lecture.started_at).getTime() : 0;
  // A part with no speech in it comes back done-but-empty (D27): don't show a blank row for it.
  const sorted = useMemo(() => [...segments].filter((s) => s.status !== "done" || s.text).sort((a, b) => a.seq - b.seq), [segments]);
  const lastDone = [...sorted].reverse().find((s) => s.status === "done");

  async function endClass() {
    if (autoEnded.current) return;
    autoEnded.current = true;
    setEnding(true);
    const total = rec.recording ? await rec.stop() : segments.length;
    await post(`/api/lectures/${id}/end`, { expected_segments: total || segments.length }).catch(() => {});
  }

  // NotesMaker: the ON press on the Today page starts the mic here (same user gesture window)
  useEffect(() => {
    if (autoStarted.current || !lecture || lecture.status !== "recording" || params.get("autostart") !== "1") return;
    autoStarted.current = true;
    void rec.start(id);
  }, [lecture, params, rec, id]);

  // the bell: stop and send exactly when the period ends
  const remainingMs = endAt ? new Date(endAt).getTime() - now : null;
  useEffect(() => {
    if (remainingMs !== null && remainingMs <= 0 && lecture?.status === "recording" && !ending) void endClass();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [remainingMs, lecture?.status, ending]);

  async function extend(minutes: number) {
    const r = await post<{ scheduled_end_at: string }>(`/api/lectures/${id}/extend`, { minutes });
    setEndAt(r.scheduled_end_at);
  }

  return (
    <Shell wide>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className={cx("flex items-center gap-2 rounded-full px-3 py-1 text-sm font-bold text-white", ending ? "bg-ink" : "bg-coral")}>
          {ending ? <><Check size={14} /> Period over</> : <><span className="size-2 animate-pulse rounded-full bg-white" /> REC {mmss(elapsedMs)}</>}
        </div>
        <div className="font-extrabold">Class {lecture?.section?.name} · {lecture?.chapter ? pick(lecture.chapter.title, "en") : lecture?.subject}</div>
        {rec.pending > 0 && <Badge tone="marigold">{rec.pending} segment{rec.pending > 1 ? "s" : ""} waiting for network</Badge>}
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {!ending && remainingMs !== null && (
            <span className={cx("flex items-center gap-1 rounded-full px-3 py-1 text-sm font-bold", remainingMs < 60000 ? "bg-coral-soft text-coral" : "bg-white ring-1 ring-line")}>
              <Clock size={15} /> {mmss(Math.max(0, remainingMs))} left
            </span>
          )}
          {!ending && <Button variant="secondary" size="sm" onClick={() => extend(5)}>+5 min</Button>}
          {!ending && <Button variant="danger" onClick={endClass}>End now</Button>}
        </div>
      </div>
      {ending && (
        <Card className={cx("mb-4 flex flex-wrap items-center gap-3 p-4", published ? "border-leaf bg-leaf-soft" : "border-ink bg-sky")}>
          {published ? <span className="grid size-10 place-items-center rounded-full bg-leaf text-white"><Send size={18} /></span> : <Spinner />}
          <div className="flex-1">
            {published ? (
              <>
                <div className="font-extrabold text-leaf">Notes are in every student's portal</div>
                <div className="text-sm">{delivered ? `${delivered.done}/${delivered.total} deliveries · absent students and parents first` : "Sending to students and parents…"}</div>
              </>
            ) : (
              <>
                <div className="font-bold">Period over. Writing notes in {(lecture?.section?.lecture_langs ?? ["en"]).filter((l) => l !== "en").map((l) => LANG_LABEL[l] ?? l).concat("English").join(" + ")}…</div>
                <div className="text-sm text-ink-soft">{sorted.filter((s) => s.status === "done").length}/{sorted.length} parts transcribed · {lecture?.auto_publish ? "they go to students automatically" : "you'll review them before they're sent"}</div>
              </>
            )}
          </div>
          {published && <Link to={`/teacher/lecture/${id}`}><Button>Open notes</Button></Link>}
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
        <div className="space-y-4">
          <Card className="p-4">
            <div className="flex items-center gap-4">
              <MicLevel level={rec.level} on={rec.recording} />
              <div className="flex-1">
                <div className="font-bold">{rec.recording ? "NotesMate is listening" : published ? "Notes sent" : ending ? "Recording finished" : "Microphone is off"}</div>
                <div className="text-sm text-ink-soft">
                  {rec.recording ? `${rec.segments} part${rec.segments === 1 ? "" : "s"} sent · cuts at natural pauses · stops by itself at the bell` : published ? "Bilingual notes, a voice summary and parent voice notes went out at the bell." : ending ? "Notes are being written from the transcript." : "Press ON to record this class from this device."}
                </div>
                {rec.error && <ErrorNote>{rec.error}</ErrorNote>}
                <button onClick={() => setMicSetup(true)} className="mt-1 text-xs font-semibold text-ink-2">🎙️ Mic setup &amp; 5-second check</button>
              </div>
              {!rec.recording && !ending && (
                <Button onClick={() => rec.start(id)}><Power size={18} /> ON</Button>
              )}
            </div>
          </Card>

          {rec.recording && rec.tooQuiet && (
            <Card className="border-marigold bg-marigold-soft p-4 text-sm">
              <div className="font-extrabold text-[#9a5b00]">We can barely hear you</div>
              Clip the mic on, or move the phone closer to where you're teaching. Recording continues.
            </Card>
          )}
          <Card className="p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="font-extrabold">Live transcript</h2>
              {lastDone && <ProviderBadge provider={lastDone.provider} latencyMs={lastDone.provider_latency_ms ?? lastDone.roundtrip_ms} />}
            </div>
            {outline.length > 0 && (
              <div className="mb-3 flex flex-wrap gap-1.5">
                {outline.map((h, i) => (
                  <span key={i} className="animate-pop rounded-full bg-marigold-soft px-2.5 py-1 text-xs font-bold text-[#9a5b00]">{i + 1}. {pick(h, "en")}</span>
                ))}
              </div>
            )}
            <div className="max-h-[52vh] space-y-3 overflow-y-auto pr-1">
              {sorted.length === 0 && <p className="py-6 text-center text-sm text-ink-soft">Transcript appears here about a minute behind live.</p>}
              {sorted.map((s) => (
                <div key={s.seq} className="animate-rise">
                  <div className="text-[11px] font-bold text-ink-soft">{mmss(s.offset_ms)}{s.duration_ms ? `–${mmss(s.offset_ms + s.duration_ms)}` : ""}</div>
                  {s.status === "done" ? (
                    <p className="text-[15px] leading-relaxed" lang={s.detected_language ?? lecture?.section?.lecture_langs?.[0] ?? "en"}>{s.text}</p>
                  ) : s.status === "failed" ? (
                    <p className="text-sm text-coral">Couldn't transcribe this part. {s.error}</p>
                  ) : (
                    <div className="h-4 w-2/3 animate-pulse rounded bg-paper-2" />
                  )}
                </div>
              ))}
              <div ref={transcriptEnd} />
            </div>
          </Card>
        </div>

        <div className="space-y-4">
          <Attendance lectureId={id} />
          <Card className="p-4 text-sm text-ink-soft">
            <div className="mb-1 font-extrabold text-ink">Doubts come after class</div>
            Students revise at home and tap <b>"I didn't get this"</b> on any part of the notes. You'll see them grouped by
            moment under <Link to="/teacher/dashboard" className="font-semibold text-ink-2">Doubts</Link>, with that part of your lecture to replay.
          </Card>
        </div>
      </div>
      {micSetup && <MicSetup onClose={() => setMicSetup(false)} />}
    </Shell>
  );
}

function MicLevel({ level, on }: { level: number; on: boolean }) {
  return (
    <div className={cx("relative grid size-14 place-items-center rounded-full", on ? "bg-coral text-white" : "bg-paper-2 text-ink-soft")}>
      {on && <span className="absolute inset-0 rounded-full bg-coral/30" style={{ transform: `scale(${1 + level * 0.8})`, transition: "transform 120ms" }} />}
      <Mic size={24} className="relative" />
    </div>
  );
}

function Attendance({ lectureId }: { lectureId: string }) {
  const [reg, setReg] = useState<Register | null>(null);
  const [parsed, setParsed] = useState<Parsed | null>(null);
  const [absent, setAbsent] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [grid, setGrid] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    get<Register>(`/api/lectures/${lectureId}/attendance`).then(setReg);
  }, [lectureId]);
  useSSE([`lecture:${lectureId}`], { attendance: (d: Register) => setReg(d) });

  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      const r = await postForm<Parsed>("/api/attendance/voice", { lecture_id: lectureId, audio: wav, text }, { mockFixture: fixture });
      setParsed(r);
      setAbsent(new Set(r.absent.map((a) => a.id)));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function confirm(source = "voice") {
    setBusy(true);
    const r = await post<Register>("/api/attendance/confirm", { lecture_id: lectureId, absent_ids: [...absent], source });
    setReg(r);
    setParsed(null);
    setGrid(false);
    setBusy(false);
  }

  if (reg && !reg.taken && !open && !parsed) {
    return (
      <Card className="flex items-center gap-3 p-4">
        <div className="flex-1">
          <h2 className="font-extrabold">Attendance (once a day)</h2>
          <div className="text-sm text-ink-soft">Everyone is present unless you mark them absent.</div>
        </div>
        <Button variant="secondary" onClick={() => { setAbsent(new Set()); setOpen(true); setGrid(true); }}>Mark absentees</Button>
      </Card>
    );
  }

  if (reg?.taken && !parsed && !grid) {
    return (
      <Card className="p-4">
        <div className="flex items-center justify-between">
          <h2 className="font-extrabold">Attendance{reg.from_today ? " · taken earlier today" : ""}</h2>
          <button className="text-xs font-semibold text-ink-2" onClick={() => { setAbsent(new Set(reg.students.filter((s) => s.status === "absent").map((s) => s.id))); setGrid(true); }}>Edit</button>
        </div>
        <div className="mt-2 text-2xl font-extrabold">{reg.present_count}<span className="text-base font-semibold text-ink-soft">/{reg.total} present</span></div>
        {reg.absent.length > 0 && <div className="mt-1 text-sm">Absent: <b>{reg.absent.map((a) => a.first_name).join(", ")}</b> · they get the notes first</div>}
      </Card>
    );
  }

  return (
    <Card className="p-4">
      <h2 className="font-extrabold">Who's absent?</h2>
      <p className="mb-3 text-sm text-ink-soft">Tap the names of absent students, or hold the mic and read them out. Everyone else is present.</p>
      {!parsed && (
        <div className="mb-3 flex items-center gap-4">
          <VoiceButton size="md" maxMs={20000} lang="en" busy={busy} onAudio={onAudio} fixture="attendance" label="Hold and read the absent names" onText={(t) => onAudio(null, undefined, t)} />
        </div>
      )}
      {err && <ErrorNote>{err}</ErrorNote>}
      {parsed && (
        <div className="animate-rise">
          <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
            <span className="font-semibold">Heard:</span> <span className="italic">"{parsed.heard}"</span> <ProviderBadge meta={parsed.meta} />
          </div>
          <div className="flex flex-wrap gap-2">
            {parsed.absent.map((a) => (
              <button key={a.id} onClick={() => setAbsent((s) => { const n = new Set(s); n.has(a.id) ? n.delete(a.id) : n.add(a.id); return n; })}
                className={cx("inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-sm font-bold", absent.has(a.id) ? "bg-coral text-white" : "bg-paper-2 text-ink-soft line-through")}>
                {absent.has(a.id) ? <X size={14} /> : <Check size={14} />} {a.first_name} {a.last_name[0]}.
              </button>
            ))}
            {parsed.unmatched_names.map((n) => <Badge key={n} tone="marigold">? {n}</Badge>)}
          </div>
          {parsed.needs_confirm && <p className="mt-2 text-xs text-[#9a5b00]">Some names were unclear. Tap to fix, or use the grid.</p>}
          <div className="mt-3 flex gap-2">
            <Button onClick={() => confirm("voice")} busy={busy}><Check size={18} /> Confirm {parsed.total - absent.size} present</Button>
            <Button variant="secondary" onClick={() => { setParsed(null); setGrid(true); }}>Fix by tapping</Button>
          </div>
        </div>
      )}
      {reg && !parsed && (
        <div className="animate-rise">
          <div className="grid grid-cols-3 gap-1.5 sm:grid-cols-4">
            {reg.students.map((s) => (
              <button key={s.id} onClick={() => setAbsent((x) => { const n = new Set(x); n.has(s.id) ? n.delete(s.id) : n.add(s.id); return n; })}
                className={cx("truncate rounded-xl px-2 py-3 text-sm font-bold", absent.has(s.id) ? "bg-coral text-white" : "bg-leaf-soft text-leaf")}>
                {absent.has(s.id) ? "✕ " : ""}{s.first_name}
              </button>
            ))}
          </div>
          <Button className="mt-3 w-full" onClick={() => confirm("tap")} busy={busy}>Save: {reg.total - absent.size} present</Button>
        </div>
      )}
    </Card>
  );
}

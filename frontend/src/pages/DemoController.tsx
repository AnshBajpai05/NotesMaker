import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, ChevronRight, Replay, Sparkle } from "../components/icons";
import { Badge, Button, Card, cx, ErrorNote } from "../components/ui";
import { get, post } from "../lib/api";
import { useMe } from "../lib/me";

type State = { lecture: { id: string; status: string } | null; note: { id: string; status: string } | null; explain_back_done: boolean; teach_amma_done: boolean; quiz: boolean; circular_sent: boolean };

const STEPS: { key: string; title: string; story: string; open: { as: string; path: (s: State) => string; label: string }[] }[] = [
  { key: "lecture", title: "1 · The teacher teaches", story: "Ma'am clips on a mic and presses ON. She marks Arjun absent (home sick) and teaches in Tanglish; transcript + outline stream in.",
    open: [{ as: "teacher", path: (s) => (s.lecture ? `/teacher/live/${s.lecture.id}` : "/teacher"), label: "Teacher live screen" }] },
  { key: "bell", title: "2 · The bell rings", story: "End class. Bilingual notes are drafted from the transcript. Nothing reaches students yet.",
    open: [{ as: "teacher", path: (s) => (s.lecture ? `/teacher/lecture/${s.lecture.id}` : "/teacher"), label: "Draft review" }] },
  { key: "publish", title: "3 · Publish → catch-up", story: "One tap. Arjun gets notes + a Tamil voice summary + homework + a 3-question quiz; his Appa hears what was missed.",
    open: [{ as: "arjun_father", path: () => "/portal", label: "Arjun's family phone" }] },
  { key: "doubts", title: "4 · At home: I didn't get this", story: "Students revise at home and tap “I didn't get this” on the hypotenuse part, saying the doubt in Tanglish. Each gets an answer in their notes; the teacher sees “5 students: which side is the hypotenuse?” with that part of her lecture to replay.",
    open: [{ as: "kavya_mother", path: () => "/portal/notes", label: "Family phone: notes" }, { as: "teacher", path: () => "/teacher/dashboard", label: "Teacher: Doubts" }] },
  { key: "explain", title: "5 · Kavya explains it back", story: "In Tanglish. She gets a² + b² = c² right but misses that c is the hypotenuse, and a Revise box appears in her notes.",
    open: [{ as: "kavya", path: () => "/portal/explain", label: "Explain it back" }] },
  { key: "quiz", title: "6 · Quiz by voice → dashboard", story: "“Make 5 questions on Pythagoras, 2 easy and 3 hard.” Classmates take it; the dashboard reads “12 of 40 don't know which side is the hypotenuse”.",
    open: [{ as: "teacher", path: () => "/teacher/dashboard", label: "Dashboard" }] },
  { key: "circular", title: "7 · Principal's voice circular", story: "Spoken once; every parent gets it as a voice note in their own language (22 Indian languages + English).",
    open: [{ as: "principal", path: () => "/principal/circular", label: "Principal" }, { as: "rahul_mother", path: () => "/portal", label: "Hindi parent" }] },
  { key: "teach_amma", title: "8 · Teach Amma (evening)", story: "Kavya teaches the lesson to Amma; Amma gets a Tamil voice note with a question to ask; Kavya's gap lands in her notes.",
    open: [{ as: "kavya_mother", path: () => "/portal", label: "Amma's phone" }] },
];

export default function DemoController() {
  const { config } = useMe();
  const [state, setState] = useState<State | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [done, setDone] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => get<State>("/api/demo/state").then(setState).catch((e) => setErr(e.message)), []);
  useEffect(() => {
    void load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [load]);

  async function run(key: string) {
    setBusy(key);
    setErr(null);
    try {
      const r = await post<Record<string, unknown>>(`/api/demo/step/${key}`, key === "lecture" ? { seconds_per_segment: 1.4 } : undefined);
      setDone((d) => ({ ...d, [key]: summarize(key, r) }));
      await load();
    } catch (e) {
      setErr(`${key}: ${(e as Error).message}`);
    } finally {
      setBusy(null);
    }
  }

  async function reset() {
    if (!confirm("Reset all demo data?")) return;
    setBusy("reset");
    await post("/api/demo/reset");
    setDone({});
    await load();
    setBusy(null);
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <div className="flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2 font-extrabold"><img src="/icon.svg" className="size-7" alt="" /> NotesMate · Demo</Link>
        <Button variant="secondary" size="sm" onClick={reset} busy={busy === "reset"}><Replay size={15} /> Reset</Button>
      </div>
      <p className="mt-3 text-sm text-ink-soft">
        Each step runs the real pipeline from fixtures (mock speech in, everything else live). Do any step for real instead with the voice
        buttons on the persona screens. Open the persona links in separate tabs or phones.
      </p>
      <div className="mt-2 flex flex-wrap gap-2 text-xs">
        <Badge tone="sky">STT: {config?.stt_chain?.ta?.join(" → ")}</Badge>
        <Badge tone="sky">LLM: {config?.llm_provider}</Badge>
        <Badge tone="sky">TTS: {config?.tts_chain?.join(" → ")}</Badge>
      </div>
      {err && <div className="mt-3"><ErrorNote>{err}</ErrorNote></div>}
      <div className="mt-4 space-y-3">
        {STEPS.map((s) => {
          const ok = isDone(s.key, state) || !!done[s.key];
          return (
            <Card key={s.key} className={cx("p-4", ok && "border-leaf")}>
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 font-extrabold">{s.title} {ok && <Check size={16} className="text-leaf" />}</div>
                  <p className="mt-0.5 text-sm text-ink-soft">{s.story}</p>
                  {done[s.key] && <p className="mt-1 text-xs font-semibold text-leaf">{done[s.key]}</p>}
                  <div className="mt-2 flex flex-wrap gap-2">
                    {s.open.map((o) => (
                      <a key={o.label} href={`${state ? o.path(state) : "/"}?as=${o.as}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-full bg-paper-2 px-3 py-1 text-xs font-semibold hover:bg-line">
                        {o.label} <ChevronRight size={12} />
                      </a>
                    ))}
                  </div>
                </div>
                <Button variant={ok ? "secondary" : "accent"} onClick={() => run(s.key)} busy={busy === s.key} disabled={!!busy}>
                  <Sparkle size={16} /> Run
                </Button>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

function isDone(key: string, s: State | null): boolean {
  if (!s) return false;
  const st = s.lecture?.status;
  switch (key) {
    case "lecture": return !!s.lecture;
    case "bell": return st === "processing" || st === "draft" || st === "published";
    case "publish": return st === "published";
    case "explain": return s.explain_back_done;
    case "quiz": return s.quiz;
    case "circular": return s.circular_sent;
    case "teach_amma": return s.teach_amma_done;
    default: return false;
  }
}

function summarize(key: string, r: Record<string, any>): string {
  if (key === "lecture") return `Heard “${r.attendance_heard}” → ${r.absent?.length ?? 0} absent. Streaming 12 segments…`;
  if (key === "doubts") return `${r.doubts?.length} doubts · ${r.confusion?.clusters?.[0]?.label?.en ?? ""}`;
  if (key === "bell") return `Waiting for ${r.expected_segments} segments, then notes…`;
  if (key === "publish") return "Published. Catch-up running.";
  if (key === "explain") return `Missed: ${(r.misses ?? []).map((m: any) => m.key).join(", ")}`;
  if (key === "quiz") return `Heard “${r.heard}” · ${r.synthetic_attempts} classmates took it`;
  if (key === "circular") return `Sent to ${r.recipients} parents`;
  if (key === "teach_amma") return `Amma notified · gap: ${(r.misses ?? []).map((m: any) => m.key).join(", ")}`;
  return "done";
}

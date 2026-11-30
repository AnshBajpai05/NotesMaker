import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, Send } from "../../components/icons";
import { ProviderBadge } from "../../components/ProviderBadge";
import { PageTitle, Shell } from "../../components/Shell";
import { Badge, Button, Card, cx, ErrorNote, SectionTitle } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { get, post, postForm } from "../../lib/api";
import { pick, teacherClassLang } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import { useSSE } from "../../lib/sse";
import type { QuizView, TranscribeMeta } from "../../lib/types";

export default function QuizMaker() {
  const { me } = useMe();
  const [chapterId, setChapterId] = useState<string | null>(null);
  const [quiz, setQuiz] = useState<QuizView | null>(null);
  const [heard, setHeard] = useState<{ text: string; meta: TranscribeMeta | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const [past, setPast] = useState<QuizView[]>([]);

  useEffect(() => {
    if (!me?.section) return;
    get<{ chapters: { id: string }[] }>(`/api/sections/${me.section.id}`).then((s) => setChapterId(s.chapters[0]?.id ?? null));
    get<QuizView[]>("/api/teacher/quizzes").then(setPast);
  }, [me?.section]);
  useSSE([me?.section ? `section:${me.section.id}` : null], {
    quiz_attempt: (d) => quiz && d.quiz_id === quiz.id && get<QuizView>(`/api/quizzes/${quiz.id}`).then(setQuiz),
  });

  async function make(wav: Blob | null, fixture?: string, text?: string) {
    if (!me?.section || !chapterId) return;
    setBusy(true);
    setErr(null);
    try {
      const r = await postForm<{ heard: string; meta: TranscribeMeta | null; quiz: QuizView }>("/api/quizzes/voice",
        { section_id: me.section.id, chapter_id: chapterId, audio: wav, text: text ?? undefined, utterance_id: undefined }, { mockFixture: fixture });
      setQuiz(r.quiz);
      setHeard({ text: r.heard, meta: r.meta });
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function assign() {
    if (!quiz) return;
    const r = await post<{ quiz: QuizView }>(`/api/quizzes/${quiz.id}/assign`);
    setQuiz(r.quiz);
  }

  return (
    <Shell>
      <PageTitle title="Quiz by voice" sub="Say what you want. Get a ready quiz in Tamil and English." />
      {!quiz && (
        <Card className="p-6">
          <VoiceButton size="xl" maxMs={30000} lang="en" busy={busy} onAudio={(w, f) => make(w, f)} fixture="quiz_request"
            label="Hold and ask for a quiz" onText={(t) => make(null, undefined, t)} hint={'"Make 5 questions on Pythagoras, 2 easy and 3 hard, in Tamil and English"'} />
          <form className="mt-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) void make(null, undefined, typed); }}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="…or type it" className="h-11 flex-1 rounded-xl border border-line bg-paper px-3 text-sm" />
            <Button variant="secondary" type="submit" disabled={busy}>Make</Button>
          </form>
          {err && <div className="mt-3"><ErrorNote>{err}</ErrorNote></div>}
        </Card>
      )}

      {quiz && (
        <div className="animate-rise">
          {heard && (
            <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
              <span className="font-semibold">Heard:</span> <span className="italic">"{heard.text}"</span> <ProviderBadge meta={heard.meta} />
            </div>
          )}
          <Card className="p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-extrabold">{pick(quiz.title, "en")}</h2>
                <div className="text-sm text-ink-soft" lang={teacherClassLang()}>{pick(quiz.title, teacherClassLang())}</div>
              </div>
              {quiz.status === "assigned" ? <Badge tone="leaf">Assigned · {quiz.attempts_count} done</Badge> : <Badge tone="marigold">Preview</Badge>}
            </div>
            <ol className="mt-4 space-y-4">
              {quiz.questions.map((q, i) => (
                <li key={q.id} className="rounded-xl border border-line p-3">
                  <div className="flex items-center gap-2">
                    <span className="grid size-6 place-items-center rounded-full bg-ink text-[11px] font-bold text-white">{i + 1}</span>
                    <Badge tone={q.difficulty === "hard" ? "coral" : q.difficulty === "medium" ? "marigold" : "leaf"}>{q.difficulty}</Badge>
                  </div>
                  <p className="mt-2 font-semibold">{pick(q.prompt, "en")}</p>
                  <p className="text-[14px] text-ink-soft" lang={teacherClassLang()}>{pick(q.prompt, teacherClassLang())}</p>
                  <div className="mt-2 grid gap-1.5 sm:grid-cols-2">
                    {q.options.map((o, oi) => (
                      <div key={oi} className={cx("rounded-lg px-3 py-1.5 text-sm", oi === q.answer_index ? "bg-leaf-soft font-bold text-leaf" : "bg-paper-2")}>
                        {oi === q.answer_index && <Check size={13} className="mr-1 inline" />}{pick(o, "en")} <span className="opacity-70" lang={teacherClassLang()}>· {pick(o, teacherClassLang())}</span>
                      </div>
                    ))}
                  </div>
                </li>
              ))}
            </ol>
            <div className="mt-4 flex flex-wrap gap-2">
              {quiz.status !== "assigned" ? (
                <Button size="lg" onClick={assign}><Send size={18} /> Assign to Class {me?.section?.name}</Button>
              ) : (
                <Link to="/teacher/dashboard"><Button size="lg">See understanding</Button></Link>
              )}
              <Button variant="secondary" size="lg" onClick={() => { setQuiz(null); setHeard(null); }}>New quiz</Button>
            </div>
          </Card>
        </div>
      )}

      {past.length > 0 && !quiz && (
        <>
          <SectionTitle>Recent quizzes</SectionTitle>
          <div className="space-y-2">
            {past.map((q) => (
              <Card key={q.id} className="flex cursor-pointer items-center justify-between p-3" onClick={() => setQuiz(q)}>
                <div className="font-semibold">{pick(q.title, "en")}</div>
                <Badge tone={q.status === "assigned" ? "leaf" : "muted"}>{q.status === "assigned" ? `${q.attempts_count} done` : "draft"}</Badge>
              </Card>
            ))}
          </div>
        </>
      )}
    </Shell>
  );
}

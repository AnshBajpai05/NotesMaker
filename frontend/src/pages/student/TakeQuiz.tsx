import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Check, ChevronLeft, Speaker, X } from "../../components/icons";
import { Shell } from "../../components/Shell";
import { Button, Card, cx, Spinner } from "../../components/ui";
import { get, post } from "../../lib/api";
import { pick, SPEECH_LANG, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { QuizView } from "../../lib/types";

export default function TakeQuiz() {
  const { id = "" } = useParams();
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [quiz, setQuiz] = useState<QuizView | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);

  useEffect(() => void get<QuizView>(`/api/quizzes/${id}`).then(setQuiz), [id]);

  async function submit() {
    if (!quiz) return;
    setBusy(true);
    const r = await post<{ quiz: QuizView }>(`/api/quizzes/${id}/attempts`, { answers: Object.entries(answers).map(([question_id, chosen_index]) => ({ question_id, chosen_index })) });
    setQuiz(r.quiz);
    setBusy(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function readAloud(text: string) {
    const u = new SpeechSynthesisUtterance(text);
    if (SPEECH_LANG[lang]) u.lang = SPEECH_LANG[lang];
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  }

  if (!quiz) return <Shell><div className="grid place-items-center py-20"><Spinner /></div></Shell>;
  const done = quiz.attempt;
  const chosenFor = (qid: string) => (done ? done.answers.find((a) => a.question_id === qid)?.chosen_index : answers[qid]);

  return (
    <Shell>
      <Link to="/portal" className="mb-2 inline-flex items-center gap-1 text-sm font-semibold text-ink-soft"><ChevronLeft size={16} /> Home</Link>
      <h1 className="text-2xl font-extrabold" lang={lang}>{pick(quiz.title, lang)}</h1>
      {done && (
        <Card className="mt-3 animate-pop bg-ink p-5 text-white">
          <div className="text-4xl font-extrabold">{done.score}/{done.total}</div>
          <div className="text-sm opacity-80">{done.score === done.total ? "Perfect!" : `Anything you missed is now a "${ui("revise_this", lang)}" box in your notes.`}</div>
        </Card>
      )}
      <div className="mt-4 space-y-4">
        {quiz.questions.map((q, i) => {
          const chosen = chosenFor(q.id);
          return (
            <Card key={q.id} className="p-4">
              <div className="flex items-start gap-2">
                <span className="grid size-7 shrink-0 place-items-center rounded-full bg-ink text-xs font-bold text-white">{i + 1}</span>
                <p className="flex-1 text-[16px] font-semibold" lang={lang}>{pick(q.prompt, lang)}</p>
                <button className="rounded-full p-1.5 text-ink-soft hover:bg-ink/5" onClick={() => readAloud(pick(q.prompt, lang))} aria-label={ui("read_aloud", lang)}><Speaker size={18} /></button>
              </div>
              {lang !== "en" && <p className="ml-9 text-[13px] text-ink-soft">{pick(q.prompt, "en")}</p>}
              <div className="mt-3 grid gap-2">
                {q.options.map((o, oi) => {
                  const correct = done && oi === q.answer_index;
                  const wrong = done && chosen === oi && oi !== q.answer_index;
                  return (
                    <button key={oi} disabled={!!done} onClick={() => setAnswers((a) => ({ ...a, [q.id]: oi }))}
                      className={cx("flex min-h-12 items-center gap-2 rounded-xl px-4 py-2 text-left text-[15px] font-semibold ring-1 transition",
                        correct ? "bg-leaf-soft text-leaf ring-leaf" : wrong ? "bg-coral-soft text-coral ring-coral" : chosen === oi ? "bg-ink text-white ring-ink" : "bg-white ring-line")}>
                      {correct ? <Check size={18} /> : wrong ? <X size={18} /> : null}
                      <span lang={lang}>{pick(o, lang)}</span>
                    </button>
                  );
                })}
              </div>
              {done && q.explanation && <p className="mt-2 rounded-lg bg-paper-2 p-2 text-sm" lang={lang}>{pick(q.explanation, lang)}</p>}
            </Card>
          );
        })}
      </div>
      {!done && (
        <Button size="lg" className="mt-4 w-full" busy={busy} disabled={Object.keys(answers).length < quiz.questions.length} onClick={submit}>
          {ui("submit", lang)}
        </Button>
      )}
    </Shell>
  );
}

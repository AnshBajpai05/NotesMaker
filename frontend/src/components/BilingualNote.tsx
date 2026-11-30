import katex from "katex";
import { useMemo, useState } from "react";
import { post } from "../lib/api";
import { LANG_LABEL, mmss, pick, speakWithPhone, ui } from "../lib/i18n";
import type { NotePoint, NotesDoc, ReviseItem } from "../lib/types";
import { Check, Replay, Speaker, Sparkle } from "./icons";
import { cx, Spinner } from "./ui";

export function Formula({ latex, block = true }: { latex: string; block?: boolean }) {
  const html = useMemo(() => {
    try {
      return katex.renderToString(latex, { throwOnError: false, displayMode: block });
    } catch {
      return latex;
    }
  }, [latex, block]);
  return <span dangerouslySetInnerHTML={{ __html: html }} />;
}

/** Renders inline math like a² + b² = c² written with ^2 in note text. */
function Rich({ text }: { text: string }) {
  return <>{text}</>;
}

async function speak(text: string, lang: string) {
  try {
    const r = await post<{ url: string | null }>("/api/tts", { text, lang });
    if (r.url) {
      await new Audio(r.url).play();
      return;
    }
  } catch {
    /* fall back to the phone's voice */
  }
  speakWithPhone(text, lang);
}

function ReadAloud({ text, lang }: { text: string; lang: string }) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      className="no-print grid size-8 shrink-0 place-items-center rounded-full text-ink-soft hover:bg-ink/5"
      aria-label={ui("read_aloud", lang)}
      onClick={async () => {
        setBusy(true);
        await speak(text, lang);
        setBusy(false);
      }}
    >
      {busy ? <Spinner className="size-3.5" /> : <Speaker size={16} />}
    </button>
  );
}

export function ReviseBox({ item, lang: uiLang, onResolve }: { item: ReviseItem; lang: string; onResolve?: (id: string) => void }) {
  const resolved = !!item.resolved_at;
  const lang = item.text[uiLang] ? uiLang : "en"; // text language may differ from the UI language
  return (
    <div className={cx("animate-pop rounded-xl border-l-4 p-3", resolved ? "border-leaf bg-leaf-soft/60" : "border-marigold bg-marigold-soft")}>
      <div className="flex items-start gap-2">
        <Sparkle size={16} className={cx("mt-0.5 shrink-0", resolved ? "text-leaf" : "text-[#b86e00]")} />
        <div className="min-w-0 flex-1">
          <div className={cx("text-xs font-bold uppercase tracking-wide", resolved ? "text-leaf" : "text-[#9a5b00]")}>{pick(item.title, uiLang) || ui("revise_this", uiLang)}</div>
          <p className="mt-1 text-[15px] leading-relaxed" lang={lang}>{pick(item.text, lang)}</p>
          {lang !== "en" && item.text.en && <p className="mt-1 text-[13px] text-ink-soft" lang="en">{item.text.en}</p>}
        </div>
        <ReadAloud text={pick(item.text, lang)} lang={lang} />
      </div>
      {onResolve && !resolved && (
        <button onClick={() => onResolve(item.id)} className="no-print mt-2 inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-xs font-semibold text-ink shadow-sm">
          <Check size={13} /> {ui("got_it", uiLang)}
        </button>
      )}
    </div>
  );
}

type Props = {
  doc: NotesDoc;
  lang: string;
  revise?: ReviseItem[];
  onResolve?: (id: string) => void;
  numbered?: boolean;
  selectedPoint?: string | null;
  onSelectPoint?: (id: string) => void;
  highlight?: Set<string>;
  onReplay?: (p: NotePoint) => void;
  canReplay?: boolean;
  /** "I didn't get this" on a point (asked at home; pinned to that moment of the lecture) */
  onDoubt?: (p: NotePoint) => void;
};

export function BilingualNote({ doc, lang: uiLang, revise = [], onResolve, numbered, selectedPoint, onSelectPoint, highlight, onReplay, canReplay, onDoubt }: Props) {
  // The notes may not be in the family's language yet (translated on first open when an AI key is set).
  // Then show them in English (or the class language) with the right script direction, and say so.
  const available = doc.langs?.length ? doc.langs : ["en"];
  const lang = available.includes(uiLang) ? uiLang : available.includes("en") ? "en" : available[0];
  const missing = lang !== uiLang;
  const second = lang === "en" ? (available.find((l) => l !== "en") ?? "en") : "en";
  const [view, setView] = useState<"both" | "primary" | "second">("both");
  const byPoint = useMemo(() => {
    const m = new Map<string, ReviseItem[]>();
    revise.forEach((r) => r.point_id && m.set(r.point_id, [...(m.get(r.point_id) ?? []), r]));
    return m;
  }, [revise]);
  const loose = revise.filter((r) => !r.point_id);
  const showP = view !== "second";
  const showS = view !== "primary" && second !== lang;
  let n = 0;

  const Text = ({ ml, big }: { ml: Record<string, string>; big?: boolean }) => (
    <div className={cx("grid gap-x-6 gap-y-1", showP && showS && "md:grid-cols-2")}>
      {showP && <p lang={lang} className={cx(big ? "text-[16px]" : "text-[15px]", "leading-relaxed text-ink")}><Rich text={pick(ml, lang)} /></p>}
      {showS && <p lang={second} className="text-[14px] leading-relaxed text-ink-soft md:text-[15px]"><Rich text={pick(ml, second)} /></p>}
    </div>
  );

  return (
    <div>
      {missing && (
        <div className="no-print mb-3 rounded-xl bg-sky px-3 py-2 text-xs font-semibold text-ink-2">
          🌐 <span lang={uiLang}>{LANG_LABEL[uiLang] ?? uiLang}</span>: not translated yet · showing {LANG_LABEL[lang] ?? lang}
        </div>
      )}
      <div className="no-print mb-3 flex items-center gap-1 rounded-full bg-paper-2 p-1 text-xs font-semibold">
        {([["both", `${LANG_LABEL[lang]} + ${LANG_LABEL[second]}`], ["primary", LANG_LABEL[lang]], ["second", LANG_LABEL[second]]] as const).map(([k, label]) =>
          (k !== "both" || second !== lang) && (
            <button key={k} onClick={() => setView(k)} className={cx("flex-1 rounded-full px-3 py-1.5", view === k ? "bg-white shadow-sm" : "text-ink-soft")}>
              {label}
            </button>
          ),
        )}
      </div>

      {doc.sections.map((sec, si) => (
        <section key={si} className="mb-6">
          <h3 className="mb-2 flex items-baseline gap-2 border-b-2 border-ink/10 pb-1 text-lg font-bold">
            <span className="text-marigold">{si + 1}.</span>
            <span lang={lang}>{pick(sec.heading, view === "second" ? second : lang)}</span>
          </h3>
          <ul className="space-y-3">
            {sec.points.map((p) => {
              n += 1;
              const items = byPoint.get(p.id) ?? [];
              const sel = selectedPoint === p.id;
              return (
                <li key={p.id} className={cx("rounded-xl p-2 transition", sel && "bg-sky ring-2 ring-ink-2", highlight?.has(p.id) && "bg-marigold-soft/60")}>
                  <div className="flex items-start gap-2" onClick={onSelectPoint ? () => onSelectPoint(p.id) : undefined}>
                    {numbered ? (
                      <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-ink text-[11px] font-bold text-white">{n}</span>
                    ) : (
                      <span className="mt-2.5 size-1.5 shrink-0 rounded-full bg-marigold" />
                    )}
                    <div className="min-w-0 flex-1">
                      <Text ml={p.text} />
                      <div className="no-print mt-1.5 flex flex-wrap gap-1.5">
                        {p.source_start_ms !== null && (
                          <button
                            disabled={!canReplay || !onReplay}
                            onClick={(e) => {
                              e.stopPropagation();
                              onReplay?.(p);
                            }}
                            className={cx("inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-bold", canReplay ? "bg-sky text-ink-2" : "bg-paper-2 text-ink-soft")}
                            title={canReplay ? "Play this moment of the class" : "From this moment of the class"}
                          >
                            {canReplay ? <Replay size={12} /> : null} <span lang={uiLang}>{canReplay ? `${ui("play_this_part", uiLang)} · ` : ""}</span>{mmss(p.source_start_ms)}
                          </button>
                        )}
                        {onDoubt && (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              onDoubt(p);
                            }}
                            className="inline-flex items-center gap-1 rounded-full bg-coral-soft px-3 py-1.5 text-xs font-bold text-coral"
                          >
                            🙋 <span lang={uiLang}>{ui("didnt_get_this", uiLang)}</span>
                          </button>
                        )}
                      </div>
                    </div>
                    <ReadAloud text={pick(p.text, view === "second" ? second : lang)} lang={view === "second" ? second : lang} />
                  </div>
                  {items.length > 0 && (
                    <div className="mt-2 space-y-2 pl-6">
                      {items.map((r) => <ReviseBox key={r.id} item={r} lang={lang} onResolve={onResolve} />)}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      ))}

      {doc.formulas.length > 0 && (
        <section className="mb-6">
          <h3 className="mb-2 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-soft">{ui("formulas", lang)}</h3>
          <div className="space-y-2">
            {doc.formulas.map((f, i) => (
              <div key={i} className="flex items-center gap-3 rounded-xl border border-line bg-white px-4 py-2">
                <div className="flex-1 overflow-x-auto"><Formula latex={f.latex} /></div>
                <ReadAloud text={pick(f.spoken, lang)} lang={lang} />
              </div>
            ))}
          </div>
        </section>
      )}

      {doc.key_terms.length > 0 && (
        <section className="mb-6">
          <h3 className="mb-2 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-soft">{ui("key_terms", lang)}</h3>
          <div className="grid gap-2 sm:grid-cols-2">
            {doc.key_terms.map((k, i) => (
              <div key={i} className="rounded-xl bg-paper-2 px-3 py-2">
                <div className="font-bold">
                  <span lang={lang}>{pick(k.term, lang)}</span>
                  {second !== lang && <span className="ml-2 text-sm font-semibold text-ink-soft">{pick(k.term, second)}</span>}
                </div>
                <div className="text-[13px] text-ink-soft" lang={lang}>{pick(k.definition, lang)}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {doc.homework?.present && (
        <section className="mb-6 rounded-xl border-2 border-dashed border-ink/20 p-3">
          <div className="text-[13px] font-bold uppercase tracking-[0.08em] text-ink-soft">{ui("homework", lang)}</div>
          <Text ml={doc.homework.text} big />
        </section>
      )}

      {loose.length > 0 && <div className="space-y-2">{loose.map((r) => <ReviseBox key={r.id} item={r} lang={lang} onResolve={onResolve} />)}</div>}
    </div>
  );
}

import { Link } from "react-router-dom";
import { AudioPlayer } from "../../components/AudioPlayer";
import { Alert, Check, Sparkle, X } from "../../components/icons";
import { ProviderBadge } from "../../components/ProviderBadge";
import { Card } from "../../components/ui";
import { pick, ui } from "../../lib/i18n";
import type { GradeResult } from "../../lib/types";

/** Result card shared by Explain it back and Teach Amma. */
export function GradeCard({ result, lang }: { result: GradeResult; lang: string }) {
  const noteId = result.revise_items.find((r) => r.note_id)?.note_id ?? result.note_id;
  return (
    <div className="animate-rise space-y-3">
      <Card className="p-4">
        <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-ink-soft">
          <span className="font-semibold">{ui("heard", lang)}:</span> <ProviderBadge meta={result.meta} />
        </div>
        <p className="text-[15px] italic text-ink-soft" lang={lang}>"{result.heard}"</p>
      </Card>
      <Card className="p-4">
        {result.hits.length > 0 && (
          <div>
            <div className="text-xs font-bold uppercase tracking-widest text-leaf">{ui("you_got", lang)}</div>
            <ul className="mt-1 space-y-1">
              {result.hits.map((h) => (
                <li key={h.key} className="flex items-start gap-2 text-[15px]"><Check size={18} className="mt-0.5 shrink-0 text-leaf" /><span lang={lang}>{pick(h.label, lang)}</span></li>
              ))}
            </ul>
          </div>
        )}
        {result.misses.length > 0 && (
          <div className="mt-3">
            <div className="text-xs font-bold uppercase tracking-widest text-coral">{ui("you_missed", lang)}</div>
            <ul className="mt-1 space-y-1">
              {result.misses.map((m) => (
                <li key={m.key} className="flex items-start gap-2 text-[15px] font-semibold"><X size={18} className="mt-0.5 shrink-0 text-coral" /><span lang={lang}>{pick(m.label, lang)}</span></li>
              ))}
            </ul>
          </div>
        )}
        {result.misconceptions.map((mc, i) => (
          <div key={i} className="mt-3 flex items-start gap-2 rounded-xl bg-coral-soft p-3 text-sm text-coral">
            <Alert size={18} className="shrink-0" /><span><b>"{mc.said}"</b> · <span lang={lang}>{pick(mc.why_wrong, lang)}</span></span>
          </div>
        ))}
        <div className="mt-4 rounded-xl bg-paper-2 p-3">
          <AudioPlayer url={result.feedback_audio_url} text={result.spoken_text} lang={lang} label={pick({ en: "Listen to your feedback", ta: "உன் கருத்தைக் கேள்", hi: "अपनी प्रतिक्रिया सुनें" }, lang)} />
          <p className="mt-2 text-[15px] leading-relaxed" lang={lang}>{pick(result.feedback, lang)}</p>
        </div>
        <div className="mt-3 rounded-xl border-l-4 border-ink-2 bg-sky p-3">
          <div className="text-xs font-bold uppercase tracking-widest text-ink-2">{ui("follow_up", lang)}</div>
          <p className="mt-1 text-[15px] font-semibold" lang={lang}>{pick(result.follow_up_question, lang)}</p>
        </div>
      </Card>
      {result.revise_items.length > 0 && noteId && (
        <Link to={`/portal/notes/${noteId}`} className="flex items-center gap-3 rounded-2xl bg-marigold-soft p-4 font-bold text-[#9a5b00] ring-1 ring-marigold">
          <Sparkle size={20} />
          <span className="flex-1" lang={lang}>{ui("added_to_notes", lang)}: {result.revise_items.length} "{ui("revise_this", lang)}"</span>
          <span>→</span>
        </Link>
      )}
    </div>
  );
}

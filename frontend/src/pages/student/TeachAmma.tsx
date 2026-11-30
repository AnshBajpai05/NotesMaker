import { useState } from "react";
import { Heart } from "../../components/icons";
import { PageTitle, Shell } from "../../components/Shell";
import { Card, ErrorNote } from "../../components/ui";
import { VoiceButton } from "../../components/VoiceButton";
import { postForm } from "../../lib/api";
import { pick, ui } from "../../lib/i18n";
import { useMe } from "../../lib/me";
import type { GradeResult, ML } from "../../lib/types";
import { GradeCard } from "./GradeCard";

const T: Record<string, ML> = {
  title: { en: "Teach Amma", ta: "அம்மாவுக்குக் கற்றுக்கொடு", hi: "माँ को सिखाओ" },
  intro: {
    en: "Sit with Amma or Appa and explain today's lesson out loud, in Tamil or any mix. I'll listen, tell you what you missed, and send Amma a voice note with a question to ask you.",
    ta: "அம்மா அல்லது அப்பாவுடன் உட்கார்ந்து இன்றைய பாடத்தைச் சத்தமாக விளக்கு, தமிழிலோ கலந்தோ. நான் கேட்டு, நீ விட்டதைச் சொல்வேன்; அம்மாவுக்கு உன்னிடம் கேட்க ஒரு கேள்வியுடன் குரல் செய்தி அனுப்புவேன்.",
    hi: "माँ या पापा के साथ बैठकर आज का पाठ बोलकर समझाओ। मैं सुनूँगा, बताऊँगा क्या छूटा, और माँ को एक सवाल के साथ आवाज़ संदेश भेजूँगा।",
  },
  sent: { en: "Amma got a voice note", ta: "அம்மாவுக்குக் குரல் செய்தி சென்றது", hi: "माँ को आवाज़ संदेश भेजा गया" },
};

export default function TeachAmma() {
  const { me } = useMe();
  const lang = me?.lang ?? "ta";
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<GradeResult | null>(null);

  async function onAudio(wav: Blob | null, fixture?: string, text?: string) {
    setBusy(true);
    setErr(null);
    try {
      setResult(await postForm<GradeResult>("/api/teach-amma", { audio: wav, text }, { mockFixture: fixture }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell>
      <PageTitle title={<span lang={lang}>{ui("tell_what_you_learnt", lang)}</span>} sub={<span lang={lang}>👩‍👧 {pick(T.title, lang)}</span>} />
      {!result && (
        <Card className="overflow-hidden">
          <div className="flex items-center gap-3 bg-leaf p-5 text-white">
            <Heart size={28} />
            <p className="text-[15px] leading-relaxed" lang={lang}>{pick(T.intro, lang)}</p>
          </div>
          <div className="p-6">
            <VoiceButton size="xl" tone="ink" maxMs={330000} lang={lang} busy={busy} onAudio={onAudio} fixture="teach_amma_kavya" hint="Up to 5 minutes" onText={(t) => onAudio(null, undefined, t)} />
            {err && <ErrorNote>{err}</ErrorNote>}
          </div>
        </Card>
      )}
      {result && (
        <div className="space-y-3">
          {result.parents_notified && result.parents_notified.length > 0 && (
            <Card className="animate-pop border-leaf bg-leaf-soft p-4">
              <div className="font-extrabold text-leaf" lang={lang}>♥ {pick(T.sent, lang)}</div>
              <p className="mt-1 text-[15px]" lang={result.parents_notified[0].lang}>{pick(result.parent_summary, result.parents_notified[0].lang)}</p>
              <p className="mt-1 text-sm font-semibold" lang={result.parents_notified[0].lang}>{pick(result.question_for_child, result.parents_notified[0].lang)}</p>
            </Card>
          )}
          <GradeCard result={result} lang={lang} />
        </div>
      )}
    </Shell>
  );
}

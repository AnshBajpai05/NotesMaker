import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ProviderBadge } from "../components/ProviderBadge";
import { Badge, Card, ErrorNote } from "../components/ui";
import { VoiceButton } from "../components/VoiceButton";
import { get, postForm } from "../lib/api";
import { useMe } from "../lib/me";
import type { Transcribed } from "../lib/types";

type Debug = {
  chains: Record<string, string[]>;
  wispr_configured: boolean;
  wispr_last_auth_error: string | null;
  voice: { id: string; purpose: string; provider: string | null; lang_requested: string[]; detected_language: string | null; audio_ms: number; provider_latency_ms: number | null; roundtrip_ms: number | null; fallback_used: boolean; error: string | null; created_at: string; attempts: { provider: string; status: string; reason?: string | null }[] }[];
  llm: { prompt: string; provider: string; model: string | null; latency_ms: number; ok: boolean; fell_back_to_mock: boolean; error: string; created_at: string }[];
};
type Purposes = Record<string, { max_ms: number; roles: string[] }>;

/** /dev/voice: scratch page for the voice core + the observability log (plan §3.10). */
export default function VoiceLab() {
  const { me } = useMe();
  const [purposes, setPurposes] = useState<Purposes>({});
  const [purpose, setPurpose] = useState("assistant");
  const [res, setRes] = useState<Transcribed | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [debug, setDebug] = useState<Debug | null>(null);
  const loadDebug = useCallback(() => get<Debug>("/api/debug/voice").then(setDebug).catch(() => {}), []);

  useEffect(() => {
    get<Purposes>("/api/voice/purposes").then((p) => {
      setPurposes(p);
      const mine = Object.entries(p).find(([, v]) => me && v.roles.includes(me.role));
      if (mine) setPurpose(mine[0]);
    });
    void loadDebug();
  }, [me, loadDebug]);

  async function onAudio(wav: Blob | null, fixture?: string) {
    setBusy(true);
    setErr(null);
    try {
      setRes(await postForm<Transcribed>("/api/voice/transcribe", { audio: wav, purpose }, { mockFixture: fixture }));
      void loadDebug();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const allowed = Object.entries(purposes).filter(([, v]) => !me || v.roles.includes(me.role));
  return (
    <div className="mx-auto max-w-5xl px-4 py-6">
      <Link to="/" className="font-extrabold">← NotesMate</Link>
      <h1 className="mt-3 text-2xl font-extrabold">Voice lab</h1>
      <p className="text-sm text-ink-soft">Everything goes browser → our backend → provider chain. The Wispr key never reaches this page.</p>
      {!me && <ErrorNote>Pick a persona on the home page first.</ErrorNote>}
      {me && (
        <Card className="mt-4 p-5">
          <label className="text-sm font-semibold">Purpose (as {me.first_name}, {me.role})</label>
          <select value={purpose} onChange={(e) => setPurpose(e.target.value)} className="mt-1 h-11 w-full rounded-xl border border-line bg-white px-3">
            {allowed.map(([k, v]) => <option key={k} value={k}>{k} · max {Math.round(v.max_ms / 1000)} s</option>)}
          </select>
          <div className="mt-5">
            <VoiceButton maxMs={purposes[purpose]?.max_ms ?? 30000} lang={me.lang} busy={busy} onAudio={onAudio} />
          </div>
          {err && <ErrorNote>{err}</ErrorNote>}
          {res && (
            <div className="mt-4 animate-rise rounded-xl bg-paper-2 p-4">
              <div className="flex flex-wrap gap-2"><ProviderBadge meta={res.meta} /><Badge tone="muted">asked {res.meta.language_requested.join(",")}</Badge><Badge tone="muted">detected {res.detected_language}</Badge><Badge tone="muted">{(res.meta.audio_ms / 1000).toFixed(1)} s audio</Badge><Badge tone="muted">round trip {res.roundtrip_ms} ms</Badge></div>
              <p className="mt-2 text-lg">{res.text}</p>
              {res.meta.quality_warning && <p className="mt-1 text-xs text-coral">quality: {res.meta.quality_warning}</p>}
            </div>
          )}
        </Card>
      )}
      {debug && (
        <>
          <h2 className="mt-8 text-lg font-extrabold">Voice log</h2>
          <div className="mt-1 flex flex-wrap gap-2 text-xs">
            {Object.entries(debug.chains).map(([l, c]) => <Badge key={l} tone="sky">{l}: {c.join(" → ")}</Badge>)}
            <Badge tone={debug.wispr_configured ? "leaf" : "muted"}>Wispr key {debug.wispr_configured ? "configured" : "not set"}</Badge>
            {debug.wispr_last_auth_error && <Badge tone="coral">Wispr: {debug.wispr_last_auth_error}</Badge>}
          </div>
          <Card className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-xs">
              <thead className="bg-paper-2 text-ink-soft"><tr>{["time", "purpose", "provider", "asked", "detected", "audio", "provider ms", "round trip", "fallback", "attempts"].map((h) => <th key={h} className="px-2 py-1.5">{h}</th>)}</tr></thead>
              <tbody>
                {debug.voice.map((v) => (
                  <tr key={v.id} className="border-t border-line">
                    <td className="px-2 py-1">{new Date(v.created_at).toLocaleTimeString()}</td><td className="px-2">{v.purpose}</td><td className="px-2 font-bold">{v.provider ?? "✗"}</td>
                    <td className="px-2">{v.lang_requested.join(",")}</td><td className="px-2">{v.detected_language}</td><td className="px-2">{(v.audio_ms / 1000).toFixed(1)}s</td>
                    <td className="px-2">{v.provider_latency_ms ?? "–"}</td><td className="px-2">{v.roundtrip_ms}</td><td className="px-2">{v.fallback_used ? "yes" : ""}</td>
                    <td className="px-2 text-ink-soft">{v.attempts.map((a) => `${a.provider}:${a.status}`).join(" ")}{v.error ? ` · ${v.error.slice(0, 60)}` : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <h2 className="mt-6 text-lg font-extrabold">LLM log</h2>
          <Card className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[600px] text-left text-xs">
              <thead className="bg-paper-2 text-ink-soft"><tr>{["time", "prompt", "provider", "model", "ms", "ok", "note"].map((h) => <th key={h} className="px-2 py-1.5">{h}</th>)}</tr></thead>
              <tbody>
                {debug.llm.map((l, i) => (
                  <tr key={i} className="border-t border-line">
                    <td className="px-2 py-1">{new Date(l.created_at).toLocaleTimeString()}</td><td className="px-2">{l.prompt}</td><td className="px-2 font-bold">{l.provider}</td><td className="px-2">{l.model}</td>
                    <td className="px-2">{l.latency_ms}</td><td className="px-2">{l.ok ? "✓" : "✗"}</td><td className="px-2 text-ink-soft">{l.fell_back_to_mock ? "fell back to mock · " : ""}{l.error?.slice(0, 80)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}

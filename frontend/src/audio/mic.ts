import { floatToInt16, Resampler, TARGET_SR } from "./pcm";

export type MicHandle = {
  sampleRate: number;
  close: () => Promise<void>;
};

/**
 * Opens the mic and streams 16 kHz mono Int16 chunks to `onPcm`.
 * Tries an AudioContext at 16 kHz first (Chrome resamples the mic for us); falls back to the
 * device rate plus our own resampler. Uses an AudioWorklet, or ScriptProcessor on old browsers.
 */
const MIC_KEY = "nm_mic_device";

/** The teacher's chosen microphone (clip-on / Bluetooth / built-in), remembered on this device. */
export function savedMicId(): string | null {
  try {
    return localStorage.getItem(MIC_KEY);
  } catch {
    return null;
  }
}

export function saveMicId(id: string | null) {
  try {
    if (id) localStorage.setItem(MIC_KEY, id);
    else localStorage.removeItem(MIC_KEY);
  } catch {
    /* storage blocked */
  }
}

/** Audio inputs on this device. Labels only appear after mic permission was granted once. */
export async function listMics(): Promise<MediaDeviceInfo[]> {
  if (!navigator.mediaDevices?.enumerateDevices) return [];
  const all = await navigator.mediaDevices.enumerateDevices();
  return all.filter((d) => d.kind === "audioinput");
}

/** Prefer an external mic (wired clip-on, USB, Bluetooth) when one is plugged in and none was chosen. */
export async function preferredMicId(): Promise<string | null> {
  const saved = savedMicId();
  const mics = await listMics().catch(() => []);
  if (saved && mics.some((m) => m.deviceId === saved)) return saved;
  // Android names its built-in call mic "Headset earpiece" (tuned for a phone held to the ear: nearly deaf on a
  // table), so built-in labels never count as external.
  const builtIn = /earpiece|speakerphone|built-?in|internal|default|communications|iphone|ipad/i;
  const external = mics.find((m) => /headset|usb|bluetooth|wired|lav|clip|external|earphone|neckband|\bbt\b/i.test(m.label)
    && !builtIn.test(m.label) && m.deviceId !== "default");
  return external?.deviceId ?? null;
}

/** WebKit engines: every browser on iOS/iPadOS (Safari, Chrome, Edge...) and desktop Safari. */
function isWebKit(): boolean {
  const ua = navigator.userAgent;
  const iOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const safari = /safari/i.test(ua) && !/chrome|chromium|crios|fxios|edg|android/i.test(ua);
  return iOS || safari;
}

export async function openMic(onPcm: (pcm: Int16Array) => void, opts: { noiseSuppression?: boolean; deviceId?: string | null } = {}): Promise<MicHandle> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("This browser can't record audio. Open NotesMate in Chrome over https.");
  }
  const deviceId = opts.deviceId === undefined ? await preferredMicId() : opts.deviceId;
  const base = { channelCount: 1, echoCancellation: false, noiseSuppression: opts.noiseSuppression ?? true, autoGainControl: true };
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: deviceId ? { ...base, deviceId: { exact: deviceId } } : base });
  } catch (e) {
    if (!deviceId) throw e;
    stream = await navigator.mediaDevices.getUserMedia({ audio: base }); // chosen mic unplugged: use the default
  }
  let ctx: AudioContext | null = null;
  let source: MediaStreamAudioSourceNode;
  try {
    // iPhone/iPad browsers (all WebKit) and Safari give a SILENT stream, with no error, when the mic feeds an
    // AudioContext at a non-native rate. There we always take the device rate and resample ourselves.
    if (isWebKit()) throw new Error("use the native rate");
    ctx = new AudioContext({ sampleRate: TARGET_SR });
    source = ctx.createMediaStreamSource(stream);
  } catch {
    if (ctx) void ctx.close().catch(() => {});
    ctx = new AudioContext();
    source = ctx.createMediaStreamSource(stream);
  }
  if (ctx.state === "suspended") await ctx.resume();
  const resampler = new Resampler(ctx.sampleRate, TARGET_SR);
  const handle = (f: Float32Array) => onPcm(floatToInt16(resampler.process(f)));

  let node: AudioNode;
  let cleanupNode = () => {};
  if (ctx.audioWorklet) {
    await ctx.audioWorklet.addModule("/recorder-worklet.js");
    const w = new AudioWorkletNode(ctx, "recorder-worklet");
    w.port.onmessage = (e: MessageEvent<Float32Array>) => handle(e.data);
    node = w;
    cleanupNode = () => (w.port.onmessage = null);
  } else {
    const sp = ctx.createScriptProcessor(4096, 1, 1);
    sp.onaudioprocess = (e) => handle(new Float32Array(e.inputBuffer.getChannelData(0)));
    node = sp;
    cleanupNode = () => (sp.onaudioprocess = null);
  }
  // route through a muted gain so the graph keeps pulling audio without playing it back
  const mute = ctx.createGain();
  mute.gain.value = 0;
  source.connect(node);
  node.connect(mute);
  mute.connect(ctx.destination);

  return {
    sampleRate: ctx.sampleRate,
    close: async () => {
      cleanupNode();
      try {
        source.disconnect();
        node.disconnect();
      } catch {
        /* already disconnected */
      }
      stream.getTracks().forEach((t) => t.stop());
      await ctx.close().catch(() => {});
    },
  };
}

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
export async function openMic(onPcm: (pcm: Int16Array) => void, opts: { noiseSuppression?: boolean } = {}): Promise<MicHandle> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("This browser can't record audio. Open NotesMate in Chrome over https.");
  }
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: false, noiseSuppression: opts.noiseSuppression ?? true, autoGainControl: true },
  });
  let ctx: AudioContext;
  let source: MediaStreamAudioSourceNode;
  try {
    ctx = new AudioContext({ sampleRate: TARGET_SR });
    source = ctx.createMediaStreamSource(stream);
  } catch {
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

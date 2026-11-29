import { concatInt16, FRAME, rms, TARGET_SR } from "./pcm";

export type Segment = { seq: number; offsetMs: number; durationMs: number; pcm: Int16Array };

/**
 * Silence-aware lecture segmentation (plan §3.5), mirrored in backend/app/voice/audio.py::segment_pcm.
 * After at least `minS` seconds, cut at the first run of >= 300 ms (6 frames) below
 * max(0.01, 0.25 x median RMS of the last 30 s). Hard cut at `maxS`.
 * Offsets come from the sample count since Start (sample-accurate, not wall clock).
 */
export class Segmenter {
  private pending = new Int16Array(0);
  private frames: Int16Array[] = [];
  private frameRms: number[] = [];
  private quiet = 0;
  private seq = 0;
  private segStartSample = 0;
  private totalSamples = 0;
  private readonly minFrames: number;
  private readonly maxFrames: number;
  onLevel?: (rms: number) => void;

  constructor(private onSegment: (s: Segment) => void, minS = 45, maxS = 90, private silenceFrames = 6) {
    this.minFrames = Math.round(minS * 20);
    this.maxFrames = Math.round(maxS * 20);
  }

  push(chunk: Int16Array) {
    const data = new Int16Array(this.pending.length + chunk.length);
    data.set(this.pending);
    data.set(chunk, this.pending.length);
    let i = 0;
    for (; i + FRAME <= data.length; i += FRAME) this.frame(data.slice(i, i + FRAME));
    this.pending = data.slice(i);
  }

  private frame(f: Int16Array) {
    const r = rms(f);
    this.onLevel?.(r);
    this.frames.push(f);
    this.frameRms.push(r);
    this.totalSamples += f.length;
    const hist = this.frameRms.slice(-600);
    const sorted = [...hist].sort((a, b) => a - b);
    const median = sorted[Math.floor(sorted.length / 2)] ?? 0;
    const thr = Math.max(0.01, 0.25 * median);
    this.quiet = r < thr ? this.quiet + 1 : 0;
    const n = this.frames.length;
    if ((n >= this.minFrames && this.quiet >= this.silenceFrames) || n >= this.maxFrames) this.cut();
  }

  private cut() {
    if (!this.frames.length) return;
    const pcm = concatInt16(this.frames);
    this.onSegment({
      seq: this.seq++,
      offsetMs: Math.round((this.segStartSample / TARGET_SR) * 1000),
      durationMs: Math.round((pcm.length / TARGET_SR) * 1000),
      pcm,
    });
    this.segStartSample += pcm.length;
    this.frames = [];
    this.frameRms = this.frameRms.slice(-600);
    this.quiet = 0;
  }

  /** End class: flush the partial segment even if it's under the minimum. */
  flush(): number {
    if (this.pending.length) {
      this.frames.push(this.pending);
      this.totalSamples += this.pending.length;
      this.pending = new Int16Array(0);
    }
    this.cut();
    return this.seq;
  }

  get elapsedMs() {
    return Math.round((this.totalSamples / TARGET_SR) * 1000);
  }
  get count() {
    return this.seq;
  }
}

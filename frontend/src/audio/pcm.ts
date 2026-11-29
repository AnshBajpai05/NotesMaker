export const TARGET_SR = 16000;
export const FRAME = 800; // 50 ms at 16 kHz

/** Box-filtered linear resampler (48k/44.1k -> 16k). Stateful so chunk edges don't click. */
export class Resampler {
  private ratio: number;
  private carry: Float32Array = new Float32Array(0);
  private pos = 0;
  constructor(public readonly srcRate: number, public readonly dstRate = TARGET_SR) {
    this.ratio = srcRate / dstRate;
  }
  process(input: Float32Array): Float32Array {
    if (this.ratio === 1) return input;
    const data = new Float32Array(this.carry.length + input.length);
    data.set(this.carry);
    data.set(input, this.carry.length);
    const half = Math.max(1, Math.floor(this.ratio / 2));
    const out: number[] = [];
    let p = this.pos;
    while (p + half < data.length) {
      const c = Math.floor(p);
      let sum = 0;
      let n = 0;
      for (let k = c - half + 1; k <= c + half; k++) {
        if (k >= 0 && k < data.length) {
          sum += data[k];
          n++;
        }
      }
      out.push(n ? sum / n : 0);
      p += this.ratio;
    }
    const keepFrom = Math.max(0, Math.floor(p) - half);
    this.carry = data.slice(keepFrom);
    this.pos = p - keepFrom;
    return Float32Array.from(out);
  }
}

export function floatToInt16(x: Float32Array): Int16Array {
  const out = new Int16Array(x.length);
  for (let i = 0; i < x.length; i++) {
    const s = Math.max(-1, Math.min(1, x[i]));
    out[i] = s < 0 ? s * 32768 : s * 32767;
  }
  return out;
}

export function rms(x: Int16Array, start = 0, end = x.length): number {
  let sum = 0;
  const n = Math.max(1, end - start);
  for (let i = start; i < end; i++) {
    const v = x[i] / 32768;
    sum += v * v;
  }
  return Math.sqrt(sum / n);
}

export function concatInt16(chunks: Int16Array[]): Int16Array {
  const total = chunks.reduce((a, c) => a + c.length, 0);
  const out = new Int16Array(total);
  let o = 0;
  for (const c of chunks) {
    out.set(c, o);
    o += c.length;
  }
  return out;
}

import { TARGET_SR } from "./pcm";

/** 44-byte RIFF header + mono PCM16 -> Blob (what the backend and Wispr expect). */
export function encodeWav(pcm: Int16Array, sampleRate = TARGET_SR): Blob {
  const header = new ArrayBuffer(44);
  const v = new DataView(header);
  const dataLen = pcm.length * 2;
  const w = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF");
  v.setUint32(4, 36 + dataLen, true);
  w(8, "WAVE");
  w(12, "fmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); // PCM
  v.setUint16(22, 1, true); // mono
  v.setUint32(24, sampleRate, true);
  v.setUint32(28, sampleRate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  w(36, "data");
  v.setUint32(40, dataLen, true);
  // copy so the Blob owns a plain ArrayBuffer
  const body = new Int16Array(pcm.length);
  body.set(pcm);
  return new Blob([header, body.buffer], { type: "audio/wav" });
}

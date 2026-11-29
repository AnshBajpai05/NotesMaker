import { createStore, del, entries, set } from "idb-keyval";
import { authHeaders } from "../lib/api";

/** IndexedDB upload queue for lecture segments: survives reloads and airplane mode. */
const store = createStore("notesmate-audio", "segments");

export type QueuedSegment = {
  key: string;
  lectureId: string;
  seq: number;
  offsetMs: number;
  durationMs: number;
  wav: Blob;
  attempts: number;
};

type Listener = (pending: number) => void;
const listeners = new Set<Listener>();
let pendingCount = 0;
let running = false;
let wake: (() => void) | null = null;

function emit(n: number) {
  pendingCount = n;
  listeners.forEach((l) => l(n));
}

export function onPending(l: Listener) {
  listeners.add(l);
  l(pendingCount);
  return () => listeners.delete(l);
}

export async function enqueue(item: Omit<QueuedSegment, "key" | "attempts">) {
  const key = `${item.lectureId}:${String(item.seq).padStart(4, "0")}`;
  await set(key, { ...item, key, attempts: 0 }, store);
  emit((await entries(store)).length);
  wake?.();
  void run();
}

export async function pendingFor(lectureId: string): Promise<number> {
  return (await entries(store)).filter(([k]) => String(k).startsWith(`${lectureId}:`)).length;
}

async function upload(item: QueuedSegment): Promise<boolean> {
  const fd = new FormData();
  fd.append("seq", String(item.seq));
  fd.append("offset_ms", String(item.offsetMs));
  fd.append("duration_ms", String(item.durationMs));
  fd.append("audio", item.wav, `seg-${item.seq}.wav`);
  try {
    const r = await fetch(`/api/lectures/${item.lectureId}/segments`, { method: "POST", body: fd, headers: authHeaders() });
    if (r.ok) return true;
    if (r.status === 409 || r.status === 404) return true; // lecture closed/removed: drop it
    return false;
  } catch {
    return false;
  }
}

export async function run() {
  if (running) return;
  running = true;
  try {
    let delay = 1000;
    for (;;) {
      const items = (await entries<string, QueuedSegment>(store)).map(([, v]) => v).sort((a, b) => a.key.localeCompare(b.key));
      emit(items.length);
      if (!items.length) break;
      let failed = false;
      for (const item of items) {
        if (!navigator.onLine) {
          failed = true;
          break;
        }
        if (await upload(item)) {
          await del(item.key, store);
          emit(Math.max(0, pendingCount - 1));
          delay = 1000;
        } else {
          failed = true;
          await set(item.key, { ...item, attempts: item.attempts + 1 }, store);
          break;
        }
      }
      if (failed) {
        await new Promise<void>((res) => {
          const t = setTimeout(res, delay);
          wake = () => {
            clearTimeout(t);
            res();
          };
        });
        wake = null;
        delay = Math.min(delay * 2, 30000);
      }
    }
  } finally {
    running = false;
  }
}

window.addEventListener("online", () => {
  wake?.();
  void run();
});
void run();

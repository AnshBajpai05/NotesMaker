import { useState } from "react";
import { post } from "../lib/api";
import { speakWithPhone, ui } from "../lib/i18n";
import { LANGS } from "../lib/langs";
import { Speaker, X } from "./icons";
import { cx, Spinner } from "./ui";

/** Say a language's own name in its own voice (server voice, else the phone's). */
async function sayName(code: string, native: string) {
  try {
    const r = await post<{ url: string | null }>("/api/tts", { text: native, lang: code });
    if (r.url) {
      await new Audio(r.url).play();
      return;
    }
  } catch {
    /* fall back to the phone */
  }
  speakWithPhone(native, code);
}

/**
 * Full-screen language picker for people who may not read: big tiles in each language's own script,
 * each with a speaker that says the name. All 22 scheduled Indian languages + English.
 */
export function LanguagePicker({ value, onPick, onClose, title }: {
  value: string; onPick: (code: string) => void | Promise<void>; onClose?: () => void; title?: string;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [saying, setSaying] = useState<string | null>(null);
  const ordered = [...LANGS].sort((a, b) => a.tier - b.tier || a.name_en.localeCompare(b.name_en));
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-paper p-4 pb-10" role="dialog" aria-modal="true">
      <div className="mx-auto max-w-2xl">
        <div className="sticky top-0 z-10 -mx-4 mb-3 flex items-center gap-2 bg-paper/95 px-4 py-2 backdrop-blur">
          <h2 className="flex-1 text-xl font-extrabold">🌐 {title ?? ui("choose_language", value)}</h2>
          {onClose && <button onClick={onClose} className="rounded-full p-2 hover:bg-ink/5" aria-label="Close"><X /></button>}
        </div>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
          {ordered.map((l) => (
            <div key={l.code} className={cx("relative flex items-stretch overflow-hidden rounded-2xl border-2 bg-white", value === l.code ? "border-ink" : "border-line")}>
              <button
                onClick={async () => {
                  setBusy(l.code);
                  try {
                    await onPick(l.code);
                  } finally {
                    setBusy(null);
                  }
                }}
                className="flex min-h-[76px] flex-1 flex-col items-start justify-center px-3 py-2 text-left active:bg-paper-2"
                lang={l.code} dir={l.rtl ? "rtl" : undefined}
              >
                <span className="text-xl font-extrabold leading-tight">{l.native}</span>
                <span className="text-xs font-semibold text-ink-soft" dir="ltr">{l.name_en}{l.tier === 3 ? " · beta" : ""}</span>
                {busy === l.code && <Spinner className="absolute right-12 top-3 size-4" />}
              </button>
              <button
                onClick={async () => {
                  setSaying(l.code);
                  await sayName(l.code, l.native);
                  setSaying(null);
                }}
                className="grid w-11 shrink-0 place-items-center border-l border-line text-ink-soft active:bg-paper-2"
                aria-label={`Hear ${l.name_en}`}
              >
                {saying === l.code ? <Spinner className="size-4" /> : <Speaker size={20} />}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

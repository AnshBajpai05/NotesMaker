import { createContext, useCallback, useContext, useState, type ButtonHTMLAttributes, type ReactNode } from "react";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "accent" | "danger"; size?: "sm" | "md" | "lg"; busy?: boolean };

export function Button({ variant = "primary", size = "md", busy, className, children, disabled, ...rest }: BtnProps) {
  const v = {
    primary: "bg-ink text-white hover:bg-ink-2 shadow-sm",
    secondary: "bg-white text-ink border border-line hover:border-ink/30",
    ghost: "text-ink hover:bg-ink/5",
    accent: "bg-marigold text-ink hover:brightness-105 shadow-sm",
    danger: "bg-coral text-white hover:brightness-105",
  }[variant];
  const s = { sm: "h-9 px-3 text-sm rounded-lg", md: "h-11 px-4 text-[15px] rounded-xl", lg: "h-14 px-6 text-base rounded-2xl" }[size];
  return (
    <button
      className={cx("inline-flex items-center justify-center gap-2 font-semibold transition active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none", v, s, className)}
      disabled={disabled || busy}
      {...rest}
    >
      {busy && <Spinner className="size-4" />}
      {children}
    </button>
  );
}

export function Card({ className, children, ...rest }: { className?: string; children: ReactNode } & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cx("rounded-2xl border border-line bg-white shadow-[0_1px_0_rgba(30,42,90,0.04)]", className)} {...rest}>
      {children}
    </div>
  );
}

export function Badge({ tone = "ink", children, className }: { tone?: "ink" | "leaf" | "coral" | "marigold" | "muted" | "sky"; children: ReactNode; className?: string }) {
  const t = {
    ink: "bg-ink text-white",
    leaf: "bg-leaf-soft text-leaf",
    coral: "bg-coral-soft text-coral",
    marigold: "bg-marigold-soft text-[#9a5b00]",
    muted: "bg-paper-2 text-ink-soft",
    sky: "bg-sky text-ink-2",
  }[tone];
  return <span className={cx("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold", t, className)}>{children}</span>;
}

export function Spinner({ className }: { className?: string }) {
  return <span className={cx("inline-block animate-spin rounded-full border-2 border-current border-r-transparent", className ?? "size-5")} />;
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-2 mt-6 flex items-center justify-between">
      <h2 className="text-[13px] font-bold uppercase tracking-[0.08em] text-ink-soft">{children}</h2>
      {action}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-2xl border border-dashed border-line p-6 text-center text-sm text-ink-soft">{children}</div>;
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return <div className="rounded-xl bg-coral-soft px-3 py-2 text-sm font-medium text-coral">{children}</div>;
}

// ---- toasts ------------------------------------------------------------------------------------
type Toast = { id: number; title: string; body?: string; tone?: "ink" | "leaf" | "coral" };
const ToastCtx = createContext<(t: Omit<Toast, "id">) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const push = useCallback((t: Omit<Toast, "id">) => {
    const id = Date.now() + Math.random();
    setToasts((xs) => [...xs.slice(-2), { ...t, id }]);
    setTimeout(() => setToasts((xs) => xs.filter((x) => x.id !== id)), 4200);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 top-3 z-50 flex flex-col items-center gap-2 px-3">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={cx(
              "pointer-events-auto w-full max-w-sm animate-rise rounded-2xl px-4 py-3 text-white shadow-lg",
              t.tone === "leaf" ? "bg-leaf" : t.tone === "coral" ? "bg-coral" : "bg-ink",
            )}
          >
            <div className="text-sm font-bold">{t.title}</div>
            {t.body && <div className="mt-0.5 line-clamp-2 text-[13px] opacity-90">{t.body}</div>}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}
export const useToast = () => useContext(ToastCtx);

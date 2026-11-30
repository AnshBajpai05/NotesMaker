import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Lock, Phone, Sparkle, Users } from "../components/icons";
import { Button, cx, ErrorNote, Spinner } from "../components/ui";
import { get, post } from "../lib/api";
import { homePath, useMe } from "../lib/me";

type QuickAccount = { keyword: string; role: string; label: string; lang: string };
type DemoAccounts = { staff: { staff_id: string; name: string; role: string; subjects: string[] }[]; password: string; families: { phone: string; student: string; parent: string }[]; quick?: QuickAccount[] };

export default function Login() {
  const { me, loading, loginWithToken, config } = useMe();
  const navigate = useNavigate();
  const [tab, setTab] = useState<"family" | "staff">("family");
  const [demo, setDemo] = useState<DemoAccounts | null>(null);
  useEffect(() => {
    get<DemoAccounts>("/api/auth/demo-accounts").then(setDemo).catch(() => {});
  }, []);

  if (!loading && me) return <Navigate to={homePath(me.role)} replace />;

  async function done(token: string) {
    const m = await loginWithToken(token);
    navigate(homePath(m?.role));
  }

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden bg-ink p-12 text-white lg:flex lg:flex-col">
        <div className="pointer-events-none absolute -right-32 -top-32 size-[28rem] rounded-full bg-marigold/15 blur-3xl" />
        <div className="flex items-center gap-2 text-xl font-extrabold"><img src="/icon.svg" className="size-9" alt="" /> NotesMate</div>
        <div className="my-auto max-w-lg">
          <h1 className="text-5xl font-extrabold leading-[1.08] tracking-tight">
            The bell rings. <span className="text-marigold">The notes are already there.</span>
          </h1>
          <p className="mt-5 text-lg text-white/80">
            Teachers press one button and teach. NotesMate turns the period into notes in each family's language + English and
            sends them to every child, absent ones first, with a voice note for every parent, the moment the period ends.
          </p>
          <div className="mt-8 grid grid-cols-3 gap-3 text-sm">
            {[["Notes", "for every child, at the bell"], ["Voice notes", "for parents, in 22 Indian languages"], ["No reading needed", "big buttons, everything by voice"]].map(([a, b]) => (
              <div key={a} className="rounded-2xl bg-white/10 p-3"><div className="font-extrabold text-marigold">{a}</div><div className="text-white/75">{b}</div></div>
            ))}
          </div>
        </div>
        <div className="text-xs text-white/50">Built by voice with Wispr Flow · "India Runs on Voice"</div>
      </div>

      <div className="flex min-h-dvh flex-col items-center justify-center bg-paper px-5 py-10">
        <div className="w-full max-w-sm">
          <div className="mb-6 flex items-center gap-2 text-xl font-extrabold lg:hidden"><img src="/icon.svg" className="size-9" alt="" /> NotesMate</div>
          <h2 className="text-2xl font-extrabold tracking-tight">Log in to your school</h2>
          {config?.school_name && <p className="text-sm text-ink-soft">{config.school_name}</p>}

          <div className="mt-5 flex rounded-2xl bg-paper-2 p-1 text-sm font-bold">
            <button onClick={() => setTab("family")} className={cx("flex flex-1 items-center justify-center gap-2 rounded-xl py-2.5", tab === "family" ? "bg-white shadow-sm" : "text-ink-soft")}><Users size={16} /> Family</button>
            <button onClick={() => setTab("staff")} className={cx("flex flex-1 items-center justify-center gap-2 rounded-xl py-2.5", tab === "staff" ? "bg-white shadow-sm" : "text-ink-soft")}><Lock size={16} /> Teacher</button>
          </div>

          <div className="mt-4 rounded-3xl border border-line bg-white p-5 shadow-sm">
            {tab === "family" ? <FamilyLogin onDone={done} demo={demo} /> : <StaffLogin onDone={done} demo={demo} />}
          </div>

          {demo?.quick && demo.quick.length > 0 && <QuickLogin accounts={demo.quick} onDone={done} />}

          {config?.demo_mode && (
            <a href="/demo" className="mt-4 flex items-center justify-center gap-1 text-xs font-semibold text-ink-soft hover:text-ink"><Sparkle size={12} /> Demo controller</a>
          )}
        </div>
      </div>
    </div>
  );
}

/** Temporary judge shortcut (server: DEMO_MODE + DEMO_QUICK_LOGIN): log in by keyword, no OTP or password. */
function QuickLogin({ accounts, onDone }: { accounts: QuickAccount[]; onDone: (t: string) => Promise<void> }) {
  const [keyword, setKeyword] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  async function go(k = keyword) {
    if (!k.trim()) return;
    setBusy(k);
    setErr(null);
    try {
      const r = await post<{ token: string }>("/api/auth/demo-login", { keyword: k });
      await onDone(r.token);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(null);
    }
  }
  const families = accounts.filter((a) => a.role === "family");
  const staff = accounts.filter((a) => a.role !== "family");
  const chip = (a: QuickAccount) => (
    <button type="button" key={a.keyword} onClick={() => void go(a.keyword)} disabled={!!busy}
      className="flex w-full items-center gap-2 rounded-xl bg-white px-3 py-2.5 text-left ring-1 ring-marigold/40 transition hover:ring-marigold active:scale-[0.99] disabled:opacity-60">
      <code className="shrink-0 rounded-lg bg-ink px-2 py-1 text-xs font-bold text-marigold">{a.keyword}</code>
      <span className="min-w-0 flex-1 truncate text-xs font-semibold text-ink-soft">{a.label}</span>
      {busy === a.keyword && <Spinner className="size-4" />}
    </button>
  );
  return (
    <div className="mt-4 rounded-3xl border-2 border-dashed border-marigold bg-marigold-soft/60 p-4">
      <div className="flex items-center gap-2 text-sm font-extrabold"><Sparkle size={15} /> Demo shortcuts · no OTP</div>
      <p className="mt-0.5 text-xs text-ink-soft">Temporary, for judges. Type a keyword or tap one. OTP login above still works.</p>
      <form onSubmit={(e) => { e.preventDefault(); void go(); }} className="mt-3 flex gap-2">
        <input value={keyword} onChange={(e) => setKeyword(e.target.value)} placeholder="rahul, kavya, lakshmi…" autoCapitalize="none" autoComplete="off"
          className="h-11 min-w-0 flex-1 rounded-xl border border-line bg-white px-3 text-[16px] focus:border-ink-2 focus:outline-none" />
        <Button type="submit" busy={busy === keyword && !!keyword} disabled={!keyword.trim()}>Go</Button>
      </form>
      {err && <div className="mt-2"><ErrorNote>{err}</ErrorNote></div>}
      <div className="mt-3 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Families (child + parent, one login)</div>
      <div className="mt-1.5 space-y-1.5">{families.map(chip)}</div>
      <div className="mt-3 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Teachers + principal</div>
      <div className="mt-1.5 space-y-1.5">{staff.map(chip)}</div>
    </div>
  );
}

function StaffLogin({ onDone, demo }: { onDone: (t: string) => Promise<void>; demo: DemoAccounts | null }) {
  const [staffId, setStaffId] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function submit(id = staffId, pw = password) {
    setBusy(true);
    setErr(null);
    try {
      const r = await post<{ token: string }>("/api/auth/staff", { staff_id: id, password: pw });
      await onDone(r.token);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={(e) => { e.preventDefault(); void submit(); }} className="space-y-3">
      <label className="block text-sm font-semibold">Staff ID
        <input value={staffId} onChange={(e) => setStaffId(e.target.value.toUpperCase())} placeholder="T101" autoComplete="username"
          className="mt-1 h-12 w-full rounded-xl border border-line bg-paper px-3 text-[16px] tracking-wider focus:border-ink-2 focus:outline-none" />
      </label>
      <label className="block text-sm font-semibold">Password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password"
          className="mt-1 h-12 w-full rounded-xl border border-line bg-paper px-3 text-[16px] focus:border-ink-2 focus:outline-none" />
      </label>
      {err && <ErrorNote>{err}</ErrorNote>}
      <Button type="submit" size="lg" className="w-full" busy={busy} disabled={!staffId || !password}>Log in</Button>
      {demo && (
        <div className="pt-2">
          <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Demo staff · password {demo.password}</div>
          <div className="flex flex-wrap gap-1.5">
            {demo.staff.map((s) => (
              <button type="button" key={s.staff_id} onClick={() => { setStaffId(s.staff_id); setPassword(demo.password); void submit(s.staff_id, demo.password); }}
                className="rounded-full bg-paper-2 px-2.5 py-1 text-xs font-semibold hover:bg-line">
                {s.staff_id} · {s.name.split(" ")[0]}{s.subjects?.[0] ? ` (${s.subjects[0]})` : s.role === "principal" ? " (principal)" : ""}
              </button>
            ))}
          </div>
        </div>
      )}
    </form>
  );
}

function FamilyLogin({ onDone, demo }: { onDone: (t: string) => Promise<void>; demo: DemoAccounts | null }) {
  const [step, setStep] = useState<"phone" | "otp">("phone");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [demoOtp, setDemoOtp] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const otpRef = useRef<HTMLInputElement>(null);

  async function request(p = phone) {
    setBusy(true);
    setErr(null);
    try {
      const r = await post<{ demo_otp?: string }>("/api/auth/otp/request", { phone: p });
      setDemoOtp(r.demo_otp ?? null);
      setStep("otp");
      setTimeout(() => otpRef.current?.focus(), 50);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function verify(c = code) {
    setBusy(true);
    setErr(null);
    try {
      // Family app: straight in. The child uses the same phone and login (no "who's using?" picker).
      const r = await post<{ token: string }>("/api/auth/otp/verify", { phone, code: c });
      await onDone(r.token);
    } catch (e) {
      setErr((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <div>
      {step === "phone" ? (
        <form onSubmit={(e) => { e.preventDefault(); void request(); }} className="space-y-3">
          <label className="block text-sm font-semibold">Parent's mobile number
            <div className="mt-1 flex h-12 items-center rounded-xl border border-line bg-paper focus-within:border-ink-2">
              <span className="flex items-center gap-1 border-r border-line px-3 text-sm font-semibold text-ink-soft"><Phone size={15} /> +91</span>
              <input value={phone} onChange={(e) => setPhone(e.target.value.replace(/[^\d ]/g, ""))} inputMode="numeric" placeholder="98400 11002"
                className="h-full flex-1 bg-transparent px-3 text-[16px] tracking-wider focus:outline-none" />
            </div>
          </label>
          <p className="text-xs text-ink-soft">The number the school has for your family. Your child uses the same app on this phone.</p>
          {err && <ErrorNote>{err}</ErrorNote>}
          <Button type="submit" size="lg" className="w-full" busy={busy} disabled={phone.replace(/\D/g, "").length < 10}>Send OTP</Button>
          {demo && demo.families.length > 0 && (
            <div className="pt-2">
              <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wider text-ink-soft">Demo families</div>
              <div className="flex flex-wrap gap-1.5">
                {demo.families.map((f) => (
                  <button type="button" key={f.phone} onClick={() => { setPhone(f.phone); void request(f.phone); }}
                    className="rounded-full bg-paper-2 px-2.5 py-1 text-xs font-semibold hover:bg-line">{f.student} · {f.parent}</button>
                ))}
              </div>
            </div>
          )}
        </form>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); void verify(); }} className="space-y-3">
          <div className="text-sm">Code sent to <b>+91 {phone}</b> <button type="button" className="ml-1 text-xs font-semibold text-ink-2" onClick={() => { setStep("phone"); setCode(""); }}>change</button></div>
          {demoOtp && (
            <button type="button" onClick={() => { setCode(demoOtp); void verify(demoOtp); }}
              className="flex w-full animate-pop items-center gap-3 rounded-2xl bg-ink p-3 text-left text-white shadow-md">
              <span className="grid size-9 place-items-center rounded-full bg-white/15 text-xs font-bold">SMS</span>
              <span className="flex-1 text-sm">NotesMate: your login code is <b className="text-lg tracking-[0.2em] text-marigold">{demoOtp}</b><span className="block text-[11px] opacity-70">demo SMS · tap to fill</span></span>
            </button>
          )}
          <input ref={otpRef} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} inputMode="numeric" autoComplete="one-time-code"
            placeholder="6-digit code" className="h-14 w-full rounded-xl border border-line bg-paper px-3 text-center text-2xl font-bold tracking-[0.4em] focus:border-ink-2 focus:outline-none" />
          {err && <ErrorNote>{err}</ErrorNote>}
          <Button type="submit" size="lg" className="w-full" busy={busy} disabled={code.length !== 6}>Verify</Button>
          <button type="button" onClick={() => request()} className="w-full text-center text-xs font-semibold text-ink-soft">Resend code</button>
        </form>
      )}
      {busy && step === "phone" && <div className="mt-2 grid place-items-center"><Spinner /></div>}
    </div>
  );
}

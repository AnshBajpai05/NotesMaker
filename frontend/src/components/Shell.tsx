import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { onPending } from "../audio/offlineQueue";
import { patch } from "../lib/api";
import { classLang, LANG_LABEL, setTeacherClassLang, speakWithPhone, ui } from "../lib/i18n";
import { useMe } from "../lib/me";
import { Bell, Book, Calendar, Chart, Check, ClipboardList, Heart, Home, Mic, Power, School, Send, Sparkle, Trophy, Users, WifiOff, X } from "./icons";
import { LanguagePicker } from "./LanguagePicker";
import { cx } from "./ui";

type Item = { to: string; label: string; icon: ReactNode };

const TEACHER_NAV: Item[] = [
  { to: "/teacher", label: "Today", icon: <Power size={20} /> },
  { to: "/teacher/notes", label: "Notes", icon: <Book size={20} /> },
  { to: "/teacher/homework", label: "Homework", icon: <ClipboardList size={20} /> },
  { to: "/teacher/students", label: "Students", icon: <Users size={20} /> },
  { to: "/teacher/dashboard", label: "Doubts", icon: <Chart size={20} /> },
  { to: "/teacher/quiz", label: "Quiz by voice", icon: <Mic size={20} /> },
  { to: "/teacher/grades", label: "Gradebook", icon: <Trophy size={20} /> },
];
const ADMIN_NAV: Item[] = [
  { to: "/principal", label: "School", icon: <School size={20} /> },
  { to: "/principal/circular", label: "Voice circular", icon: <Send size={20} /> },
];
const FAMILY_NAV: Item[] = [
  { to: "/portal", label: "Home", icon: <Home size={20} /> },
  { to: "/portal/notes", label: "Notes", icon: <Book size={20} /> },
  { to: "/portal/homework", label: "Homework", icon: <ClipboardList size={20} /> },
  { to: "/portal/practice", label: "Practice", icon: <Sparkle size={20} /> },
  { to: "/portal/messages", label: "Voice notes", icon: <Heart size={20} /> },
  { to: "/portal/attendance", label: "Attendance", icon: <Check size={20} /> },
  { to: "/portal/grades", label: "Grades", icon: <Trophy size={20} /> },
  { to: "/portal/timetable", label: "Timetable", icon: <Calendar size={20} /> },
  { to: "/portal/notices", label: "Notices", icon: <Bell size={20} /> },
];
const FAMILY_LABEL: Record<string, string> = { "/portal": "hello", "/portal/notes": "notes", "/portal/homework": "homework", "/portal/practice": "practice", "/portal/messages": "your_messages" };

function navFor(role: string | undefined, isAdmin: boolean): Item[] {
  if (role === "teacher" || role === "principal") return isAdmin ? [TEACHER_NAV[0], ...ADMIN_NAV, ...TEACHER_NAV.slice(1)] : TEACHER_NAV;
  if (role === "parent" || role === "student") return FAMILY_NAV;
  return [];
}

export function Shell({ children, wide }: { children: ReactNode; wide?: boolean }) {
  const { me, refresh, logout } = useMe();
  const family = me?.role === "parent" || me?.role === "student";
  if (me && !family) setTeacherClassLang(classLang(me.section?.lecture_langs)); // read by teacher screens below
  const nav = (me ? navFor(me.role, !!me.is_admin) : []).map((n) => (family && FAMILY_LABEL[n.to] && me
    ? { ...n, label: n.to === "/portal" ? "🏠" : ui(FAMILY_LABEL[n.to], me.lang) } : n));
  const navigate = useNavigate();
  const [online, setOnline] = useState(navigator.onLine);
  const [pending, setPending] = useState(0);
  const [more, setMore] = useState(false);
  const [picker, setPicker] = useState(false);
  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    const off = onPending(setPending);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
      off();
    };
  }, []);
  const roleLabel = me ? ({ teacher: me.is_admin ? "Teacher · admin" : "Teacher", student: `Class ${me.section?.name ?? ""}`, parent: `Family of ${me.child?.first_name ?? ""}`, principal: "Principal" } as const)[me.role] : "";
  const pickLang = async (code: string) => {
    await patch("/api/me", { lang: code });
    await refresh();
    setPicker(false);
  };
  const doLogout = async () => {
    await logout();
    navigate("/");
  };
  const mobileTabs = nav.length > 5 ? nav.slice(0, 4) : nav;
  // Press-and-hold any button or link to hear what it says, in the family's language (for parents who can't read).
  useEffect(() => {
    if (!family || !me) return;
    let timer: number | undefined;
    let startX = 0;
    let startY = 0;
    const down = (e: PointerEvent) => {
      const el = (e.target as HTMLElement | null)?.closest("button, a") as HTMLElement | null;
      if (!el || el.closest("[data-hold]")) return;
      startX = e.clientX;
      startY = e.clientY;
      timer = window.setTimeout(() => {
        const text = (el.getAttribute("aria-label") || el.innerText || "").replace(/\s+/g, " ").trim();
        if (!text) return;
        const own = el.closest("[lang]");
        const lang = own && own !== document.documentElement ? own.getAttribute("lang") || me.lang : me.lang;
        speakWithPhone(text, lang);
        const stop = (ev: Event) => {
          ev.preventDefault();
          ev.stopPropagation();
        };
        el.addEventListener("click", stop, { capture: true, once: true });
        window.setTimeout(() => el.removeEventListener("click", stop, { capture: true }), 800);
      }, 650);
    };
    const cancel = () => window.clearTimeout(timer);
    const move = (e: PointerEvent) => {
      if (Math.abs(e.clientX - startX) > 10 || Math.abs(e.clientY - startY) > 10) cancel();
    };
    // Android shows a link menu on long-press; families hear the label instead.
    const noMenu = (e: Event) => {
      if ((e.target as HTMLElement | null)?.closest("button, a")) e.preventDefault();
    };
    document.addEventListener("contextmenu", noMenu);
    document.addEventListener("pointerdown", down);
    document.addEventListener("pointerup", cancel);
    document.addEventListener("pointercancel", cancel);
    document.addEventListener("pointermove", move);
    return () => {
      cancel();
      document.removeEventListener("contextmenu", noMenu);
      document.removeEventListener("pointerdown", down);
      document.removeEventListener("pointerup", cancel);
      document.removeEventListener("pointercancel", cancel);
      document.removeEventListener("pointermove", move);
    };
  }, [family, me]);
  const moreLabel = me ? ui("more", family ? me.lang : "en") : "More";

  return (
    <div className="min-h-dvh md:flex">
      {/* desktop sidebar */}
      <aside className="no-print sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-line bg-white md:flex">
        <Link to="/" className="flex items-center gap-2 px-5 py-4 text-lg font-extrabold tracking-tight">
          <img src="/icon.svg" alt="" className="size-8" /> NotesMate
        </Link>
        <div className="px-5 pb-3 text-[11px] font-semibold uppercase tracking-wider text-ink-soft">{me?.school?.name ?? ""}</div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3">
          {nav.map((n) => (
            <NavLink key={n.to} to={n.to} end className={({ isActive }) => cx("flex items-center gap-3 rounded-xl px-3 py-2.5 text-[14px] font-semibold", isActive ? "bg-ink text-white" : "text-ink-soft hover:bg-paper")}>
              {n.icon} {n.label}
            </NavLink>
          ))}
        </nav>
        {me && (
          <div className="border-t border-line p-3">
            <div className="flex items-center gap-2 rounded-xl bg-paper p-2">
              <span className="grid size-9 place-items-center rounded-full bg-marigold text-sm font-extrabold text-ink">{me.first_name[0]}</span>
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-bold">{me.first_name} {me.last_name}</div>
                <div className="truncate text-[11px] text-ink-soft">{roleLabel}</div>
              </div>
            </div>
            <button onClick={doLogout} className="mt-2 w-full rounded-lg py-1.5 text-xs font-semibold text-ink-soft hover:bg-paper">Log out</button>
          </div>
        )}
      </aside>

      <div className="min-w-0 flex-1 pb-24 md:pb-10">
        <header className="no-print sticky top-0 z-30 border-b border-line bg-paper/90 backdrop-blur">
          <div className={cx("mx-auto flex h-14 items-center gap-3 px-4", wide ? "max-w-6xl" : "max-w-4xl")}>
            <Link to="/" className="flex items-center gap-2 font-extrabold tracking-tight md:hidden">
              <img src="/icon.svg" alt="" className="size-7" />
              <span>NotesMate</span>
            </Link>
            <div className="ml-auto flex items-center gap-2">
              {!online && <span className="inline-flex items-center gap-1 rounded-full bg-coral-soft px-2 py-0.5 text-[11px] font-bold text-coral"><WifiOff size={12} /> offline</span>}
              {pending > 0 && <span className="rounded-full bg-marigold-soft px-2 py-0.5 text-[11px] font-bold text-[#9a5b00]">{pending} waiting for network</span>}
              {me && (
                <button onClick={() => setPicker(true)} aria-label="Language"
                  className="flex items-center gap-1 rounded-full bg-white px-2.5 py-1 text-xs font-bold shadow-sm ring-1 ring-line" lang={me.lang}>
                  🌐 {LANG_LABEL[me.lang] ?? me.lang}
                </button>
              )}
              {me && (
                <span className="flex items-center gap-2 rounded-full bg-white py-1 pl-1 pr-3 text-sm font-semibold shadow-sm ring-1 ring-line md:hidden">
                  <span className="grid size-7 place-items-center rounded-full bg-marigold text-xs font-extrabold text-ink">{me.first_name[0]}</span>
                  <span>{me.first_name}</span>
                </span>
              )}
            </div>
          </div>
        </header>
        <main className={cx("mx-auto px-4 pt-5", wide ? "max-w-6xl" : "max-w-4xl")}>{children}</main>
      </div>

      {/* mobile tabs */}
      {nav.length > 1 && (
        <nav className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden">
          <div className="mx-auto flex max-w-md">
            {mobileTabs.map((n) => (
              <NavLink key={n.to} to={n.to} end className={({ isActive }) => cx("flex flex-1 flex-col items-center gap-0.5 py-2.5 text-[11px] font-semibold", isActive ? "text-ink" : "text-ink-soft")}>
                {n.icon}
                {n.label}
              </NavLink>
            ))}
            {nav.length > 5 && (
              <button onClick={() => setMore(true)} className="flex flex-1 flex-col items-center gap-0.5 py-2.5 text-[11px] font-semibold text-ink-soft">
                <span className="text-lg leading-5">•••</span> {moreLabel}
              </button>
            )}
          </div>
        </nav>
      )}
      {picker && me && <LanguagePicker value={me.lang} onPick={pickLang} onClose={() => setPicker(false)} />}
      {more && (
        <div className="fixed inset-0 z-40 bg-ink/40 md:hidden" onClick={() => setMore(false)}>
          <div className="absolute inset-x-0 bottom-0 animate-rise rounded-t-3xl bg-white p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 flex items-center justify-between">
              <div className="font-extrabold">{me?.first_name} · {roleLabel}</div>
              <button onClick={() => setMore(false)} className="rounded-full p-1 hover:bg-ink/5"><X /></button>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {nav.slice(4).map((n) => (
                <NavLink key={n.to} to={n.to} onClick={() => setMore(false)} className="flex flex-col items-center gap-1 rounded-2xl bg-paper p-3 text-xs font-semibold">
                  {n.icon} {n.label}
                </NavLink>
              ))}
            </div>
            <button onClick={doLogout} className="mt-3 w-full rounded-xl border border-line py-2.5 text-sm font-semibold">Log out</button>
          </div>
        </div>
      )}
    </div>
  );
}

export function PageTitle({ title, sub, right }: { title: ReactNode; sub?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">{title}</h1>
        {sub && <div className="mt-0.5 text-[15px] text-ink-soft">{sub}</div>}
      </div>
      {right}
    </div>
  );
}

export const UsersIcon = Users;

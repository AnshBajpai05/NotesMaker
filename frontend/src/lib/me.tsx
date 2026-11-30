import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { get, isLoggedIn, post, setTabUser, setToken, setUserId } from "./api";
import type { Me } from "./types";

export type AppConfig = {
  demo_mode: boolean;
  stt_chain: Record<string, string[]>;
  llm_provider: string;
  tts_chain: string[];
  wispr_configured: boolean;
  audio_retention_hours: number;
  lecture_audio_retention_days?: number;
  school_name?: string | null;
  stt_active?: string;
};

type Ctx = {
  me: Me | null;
  loading: boolean;
  config: AppConfig | null;
  refresh: () => Promise<void>;
  loginWithToken: (token: string) => Promise<Me | null>;
  switchTo: (userId: string | null) => Promise<Me | null>;
  logout: () => Promise<void>;
};

const MeCtx = createContext<Ctx>({
  me: null, loading: true, config: null, refresh: async () => {}, loginWithToken: async () => null,
  switchTo: async () => null, logout: async () => {},
});

export function MeProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [config, setConfig] = useState<AppConfig | null>(null);

  const load = useCallback(async (): Promise<Me | null> => {
    // ?as=<persona> opens this tab as that person (demo controller links)
    const asParam = new URLSearchParams(window.location.search).get("as");
    if (asParam) {
      try {
        const ps = await get<{ id: string; persona: string }[]>("/api/personas");
        const p = ps.find((x) => x.persona === asParam || x.id === asParam);
        if (p) setTabUser(p.id);
      } catch {
        /* backend down */
      }
    }
    if (!isLoggedIn()) {
      setMe(null);
      setLoading(false);
      return null;
    }
    try {
      const m = await get<Me>("/api/me");
      setMe(m);
      return m;
    } catch {
      setMe(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    get<AppConfig>("/api/config").then(setConfig).catch(() => {});
  }, [load]);

  const loginWithToken = useCallback(async (token: string) => {
    setToken(token);
    setLoading(true);
    return load();
  }, [load]);

  const switchTo = useCallback(async (id: string | null) => {
    setUserId(id);
    setLoading(true);
    return load();
  }, [load]);

  const logout = useCallback(async () => {
    await post("/api/auth/logout").catch(() => {});
    setToken(null);
    setUserId(null);
    setMe(null);
  }, []);

  return (
    <MeCtx.Provider value={{ me, loading, config, refresh: async () => void (await load()), loginWithToken, switchTo, logout }}>
      {children}
    </MeCtx.Provider>
  );
}

export const useMe = () => useContext(MeCtx);

export function homePath(role: Me["role"] | undefined): string {
  // Three roles: teachers and the principal (a teacher with admin rights) share the teacher app;
  // families (parent + child on one phone) get the family app.
  return role === "teacher" || role === "principal" ? "/teacher" : role === "student" || role === "parent" ? "/portal" : "/";
}

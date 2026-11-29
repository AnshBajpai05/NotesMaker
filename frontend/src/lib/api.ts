const TOKEN_KEY = "notesmate.token";
const USER_KEY = "notesmate.user"; // DEMO_MODE persona links (?as=...)

/** Tab-scoped first (sessionStorage) so several people can be logged in side by side in one browser. */
function read(key: string): string | null {
  return sessionStorage.getItem(key) ?? localStorage.getItem(key);
}
function write(key: string, v: string | null) {
  if (v) {
    sessionStorage.setItem(key, v);
    localStorage.setItem(key, v);
  } else {
    sessionStorage.removeItem(key);
    localStorage.removeItem(key);
  }
}

export const getToken = () => read(TOKEN_KEY);
export const setToken = (t: string | null) => {
  write(TOKEN_KEY, t);
  if (t) write(USER_KEY, null);
};
export const getUserId = () => read(USER_KEY);
export function setUserId(id: string | null) {
  write(USER_KEY, id);
  if (id) write(TOKEN_KEY, null);
}
export const setTabUser = (id: string) => {
  sessionStorage.setItem(USER_KEY, id);
  sessionStorage.removeItem(TOKEN_KEY);
};
export const isLoggedIn = () => !!(getToken() || getUserId());

export function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = getToken();
  if (token) return { Authorization: `Bearer ${token}`, ...extra };
  const uid = getUserId();
  return uid ? { "X-Demo-User": uid, ...extra } : extra;
}

/** for EventSource / <audio> URLs, which can't send headers */
export function authQuery(): string {
  const token = getToken();
  if (token) return `token=${encodeURIComponent(token)}`;
  const uid = getUserId();
  return uid ? `as=${uid}` : "";
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function handle<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `${r.status}`;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {
      /* not json */
    }
    if (r.status === 401 && isLoggedIn() && !location.pathname.startsWith("/login") && location.pathname !== "/") {
      setToken(null);
      setUserId(null);
      location.href = "/";
    }
    throw new ApiError(r.status, msg);
  }
  return (await r.json()) as T;
}

export async function get<T>(path: string): Promise<T> {
  return handle<T>(await fetch(path, { headers: authHeaders() }));
}

export async function post<T>(path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  return handle<T>(
    await fetch(path, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json", ...headers }),
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  );
}

export async function put<T>(path: string, body: unknown): Promise<T> {
  return handle<T>(await fetch(path, { method: "PUT", headers: authHeaders({ "Content-Type": "application/json" }), body: JSON.stringify(body) }));
}

export async function patch<T>(path: string, body: unknown): Promise<T> {
  return handle<T>(
    await fetch(path, { method: "PATCH", headers: authHeaders({ "Content-Type": "application/json" }), body: JSON.stringify(body) }),
  );
}

/** multipart (speech endpoints take `utterance_id | audio | text`) */
export async function postForm<T>(path: string, fields: Record<string, string | Blob | undefined | null>, opts: { mockFixture?: string } = {}): Promise<T> {
  const fd = new FormData();
  for (const [k, v] of Object.entries(fields)) {
    if (v === undefined || v === null) continue;
    if (v instanceof Blob) fd.append(k, v, `${k}.wav`);
    else fd.append(k, v);
  }
  const headers = authHeaders(opts.mockFixture ? { "X-Mock-Fixture": opts.mockFixture } : {});
  return handle<T>(await fetch(path, { method: "POST", body: fd, headers }));
}

/** server clock offset (ms) so "Didn't Get It" pins to the press moment, not the upload */
let skewMs = 0;
export async function syncClock() {
  try {
    const t0 = Date.now();
    const { now } = await get<{ now: string }>("/api/time");
    const t1 = Date.now();
    skewMs = new Date(now).getTime() - (t0 + t1) / 2;
  } catch {
    skewMs = 0;
  }
}
export const serverNow = () => new Date(Date.now() + skewMs);

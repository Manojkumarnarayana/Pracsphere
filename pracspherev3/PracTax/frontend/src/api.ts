// Session storage. In AUTH_MODE=local only the access token is used. In AUTH_MODE=pracauth the server also returns a
// PracAuth refresh token and expires_in (10-minute access tokens); the access token is renewed silently before it expires.
const TOKEN_KEY = "practax_token";
const REFRESH_KEY = "practax_refresh";
const EXPIRES_KEY = "practax_expires_at"; // epoch ms

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function write(key: string, value: string | null) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {
    /* storage unavailable */
  }
}

export function getToken(): string | null {
  return read(TOKEN_KEY);
}
export function setToken(t: string | null) {
  write(TOKEN_KEY, t);
  if (!t) {
    write(REFRESH_KEY, null);
    write(EXPIRES_KEY, null);
  }
}
export function getRefreshToken(): string | null {
  return read(REFRESH_KEY);
}
export function getExpiresAt(): number | null {
  const v = Number(read(EXPIRES_KEY));
  return Number.isFinite(v) && v > 0 ? v : null;
}

export interface SessionTokens {
  access_token: string;
  refresh_token?: string | null;
  expires_in?: number | null;
}
export function setSession(t: SessionTokens) {
  write(TOKEN_KEY, t.access_token);
  write(REFRESH_KEY, t.refresh_token || null);
  write(EXPIRES_KEY, t.expires_in ? String(Date.now() + t.expires_in * 1000) : null);
}

export class ApiError extends Error {
  status: number;
  code: string | null;
  constructor(status: number, message: string, code: string | null = null) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export const ACCESS_DENIED = "app_access_denied";
export const ACCESS_DENIED_MESSAGE = "You do not have access to PracTax. Ask your administrator.";

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}
let onAccessDenied: (() => void) | null = null;
export function setAccessDeniedHandler(fn: () => void) {
  onAccessDenied = fn;
}
let onSessionRefreshed: ((user: unknown) => void) | null = null;
export function setSessionRefreshedHandler(fn: (user: unknown) => void) {
  onSessionRefreshed = fn;
}

function messageFrom(body: unknown, fallback: string): string {
  const d = (body as { detail?: unknown })?.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && typeof (d as { message?: unknown }).message === "string") return (d as { message: string }).message;
  if (d && typeof d === "object" && typeof (d as { detail?: unknown }).detail === "string") return (d as { detail: string }).detail;
  if (Array.isArray(d)) {
    return d
      .map((e: { loc?: unknown[]; msg?: string }) => {
        const field = (e.loc || []).filter((x) => x !== "body").join(".");
        return field ? `${field}: ${e.msg}` : e.msg;
      })
      .join("; ");
  }
  return fallback;
}

// ---- silent refresh (AUTH_MODE=pracauth) ----
// PracAuth refresh tokens are single use, so only one refresh may run at a time, also across tabs (Web Locks when the
// browser has them). A tab that waited for the lock and finds the stored refresh token already rotated reuses the result.
let inflight: Promise<boolean> | null = null;

async function doRefresh(startedWith: string): Promise<boolean> {
  const current = getRefreshToken();
  if (!current) return false;
  if (current !== startedWith) return true; // another tab refreshed meanwhile
  let res: Response;
  try {
    res = await fetch("/api/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: current }),
    });
  } catch {
    return false; // network error: keep the session, the next request retries
  }
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    /* not json */
  }
  if (res.ok) {
    const t = body as SessionTokens & { user?: unknown };
    setSession(t);
    if (t.user) onSessionRefreshed?.(t.user);
    return true;
  }
  if (res.status === 403 && (body as { error?: string })?.error === ACCESS_DENIED) {
    setToken(null);
    onAccessDenied?.();
    return false;
  }
  if (res.status === 401) {
    setToken(null);
    onUnauthorized?.();
  }
  return false;
}

export function refreshSession(): Promise<boolean> {
  const startedWith = getRefreshToken();
  if (!startedWith) return Promise.resolve(false);
  if (inflight) return inflight;
  const locks = (navigator as { locks?: { request: (n: string, cb: () => Promise<boolean>) => Promise<unknown> } }).locks;
  const run = () => doRefresh(startedWith);
  const p: Promise<boolean> = (locks ? (locks.request("practax-refresh", run) as Promise<boolean>) : run()).finally(() => {
    inflight = null;
  });
  inflight = p;
  return p;
}

/** True when the PracAuth access token expires within `marginMs` and a refresh token is available. */
export function refreshDue(marginMs = 60_000): boolean {
  const exp = getExpiresAt();
  return !!getRefreshToken() && exp !== null && exp - Date.now() < marginMs;
}

async function authedFetch(input: string, init: RequestInit & { headers: Record<string, string> }, path: string): Promise<Response> {
  if (refreshDue(10_000)) await refreshSession();
  const send = () => {
    const token = getToken();
    const headers = { ...init.headers };
    if (token) headers.Authorization = `Bearer ${token}`;
    return fetch(input, { ...init, headers });
  };
  let res = await send();
  const isAuthCall = path.startsWith("/auth/login") || path.startsWith("/auth/refresh") || path.startsWith("/auth/mfa");
  if (res.status === 401 && !isAuthCall && getRefreshToken()) {
    if (await refreshSession()) res = await send();
  }
  return res;
}

export async function api<T = unknown>(
  path: string,
  opts: { method?: string; body?: unknown; params?: Record<string, string | number | boolean | undefined | null> } = {},
): Promise<T> {
  const url = new URL("/api" + path, window.location.origin);
  for (const [k, v] of Object.entries(opts.params || {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const hadToken = !!getToken();
  let res: Response;
  try {
    res = await authedFetch(
      url.pathname + url.search,
      { method: opts.method || "GET", headers, body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined },
      path,
    );
  } catch {
    throw new ApiError(0, "Cannot reach the PracTax API. Is the backend running on port 8110?");
  }
  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      /* not json */
    }
    const code = (body as { error?: string })?.error ?? null;
    if (res.status === 403 && code === ACCESS_DENIED) {
      setToken(null);
      onAccessDenied?.();
      throw new ApiError(403, ACCESS_DENIED_MESSAGE, code);
    }
    if (res.status === 401 && hadToken && !path.startsWith("/auth/login")) onUnauthorized?.();
    throw new ApiError(res.status, messageFrom(body, `Request failed (${res.status})`), code);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export async function downloadCsv(path: string, params: Record<string, string | number | undefined>, filename: string) {
  const url = new URL("/api" + path, window.location.origin);
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") url.searchParams.set(k, String(v));
  const res = await authedFetch(url.pathname + url.search, { headers: {} }, path);
  if (!res.ok) throw new ApiError(res.status, `Export failed (${res.status})`);
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(a.href);
}

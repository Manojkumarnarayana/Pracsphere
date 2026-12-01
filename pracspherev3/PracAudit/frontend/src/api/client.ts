/** Fetch wrapper: Bearer token, silent refresh on 401, typed errors with the backend's {code, message}. */
import { STORAGE_PREFIX } from "../config";

const TOKEN_KEY = `${STORAGE_PREFIX}_token`;
const REFRESH_KEY = `${STORAGE_PREFIX}_refresh`;
const EXPIRES_KEY = `${STORAGE_PREFIX}_expires_at`;

export interface User { id: string; email: string; display_name: string; level: "admin" | "manager" | "member" | "viewer"; tenant_id: string }
export interface Session { access_token: string; refresh_token?: string | null; expires_in?: number | null; user: User }

const ls = {
  get: (k: string) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* ignore */ } },
  del: (k: string) => { try { localStorage.removeItem(k); } catch { /* ignore */ } },
};

export const getToken = () => ls.get(TOKEN_KEY);
export function clearSession() { [TOKEN_KEY, REFRESH_KEY, EXPIRES_KEY].forEach(ls.del); }
export function setSession(s: Session) {
  ls.set(TOKEN_KEY, s.access_token);
  if (s.refresh_token && s.expires_in) {
    ls.set(REFRESH_KEY, s.refresh_token);
    ls.set(EXPIRES_KEY, String(Date.now() + s.expires_in * 1000));
  }
}
export const sessionExpiresAt = (): number | null => {
  const v = Number(ls.get(EXPIRES_KEY));
  return ls.get(REFRESH_KEY) && v ? v : null;
};

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string, public data?: unknown) { super(message); }
}

let refreshing: Promise<boolean> | null = null;
export function refreshSession(): Promise<boolean> {
  if (!refreshing) {
    refreshing = (async () => {
      const rt = ls.get(REFRESH_KEY);
      if (!rt) return false;
      const res = await fetch("/api/auth/refresh", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: rt }) });
      if (!res.ok) { clearSession(); return false; }
      setSession(await res.json());
      return true;
    })().finally(() => { refreshing = null; });
  }
  return refreshing;
}

async function errorFrom(res: Response): Promise<ApiError> {
  let data: any = null;
  try { data = await res.json(); } catch { /* not json */ }
  if (data?.error === "app_access_denied") {
    window.dispatchEvent(new CustomEvent("prac-denied", { detail: data.detail }));
    return new ApiError(403, data.detail || "Access denied", "app_access_denied", data);
  }
  const d = data?.detail;
  const message = typeof d === "string" ? d : d?.message || res.statusText || "Request failed";
  return new ApiError(res.status, message, typeof d === "object" ? d?.code : undefined, d ?? data);
}

export interface ApiOpts { method?: string; body?: unknown; form?: FormData; auth?: boolean; raw?: boolean; signal?: AbortSignal; headers?: Record<string, string> }

export async function api<T = any>(path: string, opts: ApiOpts = {}, retried = false): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers || {}) };
  const token = getToken();
  if (opts.auth !== false && token) headers.Authorization = `Bearer ${token}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch("/api" + path, { method: opts.method || "GET", headers, signal: opts.signal,
    body: opts.form ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined) });
  if (res.status === 401 && opts.auth !== false && !retried && (await refreshSession())) return api<T>(path, opts, true);
  if (res.status === 401 && opts.auth !== false) { clearSession(); window.dispatchEvent(new Event("prac-unauth")); }
  if (!res.ok) throw await errorFrom(res);
  if (opts.raw) return res as unknown as T;
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

/** POST that returns a file; triggers a browser download. */
export async function download(path: string, body: unknown, fallbackName: string, method = "POST"): Promise<void> {
  const res = await api<Response>(path, { method, body, raw: true });
  const blob = await res.blob();
  const cd = res.headers.get("content-disposition") || "";
  const m = /filename\*=UTF-8''([^;]+)|filename="([^"]+)"/.exec(cd);
  const name = m ? decodeURIComponent(m[1] || m[2]) : fallbackName;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

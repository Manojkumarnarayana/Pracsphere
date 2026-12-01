import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError, clearSession, getToken, refreshSession, Session, sessionExpiresAt, setSession, User } from "./api/client";
import { APP_NAME } from "./config";
import { AUTH_ORIGIN, resetAttempts, signOutUrl, withSsoError } from "./sso";

interface AuthCtx {
  user: User | null;
  loading: boolean;
  notice: string | null;
  signInOrigin: string;
  /** false until GET /api/health has told us where PracSphere sign-in lives */
  configReady: boolean;
  logout: () => Promise<void>;
}
const Ctx = createContext<AuthCtx>(null as unknown as AuthCtx);
export const useAuth = () => useContext(Ctx);
export const LEVELS = ["viewer", "member", "manager", "admin"] as const;
export const atLeast = (u: User | null, min: (typeof LEVELS)[number]) => !!u && LEVELS.indexOf(u.level) >= LEVELS.indexOf(min);

/** A sign-in ticket is single use; React StrictMode runs effects twice in development, so exchange it only once. */
const exchanges = new Map<string, Promise<Session>>();
function exchangeOnce(ticket: string): Promise<Session> {
  if (!exchanges.has(ticket)) exchanges.set(ticket, api<Session>("/auth/exchange", { method: "POST", body: { ticket }, auth: false }));
  return exchanges.get(ticket)!;
}

function takeTicket(): string | null {
  const m = /[#&]ticket=([^&]+)/.exec(window.location.hash);
  if (!m) return null;
  history.replaceState(null, "", window.location.pathname + window.location.search);
  return decodeURIComponent(m[1]);
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ticket] = useState<string | null>(takeTicket);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(!!getToken() || !!ticket);
  const [notice, setNotice] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<number | null>(sessionExpiresAt());
  const [signInOrigin, setSignInOrigin] = useState(AUTH_ORIGIN);
  const [configReady, setConfigReady] = useState(false);

  useEffect(() => {
    fetch("/api/health").then((r) => (r.ok ? r.json() : null)).then((d) => d?.sign_in_origin && setSignInOrigin(d.sign_in_origin))
      .catch(() => undefined).finally(() => setConfigReady(true));
  }, []);

  const clear = useCallback(() => { clearSession(); setUser(null); setExpiresAt(null); }, []);

  useEffect(() => {
    if (ticket) {
      exchangeOnce(ticket)
        .then((s) => { resetAttempts(window.sessionStorage); setSession(s); setUser(s.user); setExpiresAt(sessionExpiresAt()); })
        .catch((e) => {
          const denied = e instanceof ApiError && e.code === "app_access_denied";
          setNotice(denied ? `You do not have access to ${APP_NAME}. Ask your administrator.` :
            "Sign-in could not be completed (the sign-in link expired or was already used).");
          history.replaceState(null, "", window.location.pathname + withSsoError(window.location.search, denied ? "denied" : "exchange"));
        })
        .finally(() => setLoading(false));
      return;
    }
    if (!getToken()) return;
    // Only a refused token ends the session: a fetch aborted by a page navigation must not wipe it (UAT defect D1).
    api<User>("/auth/me").then(setUser).catch((e) => { if (e instanceof ApiError && e.status === 401) clear(); }).finally(() => setLoading(false));
  }, [ticket, clear]);

  useEffect(() => {
    if (!user || !expiresAt) return;
    const t = window.setTimeout(async () => {
      if (!(await refreshSession())) return clear();
      setExpiresAt(sessionExpiresAt());
    }, Math.max(5_000, expiresAt - Date.now() - 60_000));
    return () => window.clearTimeout(t);
  }, [user, expiresAt, clear]);

  useEffect(() => {
    const onDenied = (e: Event) => { setNotice(((e as CustomEvent).detail as string) || "Access denied"); clear(); };
    window.addEventListener("prac-unauth", clear);
    window.addEventListener("prac-denied", onDenied);
    return () => { window.removeEventListener("prac-unauth", clear); window.removeEventListener("prac-denied", onDenied); };
  }, [clear]);

  const logout = useCallback(async () => {
    if (getToken()) await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    clear();
    window.location.assign(signOutUrl(window.location.origin + "/", signInOrigin));
  }, [clear, signInOrigin]);

  return <Ctx.Provider value={{ user, loading, notice, signInOrigin, configReady, logout }}>{children}</Ctx.Provider>;
}

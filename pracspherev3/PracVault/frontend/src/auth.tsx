import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { api, ApiError, getToken, refreshSession, Session, sessionExpiresAt, setSession, setToken, User } from "./api";
import { resetAttempts, signOutUrl, withSsoError } from "./sso";

export const ACCESS_DENIED = "You do not have access to PracVault. Ask your administrator.";

interface AuthCtx {
  user: User | null;
  loading: boolean;
  notice: string | null;
  /** "pracauth" = PracSphere hosted sign-in (no local form); null while GET /api/health is pending. */
  mode: "local" | "pracauth" | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}
const Ctx = createContext<AuthCtx>(null as unknown as AuthCtx);
export const useAuth = () => useContext(Ctx);

/** PracSphere sign-in returns here with #ticket=... after the second factor (AUTH_MODE=pracauth). */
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
  const [mode, setMode] = useState<"local" | "pracauth" | null>(null);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => setMode(d?.auth_mode === "pracauth" ? "pracauth" : "local"))
      .catch(() => setMode("local")); // API unreachable: the form shows the error on submit
  }, []);

  const clear = useCallback(() => {
    setToken(null);
    setUser(null);
    setExpiresAt(null);
  }, []);

  const adopt = useCallback((s: Session) => {
    setSession(s);
    setUser(s.user);
    setExpiresAt(sessionExpiresAt());
    setNotice(null);
  }, []);

  const logout = useCallback(async () => {
    const had = !!getToken();
    if (mode === "pracauth") {
      // app session + PracAuth app session first, then the PracSphere SSO session at auth.db2.in
      if (had) await api("/auth/logout", { method: "POST" }).catch(() => undefined);
      clear();
      window.location.assign(signOutUrl(window.location.origin + "/"));
      return;
    }
    if (had) api("/auth/logout", { method: "POST" }).catch(() => undefined);
    clear();
  }, [clear, mode]);

  useEffect(() => {
    if (ticket) {
      api<Session>("/auth/mfa/exchange", { method: "POST", body: { ticket }, auth: false })
        .then((s) => {
          resetAttempts(window.sessionStorage);
          adopt(s);
        })
        .catch((e) => {
          const denied = e instanceof ApiError && e.code === "app_access_denied";
          setNotice(denied ? ACCESS_DENIED : "Sign-in could not be completed (the sign-in link expired or was already used).");
          // loop guard: the login page never auto-redirects while ?sso_error= is in the URL
          history.replaceState(null, "", window.location.pathname + withSsoError(window.location.search, denied ? "denied" : "exchange"));
        })
        .finally(() => setLoading(false));
      return;
    }
    if (!getToken()) return;
    api<User>("/auth/me")
      .then(setUser)
      .catch(() => clear())
      .finally(() => setLoading(false));
  }, [ticket, adopt, clear]);

  // silent refresh one minute before the 10-minute PracSphere access token expires (no-op in local mode)
  useEffect(() => {
    if (!user || !expiresAt) return;
    const t = window.setTimeout(async () => {
      const r = await refreshSession();
      if (!r.ok) return clear();
      if (r.user) setUser(r.user);
      setExpiresAt(sessionExpiresAt());
    }, Math.max(5_000, expiresAt - Date.now() - 60_000));
    return () => window.clearTimeout(t);
  }, [user, expiresAt, clear]);

  useEffect(() => {
    const onDenied = (e: Event) => {
      setNotice(((e as CustomEvent).detail as string) || ACCESS_DENIED);
      clear();
    };
    window.addEventListener("pv-unauth", clear);
    window.addEventListener("pv-denied", onDenied);
    return () => {
      window.removeEventListener("pv-unauth", clear);
      window.removeEventListener("pv-denied", onDenied);
    };
  }, [clear]);

  const login = async (username: string, password: string) => {
    setNotice(null);
    const r = await api<Session | { status: "mfa_required"; mfa_url: string }>("/auth/login", {
      method: "POST", body: { username, password }, auth: false,
    });
    const status = (r as { status?: string }).status;
    if (status === "mfa_required") {
      window.location.assign((r as { mfa_url: string }).mfa_url); // second factor at PracSphere sign-in; comes back with #ticket=
      return;
    }
    if (status === "mfa_enrollment_required") {
      throw new Error("Your account must set up two-factor sign-in first. Complete it at PracSphere sign-in, then sign in again.");
    }
    adopt(r as Session);
  };

  return <Ctx.Provider value={{ user, loading, notice, mode, login, logout }}>{children}</Ctx.Provider>;
}

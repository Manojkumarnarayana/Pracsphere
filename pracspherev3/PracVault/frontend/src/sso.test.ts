import { describe, expect, it } from "vitest";
import {
  ATTEMPTS_KEY, MAX_ATTEMPTS, loginView, ATTEMPT_WINDOW_MS, hasSsoError, loginPageUrl, resetAttempts, safeNext, signInUrl,
  signOutUrl, switchUserUrl, takeRedirectAttempt, withSsoError,
} from "./sso";

const APP = "https://vault.db2.in";
const AUTH = "https://auth.db2.in";

function memStore(): Storage {
  const m = new Map<string, string>();
  return {
    get length() { return m.size; },
    clear: () => m.clear(),
    getItem: (k) => (m.has(k) ? m.get(k)! : null),
    key: (i) => Array.from(m.keys())[i] ?? null,
    removeItem: (k) => void m.delete(k),
    setItem: (k, v) => void m.set(k, String(v)),
  };
}

describe("redirect when signed out", () => {
  it("defaults the auth origin to https://auth.db2.in", () => {
    expect(signInUrl(APP, "/")).toBe(AUTH + "/login?return_to=" + encodeURIComponent(APP + "/login"));
  });
  it("keeps the intended destination as ?next= on the app login page", () => {
    const u = new URL(signInUrl(APP, "/clients/7?tab=docs"));
    expect(u.origin + u.pathname).toBe(AUTH + "/login");
    expect(u.searchParams.get("return_to")).toBe(APP + "/login?next=" + encodeURIComponent("/clients/7?tab=docs"));
  });
  it("refuses open redirects in next", () => {
    for (const bad of ["//evil.example", "https://evil.example", "/\\evil", "", null, undefined, "/login", "/login?next=/x"]) {
      expect(safeNext(bad as string)).toBe("/");
    }
    expect(loginPageUrl(APP, "//evil.example")).toBe(APP + "/login");
  });
  it("first visit is allowed to redirect and is counted", () => {
    const s = memStore();
    expect(takeRedirectAttempt(s, "", 1000)).toBe(true);
    expect(JSON.parse(s.getItem(ATTEMPTS_KEY)!).n).toBe(1);
  });
});

describe("no loop", () => {
  it("never redirects with ?sso_error= in the URL (failed exchange)", () => {
    const s = memStore();
    expect(hasSsoError("?next=%2F&sso_error=exchange")).toBe(true);
    expect(takeRedirectAttempt(s, "?sso_error=exchange", 1000)).toBe(false);
    expect(s.getItem(ATTEMPTS_KEY)).toBeNull();
  });
  it("stops after MAX_ATTEMPTS redirects inside the window, resumes after it", () => {
    const s = memStore();
    for (let i = 0; i < MAX_ATTEMPTS; i++) expect(takeRedirectAttempt(s, "", 1000 + i)).toBe(true);
    expect(takeRedirectAttempt(s, "", 2000)).toBe(false);
    expect(takeRedirectAttempt(s, "", 1000 + ATTEMPT_WINDOW_MS + 1)).toBe(true);
  });
  it("a successful exchange resets the counter", () => {
    const s = memStore();
    for (let i = 0; i < MAX_ATTEMPTS; i++) takeRedirectAttempt(s, "", 1000);
    resetAttempts(s);
    expect(takeRedirectAttempt(s, "", 1001)).toBe(true);
  });
  it("withSsoError keeps next", () => {
    const q = new URLSearchParams(withSsoError("?next=%2Fsearch", "exchange"));
    expect(q.get("next")).toBe("/search");
    expect(q.get("sso_error")).toBe("exchange");
  });
});

describe("ticket handled without redirect", () => {
  it("waits (no redirect) while the #ticket= exchange is pending, then goes to the page", () => {
    expect(loginView({ signedIn: false, loading: true, mode: "pracauth", failed: false })).toBe("wait");
    expect(loginView({ signedIn: true, loading: false, mode: "pracauth", failed: false })).toBe("go");
    expect(loginView({ signedIn: false, loading: false, mode: null, failed: false })).toBe("wait");
  });
  it("signed out in pracauth mode redirects; failed exchange shows the error; local mode keeps the form", () => {
    expect(loginView({ signedIn: false, loading: false, mode: "pracauth", failed: false })).toBe("hosted");
    expect(loginView({ signedIn: false, loading: false, mode: "pracauth", failed: true })).toBe("error");
    expect(loginView({ signedIn: false, loading: false, mode: "local", failed: false })).toBe("form");
  });
  it("the return page is the app login route, which exchanges #ticket= (hash is not part of return_to)", () => {
    const rt = new URL(signInUrl(APP, "/shares")).searchParams.get("return_to")!;
    expect(rt.startsWith(APP + "/login")).toBe(true);
    expect(rt.includes("#")).toBe(false);
  });
});

describe("logout URL", () => {
  it("ends the SSO session and returns to the app root", () => {
    expect(signOutUrl(APP + "/")).toBe(AUTH + "/logout?return_to=" + encodeURIComponent(APP + "/"));
  });
  it("sign in as someone else returns to the login page", () => {
    expect(switchUserUrl(APP)).toBe(AUTH + "/logout?return_to=" + encodeURIComponent(APP + "/login"));
  });
});

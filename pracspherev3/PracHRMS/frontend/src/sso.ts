/**
 * PracSphere hosted sign-in (PracAuth spec 10). Pure helpers so they can be unit tested without a browser.
 * Ported from PracVault; the app has no local login form.
 */
import { STORAGE_PREFIX } from "./config";

const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env ?? {};

/** PracAuth public origin; build-time VITE_PRACAUTH_ORIGIN, default https://auth.db2.in (the API also reports it). */
export const AUTH_ORIGIN = (env.VITE_PRACAUTH_ORIGIN || "https://auth.db2.in").replace(/\/+$/, "");
export const LOGIN_PATH = "/login";
export const ATTEMPTS_KEY = `${STORAGE_PREFIX}_sso_attempts`;
export const MAX_ATTEMPTS = 3;
export const ATTEMPT_WINDOW_MS = 2 * 60_000;

/** Only same-app absolute paths are accepted as a post-login destination (no //host or scheme). */
export function safeNext(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return "/";
  if (next === LOGIN_PATH || next.startsWith(LOGIN_PATH + "?") || next.startsWith(LOGIN_PATH + "#")) return "/";
  return next;
}

export function loginPageUrl(appOrigin: string, next?: string | null): string {
  const n = safeNext(next);
  return appOrigin + LOGIN_PATH + (n === "/" ? "" : "?next=" + encodeURIComponent(n));
}

export function signInUrl(appOrigin: string, next?: string | null, authOrigin = AUTH_ORIGIN): string {
  return authOrigin + "/login?return_to=" + encodeURIComponent(loginPageUrl(appOrigin, next));
}

export function signOutUrl(returnTo: string, authOrigin = AUTH_ORIGIN): string {
  return authOrigin + "/logout?return_to=" + encodeURIComponent(returnTo);
}

export function hasSsoError(search: string): boolean {
  return new URLSearchParams(search).has("sso_error");
}

interface Attempts { n: number; t: number }

function readAttempts(store: Storage, now: number): Attempts {
  try {
    const a = JSON.parse(store.getItem(ATTEMPTS_KEY) || "null") as Attempts | null;
    if (a && typeof a.n === "number" && typeof a.t === "number" && now - a.t < ATTEMPT_WINDOW_MS) return a;
  } catch {
    /* ignore */
  }
  return { n: 0, t: now };
}

/** May the login page redirect to PracSphere sign-in now? Counts the attempt (loop guard). */
export function takeRedirectAttempt(store: Storage, search: string, now = Date.now()): boolean {
  if (hasSsoError(search)) return false;
  const a = readAttempts(store, now);
  if (a.n >= MAX_ATTEMPTS) return false;
  try {
    store.setItem(ATTEMPTS_KEY, JSON.stringify({ n: a.n + 1, t: a.n === 0 ? now : a.t }));
  } catch {
    /* storage unavailable */
  }
  return true;
}

export function resetAttempts(store: Storage): void {
  try {
    store.removeItem(ATTEMPTS_KEY);
  } catch {
    /* ignore */
  }
}

export function withSsoError(search: string, code: string): string {
  const p = new URLSearchParams(search);
  p.set("sso_error", code);
  return "?" + p.toString();
}

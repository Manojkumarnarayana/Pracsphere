// Hosted sign-in (PracAuth spec 10) logic. Run: npm test  (node --test, Node 24 strips the TypeScript types).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  appReturnUrl,
  countRedirect,
  decideLogin,
  type GuardStorage,
  markSignInFailed,
  MAX_AUTO_REDIRECTS,
  parseAuthConfig,
  readTicket,
  redirectAttempts,
  REDIRECT_WINDOW_MS,
  resetSignInGuard,
  safeNext,
  signInFailure,
  signInUrl,
  signOutUrl,
} from "../src/features/auth/hostedSignIn.ts";

const APP = "https://lead.db2.in";
const AUTH = "https://auth.db2.in";
const pracauth = parseAuthConfig({ mode: "pracauth", sign_in_origin: AUTH });
const local = parseAuthConfig({ mode: "local", sign_in_origin: null });

function memory(): GuardStorage {
  const data = new Map<string, string>();
  return {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => void data.set(key, value),
    removeItem: (key) => void data.delete(key),
  };
}

const signedOut = { isLoading: false, isAuthenticated: false, failure: null, attempts: 0 };

test("signed out in pracauth mode redirects to the hosted sign-in with our /login?next= page", () => {
  assert.equal(decideLogin({ ...signedOut, config: pracauth }), "redirect");
  assert.equal(
    signInUrl(AUTH, appReturnUrl(APP, "/sales/pipeline?stage=won")),
    "https://auth.db2.in/login?return_to="
      + encodeURIComponent("https://lead.db2.in/login?next=%2Fsales%2Fpipeline%3Fstage%3Dwon"),
  );
  assert.equal(appReturnUrl(APP, "/"), "https://lead.db2.in/login");
});

test("local mode keeps the app's own form", () => {
  assert.equal(decideLogin({ ...signedOut, config: local }), "form");
  assert.equal(parseAuthConfig(undefined).mode, "local");
});

test("auth origin is configurable and defaults to auth.db2.in", () => {
  assert.equal(parseAuthConfig({ mode: "pracauth" }).signInOrigin, AUTH);
  assert.equal(parseAuthConfig({ mode: "pracauth", sign_in_origin: "https://sso.example.test/" }).signInOrigin,
    "https://sso.example.test");
  assert.equal(parseAuthConfig({ mode: "pracauth", sign_in_origin: "javascript:alert(1)" }).signInOrigin, AUTH);
});

test("a returning #ticket= is exchanged without another redirect", () => {
  assert.equal(readTicket("#ticket=abc%2Bdef"), "abc+def");
  assert.equal(readTicket("#foo=1&ticket=xyz"), "xyz");
  assert.equal(readTicket(""), null);
  // exchange in flight -> wait; config not loaded yet -> wait
  assert.equal(decideLogin({ ...signedOut, config: pracauth, isLoading: true }), "wait");
  assert.equal(decideLogin({ ...signedOut, config: null }), "wait");
  // exchange done -> go to ?next
  assert.equal(decideLogin({ ...signedOut, config: pracauth, isAuthenticated: true }), "home");
});

test("no redirect loop after a failed exchange or app_access_denied", () => {
  const storage = memory();
  markSignInFailed("exchange_failed", storage);
  assert.equal(signInFailure(storage), "exchange_failed");
  assert.equal(
    decideLogin({ ...signedOut, config: pracauth, failure: signInFailure(storage) }),
    "error",
  );
  assert.equal(decideLogin({ ...signedOut, config: pracauth, urlError: "expired" }), "error");
  // "Try again" / "Sign in as someone else" clear the guard
  resetSignInGuard(storage);
  assert.equal(signInFailure(storage), null);
  assert.equal(decideLogin({ ...signedOut, config: pracauth, failure: signInFailure(storage) }), "redirect");
});

test("repeated automatic redirects without a session stop after the limit", () => {
  const storage = memory();
  const t0 = 1_000_000;
  for (let i = 0; i < MAX_AUTO_REDIRECTS; i += 1) {
    assert.equal(decideLogin({ ...signedOut, config: pracauth, attempts: redirectAttempts(storage, t0) }), "redirect");
    countRedirect(storage, t0 + i);
  }
  assert.equal(redirectAttempts(storage, t0 + 5), MAX_AUTO_REDIRECTS);
  assert.equal(decideLogin({ ...signedOut, config: pracauth, attempts: redirectAttempts(storage, t0 + 5) }), "error");
  // an old, abandoned attempt does not count
  assert.equal(redirectAttempts(storage, t0 + REDIRECT_WINDOW_MS + 10), 0);
  resetSignInGuard(storage);
  assert.equal(redirectAttempts(storage, t0), 0);
});

test("logout ends the hosted session and comes back to the app", () => {
  assert.equal(signOutUrl(AUTH, `${APP}/`), "https://auth.db2.in/logout?return_to=https%3A%2F%2Flead.db2.in%2F");
});

test("next is limited to same-app paths", () => {
  assert.equal(safeNext("//evil.example"), "/");
  assert.equal(safeNext("https://evil.example"), "/");
  assert.equal(safeNext("/\\evil.example"), "/");
  assert.equal(safeNext("/login?next=/x"), "/");
  assert.equal(safeNext(null), "/");
  assert.equal(safeNext("/leads/42"), "/leads/42");
});

// Hosted sign-in logic (src/lib/hostedSignIn.ts). Run: npm run test:unit (node --test, type stripping).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  appLoginPage,
  decideLoginPage,
  MAX_AUTO_REDIRECTS,
  recordRedirect,
  redirectBudgetExhausted,
  REDIRECT_WINDOW_MS,
  resetRedirects,
  resolveAuthOrigin,
  safeNext,
  signInUrl,
  signOutUrl,
  switchUserUrl,
  type KeyValueStore,
  type LoginPageState,
} from "../src/lib/hostedSignIn.ts";

const AUTH = "https://auth.db2.in";
const APP = "https://sync.db2.in";

function memoryStore(): KeyValueStore {
  const data = new Map<string, string>();
  return {
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => void data.set(k, v),
    removeItem: (k) => void data.delete(k),
  };
}

const signedOut: LoginPageState = {
  authMode: "pracauth",
  loading: false,
  isAuthenticated: false,
  signInFailed: false,
  ssoErrorFlag: false,
  budgetExhausted: false,
};

test("signed out in pracauth mode redirects to auth.db2.in/login with return_to keeping next", () => {
  assert.equal(decideLoginPage(signedOut), "redirect");
  const url = new URL(signInUrl(AUTH, APP, "/reports/trial-balance?company=7"));
  assert.equal(url.origin + url.pathname, "https://auth.db2.in/login");
  assert.equal(url.searchParams.get("return_to"), "https://sync.db2.in/login?next=%2Freports%2Ftrial-balance%3Fcompany%3D7");
  assert.equal(signInUrl(AUTH, APP, "/dashboard"), "https://auth.db2.in/login?return_to=https%3A%2F%2Fsync.db2.in%2Flogin");
});

test("ticket exchange in progress waits (no redirect), success continues", () => {
  assert.equal(decideLoginPage({ ...signedOut, loading: true }), "wait");
  assert.equal(decideLoginPage({ ...signedOut, isAuthenticated: true }), "continue");
  assert.equal(decideLoginPage({ ...signedOut, authMode: "unknown" }), "wait");
});

test("local mode keeps the form", () => {
  assert.equal(decideLoginPage({ ...signedOut, authMode: "local" }), "form");
});

test("no loop after a failed exchange or denied access", () => {
  assert.equal(decideLoginPage({ ...signedOut, signInFailed: true }), "error");
  assert.equal(decideLoginPage({ ...signedOut, ssoErrorFlag: true }), "error");
  assert.equal(decideLoginPage({ ...signedOut, budgetExhausted: true }), "error");
});

test("redirect counter trips after MAX_AUTO_REDIRECTS within the window and resets", () => {
  const store = memoryStore();
  const t0 = 1_000_000;
  for (let i = 0; i < MAX_AUTO_REDIRECTS; i += 1) {
    assert.equal(redirectBudgetExhausted(store, t0 + i), false);
    recordRedirect(store, t0 + i);
  }
  assert.equal(redirectBudgetExhausted(store, t0 + 10), true);
  assert.equal(redirectBudgetExhausted(store, t0 + REDIRECT_WINDOW_MS + 10), false);
  resetRedirects(store);
  assert.equal(redirectBudgetExhausted(store, t0 + 10), false);
});

test("logout and switch-user URLs go through auth.db2.in/logout", () => {
  assert.equal(signOutUrl(AUTH, APP), "https://auth.db2.in/logout?return_to=https%3A%2F%2Fsync.db2.in%2F");
  assert.equal(switchUserUrl(AUTH, APP), "https://auth.db2.in/logout?return_to=https%3A%2F%2Fsync.db2.in%2Flogin");
});

test("next is limited to same-app paths", () => {
  assert.equal(safeNext("//evil.example/x"), "/dashboard");
  assert.equal(safeNext("https://evil.example"), "/dashboard");
  assert.equal(safeNext("/\\evil.example"), "/dashboard");
  assert.equal(safeNext("/login?next=/x"), "/dashboard");
  assert.equal(safeNext(null), "/dashboard");
  assert.equal(safeNext("/journals"), "/journals");
  assert.equal(appLoginPage(APP, "//evil.example"), "https://sync.db2.in/login");
});

test("auth origin is configurable with a safe default", () => {
  assert.equal(resolveAuthOrigin(undefined, null), "https://auth.db2.in");
  assert.equal(resolveAuthOrigin("https://auth.example.test/"), "https://auth.example.test");
  assert.equal(resolveAuthOrigin("javascript:alert(1)", "https://auth.db2.in"), "https://auth.db2.in");
});

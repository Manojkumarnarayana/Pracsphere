import { describe, expect, it } from "vitest";
import { MAX_ATTEMPTS, loginPageUrl, safeNext, signInUrl, takeRedirectAttempt, withSsoError } from "./sso";

class Mem implements Storage {
  private m = new Map<string, string>();
  get length() { return this.m.size; }
  clear() { this.m.clear(); }
  getItem(k: string) { return this.m.get(k) ?? null; }
  key(i: number) { return [...this.m.keys()][i] ?? null; }
  removeItem(k: string) { this.m.delete(k); }
  setItem(k: string, v: string) { this.m.set(k, v); }
}

describe("sso", () => {
  it("rejects open redirects", () => {
    expect(safeNext("//evil.com")).toBe("/");
    expect(safeNext("https://evil.com")).toBe("/");
    expect(safeNext("/drafts/1")).toBe("/drafts/1");
    expect(safeNext("/login?x")).toBe("/");
  });
  it("builds sign-in URLs", () => {
    expect(loginPageUrl("https://a.test", "/x")).toBe("https://a.test/login?next=%2Fx");
    expect(signInUrl("https://a.test", "/", "https://auth.test")).toBe(
      "https://auth.test/login?return_to=" + encodeURIComponent("https://a.test/login"));
  });
  it("stops redirect loops", () => {
    const s = new Mem();
    for (let i = 0; i < MAX_ATTEMPTS; i++) expect(takeRedirectAttempt(s, "")).toBe(true);
    expect(takeRedirectAttempt(s, "")).toBe(false);
    expect(takeRedirectAttempt(new Mem(), withSsoError("", "denied"))).toBe(false);
  });
});

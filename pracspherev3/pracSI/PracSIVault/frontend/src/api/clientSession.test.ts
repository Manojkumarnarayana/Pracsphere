// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, clearSession, getToken, refreshSession, sessionExpiresAt, setSession, type User } from "./client";

const person = (id: string): User => ({ id, pracauth_user_id: id, tenant_id: "test-office", display_name: id,
  email: "synthetic@example.test", level: "member" });
beforeEach(() => clearSession());
afterEach(() => { clearSession(); vi.unstubAllGlobals(); });

describe("session changes cannot resurrect a previous person's access", () => {
  it("removes the former person's refresh credential when a new session has none", () => {
    setSession({ user: person("a"), access_token: "token-a", refresh_token: "refresh-a", expires_in: 300 });
    expect(sessionExpiresAt()).not.toBeNull();
    setSession({ user: person("b"), access_token: "token-b" });
    expect(sessionExpiresAt()).toBeNull();
  });
  it("does not install an old refresh response after a different sign-in", async () => {
    setSession({ user: person("a"), access_token: "token-a", refresh_token: "refresh-a", expires_in: 300 });
    let finish!: (response: Response) => void;
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => { finish = resolve; })));
    const refreshing = refreshSession();
    setSession({ user: person("b"), access_token: "token-b" });
    finish(Response.json({ user: person("a"), access_token: "refreshed-token-a" }));
    expect(await refreshing).toBe(false);
    expect(getToken()).toBe("token-b");
  });
  it("does not clear a new sign-in when an old request returns 401", async () => {
    setSession({ user: person("a"), access_token: "token-a" });
    let finish!: (response: Response) => void;
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => { finish = resolve; })));
    const old = api("/synthetic");
    setSession({ user: person("b"), access_token: "token-b" });
    finish(Response.json({}, { status: 401 }));
    await expect(old).rejects.toMatchObject({ code: "session_changed" });
    expect(getToken()).toBe("token-b");
  });
  it("does not clear a new sign-in when the former request was already waiting for refresh", async () => {
    setSession({ user: person("a"), access_token: "token-a", refresh_token: "refresh-a", expires_in: 300 });
    let finish!: (response: Response) => void;
    vi.stubGlobal("fetch", vi.fn((path: string) => path.endsWith("/refresh")
      ? new Promise<Response>((resolve) => { finish = resolve; }) : Promise.resolve(Response.json({}, { status: 401 }))));
    const old = api("/synthetic");
    await vi.waitFor(() => expect(finish).toBeDefined());
    setSession({ user: person("b"), access_token: "token-b" });
    finish(Response.json({ user: person("a"), access_token: "refreshed-a" }));
    await expect(old).rejects.toMatchObject({ code: "session_changed" });
    expect(getToken()).toBe("token-b");
  });
});

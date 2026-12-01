import type { AutomationBatch } from "../types/batch";

// gap1 P0-05: the login revealed by a PracVault claim stays in the background service worker only.
// The popup / side panel get the batch WITHOUT username and password (hasLogin: true); running the batch re-attaches
// the login from here by job id, once, and forgets it. Same 2-minute life as the per-tab credential handoff.
export const CLAIM_TTL_MS = 2 * 60 * 1000;
const LOGIN_KEYS = ["username", "userID", "userId", "password", "credentials"] as const;

type HeldLogin = { login: Record<string, unknown>; heldAt: number };

export class ClaimVault {
  private held = new Map<string, HeldLogin>();

  constructor(private readonly now: () => number = Date.now, private readonly ttlMs = CLAIM_TTL_MS) {}

  /** Keep the login of a freshly claimed batch; return the copy that may leave the background. */
  hold(batch: AutomationBatch): AutomationBatch {
    const payload = { ...(batch.payload || {}) };
    const login: Record<string, unknown> = {};
    for (const key of LOGIN_KEYS) {
      if (key in payload) {
        login[key] = payload[key];
        delete payload[key];
      }
    }
    if (Object.keys(login).length > 0) {
      this.held.set(batch.id, { login, heldAt: this.now() });
      payload.hasLogin = true;
    }
    return { ...batch, payload };
  }

  /** Put the held login back for the run; the vault forgets it. Returns the batch unchanged when nothing is held. */
  take(batch: AutomationBatch): AutomationBatch {
    this.sweep();
    const entry = this.held.get(batch.id);
    this.held.delete(batch.id);
    const payload = { ...(batch.payload || {}) };
    delete payload.hasLogin;
    for (const key of LOGIN_KEYS) delete payload[key]; // never trust a login sent in by the UI
    if (!entry) return { ...batch, payload };
    return { ...batch, payload: { ...payload, ...entry.login } };
  }

  has(batchId: string): boolean {
    this.sweep();
    return this.held.has(batchId);
  }

  forget(batchId: string): void {
    this.held.delete(batchId);
  }

  sweep(): void {
    const now = this.now();
    for (const [id, entry] of this.held) {
      if (now - entry.heldAt > this.ttlMs) this.held.delete(id);
    }
  }
}

/** Copy of any value with login fields removed (for anything sent to UI pages, logs or notifications). */
export function stripLogin<T>(value: T): T {
  if (Array.isArray(value)) return value.map(item => stripLogin(item)) as unknown as T;
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
      if ((LOGIN_KEYS as readonly string[]).includes(key)) continue;
      out[key] = stripLogin(item);
    }
    return out as T;
  }
  return value;
}

import type { BackendSession } from "../types/auth";

const BACKEND_SESSION_KEY = "pracbrow2.backendSession";

// Development storage note:
// chrome.storage.local is acceptable for this scaffold, but production should
// prefer short-lived backend tokens, refresh rotation, and server-side
// revocation. Never store backend passwords or government portal passwords.
export async function saveBackendSession(session: BackendSession): Promise<void> {
  await browser.storage.local.set({ [BACKEND_SESSION_KEY]: session });
}

export async function getBackendSession(): Promise<BackendSession | null> {
  const stored = await browser.storage.local.get(BACKEND_SESSION_KEY);
  return (stored[BACKEND_SESSION_KEY] as BackendSession | undefined) || null;
}

export async function clearBackendSession(): Promise<void> {
  await browser.storage.local.remove(BACKEND_SESSION_KEY);
}

export async function isBackendLoggedIn(): Promise<boolean> {
  const session = await getBackendSession();
  return Boolean(session?.accessToken);
}


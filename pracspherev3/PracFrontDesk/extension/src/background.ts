/**
 * Service worker: the only place that talks to PracFrontDesk. It adds the token (X-Extension-Token) and calls
 * <server>/api/ext/<path>. The content script never sees the token. Only /ext/* paths are allowed.
 */
import { getSettings, originOf, type ApiAnswer, type ApiCall } from "./shared";

async function handle(m: ApiCall): Promise<ApiAnswer> {
  const s = await getSettings();
  if (!s.server || !s.token) return { ok: false, status: 0, data: null, error: "Open the extension and connect it to PracFrontDesk first" };
  if (!s.consent) return { ok: false, status: 0, data: null, error: "Accept the consent screen in the extension first" };
  if (!/^\/ext\/[a-z/?=&%._0-9A-Z+-]*$/.test(m.path)) return { ok: false, status: 0, data: null, error: "Not allowed" };
  try {
    const res = await fetch(`${originOf(s.server)}/api${m.path}`, {
      method: m.method ?? "GET",
      headers: { "X-Extension-Token": s.token, ...(m.body !== undefined ? { "Content-Type": "application/json" } : {}) },
      body: m.body !== undefined ? JSON.stringify(m.body) : undefined,
    });
    const data = res.status === 204 ? null : await res.json().catch(() => null);
    const detail = (data as { detail?: { message?: string } } | null)?.detail;
    return { ok: res.ok, status: res.status, data, error: res.ok ? undefined : detail?.message ?? res.statusText };
  } catch (e) {
    return { ok: false, status: 0, data: null, error: `PracFrontDesk did not answer (${(e as Error).message})` };
  }
}

chrome.runtime.onMessage.addListener((m: ApiCall, _sender, reply) => {
  if (m?.kind !== "api") return false;
  void handle(m).then(reply);
  return true; // answer asynchronously
});

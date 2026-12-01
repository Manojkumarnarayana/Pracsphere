/**
 * Settings and consent (spec/10 WAX-02, WAX-08): PracFrontDesk address, the browser token, the consent screen, pause,
 * muted chats and "withdraw consent" (which also forgets the token here; revoke it in PracFrontDesk too).
 */
import "@fontsource-variable/inter";
import "./styles/tokens.css";
import "./options.css";

import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

import { DEFAULTS, getSettings, originOf, saveSettings, type Settings } from "./shared";

interface Me { user: { name: string; level: string }; token: { label: string; expires_at: string } }

async function check(server: string, token: string): Promise<Me> {
  const res = await fetch(`${originOf(server)}/api/ext/me`, { headers: { "X-Extension-Token": token } });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail?.message ?? `PracFrontDesk answered ${res.status}`);
  return data as Me;
}

function Options() {
  const [s, setS] = useState<Settings>(DEFAULTS);
  const [server, setServer] = useState("");
  const [token, setToken] = useState("");
  const [me, setMe] = useState<Me | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void getSettings().then((v) => {
      setS(v); setServer(v.server); setToken(v.token);
      if (v.server && v.token && v.consent) void check(v.server, v.token).then(setMe).catch((e: Error) => setMsg(e.message));
    });
  }, []);

  const update = async (p: Partial<Settings>) => { await saveSettings(p); setS((x) => ({ ...x, ...p })); };

  const connect = async () => {
    setBusy(true); setMsg(null);
    try {
      const origin = originOf(server.trim());
      if (!origin) throw new Error("Give the PracFrontDesk address, e.g. https://frontdesk.db2.in");
      const granted = await chrome.permissions.request({ origins: [`${origin}/*`] });
      if (!granted) throw new Error("Chrome needs permission to reach PracFrontDesk at that address");
      const who = await check(origin, token.trim());
      await update({ server: origin, token: token.trim() });
      setMe(who);
      setMsg("Connected. Reload WhatsApp Web to start.");
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const withdraw = async () => {
    await update({ consent: false, token: "", paused: true });
    setToken(""); setMe(null);
    setMsg("Consent withdrawn and the token removed from this browser. Revoke it on PracFrontDesk > WhatsApp too.");
  };

  return (
    <main className="o-page">
      <h1>PracFrontDesk for WhatsApp</h1>
      {!s.consent ? (
        <section className="o-card">
          <h2>Before you start</h2>
          <ul>
            <li>On WhatsApp Web, this extension reads the messages in the chat you have open, in this browser.</li>
            <li>Messages are checked here first. Only ones that look like work are sent to your firm's PracFrontDesk, with Aadhaar,
              card and account numbers and OTPs hidden. Nothing goes to any outside AI service.</li>
            <li>A request is added only when you click “Yes, add”. Messages you do not add are not stored.</li>
            <li>It never sends, forwards or deletes WhatsApp messages.</li>
            <li>You can pause it, mute chats or withdraw consent here at any time.</li>
          </ul>
          <button className="o-btn o-btn--primary" onClick={() => void update({ consent: true, paused: false })}>I agree</button>
        </section>
      ) : (
        <>
          <section className="o-card">
            <h2>Connect</h2>
            <label>PracFrontDesk address<input value={server} onChange={(e) => setServer(e.target.value)} placeholder="https://frontdesk.db2.in" /></label>
            <label>Token (PracFrontDesk &gt; WhatsApp &gt; Make a token)<input value={token} onChange={(e) => setToken(e.target.value)} placeholder="fdx_..." type="password" /></label>
            <button className="o-btn o-btn--primary" disabled={busy || !server || !token} onClick={() => void connect()}>{busy ? "Checking…" : "Connect"}</button>
            {me && <p className="o-ok">Connected as {me.user.name} ({me.user.level}) · {me.token.label} · expires {me.token.expires_at.slice(0, 10).split("-").reverse().join("-")}</p>}
            {msg && <p className="o-note">{msg}</p>}
          </section>
          <section className="o-card">
            <h2>While you work</h2>
            <label className="o-check"><input type="checkbox" checked={s.paused} onChange={(e) => void update({ paused: e.target.checked })} /> Pause (show no cards)</label>
            <div>
              <div className="o-muted">Muted chats</div>
              {s.muted.length === 0 ? <p className="o-muted">None. Use “Mute this chat” on a card.</p> : (
                <ul className="o-list">
                  {s.muted.map((m) => (
                    <li key={m}>{/^\d+$/.test(m) ? `+${m}` : m} <button className="o-btn" onClick={() => void update({ muted: s.muted.filter((x) => x !== m) })}>Unmute</button></li>
                  ))}
                </ul>
              )}
            </div>
            <button className="o-btn o-btn--danger" onClick={() => void withdraw()}>Withdraw consent</button>
          </section>
        </>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><Options /></StrictMode>);

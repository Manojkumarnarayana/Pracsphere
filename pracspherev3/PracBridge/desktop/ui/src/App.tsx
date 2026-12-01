import { useCallback, useEffect, useMemo, useState } from "react";
import { AGENT_PORT, AgentApi, formatCode, headline, newKey, normaliseCode, type Activity, type AgentStatus } from "./lib/agentApi";
import {
  agentLogTail, agentMode, agentRunning, agentVersion, appVersion, autostart, checkUpdate, inShell, serviceInstall, serviceKey, serviceRemove,
  serviceStatus, startAgent, stopAgent, type AppUpdate, type ServiceStatus,
} from "./lib/ipc";

const DEFAULT_SERVER = "https://bridge.db2.in";

function fmt(at: string | null): string {
  if (!at) return "-";
  const d = new Date(at);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(d.getDate())}-${p(d.getMonth() + 1)}-${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

export default function App() {
  // In the shell a fresh key is made per launch and handed to the agent; in a browser, paste the key the agent printed.
  const [key, setKey] = useState(() => (inShell ? newKey() : sessionStorage.getItem("pb_key") || ""));
  const api = useMemo(() => new AgentApi(key), [key]);
  const [mode, setMode] = useState("");
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [activity, setActivity] = useState<Activity[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<"status" | "activity" | "settings">("status");
  const [auto, setAuto] = useState<boolean | null>(null);
  const [log, setLog] = useState("");
  const [svc, setSvc] = useState<ServiceStatus | null>(null);
  const [appAgent, setAppAgent] = useState<string | null>(null);
  const [version, setVersion] = useState("");
  const [update, setUpdate] = useState<AppUpdate | null>(null);
  const [updateMsg, setUpdateMsg] = useState("");

  // Updates: check at start and every 6 hours (spec 02 UPD-*).
  const findUpdate = useCallback(async (manual: boolean) => {
    try {
      const u = await checkUpdate();
      setUpdate(u);
      setUpdateMsg(u ? "" : manual ? "PracBridge is up to date." : "");
    } catch (e) {
      if (manual) setUpdateMsg(`Could not check for updates: ${e instanceof Error ? e.message : String(e)}`);
    }
  }, []);
  useEffect(() => {
    if (!inShell) return;
    void appVersion().then(setVersion).catch(() => undefined);
    void findUpdate(false);
    const t = setInterval(() => void findUpdate(false), 6 * 3600 * 1000);
    return () => clearInterval(t);
  }, [findUpdate]);
  const installUpdate = async () => {
    if (!update) return;
    if (!svc?.running) await stopAgent();  // the installer replaces the agent exe, which must not be running
    setUpdateMsg("Downloading the update...");
    await update.install((pct) => setUpdateMsg(`Downloading the update... ${pct}%`));
  };

  // Shell only: attach to the Windows service when it runs (spec 05 R-31..R-35); otherwise start this window's own
  // agent once and keep it running while the app runs. Never both: one agent per PC.
  useEffect(() => {
    if (!inShell) return;
    void (async () => {
      const m = await agentMode();
      setMode(m);
      try { setAuto(await (await autostart()).get()); } catch { setAuto(null); }
      const s = await serviceStatus();
      setSvc(s);
      if (s.running) {
        const k = await serviceKey();
        if (k !== key) { await stopAgent(); setKey(k); }
        setAppAgent(await agentVersion().catch(() => null));
        return;
      }
      if (m === "missing") { setErr("The PracBridge agent is missing from this install. Reinstall PracBridge."); return; }
      if (!(await agentRunning())) await startAgent(key, AGENT_PORT);
    })().catch((e: unknown) => setErr(String(e)));
  }, [key]);

  const toService = async () => {
    const s = await serviceInstall();
    setSvc(s);
    if (!s.running) throw new Error(`The service did not start (${s.state}); see Windows Services, PracBridge agent`);
    for (let i = 0; i < 20; i++) {  // the service writes its key a moment after it starts
      try { setKey(await serviceKey()); return; } catch { await new Promise((r) => setTimeout(r, 500)); }
    }
    throw new Error("The service is running but its key could not be read");
  };
  const fromService = async () => {
    setSvc(await serviceRemove());
    setKey(newKey());  // starts this window's own agent again
  };

  const refresh = useCallback(async () => {
    if (!key) return;
    try {
      const [s, a] = await Promise.all([api.status(), api.activity()]);
      setStatus(s);
      setActivity(a.items);
      setErr("");
    } catch (e) {
      setStatus(null);
      if (inShell) setLog(await agentLogTail(40).catch(() => ""));
      setErr(e instanceof Error ? e.message : String(e));
    }
  }, [api, key]);

  useEffect(() => {
    void refresh();
    const t = setInterval(() => void refresh(), 3000);
    return () => clearInterval(t);
  }, [refresh]);

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try { await fn(); await refresh(); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };

  const h = headline(status);

  if (!inShell && !key) {
    return (
      <main className="center">
        <h1>PracBridge</h1>
        <p className="muted">Browser preview: start the agent (<code>python -m pracbridge_agent serve</code>) and paste the UI key it printed.</p>
        <form onSubmit={(e) => { e.preventDefault(); const v = new FormData(e.currentTarget).get("k") as string; sessionStorage.setItem("pb_key", v); setKey(v); }}>
          <input name="k" placeholder="UI key" size={50} /> <button className="primary">Connect</button>
        </form>
      </main>
    );
  }

  return (
    <div className="app">
      <header className="top">
        <div className="brand"><span className="logo">PB</span> PracBridge <span className="tag">Connect Local. Work Anywhere.</span></div>
        <div className={`state ${h.tone}`}><span className="dot" /> {h.text}</div>
      </header>
      {err && <div className="banner bad">{err}{log && <pre className="log">{log}</pre>}</div>}
      {update && (
        <div className="banner warn">PracBridge {update.version} is ready{update.notes ? `: ${update.notes}` : ""}.
          <button className="primary" disabled={busy} onClick={() => run(installUpdate)}>Install and restart</button>
          {updateMsg && <span>{updateMsg}</span>}</div>
      )}
      {svc?.running && status && appAgent && appAgent !== status.version && (
        <div className="banner warn">The service runs agent {status.version}; this app carries {appAgent}.
          <button disabled={busy} onClick={() => run(toService)}>Update the service</button></div>
      )}

      {status && !status.paired ? (
        <PairForm busy={busy} onPair={(url, code) => run(() => api.pair(url, code))} />
      ) : (
        <>
          <nav className="tabs">
            {(["status", "activity", "settings"] as const).map((t) => (
              <button key={t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{t[0].toUpperCase() + t.slice(1)}</button>
            ))}
            <span className="grow" />
            <button disabled={busy || !status || status.paused} onClick={() => run(api.syncNow)}>Check now</button>
            <button disabled={busy || !status} onClick={() => run(() => api.settings({ paused: !status?.paused }))}>
              {status?.paused ? "Resume" : "Pause"}
            </button>
          </nav>

          {tab === "status" && status && (
            <section className="grid">
              <div className="card">
                <h2>This PC</h2>
                <dl>
                  <dt>Paired as</dt><dd>{status.device_name || "-"}</dd>
                  <dt>PracBridge</dt><dd>{status.server_url}</dd>
                  <dt>Connection</dt><dd>{status.cloud}</dd>
                  <dt>Last check-in</dt><dd>{fmt(status.poll_at)}</dd>
                  <dt>Agent</dt><dd>{status.version}{mode.startsWith("dev:") ? " (development)" : ""}</dd>
                  <dt>Runs as</dt><dd>{svc?.running ? "Windows service (keeps syncing when nobody is signed in)" : "This window (stops when you quit)"}</dd>
                </dl>
              </div>
              <div className="card">
                <h2>Tally</h2>
                <dl>
                  <dt>Status</dt><dd className={status.tally?.reachable ? "ok" : "bad"}>{status.tally?.reachable ? "Running" : "Not reachable"}</dd>
                  <dt>Version</dt><dd>{status.tally?.version || "-"}</dd>
                  <dt>Address</dt><dd>{status.tally_url}</dd>
                  <dt>Educational mode</dt><dd>{status.tally?.edu_mode ? "Yes (sync off)" : "No"}</dd>
                  <dt>Data folder</dt><dd>{status.tally_data_path || status.tally?.data_path || "-"}</dd>
                </dl>
              </div>
              <div className="card wide">
                <h2>Companies in Tally</h2>
                {status.companies.length === 0 ? <p className="muted">Open a company in Tally; it shows here within a few minutes.</p> : (
                  <table>
                    <thead><tr><th>#</th><th>Company</th><th>Sync</th></tr></thead>
                    <tbody>{status.companies.map((c, i) => (
                      <tr key={c.id}><td>{i + 1}</td><td>{c.name}</td><td className={c.subscribed ? "ok" : "muted"}>{c.subscribed ? "On" : "Off (turn on in PracBridge)"}</td></tr>
                    ))}</tbody>
                  </table>
                )}
                <p className="muted small">Syncs run: {status.jobs_done} &middot; writes to Tally: {status.writes_done} &middot; backups: {status.backups_done ?? 0} since start.</p>
              </div>
            </section>
          )}

          {tab === "activity" && (
            <section className="card">
              <table>
                <thead><tr><th>When</th><th>What</th></tr></thead>
                <tbody>{activity.map((a, i) => (
                  <tr key={i} className={a.level === "error" ? "bad" : ""}><td className="nowrap">{fmt(a.at)}</td><td>{a.message}</td></tr>
                ))}</tbody>
              </table>
              {activity.length === 0 && <p className="muted">Nothing yet.</p>}
            </section>
          )}

          {tab === "settings" && status && (
            <Settings status={status} busy={busy} auto={auto} svc={svc} version={version}
              updateMsg={update ? `PracBridge ${update.version} is ready (see the banner above).` : updateMsg}
              onCheckUpdate={() => run(() => findUpdate(true))}
              onService={(on) => run(on ? toService : fromService)}
              onTally={(url) => run(() => api.settings({ tally_url: url }))}
              onDataPath={(path) => run(() => api.settings({ tally_data_path: path }))}
              onAuto={(on) => run(async () => { await (await autostart()).set(on); setAuto(on); })}
              onUnpair={() => run(api.unpair)}
              onRestart={inShell ? () => run(async () => { await stopAgent(); setKey(newKey()); }) : undefined} />
          )}
        </>
      )}
    </div>
  );
}

function PairForm({ busy, onPair }: { busy: boolean; onPair: (url: string, code: string) => void }) {
  const [url, setUrl] = useState(DEFAULT_SERVER);
  const [code, setCode] = useState("");
  return (
    <section className="card pair">
      <h2>Pair this PC</h2>
      <p className="muted">In PracBridge, open <b>Devices</b> and choose <b>Pair a PC</b>. Enter the address and the 8-character code it shows.
        The code works once and expires in 15 minutes.</p>
      <form onSubmit={(e) => { e.preventDefault(); onPair(url.trim(), code); }}>
        <label>PracBridge address<input value={url} onChange={(e) => setUrl(e.target.value)} required pattern="https?://.+" /></label>
        <label>Pairing code<input value={code} onChange={(e) => setCode(formatCode(e.target.value))} placeholder="ABCD-2345" required maxLength={20}
          autoComplete="off" spellCheck={false}
          className="code" autoFocus /></label>
        <button className="primary" disabled={busy || normaliseCode(code).length !== 8}>{busy ? "Pairing..." : "Pair"}</button>
      </form>
    </section>
  );
}

function Settings(p: { status: AgentStatus; busy: boolean; auto: boolean | null; onTally: (url: string) => void;
  onDataPath: (path: string) => void; svc: ServiceStatus | null; onService: (on: boolean) => void;
  version: string; updateMsg: string; onCheckUpdate: () => void; onAuto: (on: boolean) => void; onUnpair: () => void; onRestart?: () => void }) {
  const [port, setPort] = useState(() => p.status.tally_url.split(":").pop() || "9000");
  const [dataPath, setDataPath] = useState(() => p.status.tally_data_path || "");
  return (
    <section className="card">
      <h2>Settings</h2>
      <label>Tally XML port (Tally: F1 Help &gt; Settings &gt; Connectivity)
        <span className="row"><input value={port} onChange={(e) => setPort(e.target.value.replace(/\D/g, ""))} size={6} />
          <button disabled={p.busy || !port} onClick={() => p.onTally(`http://127.0.0.1:${port}`)}>Save</button></span>
      </label>
      <label>Tally data folder, for backups (leave empty to use the one Tally reports{p.status.tally?.data_path ? `: ${p.status.tally.data_path}` : ""})
        <span className="row"><input value={dataPath} onChange={(e) => setDataPath(e.target.value)} placeholder={"C:\\Users\\Public\\TallyPrime\\data"} size={40} />
          <button disabled={p.busy} onClick={() => p.onDataPath(dataPath)}>Save</button></span>
      </label>
      {p.svc && p.svc.state !== "not on Windows" && (
        <div className="svc">
          <b>Windows service</b>
          {p.svc.installed ? (
            <p>PracBridge runs as the Windows service <code>PracBridgeAgent</code> ({p.svc.state}), so it keeps syncing
              when nobody is signed in. <b>Tally must still be running</b> (TallyPrime as a service, or a session left open).</p>
          ) : (
            <p className="muted">Run PracBridge as a Windows service so it keeps syncing when nobody is signed in to this PC.
              Windows asks for Administrator approval. Tally must still be running for sync to happen.</p>
          )}
          <div className="row">
            {!p.svc.installed && <button disabled={p.busy} onClick={() => p.onService(true)}>Run as a Windows service</button>}
            {p.svc.installed && <button disabled={p.busy} onClick={() => p.onService(true)}>Repair / update the service</button>}
            {p.svc.installed && <button disabled={p.busy} onClick={() => {
              if (confirm("Stop running as a Windows service? This window runs PracBridge again, and only while you are signed in.")) p.onService(false);
            }}>Stop running as a service</button>}
          </div>
        </div>
      )}
      {p.auto !== null && (
        <label className="check"><input type="checkbox" checked={p.auto} onChange={(e) => p.onAuto(e.target.checked)} />
          Start PracBridge when I sign in to Windows (recommended)</label>
      )}
      <div className="svc">
        <b>Updates</b>
        <p className="muted">PracBridge {p.version || "(browser preview)"} &middot; checks bridge.db2.in for updates every 6 hours;
          an update is installed only if it carries PracSphere's signature.</p>
        <div className="row"><button disabled={p.busy || !p.version} onClick={p.onCheckUpdate}>Check for updates</button>
          {p.updateMsg && <span className="muted">{p.updateMsg}</span>}</div>
      </div>
      <hr />
      <div className="row">
        {p.onRestart && !p.svc?.running && <button disabled={p.busy} onClick={p.onRestart}>Restart agent</button>}
        <button className="danger" disabled={p.busy} onClick={() => { if (confirm("Unpair this PC? PracBridge stops syncing it until it is paired again.")) p.onUnpair(); }}>
          Unpair this PC
        </button>
      </div>
    </section>
  );
}

import { useState } from "react";
import { ApiError, api, download } from "../api";
import { Taxpayer } from "../ctx";
import { SignInCancelled, useGstn } from "../gstn";
import { Async, Badge, Card, Notice, Stat, fmtDate, inr, periodLabel, useAsync } from "../ui";
import { RequireTaxpayer } from "./shared";

interface PortalFetch {
  ok: boolean;
  fetched_at: string | null;
  fetched_by: string;
  error: string | null;
  result: { filename: string; imported: number; errors: unknown[]; reconciled?: Record<string, number> | null } | null;
}

/** Today in India as YYYY-MM-DD (the portal's day, whatever the browser's time zone). */
const todayIst = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
const fmtTime = (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });

const CATS: [string, string, "green" | "amber" | "red" | "blue"][] = [
  ["mismatch", "Mismatch", "amber"], ["missing_in_2b", "Missing in 2B", "red"], ["missing_in_books", "Missing in books", "blue"], ["matched", "Matched", "green"],
];

function Tolerance() {
  const s = useAsync(() => api<Record<string, string>>("/meta/settings"), []);
  const [v, setV] = useState<{ tolerance_value: string; tolerance_days: string } | null>(null);
  const [saved, setSaved] = useState(false);
  const cur = v ?? (s.data ? { tolerance_value: s.data.tolerance_value, tolerance_days: s.data.tolerance_days } : null);
  if (!cur) return null;
  return (
    <div className="row wrap gap">
      <label className="inline">Value tolerance (Rs) <input type="number" step="0.01" min={0} style={{ width: 90 }} value={cur.tolerance_value} onChange={(e) => { setV({ ...cur, tolerance_value: e.target.value }); setSaved(false); }} /></label>
      <label className="inline">Date tolerance (days) <input type="number" min={0} style={{ width: 70 }} value={cur.tolerance_days} onChange={(e) => { setV({ ...cur, tolerance_days: e.target.value }); setSaved(false); }} /></label>
      <button data-write="" className="btn sm" onClick={async () => { await api("/meta/settings", { method: "PUT", body: { tolerance_value: Number(cur.tolerance_value), tolerance_days: Number(cur.tolerance_days) } }); setSaved(true); }}>Save tolerance</button>
      {saved && <span className="muted">Saved - re-run reconciliation to apply.</span>}
    </div>
  );
}

function Body({ tp, period }: { tp: Taxpayer; period: string }) {
  const [cat, setCat] = useState("mismatch");
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState<{ tone: "info" | "warn" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [source, setSource] = useState<"2A" | "2B">("2B");
  const summary = useAsync(() => api<any>("/recon/summary", { params: { taxpayer_id: tp.id, period } }), [tp.id, period]);
  const rows = useAsync(() => api<any[]>("/recon/results", { params: { taxpayer_id: tp.id, period, category: cat } }), [tp.id, period, cat]);
  const lastFetch = useAsync(() => api<PortalFetch | null>("/gstn/fetch/gstr2b", { params: { taxpayer_id: tp.id, key: period } }), [tp.id, period]);
  const { withSession } = useGstn();
  const reloadAll = () => { summary.reload(); rows.reload(); };
  const readyOn = summary.data?.gstr2b_ready_on as string | undefined;
  const notYet = !!readyOn && todayIst() < readyOn;

  /** The server signs in to the GST portal (CAPTCHA / OTP box when the session is over), downloads this month's GSTR-2B,
   * imports it (replacing this period's 2B) and runs the reconciliation, all in one request. */
  async function fetchFromPortal() {
    setBusy(true);
    setMsg(null);
    try {
      const r = await withSession(tp.gstin, () => api<PortalFetch>("/gstn/fetch/gstr2b", { body: { taxpayer_id: tp.id, period, reconcile: true } }));
      const res = r.result!;
      const rec = res.reconciled;
      setMsg({
        tone: res.errors.length ? "warn" : "info",
        text: `GSTR-2B fetched from the GST portal: ${res.imported} document(s) imported${res.errors.length ? `, ${res.errors.length} issue(s)` : ""}. ` +
          (rec ? `Reconciled: ${rec.matched} matched, ${rec.mismatch} mismatch, ${rec.missing_in_2b} missing in 2B, ${rec.missing_in_books} missing in books.`
            : "The portal's 2B has no documents for this month, so there is nothing to reconcile."),
      });
      setSource("2B");
    } catch (e) {
      if (e instanceof SignInCancelled) return;
      const d = e instanceof ApiError ? (e.detail as { step?: string } | undefined) : undefined;
      setMsg({ tone: "error", text: (e as Error).message + (d?.step ? ` (portal step: ${d.step}; see GST portal > GSTR-2B for the screen)` : "") });
    } finally {
      lastFetch.reload();
      reloadAll();
      setBusy(false);
    }
  }

  async function importFile() {
    if (!file) return;
    setBusy(true);
    setMsg(null);
    const form = new FormData();
    form.set("taxpayer_id", String(tp.id));
    form.set("period", period);
    form.set("replace", "true");
    form.set("source", source);
    form.set("file", file);
    try {
      const r = await api("/recon/import", { form });
      setMsg({ tone: r.errors.length ? "warn" : "info", text: `Imported ${r.imported} documents${r.errors.length ? `; ${r.errors.length} issue(s): ${r.errors.slice(0, 3).map((e: any) => `${e.row}: ${e.message}`).join(" | ")}` : ""}. Now run reconciliation.` });
      reloadAll();
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }
  async function run() {
    setBusy(true);
    setMsg(null);
    try {
      await api("/recon/run", { body: { taxpayer_id: tp.id, period, source } });
      reloadAll();
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }
  async function act(id: string, action: "accepted" | "ignored" | "follow_up" | "resolved" | null) {
    // gap1 P2-01: follow-up and resolved ask for a short note (what was asked of the supplier, how it was fixed)
    const note = action === "follow_up" || action === "resolved" ? window.prompt(action === "follow_up" ? "What did you ask the supplier to do?" : "How was it resolved?") : null;
    if ((action === "follow_up" || action === "resolved") && note === null) return;
    try {
      await api(`/recon/results/${id}/action`, { body: { action, note } });
      reloadAll();
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    }
  }

  return (
    <>
      <Card title={`GSTR-2B for ${periodLabel(period)}`}>
        <p className="muted"><b>Fetch from GST portal</b> signs in to the portal for this client (you type the CAPTCHA, and the OTP if asked, once per session), downloads this month's GSTR-2B on the server, imports it and runs the reconciliation. Or import a file yourself: the 2B JSON downloaded from the portal (approximate format) or a CSV with columns: supplier_gstin, supplier_name, doc_type, invoice_no, invoice_date, invoice_value, taxable_value, igst, cgst, sgst, cess, itc_available. Either way, this period's data for the chosen statement is replaced. GSTR-2A uses the same columns; ITC under Rule 36(4) is judged against 2B.</p>
        <div className="row wrap gap" style={{ marginBottom: 8 }}>
          <button data-write="" className="btn primary" disabled={busy || notYet} onClick={fetchFromPortal}
            title={notYet ? `GSTR-2B for ${periodLabel(period)} is generated on the GST portal on ${fmtDate(readyOn)}` : undefined}>
            {busy ? "Working..." : "Fetch 2B from GST portal"}
          </button>
          {notYet ? (
            <span className="muted small">GSTR-2B for {periodLabel(period)} is generated on the GST portal on {fmtDate(readyOn)} (Rule 60(7)); pick an earlier month to fetch now.</span>
          ) : lastFetch.data?.fetched_at && (
            <span className="muted small">
              Last fetched {fmtDate(lastFetch.data.fetched_at)} {fmtTime(lastFetch.data.fetched_at)} by {lastFetch.data.fetched_by}
              {lastFetch.data.ok ? `: ${lastFetch.data.result?.imported ?? 0} document(s)` : ` (failed: ${lastFetch.data.error})`}
            </span>
          )}
        </div>
        <div className="row wrap gap">
          <input data-write="" type="file" accept=".json,.csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <select value={source} onChange={(e) => setSource(e.target.value as "2A" | "2B")} aria-label="Statement">
            <option value="2B">GSTR-2B (Rule 36(4))</option>
            <option value="2A">GSTR-2A (dynamic view)</option>
          </select>
          <button data-write="" className="btn" disabled={!file || busy} onClick={importFile}>Import {source}</button>
          <button data-write="" className="btn" disabled={busy} onClick={run}>Run reconciliation</button>
          <button className="btn" onClick={() => download("/reports/recon.csv", { taxpayer_id: tp.id, period }, `2B_reco_${tp.gstin}_${period}.csv`).catch((e) => setMsg({ tone: "error", text: e.message }))}>Download report (CSV)</button>
        </div>
        <Tolerance />
        {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
      </Card>
      <Async state={summary}>
        {(s) => (
          <>
            <div className="stats">
              {CATS.map(([k, label, tone]) => <Stat key={k} label={label} value={s.counts[k]} tone={tone === "blue" ? undefined : tone === "green" ? "green" : tone} />)}
              <Stat label="ITC at risk (Rs)" value={inr(s.itc_at_risk)} tone={s.itc_at_risk ? "red" : "green"} />
              <Stat label="ITC in 2B not in books (Rs)" value={inr(s.itc_unclaimed)} />
            </div>
            {s.total === 0 && <div className="state">No reconciliation results for this period yet.</div>}
          </>
        )}
      </Async>
      <div className="tabs">
        {CATS.map(([k, label]) => (
          <button key={k} className={`tab ${cat === k ? "active" : ""}`} onClick={() => setCat(k)}>
            {label} <span className="count">{summary.data?.counts[k] ?? 0}</span>
          </button>
        ))}
      </div>
      <Async state={rows} empty={(d) => d.length === 0}>
        {(list) => (
          <>
          {list[0]?.explanation && (
            <div className="notice info" data-testid="recon-help"><b>What this means:</b> {list[0].explanation} <b>What to do:</b> {list[0].suggested_action}</div>
          )}
          <div className="table-wrap">
            <table>
              <thead><tr><th>Supplier</th><th>Books</th><th>GSTR-2B</th><th>Differences</th><th className="num">ITC at risk</th><th>Action</th></tr></thead>
              <tbody>
                {list.map((r) => {
                  const x = r.books ?? r.gstr2b;
                  return (
                    <tr key={r.id} className={r.action ? "resolved" : ""}>
                      <td>{x.party_name || "-"}<div className="muted small mono">{x.gstin}</div></td>
                      <td>{r.books ? <>{r.books.invoice_no}<div className="muted small">{fmtDate(r.books.date)} | {inr(r.books.value)} | tax {inr(r.books.tax)}</div></> : "-"}</td>
                      <td>{r.gstr2b ? <>{r.gstr2b.invoice_no} {!r.gstr2b.itc_available && <Badge tone="red">ITC N</Badge>}<div className="muted small">{fmtDate(r.gstr2b.date)} | {inr(r.gstr2b.value)} | tax {inr(r.gstr2b.tax)}</div></> : "-"}</td>
                      <td>{r.differences.map((d: any) => <div key={d.field} className="small">{d.field}: {String(d.books)} vs {String(d.gstr2b)}</div>)}</td>
                      <td className="num">{inr(r.itc_at_risk)}</td>
                      <td>
                        {r.category === "matched" ? <Badge tone="green">Matched</Badge> : r.action ? (
                          <><Badge tone={r.action === "accepted" || r.action === "resolved" ? "green" : r.action === "follow_up" ? "amber" : "gray"}>{ACTION_LABEL[r.action] ?? r.action}</Badge>
                            {r.note && <div className="muted small">{r.note}</div>}
                            <button data-write="" className="btn sm ghost" onClick={() => act(r.id, null)}>Undo</button></>
                        ) : (
                          <div className="row wrap">
                            <button data-write="" className="btn sm" onClick={() => act(r.id, "follow_up")}>Follow up with supplier</button>
                            <button data-write="" className="btn sm" onClick={() => act(r.id, "resolved")}>Resolved</button>
                            <button data-write="" className="btn sm" onClick={() => act(r.id, "accepted")}>Accept</button>
                            <button data-write="" className="btn sm" onClick={() => act(r.id, "ignored")}>Ignore</button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          </>
        )}
      </Async>
    </>
  );
}

const ACTION_LABEL: Record<string, string> = { accepted: "Accepted", ignored: "Ignored", follow_up: "Following up", resolved: "Resolved" };

export default function Recon() {
  return <RequireTaxpayer title="GSTR-2B reconciliation">{(tp, period) => <Body key={`${tp.id}-${period}`} tp={tp} period={period} />}</RequireTaxpayer>;
}

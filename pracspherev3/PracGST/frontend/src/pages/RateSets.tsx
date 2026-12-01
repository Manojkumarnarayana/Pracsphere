import { useState } from "react";
import PageHeader from "../components/pr/PageHeader";
import StatusTag from "../components/pr/StatusTag";
import { api } from "../api";
import { useAccess } from "../access";
import { Async, Card, Field, fmtDate, useAsync } from "../ui";

/** gap1 P0-07 rate-set register: the GST set's status, every value's citation, and an admin's record of a
 * professional's verification. Nothing here is verified by the software itself. */
interface Verification {
  id: string; rates_version: string; verifier_name: string; verified_on: string; source: string; recorded_by: string;
  revoked_at: string | null;
}
interface RateSet {
  key: string; label: string; act: string; rates_version: string; status: "verified" | "unverified";
  verified_by: string | null; verified_on: string | null; citation_count: number; citation_note: string;
  history: Verification[]; citations: { name: string; citation: string }[];
}

const today = () => new Date().toISOString().slice(0, 10);

export default function RateSets() {
  const { isAdmin, reloadRates } = useAccess();
  const st = useAsync(() => api<RateSet>("/rate-sets/gst"), []);
  const [f, setF] = useState({ verifier_name: "", verified_on: today(), source: "", notes: "" });
  const [err, setErr] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  async function record(s: RateSet) {
    setErr(null);
    try {
      await api("/rate-sets/gst/verifications", { method: "POST", body: { ...f, notes: f.notes || null, rates_version: s.rates_version } });
      st.reload();
      reloadRates();
    } catch (e) {
      setErr((e as Error).message);
    }
  }
  async function revoke(id: string) {
    const reason = window.prompt("Reason for revoking this verification?");
    if (!reason) return;
    await api(`/rate-sets/gst/verifications/${id}/revoke`, { method: "POST", body: { reason } });
    st.reload();
    reloadRates();
  }
  return (
    <>
      <PageHeader title="Rate sets" subtitle="GST rates, fees, caps, thresholds and due days, with their sources and professional verification." />
      <Async state={st}>
        {(s) => (
          <>
            <Card title={s.label} actions={<StatusTag status={s.status}>{s.status === "verified" ? "Verified" : "Unverified"}</StatusTag>}>
              <p className="muted">{s.act} &middot; version {s.rates_version}</p>
              {s.status === "verified"
                ? <div className="notice">Verified by {s.verified_by} on {fmtDate(s.verified_on)}.</div>
                : <div className="notice warn">Not verified by a professional. Screens show the unverified banner and returns cannot be approved as final.</div>}
              <h3>Citations ({s.citation_count})</h3>
              <p className="muted small">{s.citation_note}</p>
              <div className="table-wrap">
                <table data-testid="citations-gst">
                  <thead><tr><th>Value</th><th>Source</th></tr></thead>
                  <tbody>{(all ? s.citations : s.citations.slice(0, 10)).map((c) => (
                    <tr key={c.name}><td className="mono">{c.name}</td><td>{c.citation}</td></tr>
                  ))}</tbody>
                </table>
              </div>
              {s.citations.length > 10 && <button className="btn sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${s.citations.length}`}</button>}
            </Card>
            <Card title="Verification history">
              {s.history.length === 0 ? <div className="state">No verification recorded yet.</div> : (
                <table>
                  <thead><tr><th>Version</th><th>Verified by</th><th>On</th><th>Checked against</th><th>Recorded by</th><th>State</th><th /></tr></thead>
                  <tbody>{s.history.map((v) => (
                    <tr key={v.id}>
                      <td>{v.rates_version}</td><td>{v.verifier_name}</td><td>{fmtDate(v.verified_on)}</td><td>{v.source}</td><td>{v.recorded_by}</td>
                      <td>{v.revoked_at ? <StatusTag tone="slate">Revoked</StatusTag> : v.rates_version === s.rates_version ? <StatusTag tone="green">Current</StatusTag> : <StatusTag tone="slate">Lapsed</StatusTag>}</td>
                      <td>{isAdmin && !v.revoked_at && <button className="btn sm danger" onClick={() => revoke(v.id)}>Revoke</button>}</td>
                    </tr>
                  ))}</tbody>
                </table>
              )}
            </Card>
            {isAdmin && s.status !== "verified" && (
              <Card title="Record a professional's verification">
                <p className="muted small">Record only after a qualified professional has checked every value and citation of version {s.rates_version}. A later rate change lapses it.</p>
                {err && <div className="notice error">{err}</div>}
                <div className="form-grid" data-testid="verify-form-gst">
                  <Field label="Verified by (professional)"><input value={f.verifier_name} onChange={(e) => setF({ ...f, verifier_name: e.target.value })} /></Field>
                  <Field label="Verified on"><input type="date" max={today()} value={f.verified_on} onChange={(e) => setF({ ...f, verified_on: e.target.value })} /></Field>
                  <Field label="Checked against" hint="Acts, rules and notifications used"><textarea value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })} /></Field>
                  <Field label="Notes"><textarea value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
                </div>
                <div className="row end"><button className="btn primary" disabled={f.verifier_name.length < 2 || f.source.length < 5} onClick={() => record(s)}>Record verification</button></div>
              </Card>
            )}
          </>
        )}
      </Async>
    </>
  );
}

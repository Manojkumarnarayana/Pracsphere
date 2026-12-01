import { useState } from "react";
import StatusTag from "../components/pr/StatusTag";
import { api } from "../api";
import { Taxpayer } from "../ctx";
import { Async, Card, Field, Notice, fmtDate, inr, periodLabel, useAsync } from "../ui";
import { RequireTaxpayer } from "./shared";

/** gap1 P2-01: field checks (GSTIN check character, state code, HSN digits for the turnover, GST rate in the rate set)
 * explained for a fresher, and a scan of the month's invoices for the same problems. */

type Check = { field: string; value: string; ok: boolean; severity: string; message: string; explanation: string; fix: string };

function CheckList({ checks, testId }: { checks: Check[]; testId?: string }) {
  return (
    <ul className="checks" data-testid={testId}>
      {checks.map((c, i) => (
        <li key={i} className={c.ok ? "ok" : c.severity}>
          <StatusTag tone={c.ok ? "green" : c.severity === "warning" ? "orange" : "red"}>{c.ok ? "OK" : c.severity === "warning" ? "Check" : "Error"}</StatusTag>{" "}
          <b>{c.field}</b>: {c.message}
          {!c.ok && <div className="small">{c.explanation}{c.fix && <> <b>Fix:</b> {c.fix}</>}</div>}
        </li>
      ))}
    </ul>
  );
}

function Body({ tp, period }: { tp: Taxpayer; period: string }) {
  const [f, setF] = useState({ gstin: "", state_code: "", hsn: "", rate: "" });
  const [res, setRes] = useState<Check[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const scan = useAsync(() => api<any>("/validate/period", { params: { taxpayer_id: tp.id, period } }), [tp.id, period]);
  async function check() {
    setErr(null);
    try {
      const body: Record<string, unknown> = { turnover: tp.aggregate_turnover };
      for (const [k, v] of Object.entries(f)) if (v.trim()) body[k] = v.trim();
      setRes((await api<{ checks: Check[] }>("/validate/fields", { body })).checks);
    } catch (e) {
      setErr((e as Error).message);
    }
  }
  return (
    <>
      <Card title="Check a value">
        <p className="muted small">Type any of these to see whether it is right and why. HSN digits are judged against {tp.trade_name || tp.legal_name}'s turnover (Rs {inr(tp.aggregate_turnover)}).</p>
        <div className="form-grid cols3">
          <Field label="GSTIN"><input className="mono" aria-label="GSTIN to check" maxLength={20} value={f.gstin} onChange={(e) => setF({ ...f, gstin: e.target.value })} /></Field>
          <Field label="State code"><input aria-label="State code to check" maxLength={4} value={f.state_code} onChange={(e) => setF({ ...f, state_code: e.target.value })} /></Field>
          <Field label="HSN / SAC"><input aria-label="HSN to check" maxLength={10} value={f.hsn} onChange={(e) => setF({ ...f, hsn: e.target.value })} /></Field>
          <Field label="GST rate (%)"><input aria-label="Rate to check" maxLength={6} value={f.rate} onChange={(e) => setF({ ...f, rate: e.target.value })} /></Field>
        </div>
        <div className="row"><button className="btn primary" onClick={check} disabled={!Object.values(f).some((v) => v.trim())}>Check</button></div>
        {err && <Notice tone="error">{err}</Notice>}
        {res && <CheckList checks={res} testId="check-results" />}
      </Card>
      <Card title={`Invoices of ${periodLabel(period)}`}>
        <Async state={scan}>
          {(d) => (
            <>
              <p className="muted small">{d.checked} invoice(s) checked; {d.with_problems} with problems. HSN needs at least {d.hsn_min_digits} digits at this turnover (unverified rate set).</p>
              {d.rows.length === 0 ? <div className="state">No problems found in this month's invoices.</div> : (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Invoice</th><th>Party</th><th>Problems</th></tr></thead>
                    <tbody>
                      {d.rows.map((r: any) => (
                        <tr key={r.invoice_id}>
                          <td><b>{r.invoice_no}</b><div className="muted small">{r.direction === "outward" ? "Sale" : "Purchase"}, {fmtDate(r.invoice_date)}</div></td>
                          <td>{r.party_name || "-"}</td>
                          <td><CheckList checks={r.problems} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </Async>
      </Card>
    </>
  );
}

export default function DataChecks() {
  return <RequireTaxpayer title="Data checks">{(tp, period) => <Body key={`${tp.id}-${period}`} tp={tp} period={period} />}</RequireTaxpayer>;
}

import { Fragment, useEffect, useState } from "react";
import { api } from "../api";
import { Taxpayer } from "../ctx";
import { Async, Card, Field, Notice, Stat, inr, periodLabel, useAsync } from "../ui";
import { DataGrid } from "./shared";

const HEADS = ["igst", "cgst", "sgst", "cess"] as const;
const sumHeads = (o: Record<string, number> | undefined) => HEADS.reduce((a, h) => a + Number(o?.[h] ?? 0), 0);

function useWorking(tp: Taxpayer, returnType: string, period: string) {
  const state = useAsync(() => api<any>("/workings", { params: { taxpayer_id: tp.id, return_type: returnType, period } }), [tp.id, returnType, period]);
  const save = async (data: any) => {
    await api("/workings", { method: "PUT", body: { taxpayer_id: tp.id, return_type: returnType, period, data } });
    state.reload();
  };
  return { data: state.data?.data as any, loaded: !!state.data, save };
}

function HeadInputs({ value, onChange }: { value: Record<string, string>; onChange: (v: Record<string, string>) => void }) {
  return (
    <div className="row wrap gap">
      {HEADS.map((h) => (
        <label key={h} className="inline">{h.toUpperCase()}
          <input type="number" style={{ width: 120 }} value={value[h] ?? ""} onChange={(e) => onChange({ ...value, [h]: e.target.value })} />
        </label>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ GSTR-9C */
export function Gstr9c({ tp, fy }: { tp: Taxpayer; fy: string }) {
  const w = useWorking(tp, "GSTR-9C", fy);
  const [f, setF] = useState<any>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (w.loaded) setF({ audited_turnover: "", audited_taxable_turnover: "", adjustments: [], audited_tax: {}, audited_itc: {}, reasons: {}, ...(w.data || {}) });
  }, [w.loaded, w.data]);
  const res = useAsync(() => api<any>("/gstr9c", { params: { taxpayer_id: tp.id, fy } }), [tp.id, fy, tick]);
  const [err, setErr] = useState<string | null>(null);
  async function save() {
    setErr(null);
    try {
      await w.save(f);
      setTick((t) => t + 1);
    } catch (e) {
      setErr((e as Error).message);
    }
  }
  return (
    <Card title={`GSTR-9C reconciliation - FY ${fy}`}>
      {f && (
        <>
          <div className="form-grid cols3">
            <Field label="Turnover per audited financial statements (Rs)"><input type="number" value={f.audited_turnover} onChange={(e) => setF({ ...f, audited_turnover: e.target.value })} /></Field>
            <Field label="Taxable turnover after adjustments (Rs)" hint="Table 7"><input type="number" value={f.audited_taxable_turnover} onChange={(e) => setF({ ...f, audited_taxable_turnover: e.target.value })} /></Field>
          </div>
          <h3>Adjustments (table 5, + or -)</h3>
          {f.adjustments.map((a: any, i: number) => (
            <div key={i} className="row wrap gap">
              <input style={{ minWidth: 320 }} placeholder="e.g. Unbilled revenue at the end of the year" value={a.label}
                     onChange={(e) => setF({ ...f, adjustments: f.adjustments.map((x: any, j: number) => (j === i ? { ...x, label: e.target.value } : x)) })} />
              <input type="number" style={{ width: 160 }} value={a.amount}
                     onChange={(e) => setF({ ...f, adjustments: f.adjustments.map((x: any, j: number) => (j === i ? { ...x, amount: e.target.value } : x)) })} />
              <button className="btn sm danger" onClick={() => setF({ ...f, adjustments: f.adjustments.filter((_: any, j: number) => j !== i) })}>x</button>
            </div>
          ))}
          <button className="btn sm" onClick={() => setF({ ...f, adjustments: [...f.adjustments, { label: "", amount: "" }] })}>Add adjustment</button>
          <h3>Tax payable per books (table 9)</h3>
          <HeadInputs value={f.audited_tax} onChange={(v) => setF({ ...f, audited_tax: v })} />
          <h3>ITC per audited books (table 12)</h3>
          <HeadInputs value={f.audited_itc} onChange={(v) => setF({ ...f, audited_itc: v })} />
          <div className="form-grid cols3">
            {["5", "7", "9", "12"].map((t) => (
              <Field key={t} label={`Reasons for table ${t} difference`}>
                <input value={f.reasons?.[t] ?? ""} onChange={(e) => setF({ ...f, reasons: { ...f.reasons, [t]: e.target.value } })} />
              </Field>
            ))}
          </div>
          <div className="row end"><button data-write="" className="btn primary" onClick={save}>Save and reconcile</button></div>
          {err && <Notice tone="error">{err}</Notice>}
        </>
      )}
      <Async state={res}>
        {(r) => (
          <>
            {r.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
            <div className="stats compact">
              <Stat label="Turnover after adjustments" value={inr(r.table5_turnover.adjusted_turnover)} />
              <Stat label="Turnover in GSTR-9 (books)" value={inr(r.table5_turnover.turnover_in_gstr9)} />
              <Stat label="Unreconciled turnover" value={r.table5_turnover.unreconciled === null ? "-" : inr(r.table5_turnover.unreconciled)} tone={r.table5_turnover.unreconciled ? "red" : r.table5_turnover.unreconciled === 0 ? "green" : undefined} />
              <Stat label="Unreconciled tax" value={r.table9_tax.unreconciled ? inr(sumHeads(r.table9_tax.unreconciled)) : "-"} tone={r.table9_tax.unreconciled ? (sumHeads(r.table9_tax.unreconciled) ? "amber" : "green") : undefined} />
              <Stat label="Unreconciled ITC" value={r.table12_itc.unreconciled ? inr(sumHeads(r.table12_itc.unreconciled)) : "-"} tone={r.table12_itc.unreconciled ? (sumHeads(r.table12_itc.unreconciled) ? "amber" : "green") : undefined} />
            </div>
            {r.gaps.map((g: string) => <Notice key={g} tone={r.table5_turnover.unreconciled === null ? "info" : "warn"}>{g}</Notice>)}
          </>
        )}
      </Async>
    </Card>
  );
}

/* ------------------------------------------------------------------ GSTR-6 */
export function Gstr6({ tp, period }: { tp: Taxpayer; period: string }) {
  const res = useAsync(() => api<any>("/gstr6", { params: { taxpayer_id: tp.id, period } }), [tp.id, period]);
  const [rows, setRows] = useState<any[] | null>(null);
  useEffect(() => { if (res.data) setRows(res.data.recipients.map((r: any) => ({ ...r }))); }, [res.data]);
  async function save() {
    await api("/workings", { method: "PUT", body: { taxpayer_id: tp.id, return_type: "GSTR-6", period, data: { recipients: (rows ?? []).map((r) => ({ ...r, turnover: Number(r.turnover || 0) })) } } });
    res.reload();
  }
  return (
    <Card title={`GSTR-6 (ISD) distribution - ${periodLabel(period)}`}>
      <p className="muted small">ITC on this ISD's purchase documents for the month is distributed to its units (same PAN) in proportion to their turnover. Enter each unit and its turnover for the relevant period.</p>
      {rows && (
        <>
          {rows.map((r, i) => (
            <div key={i} className="row wrap gap">
              <input className="mono" maxLength={15} placeholder="Unit GSTIN" value={r.gstin} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, gstin: e.target.value.toUpperCase() } : x)))} />
              <input placeholder="Unit name" value={r.name} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
              <input type="number" placeholder="Turnover (Rs)" value={r.turnover} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, turnover: e.target.value } : x)))} />
              <button className="btn sm danger" onClick={() => setRows(rows.filter((_, j) => j !== i))}>x</button>
            </div>
          ))}
          <div className="row gap">
            <button className="btn sm" onClick={() => setRows([...rows, { gstin: "", name: "", turnover: "" }])}>Add unit</button>
            <button data-write="" className="btn primary sm" onClick={save}>Save and distribute</button>
          </div>
        </>
      )}
      <Async state={res}>
        {(g) => (
          <>
            {g.errors.map((e: string) => <Notice key={e} tone="error">{e}</Notice>)}
            <div className="stats compact">
              <Stat label="Documents received" value={g.documents} />
              <Stat label="Eligible ITC to distribute" value={inr(sumHeads(g.itc_received_eligible))} />
              <Stat label="Ineligible ITC" value={inr(sumHeads(g.itc_received_ineligible))} />
              <Stat label="Distributed (eligible)" value={inr(sumHeads(g.distributed_eligible))} />
            </div>
            {g.distribution.length > 0 && <DataGrid rows={g.distribution} />}
            {g.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
          </>
        )}
      </Async>
    </Card>
  );
}

/* ------------------------------------------------------------------ Refunds */
export function Refund({ tp, period, onClaim }: { tp: Taxpayer; period: string; onClaim?: () => void }) {
  const [p, setP] = useState({ kind: "zero_rated", from_period: period, to_period: period, capital_goods_itc: "0", input_services_itc: "0", inverted_turnover: "0", inverted_tax: "0",
                               excess_igst: "0", excess_cgst: "0", excess_sgst: "0", excess_cess: "0" });
  const [claimMsg, setClaimMsg] = useState<string | null>(null);
  async function startClaim() {
    await api("/refund-claims", { body: { taxpayer_id: tp.id, kind: p.kind, from_period: p.from_period, to_period: p.to_period, amount_claimed: out.refund } });
    setClaimMsg("Refund claim started; track it under Refund claims below.");
    onClaim?.();
  }
  const [out, setOut] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  async function run() {
    setErr(null);
    try {
      setOut(await api("/refund", { params: { taxpayer_id: tp.id, ...p } }));
    } catch (e) {
      setOut(null);
      setErr((e as Error).message);
    }
  }
  return (
    <Card title="Refund working (RFD-01)">
      <div className="form-grid cols3">
        <Field label="Refund of"><select value={p.kind} onChange={(e) => setP({ ...p, kind: e.target.value })}>
          <option value="zero_rated">ITC on exports / SEZ under LUT (Rule 89(4))</option>
          <option value="inverted">Inverted duty structure (Rule 89(5))</option>
          <option value="with_payment">Tax paid on exports / SEZ supplies (with payment)</option>
          <option value="deemed_export">Tax paid on deemed exports</option>
          <option value="excess_cash">Excess balance in the cash ledger</option>
        </select></Field>
        <Field label="From period (MMYYYY)"><input value={p.from_period} onChange={(e) => setP({ ...p, from_period: e.target.value })} /></Field>
        <Field label="To period (MMYYYY)"><input value={p.to_period} onChange={(e) => setP({ ...p, to_period: e.target.value })} /></Field>
        {(p.kind === "zero_rated" || p.kind === "inverted") && <Field label="ITC on capital goods to exclude (Rs)"><input type="number" value={p.capital_goods_itc} onChange={(e) => setP({ ...p, capital_goods_itc: e.target.value })} /></Field>}
        {p.kind === "excess_cash" && (["igst", "cgst", "sgst", "cess"] as const).map((h) => (
          <Field key={h} label={`Excess ${h.toUpperCase()} in the cash ledger (Rs)`}><input type="number" value={(p as any)[`excess_${h}`]} onChange={(e) => setP({ ...p, [`excess_${h}`]: e.target.value })} /></Field>
        ))}
        {p.kind === "inverted" && (
          <>
            <Field label="ITC on input services to exclude (Rs)"><input type="number" value={p.input_services_itc} onChange={(e) => setP({ ...p, input_services_itc: e.target.value })} /></Field>
            <Field label="Turnover of inverted rated supply (Rs)"><input type="number" value={p.inverted_turnover} onChange={(e) => setP({ ...p, inverted_turnover: e.target.value })} /></Field>
            <Field label="Tax payable on that supply (Rs)"><input type="number" value={p.inverted_tax} onChange={(e) => setP({ ...p, inverted_tax: e.target.value })} /></Field>
          </>
        )}
      </div>
      <div className="row end"><button className="btn primary" onClick={run}>Work out refund</button></div>
      {err && <Notice tone="error">{err}</Notice>}
      {out && (
        <>
          <div className="stats compact">
            <Stat label="Zero-rated turnover (books)" value={inr(out.books.zero_rated_turnover)} />
            <Stat label="Adjusted total turnover (books)" value={inr(out.books.adjusted_total_turnover)} />
            <Stat label="ITC availed (books)" value={inr(out.books.itc_availed_books)} />
            <Stat label="Refund claimable (Rs)" value={inr(out.refund)} tone="green" />
          </div>
          {out.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
          <div className="row end"><button data-write="" className="btn" disabled={!out.refund} onClick={startClaim}>Start a refund claim for Rs {inr(out.refund)}</button></div>
          {claimMsg && <Notice>{claimMsg}</Notice>}
        </>
      )}
    </Card>
  );
}

/* ------------------------------------------------------------------ Refund claims (checklist) */
export function RefundClaims({ tp, version }: { tp: Taxpayer; version: number }) {
  const list = useAsync(() => api<any[]>("/refund-claims", { params: { taxpayer_id: tp.id } }), [tp.id, version]);
  const [open, setOpen] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>) => {
    setErr(null);
    try {
      await fn();
      list.reload();
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  return (
    <Card title="Refund claims">
      <p className="muted small">Each claim is a checklist: tick steps in any order. Approval must be by a different person from the preparer; filing needs the approval and the ARN. Interest at 6% (VERIFY) runs if the refund is paid more than 60 days after filing.</p>
      {err && <Notice tone="error">{err}</Notice>}
      <Async state={list} empty={(d) => d.length === 0}>
        {(rows) => (
          <div className="table-wrap"><table>
            <thead><tr><th>Refund</th><th>Period</th><th className="num">Claimed</th><th className="num">Sanctioned</th><th>ARN</th><th>Checklist</th><th className="num">Interest on delay</th><th /></tr></thead>
            <tbody>
              {rows.map((c) => (
                <Fragment key={c.id}>
                  <tr>
                    <td>{c.kind_label}</td>
                    <td>{periodLabel(c.from_period)} - {periodLabel(c.to_period)}</td>
                    <td className="num">{inr(c.amount_claimed)}</td>
                    <td className="num">{inr(c.amount_sanctioned)}</td>
                    <td className="mono">{c.arn || "-"}</td>
                    <td><button className="btn sm" onClick={() => setOpen(open === c.id ? null : c.id)}>{c.steps_done} / {c.steps_total} done</button></td>
                    <td className="num">{c.interest_on_delay.interest ? inr(c.interest_on_delay.interest) : "-"}</td>
                    <td className="row end"><button data-write="" className="btn sm danger" onClick={() => run(() => api(`/refund-claims/${c.id}`, { method: "DELETE" }))}>x</button></td>
                  </tr>
                  {open === c.id && (
                    <tr className="detail"><td colSpan={8}>
                      <ClaimFacts c={c} onSave={(body) => run(() => api(`/refund-claims/${c.id}`, { method: "PATCH", body }))} />
                      <ul className="checklist">
                        {c.steps.map((s: any) => (
                          <li key={s.key} className={s.done ? "done" : s.locked ? "locked" : ""}>
                            <label className="check">
                              <input type="checkbox" checked={s.done} disabled={!s.done && s.locked}
                                     onChange={() => run(() => api(`/refund-claims/${c.id}/steps/${s.key}`, { method: "PUT", body: { done: !s.done } }))} />
                              <span>{s.label}</span>
                            </label>
                            {s.done && <small className="muted"> {s.by}</small>}
                            {!s.done && s.locked && <small className="muted"> {s.lock_reason}</small>}
                          </li>
                        ))}
                      </ul>
                      {c.sanction_due_by && <p className="muted small">Order due by {c.sanction_due_by} (60 days from filing).</p>}
                    </td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table></div>
        )}
      </Async>
    </Card>
  );
}

function ClaimFacts({ c, onSave }: { c: any; onSave: (b: any) => void }) {
  const [f, setF] = useState<any>({ arn: c.arn ?? "", filed_date: c.filed_date ?? "", ack_date: c.ack_date ?? "", amount_claimed: c.amount_claimed,
                                    amount_sanctioned: c.amount_sanctioned, amount_rejected: c.amount_rejected, sanction_date: c.sanction_date ?? "", paid_date: c.paid_date ?? "" });
  const dateOrNull = (v: string) => (v ? v : null);
  return (
    <div className="form-grid cols3">
      <Field label="ARN"><input className="mono" value={f.arn} onChange={(e) => setF({ ...f, arn: e.target.value })} /></Field>
      <Field label="Filed on"><input type="date" value={f.filed_date} onChange={(e) => setF({ ...f, filed_date: e.target.value })} /></Field>
      <Field label="Acknowledged on (RFD-02)"><input type="date" value={f.ack_date} onChange={(e) => setF({ ...f, ack_date: e.target.value })} /></Field>
      <Field label="Amount claimed (Rs)"><input type="number" value={f.amount_claimed} onChange={(e) => setF({ ...f, amount_claimed: e.target.value })} /></Field>
      <Field label="Amount sanctioned (Rs)"><input type="number" value={f.amount_sanctioned} onChange={(e) => setF({ ...f, amount_sanctioned: e.target.value })} /></Field>
      <Field label="Amount rejected (Rs)"><input type="number" value={f.amount_rejected} onChange={(e) => setF({ ...f, amount_rejected: e.target.value })} /></Field>
      <Field label="Order date (RFD-06)"><input type="date" value={f.sanction_date} onChange={(e) => setF({ ...f, sanction_date: e.target.value })} /></Field>
      <Field label="Refund received on"><input type="date" value={f.paid_date} onChange={(e) => setF({ ...f, paid_date: e.target.value })} /></Field>
      <div className="row end"><button data-write="" className="btn sm primary" onClick={() => onSave({
        arn: f.arn, filed_date: dateOrNull(f.filed_date), ack_date: dateOrNull(f.ack_date), amount_claimed: Number(f.amount_claimed || 0),
        amount_sanctioned: Number(f.amount_sanctioned || 0), amount_rejected: Number(f.amount_rejected || 0),
        sanction_date: dateOrNull(f.sanction_date), paid_date: dateOrNull(f.paid_date) })}>Save details</button></div>
    </div>
  );
}

/* ------------------------------------------------------------------ GSTR-5 (non-resident) and GSTR-11 (UIN) */
export function Gstr5({ tp, period }: { tp: Taxpayer; period: string }) {
  const s = useAsync(() => api<any>("/gstr5", { params: { taxpayer_id: tp.id, period } }), [tp.id, period]);
  return (
    <Card title={`GSTR-5 (non-resident) - ${periodLabel(period)}`}>
      <Async state={s}>
        {(g) => (
          <>
            <div className="stats compact">
              <Stat label="Imports (taxable)" value={inr(g.imports_3.taxable)} />
              <Stat label="Outward B2B" value={inr(g.outward_b2b.taxable)} />
              <Stat label="Outward B2C" value={inr(g.outward_b2c.taxable)} />
              <Stat label="Tax liability" value={inr(sumHeads(g.liability))} />
              <Stat label="ITC on imports" value={inr(sumHeads(g.itc_on_imports))} />
              <Stat label="Cash payable (Rs)" value={inr(g.total_cash)} tone={g.total_cash ? "amber" : "green"} />
            </div>
            {g.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
          </>
        )}
      </Async>
    </Card>
  );
}

export function Gstr11({ tp, period, onClaim }: { tp: Taxpayer; period: string; onClaim?: () => void }) {
  const s = useAsync(() => api<any>("/gstr11", { params: { taxpayer_id: tp.id, period } }), [tp.id, period]);
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <Card title={`GSTR-11 (UIN holder) - quarter containing ${periodLabel(period)}`}>
      <Async state={s}>
        {(g) => (
          <>
            <div className="stats compact">
              <Stat label="Invoices received" value={g.invoices_3.length} />
              <Stat label="Tax paid (refund claim, Rs)" value={inr(g.refund_claim)} tone="green" />
            </div>
            {g.invoices_3.length > 0 && <DataGrid rows={g.invoices_3} />}
            {g.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
            <div className="row end"><button data-write="" className="btn" disabled={!g.refund_claim} onClick={async () => {
              await api("/refund-claims", { body: { taxpayer_id: tp.id, kind: "uin", from_period: g.periods[0], to_period: g.periods[2], amount_claimed: g.refund_claim } });
              setMsg("Refund claim (RFD-10) started; track it under Refund claims.");
              onClaim?.();
            }}>Start RFD-10 refund claim</button></div>
            {msg && <Notice>{msg}</Notice>}
          </>
        )}
      </Async>
    </Card>
  );
}

/* ------------------------------------------------------------------ GSTR-10 */
const blankItem = { description: "", kind: "input", hsn: "", invoice_date: "", itc: {}, output_tax: {} };

export function Gstr10({ tp }: { tp: Taxpayer }) {
  const w = useWorking(tp, "GSTR-10", "FINAL");
  const [f, setF] = useState<any>(null);
  const [tick, setTick] = useState(0);
  const [msg, setMsg] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  useEffect(() => { if (w.loaded) setF({ cancellation_date: "", order_date: "", items: [], ...(w.data || {}) }); }, [w.loaded, w.data]);
  const res = useAsync(() => api<any>("/gstr10", { params: { taxpayer_id: tp.id } }), [tp.id, tick], !!w.data?.cancellation_date);
  const setItem = (i: number, patch: any) => setF({ ...f, items: f.items.map((x: any, j: number) => (j === i ? { ...x, ...patch } : x)) });
  async function save() {
    setMsg(null);
    try {
      await w.save(f);
      setTick((t) => t + 1);
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    }
  }
  async function track() {
    try {
      const r = await api("/gstr10/track", { method: "POST", params: { taxpayer_id: tp.id } });
      setMsg({ tone: "info", text: `GSTR-10 is in the returns tracker, due ${r.due_date}.` });
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    }
  }
  return (
    <Card title="GSTR-10 final return (registration cancelled)">
      {f && (
        <>
          <div className="form-grid cols3">
            <Field label="Effective date of cancellation"><input type="date" value={f.cancellation_date} onChange={(e) => setF({ ...f, cancellation_date: e.target.value })} /></Field>
            <Field label="Date of cancellation order" hint="Due date runs from the later of the two"><input type="date" value={f.order_date} onChange={(e) => setF({ ...f, order_date: e.target.value })} /></Field>
          </div>
          <h3>Stock held on the day before cancellation</h3>
          {f.items.map((it: any, i: number) => (
            <div key={i} className="row wrap gap">
              <input placeholder="Description" value={it.description} onChange={(e) => setItem(i, { description: e.target.value })} />
              <select value={it.kind} onChange={(e) => setItem(i, { kind: e.target.value })}>
                <option value="input">Inputs</option><option value="semi_finished">Semi-finished goods</option>
                <option value="finished">Finished goods</option><option value="capital">Capital goods</option>
              </select>
              {it.kind === "capital" && <input type="date" title="Purchase invoice date" value={it.invoice_date} onChange={(e) => setItem(i, { invoice_date: e.target.value })} />}
              <label className="inline">ITC CGST <input type="number" style={{ width: 100 }} value={it.itc.cgst ?? ""} onChange={(e) => setItem(i, { itc: { ...it.itc, cgst: e.target.value } })} /></label>
              <label className="inline">SGST <input type="number" style={{ width: 100 }} value={it.itc.sgst ?? ""} onChange={(e) => setItem(i, { itc: { ...it.itc, sgst: e.target.value } })} /></label>
              <label className="inline">IGST <input type="number" style={{ width: 100 }} value={it.itc.igst ?? ""} onChange={(e) => setItem(i, { itc: { ...it.itc, igst: e.target.value } })} /></label>
              <label className="inline">Output tax on value <input type="number" style={{ width: 110 }} value={it.output_tax.igst ?? ""} title="Tax at transaction value (enter the total as IGST)" onChange={(e) => setItem(i, { output_tax: { igst: e.target.value } })} /></label>
              <button className="btn sm danger" onClick={() => setF({ ...f, items: f.items.filter((_: any, j: number) => j !== i) })}>x</button>
            </div>
          ))}
          <div className="row gap">
            <button className="btn sm" onClick={() => setF({ ...f, items: [...f.items, { ...blankItem }] })}>Add stock item</button>
            <button data-write="" className="btn primary sm" disabled={!f.cancellation_date} onClick={save}>Save and compute</button>
            <button data-write="" className="btn sm" disabled={!w.data?.cancellation_date} onClick={track}>Add GSTR-10 to returns tracker</button>
          </div>
          {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
        </>
      )}
      {w.data?.cancellation_date && (
        <Async state={res}>
          {(g) => (
            <>
              <div className="stats compact">
                <Stat label="Amount payable (Rs)" value={inr(g.total_payable)} tone={g.total_payable ? "amber" : "green"} />
                <Stat label="Due date" value={g.due_date} />
              </div>
              {g.items.length > 0 && <DataGrid rows={g.items} />}
              {g.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
            </>
          )}
        </Async>
      )}
    </Card>
  );
}

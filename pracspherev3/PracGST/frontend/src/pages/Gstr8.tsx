import { useState } from "react";
import { api, download } from "../api";
import { Taxpayer } from "../ctx";
import { Async, Card, Field, Notice, Stat, inr, periodLabel, useAsync } from "../ui";
import { DataGrid, RequireTaxpayer } from "./shared";

const empty = { supplier_gstin: "", supplier_name: "", to_registered: true, inter_state: false, gross_value: "", returned_value: "0", original_period: "" };

type Kind = "gstr8" | "gstr7";
const K = {
  gstr8: { flag: "is_ecom_operator" as const, form: "GSTR-8", who: "Seller", tax: "TCS", value: "Gross supplies (Rs)",
           off: 'GSTR-8 is for e-commerce operators that collect TCS. Tick "E-commerce operator" on this client in Taxpayers to use it.' },
  gstr7: { flag: "is_tds_deductor" as const, form: "GSTR-7", who: "Deductee (supplier)", tax: "TDS", value: "Amount paid, excluding tax (Rs)",
           off: 'GSTR-7 is for deductors under Section 51 (government departments and notified bodies). Tick "TDS deductor" on this client in Taxpayers.' },
};

function Body({ tp, period, kind }: { tp: Taxpayer; period: string; kind: Kind }) {
  const k = K[kind];
  const [f, setF] = useState<any>(empty);
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState<{ tone: "info" | "warn" | "error"; text: string } | null>(null);
  const built = useAsync(() => api<any>(`/${kind}`, { params: { taxpayer_id: tp.id, period } }), [tp.id, period], !!tp[k.flag]);
  const entries = useAsync(() => api<any[]>(`/${kind}/entries`, { params: { taxpayer_id: tp.id, period } }), [tp.id, period], !!tp[k.flag]);
  const reload = () => { built.reload(); entries.reload(); };
  if (!tp[k.flag]) {
    return <Notice>{k.off}</Notice>;
  }
  async function save() {
    setMsg(null);
    try {
      await api(`/${kind}/entries`, { method: "PUT", body: { ...f, taxpayer_id: tp.id, period, gross_value: Number(f.gross_value || 0), returned_value: Number(f.returned_value || 0) } });
      setF(empty);
      reload();
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    }
  }
  async function importCsv() {
    if (!file) return;
    const form = new FormData();
    form.set("taxpayer_id", tp.id);
    form.set("period", period);
    form.set("file", file);
    try {
      const r = await api(`/${kind}/import`, { form });
      setMsg({ tone: r.errors.length ? "warn" : "info", text: `Saved ${r.saved} row(s)${r.errors.length ? `; ${r.errors.length} skipped: ${r.errors.slice(0, 3).map((e: any) => `row ${e.row}: ${e.message}`).join(" | ")}` : ""}.` });
      reload();
    } catch (e) {
      setMsg({ tone: "error", text: (e as Error).message });
    }
  }
  async function remove(id: string) {
    await api(`/${kind}/entries/${id}`, { method: "DELETE" });
    reload();
  }
  return (
    <>
      <Notice>Record keeping and computation only. The {k.tax} rate and the JSON layout are approximations; verify before filing.</Notice>
      <Card title={`${kind === "gstr8" ? "Sellers' supplies through the platform" : "Payments to suppliers"} - ${periodLabel(period)}`}
            actions={<button className="btn" onClick={() => download(`/${kind}/json`, { taxpayer_id: tp.id, period }, `${k.form.replace("-", "")}_${tp.gstin}_${period}.json`)}>Download JSON</button>}>
        <div className="form-grid cols3">
          <Field label={`${k.who} GSTIN`}><input className="mono" maxLength={15} value={f.supplier_gstin} onChange={(e) => setF({ ...f, supplier_gstin: e.target.value.toUpperCase() })} /></Field>
          <Field label={`${k.who} name`}><input value={f.supplier_name} onChange={(e) => setF({ ...f, supplier_name: e.target.value })} /></Field>
          <Field label={k.value}><input type="number" min={0} value={f.gross_value} onChange={(e) => setF({ ...f, gross_value: e.target.value })} /></Field>
          <Field label={kind === "gstr8" ? "Supplies returned (Rs)" : "Less: payments reversed (Rs)"}><input type="number" min={0} value={f.returned_value} onChange={(e) => setF({ ...f, returned_value: e.target.value })} /></Field>
          <Field label="Amends month (MMYYYY)" hint="Only to correct a row filed in an earlier month"><input value={f.original_period} onChange={(e) => setF({ ...f, original_period: e.target.value.trim() })} /></Field>
          {kind === "gstr8" && <label className="check"><input type="checkbox" checked={f.to_registered} onChange={(e) => setF({ ...f, to_registered: e.target.checked })} /> Supplies to registered persons</label>}
          <label className="check"><input type="checkbox" checked={f.inter_state} onChange={(e) => setF({ ...f, inter_state: e.target.checked })} /> Inter-state ({k.tax} as IGST)</label>
        </div>
        <div className="row wrap gap end">
          <input data-write="" type="file" accept=".csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <button data-write="" className="btn" disabled={!file} onClick={importCsv}>Import CSV</button>
          <button data-write="" className="btn primary" disabled={!f.supplier_gstin || !f.gross_value} onClick={save}>Save row</button>
        </div>
        <p className="muted small">CSV columns: supplier_gstin, supplier_name, to_registered (Y/N), inter_state (Y/N), gross_value, returned_value, original_period (amendments only). {k.tax} is worked out on the net value unless entered.</p>
        {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
      </Card>
      <Async state={built}>
        {(g) => (
          <Card title={`${k.form} summary and ${k.tax} payable`}>
            {g.notes.map((n: string) => <p key={n} className="muted small">{n}</p>)}
            <div className="stats compact">
              <Stat label="Counterparties" value={g.sellers} />
              <Stat label={`${k.tax} IGST`} value={inr(g.tcs_payable.igst)} />
              <Stat label={`${k.tax} CGST + SGST`} value={inr(g.tcs_payable.cgst + g.tcs_payable.sgst)} />
              <Stat label={`Total ${k.tax} incl. amendments (Rs)`} value={inr(g.total_tcs)} />
            </div>
            <DataGrid rows={g.table3} />
            {g.table4_amendments.length > 0 && <><h3>Amendments of earlier months</h3><DataGrid rows={g.table4_amendments} /></>}
          </Card>
        )}
      </Async>
      <Async state={entries} empty={(d) => d.length === 0}>
        {(rows) => (
          <Card title="Entries">
            <div className="table-wrap"><table>
              <thead><tr><th>{k.who}</th>{kind === "gstr8" && <th>To</th>}<th>Supply</th><th>Amends</th><th className="num">Net (Rs)</th><th className="num">{k.tax} (Rs)</th><th /></tr></thead>
              <tbody>{rows.map((e) => (
                <tr key={e.id}>
                  <td className="mono">{e.supplier_gstin} <span className="muted">{e.supplier_name}</span></td>
                  {kind === "gstr8" && <td>{e.to_registered ? "Registered" : "Unregistered"}</td>}
                  <td>{e.inter_state ? "Inter-state" : "Intra-state"}</td>
                  <td>{e.original_period ? periodLabel(e.original_period) : "-"}</td>
                  <td className="num">{inr(e.net_value)}</td>
                  <td className="num">{inr(Number(e.igst) + Number(e.cgst) + Number(e.sgst))}</td>
                  <td className="row end"><button data-write="" className="btn sm danger" onClick={() => remove(e.id)}>x</button></td>
                </tr>))}
              </tbody>
            </table></div>
          </Card>
        )}
      </Async>
    </>
  );
}

export default function Gstr8() {
  return <RequireTaxpayer title="GSTR-8 (e-commerce TCS)">{(tp, period) => <Body key={tp.id} tp={tp} period={period} kind="gstr8" />}</RequireTaxpayer>;
}

export function Gstr7() {
  return <RequireTaxpayer title="GSTR-7 (TDS by deductors)">{(tp, period) => <Body key={tp.id} tp={tp} period={period} kind="gstr7" />}</RequireTaxpayer>;
}

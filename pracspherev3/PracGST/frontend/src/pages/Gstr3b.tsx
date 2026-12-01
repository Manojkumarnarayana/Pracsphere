import { useState } from "react";
import { api, download } from "../api";
import { Taxpayer } from "../ctx";
import { Async, Card, Modal, Notice, Stat, inr, periodLabel, useAsync } from "../ui";
import { RequireTaxpayer } from "./shared";

type V = Record<string, number>;
function HeadTable({ rows, taxable = true }: { rows: { label: string; v: V }[]; taxable?: boolean }) {
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>Nature</th>{taxable && <th className="num">Taxable value</th>}<th className="num">IGST</th><th className="num">CGST</th><th className="num">SGST</th><th className="num">Cess</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label}>
              <td>{r.label}</td>
              {taxable && <td className="num">{inr(r.v.taxable)}</td>}
              <td className="num">{inr(r.v.igst)}</td><td className="num">{inr(r.v.cgst)}</td><td className="num">{inr(r.v.sgst)}</td><td className="num">{inr(r.v.cess)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const GROUPS: { key: string; label: string }[] = [
  { key: "opening_credit", label: "Opening ITC credit ledger balance" },
  { key: "cash_balance", label: "Cash ledger balance available" },
  { key: "tcs_credit", label: "TCS credit accepted from operators (GSTR-8) into cash ledger" },
  { key: "tds_credit", label: "TDS credit accepted from deductors (GSTR-7) into cash ledger" },
  { key: "interest", label: "Interest payable (cash)" },
  { key: "late_fee", label: "Late fee payable (cash)" },
  { key: "itc_reversal_rules", label: "Extra ITC reversal - Rules 38/42/43/17(5) (4B1)" },
  { key: "itc_reversal_other", label: "Extra ITC reversal - others (4B2)" },
  { key: "itc_ineligible_16_4", label: "Ineligible ITC u/s 16(4) (4D1)" },
];
const HEADS = ["igst", "cgst", "sgst", "cess"];

function InputsModal({ tp, period, initial, onClose, onSaved }: { tp: Taxpayer; period: string; initial: any; onClose: () => void; onSaved: () => void }) {
  const [d, setD] = useState<Record<string, Record<string, string>>>(() => {
    const o: any = {};
    GROUPS.forEach((g) => (o[g.key] = Object.fromEntries(HEADS.map((h) => [h, String(initial?.[g.key]?.[h] ?? "")]))));
    return o;
  });
  const [err, setErr] = useState<string | null>(null);
  async function save() {
    const data: any = {};
    GROUPS.forEach((g) => {
      const e = Object.fromEntries(HEADS.filter((h) => d[g.key][h] !== "").map((h) => [h, Number(d[g.key][h])]));
      if (Object.keys(e).length) data[g.key] = e;
    });
    try {
      await api("/gstr3b/inputs", { method: "PUT", body: { taxpayer_id: tp.id, period, data } });
      onSaved();
    } catch (e) {
      setErr((e as Error).message);
    }
  }
  return (
    <Modal wide title={`Manual inputs - ${periodLabel(period)}`} onClose={onClose}>
      <p className="muted">Ledger balances and adjustments that are not derived from invoices. Saved per client and period.</p>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Item</th>{HEADS.map((h) => <th key={h}>{h.toUpperCase()}</th>)}</tr></thead>
          <tbody>
            {GROUPS.map((g) => (
              <tr key={g.key}>
                <td>{g.label}</td>
                {HEADS.map((h) => (
                  <td key={h}><input type="number" step="0.01" style={{ width: 110 }} value={d[g.key][h]}
                    onChange={(e) => setD({ ...d, [g.key]: { ...d[g.key], [h]: e.target.value } })} /></td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {err && <Notice tone="error">{err}</Notice>}
      <div className="row end"><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" onClick={save}>Save</button></div>
    </Modal>
  );
}

function Body({ tp, period }: { tp: Taxpayer; period: string }) {
  const [quarterly, setQ] = useState(tp.filing_frequency === "quarterly");
  const [inputs, setInputs] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const state = useAsync(() => api<any>("/gstr3b", { params: { taxpayer_id: tp.id, period, quarterly } }), [tp.id, period, quarterly]);

  return (
    <>
      <Notice>The exported JSON approximates the portal GSTR-3B payload. Verify against the current schema; PracGST does not file returns.</Notice>
      <div className="row wrap gap">
        <label className="check"><input type="checkbox" checked={quarterly} onChange={(e) => setQ(e.target.checked)} /> Quarterly (QRMP) - quarter containing {periodLabel(period)}</label>
        <button data-write="" className="btn" onClick={() => setInputs(true)}>Ledger balances and adjustments</button>
        <button className="btn primary" onClick={() => download("/gstr3b/json", { taxpayer_id: tp.id, period, quarterly }, `GSTR3B_${tp.gstin}_${period}.json`).catch((e) => setErr(e.message))}>Download JSON</button>
      </div>
      {err && <Notice tone="error">{err}</Notice>}
      <Async state={state}>
        {(g) => {
          const t = g.tables, p = g.payment, A = t["4"].A_available;
          return (
            <>
              <div className="stats">
                <Stat label="Total tax liability (Rs)" value={inr(p.total_tax_liability)} />
                <Stat label="Paid through ITC" value={inr(p.total_paid_by_itc)} tone="green" />
                <Stat label="Payable in cash" value={inr(p.total_cash)} tone={p.total_cash ? "amber" : "green"} />
                <Stat label="Cash shortfall" value={inr(Object.values<number>(p.cash_shortfall).reduce((a, b) => a + b, 0))}
                  tone={Object.values<number>(p.cash_shortfall).some((x) => x > 0) ? "red" : undefined} />
              </div>
              {g.warnings.map((w: string) => <Notice key={w} tone="warn">{w}</Notice>)}
              <Card title="3.1 Outward supplies and inward supplies liable to reverse charge">
                <HeadTable rows={[
                  { label: "(a) Outward taxable supplies (other than zero rated, nil rated, exempt)", v: t["3.1"].a_outward_taxable },
                  { label: "(b) Outward taxable supplies (zero rated)", v: t["3.1"].b_zero_rated },
                  { label: "(c) Other outward supplies (nil rated, exempted)", v: t["3.1"].c_nil_exempt },
                  { label: "(d) Inward supplies (liable to reverse charge)", v: t["3.1"].d_inward_rcm },
                  { label: "(e) Non-GST outward supplies", v: t["3.1"].e_non_gst },
                ]} />
              </Card>
              <Card title="3.2 Inter-state supplies to unregistered persons, composition dealers and UIN holders">
                {["unregistered", "composition", "uin"].every((k) => t["3.2"][k].length === 0) ? (
                  <div className="state">No inter-state supplies of this kind.</div>
                ) : (
                  <div className="table-wrap"><table>
                    <thead><tr><th>Category</th><th>Place of supply</th><th className="num">Taxable value</th><th className="num">IGST</th></tr></thead>
                    <tbody>
                      {["unregistered", "composition", "uin"].flatMap((k) => t["3.2"][k].map((r: any) => (
                        <tr key={k + r.pos}><td>{k}</td><td>{r.pos}</td><td className="num">{inr(r.taxable)}</td><td className="num">{inr(r.igst)}</td></tr>
                      )))}
                    </tbody>
                  </table></div>
                )}
              </Card>
              <Card title="4 Eligible ITC">
                <HeadTable taxable={false} rows={[
                  { label: "(A)(1) Import of goods", v: A["1_import_goods"] }, { label: "(A)(2) Import of services", v: A["2_import_services"] },
                  { label: "(A)(3) Inward supplies liable to reverse charge", v: A["3_inward_rcm"] }, { label: "(A)(4) Inward supplies from ISD", v: A["4_isd"] },
                  { label: "(A)(5) All other ITC", v: A["5_all_other"] }, { label: "(B)(1) ITC reversed - Rules 38, 42, 43, s.17(5)", v: t["4"].B_reversed["1_rules_38_42_43_17_5"] },
                  { label: "(B)(2) ITC reversed - others", v: t["4"].B_reversed["2_others"] }, { label: "(C) Net ITC available (A - B)", v: t["4"].C_net_itc },
                  { label: "(D)(1) Ineligible ITC - s.16(4) etc.", v: t["4"].D_ineligible["1_section_16_4_and_rules"] }, { label: "(D)(2) Ineligible ITC - others", v: t["4"].D_ineligible["2_others"] },
                ]} />
              </Card>
              <Card title="5 Exempt, nil-rated and non-GST inward supplies">
                <div className="table-wrap"><table>
                  <thead><tr><th>Nature</th><th className="num">Inter-state</th><th className="num">Intra-state</th></tr></thead>
                  <tbody>
                    <tr><td>From composition dealers, exempt and nil rated</td><td className="num">{inr(t["5"].comp_inter)}</td><td className="num">{inr(t["5"].comp_intra)}</td></tr>
                    <tr><td>Non-GST supply</td><td className="num">{inr(t["5"].nongst_inter)}</td><td className="num">{inr(t["5"].nongst_intra)}</td></tr>
                  </tbody>
                </table></div>
              </Card>
              <Card title="6 Payment of tax - ITC set-off (Sec. 49, Rule 88A) and cash">
                <HeadTable taxable={false} rows={[
                  { label: "Liability (other than reverse charge)", v: p.liability_non_rcm },
                  { label: "Liability - reverse charge (cash only)", v: p.liability_rcm },
                  { label: "Credit ledger available (opening + this period)", v: p.credit_available },
                  { label: "IGST liability paid by IGST credit", v: { igst: p.paid_by_itc.igst.igst, cgst: 0, sgst: 0, cess: 0 } },
                  { label: "IGST liability paid by CGST credit", v: { igst: 0, cgst: p.paid_by_itc.igst.cgst, sgst: 0, cess: 0 } },
                  { label: "IGST liability paid by SGST credit", v: { igst: 0, cgst: 0, sgst: p.paid_by_itc.igst.sgst, cess: 0 } },
                  { label: "CGST liability paid by CGST / IGST credit", v: { igst: p.paid_by_itc.cgst.igst, cgst: p.paid_by_itc.cgst.cgst, sgst: 0, cess: 0 } },
                  { label: "SGST liability paid by SGST / IGST credit", v: { igst: p.paid_by_itc.sgst.igst, cgst: 0, sgst: p.paid_by_itc.sgst.sgst, cess: 0 } },
                  { label: "Cess liability paid by cess credit", v: { igst: 0, cgst: 0, sgst: 0, cess: p.paid_by_itc.cess.cess } },
                  { label: "Credit ledger closing balance", v: p.credit_closing },
                  { label: "Cash required (tax + RCM + interest + late fee)", v: p.cash_total_required },
                  { label: "Cash ledger balance (opening, incl. TCS / TDS credit)", v: p.cash_balance_opening },
                  { label: "Operator tax u/s 9(5) (cash only, 3.1.1(i))", v: p.liability_operator_9_5 },
                  { label: "TCS operators should have collected on this period's sales", v: p.tcs_expected_from_operators },
                  { label: "Additional cash to deposit (shortfall)", v: p.cash_shortfall },
                  { label: "Cash ledger closing balance", v: p.cash_balance_closing },
                ]} />
                <p className="muted small">IGST credit pays IGST, then CGST, then SGST. CGST and SGST credit pay their own head, then IGST. CGST credit never pays SGST and vice versa. Reverse-charge tax can only be paid in cash.</p>
              </Card>
            </>
          );
        }}
      </Async>
      {inputs && (
        <InputsModal tp={tp} period={period} initial={state.data?.inputs} onClose={() => setInputs(false)}
          onSaved={() => { setInputs(false); state.reload(); }} />
      )}
    </>
  );
}

export default function Gstr3b() {
  return <RequireTaxpayer title="GSTR-3B builder">{(tp, period) => <Body key={`${tp.id}-${period}`} tp={tp} period={period} />}</RequireTaxpayer>;
}

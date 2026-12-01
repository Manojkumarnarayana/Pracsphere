import { useState } from "react";
import StatusTag from "../components/pr/StatusTag";
import type { Tone } from "../app/theme";
import { api, download } from "../api";
import { Taxpayer } from "../ctx";
import { Async, Card, Notice, Stat, inr, periodLabel, useAsync } from "../ui";
import Grid, { GridColumn } from "./Grid";
import { fyOf } from "./ReturnsRecon";
import { RequireTaxpayer } from "./shared";

/** Supplier-wise reconciliation: one row per supplier, for this GSTIN or for every GSTIN of the client's PAN,
 * for the month or the whole financial year. Reads the 2B reconciliation and IMS; changes nothing. */

const STATUS: Record<string, [string, Tone]> = { reconciled: ["Reconciled", "green"], open: ["Open", "red"], not_reconciled: ["Not reconciled", "blue"] };

function Body({ tp, period }: { tp: Taxpayer; period: string }) {
  const [scope, setScope] = useState<"pan" | "gstin">("pan");
  const [span, setSpan] = useState<"month" | "year">("month");
  const [err, setErr] = useState<string | null>(null);
  const when = span === "month" ? { period } : { fy: fyOf(period) };
  const state = useAsync(() => api<any>("/supplier-recon", { params: { taxpayer_id: tp.id, scope, ...when } }), [tp.id, period, scope, span]);
  const n = (key: string, title: string): GridColumn<any> => ({ key, title, value: (r) => r[key], num: true });
  const m = (key: string, title: string): GridColumn<any> => ({ key, title, value: (r) => r[key], render: (r) => inr(r[key]), num: true });
  const columns: GridColumn<any>[] = [
    { key: "supplier", title: "Supplier", value: (r) => `${r.supplier_name} ${r.supplier_gstin}`, render: (r) => <>{r.supplier_name || "-"}<div className="muted small mono">{r.supplier_gstin}</div></> },
    { key: "supplier_pan", title: "Supplier PAN", value: (r) => r.supplier_pan, render: (r) => <span className="mono">{r.supplier_pan || "-"}</span> },
    n("docs_2b", "In 2B"), n("docs_books", "In books"), m("itc_2b", "ITC in 2B (Rs)"), m("itc_books", "ITC in books (Rs)"), m("difference", "Books less 2B (Rs)"),
    n("matched", "Matched"), n("mismatch", "Mismatch"), n("missing_in_2b", "Missing in 2B"), n("missing_in_books", "Missing in books"),
    m("itc_at_risk", "At risk (Rs)"),
    { key: "status", title: "Status", value: (r) => r.status, options: Object.entries(STATUS).map(([k, v]) => [k, v[0]]), render: (r) => <StatusTag tone={STATUS[r.status][1]}>{STATUS[r.status][0]}</StatusTag> },
    ...(scope === "pan" ? [{ key: "recipients", title: "Our GSTINs", value: (r: any) => r.recipient_gstins.join(" "), render: (r: any) => <span className="small mono">{r.recipient_gstins.join(", ")}</span> } as GridColumn<any>] : []),
  ];
  return (
    <>
      <Card title={`Supplier-wise reconciliation - ${span === "month" ? periodLabel(period) : `FY ${fyOf(period)}`}`} actions={
        <>
          <select value={scope} onChange={(e) => setScope(e.target.value as "pan" | "gstin")} aria-label="Scope">
            <option value="pan">All GSTINs of PAN {tp.pan}</option>
            <option value="gstin">This GSTIN only</option>
          </select>
          <select value={span} onChange={(e) => setSpan(e.target.value as "month" | "year")} aria-label="Span">
            <option value="month">This month</option>
            <option value="year">Financial year</option>
          </select>
          <button className="btn" onClick={() => download("/reports/supplier-recon.csv", { taxpayer_id: tp.id, scope, ...when }, "Supplier_reco.csv").catch((e) => setErr(e.message))}>Download CSV</button>
        </>
      }>
        <p className="muted small">Each supplier with its documents and ITC in GSTR-2B and in the books, and what the 2B reconciliation left open. "All GSTINs of the PAN" adds up every registration of this client that you can open. Suppliers with the most ITC at risk come first.</p>
        {err && <Notice tone="error">{err}</Notice>}
      </Card>
      <Async state={state}>
        {(d) => (
          <>
            <div className="stats">
              <Stat label="Suppliers" value={d.suppliers} />
              <Stat label="Open" value={d.status_counts.open} tone={d.status_counts.open ? "red" : "green"} />
              <Stat label="Not reconciled" value={d.status_counts.not_reconciled} tone={d.status_counts.not_reconciled ? "amber" : "green"} />
              <Stat label="ITC in 2B (Rs)" value={inr(d.totals.itc_2b)} />
              <Stat label="ITC in books (Rs)" value={inr(d.totals.itc_books)} />
              <Stat label="ITC at risk (Rs)" value={inr(d.totals.itc_at_risk)} tone={d.totals.itc_at_risk ? "red" : "green"} />
            </div>
            {scope === "pan" && <p className="muted small">GSTINs included: {d.gstins.map((g: any) => `${g.name} (${g.gstin})`).join("; ")}.</p>}
            <Grid rows={d.rows} columns={columns} rowKey={(r) => r.supplier_gstin} rowProps={(r) => ({ "data-status": r.status })}
              empty="No purchases or GSTR-2B documents for this selection." />
          </>
        )}
      </Async>
    </>
  );
}

export default function SupplierRecon() {
  return <RequireTaxpayer title="Supplier-wise reconciliation">{(tp, period) => <Body key={`${tp.id}-${period}`} tp={tp} period={period} />}</RequireTaxpayer>;
}

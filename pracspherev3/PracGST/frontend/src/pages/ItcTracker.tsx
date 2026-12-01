import { useState } from "react";
import PageHeader from "../components/pr/PageHeader";
import StatusTag from "../components/pr/StatusTag";
import type { Tone } from "../app/theme";
import { api, download } from "../api";
import { useWork } from "../ctx";
import { Async, Card, Stat, inr, periodLabel, useAsync } from "../ui";
import Grid, { GridColumn } from "./Grid";

/** ITC tracker: ITC available in GSTR-2B (after IMS), ITC taken in the books and what is at risk.
 * "All clients" is one month across every client you can open; "This client" is one client through the year. */

const STATUS: Record<string, [string, Tone]> = {
  no_2b: ["2B not imported", "slate"], not_reconciled: ["Not reconciled", "blue"], excess_claim: ["Excess claim", "red"],
  unclaimed: ["ITC not taken", "orange"], in_line: ["In line", "green"],
};

function moneyCols(): GridColumn<any>[] {
  const m = (key: string, title: string): GridColumn<any> => ({ key, title, value: (r) => r[key], render: (r) => inr(r[key]), num: true });
  return [
    m("itc_2b", "ITC in 2B (Rs)"), m("itc_held_back", "Held back in IMS (Rs)"), m("itc_books", "ITC in books (Rs)"),
    m("difference", "Books less 2B (Rs)"), m("itc_at_risk", "At risk (Rs)"), m("itc_unclaimed", "In 2B, not in books (Rs)"),
    m("itc_ineligible", "Not eligible (Rs)"),
    { key: "ims", title: "IMS open / pending / rejected", value: (r) => r.ims_open + r.ims_pending + r.ims_rejected, render: (r) => `${r.ims_open} / ${r.ims_pending} / ${r.ims_rejected}`, num: true },
    { key: "status", title: "Status", value: (r) => r.status, options: Object.entries(STATUS).map(([k, v]) => [k, v[0]]),
      render: (r) => <><StatusTag tone={STATUS[r.status][1]}>{STATUS[r.status][0]}</StatusTag><div className="muted small">{r.status_help}</div></> },
  ];
}

function Totals({ t, lead }: { t: any; lead: number }) {
  return (
    <tr>
      <td colSpan={lead + 1}>Total</td>
      {["itc_2b", "itc_held_back", "itc_books", "difference", "itc_at_risk", "itc_unclaimed", "itc_ineligible"].map((k) => <td key={k} className="num">{inr(t[k])}</td>)}
      <td /><td />
    </tr>
  );
}

function AllClients({ period, open }: { period: string; open: (id: string) => void }) {
  const state = useAsync(() => api<any>("/itc-tracker", { params: { period } }), [period]);
  const columns: GridColumn<any>[] = [
    { key: "name", title: "Client", value: (r) => `${r.name} ${r.gstin}`, render: (r) => <><button className="grid-sort" style={{ color: "var(--brand)" }} onClick={() => open(r.taxpayer_id)} title="Open this client's year">{r.name}</button><div className="muted small mono">{r.gstin}</div></> },
    ...moneyCols(),
  ];
  return (
    <Async state={state}>
      {(d) => (
        <>
          <div className="stats">
            <Stat label="Clients" value={d.clients} />
            <Stat label="Excess claim" value={d.status_counts.excess_claim} tone={d.status_counts.excess_claim ? "red" : "green"} />
            <Stat label="2B not imported" value={d.status_counts.no_2b} tone={d.status_counts.no_2b ? "amber" : "green"} />
            <Stat label="ITC in 2B (Rs)" value={inr(d.totals.itc_2b)} />
            <Stat label="ITC in books (Rs)" value={inr(d.totals.itc_books)} />
            <Stat label="ITC at risk (Rs)" value={inr(d.totals.itc_at_risk)} tone={d.totals.itc_at_risk ? "red" : "green"} />
          </div>
          <Grid rows={d.rows} columns={columns} rowKey={(r) => r.taxpayer_id} rowProps={(r) => ({ "data-status": r.status })} empty="No clients yet." foot={<Totals t={d.totals} lead={1} />} />
        </>
      )}
    </Async>
  );
}

function OneClient({ taxpayerId, period }: { taxpayerId: string; period: string }) {
  const state = useAsync(() => api<any>("/itc-tracker/client", { params: { taxpayer_id: taxpayerId, period } }), [taxpayerId, period]);
  const columns: GridColumn<any>[] = [
    { key: "period", title: "Month", value: (r) => `${r.period.slice(2)}${r.period.slice(0, 2)}`, render: (r) => periodLabel(r.period) },
    ...moneyCols(),
  ];
  return (
    <Async state={state}>
      {(d) => (
        <>
          <p className="muted small">{d.name} ({d.gstin}), financial year {d.fy}.</p>
          <Grid rows={d.rows} columns={columns} rowKey={(r) => r.period} rowProps={(r) => ({ "data-status": r.status })} foot={<Totals t={d.totals} lead={1} />} />
        </>
      )}
    </Async>
  );
}

export default function ItcTracker() {
  const { taxpayer, setTaxpayerId, period } = useWork();
  const [view, setView] = useState<"all" | "client">("all");
  return (
    <>
      <PageHeader title="ITC tracker" />
      <Card title={view === "all" ? `All clients - ${periodLabel(period)}` : "This client, month by month"}
        actions={view === "all" ? <button className="btn" onClick={() => download("/reports/itc-tracker.csv", { period }, `ITC_tracker_${period}.csv`)}>Download CSV</button> : undefined}>
        <p className="muted small">ITC in GSTR-2B counts the documents accepted (or left with no action) in IMS. ITC in books is the purchases marked eligible for the month. A positive "Books less 2B" is ITC taken beyond GSTR-2B (Rule 36(4)). Figures come from the 2B reconciliation and IMS screens.</p>
        <div className="tabs">
          <button className={`tab ${view === "all" ? "active" : ""}`} onClick={() => setView("all")}>All clients</button>
          <button className={`tab ${view === "client" ? "active" : ""}`} onClick={() => setView("client")} disabled={!taxpayer}>This client</button>
        </div>
      </Card>
      {view === "all" ? <AllClients period={period} open={(id) => { setTaxpayerId(id); setView("client"); }} />
        : taxpayer ? <OneClient taxpayerId={taxpayer.id} period={period} /> : <div className="state">Pick a client in the top bar.</div>}
    </>
  );
}

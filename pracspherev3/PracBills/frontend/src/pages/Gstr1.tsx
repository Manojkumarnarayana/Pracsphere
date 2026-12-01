import { DownloadOutlined, WarningOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Space, Tabs } from "antd";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import TaxPeriod, { defaultPeriod } from "../components/TaxPeriod";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, errorStatus, PageHeader, QueryState, SectionCard, StatCard, StatGrid } from "../components/ui";
import { download } from "../api/client";
import { bapi, qs, useBiz } from "../lib/biz";
import { csv, dmy, money, qtyText, saveText, todayIso } from "../lib/format";

type Row_ = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
interface G1 { period: { from: string; to: string; fp: string }; sections: Record<string, Row_[]>; summary: Record<string, Record<string, string>>; warnings: string[]; notes: string[] }

const M = (k: string, label: string) => ({ key: k, label, money: true });
const T = (k: string, label: string) => ({ key: k, label, money: false });
const TAX = [M("taxable", "Taxable"), M("igst", "IGST"), M("cgst", "CGST"), M("sgst", "SGST"), M("cess", "Cess")];
const SECTIONS: { key: string; label: string; cols: { key: string; label: string; money: boolean }[]; hint: string }[] = [
  { key: "b2b", label: "B2B", hint: "Invoices to registered buyers (incl. SEZ and deemed exports)",
    cols: [T("gstin", "GSTIN"), T("party", "Receiver"), T("number", "Invoice"), T("date", "Date"), M("value", "Invoice value"), T("pos", "Place of supply"), T("reverse_charge", "RCM"), T("invoice_type", "Type"), T("rate", "Rate"), ...TAX] },
  { key: "b2cl", label: "B2CL", hint: "Inter-state invoices above ₹1,00,000 to unregistered buyers",
    cols: [T("number", "Invoice"), T("date", "Date"), M("value", "Invoice value"), T("pos", "Place of supply"), T("rate", "Rate"), M("taxable", "Taxable"), M("igst", "IGST"), M("cess", "Cess")] },
  { key: "b2cs", label: "B2CS", hint: "Other sales to unregistered buyers, by place of supply and rate",
    cols: [T("supply_type", "Supply"), T("pos", "Place of supply"), T("rate", "Rate"), T("type", "Type"), ...TAX] },
  { key: "cdnr", label: "CDNR", hint: "Credit / debit notes to registered buyers",
    cols: [T("gstin", "GSTIN"), T("party", "Receiver"), T("number", "Note"), T("date", "Date"), T("note_type", "C/D"), T("against", "Against"), M("value", "Note value"), T("pos", "Place of supply"), T("rate", "Rate"), ...TAX] },
  { key: "cdnur", label: "CDNUR", hint: "Credit / debit notes to unregistered buyers on B2CL or export invoices",
    cols: [T("ur_type", "UR type"), T("number", "Note"), T("date", "Date"), T("note_type", "C/D"), M("value", "Note value"), T("pos", "Place of supply"), T("rate", "Rate"), M("taxable", "Taxable"), M("igst", "IGST"), M("cess", "Cess")] },
  { key: "exp", label: "EXP", hint: "Exports, with or without payment of IGST",
    cols: [T("export_type", "Type"), T("number", "Invoice"), T("date", "Date"), M("value", "Invoice value"), T("port_code", "Port"), T("shipping_bill_no", "Shipping bill"), T("shipping_bill_date", "SB date"), T("rate", "Rate"), M("taxable", "Taxable"), M("igst", "IGST"), M("cess", "Cess")] },
  { key: "at", label: "AT", hint: "Advances received (not tracked in PracBills)", cols: [T("pos", "Place of supply"), T("rate", "Rate"), M("taxable", "Advance")] },
  { key: "atadj", label: "ATADJ", hint: "Advances adjusted (not tracked in PracBills)", cols: [T("pos", "Place of supply"), T("rate", "Rate"), M("taxable", "Advance adjusted")] },
  { key: "exemp", label: "EXEMP", hint: "Nil rated, exempted and non-GST supplies", cols: [T("description", "Description"), M("nil", "Nil rated"), M("exempt", "Exempted"), M("non_gst", "Non-GST")] },
  { key: "hsn_b2b", label: "HSN (B2B)", hint: "HSN summary of supplies to registered buyers",
    cols: [T("hsn", "HSN"), T("description", "Description"), T("uqc", "UQC"), T("qty", "Qty"), T("rate", "Rate"), M("value", "Total value"), ...TAX] },
  { key: "hsn_b2c", label: "HSN (B2C)", hint: "HSN summary of supplies to unregistered buyers",
    cols: [T("hsn", "HSN"), T("description", "Description"), T("uqc", "UQC"), T("qty", "Qty"), T("rate", "Rate"), M("value", "Total value"), ...TAX] },
  { key: "docs", label: "DOCS", hint: "Documents issued (cancelled ones included)",
    cols: [T("nature", "Nature of document"), T("from", "Sr. no. from"), T("to", "Sr. no. to"), T("total", "Total"), T("cancelled", "Cancelled"), T("net_issued", "Net issued")] },
];

/** Rows with any amount (EXEMP always lists its four supply types). */
const nonEmpty = (rows?: Row_[]) => (rows ?? []).filter((r) => !("nil" in r) || Number(r.nil) || Number(r.exempt) || Number(r.non_gst)).length;

export default function Gstr1() {
  const { bid, biz, fy, periodRange } = useBiz();
  const working = { from: periodRange.from, to: periodRange.to };
  const [period, setPeriod] = useState(() => defaultPeriod(fy, todayIso(), working));
  useEffect(() => setPeriod(defaultPeriod(fy, todayIso(), working)), [fy, working.from, working.to]); // eslint-disable-line react-hooks/exhaustive-deps
  const [busy, setBusy] = useState(false);
  const q = useQuery({ queryKey: ["gstr1", bid, period.range], queryFn: () => bapi<G1>(bid, `/gst/gstr1${qs(period.range)}`) });
  const d = q.data;
  const getJson = async () => {
    setBusy(true);
    try { await download(`/b/${bid}/gst/gstr1/json${qs(period.range)}`, undefined, `GSTR1_${biz?.gstin}_${d?.period.fp}.json`, "GET"); } finally { setBusy(false); }
  };
  const sum = (k: string) => d?.summary[k];
  return (
    <PageContainer>
      <PageHeader title="GSTR-1 Report" subtitle={`Outward supplies of ${biz?.name} for ${dmy(period.range.from)} to ${dmy(period.range.to)}, ready for the GST portal.`}
                  actions={<Space><TaxPeriod value={period} onChange={setPeriod} />
                    <Button type="primary" icon={<DownloadOutlined />} loading={busy} disabled={!biz?.gstin} onClick={() => void getJson()}>Download JSON</Button></Space>} />
      <Alert type="info" showIcon style={{ marginBottom: 12 }} title="Upload the JSON on the GST portal (Returns > GSTR-1 > Prepare offline > Upload). Check the tables here first." />
      <QueryState query={q} resource="GSTR-1">
        {d && (
          <>
            {d.warnings.map((w) => <Alert key={w} type="warning" icon={<WarningOutlined />} showIcon title={w} style={{ marginBottom: 8 }}
                                         action={w.includes("GSTIN") ? <Link to="/settings">Settings</Link> : undefined} />)}
            <StatGrid>
              <StatCard label="B2B invoices" value={sum("b2b")?.count ?? 0} hint={`Taxable ₹ ${money(sum("b2b")?.taxable)}`} tone="blue" />
              <StatCard label="B2C (large + small)" value={`₹ ${money(Number(sum("b2cl")?.taxable ?? 0) + Number(sum("b2cs")?.taxable ?? 0))}`} hint="taxable" tone="teal" />
              <StatCard label="Exports" value={sum("exp")?.count ?? 0} hint={`Taxable ₹ ${money(sum("exp")?.taxable)}`} tone="purple" />
              <StatCard label="Notes" value={(Number(sum("cdnr")?.count ?? 0) + Number(sum("cdnur")?.count ?? 0))} tone="orange" />
            </StatGrid>
            <SectionCard flush>
              <Tabs size="small" className="pb-tabs-pad" items={SECTIONS.map((s) => ({
                key: s.key, label: `${s.label}${nonEmpty(d.sections[s.key]) ? ` (${nonEmpty(d.sections[s.key])})` : ""}`,
                children: (
                  <>
                    <div className="pb-toolbar"><span className="pb-muted">{s.hint}</span>
                      <Button size="small" icon={<DownloadOutlined />} disabled={!d.sections[s.key]?.length}
                              onClick={() => saveText(`gstr1-${s.key}-${d.period.fp}.csv`, csv(d.sections[s.key], s.cols))}>CSV</Button></div>
                    <DataTable size="small" rowKey="_k" dataSource={(d.sections[s.key] ?? []).map((r, i) => ({ ...r, _k: i }))} pagination={false} scroll={{ x: true }}
                           locale={{ emptyText: <EmptyState compact title="No data" /> }}
                           columns={s.cols.map((c) => ({ key: c.key, dataIndex: c.key, title: c.label, align: c.money ? "right" as const : "left" as const,
                             render: (v: unknown, r: Row_) => c.money ? money(v as string) : c.key === "date" ? dmy(v as string)
                               : c.key === "qty" ? qtyText(v as string) : c.key === "number" && r.id ? <Link to={`/docs/${r.doc_type}/${r.id}`}>{String(v)}</Link> : String(v ?? "") }))} />
                  </>
                ),
              }))} />
            </SectionCard>
            {d.notes.map((n) => <p key={n} className="pb-muted">{n}</p>)}
          </>
        )}
      </QueryState>
      {q.isError && <ErrorState resource="GSTR-1" status={errorStatus(q.error)} onRetry={() => void q.refetch()} />}
    </PageContainer>
  );
}

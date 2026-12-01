import { DownloadOutlined, PrinterOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Button, Select, Space, Typography } from "antd";
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { PartySelect, ReportGrid, type Range, type ReportData } from "../components/bills";
import PageContainer from "../components/layout/PageContainer";
import { ErrorState, PageHeader, SectionCard, StatCard, StatGrid, errorStatus } from "../components/ui";
import { bapi, qs, useBiz } from "../lib/biz";
import { AccountSelect } from "./Accountant";
import { useProjects } from "./TimeTracking";
import { csv, money, saveText } from "../lib/format";
import { asOnDate, exportName, formatRange, longDate } from "../lib/period";

const GROUPS: { title: string; items: [string, string][] }[] = [
  { title: "Sales reports", items: [["sales", "Sales"], ["sales_outstanding", "Sales Outstanding"], ["sales_products", "Sales Product Report"], ["inward_payments", "Inward Payment"]] },
  { title: "Purchase reports", items: [["purchase", "Purchase"], ["purchase_outstanding", "Purchase Outstanding"], ["purchase_products", "Purchase Product Report"], ["outward_payments", "Outward Payment"]] },
  { title: "Other reports", items: [["other_documents", "Other Document"], ["other_products", "Other Document Product Report"], ["ledger", "Company Ledger"],
    ["company_outstanding", "Company Outstanding"], ["profit_loss", "Profit & Loss Report"], ["profit_invoice", "Bill Wise Profit & Loss"],
    ["profit_product", "Product Wise Profit & Loss"], ["profit_customer", "Customer Wise Profit & Loss"], ["profit_day", "Day Wise Profit & Loss"],
    ["stock", "Stock Report"], ["manufacture", "Manufacture Report"], ["products", "Product Report"], ["expenses", "Daily Expenses"],
    ["other_income", "Other Income"], ["daybook", "Daybook"]] },
  { title: "GST reports", items: [["/gst/gstr1", "GSTR-1"], ["/gst/gstr2b", "GSTR-2B"], ["/gst/gstr3b", "GSTR-3B"]] },
  { title: "Accountant", items: [["trial_balance", "Trial Balance"], ["general_ledger", "General Ledger"], ["account_transactions", "Account Transactions"],
    ["journal_report", "Journal Report"], ["account_type_summary", "Account Type Summary"], ["balance_sheet", "Balance Sheet"],
    ["profit_loss_accounts", "Profit and Loss (by account)"], ["budget_vs_actuals", "Budget Vs Actuals"]] },
  { title: "Banking", items: [["reconciliation_status", "Reconciliation Status"], ["/banking", "Bank accounts and statements"]] },
  { title: "Projects and timesheet", items: [["timesheet_details", "Timesheet Details"], ["project_summary", "Project Summary"],
    ["project_performance", "Projects Performance Summary"]] },
];
/**
 * "As on" reports work at one date, not over a range: the end of the selected period, or today while the period is
 * still running (ageing counts from the due date up to it). Every other report covers the period's dates.
 */
const AS_OF = new Set(["sales_outstanding", "purchase_outstanding", "company_outstanding", "balance_sheet", "reconciliation_status"]);
const PROJECT_REPORTS = new Set(["timesheet_details", "project_summary", "project_performance"]);
const OTHER_TYPES = ["quotation", "proforma", "delivery_challan", "sale_order", "purchase_order", "job_work", "service_request", "packing_list"];

export function ReportIndex() {
  return (
    <PageContainer>
      <PageHeader title="Report" subtitle="Registers, outstanding, ledgers, profit and loss, stock and GST returns." />
      {/* cards flow down balanced columns, so a short card never leaves a hole beside a tall one */}
      <div className="pb-report-index">
        {GROUPS.map((g) => (
          <SectionCard title={g.title} key={g.title}>
            <ul className="pb-linklist">
              {g.items.map(([k, label]) => <li key={k}><Link to={k.startsWith("/") ? k : `/reports/${k}`}>{label}</Link></li>)}
            </ul>
          </SectionCard>
        ))}
      </div>
    </PageContainer>
  );
}

export default function ReportView() {
  const { key = "sales" } = useParams();
  const [sp] = useSearchParams();
  const { bid, meta, periodRange, today } = useBiz();
  const asOn = AS_OF.has(key);
  const range: Range = { from: periodRange.from, to: asOn ? asOnDate(periodRange, today) : periodRange.to };
  const periodText = asOn ? `As on ${longDate(range.to)}` : `${periodRange.label}: ${formatRange(range)}`;
  const [party, setParty] = useState<string | undefined>(sp.get("party_id") || undefined);
  const [docType, setDocType] = useState<string | undefined>();
  const [account, setAccount] = useState<string | undefined>(sp.get("account_id") || undefined);
  const [budget, setBudget] = useState<string | undefined>(sp.get("budget_id") || undefined);
  const [project, setProject] = useState<string | undefined>(sp.get("project_id") || undefined);
  useEffect(() => { setAccount(sp.get("account_id") || undefined); setBudget(sp.get("budget_id") || undefined); }, [sp]);
  const budgets = useQuery({ queryKey: ["budgets", bid], enabled: key === "budget_vs_actuals", queryFn: () => bapi<{ id: string; name: string; fy: string }[]>(bid, "/budgets") });
  const projects = useProjects();
  const label = GROUPS.flatMap((g) => g.items).find(([k]) => k === key)?.[1] ?? "Report";
  const needsParty = key === "ledger";
  const needsBudget = key === "budget_vs_actuals";
  const q = useQuery({ queryKey: ["report", bid, key, range, party, docType, account, budget, project], enabled: (!needsParty || !!party) && (!needsBudget || !!budget),
                       queryFn: () => bapi<ReportData>(bid, `/reports/${key}${qs({ ...range, party_id: party, doc_type: docType,
                         account_id: key === "account_transactions" ? account : undefined, budget_id: needsBudget ? budget : undefined,
                         project_id: PROJECT_REPORTS.has(key) ? project : undefined })}`) });
  const d = q.data;
  const fileName = exportName(d?.title ?? label, asOn ? { from: range.to, to: range.to } : range);
  const download = () => d && saveText(`${fileName}.csv`, csv(d.rows, d.columns));
  return (
    <PageContainer>
      <PageHeader title={d?.title ?? label} breadcrumbs={[{ label: "Report", to: "/reports" }, { label }]}
                  subtitle={periodText}
                  actions={<Space><Button icon={<DownloadOutlined />} disabled={!d?.rows.length} onClick={download}>CSV</Button>
                    <Button icon={<PrinterOutlined />} onClick={() => window.print()}>Print</Button></Space>} />
      {d?.summary && key === "balance_sheet" && (
        <StatGrid>
          <StatCard label="Assets" value={`₹ ${money(d.summary.assets)}`} tone="blue" />
          <StatCard label="Liabilities" value={`₹ ${money(d.summary.liabilities)}`} tone="orange" />
          <StatCard label="Equity" value={`₹ ${money(d.summary.equity)}`} tone="green" />
          <StatCard label="Difference" value={`₹ ${money(d.summary.difference)}`} tone={Number(d.summary.difference) ? "red" : "slate"} />
        </StatGrid>
      )}
      {d?.summary && key !== "balance_sheet" && (
        <StatGrid>
          <StatCard label="Sales" value={`₹ ${money(d.summary.sales)}`} tone="blue" />
          <StatCard label="Gross profit" value={`₹ ${money(d.summary.gross)}`} tone={Number(d.summary.gross) >= 0 ? "green" : "red"} />
          <StatCard label="Net profit" value={`₹ ${money(d.summary.net)}`} tone={Number(d.summary.net) >= 0 ? "green" : "red"} />
        </StatGrid>
      )}
      {d?.ageing && (
        <StatGrid>
          <StatCard label="Current" value={`₹ ${money(d.ageing.current)}`} tone="green" />
          <StatCard label="1-15 days" value={`₹ ${money(d.ageing.d1_15)}`} tone="orange" />
          <StatCard label="16-30 days" value={`₹ ${money(d.ageing.d16_30)}`} tone="orange" />
          <StatCard label="30+ days" value={`₹ ${money(d.ageing.d30_plus)}`} tone={Number(d.ageing.d30_plus) ? "red" : "slate"} />
        </StatGrid>
      )}
      <SectionCard flush className="pb-print-area">
        <p className="pb-print-period"><strong>{d?.title ?? label}</strong> · {periodText}</p>
        <div className="pb-toolbar pb-noprint">
          <Space wrap>
            {asOn && <span className="pb-muted" title="Set by the date range above: its end date, or today while it is still running">As on {longDate(range.to)}</span>}
            {(needsParty || ["sales", "purchase", "sales_outstanding", "purchase_outstanding"].includes(key)) &&
              <PartySelect value={party} onChange={setParty} placeholder={needsParty ? "Choose customer / vendor" : "All parties"} allowClear={!needsParty} />}
            {key === "account_transactions" && <AccountSelect value={account} onChange={setAccount} placeholder="All accounts" style={{ width: 260 }} />}
            {key === "account_transactions" && account && <Button size="small" onClick={() => setAccount(undefined)}>All accounts</Button>}
            {needsBudget && <Select size="small" placeholder="Choose budget" aria-label="Budget" style={{ width: 240 }} value={budget} onChange={setBudget}
                                    options={(budgets.data ?? []).map((b) => ({ value: b.id, label: `${b.name} (${b.fy})` }))} />}
            {PROJECT_REPORTS.has(key) && <Select size="small" allowClear placeholder="All projects" aria-label="Project" style={{ width: 220 }} value={project} onChange={setProject}
                                                 options={(projects.data ?? []).map((p) => ({ value: p.id, label: p.name }))} />}
            {(key === "other_documents" || key === "other_products") &&
              <Select size="small" allowClear placeholder="All document types" aria-label="Document type" style={{ width: 200 }} value={docType} onChange={setDocType}
                      options={OTHER_TYPES.map((t) => ({ value: t, label: meta?.doc_types.find((x) => x.key === t)?.label ?? t }))} />}
          </Space>
        </div>
        {needsParty && !party ? <Typography.Paragraph type="secondary" style={{ padding: 16 }}>Choose a customer or vendor to see the ledger.</Typography.Paragraph>
          : needsBudget && !budget ? <Typography.Paragraph type="secondary" style={{ padding: 16 }}>Choose a budget to compare with the actuals. <Link to="/accountant/budgets">Budgets</Link></Typography.Paragraph>
          : q.isError ? <ErrorState resource="report" status={errorStatus(q.error)} onRetry={() => void q.refetch()} />
          : <ReportGrid data={d} loading={q.isLoading} exportName={fileName} />}
        {d?.notes.map((n, i) => <Typography.Paragraph key={i} type="secondary" style={{ padding: "4px 16px", margin: 0 }}>{n}</Typography.Paragraph>)}
      </SectionCard>
    </PageContainer>
  );
}

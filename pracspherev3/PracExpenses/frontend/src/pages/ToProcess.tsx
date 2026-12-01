import { PaperClipOutlined, WarningFilled } from "@ant-design/icons";
import { Alert, App, Button, Radio, Space } from "antd";
import { useMemo, useState } from "react";

import { ApiError } from "../api/client";
import { atLeast, useAuth } from "../auth";
import { usePeriod } from "../components/Period";
import { DataTable, PageHeader, SectionCard, StatusTag, type DataColumn } from "../components/ui";
import { ex, openReceipt, useExpenses, useRefresh } from "../expenses/api";
import { RefuseDialog } from "../expenses/ExpenseForm";
import { FLAG_LABEL, ddmmyyyy, money, num, sum } from "../expenses/shared";
import type { Expense } from "../expenses/types";
import { useOpenExpense } from "./opener";

type Who = "mine" | "all";

/** Run one action on each expense, collecting what failed (bulk approve / return / refuse / pay). */
export function useEach() {
  const { message } = App.useApp();
  const refresh = useRefresh();
  const [busy, setBusy] = useState(false);
  async function each(list: Expense[], fn: (e: Expense) => Promise<unknown>, done: string, after?: () => void) {
    setBusy(true);
    const errors: string[] = [];
    for (const e of list) { try { await fn(e); } catch (err) { errors.push(`${e.number}: ${err instanceof ApiError ? err.message : String(err)}`); } }
    await refresh();
    setBusy(false);
    after?.();
    if (errors.length) message.error(errors.join(" · "), 8); else message.success(`${done} ${list.length}`);
  }
  return { busy, each };
}

/**
 * To Process (Sai's review, 20-11-2026): only approvals. Submitted claims waiting for their assigned approver, by default the ones
 * assigned to the person; each shows claimant, amount, submission date and receipt, with Approve and Return for correction (a reason
 * is asked). Payment is on To Reimburse. Recording new claims and JSON import live on My Expenses.
 */
export default function ToProcess() {
  const { user } = useAuth();
  const manager = atLeast(user, "manager");
  const [who, setWho] = useState<Who>("mine");
  const mine = useExpenses("to_approve");
  const all = useExpenses("all", manager && who === "all");
  const open = useOpenExpense();
  const { busy, each } = useEach();
  const [sel, setSel] = useState<string[]>([]);
  const [dialog, setDialog] = useState<null | "refuse" | "return">(null);
  const period = usePeriod("all", "small");
  const source = who === "all" ? (all.data ?? []).filter((r) => r.status === "submitted") : mine.data ?? [];
  const rows = useMemo(() => source.filter((r) => period.has(r.expense_date)), [source, period.from, period.to, period.dur]); // eslint-disable-line react-hooks/exhaustive-deps
  const chosen = rows.filter((r) => sel.includes(r.id) && r.can_approve);
  const approvable = chosen.filter((r) => !r.policy_flags.length);
  const others = rows.length - rows.filter((r) => r.can_approve).length;

  const cols: DataColumn<Expense>[] = [
    { title: "Number", dataIndex: "number", width: 130, render: (v: string) => <span className="ex-number">{v}</span> },
    { title: "Claimant", dataIndex: "employee_name" },
    { title: "Description", dataIndex: "title", grid: { value: (r) => r.title },
      render: (_: string, r) => <>{r.title}{r.policy_flags.length > 0 && <WarningFilled className="ex-flag" title={r.policy_flags.map((f) => FLAG_LABEL[f] ?? f).join(", ")} />}
        <div className="ex-muted">{r.category_path || r.category_name}</div>
        {r.returned_at && <StatusTag tone="orange">Resubmitted after correction</StatusTag>}</> },
    { title: "Spent on", dataIndex: "expense_date", width: 100, render: (v: string) => ddmmyyyy(v), grid: { value: (r) => r.expense_date, text: (r) => ddmmyyyy(r.expense_date) } },
    { title: "Submitted", dataIndex: "submitted_at", width: 110, render: (v: string | null) => ddmmyyyy(v) || "—", grid: { value: (r) => r.submitted_at ?? "", text: (r) => ddmmyyyy(r.submitted_at) } },
    { title: "Receipt", dataIndex: "receipt_name", width: 150, grid: { value: (r) => r.receipt_name || r.bill_reference },
      render: (_: string, r) => (r.receipt_id
        ? <Button size="small" type="link" icon={<PaperClipOutlined />} onClick={(e) => { e.stopPropagation(); void openReceipt(r.receipt_id!); }}>{r.receipt_name || "Open"}</Button>
        : r.bill_reference ? <span title="Bill number, no file">{r.bill_reference}</span> : <StatusTag tone="red">None</StatusTag>) },
    { title: "Approver", dataIndex: "approver_name", render: (v: string) => v || <span className="ex-muted">Any manager</span>, grid: { value: (r) => r.approver_name || "Any manager" } },
    { title: "Amount", dataIndex: "total", align: "right", width: 120, render: (v: string) => <b>{money(v)}</b>, grid: { value: (r) => num(r.total) } },
    { title: "Actions", key: "act", width: 200, grid: { export: false },
      render: (_: unknown, r) => (r.can_approve ? <Space size={4} onClick={(e) => e.stopPropagation()}>
        <Button size="small" type="primary" disabled={busy} title={r.policy_flags.length ? "Has policy flags: open it to approve with a reason" : undefined}
          onClick={() => (r.policy_flags.length ? open(r) : void each([r], (x) => ex.approve(x.id), "Approved"))}>Approve</Button>
        <Button size="small" disabled={busy} onClick={() => { setSel([r.id]); setDialog("return"); }}>Return</Button>
      </Space> : <span className="ex-muted" title={r.mine ? "Yours: someone else decides it" : `Waits for ${r.approver_name || "a manager"}`}>{r.mine ? "Yours" : "Not yours to decide"}</span>) },
  ];

  return (
    <div className="ex-stack">
      <PageHeader title="To Process" subtitle="Submitted claims waiting for their approver: approve them, or return them to the claimant to correct" />
      <SectionCard flush title={`${rows.length} claim${rows.length === 1 ? "" : "s"} · ${money(sum(rows))}${period.dur === "all" ? "" : ` · ${period.label}`}`}
        extra={<Space wrap size={6}>
          {manager && <Radio.Group size="small" value={who} onChange={(e) => { setWho(e.target.value); setSel([]); }} optionType="button"
            options={[{ value: "mine", label: "Assigned to me" }, { value: "all", label: "All submitted" }]} />}
          {period.picker}
          {chosen.length > 0 && <>
            <b>{chosen.length} selected · {money(sum(chosen))}</b>
            <Button size="small" type="primary" loading={busy} disabled={!approvable.length} title="Claims with policy flags are approved one by one, with a reason"
              onClick={() => void each(approvable, (e) => ex.approve(e.id), "Approved", () => setSel([]))}>Approve{approvable.length ? ` (${approvable.length})` : ""}</Button>
            <Button size="small" disabled={busy} onClick={() => setDialog("return")}>Return for correction</Button>
            <Button size="small" danger disabled={busy} onClick={() => setDialog("refuse")}>Refuse</Button>
            <Button size="small" type="link" onClick={() => setSel([])}>Clear</Button></>}
        </Space>}>
        {who === "all" && others > 0 && <Alert type="info" showIcon banner title={`${others} of these wait for another approver (or are yours); you can open them but not decide them.`} />}
        <DataTable<Expense> rowKey="id" size="small" columns={cols} dataSource={rows} loading={who === "all" ? all.isLoading : mine.isLoading}
          exportName="Claims to approve" jsonKind="expenses" pagination={{ pageSize: 50, hideOnSinglePage: true }}
          rowSelection={{ selectedRowKeys: sel, onChange: (k) => setSel(k as string[]), getCheckboxProps: (r) => ({ disabled: !r.can_approve }) }}
          onRow={(r) => ({ onClick: () => open(r), style: { cursor: "pointer" } })}
          locale={{ emptyText: who === "mine" ? "Nothing waiting for you. Claims appear here when someone you approve for submits one." : "No submitted claims." }} />
      </SectionCard>
      {dialog && <RefuseDialog mode={dialog} count={chosen.length} onClose={() => setDialog(null)}
        onOk={(r) => each(chosen, (e) => (dialog === "return" ? ex.returnForCorrection(e.id, r) : ex.refuse(e.id, r)), dialog === "return" ? "Returned" : "Refused", () => setSel([]))} />}
    </div>
  );
}

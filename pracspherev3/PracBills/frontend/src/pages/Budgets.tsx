/** Budgets (Accountant > Budgets): amounts per account per period of a financial year, compared with actuals. */
import { BarChartOutlined, DeleteOutlined, EditOutlined, PlusOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Input, InputNumber, Popconfirm, Select, Space, Typography } from "antd";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, errorStatus, LoadingState, PageHeader, SectionCard, JsonPort } from "../components/ui";
import { bapi, useBiz } from "../lib/biz";
import { fyList, money } from "../lib/format";
import { AccountSelect, useAccounts } from "./Accountant";
import { importTo, byName } from "../billsJson";

interface BudgetLine { account_id: string; account: string; group: string; amounts: string[]; total: string }
interface Budget { id: string; name: string; fy: string; period: string; periods: string[]; lines: BudgetLine[]; total: string }

const PERIODS = [{ value: "monthly", label: "Monthly" }, { value: "quarterly", label: "Quarterly" },
                 { value: "half_yearly", label: "Half-yearly" }, { value: "yearly", label: "Yearly" }];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const COUNT: Record<string, number> = { monthly: 12, quarterly: 4, half_yearly: 2, yearly: 1 };

export default function Budgets() {
  const bidJ = useBiz().bid;
  const qcJ = useQueryClient();
  const { bid } = useBiz();
  const nav = useNavigate();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["budgets", bid], queryFn: () => bapi<Budget[]>(bid, "/budgets") });
  const del = useMutation({ mutationFn: (id: string) => bapi(bid, `/budgets/${id}`, { method: "DELETE" }),
                            onSuccess: () => void qc.invalidateQueries({ queryKey: ["budgets", bid] }) });
  return (
    <PageContainer>
      <PageHeader title="Budgets" subtitle="Plan income and spending per account for a financial year, then compare the plan with what actually happened."
                  actions={<Button type="primary" icon={<PlusOutlined />} onClick={() => nav("/accountant/budgets/new")}>New budget</Button>} />
      <SectionCard flush>
        {q.isError ? <ErrorState resource="budgets" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
          <DataTable size="small" rowKey="id" loading={q.isLoading} dataSource={q.data ?? []} pagination={false}
                 locale={{ emptyText: <EmptyState compact title="Create budgets for your business, compare them with the actuals, and see how it is performing." /> }}
                 columns={[
                   { title: "Name", dataIndex: "name", render: (v, r) => <Link to={`/accountant/budgets/${r.id}`}>{v}</Link> },
                   { title: "Financial year", dataIndex: "fy", width: 130 },
                   { title: "Budget period", dataIndex: "period", width: 140, render: (v) => PERIODS.find((p) => p.value === v)?.label },
                   { title: "Accounts", key: "n", width: 100, render: (_, r) => r.lines.length },
                   { title: "Total", dataIndex: "total", align: "right", width: 150, render: (v) => money(v) },
                   { title: "", key: "a", width: 200, render: (_, r) => <Space size={4}>
                     <Link to={`/reports/budget_vs_actuals?budget_id=${r.id}`}><Button size="small" icon={<BarChartOutlined />}>Budget vs actuals</Button></Link>
                     <Button size="small" icon={<EditOutlined />} aria-label={`Edit ${r.name}`} onClick={() => nav(`/accountant/budgets/${r.id}`)} />
                     <Popconfirm title={`Delete ${r.name}?`} onConfirm={() => del.mutate(r.id)}><Button size="small" danger icon={<DeleteOutlined />} aria-label={`Delete ${r.name}`} /></Popconfirm></Space> },
                 ]}
            jsonKind="bills-budgets" jsonImport={{ accepts: ["bills-budget"], onImport: (rows) => importTo(bidJ, rows, "budgets", "/budgets", { key: byName, have: (q.data ?? []).map((x) => x.name) }).finally(() => void qcJ.invalidateQueries()) }} />
        )}
      </SectionCard>
    </PageContainer>
  );
}

interface Row { account_id: string; amounts: (number | null)[] }

export function BudgetEditor() {
  const { id } = useParams();
  const isNew = !id || id === "new";
  const { bid, fy: curFy } = useBiz();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const accounts = useAccounts();
  const existing = useQuery({ queryKey: ["budget", bid, id], enabled: !isNew, queryFn: () => bapi<Budget>(bid, `/budgets/${id}`) });
  const [name, setName] = useState("");
  const [fy, setFy] = useState(curFy);
  const [period, setPeriod] = useState("monthly");
  const [rows, setRows] = useState<Row[]>([]);
  const [labels, setLabels] = useState<string[]>([]);
  useEffect(() => {
    const b = existing.data;
    if (!b) return;
    setName(b.name); setFy(b.fy); setPeriod(b.period); setLabels(b.periods);
    setRows(b.lines.map((l) => ({ account_id: l.account_id, amounts: l.amounts.map((x) => Number(x) || null) })));
  }, [existing.data]);
  const n = COUNT[period];
  useEffect(() => {  // period labels for the chosen year and period, built like the server's
    const y = Number(fy.slice(0, 4));
    const step = 12 / n;
    const out: string[] = [];
    for (let i = 0; i < n; i++) {
      const s = new Date(y, 3 + i * step, 1);
      const e = new Date(y, 3 + (i + 1) * step - 1, 1);
      const f = (d: Date) => `${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
      out.push(step === 1 ? f(s) : `${f(s)} - ${f(e)}`);
    }
    setLabels(out);
    setRows((rs) => rs.map((r) => ({ ...r, amounts: [...r.amounts, ...Array(n).fill(null)].slice(0, n) })));
  }, [fy, n]);
  const used = new Set(rows.map((r) => r.account_id));
  const groupOf = (aid: string) => accounts.data?.find((a) => a.id === aid);
  const save = useMutation({
    mutationFn: () => bapi<Budget>(bid, isNew ? "/budgets" : `/budgets/${id}`, { method: isNew ? "POST" : "PUT",
      body: { name, fy, period, lines: rows.map((r) => ({ account_id: r.account_id, amounts: r.amounts.map((x) => x ?? 0) })) } }),
    onSuccess: () => { message.success("Budget saved"); void qc.invalidateQueries({ queryKey: ["budgets", bid] }); nav("/accountant/budgets"); },
    onError: (e: Error) => message.error(e.message),
  });
  if (!isNew && existing.isLoading) return <LoadingState />;
  const addAccount = (aid: string) => !used.has(aid) && setRows((rs) => [...rs, { account_id: aid, amounts: Array(n).fill(null) }]);
  const section = (grp: "income" | "expense", title: string) => {
    const list = rows.filter((r) => groupOf(r.account_id)?.group === grp);
    return (
      <SectionCard flush title={title} extra={<AccountSelect placeholder="Add account" style={{ width: 260 }} value={undefined as unknown as string}
                                                              filter={(a) => a.group === grp && !used.has(a.id)} onChange={addAccount} />}>
        <div className="pb-scroll">
          <DataTable size="small" rowKey="account_id" pagination={false} dataSource={list}
                 locale={{ emptyText: <EmptyState compact title={`Add ${grp} accounts to budget`} /> }}
                 columns={[
                   { title: "Account", key: "a", fixed: "left", width: 200, grid: { value: (r: Row) => groupOf(r.account_id)?.name ?? "" }, render: (_, r) => groupOf(r.account_id)?.name },
                   ...labels.map((lb, i) => ({ title: lb, key: `p${i}`, width: 120, render: (_: unknown, r: Row) => (
                     <InputNumber size="small" min={0} style={{ width: "100%" }} aria-label={`${groupOf(r.account_id)?.name} ${lb}`} value={r.amounts[i]}
                                  onChange={(v) => setRows((rs) => rs.map((x) => (x.account_id === r.account_id ? { ...x, amounts: x.amounts.map((a, j) => (j === i ? v : a)) } : x)))} />) })),
                   { title: "Total", key: "t", align: "right" as const, width: 120, grid: { value: (r: Row) => r.amounts.reduce<number>((s, x) => s + (x || 0), 0), filter: false as const }, render: (_: unknown, r: Row) => money(r.amounts.reduce<number>((s, x) => s + (x || 0), 0)) },
                   { title: "", key: "x", width: 70, render: (_: unknown, r: Row) => <Space size={2}>
                     <Button size="small" type="text" title="Copy the first amount to every period" aria-label="Fill all periods"
                             onClick={() => setRows((rs) => rs.map((x) => (x.account_id === r.account_id ? { ...x, amounts: x.amounts.map(() => x.amounts[0]) } : x)))}>⇉</Button>
                     <Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label="Remove account" onClick={() => setRows((rs) => rs.filter((x) => x.account_id !== r.account_id))} /></Space> },
                 ]} scroll={{ x: true }} />
        </div>
      </SectionCard>
    );
  };
  return (
    <PageContainer width="detail">
      <JsonPort kind="bills-budget" accepts={["bills-budgets"]} name={`Budget ${name || "new"}`} value={() => ({ name, fy, period, lines: rows.map((r) => ({ account_id: r.account_id, amounts: r.amounts })) })}
        onImport={(r) => {
          if (typeof r.name === "string") setName(r.name);
          if (typeof r.fy === "string") setFy(r.fy);
          if (typeof r.period === "string") setPeriod(r.period);
          if (Array.isArray(r.lines)) setRows((r.lines as { account_id: string; amounts: unknown[] }[]).map((l) => ({ account_id: l.account_id, amounts: (l.amounts ?? []).map((x) => Number(x) || null) })));
        }} />
      <PageHeader title={isNew ? "New Budget" : `Budget: ${name}`} breadcrumbs={[{ label: "Budgets", to: "/accountant/budgets" }, { label: isNew ? "New" : name }]}
                  actions={!isNew && <Link to={`/reports/budget_vs_actuals?budget_id=${id}`}><Button icon={<BarChartOutlined />}>Budget vs actuals</Button></Link>} />
      <SectionCard>
        <div className="pb-form-grid" style={{ maxWidth: 560 }}>
          <label htmlFor="b-name">Name *</label><Input id="b-name" size="small" maxLength={150} value={name} onChange={(e) => setName(e.target.value)} />
          <label>Fiscal year *</label><Select size="small" value={fy} onChange={setFy} options={fyList(curFy, 5).map((f) => ({ value: f, label: `Apr ${f.slice(0, 4)} - Mar ${Number(f.slice(0, 4)) + 1}` }))} />
          <label>Budget period *</label><Select size="small" value={period} onChange={setPeriod} options={PERIODS} />
        </div>
      </SectionCard>
      {section("income", "Income accounts")}
      {section("expense", "Expense accounts")}
      <Typography.Paragraph type="secondary">Tip: type the first month's amount and use ⇉ to copy it to every period.</Typography.Paragraph>
      <Space>
        <Button type="primary" disabled={!name.trim()} loading={save.isPending} onClick={() => save.mutate()}>{isNew ? "Create budget" : "Save"}</Button>
        <Button onClick={() => nav("/accountant/budgets")}>Cancel</Button>
      </Space>
    </PageContainer>
  );
}

/** Accountant > Tally via PracBridge: link the business to its Tally company (PracBridge desktop on the client's PC),
 * send final invoices and notes to Tally (approved in PracBridge, maker-checker), follow their status, and import the books
 * PracBridge synced from Tally (contract 26). */
import { CloudDownloadOutlined, ReloadOutlined, SendOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Checkbox, Form, Input, Select, Space, Tabs, Typography } from "antd";
import { useState } from "react";
import { Link } from "react-router-dom";

import PageContainer from "../components/layout/PageContainer";
import { DataTable, PageHeader, QueryState, SectionCard, StatusTag, FormJson } from "../components/ui";
import { bapi, qs, useBiz } from "../lib/biz";
import { dmy, money } from "../lib/format";

interface BridgeSettings {
  company_id: string; company_name: string; mode: "accounting" | "items"; sales_ledger: string; purchase_ledger: string;
  out_cgst: string; out_sgst: string; out_igst: string; out_cess: string; in_cgst: string; in_sgst: string; in_igst: string;
  in_cess: string; round_off: string; create_party_ledgers: boolean; debtor_group: string; creditor_group: string;
}
interface Status { connected: boolean; settings: BridgeSettings; counts: Record<string, number> }
interface Push { id: string; document_id: string | null; kind: string; title: string; status: string; error: string; master_id: number | null; pushed_at: string | null; created_by: string; created_at: string }
interface Doc { id: string; doc_type: string; doc_label: string; number: string; doc_date: string; party_name: string; grand_total: string; status: string }

const STATUS: Record<string, string> = { pending_approval: "Waiting for approval in PracBridge", approved: "Approved", sent: "Sent to the PC",
  pushed: "In Tally", failed: "Failed", rejected: "Sent back", cancelled: "Cancelled" };
const TYPES = ["sale_invoice", "purchase_invoice", "credit_note", "debit_note"];

export default function TallyBridge() {
  const { bid, periodRange } = useBiz();
  const range = { from: periodRange.from, to: periodRange.to };  // the app-wide period (context bar)
  const qc = useQueryClient();
  const { message } = App.useApp();
  const st = useQuery({ queryKey: ["tally-bridge", bid], queryFn: () => bapi<Status>(bid, "/tally-bridge") });
  const companies = useQuery({ queryKey: ["tally-bridge-companies", bid], enabled: !!st.data?.connected,
                               queryFn: () => bapi<{ companies: { id: string; name: string; gstin: string }[] }>(bid, "/tally-bridge/companies") });
  const pushes = useQuery({ queryKey: ["tally-pushes", bid], queryFn: () => bapi<{ items: Push[] }>(bid, "/tally-bridge/pushes") });
  const [docType, setDocType] = useState("sale_invoice");
  const docs = useQuery({ queryKey: ["docs", bid, docType, range, "final"],
                          queryFn: () => bapi<{ items: Doc[] }>(bid, `/documents${qs({ doc_type: docType, ...range, status: "final", page_size: 500 })}`) });
  const [picked, setPicked] = useState<string[]>([]);
  const [form] = Form.useForm<BridgeSettings>();
  const refreshAll = () => { for (const k of ["tally-bridge", "tally-pushes"]) void qc.invalidateQueries({ queryKey: [k, bid] }); };
  const save = useMutation({ mutationFn: (v: Partial<BridgeSettings>) => bapi<BridgeSettings>(bid, "/tally-bridge/settings", { method: "PUT", body: v }),
                             onSuccess: () => { message.success("Saved"); refreshAll(); }, onError: (e: Error) => message.error(e.message) });
  const push = useMutation({ mutationFn: () => bapi<{ results: { number: string; ok: boolean; error?: string }[] }>(bid, "/tally-bridge/push", { method: "POST", body: { document_ids: picked } }),
                             onSuccess: (r) => { const bad = r.results.filter((x) => !x.ok);
                               message[bad.length ? "warning" : "success"](`${r.results.length - bad.length} sent for approval in PracBridge${bad.length ? `; ${bad.length} not sent: ${bad.map((b) => `${b.number} (${b.error})`).join(", ")}` : ""}`);
                               setPicked([]); refreshAll(); }, onError: (e: Error) => message.error(e.message) });
  const refresh = useMutation({ mutationFn: () => bapi(bid, "/tally-bridge/refresh", { method: "POST" }), onSuccess: refreshAll, onError: (e: Error) => message.error(e.message) });
  const [preview, setPreview] = useState<{ vouchers: { number: string; voucher_type: string; date: string; amount: string; already: boolean; skip_reason: string }[]; summary: Record<string, unknown> } | null>(null);
  const pull = useMutation({ mutationFn: () => bapi(bid, "/tally-bridge/pull/preview", { method: "POST" }), onSuccess: setPreview, onError: (e: Error) => message.error(e.message) });
  const doImport = useMutation({ mutationFn: () => bapi<{ journals: number; accounts_created: number }>(bid, "/tally-bridge/pull/import", { method: "POST", body: { mapping: {}, opening_date: "" } }),
                                 onSuccess: (r) => { message.success(`${r.journals} vouchers imported, ${r.accounts_created} accounts created`); pull.mutate(); },
                                 onError: (e: Error) => message.error(e.message) });
  const s = st.data?.settings;
  const latest = new Map<string, Push>();
  for (const p of pushes.data?.items ?? []) if (p.kind === "invoice" && p.document_id && !latest.has(p.document_id)) latest.set(p.document_id, p);

  return (
    <PageContainer>
      <PageHeader title="Tally via PracBridge" subtitle="Send invoices to the client's Tally and bring Tally's books in, through the PracBridge desktop app on the client's PC." />
      <QueryState query={st}>
        {st.data && !st.data.connected && <Alert type="warning" showIcon message="PracBridge is not connected to PracBills yet (PRACBRIDGE_URL and PRACBRIDGE_SERVICE_KEY)." />}
        {st.data?.connected && (
          <Tabs items={[
            { key: "send", label: "Send to Tally", children: !s?.company_id ? <Alert type="info" showIcon message="Link this business to its Tally company in Settings first." /> : (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Select value={docType} onChange={(v) => { setDocType(v); setPicked([]); }} style={{ width: 200 }}
                    options={TYPES.map((t) => ({ value: t, label: t.replace("_", " ").replace(/^./, (c) => c.toUpperCase()) }))} />
                  <Button type="primary" icon={<SendOutlined />} disabled={!picked.length} loading={push.isPending} onClick={() => push.mutate()}>
                    Send {picked.length || ""} to Tally
                  </Button>
                  <Button icon={<ReloadOutlined />} loading={refresh.isPending} onClick={() => refresh.mutate()}>Check status</Button>
                </Space>
                <QueryState query={docs}>
                  <DataTable<Doc> rowKey="id" size="small" dataSource={docs.data?.items ?? []} exportName="Documents for Tally"
                    rowSelection={{ selectedRowKeys: picked, onChange: (k) => setPicked(k as string[]) }}
                    columns={[{ title: "Date", dataIndex: "doc_date", render: (v: string) => dmy(v) },
                      { title: "Number", dataIndex: "number", render: (v: string, d) => <Link to={`/docs/${d.doc_type}/${d.id}`}>{v}</Link> },
                      { title: "Party", dataIndex: "party_name" }, { title: "Total", dataIndex: "grand_total", align: "right", render: (v: string) => money(v) },
                      { title: "In Tally", key: "t", grid: { value: (d) => latest.get(d.id)?.status ?? "not sent" },
                        render: (_: unknown, d) => { const p = latest.get(d.id); return p ? <StatusTag status={p.status} title={p.error}>{STATUS[p.status] ?? p.status}</StatusTag> : <StatusTag tone="slate">Not sent</StatusTag>; } }]} />
                </QueryState>
              </>) },
            { key: "log", label: "Sent", children: (
              <QueryState query={pushes}>
                <DataTable<Push> rowKey="id" size="small" dataSource={pushes.data?.items ?? []} exportName="Sent to Tally"
                  columns={[{ title: "Sent", dataIndex: "created_at", render: (v: string, p) => <span>{dmy(v)}<br /><Typography.Text type="secondary">{p.created_by}</Typography.Text></span> },
                    { title: "What", dataIndex: "title" }, { title: "Kind", dataIndex: "kind" },
                    { title: "Status", dataIndex: "status", render: (v: string, p) => <StatusTag status={v} title={p.error}>{STATUS[v] ?? v}</StatusTag> },
                    { title: "Tally Master ID", dataIndex: "master_id" }, { title: "Error", dataIndex: "error" }]} />
              </QueryState>) },
            { key: "pull", label: "Import from Tally", children: !s?.company_id ? <Alert type="info" showIcon message="Link this business to its Tally company in Settings first." /> : (
              <SectionCard title={`Books synced from ${s.company_name}`} extra={<Space>
                <Button icon={<CloudDownloadOutlined />} loading={pull.isPending} onClick={() => pull.mutate()}>Preview</Button>
                <Button type="primary" disabled={!preview} loading={doImport.isPending} onClick={() => doImport.mutate()}>Import new vouchers</Button></Space>}>
                <Typography.Paragraph type="secondary">Ledger account types are guessed from the Tally groups; review them in Accountant &gt; Import from Tally when they need changing.</Typography.Paragraph>
                {preview && <DataTable rowKey="number" size="small" dataSource={preview.vouchers} exportName="Tally vouchers"
                  columns={[{ title: "Date", dataIndex: "date", render: (v: string) => dmy(v) }, { title: "Type", dataIndex: "voucher_type" },
                    { title: "Number", dataIndex: "number" }, { title: "Amount", dataIndex: "amount", align: "right", render: (v: string) => money(v) },
                    { title: "", key: "s", render: (_: unknown, v: { already: boolean; skip_reason: string }) => v.already ? <StatusTag tone="green">Already in books</StatusTag> : v.skip_reason ? <StatusTag tone="orange">{v.skip_reason}</StatusTag> : <StatusTag tone="blue">New</StatusTag> }]} />}
              </SectionCard>) },
            { key: "settings", label: "Settings", children: (
              <Form form={form} layout="vertical" initialValues={s} key={s?.company_id || "none"} onFinish={(v) => save.mutate(v)} style={{ maxWidth: 900 }}>
                <FormJson form={form} kind="bills-tally-settings" />
                <Form.Item name="company_id" label="Tally company (from PracBridge)" rules={[{ required: true }]}>
                  <Select showSearch optionFilterProp="label" loading={companies.isLoading}
                    options={(companies.data?.companies ?? []).map((c) => ({ value: c.id, label: `${c.name}${c.gstin ? ` · ${c.gstin}` : ""}` }))}
                    onChange={(v) => form.setFieldValue("company_name", companies.data?.companies.find((c) => c.id === v)?.name ?? "")} />
                </Form.Item>
                <Form.Item name="company_name" hidden><Input /></Form.Item>
                <Form.Item name="mode" label="Send invoices as">
                  <Select options={[{ value: "accounting", label: "Accounting vouchers (ledgers only; recommended)" }, { value: "items", label: "Item invoices (stock items must exist in Tally)" }]} />
                </Form.Item>
                <Typography.Paragraph type="secondary">Ledger names in Tally. {"{rate}"} is the GST rate, {"{half}"} half of it (CGST / SGST).</Typography.Paragraph>
                <Space wrap>
                  {(["sales_ledger", "purchase_ledger", "out_cgst", "out_sgst", "out_igst", "out_cess", "in_cgst", "in_sgst", "in_igst", "in_cess", "round_off", "debtor_group", "creditor_group"] as const).map((k) => (
                    <Form.Item key={k} name={k} label={k.replace(/_/g, " ").replace("out ", "output ").replace("in ", "input ")}><Input style={{ width: 240 }} /></Form.Item>))}
                </Space>
                <Form.Item name="create_party_ledgers" valuePropName="checked"><Checkbox>Create the party's ledger in Tally when it is missing</Checkbox></Form.Item>
                <Button type="primary" htmlType="submit" loading={save.isPending}>Save</Button>
              </Form>) },
          ]} />
        )}
      </QueryState>
    </PageContainer>
  );
}

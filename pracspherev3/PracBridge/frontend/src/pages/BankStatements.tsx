import { CloudUploadOutlined, SendOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, AutoComplete, Button, Checkbox, Drawer, Form, Input, Modal, Popconfirm, Select, Space, Tag, Upload } from "antd";
import { useState } from "react";
import { bridge, type BankLine, type BankRule, type BankStatement } from "../api/bridge";
import { atLeast, useAuth } from "../auth";
import { DataTable, PageHeader, QueryState, SectionCard, StatusTag } from "../components/ui";
import { fmtDate, fmtDateTime, inr, OUTBOX_STATUS } from "../lib/format";
import Muted from "../lib/Muted";

/** Bank statement to Tally: upload, map each line to a ledger (rules learn), send for approval (spec 02 BNK-*). */
export default function BankStatements() {
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["statements"], queryFn: () => bridge.statements() });
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => bridge.companies() });
  const [uploading, setUploading] = useState(false);
  const [openId, setOpenId] = useState<string | null>(null);
  const [form] = Form.useForm();
  const companyId: string | undefined = Form.useWatch("company_id", form);
  const ledgers = useQuery({ queryKey: ["records", companyId, "ledger", "all"], enabled: !!companyId,
    queryFn: () => bridge.records(companyId!, { record_type: "ledger", page_size: 500 }) });
  const upload = useMutation({
    mutationFn: (v: { company_id: string; bank_ledger: string; file: File }) => bridge.uploadStatement(v.company_id, v.bank_ledger, v.file),
    onSuccess: (st) => { message.success(`${st.lines_total} lines read`); setUploading(false); form.resetFields();
      void qc.invalidateQueries({ queryKey: ["statements"] }); setOpenId(st.id); },
    onError: (e: Error) => message.error(e.message),
  });
  const member = atLeast(user, "member");

  return (
    <>
      <PageHeader title="Bank statements" subtitle="Upload a statement from net banking, map each line to a ledger, and send the entries for approval."
        actions={member ? <Button type="primary" icon={<CloudUploadOutlined />} onClick={() => setUploading(true)}>Upload statement</Button> : undefined} />
      <QueryState query={list}>
        <DataTable<BankStatement> rowKey="id" dataSource={list.data || []} exportName="Bank statements"
          onRow={(r) => ({ onClick: () => setOpenId(r.id), style: { cursor: "pointer" } })}
          columns={[
            { title: "Company", dataIndex: "company_name" },
            { title: "Bank ledger", dataIndex: "bank_ledger" },
            { title: "Period", key: "period", grid: { value: (r) => r.period_from || "" },
              render: (_: unknown, r) => `${fmtDate(r.period_from)} to ${fmtDate(r.period_to)}` },
            { title: "Lines", dataIndex: "lines_total", align: "right" },
            { title: "Mapped", dataIndex: "lines_mapped", align: "right" },
            { title: "Sent", key: "sent", grid: { value: (r) => r.lines_sent }, render: (_: unknown, r) => (
              <StatusTag tone={r.lines_sent + r.lines_skipped === r.lines_total ? "green" : "orange"}>
                {r.lines_sent + r.lines_skipped} / {r.lines_total} done
              </StatusTag>) },
            { title: "Uploaded", dataIndex: "created_at", render: (v: string, r) => <span>{fmtDateTime(v)}<br /><Muted>{r.uploaded_by} · {r.file_name}</Muted></span> },
          ]} />
      </QueryState>
      <Modal open={uploading} title="Upload bank statement" onCancel={() => setUploading(false)} okText="Read statement"
        confirmLoading={upload.isPending} destroyOnHidden
        onOk={() => void form.validateFields().then((v) => upload.mutate({ company_id: v.company_id, bank_ledger: v.bank_ledger,
          file: v.file?.[0]?.originFileObj }))}>
        <Form form={form} layout="vertical">
          <Form.Item name="company_id" label="Company" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={(companies.data || []).filter((c) => c.subscribed).map((c) => ({ value: c.id, label: c.name }))} />
          </Form.Item>
          <Form.Item name="bank_ledger" label="Bank ledger in Tally" rules={[{ required: true }]}>
            <AutoComplete options={(ledgers.data?.items || []).filter((l) => /bank/i.test(l.parent) || /bank/i.test(l.name)).map((l) => ({ value: l.name }))}
              filterOption placeholder="e.g. HDFC Bank 5678" />
          </Form.Item>
          <Form.Item name="file" label="Statement (.xlsx or .csv)" valuePropName="fileList" getValueFromEvent={(e) => e?.fileList}
            rules={[{ required: true, message: "Choose the file" }]}>
            <Upload beforeUpload={() => false} maxCount={1} accept=".xlsx,.xlsm,.csv,.txt"><Button>Choose file</Button></Upload>
          </Form.Item>
        </Form>
      </Modal>
      <StatementDrawer id={openId} onClose={() => setOpenId(null)} canEdit={member} />
    </>
  );
}

function StatementDrawer({ id, onClose, canEdit }: { id: string | null; onClose: () => void; canEdit: boolean }) {
  const { message } = App.useApp();
  const qc = useQueryClient();
  const st = useQuery({ queryKey: ["statement", id], enabled: !!id, queryFn: () => bridge.statement(id!) });
  const companyId = st.data?.company_id;
  const ledgers = useQuery({ queryKey: ["records", companyId, "ledger", "all"], enabled: !!companyId,
    queryFn: () => bridge.records(companyId!, { record_type: "ledger", page_size: 500 }) });
  const rules = useQuery({ queryKey: ["rules", companyId], enabled: !!companyId, queryFn: () => bridge.rules(companyId!) });
  const [selected, setSelected] = useState<string[]>([]);
  const [remember, setRemember] = useState<{ line: BankLine; text: string } | null>(null);
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["statement", id] }); void qc.invalidateQueries({ queryKey: ["statements"] }); };
  const patch = useMutation({ mutationFn: (v: { line: BankLine; body: Parameters<typeof bridge.patchLine>[2] }) => bridge.patchLine(id!, v.line.id, v.body),
    onSuccess: refresh, onError: (e: Error) => message.error(e.message) });
  const send = useMutation({ mutationFn: (ids?: string[]) => bridge.sendLines(id!, ids),
    onSuccess: (r) => { message.success(`${r.sent} entries sent for approval`); setSelected([]); refresh(); void qc.invalidateQueries({ queryKey: ["outbox"] }); },
    onError: (e: Error) => message.error(e.message) });
  const delRule = useMutation({ mutationFn: bridge.deleteRule, onSuccess: () => void qc.invalidateQueries({ queryKey: ["rules", companyId] }) });
  const L = (ledgers.data?.items || []).map((l) => ({ value: l.name }));
  const s = st.data;
  const open = (l: BankLine) => !l.outbox_item_id && canEdit;

  return (
    <Drawer open={!!id} width="92%" onClose={onClose} title={s ? `${s.company_name} · ${s.bank_ledger}` : "Statement"}
      extra={s && canEdit && (
        <Space>
          <Button disabled={!selected.length} loading={send.isPending} onClick={() => send.mutate(selected)}>Send selected</Button>
          <Button type="primary" icon={<SendOutlined />} loading={send.isPending} disabled={s.lines_mapped <= s.lines_sent}
            onClick={() => send.mutate(undefined)}>Send all mapped for approval</Button>
        </Space>)}>
      <QueryState query={st}>
        {s && (
          <>
            <Muted>{fmtDate(s.period_from)} to {fmtDate(s.period_to)} · {s.lines_total} lines · {s.lines_mapped} mapped · {s.lines_sent} sent · {s.lines_skipped} skipped</Muted>
            <DataTable<BankLine> rowKey="id" size="small" dataSource={s.lines || []} exportName={`${s.bank_ledger} statement`}
              pagination={{ pageSize: 100 }}
              rowSelection={canEdit ? { selectedRowKeys: selected, onChange: (k) => setSelected(k as string[]),
                getCheckboxProps: (l) => ({ disabled: !!l.outbox_item_id || l.skipped || !l.ledger }) } : undefined}
              columns={[
                { title: "Date", dataIndex: "txn_date", render: (v: string) => fmtDate(v) },
                { title: "Narration", dataIndex: "narration", render: (v: string, l) => <span>{v}{l.reference && <><br /><Muted>{l.reference}</Muted></>}</span> },
                { title: "Withdrawal", dataIndex: "withdrawal", align: "right", render: (v: string) => (Number(v) ? inr(v) : "") },
                { title: "Deposit", dataIndex: "deposit", align: "right", render: (v: string) => (Number(v) ? inr(v) : "") },
                { title: "Ledger", dataIndex: "ledger", width: 280, render: (v: string, l) => open(l)
                  ? <Space.Compact style={{ width: "100%" }}>
                      <AutoComplete defaultValue={v} options={L} filterOption style={{ width: "100%" }} placeholder="Choose ledger"
                        onBlur={(e) => { const nv = (e.target as HTMLInputElement).value; if (nv !== v) patch.mutate({ line: l, body: { ledger: nv } }); }}
                        onSelect={(nv: string) => nv !== v && patch.mutate({ line: l, body: { ledger: nv } })} />
                    </Space.Compact>
                  : <span>{v || "-"} {l.suggested_by && l.suggested_by !== "person" && <Tag>{l.suggested_by === "rule" ? "rule" : "matched"}</Tag>}</span> },
                { title: "Type", dataIndex: "voucher_type", width: 130, render: (v: string, l) => open(l)
                  ? <Select size="small" value={v || ""} style={{ width: 120 }} onChange={(nv) => patch.mutate({ line: l, body: { voucher_type: nv } })}
                      options={[{ value: "", label: Number(l.withdrawal) ? "Payment" : "Receipt" }, { value: "Payment", label: "Payment" },
                        { value: "Receipt", label: "Receipt" }, { value: "Contra", label: "Contra" }]} />
                  : v || (Number(l.withdrawal) ? "Payment" : "Receipt") },
                { title: "Status", key: "status", grid: { value: (l) => l.outbox_status || (l.skipped ? "skipped" : l.ledger ? "mapped" : "to map") },
                  render: (_: unknown, l) => l.outbox_item_id ? <StatusTag status={l.outbox_status}>{OUTBOX_STATUS[l.outbox_status] || l.outbox_status}</StatusTag>
                    : l.skipped ? <StatusTag tone="slate">Skipped</StatusTag> : l.ledger ? <StatusTag tone="blue">Mapped</StatusTag> : <StatusTag tone="orange">To map</StatusTag> },
                ...(canEdit ? [{ title: "", key: "act", grid: false as const, render: (_: unknown, l: BankLine) => open(l) && (
                  <Space size={4}>
                    <Checkbox checked={l.skipped} onChange={(e) => patch.mutate({ line: l, body: { skipped: e.target.checked } })}>Skip</Checkbox>
                    <Button size="small" type="link" disabled={!l.ledger} onClick={() => setRemember({ line: l, text: l.narration.slice(0, 30) })}>Remember</Button>
                  </Space>) }] : []),
              ]} />
            <SectionCard title="Rules for this company">
              <DataTable<BankRule> rowKey="id" size="small" pagination={false} dataSource={rules.data || []} exportName="bank rules" jsonKind="bank-rules"
                columns={[{ title: "Narration contains", dataIndex: "contains" }, { title: "Ledger", dataIndex: "ledger" },
                  { title: "Type", dataIndex: "voucher_type" }, { title: "Used", dataIndex: "uses", align: "right" },
                  { title: "", key: "del", grid: false, render: (_: unknown, r) => (
                    <Popconfirm title="Delete this rule?" onConfirm={() => delRule.mutate(r.id)}><Button size="small" type="link" danger>Delete</Button></Popconfirm>) }]} />
            </SectionCard>
          </>
        )}
      </QueryState>
      <Modal open={!!remember} title="Remember for next time" okText="Save rule" onCancel={() => setRemember(null)}
        onOk={() => { if (remember) patch.mutate({ line: remember.line, body: { remember: remember.text } }); setRemember(null); }}>
        <p>When a narration contains this text, use <b>{remember?.line.ledger}</b>:</p>
        <Input value={remember?.text} onChange={(e) => remember && setRemember({ ...remember, text: e.target.value })} maxLength={120} />
      </Modal>
    </Drawer>
  );
}

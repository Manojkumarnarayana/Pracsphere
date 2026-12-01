import { CheckOutlined, RollbackOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Drawer, Input, Popconfirm, Space, Tabs, Typography } from "antd";
import { useState } from "react";
import { bridge, type OutboxItem } from "../api/bridge";
import { atLeast, useAuth } from "../auth";
import { DataTable, KeyValueGrid, PageHeader, QueryState, SectionCard, StatusTag, addEach, str } from "../components/ui";
import { fmtDate, fmtDateTime, inr, OUTBOX_STATUS } from "../lib/format";
import Muted from "../lib/Muted";

const TABS = [
  { key: "pending_approval", label: "Waiting for approval" },
  { key: "approved,sent", label: "Approved" },
  { key: "pushed", label: "Written to Tally" },
  { key: "failed", label: "Failed" },
  { key: "rejected,cancelled", label: "Sent back / cancelled" },
];

interface Line { ledger: string; side: string; amount: string }
interface InvItem { stock_item: string; quantity: string; unit: string; rate: string; discount_pct: string; ledger: string }

export default function Outbox() {
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [tab, setTab] = useState(TABS[0].key);
  const list = useQuery({ queryKey: ["outbox", tab], queryFn: () => bridge.outbox(tab), refetchInterval: 15_000 });
  const [openId, setOpenId] = useState<string | null>(null);
  const item = useQuery({ queryKey: ["outbox-item", openId], enabled: !!openId, queryFn: () => bridge.outboxItem(openId!) });
  const [note, setNote] = useState("");
  const done = (text: string) => () => {
    message.success(text);
    setNote("");
    void qc.invalidateQueries({ queryKey: ["outbox"] });
    void qc.invalidateQueries({ queryKey: ["outbox-item", openId] });
    void qc.invalidateQueries({ queryKey: ["summary"] });
  };
  const onErr = (e: Error) => message.error(e.message);
  const approve = useMutation({ mutationFn: () => bridge.approve(openId!, note), onSuccess: done("Approved; it goes to the PC on its next check-in"), onError: onErr });
  const reject = useMutation({ mutationFn: () => bridge.reject(openId!, note), onSuccess: done("Sent back to the preparer"), onError: onErr });
  const cancel = useMutation({ mutationFn: () => bridge.cancel(openId!), onSuccess: done("Cancelled"), onError: onErr });
  const retry = useMutation({ mutationFn: () => bridge.retry(openId!), onSuccess: done("Sent again"), onError: onErr });
  const [picked, setPicked] = useState<string[]>([]);
  const batch = useMutation({ mutationFn: () => bridge.approveBatch(picked),
    onSuccess: (r) => { message.success(`${r.approved.length} approved${r.skipped.length ? `, ${r.skipped.length} skipped (yours)` : ""}`);
      setPicked([]); void qc.invalidateQueries({ queryKey: ["outbox"] }); void qc.invalidateQueries({ queryKey: ["summary"] }); },
    onError: onErr });
  const canBatch = tab === "pending_approval" && atLeast(user, "manager");
  const i = item.data;
  const lines = (i?.payload?.entries as Line[] | undefined) || [];
  const invItems = (i?.payload?.items as InvItem[] | undefined) || [];
  const invTaxes = (i?.payload?.taxes as { ledger: string; amount: string }[] | undefined) || [];

  return (
    <>
      <PageHeader title="Approvals" subtitle="Writes to Tally. Each one is approved by someone other than the person who prepared it, then the PC writes exactly the XML you see." />
      <Tabs activeKey={tab} onChange={(k) => { setTab(k); setPicked([]); }} items={TABS}
        tabBarExtraContent={canBatch && (
          <Button type="primary" icon={<CheckOutlined />} disabled={!picked.length} loading={batch.isPending} onClick={() => batch.mutate()}>
            Approve selected ({picked.length})
          </Button>)} />
      <QueryState query={list}>
        <DataTable<OutboxItem> rowKey="id" dataSource={list.data || []} exportName={`PracBridge writes ${tab}`}
          rowSelection={canBatch ? { selectedRowKeys: picked, onChange: (k) => setPicked(k as string[]),
            getCheckboxProps: (r) => ({ disabled: !r.can_review }) } : undefined}
          onRow={(r) => ({ onClick: () => setOpenId(r.id), style: { cursor: "pointer" } })}
          columns={[
            { title: "Write", dataIndex: "title" },
            { title: "Company", dataIndex: "company_name" },
            { title: "From", dataIndex: "source_app" },
            { title: "Prepared", dataIndex: "prepared_by", render: (v: string, r) => <span>{v}<br /><Muted>{fmtDateTime(r.created_at)}</Muted></span> },
            { title: "Reviewed", dataIndex: "reviewed_by", render: (v: string, r) => (v ? <span>{v}<br /><Muted>{fmtDateTime(r.reviewed_at)}</Muted></span> : "-") },
            { title: "Status", dataIndex: "status", render: (v: string) => <StatusTag status={v}>{OUTBOX_STATUS[v] || v}</StatusTag> },
          ]}
          jsonKind="tally-writes" jsonImport={atLeast(user, "member") ? { onImport: (rows) => addEach(rows, { what: "writes (each waits for approval)", allowNoKey: true, key: () => "",
            add: (r) => { const t = str(r.object_type) || "voucher"; const obj = (r.payload ?? r[t] ?? {}) as Record<string, unknown>;
              return bridge.createWrite({ company_id: str(r.company_id), object_type: t, [t]: { ...obj, action: str(r.action) || "create" } }); } })
            .finally(() => void qc.invalidateQueries()) } : undefined} />
      </QueryState>
      <Drawer open={!!openId} width={720} onClose={() => { setOpenId(null); setNote(""); }} title={i?.title || "Write"}
        extra={i && <StatusTag status={i.status}>{OUTBOX_STATUS[i.status] || i.status}</StatusTag>}>
        <QueryState query={item}>
          {i && (
            <>
              {i.status === "pending_approval" && !i.can_review && (
                <Alert type="info" showIcon style={{ marginBottom: 12 }}
                  message={atLeast(user, "manager") ? "You prepared this write, so someone else must approve it." : "A manager approves writes."} />
              )}
              {i.error && <Alert type="error" showIcon style={{ marginBottom: 12 }} message={i.error} />}
              <KeyValueGrid items={[
                { label: "Company", value: i.company_name },
                { label: "What", value: `${i.action} ${i.object_type}` },
                { label: "From", value: `${i.source_app}${i.source_ref ? ` (${i.source_ref})` : ""}` },
                { label: "Prepared by", value: i.prepared_by },
                { label: "Reviewed by", value: i.reviewed_by ? `${i.reviewed_by}${i.review_note ? `: ${i.review_note}` : ""}` : "-" },
                { label: "Written to Tally", value: i.pushed_at ? `${fmtDateTime(i.pushed_at)}${i.master_id ? ` (Master ID ${i.master_id})` : ""}` : "-" },
                { label: "Attempts", value: String(i.attempts) },
              ]} />
              {i.object_type === "voucher" && (
                <SectionCard title={`${String(i.payload.voucher_type)} ${fmtDate(String(i.payload.date))}`}>
                  <DataTable<Line> rowKey={(r) => `${r.ledger}-${r.side}-${r.amount}`} size="small" pagination={false} serial={false}
                    sortable={false} filterable={false} exportable={false} dataSource={lines}
                    columns={[{ title: "Ledger", dataIndex: "ledger" },
                      { title: "Dr", key: "dr", align: "right", render: (_: unknown, l) => (l.side === "dr" ? inr(l.amount) : "") },
                      { title: "Cr", key: "cr", align: "right", render: (_: unknown, l) => (l.side === "cr" ? inr(l.amount) : "") }]} />
                  {i.payload.narration ? <Typography.Paragraph style={{ marginTop: 8 }}>{String(i.payload.narration)}</Typography.Paragraph> : null}
                </SectionCard>
              )}
              {i.object_type === "invoice" && (
                <SectionCard title={`${String(i.payload.voucher_type)} ${String(i.payload.number || "")} ${fmtDate(String(i.payload.date))} · ${String(i.payload.party_ledger)}`}>
                  <DataTable<InvItem> rowKey={(r) => `${r.stock_item}-${r.quantity}-${r.rate}`} size="small" pagination={false} serial={false}
                    sortable={false} filterable={false} exportable={false} dataSource={invItems}
                    columns={[{ title: "Item", dataIndex: "stock_item" }, { title: "Qty", key: "q", align: "right", render: (_: unknown, r) => `${r.quantity} ${r.unit}` },
                      { title: "Rate", dataIndex: "rate", align: "right", render: (v: string) => inr(v) },
                      { title: "Disc %", dataIndex: "discount_pct", align: "right", render: (v: string) => (Number(v) ? v : "") },
                      { title: "Ledger", dataIndex: "ledger" }]} />
                  {invTaxes.map((t) => <div key={t.ledger}>{t.ledger}: {inr(t.amount)}</div>)}
                </SectionCard>
              )}
              <SectionCard title="Tally XML" extra={<Muted>SHA-256 {i.xml_sha256?.slice(0, 12)}...</Muted>}>
                <pre style={{ fontSize: 11, whiteSpace: "pre-wrap", wordBreak: "break-all", maxHeight: 260, overflow: "auto" }}>
                  {(i.xml || "").replace(/></g, ">\n<")}
                </pre>
              </SectionCard>
              {Object.keys(i.tally_response || {}).length > 0 && (
                <SectionCard title="Tally's answer"><pre style={{ fontSize: 12 }}>{JSON.stringify(i.tally_response, null, 2)}</pre></SectionCard>
              )}
              {i.can_review && (
                <Space direction="vertical" style={{ width: "100%" }}>
                  <Input.TextArea rows={2} placeholder="Note (needed to send back)" value={note} onChange={(e) => setNote(e.target.value)} />
                  <Space>
                    <Button type="primary" icon={<CheckOutlined />} loading={approve.isPending} onClick={() => approve.mutate()}>Approve</Button>
                    <Button danger icon={<RollbackOutlined />} loading={reject.isPending} disabled={!note.trim()} onClick={() => reject.mutate()}>Send back</Button>
                  </Space>
                </Space>
              )}
              <Space style={{ marginTop: 12 }}>
                {i.status === "failed" && atLeast(user, "manager") && (
                  <Popconfirm title="Retry this write?" description="Check in Tally that it was not written, or it will be written twice."
                    okText="I checked, retry" onConfirm={() => retry.mutate()}>
                    <Button>Retry</Button>
                  </Popconfirm>
                )}
                {["pending_approval", "approved", "failed"].includes(i.status) && (
                  <Popconfirm title="Cancel this write?" okText="Cancel write" okButtonProps={{ danger: true }} onConfirm={() => cancel.mutate()}>
                    <Button>Cancel write</Button>
                  </Popconfirm>
                )}
              </Space>
            </>
          )}
        </QueryState>
      </Drawer>
    </>
  );
}

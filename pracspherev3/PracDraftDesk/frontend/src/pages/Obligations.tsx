/** Obligations and reminders across every live document (spec 02 REG-03), ticked off in any order. */
import { PlusOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Checkbox, DatePicker, Empty, Form, Input, Modal, Segmented, Select, Space, Table } from "antd";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { Draft, Obligation, ObligationKind, Page } from "../api/types";
import { atLeast, useAuth } from "../auth";
import { ErrorBox, errorText, fmtDate, fmtDateTime } from "../components/common";
import PageHeader from "../components/ui/PageHeader";
import SectionCard from "../components/ui/SectionCard";
import ToneTag from "../components/ui/StatusTag";

const KINDS: ObligationKind[] = ["renewal", "payment", "deliverable", "notice", "filing", "other"];
const viewFrom = (sp: URLSearchParams) => (sp.get("overdue") === "true" ? "overdue" : sp.get("due") ? "due30" : sp.get("view") || "open");

/** Add an obligation to any live document from this page (it is stored on that draft). */
function AddObligation({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form] = Form.useForm();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const drafts = useQuery({ queryKey: ["obl-drafts", q], enabled: open,
    queryFn: () => api<Page<Draft>>(`/drafts?page_size=20${q ? `&q=${encodeURIComponent(q)}` : ""}`) });
  const add = useMutation({
    mutationFn: (v: { draft_id: string; title: string; kind: ObligationKind; due_date?: { format: (f: string) => string } | null; owner_name?: string }) =>
      api(`/drafts/${v.draft_id}/obligations`, { method: "POST", body: { title: v.title, kind: v.kind, owner_name: v.owner_name || "",
        due_date: v.due_date ? v.due_date.format("YYYY-MM-DD") : null } }),
    onSuccess: () => {
      message.success("Obligation added");
      void qc.invalidateQueries({ queryKey: ["obligations-all"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
      form.resetFields();
      onClose();
    },
    onError: (e) => message.error(errorText(e)),
  });
  return (
    <Modal title="Add obligation" open={open} onCancel={onClose} okText="Add" confirmLoading={add.isPending} onOk={() => form.submit()} destroyOnHidden>
      <Form form={form} layout="vertical" initialValues={{ kind: "other" }} onFinish={(v) => add.mutate(v)}>
        <Form.Item name="draft_id" label="Document" rules={[{ required: true, message: "Pick the document this obligation comes from" }]}>
          <Select showSearch filterOption={false} onSearch={setQ} loading={drafts.isLoading} placeholder="Search by title, number or text"
            options={(drafts.data?.items || []).filter((d) => d.status !== "archived").map((d) => ({ value: d.id, label: `${d.draft_no} · ${d.title}` }))} />
        </Form.Item>
        <Form.Item name="title" label="Obligation" rules={[{ required: true, message: "Say what is owed" }]}><Input maxLength={300} placeholder="e.g. Pay the quarterly rent" /></Form.Item>
        <Space.Compact block>
          <Form.Item name="kind" label="Kind" style={{ flex: 1 }}><Select options={KINDS.map((k) => ({ value: k, label: k[0].toUpperCase() + k.slice(1) }))} /></Form.Item>
          <Form.Item name="due_date" label="Due" style={{ flex: 1, marginLeft: 12 }}><DatePicker style={{ width: "100%", minWidth: 150 }} format="DD-MM-YYYY" /></Form.Item>
        </Space.Compact>
        <Form.Item name="owner_name" label="Owner"><Input maxLength={200} placeholder="Who looks after it" /></Form.Item>
      </Form>
    </Modal>
  );
}

export default function Obligations() {
  const [sp] = useSearchParams();
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [view, setView] = useState<string>(() => viewFrom(sp));
  const [adding, setAdding] = useState(false);
  const spKey = sp.toString();
  useEffect(() => { setView(viewFrom(sp)); }, [spKey]); // eslint-disable-line react-hooks/exhaustive-deps
  const days = sp.get("due") || "30";
  const params = new URLSearchParams(view === "overdue" ? { status: "open", overdue: "true" } : view === "due30" ? { status: "open", due_within: days } : { status: view });
  const q = useQuery({ queryKey: ["obligations-all", params.toString()], queryFn: () => api<Obligation[]>(`/obligations?${params}`) });
  const tick = useMutation({
    mutationFn: (o: Obligation) => api(`/drafts/${o.draft_id}/obligations/${o.id}`, { method: "PATCH", body: { done: !o.done_at } }),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["obligations-all"] }); void qc.invalidateQueries({ queryKey: ["dashboard"] }); },
    onError: (e) => message.error(errorText(e)),
  });
  const canTick = atLeast(user, "member");
  return (
    <div>
      <PageHeader title="Obligations" subtitle="Renewals, payments, deliverables and notices owed under the documents. Tick them off in any order."
        actions={canTick && <Button type="primary" icon={<PlusOutlined />} onClick={() => setAdding(true)} data-testid="add-obligation">Add obligation</Button>} />
      <SectionCard style={{ marginBottom: 12 }}>
        <div style={{ overflowX: "auto" }}><Segmented value={view} onChange={(v) => setView(String(v))}
          options={[{ value: "open", label: "Open" }, { value: "overdue", label: "Overdue" }, { value: "due30", label: `Due in ${days} days` }, { value: "done", label: "Done" }, { value: "all", label: "All" }]} /></div>
      </SectionCard>
      <ErrorBox error={q.error} />
      <Table<Obligation> rowKey="id" size="middle" loading={q.isLoading} dataSource={q.data} scroll={{ x: 900 }} pagination={{ pageSize: 50 }}
        locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={view === "open" || view === "all" ? "No obligations recorded yet. Add the renewals, payments and notices owed under a document." : "Nothing here"}>
          {canTick && (view === "open" || view === "all") && <Button icon={<PlusOutlined />} onClick={() => setAdding(true)}>Add obligation</Button>}
        </Empty> }}
        columns={[
          { title: "", width: 48, render: (_, o) => <Checkbox checked={!!o.done_at} disabled={!canTick} aria-label={`Done: ${o.title}`} onChange={() => tick.mutate(o)} /> },
          { title: "Obligation", dataIndex: "title", render: (v, o) => <Space size={6}><span style={{ color: o.done_at ? "var(--pr-green-fg)" : undefined }}>{v}</span>
            {o.overdue && <ToneTag tone="red">Overdue</ToneTag>}{o.done_at && <ToneTag tone="green">Done</ToneTag>}</Space> },
          { title: "Kind", dataIndex: "kind", width: 110, render: (v) => <ToneTag tone="slate">{v}</ToneTag> },
          { title: "Due", dataIndex: "due_date", width: 120, render: fmtDate },
          { title: "Document", dataIndex: "draft_no", width: 160, render: (v, o) => <Link to={`/drafts/${o.draft_id}`}>{v}</Link> },
          { title: "Client", dataIndex: "client_name", width: 200, ellipsis: true },
          { title: "Owner", dataIndex: "owner_name", width: 120 },
          { title: "Done", dataIndex: "done_at", width: 200, render: (v, o) => (v ? `${fmtDateTime(v)} · ${o.done_by_name}` : "") },
        ]} />
      <AddObligation open={adding} onClose={() => setAdding(false)} />
    </div>
  );
}

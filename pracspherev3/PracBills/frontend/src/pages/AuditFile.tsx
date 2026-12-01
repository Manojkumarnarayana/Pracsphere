/** Accountant > Audit File: the year's audit checklist (any order; root Hard Rule 3), with workings and confirmations
 * attached to each item and a print bundle of them. */
import { CheckSquareOutlined, DeleteOutlined, PlusOutlined, PrinterOutlined, UnorderedListOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Drawer, Form, Input, Popconfirm, Progress, Select, Space, Typography } from "antd";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { download } from "../api/client";
import Attachments from "../components/Attachments";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, errorStatus, PageHeader, SectionCard, StatCard, StatGrid, StatusTag, FormJson } from "../components/ui";
import { bapi, useBiz } from "../lib/biz";
import { dmy, money } from "../lib/format";

interface Item {
  id: string; fy: string; area: string; position: number; title: string; detail: string; status: "open" | "query" | "done" | "na"; note: string;
  journal_id: string | null; journal: { id: string; number: string; voucher_type: string; date: string } | null; done_by: string; done_on: string | null; documents: number;
}
const STATUS: Record<Item["status"], { label: string; tone: "slate" | "orange" | "green" | "blue" }> = {
  open: { label: "Open", tone: "slate" }, query: { label: "Query", tone: "orange" }, done: { label: "Done", tone: "green" }, na: { label: "Not applicable", tone: "blue" },
};

export default function AuditFile() {
  const { bid, fy, range } = useBiz();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const [editing, setEditing] = useState<Item | null | undefined>(undefined);
  const key = ["audit-file", bid, fy];
  const list = useQuery({ queryKey: key, enabled: !!bid, queryFn: () => bapi<{ items: Item[]; total: number; done: number; queries: number }>(bid, `/audit-file?fy=${fy}`) });
  const journals = useQuery({ queryKey: ["journals", bid, "audit", fy], enabled: !!bid && editing !== undefined,
                              queryFn: () => bapi<{ items: { id: string; number: string; journal_date: string; voucher_type: string; total: string; notes: string }[] }>(bid, `/journals?from=${range.from}&to=${range.to}`) });
  useEffect(() => { if (editing !== undefined) { form.resetFields(); form.setFieldsValue(editing ?? { status: "open" }); } }, [editing]); // eslint-disable-line react-hooks/exhaustive-deps
  const refresh = () => void qc.invalidateQueries({ queryKey: key });
  const standard = useMutation({ mutationFn: () => bapi<{ added: number }>(bid, `/audit-file/standard?fy=${fy}`, { method: "POST" }),
                                 onSuccess: (r) => { message.success(`${r.added} items added`); refresh(); }, onError: (e: Error) => message.error(e.message) });
  const save = useMutation({
    mutationFn: (v: Partial<Item>) => bapi<Item>(bid, editing?.id ? `/audit-file/${editing.id}` : "/audit-file",
                                                 { method: editing?.id ? "PUT" : "POST", body: { ...editing, ...v, fy, journal_id: v.journal_id ?? null } }),
    onSuccess: (i) => { message.success("Saved"); refresh(); setEditing(i); }, onError: (e: Error) => message.error(e.message),
  });
  const setStatus = useMutation({ mutationFn: ({ i, status }: { i: Item; status: Item["status"] }) => bapi<Item>(bid, `/audit-file/${i.id}`, { method: "PUT", body: { ...i, status } }),
                                  onSuccess: refresh, onError: (e: Error) => message.error(e.message) });
  const del = useMutation({ mutationFn: (id: string) => bapi(bid, `/audit-file/${id}`, { method: "DELETE" }),
                            onSuccess: () => { refresh(); setEditing(undefined); }, onError: (e: Error) => message.error(e.message) });
  const print = useMutation({ mutationFn: () => download(`/b/${bid}/audit-file/bundle?fy=${fy}`, undefined, `Audit_File_Workings_${fy}.pdf`),
                              onError: (e: Error) => message.error(e.message) });
  const d = list.data;
  return (
    <PageContainer>
      <PageHeader title="Audit File" subtitle={`What the auditor needs for F.Y. ${fy}. Work on any item in any order; attach the working or confirmation to it.`}
                  actions={<Space>
                    <Button icon={<UnorderedListOutlined />} loading={standard.isPending} onClick={() => standard.mutate()}>Load standard list</Button>
                    <Button icon={<PrinterOutlined />} loading={print.isPending} onClick={() => print.mutate()}>Print workings</Button>
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => setEditing(null)}>Add item</Button></Space>} />
      <StatGrid>
        <StatCard label="Done" value={d ? `${d.done} / ${d.total}` : "-"} tone="green" />
        <StatCard label="Queries open" value={d?.queries ?? "-"} tone={d?.queries ? "orange" : "slate"} />
        <StatCard label="Progress" value={<Progress percent={d?.total ? Math.round((d.done / d.total) * 100) : 0} size="small" />} tone="blue" />
      </StatGrid>
      <SectionCard flush>
        {list.isError ? <ErrorState resource="audit file" status={errorStatus(list.error)} onRetry={() => void list.refetch()} /> : (
          <DataTable size="small" rowKey="id" loading={list.isLoading} dataSource={d?.items ?? []} pagination={false}
                     locale={{ emptyText: <EmptyState compact title="Nothing in this year's audit file yet" description="Load the standard list or add your own items." /> }}
                     columns={[
                       { title: "Area", dataIndex: "area", width: 110 },
                       { title: "Item", dataIndex: "title", render: (v, r) => <Button type="link" size="small" style={{ whiteSpace: "normal", textAlign: "left", height: "auto" }} onClick={() => setEditing(r)}>{v}</Button> },
                       { title: "Note", dataIndex: "note", ellipsis: true, width: 240 },
                       { title: "Entry", key: "j", width: 100, render: (_, r) => r.journal ? <Link to={`/accountant/journals/${r.journal.id}`}>{r.journal.number}</Link> : "" },
                       { title: "Docs", dataIndex: "documents", width: 60, align: "right" },
                       { title: "Status", dataIndex: "status", width: 150, render: (v: Item["status"], r) => (
                         <Select size="small" value={v} style={{ width: 140 }} aria-label={`Status of ${r.title}`} onChange={(s) => setStatus.mutate({ i: r, status: s })}
                                 options={Object.entries(STATUS).map(([k, x]) => ({ value: k, label: <StatusTag tone={x.tone}>{x.label}</StatusTag> }))} />) },
                       { title: "Done by", key: "db", width: 160, render: (_, r) => r.done_on ? `${r.done_by}, ${dmy(r.done_on)}` : "" },
                     ]} />
        )}
      </SectionCard>
      <Drawer open={editing !== undefined} onClose={() => setEditing(undefined)} size={760} title={editing ? editing.title : "Add audit file item"}
              footer={<Space style={{ justifyContent: "space-between", width: "100%" }}>
                <Space><Button type="primary" icon={<CheckSquareOutlined />} loading={save.isPending} onClick={() => form.submit()}>Save</Button><Button onClick={() => setEditing(undefined)}>Close</Button></Space>
                {editing?.id && <Popconfirm title="Delete this item and its documents?" onConfirm={() => del.mutate(editing.id)}><Button danger icon={<DeleteOutlined />}>Delete</Button></Popconfirm>}</Space>}>
        <Form form={form} layout="vertical" size="small" onFinish={(v) => save.mutate(v)}>
          <FormJson form={form} kind="bills-audit-file" />
          <Form.Item name="area" label="Area" rules={[{ required: true }]}><Input maxLength={60} placeholder="Bank, Revenue, Payroll, Taxes ..." /></Form.Item>
          <Form.Item name="title" label="Item" rules={[{ required: true }]}><Input maxLength={250} /></Form.Item>
          <Form.Item name="detail" label="What is needed"><Input.TextArea autoSize={{ minRows: 2, maxRows: 5 }} /></Form.Item>
          <Form.Item name="status" label="Status"><Select options={Object.entries(STATUS).map(([k, x]) => ({ value: k, label: x.label }))} /></Form.Item>
          <Form.Item name="note" label="Note / conclusion"><Input.TextArea autoSize={{ minRows: 2, maxRows: 8 }} /></Form.Item>
          <Form.Item name="journal_id" label="Entry it supports">
            <Select allowClear showSearch optionFilterProp="label"
                    options={(journals.data?.items ?? []).map((j) => ({ value: j.id, label: `${dmy(j.journal_date)} ${j.voucher_type} ${j.number}  ₹${money(j.total)}  ${j.notes.slice(0, 50)}` }))} />
          </Form.Item>
        </Form>
        {editing?.id ? <Attachments entityType="audit_item" entityId={editing.id} defaultKind="working" title="Workings and confirmations" onChange={refresh} />
          : <Typography.Text type="secondary">Save the item to attach workings to it.</Typography.Text>}
      </Drawer>
    </PageContainer>
  );
}

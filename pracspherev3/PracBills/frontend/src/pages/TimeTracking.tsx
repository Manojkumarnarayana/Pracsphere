/** Time tracking (as in Zoho Books): projects, the timesheet with Log Time, and billing logged time to a sale invoice. */
import { ClockCircleOutlined, DeleteOutlined, EditOutlined, FileDoneOutlined, PlusOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Checkbox, Col, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Radio, Row, Segmented, Select, Space, Typography } from "antd";
import dayjs from "dayjs";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { PartySelect, type Range } from "../components/bills";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, errorStatus, KeyValueGrid, LoadingState, PageHeader, SectionCard, StatCard, StatGrid, StatusTag, FormJson } from "../components/ui";
import { bapi, qs, useBiz } from "../lib/biz";
import { dmy, money, todayIso } from "../lib/format";
import { exportName, formatRange } from "../lib/period";
import { importTo, byName } from "../billsJson";

interface Task { id: string; name: string; description: string; billable: boolean; rate: string }
interface PUser { name: string; email: string; rate: string; cost_rate: string }
export interface Project {
  id: string; name: string; code: string; customer_id: string; customer: string; billing_method: string; billing_method_label: string;
  rate: string; description: string; cost_budget: string | null; revenue_budget: string | null; budget_hours: string | null;
  users: PUser[]; tasks: Task[]; sac: string; tax_rate: string; status: string; logged: string; billable: string; billed: string;
  unbilled: string; unbilled_amount: string; invoiced_amount: string; cost: string; fixed_remaining: string | null;
  entries?: Entry[]; invoices?: { id: string; number: string; date: string; taxable: string; total: string; status: string }[];
}
interface Entry {
  id: string; project_id: string; project: string; customer: string; task_id: string | null; task: string; user_name: string;
  entry_date: string; minutes: number; time: string; start_time: string; end_time: string; billable: boolean; notes: string;
  status: "unbilled" | "invoiced" | "non_billable"; rate: string; amount: string; cost: string; invoice_id: string | null; invoice_number: string | null;
}

const METHODS = [{ value: "fixed", label: "Fixed cost for project" }, { value: "project_hours", label: "Based on project hours" },
                 { value: "task_hours", label: "Based on task hours" }, { value: "staff_hours", label: "Based on staff hours" }];

function EntryStatus({ s, inv }: { s: Entry["status"]; inv?: string | null }) {
  if (s === "invoiced") return <StatusTag tone="green">Invoiced{inv ? ` · ${inv}` : ""}</StatusTag>;
  if (s === "non_billable") return <StatusTag tone="slate" outline>Non-billable</StatusTag>;
  return <StatusTag tone="orange">Unbilled</StatusTag>;
}

export function useProjects(status?: string) {
  const { bid } = useBiz();
  return useQuery({ queryKey: ["projects", bid, status ?? "all"], enabled: !!bid, queryFn: () => bapi<Project[]>(bid, `/projects${qs({ status })}`) });
}

// ---------------------------------------------------------------- project list and editor
export default function Projects() {
  const bidJ = useBiz().bid;
  const qcJ = useQueryClient();
  const nav = useNavigate();
  const [status, setStatus] = useState<string>("active");
  const q = useProjects(status === "all" ? undefined : status);
  const [editing, setEditing] = useState<Project | null | undefined>(undefined);
  return (
    <PageContainer>
      <PageHeader title="Projects" subtitle="Work for a customer, billed at a fixed price or by the hours logged against it."
                  actions={<Button type="primary" icon={<PlusOutlined />} onClick={() => setEditing(null)}>New project</Button>} />
      <SectionCard flush>
        <div className="pb-toolbar"><Segmented size="small" value={status} onChange={(v) => setStatus(String(v))}
                                               options={[{ value: "active", label: "Active" }, { value: "inactive", label: "Inactive" }, { value: "all", label: "All" }]} /></div>
        {q.isError ? <ErrorState resource="projects" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
          <DataTable size="small" rowKey="id" loading={q.isLoading} dataSource={q.data ?? []} pagination={{ pageSize: 50, hideOnSinglePage: true, showSizeChanger: false }}
                 locale={{ emptyText: <EmptyState compact title="No projects yet" /> }} onRow={(r) => ({ onDoubleClick: () => nav(`/time/projects/${r.id}`) })}
                 columns={[
                   { title: "Project name", dataIndex: "name", render: (v, r) => <Link to={`/time/projects/${r.id}`}>{v}</Link> },
                   { title: "Customer", dataIndex: "customer" },
                   { title: "Billing method", dataIndex: "billing_method_label", width: 190 },
                   { title: "Logged", dataIndex: "logged", width: 90, align: "right" },
                   { title: "Unbilled", dataIndex: "unbilled", width: 90, align: "right" },
                   { title: "Unbilled amount", dataIndex: "unbilled_amount", align: "right", width: 140, render: (v) => money(v, true) },
                   { title: "Invoiced", dataIndex: "invoiced_amount", align: "right", width: 130, render: (v) => money(v, true) },
                   { title: "", key: "e", width: 50, render: (_, r) => <Button size="small" icon={<EditOutlined />} aria-label={`Edit ${r.name}`} onClick={() => setEditing(r)} /> },
                 ]}
            jsonKind="projects" jsonImport={{ onImport: (rows) => importTo(bidJ, rows, "projects", "/projects", { key: byName, have: (q.data ?? []).map((x) => x.name) }).finally(() => void qcJ.invalidateQueries()) }} />
        )}
      </SectionCard>
      <ProjectDrawer editing={editing} onClose={() => setEditing(undefined)} onSaved={(p) => nav(`/time/projects/${p.id}`)} />
    </PageContainer>
  );
}

function ProjectDrawer({ editing, onClose, onSaved }: { editing: Project | null | undefined; onClose: () => void; onSaved?: (p: Project) => void }) {
  const { bid, meta } = useBiz();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const method = Form.useWatch("billing_method", form);
  useEffect(() => {
    if (editing === undefined) return;
    form.resetFields();
    form.setFieldsValue(editing ? { ...editing, rate: Number(editing.rate) || null, users: editing.users.map((u) => ({ ...u, rate: Number(u.rate), cost_rate: Number(u.cost_rate) })),
                                    tasks: editing.tasks.map((t) => ({ ...t, rate: Number(t.rate) })) }
      : { billing_method: "project_hours", sac: "998311", tax_rate: "18", status: "active", users: [{ name: "", rate: 0, cost_rate: 0 }], tasks: [{ name: "", billable: true, rate: 0 }] });
  }, [editing]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = useMutation({
    mutationFn: (v: Record<string, unknown>) => bapi<Project>(bid, editing ? `/projects/${editing.id}` : "/projects", { method: editing ? "PUT" : "POST", body: v }),
    onSuccess: (p) => { message.success("Project saved"); void qc.invalidateQueries({ queryKey: ["projects", bid] }); void qc.invalidateQueries({ queryKey: ["project", bid, p.id] }); onClose(); onSaved?.(p); },
    onError: (e: Error) => message.error(e.message),
  });
  return (
    <Drawer forceRender open={editing !== undefined} onClose={onClose} size={760} title={editing ? `Edit ${editing.name}` : "New project"}
            footer={<Space style={{ justifyContent: "space-between", width: "100%" }}><Button onClick={onClose}>Cancel</Button>
              <Button type="primary" loading={save.isPending} onClick={() => form.submit()}>Save</Button></Space>}>
      <Form form={form} layout="vertical" size="small"
            onFinish={(v) => save.mutate({ ...v, rate: v.rate ?? 0, users: (v.users ?? []).filter((u: PUser) => u?.name?.trim()),
                                           tasks: (v.tasks ?? []).filter((t: Task) => t?.name?.trim()) })}>
        <FormJson form={form} kind="project" />
        <Row gutter={12}>
          <Col span={14}><Form.Item name="name" label="Project name" rules={[{ required: true }]}><Input maxLength={200} /></Form.Item></Col>
          <Col span={10}><Form.Item name="code" label="Project code"><Input maxLength={40} /></Form.Item></Col>
          <Col span={14}><Form.Item name="customer_id" label="Customer name" rules={[{ required: true, message: "Choose the customer" }]}><PartySelect kind="customer" onChange={() => undefined} style={{ width: "100%" }} /></Form.Item></Col>
          <Col span={10}><Form.Item name="billing_method" label="Billing method" rules={[{ required: true }]}><Select options={METHODS} /></Form.Item></Col>
          {(method === "fixed" || method === "project_hours") && (
            <Col span={10}><Form.Item name="rate" label={method === "fixed" ? "Total project cost (₹)" : "Rate per hour (₹)"} rules={[{ required: true }]}><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>)}
          <Col span={7}><Form.Item name="sac" label="SAC on invoice"><Input maxLength={10} /></Form.Item></Col>
          <Col span={7}><Form.Item name="tax_rate" label="GST %"><Select options={(meta?.gst_rates ?? ["0", "5", "12", "18", "28"]).map((r) => ({ value: r, label: `${r}%` }))} /></Form.Item></Col>
          <Col span={24}><Form.Item name="description" label="Description"><Input.TextArea rows={2} maxLength={2000} /></Form.Item></Col>
          <Col span={8}><Form.Item name="cost_budget" label="Cost budget (₹)"><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>
          <Col span={8}><Form.Item name="revenue_budget" label="Revenue budget (₹)"><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>
          <Col span={8}><Form.Item name="budget_hours" label="Budget hours"><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>
        </Row>
        <Typography.Title level={5}>Users</Typography.Title>
        <Form.List name="users">
          {(fields, { add, remove }) => (
            <>
              {fields.map((f) => (
                <Row gutter={8} key={f.key}>
                  <Col span={7}><Form.Item name={[f.name, "name"]} label={f.name === 0 ? "Name" : undefined}><Input placeholder="Name" /></Form.Item></Col>
                  <Col span={7}><Form.Item name={[f.name, "email"]} label={f.name === 0 ? "Email" : undefined}><Input placeholder="Email" /></Form.Item></Col>
                  {method === "staff_hours" && <Col span={4}><Form.Item name={[f.name, "rate"]} label={f.name === 0 ? "Rate / hr" : undefined}><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>}
                  <Col span={4}><Form.Item name={[f.name, "cost_rate"]} label={f.name === 0 ? "Cost / hr" : undefined}><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>
                  <Col span={2}><Form.Item label={f.name === 0 ? " " : undefined}><Button type="text" danger icon={<DeleteOutlined />} aria-label="Remove user" onClick={() => remove(f.name)} /></Form.Item></Col>
                </Row>
              ))}
              <Button size="small" icon={<PlusOutlined />} onClick={() => add({ name: "", rate: 0, cost_rate: 0 })} style={{ marginBottom: 16 }}>Add user</Button>
            </>
          )}
        </Form.List>
        <Typography.Title level={5}>Project tasks</Typography.Title>
        <Form.List name="tasks">
          {(fields, { add, remove }) => (
            <>
              {fields.map((f) => (
                <Row gutter={8} key={f.key}>
                  <Form.Item name={[f.name, "id"]} hidden><Input /></Form.Item>
                  <Col span={7}><Form.Item name={[f.name, "name"]} label={f.name === 0 ? "Task name" : undefined}><Input placeholder="Task name" /></Form.Item></Col>
                  <Col span={method === "task_hours" ? 8 : 12}><Form.Item name={[f.name, "description"]} label={f.name === 0 ? "Description" : undefined}><Input placeholder="Description" /></Form.Item></Col>
                  {method === "task_hours" && <Col span={4}><Form.Item name={[f.name, "rate"]} label={f.name === 0 ? "Rate / hr" : undefined}><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>}
                  <Col span={3}><Form.Item name={[f.name, "billable"]} valuePropName="checked" label={f.name === 0 ? "Billable" : undefined}><Checkbox /></Form.Item></Col>
                  <Col span={2}><Form.Item label={f.name === 0 ? " " : undefined}><Button type="text" danger icon={<DeleteOutlined />} aria-label="Remove task" onClick={() => remove(f.name)} /></Form.Item></Col>
                </Row>
              ))}
              <Button size="small" icon={<PlusOutlined />} onClick={() => add({ name: "", billable: true, rate: 0 })}>Add project task</Button>
            </>
          )}
        </Form.List>
        <Form.Item name="status" label="Status" style={{ marginTop: 16 }}><Radio.Group options={[{ value: "active", label: "Active" }, { value: "inactive", label: "Inactive" }]} /></Form.Item>
      </Form>
    </Drawer>
  );
}

// ---------------------------------------------------------------- log time
export function LogTimeDrawer({ open, entry, projectId, onClose }: { open: boolean; entry?: Entry | null; projectId?: string; onClose: () => void }) {
  const { bid } = useBiz();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const projects = useProjects("active");
  const pid = Form.useWatch("project_id", form);
  const mode = Form.useWatch("mode", form);
  const project = projects.data?.find((p) => p.id === pid);
  useEffect(() => {
    if (!open) return;
    form.resetFields();
    form.setFieldsValue(entry ? { ...entry, entry_date: dayjs(entry.entry_date), mode: entry.start_time ? "range" : "duration" }
      : { project_id: projectId, entry_date: dayjs(todayIso()), billable: true, mode: "duration" });
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {  // a project with one person: pick them
    if (!entry && project && project.users.length === 1 && !form.getFieldValue("user_name")) form.setFieldValue("user_name", project.users[0].name);
  }, [project?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = useMutation({
    mutationFn: (v: Record<string, any>) => bapi(bid, entry ? `/time-entries/${entry.id}` : "/time-entries", { method: entry ? "PUT" : "POST", body: { // eslint-disable-line @typescript-eslint/no-explicit-any
      project_id: v.project_id, task_id: v.task_id ?? null, user_name: v.user_name, entry_date: v.entry_date.format("YYYY-MM-DD"),
      time: v.mode === "duration" ? v.time : null, start_time: v.mode === "range" ? v.start_time : "", end_time: v.mode === "range" ? v.end_time : "",
      billable: v.billable, notes: v.notes ?? "" } }),
    onSuccess: () => { message.success("Time logged"); for (const k of ["time-entries", "projects", "project"]) void qc.invalidateQueries({ queryKey: [k, bid] }); onClose(); },
    onError: (e: Error) => message.error(e.message),
  });
  const hhmm = { pattern: /^\d{1,2}:\d{2}$/, message: "HH:MM" };
  return (
    <Drawer forceRender open={open} onClose={onClose} size={480} title={entry ? "Edit time entry" : "Log time"}
            footer={<Space style={{ justifyContent: "space-between", width: "100%" }}><Button onClick={onClose}>Cancel</Button>
              <Button type="primary" loading={save.isPending} onClick={() => form.submit()}>Save</Button></Space>}>
      <Form form={form} layout="vertical" size="small" onFinish={(v) => save.mutate(v)}>
        <FormJson form={form} kind="time-entry" />
        <Form.Item name="entry_date" label="Date" rules={[{ required: true }]}><DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} /></Form.Item>
        <Form.Item name="project_id" label="Project name" rules={[{ required: true }]}>
          <Select showSearch optionFilterProp="label" onChange={() => form.setFieldsValue({ task_id: undefined })}
                  options={(projects.data ?? []).map((p) => ({ value: p.id, label: `${p.name} (${p.customer})` }))} />
        </Form.Item>
        <Form.Item name="task_id" label="Task name" rules={[{ required: project?.billing_method === "task_hours" && !!project?.tasks.length, message: "This project bills by task; choose the task" }]}><Select allowClear options={(project?.tasks ?? []).map((t) => ({ value: t.id, label: t.billable ? t.name : `${t.name} (non-billable)` }))} /></Form.Item>
        <Form.Item name="user_name" label="User" rules={[{ required: true }]}>
          {project && project.users.length ? <Select options={project.users.map((u) => ({ value: u.name, label: u.name }))} /> : <Input />}
        </Form.Item>
        <Form.Item name="mode"><Radio.Group optionType="button" size="small" options={[{ value: "duration", label: "Time spent" }, { value: "range", label: "Start and end time" }]} /></Form.Item>
        {mode === "range" ? (
          <Row gutter={12}>
            <Col span={12}><Form.Item name="start_time" label="Start" rules={[{ required: true }, hhmm]}><Input placeholder="09:30" /></Form.Item></Col>
            <Col span={12}><Form.Item name="end_time" label="End" rules={[{ required: true }, hhmm]}><Input placeholder="11:00" /></Form.Item></Col>
          </Row>
        ) : (
          <Form.Item name="time" label="Time spent" rules={[{ required: true }]} extra="HH:MM, or hours like 1.5"><Input placeholder="1:30" prefix={<ClockCircleOutlined />} /></Form.Item>
        )}
        <Form.Item name="billable" valuePropName="checked"><Checkbox>Billable</Checkbox></Form.Item>
        <Form.Item name="notes" label="Notes"><Input.TextArea rows={3} /></Form.Item>
      </Form>
    </Drawer>
  );
}

// ---------------------------------------------------------------- timesheet
export function Timesheet() {
  const { bid, periodRange } = useBiz();
  const qc = useQueryClient();
  const range: Range = { from: periodRange.from, to: periodRange.to };  // the app-wide period (context bar)
  const [project, setProject] = useState<string | undefined>();
  const [status, setStatus] = useState<string | undefined>();
  const [logging, setLogging] = useState<Entry | null | undefined>(undefined);
  const projects = useProjects();
  const q = useQuery({ queryKey: ["time-entries", bid, range, project, status],
                       queryFn: () => bapi<{ items: Entry[]; total: number; totals: { time: string; billable: string; amount: string } }>(bid, `/time-entries${qs({ ...range, project_id: project, status })}`) });
  const del = useMutation({ mutationFn: (id: string) => bapi(bid, `/time-entries/${id}`, { method: "DELETE" }),
                            onSuccess: () => void qc.invalidateQueries({ queryKey: ["time-entries", bid] }) });
  return (
    <PageContainer>
      <PageHeader title="Timesheet" subtitle={`Time logged against projects, ready to bill: ${formatRange(range)}.`}
                  actions={<Button type="primary" icon={<ClockCircleOutlined />} onClick={() => setLogging(null)}>Log time</Button>} />
      <StatGrid>
        <StatCard label="Logged" value={q.data?.totals.time ?? "-"} tone="blue" />
        <StatCard label="Billable" value={q.data?.totals.billable ?? "-"} tone="green" />
        <StatCard label="Billable amount" value={`₹ ${money(q.data?.totals.amount ?? 0)}`} tone="orange" />
      </StatGrid>
      <SectionCard flush>
        <div className="pb-toolbar"><Space wrap>
          <Select size="small" allowClear placeholder="All projects" aria-label="Project" style={{ width: 220 }} value={project} onChange={setProject}
                  options={(projects.data ?? []).map((p) => ({ value: p.id, label: p.name }))} />
          <Select size="small" allowClear placeholder="Any status" aria-label="Billing status" style={{ width: 150 }} value={status} onChange={setStatus}
                  options={[{ value: "unbilled", label: "Unbilled" }, { value: "invoiced", label: "Invoiced" }, { value: "non_billable", label: "Non-billable" }]} />
        </Space></div>
        {q.isError ? <ErrorState resource="timesheet" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
          <EntryTable rows={q.data?.items ?? []} loading={q.isLoading} onEdit={setLogging} onDelete={(id) => del.mutate(id)} showProject
                      exportName={exportName("Timesheet", range)} />
        )}
      </SectionCard>
      <LogTimeDrawer open={logging !== undefined} entry={logging} onClose={() => setLogging(undefined)} />
    </PageContainer>
  );
}

function EntryTable({ rows, loading, onEdit, onDelete, showProject, exportName: fileName }: { rows: Entry[]; loading?: boolean; onEdit: (e: Entry) => void; onDelete: (id: string) => void; showProject?: boolean; exportName?: string }) {
  const bidJ = useBiz().bid;
  const qcJ = useQueryClient();
  return (
    <DataTable size="small" rowKey="id" loading={loading} dataSource={rows} pagination={{ pageSize: 50, hideOnSinglePage: true, showSizeChanger: false }}
           exportName={fileName}
           locale={{ emptyText: <EmptyState compact title="No time logged" /> }}
           columns={[
             { title: "Date", dataIndex: "entry_date", render: dmy, width: 96 },
             ...(showProject ? [{ title: "Project", dataIndex: "project", render: (v: string, r: Entry) => <Link to={`/time/projects/${r.project_id}`}>{v}</Link> },
                                { title: "Customer", dataIndex: "customer" }] : []),
             { title: "Task", dataIndex: "task" }, { title: "User", dataIndex: "user_name" },
             { title: "Notes", dataIndex: "notes", ellipsis: true },
             { title: "Time", dataIndex: "time", align: "right" as const, width: 70 },
             { title: "Amount", dataIndex: "amount", align: "right" as const, width: 110, render: (v: string) => money(v, true) },
             { title: "Status", dataIndex: "status", width: 160, render: (v: Entry["status"], r: Entry) => r.invoice_id
               ? <Link to={`/docs/sale_invoice/${r.invoice_id}`}><EntryStatus s={v} inv={r.invoice_number} /></Link> : <EntryStatus s={v} /> },
             { title: "", key: "a", width: 80, render: (_: unknown, r: Entry) => r.status === "invoiced" ? null : <Space size={4}>
               <Button size="small" icon={<EditOutlined />} aria-label="Edit time entry" onClick={() => onEdit(r)} />
               <Popconfirm title="Delete this time entry?" onConfirm={() => onDelete(r.id)}><Button size="small" danger icon={<DeleteOutlined />} aria-label="Delete time entry" /></Popconfirm></Space> },
           ]}
      jsonKind="time-entries" jsonImport={{ onImport: (rows) => importTo(bidJ, rows, "time entries", "/time-entries", {  }).finally(() => void qcJ.invalidateQueries()) }} />
  );
}

// ---------------------------------------------------------------- project detail
export function ProjectView() {
  const { id = "" } = useParams();
  const { bid } = useBiz();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [editing, setEditing] = useState<Project | null | undefined>(undefined);
  const [logging, setLogging] = useState<Entry | null | undefined>(undefined);
  const [billing, setBilling] = useState(false);
  const [billForm] = Form.useForm();
  const q = useQuery({ queryKey: ["project", bid, id], queryFn: () => bapi<Project>(bid, `/projects/${id}`) });
  const del = useMutation({ mutationFn: (eid: string) => bapi(bid, `/time-entries/${eid}`, { method: "DELETE" }),
                            onSuccess: () => void qc.invalidateQueries({ queryKey: ["project", bid, id] }) });
  const bill = useMutation({
    mutationFn: (v: Record<string, any>) => bapi<{ invoice: { id: string; number: string } }>(bid, `/projects/${id}/bill`, { method: "POST", body: { // eslint-disable-line @typescript-eslint/no-explicit-any
      invoice_date: v.invoice_date.format("YYYY-MM-DD"), fixed_amount: v.fixed_amount ?? null, group_by: v.group_by ?? null, status: v.status } }),
    onSuccess: (r) => { message.success(`Invoice ${r.invoice.number} created`); setBilling(false); void qc.invalidateQueries({ queryKey: ["project", bid, id] });
                        void qc.invalidateQueries({ queryKey: ["projects", bid] }); nav(`/docs/sale_invoice/${r.invoice.id}`); },
    onError: (e: Error) => message.error(e.message),
  });
  if (q.isLoading) return <LoadingState />;
  if (q.isError || !q.data) return <ErrorState resource="project" status={errorStatus(q.error)} />;
  const p = q.data;
  const fixed = p.billing_method === "fixed";
  return (
    <PageContainer width="detail">
      <PageHeader title={p.name} breadcrumbs={[{ label: "Projects", to: "/time/projects" }, { label: p.name }]}
                  tags={p.status === "active" ? <StatusTag tone="green">Active</StatusTag> : <StatusTag tone="slate" outline>Inactive</StatusTag>}
                  subtitle={`${p.customer} · ${p.billing_method_label}`}
                  actions={<Space><Button icon={<EditOutlined />} onClick={() => setEditing(p)}>Edit</Button>
                    <Button icon={<ClockCircleOutlined />} onClick={() => setLogging(null)}>Log time</Button>
                    <Button type="primary" icon={<FileDoneOutlined />} onClick={() => { billForm.resetFields(); billForm.setFieldsValue({ invoice_date: dayjs(todayIso()), status: "final", fixed_amount: fixed ? Number(p.fixed_remaining) : undefined }); setBilling(true); }}>Create invoice</Button></Space>} />
      <StatGrid>
        <StatCard label="Logged hours" value={p.logged} tone="blue" />
        <StatCard label="Unbilled hours" value={p.unbilled} tone="orange" />
        <StatCard label={fixed ? "Left to bill" : "Unbilled amount"} value={`₹ ${money(fixed ? p.fixed_remaining : p.unbilled_amount)}`} tone="orange" />
        <StatCard label="Invoiced (taxable)" value={`₹ ${money(p.invoiced_amount)}`} tone="green" />
      </StatGrid>
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={16}>
          <SectionCard flush title="Timesheet">
            <EntryTable rows={p.entries ?? []} onEdit={setLogging} onDelete={(eid) => del.mutate(eid)} />
          </SectionCard>
        </Col>
        <Col xs={24} xl={8}>
          <SectionCard title="Project">
            <KeyValueGrid items={[
              { label: "Code", value: p.code || "-" }, { label: "Rate", value: fixed ? `₹ ${money(p.rate)} fixed` : p.billing_method === "project_hours" ? `₹ ${money(p.rate)} / hour` : p.billing_method === "task_hours" ? "Per task" : "Per person" },
              { label: "Cost budget", value: p.cost_budget ? `₹ ${money(p.cost_budget)}` : "-" }, { label: "Revenue budget", value: p.revenue_budget ? `₹ ${money(p.revenue_budget)}` : "-" },
              { label: "Budget hours", value: p.budget_hours ?? "-" }, { label: "Cost of time", value: `₹ ${money(p.cost)}` },
              { label: "Tasks", value: p.tasks.map((t) => t.name).join(", ") || "-" }, { label: "Users", value: p.users.map((u) => u.name).join(", ") || "-" },
            ]} />
          </SectionCard>
          <SectionCard flush title="Invoices">
            <DataTable size="small" rowKey="id" pagination={false} dataSource={p.invoices ?? []} locale={{ emptyText: <EmptyState compact title="Not billed yet" /> }}
                   columns={[{ title: "Invoice", dataIndex: "number", render: (v, r) => <Link to={`/docs/sale_invoice/${r.id}`}>{v}</Link> },
                             { title: "Date", dataIndex: "date", render: dmy }, { title: "Total", dataIndex: "total", align: "right", render: (v) => money(v) }]} />
          </SectionCard>
        </Col>
      </Row>
      <ProjectDrawer editing={editing} onClose={() => setEditing(undefined)} />
      <LogTimeDrawer open={logging !== undefined} entry={logging} projectId={p.id} onClose={() => setLogging(undefined)} />
      <Modal forceRender open={billing} title={`Create invoice for ${p.name}`} okText="Create invoice" onCancel={() => setBilling(false)}
             onOk={() => billForm.submit()} confirmLoading={bill.isPending}>
        <Form form={billForm} layout="vertical" size="small" onFinish={(v) => bill.mutate(v)}>
          <Typography.Paragraph type="secondary">{fixed ? `Bills part or all of the fixed project cost (₹ ${money(p.fixed_remaining)} left).`
            : `Bills ${p.unbilled} unbilled hours (₹ ${money(p.unbilled_amount)} before GST) to ${p.customer}, at ${p.tax_rate}% GST with SAC ${p.sac}.`}</Typography.Paragraph>
          <Form.Item name="invoice_date" label="Invoice date" rules={[{ required: true }]}><DatePicker format="DD-MM-YYYY" /></Form.Item>
          {fixed ? <Form.Item name="fixed_amount" label="Amount to bill (₹, before GST)" rules={[{ required: true }]}><InputNumber min={1} style={{ width: "100%" }} /></Form.Item>
            : <Form.Item name="group_by" label="One invoice line per"><Select allowClear placeholder="As the billing method" options={[{ value: "project", label: "Project" }, { value: "task", label: "Task" }, { value: "staff", label: "Person" }, { value: "entry", label: "Timesheet entry (each one)" }]} /></Form.Item>}
          <Form.Item name="status" label="Save as"><Radio.Group options={[{ value: "final", label: "Final invoice" }, { value: "draft", label: "Draft" }]} /></Form.Item>
        </Form>
      </Modal>
    </PageContainer>
  );
}

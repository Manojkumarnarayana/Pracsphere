import { FileTextOutlined, PlusOutlined } from "@ant-design/icons";
import type { Tone } from "../app/theme";
import ToneTag from "../components/ui/StatusTag";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Checkbox, Collapse, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal, Select, Space, Table, Tabs, Tag, Typography } from "antd";
import dayjs from "dayjs";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { DueBadge, ErrorBox, fmtDate, label, opts, Page, PageHead, Party, PartyLink, PartyPicker, qs, StatusTag, useAct, useCan, useMeta } from "../components/common";
import SectionCard from "../components/ui/SectionCard";

const day = (d?: dayjs.Dayjs | null) => (d ? d.format("YYYY-MM-DD") : null);
const APPT_TYPES = ["first", "agm", "casual_vacancy", "reappointment"];
const ROTATION_COLOR: Record<string, Tone> = { ok: "green", warning: "red", unknown: "slate", not_applicable: "slate" };

export default function Appointments() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "appointments";
  return (
    <div>
      <PageHead title="Auditor appointments" sub="Section 139/140 appointments, ADT-1 deadlines, rotation, auditors and audit programs" />
      <Tabs activeKey={tab} onChange={(k) => setSp({ tab: k })} items={[
        { key: "appointments", label: "Appointments", children: <AppointmentList /> },
        { key: "auditors", label: "Auditors", children: <Auditors /> },
        { key: "programs", label: "Audit programs", children: <Programs /> },
      ]} />
    </div>
  );
}

function AppointmentList() {
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const q = useQuery({ queryKey: ["appointments", sp.toString()], queryFn: () => api<Page<any>>(`/appointments?${qs({ status: f.status, expiring_days: f.expiring_days, limit: 100 })}`) });
  const canWrite = useCan("member");
  const [adding, setAdding] = useState(false);
  const openId = f.open;
  return (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="Status" style={{ width: 160 }} value={f.status} onChange={(v) => setSp(qs({ ...f, status: v }))}
          options={opts(["proposed", "effective", "completed", "resigned", "removed"])} />
        {f.expiring_days && <Tag closable onClose={() => setSp(qs({ ...f, expiring_days: undefined }))} color="blue">Ending within {f.expiring_days} days</Tag>}
        {canWrite && <Button type="primary" icon={<PlusOutlined />} onClick={() => setAdding(true)}>New appointment</Button>}
      </Space>
      <ErrorBox error={q.error} />
      <Table<any> rowKey="id" size="middle" loading={q.isLoading} dataSource={q.data?.items} scroll={{ x: 900 }}
        onRow={(r) => ({ onClick: () => setSp(qs({ ...f, open: r.id })), className: "clickable-row" })}
        columns={[
          { title: "Auditee", render: (_, r) => <PartyLink p={r.auditee} /> },
          { title: "Auditor", render: (_, r) => r.auditor.display_name },
          { title: "Type", dataIndex: "appointment_type", width: 130, render: label },
          { title: "Term", width: 110, render: (_, r) => `${r.fy_from || "?"} → ${r.fy_to || "?"}` },
          { title: "Status", dataIndex: "status", width: 110, render: (s) => <StatusTag s={s} /> },
          { title: "Next deadline", width: 210, render: (_, r) => {
            const d = r.deadlines.find((x: any) => !x.done);
            return d ? <Space orientation="vertical" size={0}><span>{d.label}</span><DueBadge level={d.level} date={d.due} /></Space> : <ToneTag tone="green">All done</ToneTag>;
          } },
          { title: "Rotation", width: 120, render: (_, r) => <ToneTag tone={ROTATION_COLOR[r.rotation.result] ?? "slate"}>{label(r.rotation.result)}</ToneTag> },
        ]} />
      {openId && <AppointmentDrawer id={openId} onClose={() => setSp(qs({ ...f, open: undefined }))} />}
      <NewAppointment open={adding} onClose={() => setAdding(false)} />
    </>
  );
}

function NewAppointment({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form] = Form.useForm();
  const [party, setParty] = useState<Party | null>(null);
  const auditors = useQuery({ queryKey: ["auditors"], queryFn: () => api<{ items: any[] }>("/auditors?active=true") });
  const type = Form.useWatch("appointment_type", form);
  const create = useAct((b) => api("/appointments", { method: "POST", body: b }), [["appointments"]], "Appointment recorded");
  return (
    <Modal title="New appointment" open={open} width={640} onCancel={onClose} confirmLoading={create.isPending} destroyOnHidden onOk={async () => {
      const v = await form.validateFields();
      const dates = Object.fromEntries(["incorporation_date", "vacancy_date", "board_meeting_date", "general_meeting_date", "consent_received_on",
        "eligibility_received_on"].map((k) => [k, day(v[k])]));
      await create.mutateAsync({ ...v, ...dates, auditee_party_id: party?.party_id });
      form.resetFields();
      onClose();
    }}>
      <Form form={form} layout="vertical" initialValues={{ appointment_type: "agm", appointing_authority: "members", consecutive_years: 1, term_no: 1 }}>
        <Form.Item label="Auditee (PracHub party)" required><PartyPicker value={party} onChange={setParty} /></Form.Item>
        <Form.Item name="auditor_id" label="Auditor" rules={[{ required: true }]}>
          <Select options={(auditors.data?.items || []).map((a) => ({ value: a.id, label: `${a.display_name}${a.frn ? ` (FRN ${a.frn})` : ""}` }))} /></Form.Item>
        <Space wrap>
          <Form.Item name="appointment_type" label="Type"><Select style={{ width: 170 }} options={opts(APPT_TYPES)} /></Form.Item>
          <Form.Item name="appointing_authority" label="Appointed by"><Select style={{ width: 150 }} options={opts(["members", "board", "cag"])} /></Form.Item>
          <Form.Item name="consecutive_years" label="Consecutive years"><InputNumber min={1} max={30} /></Form.Item>
        </Space>
        <Space wrap>
          {type === "first" && <Form.Item name="incorporation_date" label="Incorporation date" tooltip="Taken from PracHub when left blank"><DatePicker /></Form.Item>}
          {type === "casual_vacancy" && <Form.Item name="vacancy_date" label="Vacancy date"><DatePicker /></Form.Item>}
          <Form.Item name="board_meeting_date" label="Board meeting"><DatePicker /></Form.Item>
          <Form.Item name="general_meeting_date" label="General meeting"><DatePicker /></Form.Item>
        </Space>
        <Space wrap>
          <Form.Item name="fy_from" label="Term from FY"><Input placeholder="2026-27" style={{ width: 110 }} /></Form.Item>
          <Form.Item name="fy_to" label="Term to FY"><Input placeholder="2030-31" style={{ width: 110 }} /></Form.Item>
          <Form.Item name="consent_received_on" label="Consent (s.139) received"><DatePicker /></Form.Item>
          <Form.Item name="eligibility_received_on" label="Eligibility certificate"><DatePicker /></Form.Item>
        </Space>
      </Form>
    </Modal>
  );
}

function AppointmentDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const q = useQuery({ queryKey: ["appointment", id], queryFn: () => api<any>(`/appointments/${id}`) });
  const inv = [["appointment", id], ["appointments"]];
  const patch = useAct((b) => api(`/appointments/${id}`, { method: "PATCH", body: b }), inv, "Saved");
  const link = useAct((b) => api(`/appointments/${id}/link-filing`, { method: "POST", body: b }), inv, "Filing linked");
  const draft = useAct(() => api<any>(`/appointments/${id}/board-resolution`, { method: "POST" }), inv);
  const [filing, setFiling] = useState({ pracroc_filing_id: "", filing_srn: "", filing_status: "filed" });
  const canWrite = useCan("member");
  const a = q.data;
  return (
    <Drawer open size={680} onClose={onClose} title={a ? `${a.auditor.display_name} · ${a.auditee.name}` : "Appointment"}
      extra={a && canWrite && a.status === "proposed" && <Button type="primary" onClick={() => patch.mutate({ status: "effective" })}>Mark effective</Button>}>
      <ErrorBox error={q.error} />
      {a && (
        <Space orientation="vertical" style={{ width: "100%" }} size={16}>
          {a.rotation.result === "warning" && <Alert type="error" showIcon title="Rotation limit" description={a.rotation.message} />}
          {a.rotation.result === "unknown" && <Alert type="warning" showIcon title="Rotation cannot be checked" description={a.rotation.message} />}
          <Descriptions size="small" column={2} items={[
            { label: "Status", children: <StatusTag s={a.status} /> }, { label: "Type", children: label(a.appointment_type) },
            { label: "Appointed by", children: label(a.appointing_authority) }, { label: "Term", children: `${a.fy_from || "?"} → ${a.fy_to || "?"}` },
            { label: "Consecutive years", children: a.consecutive_years }, { label: "Incorporation", children: fmtDate(a.incorporation_date) },
            { label: "Board meeting", children: fmtDate(a.board_meeting_date) }, { label: "General meeting", children: fmtDate(a.general_meeting_date) },
            { label: "Consent", children: a.consent_received_on ? fmtDate(a.consent_received_on) : <ToneTag tone="orange">Missing</ToneTag> },
            { label: "Eligibility", children: a.eligibility_received_on ? fmtDate(a.eligibility_received_on) : <ToneTag tone="orange">Missing</ToneTag> },
            { label: `${a.filing_form} filing`, children: <Space><StatusTag s={a.filing_status || "pending"} />{a.filing_srn && <span className="mono">{a.filing_srn}</span>}</Space> },
          ]} />
          <SectionCard title="Deadlines">
            <Table<any> rowKey="kind" size="small" pagination={false} dataSource={a.deadlines} columns={[
              { title: "Step", dataIndex: "label" },
              { title: "Due", width: 220, render: (_, d) => <DueBadge level={d.level} date={d.due} /> }]} />
          </SectionCard>
          {canWrite && (
            <SectionCard title="Documents and filing">
              <Space orientation="vertical" style={{ width: "100%" }}>
                {!a.consent_received_on && <Button size="small" onClick={() => patch.mutate({ consent_received_on: dayjs().format("YYYY-MM-DD") })}>Consent received today</Button>}
                {!a.eligibility_received_on && <Button size="small" onClick={() => patch.mutate({ eligibility_received_on: dayjs().format("YYYY-MM-DD") })}>Eligibility certificate received today</Button>}
                <Space.Compact style={{ width: "100%" }}>
                  <Input placeholder="PracROC filing id" value={filing.pracroc_filing_id} onChange={(x) => setFiling({ ...filing, pracroc_filing_id: x.target.value })} />
                  <Input placeholder="SRN" value={filing.filing_srn} onChange={(x) => setFiling({ ...filing, filing_srn: x.target.value })} />
                  <Select value={filing.filing_status} style={{ width: 150 }} onChange={(v) => setFiling({ ...filing, filing_status: v })} options={opts(["pending", "filed", "not_required"])} />
                  <Button disabled={!filing.pracroc_filing_id} onClick={() => link.mutate(filing)}>Link</Button>
                </Space.Compact>
                <Space>
                  <Button icon={<FileTextOutlined />} loading={draft.isPending} onClick={async () => {
                    const r = await draft.mutateAsync({});
                    if (r?.open_url) window.open(r.open_url, "_blank", "noopener");
                  }}>Board resolution in PracDraftDesk</Button>
                  {a.draft_url && <a href={a.draft_url} target="_blank" rel="noreferrer">Open draft</a>}
                </Space>
              </Space>
            </SectionCard>
          )}
        </Space>
      )}
    </Drawer>
  );
}

function Auditors() {
  const q = useQuery({ queryKey: ["auditors"], queryFn: () => api<{ items: any[] }>("/auditors") });
  const isAdmin = useCan("admin");
  const [edit, setEdit] = useState<any | null>(null);
  const [form] = Form.useForm();
  const save = useAct((b) => (b.id ? api(`/auditors/${b.id}`, { method: "PATCH", body: b }) : api("/auditors", { method: "POST", body: b })), [["auditors"]], "Saved");
  return (
    <SectionCard extra={isAdmin && <Button icon={<PlusOutlined />} onClick={() => { form.resetFields(); setEdit({ kind: "firm", active: true }); }}>New auditor</Button>}>
      <Table<any> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        onRow={(r) => ({ onClick: () => { if (isAdmin) { form.setFieldsValue(r); setEdit(r); } }, className: isAdmin ? "clickable-row" : "" })}
        columns={[
          { title: "Name", dataIndex: "display_name", render: (v, r) => <Space>{v}{r.own_firm && <ToneTag tone="blue">our firm</ToneTag>}{!r.active && <ToneTag tone="slate">inactive</ToneTag>}</Space> },
          { title: "Kind", dataIndex: "kind", width: 100, render: label },
          { title: "FRN", dataIndex: "frn", width: 110, className: "mono" },
          { title: "Membership no.", dataIndex: "membership_no", width: 130, className: "mono" },
          { title: "Peer review", dataIndex: "peer_review_cert_no", width: 140 },
        ]} />
      <Modal title={edit?.id ? "Edit auditor" : "New auditor"} open={!!edit} onCancel={() => setEdit(null)} onOk={async () => {
        await save.mutateAsync({ ...edit, ...(await form.validateFields()) });
        setEdit(null);
      }}>
        <Form form={form} layout="vertical" initialValues={{ kind: "firm", active: true }}>
          <Form.Item name="kind" label="Kind"><Select options={opts(["firm", "individual"])} /></Form.Item>
          <Form.Item name="display_name" label="Name" rules={[{ required: true, min: 2 }]}><Input /></Form.Item>
          <Space wrap>
            <Form.Item name="frn" label="FRN"><Input style={{ width: 120 }} /></Form.Item>
            <Form.Item name="membership_no" label="Membership no."><Input style={{ width: 120 }} /></Form.Item>
            <Form.Item name="peer_review_cert_no" label="Peer review cert."><Input style={{ width: 150 }} /></Form.Item>
          </Space>
          <Space><Form.Item name="own_firm" valuePropName="checked"><Checkbox>Our firm</Checkbox></Form.Item>
            <Form.Item name="active" valuePropName="checked"><Checkbox>Active</Checkbox></Form.Item></Space>
        </Form>
      </Modal>
    </SectionCard>
  );
}

function Programs() {
  const meta = useMeta();
  const q = useQuery({ queryKey: ["programs"], queryFn: () => api<{ items: any[] }>("/programs") });
  const isAdmin = useCan("admin");
  const [open, setOpen] = useState<string | null>(null);
  const detail = useQuery({ queryKey: ["program", open], enabled: !!open, queryFn: () => api<any>(`/programs/${open}`) });
  const inv = [["programs"], ["program", open]];
  const patch = useAct((b) => api(`/programs/${open}`, { method: "PATCH", body: b }), inv, "Saved");
  const newVersion = useAct(() => api<any>(`/programs/${open}/new-version`, { method: "POST" }), inv, "New draft version");
  const p = detail.data;
  return (
    <SectionCard>
      <Typography.Paragraph type="secondary">An engagement copies the active version of its audit type's program when it is created; later edits never
        change engagements already running. Edit a new version, then activate it.</Typography.Paragraph>
      <Table<any> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        onRow={(r) => ({ onClick: () => setOpen(r.id), className: "clickable-row" })}
        columns={[
          { title: "Program", dataIndex: "name" }, { title: "Audit type", dataIndex: "audit_type", render: label, width: 140 },
          { title: "Version", dataIndex: "version", width: 80 }, { title: "Status", dataIndex: "status", width: 100, render: (s) => <StatusTag s={s === "retired" ? "archived" : s === "active" ? "active" : "draft"} /> },
          { title: "Procedures", dataIndex: "procedure_count", width: 110 },
          { title: "Source", width: 110, render: (_, r) => (r.builtin_key ? <ToneTag tone="slate">Built-in</ToneTag> : "Firm") },
        ]} />
      <Drawer open={!!open} size={760} onClose={() => setOpen(null)} title={p ? `${p.name} v${p.version}` : ""} extra={p && isAdmin && (
        <Space>
          {p.status === "draft" && <Button type="primary" onClick={() => patch.mutate({ status: "active" })}>Activate</Button>}
          <Button onClick={async () => { const n = await newVersion.mutateAsync({}); setOpen(n.id); }}>New version</Button>
        </Space>)}>
        {p && <>
          <Descriptions size="small" items={[{ label: "Audit type", children: label(p.audit_type) }, { label: "Status", children: label(p.status) },
            { label: "Types", children: (meta.data?.audit_types || []).includes(p.audit_type) ? "Standard" : "Custom" }]} />
          {p.standards_note && <Alert type="warning" showIcon style={{ marginBottom: 12 }} title="Unverified content" description={p.standards_note} />}
          <Collapse items={p.areas.map((a: any) => ({ key: a.code, label: `${a.code} · ${a.name} (${a.procedures.length})`, children: (
            <Table<any> rowKey="code" size="small" pagination={false} dataSource={a.procedures} columns={[
              { title: "Code", dataIndex: "code", width: 70 }, { title: "Objective", dataIndex: "objective" },
              { title: "SA", dataIndex: "sa_reference", width: 110 }, { title: "Assertion", dataIndex: "assertion", width: 120 },
              { title: "Evidence needed", dataIndex: "required_evidence", width: 180, render: (v: string[]) => (v || []).join("; ") || "—" },
              { title: "Reports into", dataIndex: "reporting_items", width: 150, render: (v: string[]) => <Space size={2} wrap>{(v || []).map((x) => <ToneTag key={x} tone="blue">{x}</ToneTag>)}</Space> },
              { title: "Sampling", dataIndex: "sampling_required", width: 80, render: (v: boolean) => (v ? "Yes" : "") }]} />) }))} />
        </>}
      </Drawer>
    </SectionCard>
  );
}

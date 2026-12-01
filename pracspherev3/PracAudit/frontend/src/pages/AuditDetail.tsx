import { toneColors } from "../app/theme";
import RecordHeader from "../components/ui/RecordHeader";
import { BorderOutlined, CheckCircleTwoTone, LockOutlined, PlusOutlined } from "@ant-design/icons";
import ToneTag from "../components/ui/StatusTag";
import { useQuery } from "@tanstack/react-query";
import { Alert, App, Button, Checkbox, DatePicker, Descriptions, Drawer, Empty, Form, Input, Modal, Select, Space, Switch, Table, Tabs, Timeline, Tooltip, Typography } from "antd";
import dayjs from "dayjs";
import { useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { fromHtml, toHtml, UDIN_RE } from "../lib/format";
import {
  DueBadge, EmployeePicker, ErrorBox, fmtDate, fmtTime, Html, label, opts, PartyLink, StatusTag, useAct, useCan, useMe, useMeta,
} from "../components/common";
import SectionCard from "../components/ui/SectionCard";
import { Programme, QualityReview, ReportDrafts, Sampling } from "./AuditProgramme";

type Eng = any;
const day = (d?: dayjs.Dayjs | null) => (d ? d.format("YYYY-MM-DD") : null);

export default function AuditDetail() {
  const { id } = useParams();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "overview";
  const q = useQuery({ queryKey: ["engagement", id], queryFn: () => api<Eng>(`/engagements/${id}`) });
  const e = q.data;
  if (q.error) return <ErrorBox error={q.error} />;
  if (!e) return null;
  return (
    <div>
      <RecordHeader
        number={<span className="mono">{e.audit_reference}</span>}
        breadcrumbs={[{ label: "Audits", to: "/audits" }, { label: e.audit_reference }]}
        status={<StatusTag s={e.status} />}
        tags={e.locked ? <ToneTag tone="slate">Locked</ToneTag> : undefined}
        title={<>
          <PartyLink p={e.party} /> · {label(e.audit_type)}{e.tax_audit_form ? ` (Form ${e.tax_audit_form})` : ""} · FY {e.financial_year}
          {e.carried_forward_from_id && <> · <Link to={`/audits/${e.carried_forward_from_id}`}>previous year</Link></>}
        </>}
        actions={<Actions e={e} />} />
      <Tabs activeKey={tab} onChange={(k) => setSp({ tab: k })} items={[
        { key: "overview", label: "Overview", children: <Overview e={e} /> },
        { key: "team", label: "Team & independence", children: <Team e={e} /> },
        { key: "program", label: "Programme", children: <Programme e={e} /> },
        { key: "sampling", label: "Sampling", children: <Sampling e={e} /> },
        { key: "workpapers", label: `Work papers${e.open_review_notes ? ` (${e.open_review_notes} open note${e.open_review_notes > 1 ? "s" : ""})` : ""}`, children: <WorkPapers e={e} /> },
        { key: "findings", label: `Findings${e.open_findings ? ` (${e.open_findings})` : ""}`, children: <Findings e={e} /> },
        ...(e.caro_applicable !== false && e.audit_type === "statutory" ? [{ key: "caro", label: "CARO", children: <Caro e={e} /> }] : []),
        ...(e.audit_type === "tax_audit" ? [{ key: "3cd", label: "Form 3CD", children: <Form3cd e={e} /> }] : []),
        { key: "quality", label: "Quality review", children: <QualityReview e={e} /> },
        { key: "reports", label: "Report drafts", children: <ReportDrafts e={e} /> },
        { key: "deliverables", label: "Deliverables", children: <Deliverables e={e} /> },
        { key: "history", label: "History", children: <History e={e} /> },
      ]} />
    </div>
  );
}

const keys = (id: string) => [["engagement", id], ["engagements"], ["analytics"]];

function Actions({ e }: { e: Eng }) {
  const nav = useNavigate();
  const isManager = useCan("manager");
  const [signing, setSigning] = useState(false);
  const [modal, setModal] = useState<null | "hold" | "cancel" | "reopen">(null);
  const [reason, setReason] = useState("");
  const move = useAct((b) => api(`/engagements/${e.id}/transition`, { method: "POST", body: b }), keys(e.id), "Status updated");
  const reopen = useAct((b) => api(`/engagements/${e.id}/reopen`, { method: "POST", body: b }), keys(e.id), "Reopened for review");
  const eqcr = useAct(() => api(`/engagements/${e.id}/eqcr-clear`, { method: "POST" }), keys(e.id), "EQCR cleared");
  const carry = useAct(() => api<any>(`/engagements/${e.id}/carry-forward`, { method: "POST" }), keys(e.id), "Next year created");
  if (!isManager) return null;
  // HARD RULE 3 (gap1 P1-05): no "next step" button. The work is the checklist on the Overview tab (any order); the status
  // below is only a recorded marker, and sign-off is open whenever its own evidence is complete.
  const working = ["planning", "fieldwork", "review"].includes(e.status);
  const signStep = e.lifecycle?.steps?.find((x: any) => x.code === "sign_off");
  return (
    <>
      {working && (
        <Select size="middle" style={{ width: 170 }} value={e.status} loading={move.isPending} aria-label="Recorded status"
          onChange={(v) => move.mutate({ to_status: v })}
          options={["planning", "fieldwork", "review"].map((m) => ({ value: m, label: `Status: ${label(m)}` }))} />
      )}
      {working && (
        <Tooltip title={signStep?.locked ? signStep.lock_reason : undefined}>
          <Button type="primary" disabled={!!signStep?.locked} onClick={() => setSigning(true)}>Sign off</Button>
        </Tooltip>
      )}
      {e.eqcr_required && !e.eqcr_cleared_at && working && <Button onClick={() => eqcr.mutate({})}>Clear EQCR</Button>}
      {["signed_off", "issued"].includes(e.status) && <Button onClick={() => setModal("reopen")}>Reopen</Button>}
      {["planning", "fieldwork", "review"].includes(e.status) && <Button onClick={() => setModal("hold")}>Put on hold</Button>}
      {e.status === "on_hold" && <Button onClick={() => move.mutate({ to_status: "fieldwork" })}>Resume</Button>}
      {["planning", "on_hold"].includes(e.status) && <Button danger onClick={() => setModal("cancel")}>Cancel</Button>}
      <Button onClick={async () => { const n = await carry.mutateAsync({}); nav(`/audits/${n.id}`); }}>Carry forward</Button>
      <SignOff e={e} open={signing} onClose={() => setSigning(false)} />
      <Modal open={!!modal} title={modal === "reopen" ? "Reopen a signed-off engagement" : modal === "hold" ? "Put on hold" : "Cancel engagement"}
        okText="Confirm" onCancel={() => setModal(null)} okButtonProps={{ disabled: reason.trim().length < 3 }}
        onOk={async () => {
          if (modal === "reopen") await reopen.mutateAsync({ reason });
          else await move.mutateAsync({ to_status: modal === "hold" ? "on_hold" : "cancelled", reason });
          setModal(null);
          setReason("");
        }}>
        <Typography.Paragraph type="secondary">A reason is required and is kept in the engagement history.</Typography.Paragraph>
        <Input.TextArea autoFocus value={reason} onChange={(x) => setReason(x.target.value)} rows={3} placeholder="Reason" />
      </Modal>
    </>
  );
}

function SignOff({ e, open, onClose }: { e: Eng; open: boolean; onClose: () => void }) {
  const meta = useMeta();
  const [form] = Form.useForm();
  const sign = useAct((b) => api(`/engagements/${e.id}/signoff`, { method: "POST", body: b }), keys(e.id), "Signed off; work papers are locked");
  return (
    <Modal title="Partner sign-off" open={open} onCancel={onClose} okText="Sign off" confirmLoading={sign.isPending}
      onOk={async () => { await sign.mutateAsync(await form.validateFields()); onClose(); }} destroyOnHidden>
      <Alert type="info" showIcon style={{ marginBottom: 12 }} title="Signing locks every work paper, finding and the program. Reopening needs a manager and a reason." />
      <Form form={form} layout="vertical" initialValues={{ opinion_type: e.opinion_type || "unmodified" }}>
        <Form.Item name="opinion_type" label="Opinion" rules={[{ required: true }]}><Select options={opts(meta.data?.opinions)} /></Form.Item>
        <Form.Item name="udin" label="UDIN" rules={[{ required: true, pattern: UDIN_RE, message: "18 characters: YY + membership no. + 10 letters/digits" }]}
          normalize={(v: string) => v?.toUpperCase().replace(/\s/g, "")}><Input className="mono" maxLength={18} /></Form.Item>
        <Form.Item name="sign_place" label="Place of signing" rules={[{ required: true, min: 2 }]}><Input /></Form.Item>
      </Form>
    </Modal>
  );
}

// HARD RULE 3 (gap1 P1-05): the engagement is a checklist. Any step can be worked on in any order; done steps are green
// with a tick; progress is "n / total done". A step is locked only by its own evidence or by maker-checker (sign-off by
// the partner after a reviewer other than the preparer cleared the work papers), and the lock always shows its reason.
function Checklist({ e }: { e: Eng }) {
  const [, setSp] = useSearchParams();
  const isManager = useCan("manager");
  const [signing, setSigning] = useState(false);
  const [rep, setRep] = useState<dayjs.Dayjs | null>(null);
  const [repOpen, setRepOpen] = useState(false);
  const save = useAct((b) => api(`/engagements/${e.id}`, { method: "PATCH", body: b }), keys(e.id), "Representation letter recorded");
  const close = useAct(() => api(`/engagements/${e.id}/transition`, { method: "POST", body: { to_status: "closed" } }), keys(e.id), "Engagement closed");
  const open = (tab: string) => setSp({ tab });
  const action = (st: any) => {
    if (st.done) return null;
    switch (st.action) {
      case "open_team": return <Button size="small" onClick={() => open("team")}>Open team</Button>;
      case "open_programme": return <Button size="small" onClick={() => open("program")}>Open programme</Button>;
      case "open_quality_review": return <Button size="small" onClick={() => open("quality")}>Open quality review</Button>;
      case "open_workpapers": return <Button size="small" onClick={() => open("workpapers")}>Open work papers</Button>;
      case "open_deliverables": return <Button size="small" disabled={st.locked} onClick={() => open("deliverables")}>Open deliverables</Button>;
      case "record_representation": return isManager && !e.locked ? <Button size="small" onClick={() => setRepOpen(true)}>Record letter</Button> : null;
      case "sign_off": return isManager ? <Button size="small" type="primary" disabled={st.locked} onClick={() => setSigning(true)}>Sign off</Button> : null;
      case "close": return isManager ? <Button size="small" disabled={st.locked} loading={close.isPending} onClick={() => close.mutate({})}>Close engagement</Button> : null;
      default: return null;
    }
  };
  return (
    <SectionCard title={`Checklist: ${e.lifecycle.done} / ${e.lifecycle.total} done`}
      extra={<Typography.Text type="secondary">Any order; locks show their reason</Typography.Text>}>
      <Space orientation="vertical" style={{ width: "100%" }} size={10}>
        {e.lifecycle.steps.map((st: any) => (
          <div key={st.code} style={{ display: "flex", gap: 10, alignItems: "flex-start", justifyContent: "space-between" }} data-step={st.code}
            data-done={st.done ? "yes" : "no"}>
            <Space align="start">
              {st.done ? <CheckCircleTwoTone twoToneColor={toneColors.green.strong} />
                : st.locked ? <LockOutlined style={{ color: "var(--pr-slate-fg)" }} /> : <BorderOutlined style={{ color: "var(--pr-slate-fg)" }} />}
              <span>
                <span style={st.done ? { color: "var(--pr-green-fg)" } : undefined}>{st.label}</span>
                {!st.done && st.locked && <div><Typography.Text type="secondary">Locked: {st.lock_reason}</Typography.Text></div>}
                {!st.done && !st.locked && st.hint && <div><Typography.Text type="secondary">{st.hint}</Typography.Text></div>}
              </span>
            </Space>
            {action(st)}
          </div>
        ))}
      </Space>
      <SignOff e={e} open={signing} onClose={() => setSigning(false)} />
      <Modal title="Written representation letter (SA 580)" open={repOpen} okText="Record" okButtonProps={{ disabled: !rep }}
        confirmLoading={save.isPending} onCancel={() => setRepOpen(false)}
        onOk={async () => { await save.mutateAsync({ representation_received_on: day(rep) }); setRepOpen(false); }}>
        <Space orientation="vertical"><span>Received on</span><DatePicker value={rep} onChange={setRep} /></Space>
      </Modal>
    </SectionCard>
  );
}

function Overview({ e }: { e: Eng }) {
  const isManager = useCan("manager");
  const [editing, setEditing] = useState(false);
  const [form] = Form.useForm();
  const save = useAct((b) => api(`/engagements/${e.id}`, { method: "PATCH", body: b }), keys(e.id), "Saved");
  return (
    <Space orientation="vertical" style={{ width: "100%" }} size={16}>
      {e.lifecycle && <Checklist e={e} />}
      <SectionCard title="Engagement" extra={isManager && !e.locked && <Button onClick={() => {
        form.setFieldsValue({ ...e, report_due_date: e.report_due_date ? dayjs(e.report_due_date) : null,
          planned_fieldwork_start: e.planned_fieldwork_start ? dayjs(e.planned_fieldwork_start) : null,
          planned_completion: e.planned_completion ? dayjs(e.planned_completion) : null,
          representation_received_on: e.representation_received_on ? dayjs(e.representation_received_on) : null });
        setEditing(true);
      }}>Edit</Button>}>
        <Descriptions size="small" column={{ xs: 1, md: 2, xl: 3 }} items={[
          { label: "Partner", children: e.engagement_partner_name || "—" },
          { label: "Manager", children: e.audit_manager_name || "—" },
          { label: "Program", children: `v${e.program_version}` },
          { label: "Fieldwork", children: `${fmtDate(e.planned_fieldwork_start)} → ${fmtDate(e.planned_completion)}` },
          { label: "Report due", children: fmtDate(e.report_due_date) },
          { label: "Hours", children: `${e.actual_hours ?? "—"} actual / ${e.budget_hours} budget` },
          { label: "Representation letter", children: e.representation_received_on ? fmtDate(e.representation_received_on) : <ToneTag tone="orange">Not received</ToneTag> },
          { label: "CARO", children: e.caro_applicable === null ? "Not confirmed" : e.caro_applicable ? "Applicable" : "Not applicable" },
          { label: "EQCR", children: e.eqcr_required ? (e.eqcr_cleared_at ? `Cleared ${fmtDate(e.eqcr_cleared_at)}` : <ToneTag tone="orange">Required</ToneTag>) : "Not required" },
          { label: "Work papers", children: Object.entries(e.work_paper_counts || {}).map(([k, v]) => `${v} ${k}`).join(", ") || "None" },
          ...(e.signed_off_at ? [{ label: "Signed off", children: `${fmtTime(e.signed_off_at)} by ${e.signed_off_by}` },
            { label: "Opinion", children: label(e.opinion_type) }, { label: "UDIN", children: <span className="mono">{e.udin}</span> }] : []),
          ...(e.reopened_count ? [{ label: "Reopened", children: `${e.reopened_count} time(s)` }] : []),
        ]} />
      </SectionCard>
      <Modal title="Edit engagement" open={editing} onCancel={() => setEditing(false)} okText="Save" confirmLoading={save.isPending} width={620}
        onOk={async () => {
          const v = await form.validateFields();
          await save.mutateAsync({ ...v, report_due_date: day(v.report_due_date), planned_fieldwork_start: day(v.planned_fieldwork_start),
            planned_completion: day(v.planned_completion), representation_received_on: day(v.representation_received_on) });
          setEditing(false);
        }}>
        <Form form={form} layout="vertical">
          <Space wrap>
            <Form.Item name="engagement_partner_employee_id" label="Partner"><EmployeePicker style={{ width: 260 }} name={e.engagement_partner_name} /></Form.Item>
            <Form.Item name="audit_manager_employee_id" label="Manager"><EmployeePicker style={{ width: 260 }} name={e.audit_manager_name} /></Form.Item>
          </Space>
          <Space wrap>
            <Form.Item name="planned_fieldwork_start" label="Fieldwork starts"><DatePicker /></Form.Item>
            <Form.Item name="planned_completion" label="Planned completion"><DatePicker /></Form.Item>
            <Form.Item name="report_due_date" label="Report due"><DatePicker /></Form.Item>
          </Space>
          <Space wrap>
            <Form.Item name="budget_hours" label="Budget hours"><Input type="number" style={{ width: 120 }} /></Form.Item>
            <Form.Item name="representation_received_on" label="Representation letter received"><DatePicker /></Form.Item>
            <Form.Item name="caro_applicable" label="CARO"><Select allowClear style={{ width: 160 }}
              options={[{ value: true, label: "Applicable" }, { value: false, label: "Not applicable" }]} /></Form.Item>
            <Form.Item name="eqcr_required" label="EQCR required" valuePropName="checked"><Switch /></Form.Item>
          </Space>
        </Form>
      </Modal>
    </Space>
  );
}

function Team({ e }: { e: Eng }) {
  const meta = useMeta();
  const me = useMe();
  const isManager = useCan("manager");
  const team = useQuery({ queryKey: ["team", e.id], queryFn: () => api<{ items: any[] }>(`/engagements/${e.id}/team`) });
  const [rows, setRows] = useState<any[] | null>(null);
  const save = useAct((b) => api(`/engagements/${e.id}/team`, { method: "PUT", body: b }), [["team", e.id], ...keys(e.id)], "Team saved");
  const declare = useAct((b) => api(`/engagements/${e.id}/independence`, { method: "POST", body: b }), [["team", e.id], ...keys(e.id)],
    "Independence declared");
  const [conflicts, setConflicts] = useState("");
  const mine = team.data?.items.find((m) => m.employee_id === me.data?.employee_id);
  const editing = rows !== null;
  const data = editing ? rows : team.data?.items;
  return (
    <Space orientation="vertical" style={{ width: "100%" }}>
      {mine && !mine.independence && (
        <SectionCard title="Your independence declaration">
          <Typography.Paragraph>I confirm that I am independent of this client under the ICAI Code of Ethics and have no relationship or
            interest that would impair my independence for this engagement, except as disclosed below.</Typography.Paragraph>
          <Input.TextArea rows={2} placeholder="Conflicts to disclose (leave blank if none)" value={conflicts} onChange={(x) => setConflicts(x.target.value)} />
          <Button type="primary" style={{ marginTop: 8 }} loading={declare.isPending} onClick={() => declare.mutate({ conflicts_disclosed: conflicts })}>
            Declare</Button>
        </SectionCard>
      )}
      <SectionCard title="Team" extra={isManager && !e.locked && (editing
        ? <Space><Button onClick={() => setRows(null)}>Discard</Button>
          <Button type="primary" loading={save.isPending} onClick={async () => {
            await save.mutateAsync(rows!.filter((r) => r.employee_id).map(({ employee_id, employee_name, role, access }) => ({ employee_id, employee_name, role, access })));
            setRows(null);
          }}>Save team</Button></Space>
        : <Button onClick={() => setRows(team.data?.items.map((x) => ({ ...x })) || [])}>Edit team</Button>)}>
        <Table<any> rowKey={(r) => r.id || r._k} size="small" pagination={false} dataSource={data} loading={team.isLoading}
          columns={[
            { title: "Member", render: (_, r, i) => editing ? <EmployeePicker value={r.employee_id} name={r.employee_name} style={{ width: 240 }}
              onChange={(id, emp) => setRows(rows!.map((x, j) => (j === i ? { ...x, employee_id: id, employee_name: emp?.name || "" } : x)))} />
              : <Space>{r.employee_name}{!r.linked && <ToneTag tone="slate">no sign-in</ToneTag>}</Space> },
            { title: "Role", width: 150, render: (_, r, i) => editing ? <Select value={r.role} style={{ width: 130 }} options={opts(meta.data?.team_roles)}
              onChange={(v) => setRows(rows!.map((x, j) => (j === i ? { ...x, role: v } : x)))} /> : label(r.role) },
            { title: "Access", width: 140, render: (_, r, i) => editing ? <Select value={r.access} style={{ width: 120 }} options={opts(["view", "edit", "review"])}
              onChange={(v) => setRows(rows!.map((x, j) => (j === i ? { ...x, access: v } : x)))} /> : label(r.access) },
            { title: "Independence", render: (_, r) => r.independence ? <Space><CheckCircleTwoTone twoToneColor={toneColors.green.strong} />{fmtTime(r.independence.declared_at)}
              {r.independence.conflicts_disclosed && <ToneTag tone="orange">disclosed</ToneTag>}</Space> : <ToneTag tone="orange">Pending</ToneTag> },
            ...(editing ? [{ title: "", width: 60, render: (_: any, __: any, i: number) => <Button size="small" type="link" danger
              onClick={() => setRows(rows!.filter((_x, j) => j !== i))}>Remove</Button> }] : []),
          ]} />
        {editing && <Button icon={<PlusOutlined />} style={{ marginTop: 8 }} onClick={() => setRows([...rows!, { role: "article", access: "edit", _k: `n${Date.now()}` }])}>Add member</Button>}
      </SectionCard>
    </Space>
  );
}

function WorkPapers({ e }: { e: Eng }) {
  const q = useQuery({ queryKey: ["workpapers", e.id], queryFn: () => api<{ items: any[] }>(`/engagements/${e.id}/workpapers`) });
  const procs = useQuery({ queryKey: ["procedures", e.id], queryFn: () => api<{ items: any[] }>(`/engagements/${e.id}/procedures`) });
  const canWrite = useCan("member");
  const [open, setOpen] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [form] = Form.useForm();
  const create = useAct((b) => api<any>(`/engagements/${e.id}/workpapers`, { method: "POST", body: b }), [["workpapers", e.id], ...keys(e.id)], "Work paper added");
  const pmap = Object.fromEntries((procs.data?.items || []).map((p) => [p.id, p]));
  return (
    <SectionCard title="Work papers" extra={canWrite && !e.locked && <Button icon={<PlusOutlined />} onClick={() => setAdding(true)}>New work paper</Button>}>
      <Table<any> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        onRow={(r) => ({ onClick: () => setOpen(r.id), className: "clickable-row" })}
        columns={[
          { title: "Ref", dataIndex: "ref_code", width: 80, className: "mono" },
          { title: "Title", dataIndex: "title", render: (v, r) => <Space>{v}{r.permanent_file && <ToneTag tone="slate">PF</ToneTag>}</Space> },
          { title: "Procedure", width: 90, render: (_, r) => pmap[r.procedure_id]?.code || "—" },
          { title: "Status", dataIndex: "status", width: 110, render: (s) => <StatusTag s={s} /> },
          { title: "Prepared", width: 170, render: (_, r) => r.preparer_name ? `${r.preparer_name}` : "—" },
          { title: "Reviewed", width: 170, render: (_, r) => r.reviewer_name || "—" },
          { title: "Notes", dataIndex: "open_review_notes", width: 80, render: (n) => n ? <ToneTag tone="orange">{n} open</ToneTag> : null },
        ]} />
      {open && <WorkPaperDrawer e={e} wid={open} onClose={() => setOpen(null)} procs={procs.data?.items || []} />}
      <Modal title="New work paper" open={adding} onCancel={() => setAdding(false)} confirmLoading={create.isPending} onOk={async () => {
        const w = await create.mutateAsync(await form.validateFields());
        form.resetFields();
        setAdding(false);
        setOpen(w.id);
      }}>
        <Form form={form} layout="vertical" initialValues={{ permanent_file: false }}>
          <Space><Form.Item name="ref_code" label="Ref" rules={[{ required: true }]}><Input style={{ width: 100 }} /></Form.Item>
            <Form.Item name="title" label="Title" rules={[{ required: true, min: 2 }]}><Input style={{ width: 300 }} /></Form.Item></Space>
          <Form.Item name="procedure_id" label="Procedure"><Select allowClear showSearch optionFilterProp="label"
            options={(procs.data?.items || []).filter((p) => !p.removed).map((p) => ({ value: p.id, label: `${p.code} ${p.objective}` }))} /></Form.Item>
          <Form.Item name="permanent_file" valuePropName="checked"><Checkbox>Permanent file (carried forward each year)</Checkbox></Form.Item>
        </Form>
      </Modal>
    </SectionCard>
  );
}

function WorkPaperDrawer({ e, wid, onClose, procs }: { e: Eng; wid: string; onClose: () => void; procs: any[] }) {
  const q = useQuery({ queryKey: ["workpaper", wid], queryFn: () => api<any>(`/workpapers/${wid}`) });
  const inv = [["workpaper", wid], ["workpapers", e.id], ...keys(e.id)];
  const patch = useAct((b) => api(`/workpapers/${wid}`, { method: "PATCH", body: b }), inv, "Saved");
  const note = useAct((b) => api(`/workpapers/${wid}/review-notes`, { method: "POST", body: b }), inv, "Review note raised");
  const clear = useAct(({ id, text }) => api(`/review-notes/${id}/clear`, { method: "POST", body: { text } }), inv, "Note cleared");
  const close = useAct((id) => api(`/review-notes/${id}/close`, { method: "POST" }), inv, "Note closed");
  const addDoc = useAct((b) => api(`/workpapers/${wid}/documents`, { method: "POST", body: b }), inv, "Evidence linked");
  const [conclusion, setConclusion] = useState<string | null>(null);
  const [noteText, setNoteText] = useState("");
  const [doc, setDoc] = useState({ vault_document_id: "", title: "", evidence_role: "source" });
  const w = q.data;
  const canWrite = useCan("member") && !e.locked;
  return (
    <Drawer open size={720} onClose={onClose} title={w ? <Space><span className="mono">{w.ref_code}</span>{w.title}<StatusTag s={w.status} /></Space> : "Work paper"}
      extra={w && canWrite && (
        <Space>
          {w.status === "draft" && <Button onClick={() => patch.mutate({ status: "prepared" })}>Mark prepared</Button>}
          {w.status === "prepared" && <Button onClick={() => patch.mutate({ status: "reviewed" })}>Mark reviewed</Button>}
          {w.status === "reviewed" && <Button type="primary" disabled={w.open_review_notes > 0} onClick={() => patch.mutate({ status: "cleared" })}>Clear</Button>}
        </Space>
      )}>
      <ErrorBox error={q.error} />
      {w && (
        <Space orientation="vertical" style={{ width: "100%" }} size={16}>
          <Descriptions size="small" column={2} items={[
            { label: "Procedure", children: procs.find((p) => p.id === w.procedure_id)?.objective || "—" },
            { label: "Permanent file", children: w.permanent_file ? "Yes" : "No" },
            { label: "Prepared", children: w.preparer_name ? `${w.preparer_name}, ${fmtTime(w.prepared_at)}` : "—" },
            { label: "Reviewed", children: w.reviewer_name ? `${w.reviewer_name}, ${fmtTime(w.reviewed_at)}` : "—" },
          ]} />
          <SectionCard title="Conclusion" extra={canWrite && conclusion === null && <Button onClick={() => setConclusion(fromHtml(w.conclusion || ""))}>Edit</Button>}>
            {conclusion === null ? (w.conclusion ? <Html html={w.conclusion} /> : <Typography.Text type="secondary">No conclusion yet</Typography.Text>) : (
              <>
                <Input.TextArea rows={5} value={conclusion} onChange={(x) => setConclusion(x.target.value)} />
                <Space style={{ marginTop: 8 }}>
                  <Button type="primary" size="small" onClick={async () => {
                    await patch.mutateAsync({ conclusion: toHtml(conclusion) });
                    setConclusion(null);
                  }}>Save</Button>
                  <Button size="small" onClick={() => setConclusion(null)}>Cancel</Button>
                </Space>
              </>
            )}
          </SectionCard>
          <SectionCard title="Evidence (PracVault documents)">
            {w.documents.length ? w.documents.map((d: any) => <div key={d.id}><ToneTag tone="slate">{label(d.evidence_role)}</ToneTag>{d.title || d.vault_document_id}
              <Typography.Text type="secondary" className="mono"> {d.vault_document_id}</Typography.Text></div>) : <Typography.Text type="secondary">None linked</Typography.Text>}
            {canWrite && (
              <Space.Compact style={{ width: "100%", marginTop: 8 }}>
                <Input placeholder="PracVault document id" value={doc.vault_document_id} onChange={(x) => setDoc({ ...doc, vault_document_id: x.target.value })} />
                <Input placeholder="Title" value={doc.title} onChange={(x) => setDoc({ ...doc, title: x.target.value })} />
                <Select value={doc.evidence_role} style={{ width: 140 }} onChange={(v) => setDoc({ ...doc, evidence_role: v })}
                  options={opts(["source", "working", "confirmation", "other"])} />
                <Button disabled={!doc.vault_document_id} onClick={async () => { await addDoc.mutateAsync(doc); setDoc({ vault_document_id: "", title: "", evidence_role: "source" }); }}>Link</Button>
              </Space.Compact>
            )}
          </SectionCard>
          <SectionCard title="Review notes">
            {w.review_notes.length === 0 && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No review notes" />}
            <Timeline items={w.review_notes.map((n: any) => ({
              color: n.status === "closed" ? "green" : n.status === "cleared" ? "blue" : "orange",
              content: (
                <div>
                  <div><StatusTag s={n.status} /> {n.text}</div>
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>Raised by {n.raised_by}, {fmtTime(n.raised_at)}
                    {n.cleared_at && ` · cleared by ${n.cleared_by}${n.clearance_text ? `: "${n.clearance_text}"` : ""}`}
                    {n.closed_at && ` · closed by ${n.closed_by}`}</Typography.Text>
                  {canWrite && n.status === "open" && <div><Button size="small" type="link" onClick={() => clear.mutate({ id: n.id, text: "Addressed" })}>Mark addressed</Button></div>}
                  {canWrite && n.status === "cleared" && <div><Button size="small" type="link" onClick={() => close.mutate(n.id)}>Close</Button></div>}
                </div>
              ),
            }))} />
            {canWrite && (
              <Space.Compact style={{ width: "100%" }}>
                <Input placeholder="Raise a review note" value={noteText} onChange={(x) => setNoteText(x.target.value)} />
                <Button disabled={noteText.trim().length < 2} onClick={async () => { await note.mutateAsync({ text: noteText }); setNoteText(""); }}>Raise</Button>
              </Space.Compact>
            )}
          </SectionCard>
        </Space>
      )}
    </Drawer>
  );
}

function Findings({ e }: { e: Eng }) {
  const q = useQuery({ queryKey: ["findings", e.id], queryFn: () => api<{ items: any[] }>(`/engagements/${e.id}/findings`) });
  const canWrite = useCan("member") && !e.locked;
  const [edit, setEdit] = useState<any | null>(null);
  const [accepting, setAccepting] = useState<any | null>(null);
  const [reason, setReason] = useState("");
  const { modal } = App.useApp();
  const [form] = Form.useForm();
  const inv = [["findings", e.id], ...keys(e.id)];
  const save = useAct((b) => (b.id ? api(`/findings/${b.id}`, { method: "PATCH", body: b }) : api(`/engagements/${e.id}/findings`, { method: "POST", body: b })),
    inv, "Finding saved");
  const accept = useAct(({ id, reason: r }) => api(`/findings/${id}/accept`, { method: "POST", body: { reason: r } }), inv, "Accepted by the partner");
  const openEdit = (f: any) => { form.resetFields(); form.setFieldsValue({ ...f, target_date: f.target_date ? dayjs(f.target_date) : null }); setEdit(f); };
  return (
    <SectionCard title="Findings" extra={canWrite && <Button icon={<PlusOutlined />} onClick={() => openEdit({ risk_rating: "medium", report_inclusion: "none" })}>New finding</Button>}>
      <Table<any> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        expandable={{ expandedRowRender: (f) => <Descriptions size="small" column={1} items={[
          { label: "Condition", children: f.condition || "—" }, { label: "Criteria", children: f.criteria || "—" }, { label: "Cause", children: f.cause || "—" },
          { label: "Effect", children: f.effect || "—" }, { label: "Recommendation", children: f.recommendation || "—" },
          { label: "Management response", children: f.management_response || "—" },
          ...(f.accepted_by_partner_reason ? [{ label: "Partner acceptance", children: f.accepted_by_partner_reason }] : [])]} /> }}
        columns={[
          { title: "#", dataIndex: "finding_number", width: 50 },
          { title: "Finding", dataIndex: "title", render: (v, f) => <Space>{v}{f.carried_forward_from_id && <ToneTag tone="slate">carried forward</ToneTag>}</Space> },
          { title: "Risk", dataIndex: "risk_rating", width: 90, render: (v) => <ToneTag tone={v === "high" ? "red" : v === "medium" ? "orange" : "green"}>{label(v)}</ToneTag> },
          { title: "In report", dataIndex: "report_inclusion", width: 140, render: label },
          { title: "Status", dataIndex: "status", width: 160, render: (s, f) => <Space><StatusTag s={s} />{f.accepted_by_partner && <ToneTag tone="teal">accepted</ToneTag>}</Space> },
          { title: "Target", dataIndex: "target_date", width: 110, render: fmtDate },
          { title: "", width: 130, render: (_, f) => <Space>
            {canWrite && <Button size="small" type="link" onClick={() => openEdit(f)}>Edit</Button>}
            {f.risk_rating === "high" && !f.accepted_by_partner && ["open", "management_responded", "carried_forward"].includes(f.status) && ["issued", "signed_off"].includes(e.status) &&
              <Button size="small" type="link" onClick={() => setAccepting(f)}>Accept</Button>}
          </Space> },
        ]} />
      <Modal title={edit?.id ? `Finding ${edit.finding_number}` : "New finding"} open={!!edit} width={680} onCancel={() => setEdit(null)} confirmLoading={save.isPending}
        onOk={async () => {
          const v = await form.validateFields();
          await save.mutateAsync({ ...v, id: edit.id, target_date: day(v.target_date) });
          setEdit(null);
        }}>
        <Form form={form} layout="vertical">
          <Form.Item name="title" label="Title" rules={[{ required: true, min: 2 }]}><Input /></Form.Item>
          <Space wrap>
            <Form.Item name="risk_rating" label="Risk"><Select style={{ width: 120 }} options={opts(["high", "medium", "low"])} /></Form.Item>
            <Form.Item name="report_inclusion" label="Report inclusion"><Select style={{ width: 180 }}
              options={opts(["none", "management_letter", "qualification", "emphasis", "caro"])} /></Form.Item>
            {edit?.id && <Form.Item name="status" label="Status"><Select style={{ width: 190 }}
              options={opts(["open", "management_responded", "resolved", "closed"])} /></Form.Item>}
            <Form.Item name="target_date" label="Target date"><DatePicker /></Form.Item>
          </Space>
          {["condition", "criteria", "cause", "effect", "recommendation", "management_response"].map((k) => (
            <Form.Item key={k} name={k} label={label(k)}><Input.TextArea autoSize={{ minRows: 1, maxRows: 4 }} /></Form.Item>
          ))}
          <Form.Item name="owner_name" label="Owner at the client"><Input /></Form.Item>
        </Form>
      </Modal>
      <Modal title="Partner accepts the open high-risk finding" open={!!accepting} okButtonProps={{ disabled: reason.trim().length < 5 }}
        onCancel={() => setAccepting(null)} onOk={() => modal.confirm({
          title: "Accept and allow closure?", content: "This is recorded against your name in the audit log.",
          onOk: async () => { await accept.mutateAsync({ id: accepting.id, reason }); setAccepting(null); setReason(""); },
        })}>
        <Typography.Paragraph>{accepting?.title}</Typography.Paragraph>
        <Input.TextArea rows={3} placeholder="Why it can stay open (e.g. reported as a qualification)" value={reason} onChange={(x) => setReason(x.target.value)} />
      </Modal>
    </SectionCard>
  );
}

function Caro({ e }: { e: Eng }) {
  const q = useQuery({ queryKey: ["caro", e.id], queryFn: () => api<any>(`/engagements/${e.id}/caro`) });
  const canWrite = useCan("member") && !e.locked;
  const save = useAct((b) => api(`/engagements/${e.id}/caro`, { method: "PUT", body: b }), [["caro", e.id]], "Saved");
  const [draft, setDraft] = useState<Record<string, any>>({});
  const s = q.data?.suggestion;
  return (
    <SectionCard title="CARO 2020 clause responses" extra={canWrite && Object.keys(draft).length > 0 &&
      <Button type="primary" loading={save.isPending} onClick={async () => { await save.mutateAsync(Object.values(draft)); setDraft({}); }}>
        Save {Object.keys(draft).length} change(s)</Button>}>
      {s && <Alert style={{ marginBottom: 12 }} type={s.applicable === null ? "warning" : "info"} showIcon
        title={`Suggestion: ${s.applicable === null ? "cannot tell from PracHub data" : s.applicable ? "applicable" : "not applicable"}`}
        description={s.reason} />}
      <Table<any> rowKey="clause" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        columns={[
          { title: "Clause", dataIndex: "clause", width: 100, className: "mono" },
          { title: "Matter", dataIndex: "title", width: 260 },
          { title: "Applicability", width: 170, render: (_, r) => {
            const v = draft[r.clause] || r;
            return <Select size="small" disabled={!canWrite} value={v.applicability} style={{ width: 150 }} options={opts(["applicable", "not_applicable"])}
              onChange={(a) => setDraft({ ...draft, [r.clause]: { ...v, applicability: a } })} />;
          } },
          { title: "Response", render: (_, r) => {
            const v = draft[r.clause] || r;
            return <Input.TextArea size="small" disabled={!canWrite} autoSize={{ minRows: 1, maxRows: 4 }} value={v.response}
              onChange={(x) => setDraft({ ...draft, [r.clause]: { ...v, response: x.target.value } })} />;
          } },
        ]} />
    </SectionCard>
  );
}

function Form3cd({ e }: { e: Eng }) {
  const q = useQuery({ queryKey: ["3cd", e.id], queryFn: () => api<any>(`/engagements/${e.id}/form-3cd`) });
  const canWrite = useCan("member") && !e.locked;
  const save = useAct((b) => api(`/engagements/${e.id}/form-3cd`, { method: "PUT", body: b }), [["3cd", e.id]], "Saved");
  const [draft, setDraft] = useState<Record<string, any>>({});
  const done = (q.data?.items || []).filter((x: any) => x.status !== "pending").length;
  return (
    <SectionCard title={`Form 3CD clause tracker · ${done}/${q.data?.items?.length || 0} done`} extra={canWrite && Object.keys(draft).length > 0 &&
      <Button type="primary" onClick={async () => { await save.mutateAsync(Object.values(draft)); setDraft({}); }}>Save {Object.keys(draft).length} change(s)</Button>}>
      <Table<any> rowKey="clause" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        columns={[
          { title: "Clause", dataIndex: "clause", width: 70, className: "mono" },
          { title: "Particulars", dataIndex: "title", width: 300 },
          { title: "Status", width: 160, render: (_, r) => {
            const v = draft[r.clause] || r;
            return <Select size="small" disabled={!canWrite} value={v.status} style={{ width: 140 }} options={opts(["pending", "done", "not_applicable"])}
              onChange={(a) => setDraft({ ...draft, [r.clause]: { ...v, status: a } })} />;
          } },
          { title: "Reporting", render: (_, r) => {
            const v = draft[r.clause] || r;
            return <Input.TextArea size="small" disabled={!canWrite} autoSize={{ minRows: 1, maxRows: 4 }} value={v.reporting_text}
              onChange={(x) => setDraft({ ...draft, [r.clause]: { ...v, reporting_text: x.target.value } })} />;
          } },
        ]} />
    </SectionCard>
  );
}

function Deliverables({ e }: { e: Eng }) {
  const meta = useMeta();
  const q = useQuery({ queryKey: ["deliverables", e.id], queryFn: () => api<{ items: any[] }>(`/engagements/${e.id}/deliverables`) });
  const canWrite = useCan("member");
  const inv = [["deliverables", e.id], ...keys(e.id)];
  const create = useAct((b) => api(`/engagements/${e.id}/deliverables`, { method: "POST", body: b }), inv, "Deliverable added");
  const patch = useAct(({ id, ...b }) => api(`/deliverables/${id}`, { method: "PATCH", body: b }), inv, "Deliverable updated");
  const [adding, setAdding] = useState(false);
  const [issuing, setIssuing] = useState<any | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const [iform] = Form.useForm();
  return (
    <SectionCard title="Deliverables" extra={canWrite && <Button icon={<PlusOutlined />} onClick={() => setAdding(true)}>New deliverable</Button>}>
      {!["signed_off", "issued", "closed"].includes(e.status) && <Alert type="info" showIcon style={{ marginBottom: 12 }}
        title="Reports can be issued after partner sign-off. A report or certificate needs a valid UDIN and its PracVault document." />}
      <Table<any> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        columns={[
          { title: "Type", dataIndex: "deliverable_type", width: 160, render: label },
          { title: "Title", dataIndex: "title" },
          { title: "Due", dataIndex: "due_date", width: 170, render: (d, r) => <DueBadge date={d}
            level={r.status === "draft" && d && d < new Date().toISOString().slice(0, 10) ? "overdue" : undefined} /> },
          { title: "Status", dataIndex: "status", width: 100, render: (s) => <StatusTag s={s} /> },
          { title: "UDIN", dataIndex: "udin", width: 190, className: "mono" },
          { title: "Client portal", dataIndex: "client_visible", width: 110, render: (v) => (v ? "Visible" : "Hidden") },
          { title: "", width: 90, render: (_, r) => canWrite && r.status === "draft" && <Button size="small" type="link"
            onClick={() => { iform.setFieldsValue({ udin: r.udin || e.udin, vault_document_id: r.vault_document_id }); setIssuing(r); }}>Issue</Button> },
        ]} />
      <Modal title="New deliverable" open={adding} onCancel={() => setAdding(false)} onOk={async () => {
        const v = await form.validateFields();
        await create.mutateAsync({ ...v, due_date: day(v.due_date) });
        form.resetFields();
        setAdding(false);
      }}>
        <Form form={form} layout="vertical" initialValues={{ deliverable_type: "audit_report", client_visible: true }}>
          <Form.Item name="deliverable_type" label="Type"><Select options={opts(meta.data?.deliverable_types)} /></Form.Item>
          <Form.Item name="title" label="Title" rules={[{ required: true, min: 2 }]}><Input /></Form.Item>
          <Form.Item name="due_date" label="Due"><DatePicker /></Form.Item>
          <Form.Item name="client_visible" valuePropName="checked"><Checkbox>Show in the client portal once issued</Checkbox></Form.Item>
        </Form>
      </Modal>
      <Modal title={`Issue: ${issuing?.title}`} open={!!issuing} onCancel={() => setIssuing(null)} okText="Issue" confirmLoading={patch.isPending}
        onOk={async () => { await patch.mutateAsync({ id: issuing.id, ...(await iform.validateFields()), status: "issued" }); setIssuing(null); }}>
        <Form form={iform} layout="vertical">
          <Form.Item name="udin" label="UDIN" normalize={(v: string) => v?.toUpperCase().replace(/\s/g, "")}><Input className="mono" maxLength={18} /></Form.Item>
          <Form.Item label="Signed copy">
            <Space wrap>
              <Button size="small" loading={uploading} onClick={() => fileRef.current?.click()}>Upload to PracVault</Button>
              <Typography.Text type="secondary">or paste its PracVault document id below</Typography.Text>
            </Space>
            <input ref={fileRef} type="file" accept=".pdf,application/pdf" hidden onChange={async (ev) => {
              const f = ev.target.files?.[0];
              ev.target.value = "";
              if (!f || !issuing) return;
              const fd = new FormData();
              fd.append("file", f);
              setUploading(true);
              try {
                const r = await api<any>(`/deliverables/${issuing.id}/document`, { method: "POST", form: fd });
                iform.setFieldsValue({ vault_document_id: r.vault_document_id });
                message.success("Filed in PracVault");
                q.refetch();
              } catch (x: any) {
                message.error(x?.message || "Upload failed");
              } finally {
                setUploading(false);
              }
            }} />
          </Form.Item>
          <Form.Item name="vault_document_id" label="PracVault document id (signed copy)"><Input /></Form.Item>
        </Form>
      </Modal>
    </SectionCard>
  );
}

function History({ e }: { e: Eng }) {
  return (
    <SectionCard title="Status history">
      <Timeline items={(e.history || []).map((h: any) => ({
        content: <div><StatusTag s={h.from || "planning"} /> → <StatusTag s={h.to} />
          <Typography.Text type="secondary"> {h.by}, {fmtTime(h.at)}</Typography.Text>{h.reason && <div>{h.reason}</div>}</div>,
      }))} />
    </SectionCard>
  );
}

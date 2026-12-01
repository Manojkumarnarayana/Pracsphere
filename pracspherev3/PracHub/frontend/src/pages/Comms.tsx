import { CheckOutlined, CloseOutlined, MailOutlined, PlusOutlined, ReloadOutlined, SendOutlined } from "@ant-design/icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Descriptions, Drawer, Form, Input, Modal, Select, Table, Tabs, Timeline, Tooltip, Typography } from "antd";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { atLeastLv, errorText, fmtDateTime, useMe } from "../components/common";
import PageContainer from "../components/layout/PageContainer";
import PartySelect from "../components/PartySelect";
import { EmptyState, ErrorState, NoResultsState, PageHeader, SectionCard, StatusTag } from "../components/ui";
import type { Tone } from "../app/theme";

/** Communications (gap1 P1-06): outbound client correspondence through PracHub, with templates (maker-checker),
 * consent, test mode and the delivery log. Tabs: Messages, Timeline, Templates, Consent, Channels. */

interface Msg {
  id: string; direction: string; channel: string; template_code: string; template_version: number | null; party_id: string | null;
  party_name: string | null; engagement_id: string | null; recipient_kind: string; to: string; from: string; subject: string; source_app: string; status: string;
  status_reason: string; status_detail: string; attempts: number; sensitive: boolean; requested_by: string; created_at: string;
  sent_at: string | null; delivered_at: string | null; body?: string; attachments: { vault_document_id: string; name: string }[];
  history?: { at: string; provider: string; outcome: string; detail: string }[];
}
interface Version {
  id: string; version: number; subject: string; body: string; variables: string[]; status: string; author_name: string;
  reviewer_name: string; reviewed_at: string | null; review_note: string; created_at: string; review_lock?: string | null;
}
interface Tpl {
  id: string; code: string; name: string; channel: string; audience: string; purpose: string; active: boolean;
  latest_version: number | null; latest_status: string | null; approved_version: number | null; variables?: string[];
  versions?: Version[];
}
interface Consent { id: string; party_id: string | null; party_name: string | null; address: string; channel: string; status: string; reason: string; source: string; recorded_by: string; updated_at: string }
interface ChannelStatus { channels: Record<string, { configured: boolean; provider: string; label: string }>; test_mode: boolean; allowlist: string[]; email_from: string; max_attempts: number }

const CHANNELS = [{ value: "email", label: "E-mail" }, { value: "sms", label: "SMS" }, { value: "whatsapp", label: "WhatsApp" }];
const chLabel = (c: string) => CHANNELS.find((x) => x.value === c)?.label || c;
const TONE: Record<string, Tone> = { queued: "blue", sent: "teal", delivered: "green", failed: "red", bounced: "red", refused: "orange",
  received: "purple", draft: "slate", pending_approval: "orange", approved: "green", rejected: "red", retired: "slate",
  opted_in: "green", opted_out: "red" };
const LABEL: Record<string, string> = { pending_approval: "Waiting for approval", opted_in: "Opted in", opted_out: "Opted out" };
const Status = ({ s }: { s: string }) => <StatusTag status={s} tone={TONE[s] || "slate"}>{LABEL[s]}</StatusTag>;

export default function Comms() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "messages";
  const me = useMe();
  const canSend = atLeastLv(me.data?.hub_level, "member");
  const [composing, setComposing] = useState(false);
  return (
    <PageContainer>
      <PageHeader title="Communications" subtitle="Client e-mail, SMS and WhatsApp from every app: templates, consent and the delivery log"
        actions={canSend && <Button type="primary" icon={<SendOutlined />} onClick={() => setComposing(true)}>New message</Button>} />
      <TestModeBanner />
      <Tabs activeKey={tab} onChange={(k) => { sp.set("tab", k); setSp(sp, { replace: true }); }} items={[
        { key: "messages", label: "Messages", children: <Messages /> },
        { key: "timeline", label: "Timeline", children: <PartyTimeline /> },
        { key: "templates", label: "Templates", children: <Templates /> },
        { key: "consent", label: "Consent", children: <Consents /> },
        { key: "channels", label: "Channels", children: <Channels /> },
      ]} />
      {composing && <Compose onClose={() => setComposing(false)} />}
    </PageContainer>
  );
}

const useChannels = () => useQuery({ queryKey: ["comms-channels"], queryFn: () => api<ChannelStatus>("/comms/channels") });

function TestModeBanner() {
  const q = useChannels();
  if (!q.data) return null;
  return q.data.test_mode
    ? <Alert style={{ marginBottom: 12 }} type="info" showIcon title="Test mode is on"
      description="Only addresses on the test allow-list can receive messages; every other recipient is refused with a reason." />
    : null;
}

// ---------------- messages ----------------
function Messages({ partyId }: { partyId?: string }) {
  const [f, setF] = useState({ status: "", channel: "", source_app: "" });
  const [open, setOpen] = useState<string | null>(null);
  const p = new URLSearchParams();
  Object.entries(f).forEach(([k, v]) => v && p.set(k, v));
  if (partyId) p.set("party_id", partyId);
  const q = useQuery({ queryKey: ["comms-messages", p.toString()], queryFn: () => api<{ items: Msg[]; total: number; counts: Record<string, number> }>(`/comms/messages?${p}`) });
  const filtered = !!(f.status || f.channel || f.source_app);
  return (
    <SectionCard flush>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, padding: "8px 16px 12px" }}>
        <Select allowClear placeholder="Status" aria-label="Status" style={{ width: 170 }} value={f.status || undefined} onChange={(v) => setF({ ...f, status: v || "" })}
          options={["queued", "sent", "delivered", "failed", "bounced", "refused", "received"].map((s) => ({ value: s, label: `${s[0].toUpperCase()}${s.slice(1)}${q.data?.counts?.[s] ? ` (${q.data.counts[s]})` : ""}` }))} />
        <Select allowClear placeholder="Channel" aria-label="Channel" style={{ width: 140 }} value={f.channel || undefined} onChange={(v) => setF({ ...f, channel: v || "" })} options={CHANNELS} />
        <Input allowClear placeholder="Source app" aria-label="Source app" style={{ width: 160 }} value={f.source_app} onChange={(e) => setF({ ...f, source_app: e.target.value.trim() })} />
        <div style={{ flex: 1 }} />
        <Button icon={<ReloadOutlined />} onClick={() => void q.refetch()}>Refresh</Button>
      </div>
      {q.isError ? <ErrorState resource="messages" status={(q.error as { status?: number })?.status} onRetry={() => void q.refetch()} /> :
        <MessageTable rows={q.data?.items} loading={q.isLoading} onOpen={setOpen}
          empty={filtered ? <NoResultsState onClear={() => setF({ status: "", channel: "", source_app: "" })} />
            : <EmptyState compact title="No messages yet" description="Messages sent from PracHub or any app appear here with their delivery status." />} />}
      {open && <MessageDrawer id={open} onClose={() => setOpen(null)} />}
    </SectionCard>
  );
}

function MessageTable({ rows, loading, onOpen, empty }: { rows?: Msg[]; loading: boolean; onOpen: (id: string) => void; empty: React.ReactNode }) {
  return (
    <Table<Msg> rowKey="id" size="middle" loading={loading} dataSource={rows} scroll={{ x: 1000 }} pagination={false}
      onRow={(r) => ({ onClick: () => onOpen(r.id), style: { cursor: "pointer" } })} locale={{ emptyText: empty }}
      columns={[
        { title: "When", dataIndex: "created_at", width: 160, render: (v) => fmtDateTime(v) },
        { title: "Channel", dataIndex: "channel", width: 100, render: (v, r) => <>{chLabel(v)}{r.direction === "inbound" ? " (reply)" : ""}</> },
        { title: "Party", dataIndex: "party_name", render: (v, r) => v || (r.party_id ? "—" : <Typography.Text type="secondary">{r.recipient_kind === "client" ? "client user" : "staff"}</Typography.Text>) },
        { title: "To / from", width: 180, render: (_, r) => (r.direction === "inbound" ? r.from : r.to) || "—" },
        { title: "Template", dataIndex: "template_code", width: 170, render: (v, r) => v ? `${v}${r.template_version ? ` v${r.template_version}` : ""}` : "—" },
        { title: "From app", dataIndex: "source_app", width: 120 },
        { title: "Status", dataIndex: "status", width: 260, render: (v, r) => <span><Status s={v} />{r.status_reason && v !== "sent" ? <Typography.Text type="secondary" style={{ marginLeft: 6, fontSize: 12 }}>{r.status_detail || r.status_reason}</Typography.Text> : null}</span> },
      ]} />
  );
}

function MessageDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const q = useQuery({ queryKey: ["comms-message", id], queryFn: () => api<Msg>(`/comms/messages/${id}`) });
  const me = useMe();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const m = q.data;
  const retry = async () => {
    try { await api(`/comms/messages/${id}/retry`, { method: "POST" }); message.success("Queued again"); qc.invalidateQueries({ queryKey: ["comms-message"] }); qc.invalidateQueries({ queryKey: ["comms-messages"] }); }
    catch (e) { message.error(errorText(e)); }
  };
  return (
    <Drawer open title={m ? `${chLabel(m.channel)} ${m.direction === "inbound" ? "reply" : "message"}` : "Message"} size={640} onClose={onClose}
      extra={m && ["failed", "bounced"].includes(m.status) && atLeastLv(me.data?.hub_level, "member") && <Button onClick={retry} icon={<ReloadOutlined />}>Retry</Button>}>
      {q.isError ? <ErrorState resource="message" onRetry={() => void q.refetch()} /> : m && <>
        {m.status === "refused" && <Alert type="warning" showIcon style={{ marginBottom: 12 }} title="Not sent" description={m.status_detail || m.status_reason} />}
        <Descriptions size="small" column={1} bordered items={[
          { key: "s", label: "Status", children: <Status s={m.status} /> },
          { key: "p", label: "Party", children: m.party_name || "—" },
          { key: "to", label: m.direction === "inbound" ? "From" : "To", children: (m.direction === "inbound" ? m.from : m.to) || "—" },
          ...(m.channel === "email" && m.direction === "outbound" ? [{ key: "f", label: "Sender", children: m.from }] : []),
          { key: "t", label: "Template", children: m.template_code ? `${m.template_code} v${m.template_version ?? "?"}` : "—" },
          { key: "a", label: "From app", children: `${m.source_app} · ${m.requested_by}` },
          { key: "c", label: "Created", children: fmtDateTime(m.created_at) },
          ...(m.sent_at ? [{ key: "sent", label: "Sent", children: fmtDateTime(m.sent_at) }] : []),
          ...(m.delivered_at ? [{ key: "dl", label: "Delivered", children: fmtDateTime(m.delivered_at) }] : []),
          { key: "at", label: "Attempts", children: m.attempts },
          ...(m.attachments?.length ? [{ key: "att", label: "Attachments (PracVault)", children: m.attachments.map((a) => a.name || a.vault_document_id).join(", ") }] : []),
        ]} />
        {m.subject && <Typography.Title level={5} style={{ marginTop: 16 }}>{m.subject}</Typography.Title>}
        <pre style={{ whiteSpace: "pre-wrap", background: "var(--pr-surface-muted)", padding: 12, borderRadius: 8, marginTop: m.subject ? 0 : 16 }}>{m.body || "—"}</pre>
        {!!m.history?.length && <><Typography.Title level={5}>Delivery history</Typography.Title>
          <Timeline items={m.history.map((h, i) => ({ key: i, content: <><Status s={h.outcome === "error" ? "failed" : h.outcome} /> {fmtDateTime(h.at)} · {h.provider}{h.detail ? ` · ${h.detail}` : ""}</> }))} /></>}
      </>}
    </Drawer>
  );
}

// ---------------- timeline ----------------
function PartyTimeline() {
  const [sp, setSp] = useSearchParams();
  const party = sp.get("party_id") || undefined;
  const [open, setOpen] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["comms-timeline", party], enabled: !!party,
    queryFn: () => api<{ party_name: string; items: Msg[] }>(`/parties/${party}/messages`) });
  return (
    <SectionCard title={q.data?.party_name ? `Correspondence timeline: ${q.data.party_name}` : "Correspondence timeline"}
      extra={<PartySelect placeholder={party ? "Choose another party" : "Choose a party"} style={{ width: 320 }}
      onChange={(v) => { if (v) sp.set("party_id", v); else sp.delete("party_id"); setSp(sp, { replace: true }); }} />}>
      {!party ? <EmptyState compact title="Choose a party" description="Every message to and from the party, from all apps, newest first." /> :
        q.isError ? <ErrorState resource="timeline" onRetry={() => void q.refetch()} /> :
          q.data && !q.data.items.length ? <EmptyState compact title="No correspondence yet" /> :
            <Timeline items={(q.data?.items || []).map((m) => ({ key: m.id, color: m.status === "refused" || m.status === "failed" ? "red" : m.direction === "inbound" ? "purple" : "blue",
              content: <div style={{ cursor: "pointer" }} onClick={() => setOpen(m.id)} data-testid="timeline-item">
                <div><Status s={m.status} /> <Typography.Text strong>{chLabel(m.channel)}</Typography.Text> {m.direction === "inbound" ? `reply from ${m.from}` : `to ${m.to || "—"}`} · {m.template_code || m.subject} · from <b>{m.source_app}</b></div>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>{fmtDateTime(m.created_at)}{m.status_reason && m.status !== "sent" ? ` · ${m.status_detail || m.status_reason}` : ""}</Typography.Text>
              </div> }))} />}
      {open && <MessageDrawer id={open} onClose={() => setOpen(null)} />}
    </SectionCard>
  );
}

// ---------------- compose ----------------
function Compose({ onClose }: { onClose: () => void }) {
  const [form] = Form.useForm();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const channel = Form.useWatch("channel", form) || "email";
  const code = Form.useWatch("template_code", form);
  const tpls = useQuery({ queryKey: ["comms-templates", "approved", channel], queryFn: () => api<{ items: Tpl[] }>(`/comms/templates?approved=true&channel=${channel}`) });
  const tpl = tpls.data?.items.find((t) => t.code === code);
  const [busy, setBusy] = useState(false);
  const save = async () => {
    const v = await form.validateFields();
    const variables: Record<string, string> = {};
    (tpl?.variables || []).forEach((n) => { variables[n] = v[`var_${n}`] || ""; });
    setBusy(true);
    try {
      await api("/comms/messages", { method: "POST", body: { channel: v.channel, template_code: v.template_code, party_id: v.party_id,
        to: v.to || undefined, variables } });
      message.success("Message queued");
      onClose();
    } catch (e) {
      message.error(errorText(e));
    } finally {
      setBusy(false);
      qc.invalidateQueries({ queryKey: ["comms-messages"] });
      qc.invalidateQueries({ queryKey: ["comms-timeline"] });
    }
  };
  return (
    <Modal open title="New message" onCancel={onClose} onOk={save} okText="Send" confirmLoading={busy} destroyOnHidden width={620}>
      <Form form={form} layout="vertical" initialValues={{ channel: "email" }}>
        <Form.Item name="party_id" label="Party" rules={[{ required: true }]}><PartySelect onChange={(id) => form.setFieldValue("party_id", id)} /></Form.Item>
        <Form.Item name="channel" label="Channel"><Select options={CHANNELS} onChange={() => form.setFieldValue("template_code", undefined)} /></Form.Item>
        <Form.Item name="template_code" label="Template (approved only)" rules={[{ required: true }]}>
          <Select loading={tpls.isLoading} options={(tpls.data?.items || []).map((t) => ({ value: t.code, label: `${t.code} · ${t.name}` }))}
            notFoundContent="No approved template for this channel" />
        </Form.Item>
        {(tpl?.variables || []).map((n) => <Form.Item key={n} name={`var_${n}`} label={n} rules={[{ required: true }]}><Input /></Form.Item>)}
        <Form.Item name="to" label="Address (optional)" tooltip="Leave empty to use the party's primary contact for this channel"><Input /></Form.Item>
      </Form>
    </Modal>
  );
}

// ---------------- templates ----------------
function Templates() {
  const me = useMe();
  const canDraft = atLeastLv(me.data?.hub_level, "member");
  const q = useQuery({ queryKey: ["comms-templates", "all"], queryFn: () => api<{ items: Tpl[] }>("/comms/templates") });
  const [open, setOpen] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  return (
    <SectionCard flush title="Templates" extra={canDraft && <Button icon={<PlusOutlined />} onClick={() => setCreating(true)}>New template</Button>}>
      {q.isError ? <ErrorState resource="templates" onRetry={() => void q.refetch()} /> :
        <Table<Tpl> rowKey="id" size="middle" loading={q.isLoading} dataSource={q.data?.items} pagination={false} scroll={{ x: 800 }}
          onRow={(r) => ({ onClick: () => setOpen(r.code), style: { cursor: "pointer" } })}
          locale={{ emptyText: <EmptyState compact title="No templates yet" description="Every message is sent from an approved template." /> }}
          columns={[
            { title: "Code", dataIndex: "code", width: 200, render: (v) => <Typography.Text strong>{v}</Typography.Text> },
            { title: "Name", dataIndex: "name" },
            { title: "Channel", dataIndex: "channel", width: 110, render: chLabel },
            { title: "Audience", dataIndex: "audience", width: 100, render: (v) => (v === "client" ? "Client" : "Staff") },
            { title: "Latest version", width: 210, render: (_, r) => r.latest_version ? <span>v{r.latest_version} <Status s={r.latest_status || "draft"} /></span> : "—" },
            { title: "In use", dataIndex: "approved_version", width: 110, render: (v, r) => (v ? `v${v}` : <Typography.Text type="secondary">{r.active ? "not approved" : "inactive"}</Typography.Text>) },
          ]} />}
      {creating && <TemplateForm onClose={() => setCreating(false)} />}
      {open && <TemplateDrawer code={open} onClose={() => setOpen(null)} />}
    </SectionCard>
  );
}

function TemplateForm({ code, channel, onClose }: { code?: string; channel?: string; onClose: () => void }) {
  const [form] = Form.useForm();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const ch = Form.useWatch("channel", form) || channel || "email";
  const [busy, setBusy] = useState(false);
  const save = async () => {
    const v = await form.validateFields();
    setBusy(true);
    try {
      if (code) await api(`/comms/templates/${code}/versions`, { method: "POST", body: { subject: v.subject || "", body: v.body } });
      else await api("/comms/templates", { method: "POST", body: { ...v, subject: v.subject || "" } });
      message.success(code ? "New version drafted" : "Template drafted");
      qc.invalidateQueries({ queryKey: ["comms-templates"] });
      qc.invalidateQueries({ queryKey: ["comms-template"] });
      onClose();
    } catch (e) { message.error(errorText(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open title={code ? `New version of ${code}` : "New template"} onCancel={onClose} onOk={save} okText="Save draft" confirmLoading={busy} destroyOnHidden width={640}>
      <Form form={form} layout="vertical" initialValues={{ channel: channel || "email", audience: "client" }}>
        {!code && <>
          <Form.Item name="code" label="Code" rules={[{ required: true, max: 60, pattern: /^[A-Za-z0-9][A-Za-z0-9_.-]*$/, message: "Letters, digits, - _ ." }]}><Input placeholder="DOC-REMINDER" /></Form.Item>
          <Form.Item name="name" label="Name" rules={[{ required: true, max: 200 }]}><Input /></Form.Item>
          <div style={{ display: "flex", gap: 12 }}>
            <Form.Item name="channel" label="Channel" style={{ flex: 1 }}><Select options={CHANNELS} /></Form.Item>
            <Form.Item name="audience" label="Audience" style={{ flex: 1 }}><Select options={[{ value: "client", label: "Client" }, { value: "staff", label: "Staff" }]} /></Form.Item>
          </div>
          <Form.Item name="purpose" label="Purpose"><Input /></Form.Item>
        </>}
        {ch === "email" && <Form.Item name="subject" label="Subject" rules={[{ required: true, max: 300 }]}><Input /></Form.Item>}
        <Form.Item name="body" label="Text" rules={[{ required: true }]} extra="Use {{name}} for values the sender fills in. Plain text only.">
          <Input.TextArea rows={6} />
        </Form.Item>
      </Form>
    </Modal>
  );
}

function TemplateDrawer({ code, onClose }: { code: string; onClose: () => void }) {
  const q = useQuery({ queryKey: ["comms-template", code], queryFn: () => api<Tpl>(`/comms/templates/${code}`) });
  const me = useMe();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [newVersion, setNewVersion] = useState(false);
  const [rejecting, setRejecting] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const t = q.data;
  const act = async (n: number, what: "submit" | "approve" | "reject", body?: object) => {
    try {
      await api(`/comms/templates/${code}/versions/${n}/${what}`, { method: "POST", body: body ?? (what === "submit" ? undefined : {}) });
      message.success(what === "submit" ? "Submitted for approval" : what === "approve" ? "Approved" : "Rejected");
      qc.invalidateQueries({ queryKey: ["comms-template", code] });
      qc.invalidateQueries({ queryKey: ["comms-templates"] });
      setRejecting(null);
    } catch (e) { message.error(errorText(e)); }
  };
  const canDraft = atLeastLv(me.data?.hub_level, "member");
  return (
    <Drawer open title={t ? `${t.code} · ${t.name}` : code} size={680} onClose={onClose}
      extra={canDraft && t && <Button icon={<PlusOutlined />} onClick={() => setNewVersion(true)}>New version</Button>}>
      {q.isError ? <ErrorState resource="template" onRetry={() => void q.refetch()} /> : t && <>
        <Typography.Paragraph type="secondary">{chLabel(t.channel)} · {t.audience === "client" ? "client" : "staff"} audience{t.purpose ? ` · ${t.purpose}` : ""}.
          Only an approved version is ever sent. A manager other than the author approves each version (maker-checker).</Typography.Paragraph>
        {(t.versions || []).map((v) => (
          <SectionCard key={v.id} title={<span>Version {v.version} <Status s={v.status} /></span>} style={{ marginBottom: 12 }}
            extra={<span style={{ display: "flex", gap: 8 }}>
              {canDraft && ["draft", "rejected"].includes(v.status) && <Button size="small" onClick={() => act(v.version, "submit")}>Submit for approval</Button>}
              {v.status === "pending_approval" && <>
                <Tooltip title={v.review_lock || ""}><Button size="small" type="primary" icon={<CheckOutlined />} disabled={!!v.review_lock} onClick={() => act(v.version, "approve")}>Approve</Button></Tooltip>
                <Tooltip title={v.review_lock || ""}><Button size="small" danger icon={<CloseOutlined />} disabled={!!v.review_lock} onClick={() => { setRejecting(v.version); setNote(""); }}>Reject</Button></Tooltip>
              </>}
            </span>}>
            {v.status === "pending_approval" && v.review_lock && <Typography.Paragraph type="secondary" style={{ fontSize: 12 }} data-testid="review-lock">{v.review_lock}</Typography.Paragraph>}
            {v.subject && <Typography.Text strong>{v.subject}</Typography.Text>}
            <pre style={{ whiteSpace: "pre-wrap", background: "var(--pr-surface-muted)", padding: 10, borderRadius: 8 }}>{v.body}</pre>
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              Variables: {v.variables.join(", ") || "none"} · drafted by {v.author_name} {fmtDateTime(v.created_at)}
              {v.reviewer_name ? ` · ${v.status === "rejected" ? "rejected" : "reviewed"} by ${v.reviewer_name} ${fmtDateTime(v.reviewed_at)}${v.review_note ? `: ${v.review_note}` : ""}` : ""}
            </Typography.Text>
          </SectionCard>
        ))}
      </>}
      {newVersion && t && <TemplateForm code={t.code} channel={t.channel} onClose={() => setNewVersion(false)} />}
      <Modal open={rejecting !== null} title="Reject version" onCancel={() => setRejecting(null)} okText="Reject" okButtonProps={{ danger: true, disabled: !note.trim() }}
        onOk={() => rejecting !== null && act(rejecting, "reject", { note })}>
        <Input.TextArea rows={3} placeholder="Reason (required)" value={note} onChange={(e) => setNote(e.target.value)} />
      </Modal>
    </Drawer>
  );
}

// ---------------- consent ----------------
function Consents() {
  const me = useMe();
  const canEdit = atLeastLv(me.data?.hub_level, "member");
  const q = useQuery({ queryKey: ["comms-consents"], queryFn: () => api<{ items: Consent[] }>("/comms/consents") });
  const [editing, setEditing] = useState(false);
  return (
    <SectionCard flush title="Consent and opt-out" extra={canEdit && <Button icon={<MailOutlined />} onClick={() => setEditing(true)}>Record consent</Button>}>
      <Typography.Paragraph type="secondary" style={{ padding: "0 16px" }}>
        Checked before every send. E-mail and SMS go out unless the party or address opted out; WhatsApp needs a recorded opt-in.
      </Typography.Paragraph>
      {q.isError ? <ErrorState resource="consent" onRetry={() => void q.refetch()} /> :
        <Table<Consent> rowKey="id" size="middle" loading={q.isLoading} dataSource={q.data?.items} pagination={false} scroll={{ x: 800 }}
          locale={{ emptyText: <EmptyState compact title="No consent recorded" description="Nobody has opted out or in yet." /> }}
          columns={[
            { title: "Party / address", render: (_, r) => r.party_name || r.address || "—" },
            { title: "Channel", dataIndex: "channel", width: 110, render: chLabel },
            { title: "Status", dataIndex: "status", width: 130, render: (v) => <Status s={v} /> },
            { title: "Reason", dataIndex: "reason", render: (v) => v || "—" },
            { title: "Recorded by", dataIndex: "recorded_by", width: 180, render: (v, r) => `${v} (${r.source})` },
            { title: "When", dataIndex: "updated_at", width: 160, render: (v) => fmtDateTime(v) },
          ]} />}
      {editing && <ConsentForm onClose={() => setEditing(false)} />}
    </SectionCard>
  );
}

function ConsentForm({ onClose }: { onClose: () => void }) {
  const [form] = Form.useForm();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const save = async () => {
    const v = await form.validateFields();
    setBusy(true);
    try {
      await api("/comms/consents", { method: "PUT", body: { ...v, address: v.address || "" } });
      message.success("Consent recorded");
      qc.invalidateQueries({ queryKey: ["comms-consents"] });
      onClose();
    } catch (e) { message.error(errorText(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open title="Record consent" onCancel={onClose} onOk={save} okText="Save" confirmLoading={busy} destroyOnHidden>
      <Form form={form} layout="vertical" initialValues={{ channel: "email", status: "opted_out" }}>
        <Form.Item name="party_id" label="Party"><PartySelect onChange={(id) => form.setFieldValue("party_id", id)} /></Form.Item>
        <Form.Item name="address" label="Or one address" tooltip="Leave empty to cover every address of the party"><Input /></Form.Item>
        <Form.Item name="channel" label="Channel"><Select options={CHANNELS} /></Form.Item>
        <Form.Item name="status" label="Status"><Select options={[{ value: "opted_out", label: "Opted out" }, { value: "opted_in", label: "Opted in" }]} /></Form.Item>
        <Form.Item name="reason" label="Reason"><Input /></Form.Item>
      </Form>
    </Modal>
  );
}

// ---------------- channels ----------------
function Channels() {
  const q = useChannels();
  if (q.isError) return <ErrorState resource="channels" onRetry={() => void q.refetch()} />;
  const d = q.data;
  return (
    <SectionCard title="Channels">
      {d && <Descriptions size="small" column={1} bordered items={[
        ...Object.entries(d.channels).map(([k, v]) => ({ key: k, label: chLabel(k),
          children: <StatusTag status={v.label} tone={v.configured ? (v.provider === "outbox" ? "blue" : "green") : "slate"}>{v.label}</StatusTag> })),
        { key: "from", label: "E-mail sender", children: d.email_from },
        { key: "tm", label: "Test mode", children: d.test_mode ? <StatusTag status="on" tone="orange">On: allow-listed recipients only</StatusTag> : <StatusTag status="off" tone="green">Off</StatusTag> },
        { key: "al", label: "Test allow-list", children: d.allowlist.length ? d.allowlist.join(", ") : "empty (every recipient is refused)" },
        { key: "ma", label: "Attempts before failing", children: d.max_attempts },
      ]} />}
      <Typography.Paragraph type="secondary" style={{ marginTop: 12 }}>
        A channel without a provider is "not configured": sends on it are refused with that reason, never faked. The dev outbox writes
        messages to a folder on the server and reaches nobody. Real providers are set by the platform administrator.
      </Typography.Paragraph>
    </SectionCard>
  );
}

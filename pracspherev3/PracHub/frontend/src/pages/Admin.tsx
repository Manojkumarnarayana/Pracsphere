import StatusTag from "../components/ui/StatusTag";
import { CopyOutlined, PlusOutlined, ReloadOutlined, UserAddOutlined } from "@ant-design/icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, ColorPicker, DatePicker, Form, Input, InputNumber, Modal, Select, Space, Switch, Table, Tabs, Tag, Tooltip, Typography } from "antd";
import dayjs from "dayjs";
import { useState } from "react";
import { api, ApiError } from "../api/client";
import { HubUser, label, Level, Subscription, Tile } from "../api/types";
import { errorText, fmtDate, fmtDateTime, StatusDot, useMe } from "../components/common";
import PartySelect from "../components/PartySelect";
import SectionCard from "../components/ui/SectionCard";
import PageHeader from "../components/ui/PageHeader";
import PageContainer from "../components/layout/PageContainer";

const LEVELS: Level[] = ["viewer", "member", "manager", "admin"];
type AppRow = Tile & { manifest_url: string };

function useRun() {
  const qc = useQueryClient();
  const { message } = App.useApp();
  return async (fn: () => Promise<unknown>, ok?: string, keys: string[] = []) => {
    try {
      const r = await fn();
      if (ok) message.success(ok);
      keys.forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      return r;
    } catch (e) {
      message.error(errorText(e));
      if (e instanceof ApiError) keys.forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      return undefined;
    }
  };
}

function Users({ apps }: { apps: AppRow[] }) {
  const run = useRun();
  const { message } = App.useApp();
  const me = useMe();
  const q = useQuery({ queryKey: ["users"], queryFn: () => api<{ items: HubUser[]; pracauth_ok: boolean }>("/users") });
  const [inviting, setInviting] = useState(false);
  const [form] = Form.useForm();
  const keys = ["prachub", ...apps.map((a) => a.app_key).filter((k) => k !== "prachub")];
  const setLevel = async (u: HubUser, app: string, level: string | undefined) => {
    const r = await run(() => level ? api(`/users/${u.id}/access/${app}`, { method: "PUT", body: { level } }) : api(`/users/${u.id}/access/${app}`, { method: "DELETE" }),
      undefined, ["users", "subscriptions"]) as { state?: string; last_error?: string } | undefined;
    if (r?.state === "pending_sync" || r?.state === "revoking") message.warning(`Saved; PracSphere sign-in did not confirm yet and it will retry (${r.last_error})`);
  };
  return (
    <SectionCard extra={<Button type="primary" icon={<UserAddOutlined />} onClick={() => setInviting(true)}>Invite</Button>}>
      <Typography.Paragraph type="secondary">Access is stored in PracSphere sign-in (PracAuth) as one level per app. A seat is used for every person with access to an app.</Typography.Paragraph>
      {q.data && !q.data.pracauth_ok && <Alert type="warning" showIcon style={{ marginBottom: 12 }}
        title="PracSphere sign-in is unreachable: showing PracHub's own records, which may be out of date." />}
      <Table<HubUser> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} scroll={{ x: 300 + keys.length * 150 }} pagination={false}
        columns={[
          { title: "Person", fixed: "left", width: 240, render: (_, u) => <><div>{u.display_name} {!u.is_active && <StatusTag tone="red">Disabled</StatusTag>}</div>
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>{u.email}{u.last_seen_at ? ` · seen ${fmtDate(u.last_seen_at)}` : " · not signed in yet"}</Typography.Text></> },
          ...keys.map((k) => ({
            title: k, key: k, width: 150, render: (_: unknown, u: HubUser) => {
              const a = u.access.find((x) => x.app_key === k);
              const live = u.pracauth_levels?.[k];
              const cur = k === "prachub" ? (live ?? (u.hub_level !== "none" ? u.hub_level : undefined) ?? a?.level) : (a?.level ?? live ?? undefined);
              const drift = u.drift?.[k];
              return <Space size={4}>
                <Select size="small" allowClear placeholder="No access" style={{ width: 110 }} value={cur} onChange={(v) => setLevel(u, k, v)}
                  disabled={u.id === me.data?.id && k === "prachub"} options={LEVELS.map((l) => ({ value: l, label: label(l) }))} />
                {a && a.state !== "active" && <Tooltip title={a.last_error}><span><StatusTag tone="orange">{label(a.state)}</StatusTag></span></Tooltip>}
                {drift && (!a || a.state === "active") && <Tooltip title={`PracSphere sign-in holds ${drift.pracauth ? label(drift.pracauth) : "no access"}; PracHub has ${drift.prachub ? label(drift.prachub) : "no access"}. Choose the level again to fix it.`}>
                  <StatusTag tone="red">Out of sync</StatusTag></Tooltip>}
              </Space>;
            },
          })),
          { title: "", width: 100, fixed: "right", render: (_, u) => u.id !== me.data?.id && <Button size="small" type="link" danger={u.is_active}
            onClick={() => run(() => api(`/users/${u.id}/${u.is_active ? "disable" : "enable"}`, { method: "POST" }), u.is_active ? "Disabled" : "Enabled", ["users"])}>
            {u.is_active ? "Disable" : "Enable"}</Button> },
        ]} />
      <Modal open={inviting} title="Invite a person" onCancel={() => setInviting(false)} destroyOnHidden
        onOk={async () => {
          const v = await form.validateFields();
          const access = Object.entries(v.access || {}).filter(([, l]) => l).map(([app_key, level]) => ({ app_key, level }));
          const r = await run(() => api("/users/invite", { method: "POST", body: { email: v.email, display_name: v.display_name, access } }), "Invitation sent", ["users"]);
          if (r) setInviting(false);
        }}>
        <Form form={form} layout="vertical" preserve={false}>
          <Form.Item name="email" label="E-mail" rules={[{ required: true, type: "email" }]}><Input /></Form.Item>
          <Form.Item name="display_name" label="Name" rules={[{ required: true, whitespace: true }]}><Input /></Form.Item>
          {keys.map((k) => <Form.Item key={k} name={["access", k]} label={k} style={{ marginBottom: 8 }}>
            <Select allowClear placeholder="No access" options={LEVELS.map((l) => ({ value: l, label: label(l) }))} /></Form.Item>)}
        </Form>
      </Modal>
    </SectionCard>
  );
}

function Subscriptions({ apps, platform }: { apps: AppRow[]; platform: boolean }) {
  const run = useRun();
  const q = useQuery({ queryKey: ["subscriptions"], queryFn: () => api<{ items: Subscription[] }>("/subscriptions") });
  const [edit, setEdit] = useState<Subscription | "new" | null>(null);
  const [form] = Form.useForm();
  const save = async () => {
    const v = await form.validateFields();
    const body = { ...v, valid_from: v.valid_from?.format("YYYY-MM-DD"), valid_to: v.valid_to ? v.valid_to.format("YYYY-MM-DD") : null };
    const r = edit === "new" ? await run(() => api("/subscriptions", { method: "POST", body }), "Created", ["subscriptions", "catalogue"])
      : await run(() => api(`/subscriptions/${(edit as Subscription).id}`, { method: "PATCH", body: { plan: v.plan, seats: v.seats ?? null, valid_to: body.valid_to, is_trial: v.is_trial, grace_days: v.grace_days, notes: v.notes } }), "Saved", ["subscriptions", "catalogue"]);
    if (r) setEdit(null);
  };
  return (
    <SectionCard extra={platform && <Button icon={<PlusOutlined />} onClick={() => setEdit("new")}>Add subscription</Button>}>
      {!platform && <Alert type="info" showIcon style={{ marginBottom: 12 }} title="Subscriptions are set up by the PracSphere platform administrator." />}
      <Table<Subscription> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        onRow={(s) => ({ onClick: () => platform && setEdit(s), style: platform ? { cursor: "pointer" } : undefined })}
        columns={[{ title: "App", dataIndex: "app_key" }, { title: "Plan", dataIndex: "plan", render: label },
          { title: "Seats", render: (_, s) => `${s.seats_used} / ${s.seats ?? "unlimited"}` },
          { title: "Valid", render: (_, s) => `${fmtDate(s.valid_from)} – ${s.valid_to ? fmtDate(s.valid_to) : "open"}` },
          { title: "", render: (_, s) => <>{s.active ? <StatusTag tone="green">Active</StatusTag> : <StatusTag tone="slate">Inactive</StatusTag>}{s.is_trial && <StatusTag tone="orange">Trial</StatusTag>}</> }]} />
      <Modal open={!!edit} title={edit === "new" ? "Add subscription" : "Edit subscription"} onOk={save} onCancel={() => setEdit(null)} destroyOnHidden>
        <Form form={form} layout="vertical" preserve={false} initialValues={edit && edit !== "new" ? { plan: edit.plan, seats: edit.seats, is_trial: edit.is_trial, grace_days: edit.grace_days, notes: edit.notes,
            valid_to: edit.valid_to ? dayjs(edit.valid_to) : null } : { plan: "standard", grace_days: 7 }}>
          {edit === "new" && <Form.Item name="app_key" label="App" rules={[{ required: true }]}><Select options={apps.filter((a) => a.app_key !== "prachub").map((a) => ({ value: a.app_key, label: a.name }))} /></Form.Item>}
          <Form.Item name="plan" label="Plan"><Select options={["free", "standard", "pro", "enterprise", "custom"].map((p) => ({ value: p, label: label(p) }))} /></Form.Item>
          <Form.Item name="seats" label="Seats (empty = unlimited)"><InputNumber min={1} style={{ width: "100%" }} /></Form.Item>
          {edit === "new" && <Form.Item name="valid_from" label="Valid from"><DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} /></Form.Item>}
          <Form.Item name="valid_to" label="Valid to (empty = open)"><DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} /></Form.Item>
          <Form.Item name="grace_days" label="Grace days after expiry"><InputNumber min={0} max={90} /></Form.Item>
          <Form.Item name="is_trial" label="Trial" valuePropName="checked"><Switch /></Form.Item>
          <Form.Item name="notes" label="Notes"><Input.TextArea /></Form.Item>
        </Form>
      </Modal>
    </SectionCard>
  );
}

function Apps({ q, platform }: { q: ReturnType<typeof useQuery<{ items: AppRow[] }>>; platform: boolean }) {
  const run = useRun();
  const [url, setUrl] = useState("");
  return (
    <SectionCard extra={platform && <Space.Compact>
      <Input placeholder="https://app.example/api/manifest" value={url} onChange={(e) => setUrl(e.target.value)} style={{ width: 340 }} />
      <Button type="primary" disabled={!url} onClick={async () => { if (await run(() => api("/apps", { method: "POST", body: { manifest_url: url } }), "Registered", ["apps", "catalogue"])) setUrl(""); }}>Register app</Button>
    </Space.Compact>}>
      <Table<AppRow> rowKey="app_key" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false}
        columns={[
          { title: "App", render: (_, a) => <Space><StatusDot status={a.status} /><b>{a.name}</b><Typography.Text code>{a.app_key}</Typography.Text></Space> },
          { title: "Web", dataIndex: "web_url", render: (v) => <a href={v}>{v}</a> },
          { title: "Version", dataIndex: "version" },
          { title: "Checked", dataIndex: "last_checked_at", render: fmtDateTime },
          { title: "", width: 260, render: (_, a) => <Space>
            <Button size="small" icon={<ReloadOutlined />} onClick={() => run(() => api(`/apps/${a.app_key}/check`, { method: "POST" }), "Checked", ["apps"])}>Check</Button>
            {platform && <Button size="small" onClick={() => run(() => api(`/apps/${a.app_key}/refresh`, { method: "POST" }), "Manifest refreshed", ["apps", "catalogue"])}>Refresh</Button>}
            {platform && <Switch size="small" checked={a.enabled} onChange={(v) => run(() => api(`/apps/${a.app_key}?enabled=${v}`, { method: "PATCH" }), undefined, ["apps", "catalogue"])} />}
          </Space> },
        ]} />
    </SectionCard>
  );
}

function ServiceKeys() {
  const run = useRun();
  const q = useQuery({ queryKey: ["svc"], queryFn: () => api<{ items: { id: string; app_key: string; name: string; key_hint: string; scopes: string[]; active: boolean; last_used_at: string | null }[] }>("/admin/service-clients") });
  const wh = useQuery({ queryKey: ["webhooks"], queryFn: () => api<{ items: { id: string; app_key: string; url: string; event_types: string[] }[] }>("/admin/webhooks") });
  const [mk, setMk] = useState<"key" | "hook" | null>(null);
  const [shown, setShown] = useState<string | null>(null);
  const [form] = Form.useForm();
  return (
    <>
      <SectionCard title="Service keys (other apps calling PracHub)" extra={<Button icon={<PlusOutlined />} onClick={() => setMk("key")}>New key</Button>}>
        <Table rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items} pagination={false} columns={[
          { title: "App", dataIndex: "app_key" }, { title: "Name", dataIndex: "name" }, { title: "Key", dataIndex: "key_hint", render: (v) => <code>psk_{v}…</code> },
          { title: "Scopes", dataIndex: "scopes", render: (s: string[]) => s.map((x) => <Tag key={x}>{x}</Tag>) },
          { title: "Last used", dataIndex: "last_used_at", render: fmtDateTime },
          { title: "", render: (_, r) => r.active ? <Button size="small" type="link" danger onClick={() => run(() => api(`/admin/service-clients/${r.id}`, { method: "DELETE" }), "Revoked", ["svc"])}>Revoke</Button> : <StatusTag tone="red">Revoked</StatusTag> },
        ]} />
      </SectionCard>
      <SectionCard style={{ marginTop: 16 }} title="Webhooks (PracHub pushing party changes to apps)" extra={<Button icon={<PlusOutlined />} onClick={() => setMk("hook")}>New webhook</Button>}>
        <Table rowKey="id" size="small" loading={wh.isLoading} dataSource={wh.data?.items} pagination={false} columns={[
          { title: "App", dataIndex: "app_key" }, { title: "URL", dataIndex: "url" },
          { title: "Events", dataIndex: "event_types", render: (s: string[]) => s.map((x) => <Tag key={x}>{x}*</Tag>) },
          { title: "", render: (_, r) => <Button size="small" type="link" danger onClick={() => run(() => api(`/admin/webhooks/${r.id}`, { method: "DELETE" }), "Removed", ["webhooks"])}>Remove</Button> },
        ]} />
      </SectionCard>
      <Modal open={!!mk} title={mk === "key" ? "New service key" : "New webhook"} onCancel={() => setMk(null)} destroyOnHidden
        onOk={async () => {
          const v = await form.validateFields();
          if (mk === "key") {
            const r = await run(() => api<{ key: string }>("/admin/service-clients", { method: "POST", body: v }), undefined, ["svc"]) as { key: string } | undefined;
            if (r) { setShown(r.key); setMk(null); }
          } else if (await run(() => api("/admin/webhooks", { method: "POST", body: { ...v, event_types: v.event_types || ["party."] } }), "Added", ["webhooks"])) setMk(null);
        }}>
        <Form form={form} layout="vertical" preserve={false}>
          <Form.Item name="app_key" label="App key" rules={[{ required: true }]}><Input placeholder="pracdraftdesk" /></Form.Item>
          {mk === "key" ? <>
            <Form.Item name="name" label="Name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item name="scopes" label="Scopes" rules={[{ required: true }]}><Select mode="multiple" options={["parties:read", "parties:write", "events:write", "search:read", "engagements:read", "engagements:write", "notices:read", "notices:write"].map((s) => ({ value: s, label: s }))} /></Form.Item>
          </> : <>
            <Form.Item name="url" label="URL" rules={[{ required: true }]}><Input placeholder="https://draft.db2.in/api/events/party" /></Form.Item>
            <Form.Item name="event_types" label="Event prefixes"><Select mode="tags" placeholder="party." /></Form.Item>
            <Form.Item name="key" label="Key the app expects (X-Prac-Service-Key)" rules={[{ required: true, min: 8 }]}><Input.Password /></Form.Item>
          </>}
        </Form>
      </Modal>
      <Modal open={!!shown} title="Copy the key now" footer={null} onCancel={() => setShown(null)}>
        <Alert type="warning" showIcon title="This key is shown only once." style={{ marginBottom: 12 }} />
        <Space.Compact style={{ width: "100%" }}><Input readOnly value={shown || ""} /><Button icon={<CopyOutlined />} onClick={() => navigator.clipboard?.writeText(shown || "")} /></Space.Compact>
      </Modal>
    </>
  );
}

function Branding() {
  const run = useRun();
  const q = useQuery({ queryKey: ["branding"], queryFn: () => api<Record<string, string | null>>("/admin/branding") });
  const [form] = Form.useForm();
  if (q.isLoading) return null;
  return (
    <SectionCard style={{ maxWidth: 620 }}>
      <Form form={form} layout="vertical" initialValues={q.data || {}}
        onFinish={(v) => run(() => api("/admin/branding", { method: "PUT", body: { ...v, primary_color: typeof v.primary_color === "string" ? v.primary_color : v.primary_color?.toHexString?.() || "#1f4e79" } }), "Saved", ["branding"])}>
        <Form.Item name="firm_name" label="Firm name"><Input /></Form.Item>
        <Form.Item name="logo_url" label="Logo URL"><Input /></Form.Item>
        <Form.Item name="primary_color" label="Primary colour"><ColorPicker format="hex" disabledAlpha /></Form.Item>
        <Form.Item name="support_email" label="Support e-mail"><Input /></Form.Item>
        <Form.Item name="support_phone" label="Support phone"><Input /></Form.Item>
        <Form.Item name="firm_party_id" label="The firm as a party (its PAN, GSTIN and addresses are reused by other apps)">
          <PartySelect value={form.getFieldValue("firm_party_id") || undefined} onChange={(id) => form.setFieldValue("firm_party_id", id || null)} />
        </Form.Item>
        <Button type="primary" htmlType="submit">Save</Button>
      </Form>
    </SectionCard>
  );
}

export default function Admin() {
  const me = useMe();
  const apps = useQuery({ queryKey: ["apps"], queryFn: () => api<{ items: AppRow[] }>("/apps") });
  const platform = !!me.data?.platform_admin;
  return (
    <PageContainer>
      <PageHeader title="Administration" />
      <Tabs items={[
        { key: "users", label: "People and access", children: <Users apps={apps.data?.items || []} /> },
        { key: "subs", label: "Subscriptions", children: <Subscriptions apps={apps.data?.items || []} platform={platform} /> },
        { key: "apps", label: "Apps", children: <Apps q={apps} platform={platform} /> },
        { key: "branding", label: "Branding", children: <Branding /> },
        ...(platform ? [{ key: "keys", label: "Service keys and webhooks", children: <ServiceKeys /> }] : []),
      ]} />
    </PageContainer>
  );
}

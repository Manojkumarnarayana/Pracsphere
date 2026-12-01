import { DeleteOutlined, PlusOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App as AntApp, Button, Drawer, Form, Popconfirm, Space, Tabs } from "antd";
import { useEffect, useMemo, useState } from "react";

import { api, ApiError } from "../../api/client";
import { atLeast, useAuth } from "../../auth";
import { DataTable, EmptyState, ErrorState, LoadingState, SectionCard, StatusTag, FormJson, str } from "../../components/ui";
import { money } from "../../payroll";
import { cellText, fromForm, SettingField, toForm, type Field, type FormSpec, type ListSpec } from "./fields";
import { importRows } from "../../payrollJson";

type Rec = Record<string, unknown> & { id: string };
const onErr = (message: { error: (s: string) => void }) => (e: ApiError) => message.error(e.message);

function FieldGrid({ fields, disabled }: { fields: Field[]; disabled?: boolean }) {
  const wide = (f: Field) => ["textarea", "radio", "checkbox", "readonly"].includes(f.type) || f.multiple;
  return (
    <div className="pr-grid pr-grid--2" style={{ rowGap: 0 }}>
      {fields.map((f) => (
        <div key={f.key} style={wide(f) ? { gridColumn: "1 / -1" } : undefined}><SettingField field={f} disabled={disabled} /></div>
      ))}
    </div>
  );
}

/** A Zoho settings form page (one set of values per firm), with tabs where Zoho has them. */
export function FormPage({ pageKey, spec }: { pageKey: string; spec: FormSpec }) {
  const { user } = useAuth();
  const canEdit = atLeast(user, "admin");
  const qc = useQueryClient();
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const all = useMemo(() => spec.tabs ? Object.values(spec.tabs).flatMap((t) => t.fields) : spec.fields ?? [], [spec]);
  const q = useQuery({ queryKey: ["settings-page", pageKey], queryFn: () => api<{ values: Record<string, unknown> }>(`/settings/pages/${pageKey}`) });
  const slabs = useQuery({ queryKey: ["settings"], queryFn: () => api<{ pt_slabs: { from: string; to: string | null; tax: string }[] }>("/settings"), enabled: pageKey === "statutory" });
  useEffect(() => { if (q.data) { form.resetFields(); form.setFieldsValue(toForm(all, q.data.values)); } }, [q.data, form, all]);
  const save = useMutation({
    mutationFn: (v: Record<string, unknown>) => api<{ values: Record<string, unknown> }>(`/settings/pages/${pageKey}`, { method: "PUT", body: fromForm(all, v) }),
    onSuccess: (r) => { qc.setQueryData(["settings-page", pageKey], r); qc.invalidateQueries({ queryKey: ["settings"] }); qc.invalidateQueries({ queryKey: ["employees"] }); message.success(`${spec.title} saved`); },
    onError: onErr(message),
  });
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.isError) return <ErrorState resource={spec.title} status={(q.error as ApiError).status} onRetry={() => void q.refetch()} />;
  const footer = canEdit
    ? <div style={{ display: "flex", justifyContent: "flex-end" }}><Button type="primary" htmlType="submit" loading={save.isPending}>Save</Button></div>
    : <div style={{ color: "var(--pr-text-muted)", fontSize: 12 }}>Only admins can change settings.</div>;
  return (
    <Form form={form} layout="vertical" onFinish={(v) => save.mutate(v)}>
      <FormJson form={form} kind="payroll-settings-page" />
      {spec.tabs ? (
        <Tabs items={Object.entries(spec.tabs).map(([k, t]) => ({
          key: k, label: t.title, forceRender: true,
          children: (
            <SectionCard>
              <FieldGrid fields={t.fields} disabled={!canEdit} />
              {pageKey === "statutory" && k === "pt" && (
                // the state's slab schedule: a handful of fixed rows in slab order (DESIGN.md section 6 exceptions)
                <DataTable size="small" pagination={false} rowKey="from" dataSource={slabs.data?.pt_slabs ?? []} style={{ marginTop: 8 }} sortable={false} filterable={false} exportable={false}
                  columns={[{ title: "Monthly gross from", dataIndex: "from", render: money }, { title: "To", dataIndex: "to", render: (v) => (v ? money(v) : "and above") },
                    { title: "Monthly tax", dataIndex: "tax", align: "right", render: money }]} />
              )}
            </SectionCard>
          ),
        }))} />
      ) : (
        <SectionCard><FieldGrid fields={spec.fields ?? []} disabled={!canEdit} /></SectionCard>
      )}
      <div style={{ marginTop: 16 }}>{footer}</div>
    </Form>
  );
}

function RecordDrawer({ listKey, spec, record, preset, open, onClose }: { listKey: string; spec: ListSpec; record: Rec | null; preset?: Record<string, unknown>; open: boolean; onClose: () => void }) {
  const [form] = Form.useForm();
  const qc = useQueryClient();
  const { message } = AntApp.useApp();
  const { user } = useAuth();
  const canEdit = atLeast(user, "admin");
  useEffect(() => {
    if (!open) return;
    form.resetFields();
    const defaults = Object.fromEntries(spec.fields.filter((f) => f.default !== undefined).map((f) => [f.key, f.default]));
    form.setFieldsValue(toForm(spec.fields, record ?? { ...defaults, ...preset }));
  }, [open, record, preset, form, spec]);
  const save = useMutation({
    mutationFn: (v: Record<string, unknown>) => api<Rec>(record ? `/settings/lists/${listKey}/${record.id}` : `/settings/lists/${listKey}`,
      { method: record ? "PUT" : "POST", body: fromForm(spec.fields, v) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["settings-list", listKey] }); qc.invalidateQueries({ queryKey: ["components"] }); message.success("Saved"); onClose(); },
    onError: onErr(message),
  });
  return (
    <Drawer open={open} onClose={onClose} size={640} title={record ? `Edit - ${spec.title}` : spec.add ?? `New - ${spec.title}`} destroyOnHidden
      extra={canEdit && <Space><Button onClick={onClose}>Cancel</Button><Button type="primary" loading={save.isPending} onClick={() => form.submit()}>Save</Button></Space>}>
      <Form form={form} layout="vertical" onFinish={(v) => save.mutate(v)}>
        <FormJson form={form} kind="payroll-list-record" />
        {spec.fields.map((f) => <SettingField key={f.key} field={f} disabled={!canEdit} />)}
      </Form>
    </Drawer>
  );
}

/** A Zoho settings list (work locations, departments, templates, rules ...). */
export function ListPage({ listKey, spec, filter, preset, hiddenColumns = [] }: { listKey: string; spec: ListSpec; filter?: (r: Rec) => boolean; preset?: Record<string, unknown>; hiddenColumns?: string[] }) {
  const { user } = useAuth();
  const canEdit = atLeast(user, "admin");
  const qc = useQueryClient();
  const { message } = AntApp.useApp();
  const q = useQuery({ queryKey: ["settings-list", listKey], queryFn: () => api<Rec[]>(`/settings/lists/${listKey}`) });
  const [editing, setEditing] = useState<Rec | null>(null);
  const [open, setOpen] = useState(false);
  const del = useMutation({
    mutationFn: (id: string) => api(`/settings/lists/${listKey}/${id}`, { method: "DELETE" }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["settings-list", listKey] }); qc.invalidateQueries({ queryKey: ["components"] }); message.success("Deleted"); },
    onError: onErr(message),
  });
  const byKey = Object.fromEntries(spec.fields.map((f) => [f.key, f]));
  const rows = (q.data ?? []).filter(filter ?? (() => true));
  const cols = spec.columns.filter((c) => !hiddenColumns.includes(c));
  return (
    <SectionCard flush extra={canEdit && spec.add && <Button type="primary" size="small" icon={<PlusOutlined />} onClick={() => { setEditing(null); setOpen(true); }}>{spec.add}</Button>}>
      {q.isError ? <ErrorState resource={spec.title} status={(q.error as ApiError).status} onRetry={() => void q.refetch()} /> : (
        <DataTable<Rec> size="small" rowKey="id" loading={q.isLoading} dataSource={rows} pagination={{ pageSize: 50, hideOnSinglePage: true }}
          onRow={(r) => ({ onClick: () => { setEditing(r); setOpen(true); }, style: { cursor: "pointer" } })}
          locale={{ emptyText: <EmptyState compact title={`No ${spec.title.toLowerCase()} yet`} description={spec.add ? `Use "${spec.add}" to add one.` : undefined} /> }}
          columns={[
            ...cols.map((c) => ({
              title: byKey[c]?.label ?? c, dataIndex: c, key: c,
              render: (v: unknown) => c === "active" || c === "status"
                ? <StatusTag status={typeof v === "boolean" ? (v ? "active" : "inactive") : String(v ?? "")} />
                : cellText(byKey[c], v),
            })),
            ...(canEdit ? [{
              title: "", key: "x", width: 44, render: (_: unknown, r: Rec) => (
                <span onClick={(e) => e.stopPropagation()}>
                  <Popconfirm title="Delete this?" okText="Delete" onConfirm={() => del.mutate(r.id)}>
                    <Button size="small" type="text" icon={<DeleteOutlined />} aria-label="Delete" />
                  </Popconfirm>
                </span>
              ),
            }] : []),
          ]}
          jsonKind={`payroll-${listKey}`} jsonImport={canEdit ? { onImport: (got) => importRows(got, spec.title.toLowerCase(), `/settings/lists/${listKey}`, { key: (r) => str(r.name ?? r.code ?? r.title), have: (q.data ?? []).map((r) => str(r.name ?? r.code ?? r.title)) }).finally(() => void qc.invalidateQueries()) } : undefined} />
      )}
      <RecordDrawer listKey={listKey} spec={spec} record={editing} preset={preset} open={open} onClose={() => setOpen(false)} />
    </SectionCard>
  );
}

/** Settings > Salary Components: Earnings, Deductions, Benefits, Reimbursements, as in Zoho. */
export function ComponentsPage({ spec }: { spec: ListSpec }) {
  const kinds = [["earning", "Earnings"], ["deduction", "Deductions"], ["benefit", "Benefits"], ["reimbursement", "Reimbursements"]] as const;
  const hide: Record<string, string[]> = { earning: ["kind"], deduction: ["kind", "pay_type", "calc", "epf", "esi"], benefit: ["kind", "pay_type", "calc", "epf", "esi"], reimbursement: ["kind", "pay_type", "calc", "epf", "esi"] };
  return (
    <Tabs items={kinds.map(([k, label]) => ({
      key: k, label,
      children: <ListPage listKey="salary_components" spec={{ ...spec, add: `New ${label.slice(0, -1).toLowerCase()}` }}
        filter={(r) => r.kind === k} preset={{ kind: k }} hiddenColumns={hide[k]} />,
    }))} />
  );
}

export function UsersPage() {
  const q = useQuery({ queryKey: ["settings-users"], queryFn: () => api<{ id: string; name: string; email: string; level: string; active: boolean; last_seen_at: string | null }[]>("/settings/users") });
  return (
    <SectionCard flush extra={<span style={{ color: "var(--pr-text-muted)", fontSize: 12 }}>Invite people and set their access in PracHub (PracAuth grants).</span>}>
      {q.isError ? <ErrorState resource="users" status={(q.error as ApiError).status} /> : (
        <DataTable size="small" rowKey="id" loading={q.isLoading} dataSource={q.data ?? []} pagination={false}
          columns={[{ title: "User", dataIndex: "name" }, { title: "Email", dataIndex: "email" },
            { title: "Role", dataIndex: "level", render: (l: string) => l[0].toUpperCase() + l.slice(1) },
            { title: "Status", dataIndex: "active", render: (a: boolean) => <StatusTag status={a ? "active" : "inactive"} /> },
            { title: "Last seen", dataIndex: "last_seen_at", render: (v: string | null) => (v ? v.slice(0, 10).split("-").reverse().join("-") : "-") }]} />
      )}
    </SectionCard>
  );
}

export function LogsPage() {
  const q = useQuery({ queryKey: ["settings-logs"], queryFn: () => api<{ ts: string; actor: string; action: string; entity: string; label: string; summary: string }[]>("/settings/workflow-logs") });
  if (q.isLoading) return <LoadingState />;
  return (
    <SectionCard flush>
      {q.isError ? <ErrorState resource="logs" status={(q.error as ApiError).status} /> : (
        <DataTable size="small" rowKey={(r) => r.ts + r.action} dataSource={q.data ?? []} pagination={{ pageSize: 50, hideOnSinglePage: true }}
          locale={{ emptyText: <EmptyState compact title="No settings changes yet" /> }}
          columns={[{ title: "When", dataIndex: "ts", render: (v: string) => `${v.slice(0, 10).split("-").reverse().join("-")} ${v.slice(11, 16)}` },
            { title: "By", dataIndex: "actor" }, { title: "Action", dataIndex: "action", render: (a: string) => a.replace("settings.", "").replace(/_/g, " ") },
            { title: "Where", dataIndex: "entity", render: (e: string) => e.replace(/_/g, " ") }, { title: "What", dataIndex: "label" }, { title: "Fields", dataIndex: "summary" }]} />
      )}
    </SectionCard>
  );
}

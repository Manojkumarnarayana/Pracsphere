import { PlusOutlined, TeamOutlined, UserOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Form, Input, Modal, Select, Space, Spin, Tooltip, Typography } from "antd";
import dayjs from "dayjs";
import { CSSProperties, ReactNode, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { atLeast, LEVELS, useAuth } from "../auth";

export type Level = (typeof LEVELS)[number];
export type Party = { party_id: string; name: string; entity_type?: string; primary_identifier?: string };
export type Employee = { employee_id: string; name: string; designation?: string; icai_membership_no?: string };
export type Page<T> = { items: T[]; total: number; page: number; limit: number };

import { label, qs } from "../lib/format";
import type { Tone } from "../app/theme";
import SuiteTag, { statusTone } from "./ui/StatusTag";
import PageHeader from "./ui/PageHeader";

export { label, qs };
export const fmtDate = (d?: string | null) => (d ? dayjs(d).format("DD-MM-YYYY") : "—");
export const fmtTime = (d?: string | null) => (d ? dayjs(d).format("DD-MM-YYYY HH:mm") : "—");
export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : e instanceof Error ? e.message : "Something went wrong");
export const errorCode = (e: unknown) => (e instanceof ApiError ? e.code : undefined);

export function useCan(min: Level) {
  const { user } = useAuth();
  return atLeast(user, min);
}

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: () => api<{ id: string; employee_id: string; level: Level; display_name: string; pracauth_user_id?: string }>("/me"),
    staleTime: 300_000 });
}

export interface Meta {
  audit_types: string[]; engagement_statuses: string[]; opinions: string[]; team_roles: string[]; deliverable_types: string[];
  notice_statuses: string[]; notice_authorities: string[]; dsc_custody: string[];
  financial_year: string; today: string;
}
export function useMeta() {
  return useQuery({ queryKey: ["meta"], queryFn: () => api<Meta>("/meta"), staleTime: 3600_000 });
}
export const opts = (xs?: string[]) => (xs || []).map((x) => ({ value: x, label: label(x) }));

/** Mutation that shows the backend's message on failure and refreshes the given query keys on success. */
export function useAct<T = any>(fn: (v: any) => Promise<T>, invalidate: unknown[][], ok?: string) {
  const qc = useQueryClient();
  const { message } = App.useApp();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => { invalidate.forEach((k) => qc.invalidateQueries({ queryKey: k })); if (ok) message.success(ok); },
    onError: (e) => message.error(errorText(e)),
  });
}

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  return <Alert type="error" showIcon style={{ marginBottom: 12 }} title={errorText(error)}
    description={errorCode(error) === "hub_unavailable" ? "PracHub is unreachable; the names shown may be from the last snapshot." : undefined} />;
}

export function PageHead({ title, sub, extra }: { title: ReactNode; sub?: ReactNode; extra?: ReactNode }) {
  return <PageHeader title={title} subtitle={sub} actions={extra} />;
}

const LEVEL_TONE: Record<string, Tone> = {
  overdue: "red", expired: "red", due_today: "red", due_3d: "orange", "7d": "orange", due_7d: "orange", "15d": "orange", "30d": "blue",
  "90d": "blue", ok: "slate", none: "slate", done: "green", critical: "purple", high: "red", medium: "orange", low: "green",
};
const LEVEL_TEXT: Record<string, string> = {
  overdue: "Overdue", expired: "Expired", due_today: "Due today", due_3d: "Due in 3 days", due_7d: "Due in 7 days", "7d": "≤ 7 days",
  "15d": "≤ 15 days", "30d": "≤ 30 days", "90d": "≤ 90 days", ok: "On track", none: "Closed", done: "Done",
};
export function DueBadge({ level, date }: { level?: string | null; date?: string | null }) {
  if (!level) return date ? <span>{fmtDate(date)}</span> : <span>—</span>;
  const tag = <SuiteTag tone={LEVEL_TONE[level] ?? "slate"}>{LEVEL_TEXT[level] || label(level)}</SuiteTag>;
  return date ? <Space size={6}><span>{fmtDate(date)}</span>{level !== "ok" && level !== "none" && tag}</Space> : tag;
}
export const RiskTag = ({ level, score }: { level: string; score?: number }) => (
  <SuiteTag tone={LEVEL_TONE[level] ?? "slate"}>{label(level)}{score !== undefined ? ` · ${score}` : ""}</SuiteTag>
);

/** Audit-specific states; anything else falls back to the suite `statusTone`. */
const STATUS_TONE: Record<string, Tone> = {
  planning: "slate", fieldwork: "orange", review: "orange", signed_off: "blue", issued: "green", closed: "slate",
  on_hold: "orange", cancelled: "slate", draft: "slate", prepared: "orange", reviewed: "blue", cleared: "green",
  open: "orange", resolved: "green", accepted: "blue", received: "blue", under_review: "orange", reply_drafted: "orange",
  reply_filed: "blue", hearing_scheduled: "blue", adjourned: "orange", proposed: "blue", effective: "green", resigned: "slate",
  removed: "slate", completed: "green", published: "green", archived: "slate", active: "green", revoked: "red", lost: "red",
  registered: "green", objected: "orange", opposed: "red", abandoned: "slate", refused: "red",
};
export const StatusTag = ({ s }: { s?: string | null }) => (s ? <SuiteTag tone={STATUS_TONE[s] ?? statusTone(s)}>{label(s)}</SuiteTag> : null);

export function PartyLink({ p, id }: { p?: Party | null; id?: string | null }) {
  const pid = p?.party_id || id;
  if (!pid) return <span>—</span>;
  return (
    <Link to={`/parties/${pid}`}>
      {p?.name || pid}
      {p?.primary_identifier && <Typography.Text type="secondary" style={{ fontSize: 12, marginLeft: 6 }}>{p.primary_identifier}</Typography.Text>}
    </Link>
  );
}

const ENTITY_TYPES = ["individual", "huf", "sole_proprietorship", "partnership_firm", "llp", "company", "trust", "society",
  "cooperative_society", "aop_boi", "government_body"];

/** Searches the PracHub party master through this app's API (INT-HUB-01); "New" creates the party in PracHub. */
export function PartyPicker({ value, onChange, placeholder }: { value?: Party | null; onChange: (p: Party | null) => void; placeholder?: string }) {
  const { message } = App.useApp();
  const [items, setItems] = useState<Party[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();
  const timer = useRef<number>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const search = (q: string) => {
    window.clearTimeout(timer.current);
    if (!q.trim()) return;
    timer.current = window.setTimeout(async () => {
      setLoading(true);
      setErr(null);
      try { setItems((await api<{ items: Party[] }>(`/parties/search?q=${encodeURIComponent(q)}`)).items); }
      catch (e) { setErr(errorText(e)); setItems([]); }
      finally { setLoading(false); }
    }, 250);
  };
  const create = async () => {
    const v = await form.validateFields();
    try {
      const p = await api<Party>("/parties", { method: "POST", body: { entity_type: v.entity_type, display_name: v.name,
        identifiers: v.identifier ? [{ type: v.identifier_type, value: String(v.identifier).toUpperCase() }] : [] } });
      onChange(p);
      setCreating(false);
      form.resetFields();
      message.success("Party created in PracHub");
    } catch (e) { message.error(errorText(e)); }
  };
  const list = value && !items.some((o) => o.party_id === value.party_id) ? [value, ...items] : items;
  return (
    <>
      <Space.Compact style={{ width: "100%" }}>
        <Select showSearch allowClear filterOption={false} style={{ width: "100%" }} placeholder={placeholder || "Search PracHub by name, PAN, CIN…"}
          value={value?.party_id} onSearch={search} onClear={() => onChange(null)} data-testid="party-picker"
          notFoundContent={loading ? <Spin size="small" /> : err ? <Typography.Text type="danger">{err}</Typography.Text> : "Type to search PracHub"}
          onChange={(id) => onChange(list.find((o) => o.party_id === id) || null)}
          options={list.map((p) => ({ value: p.party_id, label: <span><TeamOutlined /> {p.name} <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            {[label(p.entity_type), p.primary_identifier].filter(Boolean).join(" · ")}</Typography.Text></span> }))} />
        <Tooltip title="Create in PracHub"><Button icon={<PlusOutlined />} onClick={() => setCreating(true)} /></Tooltip>
      </Space.Compact>
      <Modal title="New party in PracHub" open={creating} onOk={create} onCancel={() => setCreating(false)} okText="Create" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ entity_type: "company", identifier_type: "PAN" }}>
          <Form.Item name="entity_type" label="Type" rules={[{ required: true }]}><Select options={opts(ENTITY_TYPES)} /></Form.Item>
          <Form.Item name="name" label="Name" rules={[{ required: true, max: 200 }]}><Input /></Form.Item>
          <Space.Compact style={{ width: "100%" }}>
            <Form.Item name="identifier_type" noStyle><Select style={{ width: 110 }} options={opts(["PAN", "CIN", "LLPIN", "GSTIN"]).map((o) => ({ ...o, label: o.value }))} /></Form.Item>
            <Form.Item name="identifier" noStyle><Input placeholder="Identifier (optional)" /></Form.Item>
          </Space.Compact>
        </Form>
      </Modal>
    </>
  );
}

/** Staff from PracHRMS (or the signed-in users when PracHRMS is not configured). Value is an employee_id. */
export function EmployeePicker({ value, onChange, name, placeholder, style }: {
  value?: string; onChange?: (id: string | undefined, e?: Employee) => void; name?: string; placeholder?: string; style?: CSSProperties;
}) {
  const [q, setQ] = useState("");
  const r = useQuery({ queryKey: ["staff", q], queryFn: () => api<{ items: Employee[] }>(`/staff/search?q=${encodeURIComponent(q)}`),
    staleTime: 60_000 });
  const items = r.data?.items || [];
  const list = value && !items.some((e) => e.employee_id === value) ? [{ employee_id: value, name: name || value }, ...items] : items;
  return (
    <Select showSearch allowClear filterOption={false} onSearch={setQ} value={value || undefined} style={style || { width: "100%" }}
      placeholder={placeholder || "Search staff"} loading={r.isFetching}
      notFoundContent={r.error ? <Typography.Text type="danger">{errorText(r.error)}</Typography.Text> : undefined}
      onChange={(id) => onChange?.(id, list.find((e) => e.employee_id === id))}
      options={list.map((e) => ({ value: e.employee_id, label: <span><UserOutlined /> {e.name}
        {e.designation && <Typography.Text type="secondary" style={{ fontSize: 12 }}> · {label(e.designation)}</Typography.Text>}</span> }))} />
  );
}

/** Strips tags for previews; rich text is sanitised by the API (nh3) before it is stored. */
export const plain = (html?: string) => (html || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
export function Html({ html }: { html?: string }) {
  // eslint-disable-next-line react/no-danger
  return <div className="rich" dangerouslySetInnerHTML={{ __html: html || "" }} />;
}

export function Stat({ title, value, to, color }: { title: string; value: ReactNode; to?: string; color?: string }) {
  const body = (
    <div className="stat">
      <div className="stat-title">{title}</div>
      <div className="stat-value" style={{ color }}>{value}</div>
    </div>
  );
  return to ? <Link to={to} className="stat-link">{body}</Link> : body;
}


/** Shared hooks and helpers for PracHRMS pages. */
import { Alert, App as AntApp, Empty, Result, Spin } from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import dayjs from "dayjs";
import { ReactNode } from "react";
import type { Tone } from "./app/theme";
import SuiteStatusTag, { statusTone } from "./components/ui/StatusTag";
import { api, ApiError, getToken } from "./api/client";

export type Role = "hr_admin" | "payroll_admin" | "hr_exec" | "gate_keeper" | "grievance_officer" | "internal_committee";

export interface Me {
  user: { id: string; email: string; display_name: string; level: string };
  roles: Role[];
  employee: { id: string; code: string; name: string } | null;
  is_manager: boolean;
  tenant: string;
}

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/me"), staleTime: 60_000 });
}

/** True when the caller holds any of the given in-app roles. */
export function useRoles() {
  const { data } = useMe();
  const roles = new Set(data?.roles || []);
  const has = (...r: Role[]) => r.some((x) => roles.has(x));
  return { me: data, has, hr: has("hr_admin", "hr_exec"), payroll: has("payroll_admin"), hrAdmin: has("hr_admin") };
}

/** D3: a page the caller's role cannot use says so instead of loading forever. Renders nothing until /me has loaded. */
export function RoleGate({ allow, title, children }: { allow: (r: ReturnType<typeof useRoles>) => boolean; title: string; children: ReactNode }) {
  const r = useRoles();
  if (!r.me) return null;
  return allow(r) ? <>{children}</> : <Alert type="warning" showIcon title={title} />;
}

export function useGet<T = any>(path: string | null, key?: unknown[]) {
  return useQuery({ queryKey: key || [path], queryFn: () => api<T>(path!), enabled: !!path });
}

/** A mutation that shows the backend's message on failure and invalidates the given query keys on success. */
export function useAct<B = any, R = any>(fn: (body: B) => Promise<R>, opts: { invalidate?: string[]; ok?: string } = {}) {
  const qc = useQueryClient();
  const { message } = AntApp.useApp();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      if (opts.ok) message.success(opts.ok);
      for (const k of opts.invalidate || []) void qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0] ?? "").startsWith(k) });
    },
    onError: (e: unknown) => message.error(errText(e)),
  });
}

export function errText(e: unknown): string {
  if (e instanceof ApiError) {
    const d = e.data as any;
    if (d?.errors?.length) return `${e.message}: ${d.errors.map((x: any) => `${(x.loc || []).slice(1).join(".")} ${x.msg}`).join("; ")}`;
    return e.message;
  }
  return e instanceof Error ? e.message : String(e);
}

export const post = (path: string, body?: unknown) => api(path, { method: "POST", body: body ?? {} });
export const put = (path: string, body: unknown) => api(path, { method: "PUT", body });
export const patch = (path: string, body: unknown) => api(path, { method: "PATCH", body });
export const del = (path: string) => api(path, { method: "DELETE" });

const INR = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const money = (v: string | number | null | undefined) => (v === null || v === undefined || v === "" ? "—" : "₹" + INR.format(Number(v)));
export const fmtDate = (v?: string | null) => (v ? dayjs(v).format("DD MMM YYYY") : "—");
export const fmtTime = (v?: string | null) => (v ? dayjs(v).format("HH:mm") : "—");
export const fmtDateTime = (v?: string | null) => (v ? dayjs(v).format("DD MMM YYYY, HH:mm") : "—");
export const thisMonth = () => dayjs().format("YYYY-MM");
export const currentFy = () => {
  const d = dayjs();
  const start = d.month() >= 3 ? d.year() : d.year() - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
};

/** HRMS-specific statuses the suite table does not know; everything else uses `statusTone`. */
const HRMS_TONES: Record<string, Tone> = {
  locked: "slate", paid: "green", calculated: "orange", half_day: "orange", leave: "blue", holiday: "blue",
  weekly_off: "slate", notice: "orange", replaced: "slate", exited: "slate", posted: "green", on_duty: "blue", wfh: "blue",
};
export function StatusTag({ s }: { s?: string | null }) {
  if (!s) return <>—</>;
  return <SuiteStatusTag tone={HRMS_TONES[s] ?? statusTone(s)}>{s.replace(/_/g, " ")}</SuiteStatusTag>;
}

/** Loading / error / empty wrapper. */
export function Loader({ q, children, empty }: { q: { isLoading: boolean; error: unknown; data?: unknown }; children: ReactNode; empty?: boolean }) {
  if (q.isLoading) return <div style={{ padding: 32, textAlign: "center" }}><Spin /></div>;
  if (q.error) {
    const e = q.error as ApiError;
    if (e.status === 403) return <Result status="403" title="Not available to you" subTitle={e.message} />;
    return <Result status="error" title="Could not load" subTitle={errText(e)} />;
  }
  if (empty) return <Empty />;
  return <>{children}</>;
}

/** Employee options for selects (directory is visible to everyone). */
export function useEmployees() {
  const q = useGet<{ items: any[] }>("/employees?page_size=500", ["/employees", "all"]);
  const items = q.data?.items || [];
  return { items, options: items.map((e) => ({ value: e.id, label: `${e.name} (${e.employee_code})` })), byId: new Map(items.map((e) => [e.id, e])) };
}

export function useSetup<T = any>(resource: string) {
  const q = useGet<{ items: T[] }>("/" + resource);
  return { ...q, items: q.data?.items || [] };
}

/** Multipart upload with the session token (api() only sends JSON). */
export async function upload<T = any>(path: string, fd: FormData): Promise<T> {
  const token = getToken();
  const r = await fetch("/api" + path, { method: "POST", body: fd, headers: token ? { Authorization: `Bearer ${token}` } : {} });
  let j: any = null;
  try { j = await r.json(); } catch { /* not json */ }
  if (!r.ok) {
    const d = j?.detail;
    throw new ApiError(r.status, typeof d === "string" ? d : d?.message || r.statusText, d?.code, d);
  }
  return j as T;
}

/** A plain divided list (antd List is deprecated in v6). */
export function Rows<T>({ items, empty, render }: { items: T[]; empty: string; render: (x: T) => ReactNode }) {
  if (!items.length) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={empty} />;
  return <div>{items.map((x, i) => (
    <div key={i} style={{ padding: "8px 0", borderTop: i ? "1px solid rgba(0,0,0,0.06)" : undefined, display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>{render(x)}</div>
  ))}</div>;
}

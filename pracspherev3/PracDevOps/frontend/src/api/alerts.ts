import { api } from "./client";

export interface AlertRow {
  id: string; key: string; kind: "job_failed" | "schedule_skipped" | "stack_down" | "always_on_stopped" | "disk_low";
  severity: "critical" | "warning"; stack: string; title: string; detail: string; job_id: string | null; count: number;
  opened_at: string; last_seen_at: string; resolved_at: string | null; acked_at: string | null; acked_by: string;
  email: boolean; emailed_at: string | null;
}
export interface AlertSummary { open: number; critical: number; unacked: number }
export interface AlertSettings {
  email_enabled: boolean; recipients: string[]; email_resolved: boolean; email_manual_failures: boolean;
  disk_min_gb: number; stack_down_checks: number; google_connected: boolean;
  last_check_at: string | null; last_sent_at: string | null; last_send_error: string; last_send_error_at: string | null;
}
export type AlertSettingsIn = Pick<AlertSettings, "email_enabled" | "recipients" | "email_resolved" | "email_manual_failures" | "disk_min_gb" | "stack_down_checks">;

export const getAlerts = (state: "open" | "resolved" | "all" = "open") =>
  api<{ items: AlertRow[] } & AlertSummary>(`/ops/alerts?state=${state}`);
export const getAlertSummary = () => api<AlertSummary>("/ops/alerts/summary");
export const ackAlert = (id: string) => api<AlertRow>(`/ops/alerts/${id}/ack`, { method: "POST" });
export const getAlertSettings = () => api<AlertSettings>("/ops/alerts/settings");
export const putAlertSettings = (s: AlertSettingsIn) => api<AlertSettings>("/ops/alerts/settings", { method: "PUT", body: s });
export const sendTestAlert = (to: string[] = []) => api<{ sent: boolean; to: string[] }>("/ops/alerts/test", { method: "POST", body: { to } });
export const checkAlertsNow = () => api<{ sent: number; reason?: string; error?: string }>("/ops/alerts/check", { method: "POST" });

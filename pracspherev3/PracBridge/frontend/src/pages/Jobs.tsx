import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button } from "antd";
import { bridge, type Job } from "../api/bridge";
import { atLeast, useAuth } from "../auth";
import { DataTable, PageHeader, QueryState, StatusTag } from "../components/ui";
import { fmtDateTime } from "../lib/format";
import Muted from "../lib/Muted";

function countsText(j: Job): string {
  return Object.entries(j.counts || {})
    .map(([k, v]) => (typeof v === "number" ? `${k} ${v}` : `${k.replace("_", " ")} ${v.upserted ?? 0}${v.deleted ? ` (-${v.deleted})` : ""}`))
    .join(", ");
}

export default function Jobs() {
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => bridge.jobs(), refetchInterval: 10_000 });
  const cancel = useMutation({ mutationFn: bridge.cancelJob, onSuccess: () => { void qc.invalidateQueries({ queryKey: ["jobs"] }); message.success("Cancelled"); },
    onError: (e: Error) => message.error(e.message) });
  return (
    <>
      <PageHeader title="Sync jobs" subtitle="Each pull from Tally into PracBridge: queued by a person, by auto sync or by another app." />
      <QueryState query={jobs}>
        <DataTable<Job> rowKey="id" dataSource={jobs.data || []} exportName="PracBridge sync jobs"
          columns={[
            { title: "Queued", dataIndex: "created_at", render: (v: string, j) => <span>{fmtDateTime(v)}<br /><Muted>{j.requested_by}</Muted></span> },
            { title: "Company", dataIndex: "company_name" },
            { title: "What", dataIndex: "kind" },
            { title: "Trigger", dataIndex: "trigger" },
            { title: "Status", dataIndex: "status", render: (v: string, j) => <StatusTag status={v} title={j.error}>{v}</StatusTag> },
            { title: "Finished", dataIndex: "finished_at", render: (v: string) => fmtDateTime(v) },
            { title: "Changes", key: "counts", grid: { value: countsText }, render: (_: unknown, j) => countsText(j) || j.error || "-" },
            ...(atLeast(user, "member") ? [{ title: "", key: "act", grid: false as const,
              render: (_: unknown, j: Job) => j.status === "queued" ? <Button size="small" onClick={() => cancel.mutate(j.id)}>Cancel</Button> : null }] : []),
          ]} />
      </QueryState>
    </>
  );
}

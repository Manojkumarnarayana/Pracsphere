import { CheckOutlined, CopyOutlined, ReloadOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Descriptions, Popconfirm, Space, Table, Typography } from "antd";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { fmtDate, getJob, getJobs, JobRow, rerunJob } from "../api/ops";
import { atLeast, useAuth } from "../auth";
import { copyText } from "../components/HostCommands";
import PageContainer from "../components/layout/PageContainer";
import { optionsFrom, PageHeader, QueryState, SectionCard, StatusTag, useColumnFilters } from "../components/ui";
import type { Tone } from "../components/ui";

const TONE: Record<string, Tone> = { queued: "blue", running: "orange", ok: "green", failed: "red" };
const when = fmtDate;
const resultOf = (r: string) => (r.startsWith("FAILED") ? "failed" : r === "ok" ? "ok" : "other");
const RESULT_TAG: Record<string, ReactNode> = { ok: <StatusTag status="ok" />, failed: <StatusTag status="failed" />, other: <StatusTag status="slate">other</StatusTag> };

function duration(j: JobRow): string {
  if (!j.started_at) return "-";
  const s = Math.round(((j.finished_at ? new Date(j.finished_at).getTime() : Date.now()) - new Date(j.started_at).getTime()) / 1000);
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
}

/** What "Run again" will do, said before it starts. */
function rerunText(j: JobRow): string {
  const what = `${j.kind.replace("_", " ")}${j.stack && !j.stack.startsWith("__") ? ` ${j.stack}` : ""}`;
  const extra = j.kind === "deploy" || j.kind === "redeploy" ? (j.params.backup === false ? " (no backup first, as last time)" : " (backup first, as last time)") : "";
  return `Run ${what} again${extra}?`;
}

/** Runs a finished job again with the same stack and options, then opens the new job. `compact`: the icon alone, for a table row. */
function RunAgain({ job, compact = false }: { job: JobRow; compact?: boolean }) {
  const { user } = useAuth();
  const { message } = App.useApp();
  const nav = useNavigate();
  const qc = useQueryClient();
  const run = useMutation({
    mutationFn: () => rerunJob(job.id),
    onSuccess: (next) => {
      void qc.invalidateQueries({ queryKey: ["jobs"] });
      message.success("Started again");
      nav(`/jobs/${next.id}`);
    },
    onError: (e: Error) => message.error(e.message),
  });
  if (!job.rerun_level || !atLeast(user, job.rerun_level)) return null;
  const busy = job.status === "queued" || job.status === "running";
  const hint = busy ? "Still running" : "Run this job again with the same options";
  return (
    // The row opens the job on click; clicks here (the popconfirm renders in a portal but still bubbles) stay here.
    <span onClick={(e) => e.stopPropagation()}>
      <Popconfirm title={rerunText(job)} okText="Run again" onConfirm={() => run.mutate()} disabled={busy}>
        {compact ? (
          <Button size="small" type="text" icon={<ReloadOutlined />} loading={run.isPending} disabled={busy} title={hint} aria-label={`Run ${job.kind.replace("_", " ")} again`} />
        ) : (
          <Button size="small" icon={<ReloadOutlined />} loading={run.isPending} disabled={busy} title={hint}>Run again</Button>
        )}
      </Popconfirm>
    </span>
  );
}

/** Copies the whole log; the icon turns into a tick for a moment. */
function CopyLog({ text }: { text: string }) {
  const { message } = App.useApp();
  const [done, setDone] = useState(false);
  async function copy() {
    if (await copyText(text)) {
      setDone(true);
      setTimeout(() => setDone(false), 1500);
    } else {
      message.error("Could not copy the log");
    }
  }
  return (
    <Button size="small" type="text" icon={done ? <CheckOutlined /> : <CopyOutlined />} disabled={!text}
      onClick={() => void copy()} title="Copy the log" aria-label="Copy the log">{done ? "Copied" : "Copy"}</Button>
  );
}

function JobDetail({ id }: { id: string }) {
  const q = useQuery({ queryKey: ["job", id], queryFn: () => getJob(id), refetchInterval: (query) => (["queued", "running"].includes(query.state.data?.status ?? "") ? 2000 : false) });
  const j = q.data;
  const rf = useColumnFilters<{ stack: string; result: string }>();
  const results = j?.result.stacks ? Object.entries(j.result.stacks).map(([stack, result]) => ({ stack, result })) : [];
  return (
    <QueryState query={q} resource="job">
      {j && (
        <>
          <SectionCard title={<span>{j.kind}{j.stack ? ` - ${j.stack}` : ""}</span>} extra={<Space size={8}><RunAgain job={j} /><StatusTag status={j.status} tone={TONE[j.status]} dot /></Space>}>
            <Descriptions size="small" column={{ xs: 1, md: 3 }} items={[
              { key: "by", label: "Requested by", children: `${j.requested_by || "-"} (${j.trigger})` },
              { key: "start", label: "Started", children: when(j.started_at) },
              { key: "dur", label: "Duration", children: duration(j) },
            ]} />
            {j.result.stacks && (
              <Table size="small" style={{ marginTop: 12 }} pagination={false} rowKey="stack" dataSource={results}
                onChange={rf.onChange} locale={{ emptyText: rf.emptyText() }}
                columns={[{ title: "Stack", dataIndex: "stack", ...rf.search("stack", "stack", (x) => x.stack) },
                  { title: "Result", dataIndex: "result", ...rf.choice("result", "result", optionsFrom(results, (x) => resultOf(x.result), (v) => RESULT_TAG[v]), (x) => resultOf(x.result)), render: (r: string) => <StatusTag status={r.startsWith("FAILED") ? "failed" : r === "ok" ? "ok" : "slate"}>{r}</StatusTag> }]} />
            )}
          </SectionCard>
          <SectionCard title="Log" extra={<CopyLog text={j.log ?? ""} />}>
            <pre style={{ whiteSpace: "pre-wrap", fontSize: 12, margin: 0, maxHeight: "60vh", overflow: "auto" }}>{j.log || "(no output yet)"}</pre>
          </SectionCard>
        </>
      )}
    </QueryState>
  );
}

export default function Jobs() {
  const { id } = useParams();
  const nav = useNavigate();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: getJobs, refetchInterval: 5000 });
  const f = useColumnFilters<JobRow>();
  const rows = jobs.data ?? [];
  return (
    <PageContainer width="list">
      <div className="pr-page">
        <PageHeader title="Jobs" subtitle="Every deploy, backup, restore and refresh with its full log."
          breadcrumbs={id ? [{ label: "Jobs", to: "/jobs" }, { label: "Job" }] : undefined}
          actions={f.active && <Button onClick={f.reset}>Reset filters</Button>} />
        {id && <JobDetail id={id} />}
        <QueryState query={jobs} resource="jobs">
          <SectionCard flush title={id ? "Recent jobs" : undefined}>
            <Table<JobRow> rowKey="id" size="middle" dataSource={jobs.data} pagination={{ pageSize: 20, hideOnSinglePage: true }} scroll={{ x: 760 }}
              onRow={(r) => ({ onClick: () => nav(`/jobs/${r.id}`), style: { cursor: "pointer" } })}
              onChange={f.onChange} locale={{ emptyText: f.emptyText() }}
              columns={[
                { title: "When", dataIndex: "created_at", ...f.search("when", "date", (r) => when(r.created_at)), render: when },
                { title: "Action", dataIndex: "kind", ...f.choice("kind", "action", optionsFrom(rows, (r) => r.kind, (k) => k.replace("_", " ")), (r) => r.kind), render: (k: string, r) => <Link to={`/jobs/${r.id}`}>{k.replace("_", " ")}</Link> },
                { title: "Stack", dataIndex: "stack", ...f.search("stack", "stack", (r) => r.stack || "all"), render: (s: string) => s || <Typography.Text type="secondary">all</Typography.Text> },
                { title: "Status", dataIndex: "status", ...f.choice("status", "status", optionsFrom(rows, (r) => r.status, (v) => <StatusTag status={v} tone={TONE[v]} dot />), (r) => r.status), render: (s: string) => <StatusTag status={s} tone={TONE[s]} dot /> },
                { title: "Took", render: (_, r) => duration(r) },
                { title: "By", dataIndex: "requested_by", ...f.choice("by", "person", optionsFrom(rows, (r) => r.requested_by || "-"), (r) => r.requested_by || "-") },
                { title: "", key: "again", width: 48, align: "center", render: (_, r) => <RunAgain job={r} compact /> },
              ]} />
          </SectionCard>
        </QueryState>
      </div>
    </PageContainer>
  );
}

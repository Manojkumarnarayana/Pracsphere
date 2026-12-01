import { CheckCircleFilled, CloseCircleFilled, CloudUploadOutlined, DatabaseOutlined, LoadingOutlined, PlayCircleOutlined, PoweroffOutlined, ReloadOutlined } from "@ant-design/icons";
import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query";
import { App, Button, Popconfirm, Space, Tooltip, Typography } from "antd";
import { ReactNode, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AssistantAction, AssistantReply, bulkAction, BulkAction, BulkResult, getJob, JobRow } from "../api/ops";
import { StateTag } from "../pages/Stacks";

const ICON: Record<string, ReactNode> = {
  start: <PlayCircleOutlined />, stop: <PoweroffOutlined />, restart: <ReloadOutlined />, redeploy: <CloudUploadOutlined />,
  backup: <DatabaseOutlined />,
};
const ASK_FIRST = new Set(["stop", "redeploy"]);

type Ran = { jobs: { id: string; stack: string; kind: string }[]; skipped: { stack: string; reason: string }[] };
const DONE = new Set(["ok", "failed"]);

/** Follows the jobs an action started: a spinner while each runs, then a green tick or a red cross, with its log. */
function JobProgress({ ran, onFollow, onRerun, rerunBusy }: { ran: Ran; onFollow?: () => void; onRerun?: () => void; rerunBusy?: boolean }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const results = useQueries({
    queries: ran.jobs.map((j) => ({
      queryKey: ["job", j.id], queryFn: () => getJob(j.id),
      refetchInterval: (q: { state: { data?: JobRow } }) => (DONE.has(q.state.data?.status ?? "") ? false : 2000),
    })),
  });
  const rows = ran.jobs.map((j, i) => ({ ...j, job: results[i].data }));
  const finished = rows.filter((r) => DONE.has(r.job?.status ?? "")).length;
  const failed = rows.filter((r) => r.job?.status === "failed").length;
  const all = finished === rows.length;
  useEffect(() => {  // once everything has finished, the stack list shows the new state
    if (all && rows.length) { void qc.invalidateQueries({ queryKey: ["stacks"] }); void qc.invalidateQueries({ queryKey: ["jobs"] }); }
  }, [all]);  // eslint-disable-line react-hooks/exhaustive-deps
  const open = (id: string) => { onFollow?.(); navigate(`/jobs/${id}`); };
  // A redeploy is one job over several stacks: show each stack's own result from the job.
  const perStack = (r: (typeof rows)[number]) => r.job?.result?.stacks as Record<string, string> | undefined;
  return (
    <Space orientation="vertical" size={4} style={{ width: "100%" }}>
      <Typography.Text style={{ fontSize: 12 }} type={failed ? "danger" : all ? "success" : "secondary"}>
        {all ? (failed ? `Finished: ${failed} failed, ${rows.length - failed} done.` : rows.length > 1 ? `All ${rows.length} done.` : "Done.")
          : `${finished} of ${rows.length} finished…`}
      </Typography.Text>
      {rows.map((r) => {
        const status = r.job?.status ?? "queued";
        const icon = status === "ok" ? <CheckCircleFilled style={{ color: "var(--pr-green)" }} />
          : status === "failed" ? <CloseCircleFilled style={{ color: "var(--pr-red)" }} />
          : <LoadingOutlined style={{ color: "var(--pr-primary)" }} />;
        const label = status === "ok" ? "done" : status === "failed" ? "failed" : status === "running" ? "running" : "waiting";
        const stacks = perStack(r);
        return (
          <Space key={r.id} orientation="vertical" size={2} style={{ width: "100%" }}>
            <Space size={8} style={{ width: "100%", justifyContent: "space-between" }}>
              <Space size={6}>{icon}<span>{r.stack || "Redeploy"}</span>
                <Typography.Text type={status === "failed" ? "danger" : "secondary"} style={{ fontSize: 12 }}>{label}</Typography.Text></Space>
              <Space size={6}>
                {onRerun && DONE.has(status) && (
                  <Tooltip title="Run again">
                    <Button type="text" size="small" aria-label="Run again" icon={<ReloadOutlined />} loading={rerunBusy} disabled={rerunBusy} onClick={onRerun} />
                  </Tooltip>)}
                <Typography.Link style={{ fontSize: 12 }} onClick={() => open(r.id)}>{DONE.has(status) ? "View log" : "Follow"}</Typography.Link>
              </Space>
            </Space>
            {stacks && Object.entries(stacks).map(([name, res]) => (
              <Space key={name} size={6} style={{ paddingInlineStart: 20 }}>
                {res === "ok" ? <CheckCircleFilled style={{ color: "var(--pr-green)" }} /> : String(res).startsWith("FAILED")
                  ? <CloseCircleFilled style={{ color: "var(--pr-red)" }} /> : <span style={{ width: 14, display: "inline-block" }} />}
                <span style={{ fontSize: 12 }}>{name}</span>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>{res === "ok" ? "" : String(res)}</Typography.Text>
              </Space>))}
          </Space>);
      })}
      {ran.skipped.length > 0 && <Typography.Text type="secondary" style={{ fontSize: 12 }}>
        Skipped: {ran.skipped.map((x) => `${x.stack} (${x.reason})`).join(", ")}</Typography.Text>}
    </Space>
  );
}

function ActionCard({ a, canRun, onRun, runs, running, onFollow }: {
  a: AssistantAction; canRun: boolean; runs: Ran[]; running: boolean; onRun: () => void; onFollow?: () => void;
}) {
  const ran = runs.length ? runs[runs.length - 1] : undefined;  // the latest run; the button greys out once there is one
  const button = (
    <Button size="small" type={a.action === "stop" ? "default" : "primary"} danger={a.action === "stop"} icon={ICON[a.action]}
      disabled={!canRun || !a.stacks.length || !!ran} loading={running} onClick={ASK_FIRST.has(a.action) ? undefined : onRun}>
      {a.label}
    </Button>);
  return (
    <div style={{ border: "1px solid var(--pr-border)", borderRadius: "var(--pr-radius-sm)", padding: 10, background: "var(--pr-surface)" }}>
      <Space orientation="vertical" size={6} style={{ width: "100%" }}>
        {ASK_FIRST.has(a.action) && canRun && a.stacks.length > 0 && !ran
          ? <Popconfirm title={`${a.label}?`} description={a.action === "stop" ? "Containers stop; data volumes are kept."
              : "Takes a backup first, rebuilds the images and restarts, one stack after another."}
              okText={a.action === "stop" ? "Stop" : "Redeploy"} okButtonProps={{ danger: a.action === "stop" }} onConfirm={onRun}>{button}</Popconfirm>
          : button}
        {!canRun && <Typography.Text type="secondary" style={{ fontSize: 12 }}>Needs {a.level} access to run.</Typography.Text>}
        {!ran && a.skipped.length > 0 && <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          Skipped: {a.skipped.map((x) => `${x.stack} (${x.reason})`).join(", ")}</Typography.Text>}
        {runs.map((r, k) => {
          const latest = k === runs.length - 1;  // every rerun adds a fresh result; only the newest one offers the icon
          return r.jobs.length
            ? <JobProgress key={k} ran={r} onFollow={onFollow} onRerun={latest && canRun && a.stacks.length ? onRun : undefined} rerunBusy={running} />
            : <Typography.Text key={k} type="secondary" style={{ fontSize: 12 }}>Nothing was started. {r.skipped.map((x) => `${x.stack} (${x.reason})`).join(", ")}</Typography.Text>;
        })}
      </Space>
    </div>
  );
}

/**
 * A plan from the assistant: the stacks' states and one button per action. Nothing runs until a button is pressed;
 * the button calls POST /bulk, so levels, busy checks and audit are the console's own. Used by Ask AI and Runbooks.
 */
export default function PlanView({ plan, onFollow }: { plan: AssistantReply; onFollow?: () => void }) {
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [ran, setRan] = useState<Record<number, Ran[]>>({});
  const run = useMutation({
    mutationFn: (v: { i: number; action: BulkAction; stacks: string[] }) => bulkAction({ action: v.action, stacks: v.stacks, backup: true }),
    onSuccess: (res: BulkResult, v) => {
      setRan((r) => ({ ...r, [v.i]: [...(r[v.i] ?? []), { jobs: res.jobs.map((j) => ({ id: j.id, stack: j.stack, kind: j.kind })), skipped: res.skipped }] }));
      void qc.invalidateQueries({ queryKey: ["stacks"] });
      void qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (e: Error) => message.error(e.message),
  });
  return (
    <Space orientation="vertical" size={8} style={{ width: "100%" }}>
      {plan.rows.length > 0 && plan.rows.length <= 12 && (
        <Space orientation="vertical" size={2} style={{ width: "100%" }}>
          {plan.rows.map((r) => (
            <Space key={r.name} size={8}><strong style={{ minWidth: 130, display: "inline-block" }}>{r.name}</strong><StateTag state={r.state} />
              {r.total > 0 && <Typography.Text type="secondary" style={{ fontSize: 12 }}>{r.running}/{r.total} running</Typography.Text>}</Space>))}
        </Space>)}
      {plan.actions.map((a, i) => (
        <ActionCard key={i} a={a} canRun={!!plan.can_run[a.action]} runs={ran[i] ?? []} onFollow={onFollow}
          running={run.isPending && run.variables?.i === i}
          onRun={() => a.action !== "status" && run.mutate({ i, action: a.action, stacks: a.stacks })} />))}
    </Space>
  );
}

import {
  BranchesOutlined, CheckOutlined, CloudDownloadOutlined, CloudUploadOutlined, DeleteOutlined,
  MergeOutlined, PlusOutlined, ReloadOutlined, SwapOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Alert, Button, Checkbox, Collapse, Drawer, Input, Modal, Popconfirm, Space, Table, Tag, Tooltip, Typography } from "antd";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  checkoutRemote, commitFiles, createBranch, deleteRemote, getBranches, getDiff, getGitStatus, getRemoteBranches, gitFetch,
  gitMerge, gitPull, gitPush, GitBranch, GitFile, RemoteBranch, removeBranch, stageFiles, switchBranch,
} from "../api/git";
import { fmtDate } from "../api/ops";
import type { JobRow } from "../api/ops";
import { atLeast, useAuth } from "../auth";
import PageContainer from "../components/layout/PageContainer";
import { PageHeader, QueryState, SectionCard, StatCard, useColumnFilters } from "../components/ui";
import CommitGraph from "./git/CommitGraph";
import ConflictsPanel, { useMergeState } from "./git/ConflictsPanel";
import DeleteBranchDialog, { DeleteTarget } from "./git/DeleteBranchDialog";
import MergeDialog, { MergeRequest } from "./git/MergeDialog";
import RemoteBranches from "./git/RemoteBranches";

/** The porcelain code shown next to each file, and the colour it gets. */
const FILE_TONE: Record<string, string> = {
  modified: "blue", added: "green", deleted: "red", renamed: "purple",
  untracked: "default", conflicted: "red", "type changed": "orange", copied: "purple",
};

function FileTag({ f }: { f: GitFile }) {
  const label = f.index || f.work || "changed";
  return <Tag color={FILE_TONE[label] ?? "default"} style={{ marginInlineEnd: 0 }}>{label}</Tag>;
}

function DiffDrawer({ file, onClose }: { file: GitFile | null; onClose: () => void }) {
  const q = useQuery({
    queryKey: ["git-diff", file?.path, file?.staged], enabled: !!file,
    queryFn: () => getDiff(file!.path, file!.staged),
  });
  return (
    <Drawer open={!!file} onClose={onClose} width={820} title={file?.path}
      extra={file?.untracked && <Tag>new file — showing its contents</Tag>}>
      <QueryState query={q} resource="diff">
        <pre style={{ margin: 0, fontSize: 12.5, lineHeight: 1.5, whiteSpace: "pre-wrap", wordBreak: "break-all" }}>
          {q.data || "No textual difference to show."}
        </pre>
      </QueryState>
    </Drawer>
  );
}

export default function Git() {
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const canCommit = atLeast(user, "manager"), isAdmin = atLeast(user, "admin");

  const status = useQuery({ queryKey: ["git-status"], queryFn: getGitStatus, refetchInterval: 20000 });
  const branches = useQuery({ queryKey: ["git-branches"], queryFn: getBranches });
  const bf = useColumnFilters<GitBranch>();
  const originOf = (b: GitBranch) => (b.gone ? "gone" : !b.upstream ? "not pushed" : b.ahead && b.behind ? "ahead and behind" : b.ahead ? "ahead" : b.behind ? "behind" : "in sync");
  const remote = useQuery({ queryKey: ["git-remote"], queryFn: getRemoteBranches });
  const mergeState = useMergeState();
  const [mergeFrom, setMergeFrom] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<DeleteTarget | null>(null);

  const [picked, setPicked] = useState<string[]>([]);
  const [msg, setMsg] = useState("");
  const [diffFor, setDiffFor] = useState<GitFile | null>(null);
  const [newBranch, setNewBranch] = useState(false);
  const [branchName, setBranchName] = useState("");

  const st = status.data;
  const allPaths = useMemo(() => (st?.groups ?? []).flatMap((g) => g.files.map((f) => f.path)), [st]);
  // A file deleted from the working tree between refreshes must not linger in the selection.
  const selected = useMemo(() => picked.filter((p) => allPaths.includes(p)), [picked, allPaths]);

  const refreshAll = () => {
    void qc.invalidateQueries({ queryKey: ["git-status"] });
    void qc.invalidateQueries({ queryKey: ["git-branches"] });
    void qc.invalidateQueries({ queryKey: ["git-log"] });
    void qc.invalidateQueries({ queryKey: ["git-graph"] });
    void qc.invalidateQueries({ queryKey: ["git-remote"] });
    void qc.invalidateQueries({ queryKey: ["git-merge"] });
    void qc.invalidateQueries({ queryKey: ["overview"] });
  };
  const err = (e: Error) => message.error(e.message);
  /** Merge, fetch, push and pull run as jobs: look again shortly so their result shows without a manual refresh. */
  const later = () => { for (const ms of [2500, 6000, 15000]) window.setTimeout(refreshAll, ms); };
  const jobStarted = (j: { id: string; kind: string }) => {
    message.success(
      <span>{j.kind.replace("git_", "")} started.{" "}
        <Typography.Link onClick={() => navigate(`/jobs/${j.id}`)}>Follow it</Typography.Link></span>, 6);
    refreshAll();
    later();
  };

  const commit = useMutation({
    mutationFn: () => commitFiles(msg, selected),
    onSuccess: (r) => { message.success(`Committed ${r.commit}`); setMsg(""); setPicked([]); refreshAll(); },
    onError: err,
  });
  const stage = useMutation({ mutationFn: (v: { paths: string[]; unstage: boolean }) => stageFiles(v.paths, v.unstage),
    onSuccess: refreshAll, onError: err });
  const push = useMutation({ mutationFn: () => gitPush(!st?.upstream), onSuccess: jobStarted, onError: err });
  const pull = useMutation({ mutationFn: gitPull, onSuccess: jobStarted, onError: err });
  const merge = useMutation({
    mutationFn: (r: MergeRequest) => gitMerge(r.source, { target: r.target, message: r.message, on_conflict: r.on_conflict }),
    onSuccess: (j) => { setMergeFrom(null); jobStarted(j); }, onError: err,
  });
  const fetchOrigin = useMutation({ mutationFn: gitFetch, onSuccess: jobStarted, onError: err });
  const checkout = useMutation({ mutationFn: (b: RemoteBranch) => checkoutRemote(b.name),
    onSuccess: (r) => { message.success(`On ${r.branch}`); setPicked([]); refreshAll(); }, onError: err });
  const forceDrop = useMutation({
    mutationFn: async (v: { t: DeleteTarget; typed: string }): Promise<{ job: JobRow | null }> => v.t.where === "remote"
      ? { job: await deleteRemote(v.t.name, v.typed) }
      : (await removeBranch(v.t.name, true, v.typed), { job: null }),
    onSuccess: (r) => { setDeleting(null); if (r.job) jobStarted(r.job); else { message.success("Branch deleted"); refreshAll(); } },
    onError: err,
  });
  const swap = useMutation({ mutationFn: switchBranch,
    onSuccess: (r) => { message.success(`On ${r.branch}`); setPicked([]); refreshAll(); }, onError: err });
  const drop = useMutation({ mutationFn: (name: string) => removeBranch(name),
    onSuccess: () => { message.success("Branch deleted"); refreshAll(); }, onError: err });
  const create = useMutation({ mutationFn: () => createBranch(branchName),
    onSuccess: (r) => { message.success(`Created and switched to ${r.branch}`); setNewBranch(false); setBranchName(""); refreshAll(); },
    onError: err });

  const toggleGroup = (paths: string[], on: boolean) =>
    setPicked((p) => (on ? [...new Set([...p, ...paths])] : p.filter((x) => !paths.includes(x))));

  return (
    <PageContainer width="dashboard">
      <div className="pr-page">
        <PageHeader title="Git" subtitle="The pracspherev3 repository: changes, branches here and on GitHub, merges and conflicts, and history."
          actions={
            <Space>
              <Button icon={<ReloadOutlined />} onClick={refreshAll}>Refresh</Button>
              {isAdmin && <Button icon={<MergeOutlined />} disabled={mergeState.data?.open} onClick={() => setMergeFrom("")}>Merge…</Button>}
              {isAdmin && <Popconfirm title="Pull from origin?" description="Fast-forward only; it will not merge or rebase." okText="Pull"
                onConfirm={() => pull.mutate()}>
                <Button icon={<CloudDownloadOutlined />} loading={pull.isPending}>Pull</Button></Popconfirm>}
              {isAdmin && <Popconfirm title="Push to origin?" description={st?.upstream ? `Pushes ${st.ahead} commit(s) to ${st.upstream}.` : "This branch has no upstream yet; it will be created."}
                okText="Push" onConfirm={() => push.mutate()}>
                <Button type="primary" icon={<CloudUploadOutlined />} loading={push.isPending}
                  disabled={!st || (!!st.upstream && st.ahead === 0)}>Push{st?.ahead ? ` (${st.ahead})` : ""}</Button></Popconfirm>}
            </Space>} />

        {mergeState.data?.open && <ConflictsPanel state={mergeState.data} isAdmin={isAdmin} onChanged={refreshAll} />}
        {st?.conflicted && !st.merging && <Alert type="error" showIcon style={{ marginBottom: 16 }} title="This working tree has conflicts"
          description="They are not from a merge this page can finish (a rebase or cherry-pick?). Resolve them at the command line." />}
        {st && !st.identity.name && <Alert type="warning" showIcon style={{ marginBottom: 16 }}
          title="This machine has no git identity configured"
          description="Commits made here will be attributed to your PracDevOps account. Set one with git config --global user.name and user.email to change that." />}

        <div className="pr-stat-grid">
          <StatCard label="Branch" value={st?.branch || "-"} tone="blue" hint={st?.upstream || "no upstream yet"} />
          <StatCard label="Uncommitted files" value={st?.file_count ?? 0} tone={st?.file_count ? "orange" : "green"}
            hint={st?.clean ? "working tree is clean" : `across ${st?.groups.length ?? 0} folder(s)`} />
          <StatCard label="To push" value={st?.ahead ?? 0} tone={st?.ahead ? "orange" : "slate"}
            hint={st?.behind ? `${st.behind} to pull` : "up to date with origin"} />
          <StatCard label="Last commit" value={st?.commit?.split(" ")[0] || "-"} tone="slate"
            hint={st?.committed_at ? `${st.author} · ${fmtDate(st.committed_at)}` : undefined} />
        </div>

        <QueryState query={status} resource="the repository">
          <SectionCard title="Changes" extra={<Typography.Text type="secondary">{selected.length} selected</Typography.Text>}>
            {st?.clean ? <Typography.Text type="secondary">Nothing has changed since the last commit.</Typography.Text> : (
              <>
                <Collapse defaultActiveKey={(st?.groups ?? []).map((g) => g.name)} style={{ marginBottom: 16 }}
                  items={(st?.groups ?? []).map((g) => {
                    const paths = g.files.map((f) => f.path);
                    const on = paths.filter((p) => selected.includes(p));
                    return {
                      key: g.name,
                      label: (
                        <Space onClick={(e) => e.stopPropagation()}>
                          <Checkbox checked={on.length === paths.length} indeterminate={on.length > 0 && on.length < paths.length}
                            onChange={(e) => toggleGroup(paths, e.target.checked)} />
                          <strong>{g.name}</strong>
                          <Typography.Text type="secondary">{g.files.length} file{g.files.length === 1 ? "" : "s"}</Typography.Text>
                          {g.staged > 0 && <Tag color="green">{g.staged} staged</Tag>}
                        </Space>),
                      children: (
                        <Space orientation="vertical" size={6} style={{ width: "100%" }}>
                          {g.files.map((f) => (
                            <Space key={f.path} size={8} style={{ width: "100%" }}>
                              <Checkbox checked={selected.includes(f.path)}
                                onChange={(e) => toggleGroup([f.path], e.target.checked)} />
                              <FileTag f={f} />
                              <Typography.Link onClick={() => setDiffFor(f)} style={{ fontFamily: "monospace", fontSize: 13 }}>
                                {f.path.slice(g.name === f.group && f.path.includes("/") ? f.path.indexOf("/") + 1 : 0)}
                              </Typography.Link>
                              {f.staged && <Tooltip title="Already staged"><CheckOutlined style={{ color: "var(--pr-success, #0f7b5f)" }} /></Tooltip>}
                            </Space>))}
                        </Space>),
                    };
                  })} />
                <Space orientation="vertical" size={8} style={{ width: "100%" }}>
                  <Input.TextArea value={msg} onChange={(e) => setMsg(e.target.value)} rows={3} maxLength={2000}
                    placeholder="Commit message — what changed and why" disabled={!canCommit} />
                  <Space>
                    <Button type="primary" disabled={!canCommit || !msg.trim() || selected.length === 0}
                      loading={commit.isPending} onClick={() => commit.mutate()}>
                      Commit {selected.length} file{selected.length === 1 ? "" : "s"}
                    </Button>
                    <Button disabled={!canCommit || selected.length === 0} loading={stage.isPending}
                      onClick={() => stage.mutate({ paths: selected, unstage: false })}>Stage only</Button>
                    <Button disabled={!canCommit || selected.length === 0}
                      onClick={() => stage.mutate({ paths: selected, unstage: true })}>Unstage</Button>
                    <Button type="link" onClick={() => setPicked(selected.length === allPaths.length ? [] : allPaths)}>
                      {selected.length === allPaths.length ? "Clear selection" : "Select everything"}
                    </Button>
                  </Space>
                </Space>
              </>)}
          </SectionCard>
        </QueryState>

        <QueryState query={branches} resource="branches">
          <SectionCard flush title="Branches"
            extra={<Space>{bf.active && <Button onClick={bf.reset}>Reset filters</Button>}
              {isAdmin && <Button icon={<PlusOutlined />} onClick={() => setNewBranch(true)}>New branch</Button>}</Space>}>
            <Table<GitBranch> rowKey="name" size="middle" pagination={false} dataSource={branches.data ?? []} scroll={{ x: 820 }}
              onChange={bf.onChange} locale={{ emptyText: bf.emptyText() }}
              columns={[
                { title: "Branch", dataIndex: "name", width: 260,
                  ...bf.search("name", "branch", (b) => `${b.name}${b.current ? " current" : ""}${b.protected ? " protected" : ""}${b.merged ? " merged" : ""}`), render: (n: string, b) => (
                  <Space size={6}><BranchesOutlined style={{ opacity: .5 }} /><strong>{n}</strong>
                    {b.current && <Tag color="blue">current</Tag>}
                    {b.protected && <Tag>protected</Tag>}
                    {b.merged && <Tag color="green">merged</Tag>}</Space>) },
                { title: "Origin", key: "origin", width: 150,
                  ...bf.choice("origin", "origin", ["in sync", "ahead", "behind", "ahead and behind", "not pushed", "gone"].filter((v) => (branches.data ?? []).some((b) => originOf(b) === v)).map((value) => ({ value })), originOf), render: (_, b) => b.gone ? <Tag color="orange">gone</Tag> :
                    b.upstream ? <Typography.Text type="secondary">{b.ahead ? `${b.ahead} ahead ` : ""}{b.behind ? `${b.behind} behind` : ""}{!b.ahead && !b.behind ? "in sync" : ""}</Typography.Text> :
                    <Typography.Text type="secondary">not pushed</Typography.Text> },
                { title: "Last commit", key: "commit", ...bf.search("commit", "commit", (b) => `${b.subject} ${fmtDate(b.committed_at)}`), render: (_, b) => (
                  <Space orientation="vertical" size={0}><span>{b.subject}</span>
                    <Typography.Text type="secondary" style={{ fontSize: 12 }}>{fmtDate(b.committed_at)}</Typography.Text></Space>) },
                { title: "", key: "actions", align: "right", width: 300, render: (_, b) => !isAdmin ? null : (
                  <Space size={6} wrap={false}>
                    {!b.current && <Button size="small" icon={<SwapOutlined />} loading={swap.isPending && swap.variables === b.name}
                      onClick={() => swap.mutate(b.name)}>Switch</Button>}
                    {!b.current && <Button size="small" icon={<MergeOutlined />} disabled={mergeState.data?.open}
                      onClick={() => setMergeFrom(b.name)}>Merge…</Button>}
                    {!b.current && !b.protected && (b.merged
                      ? <Popconfirm title={`Delete ${b.name}?`} description="It is fully merged, so no work is lost."
                          okText="Delete" okButtonProps={{ danger: true }} onConfirm={() => drop.mutate(b.name)}>
                          <Button size="small" danger icon={<DeleteOutlined />} loading={drop.isPending && drop.variables === b.name}>Delete</Button>
                        </Popconfirm>
                      : <Button size="small" danger icon={<DeleteOutlined />}
                          onClick={() => setDeleting({ where: "local", name: b.name, confirmName: b.name, merged: false })}>Delete</Button>)}
                  </Space>) },
              ]} />
          </SectionCard>
        </QueryState>

        <QueryState query={remote} resource="branches on GitHub">
          <RemoteBranches rows={remote.data ?? []} isAdmin={isAdmin} fetching={fetchOrigin.isPending}
            checkingOut={checkout.isPending ? checkout.variables?.name ?? null : null}
            onFetch={() => fetchOrigin.mutate()} onCheckout={(b) => checkout.mutate(b)}
            onMerge={(b) => setMergeFrom(b.name)}
            onDelete={(b) => setDeleting({ where: "remote", name: b.name, confirmName: b.branch, merged: b.merged })} />
        </QueryState>

        <CommitGraph />
      </div>

      <DiffDrawer file={diffFor} onClose={() => setDiffFor(null)} />
      <MergeDialog open={mergeFrom !== null} source={mergeFrom ?? ""} current={st?.branch ?? ""} local={branches.data ?? []}
        remote={remote.data ?? []} busy={merge.isPending} onCancel={() => setMergeFrom(null)} onMerge={(r) => merge.mutate(r)} />
      <DeleteBranchDialog target={deleting} busy={forceDrop.isPending} onCancel={() => setDeleting(null)}
        onDelete={(t, typed) => forceDrop.mutate({ t, typed })} />
      <Modal title="New branch" open={newBranch} onCancel={() => setNewBranch(false)} okText="Create and switch"
        confirmLoading={create.isPending} okButtonProps={{ disabled: !branchName.trim() }} onOk={() => create.mutate()}>
        <p>Branches off the current branch ({st?.branch}) and switches to it.</p>
        <Input value={branchName} onChange={(e) => setBranchName(e.target.value)} placeholder="feature/short-description"
          onPressEnter={() => branchName.trim() && create.mutate()} />
      </Modal>
    </PageContainer>
  );
}

/** Learning paths and learner groups. Admins group existing courses into an ordered path and assign it to teams, roles
 * or onboarding batches; managers read them. Assigning enrols each member in each course once (existing enrolments
 * and progress are reused). Prerequisites are advice ("usually done after"), never a lock. */
import { ArrowDownOutlined, ArrowUpOutlined, DeleteOutlined, MinusCircleOutlined, PlusOutlined, TeamOutlined, UsergroupAddOutlined } from "@ant-design/icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Drawer, Form, Input, InputNumber, Modal, Select, Space, Tabs, Tooltip } from "antd";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import { atLeast, useAuth } from "../auth";
import { errMsg, fmtDate } from "../common";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, JsonPort, PageHeader, SectionCard, StatusTag, errorStatus, mergeKnown, str, type DataColumn } from "../components/ui";
import { useCourses, useLrRefresh } from "../learning/api";
import "../learning/learning.css";
import { CourseStatusTag } from "../learning/status";
import type { CourseStatus } from "../learning/types";

interface Group { id: string; name: string; kind: "team" | "role" | "batch"; kind_label: string; description: string;
  members: { user_id: string; name: string; added_at: string }[]; paths: { id: string; title: string }[] }
interface PathCourse { course_id: string; title?: string; published?: boolean; prerequisite_id: string | null; due_days: number | null }
interface Path { id: string; title: string; description: string; created_by_name: string; courses: PathCourse[];
  groups: { id: string; name: string; kind_label: string }[]; learners: number; completions: number; possible: number; updated_at: string }
interface PathDetail extends Path { learner_rows: { user_id: string; name: string; completed: number;
  courses: Record<string, { status: CourseStatus; status_label: string; done: number; total: number; due_on: string | null; overdue: boolean }> }[] }
type Person = { user_id: string; name: string; email: string; level: string };

const KINDS = [{ value: "team", label: "Team" }, { value: "role", label: "Role" }, { value: "batch", label: "Onboarding batch" }];
const usePeople = () => useQuery({ queryKey: ["lr", "people"], queryFn: () => api<{ people: Person[] }>("/learning/people") });
const useGroups = () => useQuery({ queryKey: ["lr", "groups"], queryFn: () => api<{ groups: Group[] }>("/learning/groups") });
const usePaths = () => useQuery({ queryKey: ["lr", "paths"], queryFn: () => api<{ paths: Path[] }>("/learning/paths") });

// ---------------------------------------------------------------- groups
function GroupEditor({ group, onClose }: { group: Group | "new" | null; onClose: () => void }) {
  const people = usePeople();
  const [form] = Form.useForm();
  const qc = useQueryClient();
  const refresh = useLrRefresh();
  const { message } = App.useApp();
  const isNew = group === "new";
  useEffect(() => {
    if (!group) return;
    form.setFieldsValue(isNew ? { name: "", kind: "batch", description: "", member_ids: [] }
      : { name: group.name, kind: group.kind, description: group.description, member_ids: group.members.map((m) => m.user_id) });
  }, [group]);  // eslint-disable-line react-hooks/exhaustive-deps
  const save = async () => {
    const v = await form.validateFields();
    try {
      const out = await api<Group & { enrolled?: number }>(isNew ? "/learning/groups" : `/learning/groups/${(group as Group).id}`, { method: isNew ? "POST" : "PATCH", body: v });
      void qc.invalidateQueries({ queryKey: ["lr", "groups"] });
      void qc.invalidateQueries({ queryKey: ["lr", "paths"] });
      refresh();
      message.success(out.enrolled ? `Saved: ${out.enrolled} enrolment(s) added from the group's paths` : "Saved");
      onClose();
    } catch (e) { message.error(errMsg(e)); }
  };
  return (
    <Modal open={!!group} title={isNew ? "New group" : "Edit group"} okText="Save" onOk={() => void save()} onCancel={onClose} destroyOnHidden width={640}>
      <Form form={form} layout="vertical">
        <JsonPort kind="learner-group" value={() => form.getFieldsValue(true)} name="group" onImport={(r) => form.setFieldsValue(mergeKnown(form.getFieldsValue(true), r, ["id"]))} />
        <Form.Item name="name" label="Name" rules={[{ required: true, message: "Name the group" }]}><Input maxLength={200} placeholder="Nov 2026 joiners, Accounts team, Article assistants..." /></Form.Item>
        <Form.Item name="kind" label="Kind"><Select options={KINDS} /></Form.Item>
        <Form.Item name="description" label="Description"><Input maxLength={500} /></Form.Item>
        <Form.Item name="member_ids" label="Members" help="People appear once they have opened PracAcademy. Removing someone keeps their enrolments and progress.">
          <Select mode="multiple" optionFilterProp="label" options={(people.data?.people ?? []).map((p) => ({ value: p.user_id, label: `${p.name} (${p.email})` }))} />
        </Form.Item>
      </Form>
    </Modal>
  );
}

function GroupsTab({ canEdit }: { canEdit: boolean }) {
  const q = useGroups();
  const people = usePeople();
  const [editing, setEditing] = useState<Group | "new" | null>(null);
  const qc = useQueryClient();
  const { modal } = App.useApp();
  const remove = (g: Group) => modal.confirm({
    title: `Delete the group "${g.name}"?`, content: "Its paths are no longer assigned to it. Enrolments and progress stay.", okText: "Delete", okButtonProps: { danger: true },
    onOk: async () => { await api(`/learning/groups/${g.id}`, { method: "DELETE" }); void qc.invalidateQueries({ queryKey: ["lr", "groups"] }); void qc.invalidateQueries({ queryKey: ["lr", "paths"] }); },
  });
  const columns: DataColumn<Group>[] = [
    { title: "Group", dataIndex: "name", render: (v, g) => (canEdit ? <a onClick={() => setEditing(g)}>{v}</a> : v) },
    { title: "Kind", dataIndex: "kind_label", grid: { filter: "choice" } },
    { title: "Members", key: "members", align: "right", grid: { value: (g) => g.members.length }, render: (_, g) => g.members.length },
    { title: "Paths", key: "paths", grid: { text: (g) => g.paths.map((p) => p.title).join(", ") }, render: (_, g) => g.paths.map((p) => p.title).join(", ") || <span className="kb-muted">None</span> },
    ...(canEdit ? [{ key: "actions", width: 60, render: (_: unknown, g: Group) => <Tooltip title="Delete"><Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label={`Delete ${g.name}`} onClick={() => remove(g)} /></Tooltip> }] : []),
  ];
  return (
    <SectionCard flush title="Groups" extra={canEdit ? <Button type="primary" icon={<UsergroupAddOutlined />} onClick={() => setEditing("new")}>New group</Button> : undefined}>
      {q.isError ? <ErrorState resource="groups" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
        <DataTable<Group> rowKey="id" size="small" loading={q.isLoading} columns={columns} dataSource={q.data?.groups ?? []} exportName="learner-groups"
          jsonKind="learner-groups" jsonRow={(g) => ({ name: g.name, kind: g.kind, description: g.description, members: g.members.map((m) => m.name) })}
          jsonImport={canEdit ? { onImport: async (rows) => {
            const have = new Set((q.data?.groups ?? []).map((g) => g.name.toLowerCase()));
            const all = people.data?.people ?? [];
            let added = 0;
            const failed: string[] = [];
            for (const r of rows) {
              const name = str(r.name).trim();
              if (!name || have.has(name.toLowerCase())) continue;  // already there: left as it is
              const members = (Array.isArray(r.members) ? r.members : []).map((m) => all.find((p) => p.name === str(m) || p.email.toLowerCase() === str(m).toLowerCase())?.user_id).filter((x): x is string => !!x);
              try { await api("/learning/groups", { method: "POST", body: { name, kind: ["team", "role", "batch"].includes(str(r.kind)) ? str(r.kind) : "team", description: str(r.description), member_ids: members } }); added++; }
              catch (e) { failed.push(`${name}: ${errMsg(e)}`); }
            }
            void qc.invalidateQueries({ queryKey: ["lr", "groups"] });
            return `${added} group(s) added${failed.length ? `; failed: ${failed.join("; ")}` : ""}`;
          } } : undefined}
          pagination={{ pageSize: 50, hideOnSinglePage: true }}
          locale={{ emptyText: <EmptyState compact title="No groups yet" description="Make a team, a role or an onboarding batch, then assign paths to it." /> }} />
      )}
      <GroupEditor group={editing} onClose={() => setEditing(null)} />
    </SectionCard>
  );
}

// ---------------------------------------------------------------- paths
function PathEditor({ path, canEdit, onClose }: { path: Path | "new" | null; canEdit: boolean; onClose: () => void }) {
  const isNew = path === "new";
  const courses = useCourses();
  const groups = useGroups();
  const detail = useQuery({ queryKey: ["lr", "path", path && path !== "new" ? path.id : ""], enabled: !!path && path !== "new",
    queryFn: () => api<PathDetail>(`/learning/paths/${(path as Path).id}`) });
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [items, setItems] = useState<PathCourse[]>([]);
  const [groupIds, setGroupIds] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const qc = useQueryClient();
  const refresh = useLrRefresh();
  const { message } = App.useApp();
  useEffect(() => {
    if (!path) return;
    if (path === "new") { setTitle(""); setDescription(""); setItems([]); setGroupIds([]); return; }
    setTitle(path.title); setDescription(path.description); setItems(path.courses); setGroupIds(path.groups.map((g) => g.id));
  }, [path]);
  const all = courses.data?.courses ?? [];
  const titleOf = (id: string) => all.find((c) => c.id === id)?.title ?? items.find((i) => i.course_id === id)?.title ?? "Course";
  const move = (i: number, by: number) => setItems((x) => { const y = [...x]; const [r] = y.splice(i, 1); y.splice(i + by, 0, r); return y; });
  const save = async () => {
    if (!title.trim()) { message.error("Give the path a title"); return; }
    setBusy(true);
    const body = { title, description, group_ids: groupIds, courses: items.map((i) => ({ course_id: i.course_id, prerequisite_id: i.prerequisite_id, due_days: i.due_days })) };
    try {
      const out = await api<Path & { enrolled: number }>(isNew ? "/learning/paths" : `/learning/paths/${(path as Path).id}`, { method: isNew ? "POST" : "PATCH", body });
      void qc.invalidateQueries({ queryKey: ["lr", "paths"] });
      void qc.invalidateQueries({ queryKey: ["lr", "groups"] });
      void qc.invalidateQueries({ queryKey: ["lr", "path"] });
      refresh();
      message.success(`Saved${out.enrolled ? `: ${out.enrolled} enrolment(s) added` : ""}`);
      onClose();
    } catch (e) { message.error(errMsg(e)); } finally { setBusy(false); }
  };
  const d = detail.data;
  return (
    <Drawer open={!!path} onClose={onClose} size={900} title={isNew ? "New learning path" : title} destroyOnHidden
      extra={canEdit ? <Space><Button onClick={onClose}>Cancel</Button><Button type="primary" loading={busy} onClick={() => void save()}>Save</Button></Space> : undefined}>
      <Form layout="vertical" disabled={!canEdit}>
        {canEdit && <JsonPort kind="learning-path" name={`path ${title}`} value={() => ({ title, description, courses: items.map((i) => ({ ...i, title: titleOf(i.course_id) })), groups: groupIds })}
          onImport={(r) => {
            if (typeof r.title === "string") setTitle(r.title);
            if (typeof r.description === "string") setDescription(r.description);
            if (Array.isArray(r.courses)) setItems((r.courses as Record<string, unknown>[]).map((c) => all.find((x) => x.title === str(c.title) || x.id === str(c.course_id)))
              .filter((c): c is NonNullable<typeof c> => !!c).map((c) => ({ course_id: c.id, prerequisite_id: null, due_days: null })));
          }} />}
        <Form.Item label="Title" required><Input aria-label="Path title" value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} placeholder="New joiner onboarding" /></Form.Item>
        <Form.Item label="Description"><Input.TextArea aria-label="Path description" value={description} maxLength={5000} autoSize onChange={(e) => setDescription(e.target.value)} /></Form.Item>
        <Form.Item label="Assigned to" help="Every member is enrolled in each course once. Someone already in a course keeps their enrolment and progress.">
          <Select aria-label="Groups" mode="multiple" optionFilterProp="label" value={groupIds} onChange={setGroupIds}
            options={(groups.data?.groups ?? []).map((g) => ({ value: g.id, label: `${g.name} (${g.kind_label}, ${g.members.length})` }))} />
        </Form.Item>
        <div className="lr-label">Courses, in order</div>
        {/* Order is the data here (up / down), so no sort or filter (DESIGN.md section 6 exception). */}
        <table className="pr-grid lr-path-edit">
          <thead><tr><th style={{ width: 40 }}>#</th><th>Course</th><th style={{ width: 240 }}>Usually done after (advice)</th><th style={{ width: 150 }}>Complete within</th><th style={{ width: 110 }} aria-label="Actions" /></tr></thead>
          <tbody>
            {items.map((it, i) => (
              <tr key={it.course_id}>
                <td>{i + 1}</td>
                <td>{titleOf(it.course_id)} {it.published === false && <StatusTag status="draft">Draft</StatusTag>}</td>
                <td><Select aria-label={`Prerequisite for ${titleOf(it.course_id)}`} allowClear size="small" style={{ width: "100%" }} value={it.prerequisite_id ?? undefined} placeholder="None"
                  onChange={(v) => setItems((x) => x.map((y, j) => (j === i ? { ...y, prerequisite_id: v ?? null } : y)))}
                  options={items.filter((o) => o.course_id !== it.course_id).map((o) => ({ value: o.course_id, label: titleOf(o.course_id) }))} /></td>
                <td><InputNumber aria-label={`Days to complete ${titleOf(it.course_id)}`} size="small" min={0} max={3650} value={it.due_days} placeholder="No due date" style={{ width: 130 }}
                  onChange={(v) => setItems((x) => x.map((y, j) => (j === i ? { ...y, due_days: v === null ? null : Number(v) } : y)))} suffix="days" /></td>
                <td><Space size={2}>
                  <Button size="small" type="text" icon={<ArrowUpOutlined />} disabled={i === 0} aria-label="Move up" onClick={() => move(i, -1)} />
                  <Button size="small" type="text" icon={<ArrowDownOutlined />} disabled={i === items.length - 1} aria-label="Move down" onClick={() => move(i, 1)} />
                  <Button size="small" type="text" danger icon={<MinusCircleOutlined />} aria-label={`Remove ${titleOf(it.course_id)}`}
                    onClick={() => setItems((x) => x.filter((_, j) => j !== i).map((y) => (y.prerequisite_id === it.course_id ? { ...y, prerequisite_id: null } : y)))} />
                </Space></td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan={5} className="kb-muted">No courses yet.</td></tr>}
          </tbody>
        </table>
        {canEdit && (
          <Select aria-label="Add a course" style={{ width: 360, marginTop: 8 }} placeholder="Add a course" value={null as unknown as string} showSearch optionFilterProp="label"
            options={all.filter((c) => !items.some((i) => i.course_id === c.id)).map((c) => ({ value: c.id, label: `${c.title}${c.published ? "" : " (draft)"}` }))}
            onChange={(v) => setItems((x) => [...x, { course_id: v, prerequisite_id: null, due_days: null, published: all.find((c) => c.id === v)?.published }])} />
        )}
      </Form>
      {d && d.learner_rows.length > 0 && (
        <SectionCard flush title="Learners on this path" style={{ marginTop: 24 }}>
          <DataTable rowKey="user_id" size="small" dataSource={d.learner_rows} exportName={`path-${d.title}`} pagination={{ pageSize: 50, hideOnSinglePage: true }}
            columns={[
              { title: "Learner", dataIndex: "name" },
              ...d.courses.map((c) => ({ title: c.title ?? "Course", key: c.course_id,
                grid: { text: (r: PathDetail["learner_rows"][number]) => r.courses[c.course_id]?.status_label ?? "", filter: "choice" as const },
                render: (_: unknown, r: PathDetail["learner_rows"][number]) => { const x = r.courses[c.course_id]; return x ? <Space size={4}><CourseStatusTag status={x.status} />{x.overdue && <StatusTag tone="red">Overdue</StatusTag>}</Space> : null; } })),
              { title: "Completed", dataIndex: "completed", align: "right" as const, render: (v: number) => `${v} / ${d.courses.length}` },
            ]} />
        </SectionCard>
      )}
    </Drawer>
  );
}

function PathsTab({ canEdit }: { canEdit: boolean }) {
  const q = usePaths();
  const courses = useCourses();
  const groups = useGroups();
  const [params, setParams] = useSearchParams();
  const editingId = params.get("path");
  const editing: Path | "new" | null = editingId === "new" ? "new" : (q.data?.paths.find((p) => p.id === editingId) ?? null);
  const setEditing = (v: string | null) => { const p = new URLSearchParams(params); if (v) p.set("path", v); else p.delete("path"); setParams(p, { replace: true }); };
  const qc = useQueryClient();
  const { modal } = App.useApp();
  const remove = (p: Path) => modal.confirm({
    title: `Delete the path "${p.title}"?`, content: "Enrolments and progress stay; the courses are no longer grouped.", okText: "Delete", okButtonProps: { danger: true },
    onOk: async () => { await api(`/learning/paths/${p.id}`, { method: "DELETE" }); void qc.invalidateQueries({ queryKey: ["lr", "paths"] }); void qc.invalidateQueries({ queryKey: ["lr", "groups"] }); },
  });
  const columns: DataColumn<Path>[] = [
    { title: "Path", dataIndex: "title", render: (v, p) => <a onClick={() => setEditing(p.id)}>{v}</a> },
    { title: "Courses", key: "courses", grid: { text: (p) => p.courses.map((c) => c.title).join(" → ") }, render: (_, p) => p.courses.map((c) => c.title).join(" → ") },
    { title: "Assigned to", key: "groups", grid: { text: (p) => p.groups.map((g) => g.name).join(", ") }, render: (_, p) => p.groups.map((g) => g.name).join(", ") || <span className="kb-muted">Nobody yet</span> },
    { title: "Learners", dataIndex: "learners", align: "right" },
    { title: "Courses completed", key: "done", align: "right", grid: { value: (p) => (p.possible ? p.completions / p.possible : 0), text: (p) => `${p.completions} / ${p.possible}` },
      render: (_, p) => `${p.completions} / ${p.possible}` },
    { title: "Updated", dataIndex: "updated_at", grid: { text: (p) => fmtDate(p.updated_at) }, render: (v) => fmtDate(v) },
    ...(canEdit ? [{ key: "actions", width: 60, render: (_: unknown, p: Path) => <Tooltip title="Delete"><Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label={`Delete ${p.title}`} onClick={() => remove(p)} /></Tooltip> }] : []),
  ];
  return (
    <SectionCard flush title="Learning paths" extra={canEdit ? <Button type="primary" icon={<PlusOutlined />} onClick={() => setEditing("new")}>New path</Button> : undefined}>
      {q.isError ? <ErrorState resource="paths" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
        <DataTable<Path> rowKey="id" size="small" loading={q.isLoading} columns={columns} dataSource={q.data?.paths ?? []} exportName="learning-paths"
          jsonKind="learning-paths" jsonRow={(p) => ({ title: p.title, description: p.description, courses: p.courses.map((c) => ({ title: c.title, due_days: c.due_days,
            prerequisite: p.courses.find((x) => x.course_id === c.prerequisite_id)?.title ?? null })), groups: p.groups.map((g) => g.name) })}
          jsonImport={canEdit ? { onImport: async (rows) => {
            const have = new Set((q.data?.paths ?? []).map((p) => p.title.toLowerCase()));
            const all = courses.data?.courses ?? [];
            let added = 0;
            const failed: string[] = [];
            for (const r of rows) {
              const title = str(r.title).trim();
              if (!title || have.has(title.toLowerCase())) continue;  // already there: left as it is
              const cs = (Array.isArray(r.courses) ? r.courses : []) as Record<string, unknown>[];
              const byTitle = (t: string) => all.find((c) => c.title.toLowerCase() === t.toLowerCase())?.id;
              const items = cs.map((c) => ({ course_id: byTitle(str(c.title)), due_days: typeof c.due_days === "number" ? c.due_days : null,
                prerequisite_id: c.prerequisite ? byTitle(str(c.prerequisite)) ?? null : null })).filter((c) => !!c.course_id);
              const gids = ((Array.isArray(r.groups) ? r.groups : []) as unknown[]).map((g) => groups.data?.groups.find((x) => x.name === str(g))?.id).filter(Boolean);
              try { await api("/learning/paths", { method: "POST", body: { title, description: str(r.description), courses: items, group_ids: gids } }); added++; }
              catch (e) { failed.push(`${title}: ${errMsg(e)}`); }
            }
            void qc.invalidateQueries({ queryKey: ["lr", "paths"] });
            return `${added} path(s) added${failed.length ? `; failed: ${failed.join("; ")}` : ""}`;
          } } : undefined}
          pagination={{ pageSize: 50, hideOnSinglePage: true }}
          locale={{ emptyText: <EmptyState compact title="No learning paths yet" description="Group existing courses into an ordered path, then assign it to a team, role or onboarding batch." /> }} />
      )}
      <PathEditor path={editing} canEdit={canEdit} onClose={() => setEditing(null)} />
    </SectionCard>
  );
}

export default function Paths() {
  const { user } = useAuth();
  const canEdit = atLeast(user, "admin");
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") ?? "paths";
  return (
    <PageContainer width="list" className="lr-stack">
      <PageHeader title="Learning paths" subtitle={canEdit ? "Ordered courses for a team, role or onboarding batch. Assigning enrols each member once; prerequisites are advice, not locks."
        : "Paths and groups set by the firm's admins."} />
      <Tabs activeKey={tab} onChange={(k) => { const p = new URLSearchParams(params); p.set("tab", k); p.delete("path"); setParams(p, { replace: true }); }} items={[
        { key: "paths", label: <span><TeamOutlined /> Paths</span>, children: <PathsTab canEdit={canEdit} /> },
        { key: "groups", label: <span><UsergroupAddOutlined /> Groups</span>, children: <GroupsTab canEdit={canEdit} /> },
      ]} />
    </PageContainer>
  );
}

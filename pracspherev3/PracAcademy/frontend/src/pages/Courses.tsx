/** Course catalogue (Odoo eLearning "Courses"): cards with progress, grouped by track (Functional, Technical) and
 * category; managers add courses or load them from the course library. */
import { AppstoreAddOutlined, ClockCircleOutlined, PlusOutlined, ReadOutlined, SearchOutlined, TeamOutlined, TrophyOutlined } from "@ant-design/icons";
import { App, Button, Form, Input, Modal, Progress, Segmented, Select } from "antd";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { coverCss, errMsg, fmtMinutes } from "../common";
import PageContainer from "../components/layout/PageContainer";
import { EmptyState, ErrorState, LoadingState, NoResultsState, PageHeader, StatCard, StatGrid, StatusTag, errorStatus, FormJson } from "../components/ui";
import { categoryOptions, useCourses, useLrRefresh, useMe } from "../learning/api";
import { courseHref } from "../learning/links";
import "../learning/learning.css";
import { CourseStatusTag, DueTag } from "../learning/status";
import { LEVEL_LABEL, type CourseCard, type CourseDetail, type TrackInfo } from "../learning/types";

export function CourseTile({ c }: { c: CourseCard }) {
  const pct = c.lessons ? Math.round((100 * c.done) / c.lessons) : 0;
  return (
    <Link to={courseHref(c)} className="lr-card">
      <div className="lr-card__cover" style={{ background: coverCss(c.cover || "sky") }}>
        <span className="lr-card__level">{LEVEL_LABEL[c.level]}</span>
      </div>
      <div className="lr-card__body">
        <div className="lr-card__tags">
          <StatusTag tone="slate" outline>{c.category_label}</StatusTag>
          {!c.published && <StatusTag status="draft">Draft</StatusTag>}
          {c.enrolled && <CourseStatusTag status={c.status} />}
          {c.enrolled && !c.completed && c.due_on && <DueTag on={c.due_on} overdue={c.due_on < new Date().toISOString().slice(0, 10)} />}
          {c.enroll_policy === "invite" && <StatusTag tone="slate">On invitation</StatusTag>}
          {c.certificate && <StatusTag tone="purple" icon={<TrophyOutlined />}>Certificate</StatusTag>}
        </div>
        <h3 className="lr-card__title">{c.title}</h3>
        <p className="lr-card__summary">{c.summary || " "}</p>
        <div className="lr-card__meta">
          <span><ReadOutlined /> {c.lessons} content{c.lessons === 1 ? "" : "s"}</span>
          {c.duration_min > 0 && <span><ClockCircleOutlined /> {fmtMinutes(c.duration_min)}</span>}
          <span><TeamOutlined /> {c.attendees}</span>
        </div>
        {c.enrolled && <Progress percent={pct} size="small" status={c.completed ? "success" : "active"} format={() => `${c.done} / ${c.lessons} done`} />}
        {c.tags.length > 0 && <div className="lr-card__chips">{c.tags.map((t) => <span key={t} className="lr-chip">{t}</span>)}</div>}
      </div>
    </Link>
  );
}

export default function Courses() {
  const q = useCourses();
  const me = useMe();
  const navigate = useNavigate();
  const refresh = useLrRefresh();
  const { message } = App.useApp();
  const [search, setSearch] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [scope, setScope] = useState<"all" | "mine" | "todo">("all");
  const [track, setTrack] = useState<"all" | TrackInfo["key"]>("all");
  const [category, setCategory] = useState<string | undefined>();
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();

  const all = q.data?.courses ?? [];
  const tracks = q.data?.tracks ?? [];
  const tagOptions = useMemo(() => Array.from(new Set(all.flatMap((c) => c.tags))).sort().map((t) => ({ value: t, label: t })), [all]);
  const list = all.filter((c) => {
    if (scope === "mine" && !c.enrolled) return false;
    if (scope === "todo" && (!c.enrolled || c.completed)) return false;
    if (track !== "all" && c.track !== track) return false;
    if (category !== undefined && c.category !== category) return false;
    if (tags.length && !tags.every((t) => c.tags.includes(t))) return false;
    const s = search.trim().toLowerCase();
    return !s || `${c.title} ${c.summary} ${c.tags.join(" ")}`.toLowerCase().includes(s);
  });
  const filtered = !!search.trim() || tags.length > 0 || scope !== "all" || track !== "all" || category !== undefined;
  const reset = () => { setSearch(""); setTags([]); setScope("all"); setTrack("all"); setCategory(undefined); };
  const catChoices = (track === "all" ? tracks : tracks.filter((t) => t.key === track))
    .flatMap((t) => categoryOptions(tracks, t.key).map((o) => ({ ...o, value: o.value, label: track === "all" ? `${t.label} · ${o.label}` : o.label, track: t.key })));
  const groups = groupCourses(list, tracks);

  const create = async () => {
    const v = await form.validateFields();
    try {
      const c = await api<CourseDetail>("/learning/courses", { method: "POST", body: v });
      refresh();
      setCreating(false);
      form.resetFields();
      navigate(`${courseHref(c)}/edit`);
    } catch (e) { message.error(errMsg(e)); }
  };

  return (
    <PageContainer width="list" className="lr-stack">
      <PageHeader title="Courses" subtitle="Training for the team: read, watch, take the quizzes, and earn points and certificates."
        actions={q.data?.can_edit ? <>
          <Button icon={<AppstoreAddOutlined />} onClick={() => navigate("/course-library")}>Course library</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreating(true)}>New course</Button>
        </> : undefined} />
      <StatGrid>
        <StatCard label="Courses open to you" value={all.filter((c) => c.published).length} tone="blue" icon={<ReadOutlined />} />
        <StatCard label="My courses" value={me.data?.courses ?? 0} tone="orange" icon={<TeamOutlined />} to="/learning" />
        <StatCard label="Completed" value={me.data?.completed ?? 0} tone="green" icon={<TrophyOutlined />} to="/learning" />
        <StatCard label="My points" value={me.data?.points ?? 0} tone="purple" icon={<TrophyOutlined />}
          hint={me.data?.rank ? `Rank ${me.data.rank} in the firm` : undefined} to="/leaderboard" />
      </StatGrid>
      <div className="lr-toolbar">
        <Input allowClear prefix={<SearchOutlined />} placeholder="Search courses" value={search} onChange={(e) => setSearch(e.target.value)}
          style={{ maxWidth: 320 }} aria-label="Search courses" />
        <Segmented value={track} onChange={(v) => { setTrack(v as typeof track); setCategory(undefined); }}
          options={[{ value: "all", label: "All tracks" }, ...tracks.map((t) => ({ value: t.key, label: t.label }))]} aria-label="Track" />
        <Select allowClear placeholder="Category" value={category === undefined ? undefined : `${track === "all" ? (all.find((c) => c.category === category)?.track ?? "") : track}|${category}`}
          onChange={(v?: string) => { if (!v) { setCategory(undefined); return; } const [t, k] = v.split("|"); if (track === "all") setTrack(t as TrackInfo["key"]); setCategory(k); }}
          options={catChoices.map((o) => ({ value: `${o.track}|${o.value}`, label: o.label }))} style={{ minWidth: 200 }} aria-label="Filter by category" />
        <Select mode="multiple" allowClear placeholder="Tags" value={tags} onChange={setTags} options={tagOptions} style={{ minWidth: 200 }} aria-label="Filter by tag" />
        <Segmented value={scope} onChange={(v) => setScope(v as typeof scope)}
          options={[{ value: "all", label: "All" }, { value: "mine", label: "My courses" }, { value: "todo", label: "To finish" }]} />
        {filtered && <Button type="link" onClick={reset}>Reset</Button>}
      </div>
      {q.isLoading ? <LoadingState rows={6} /> : q.isError ? <ErrorState resource="courses" status={errorStatus(q.error)} onRetry={() => void q.refetch()} />
        : list.length === 0 ? (filtered ? <NoResultsState onClear={reset} />
          : <EmptyState title="No courses yet" icon={<ReadOutlined />}
              description={q.data?.can_edit ? "Load ready-made courses from the course library, or create your own: an onboarding path, a procedure walk-through or a law update." : "Courses published by the firm appear here."}
              actions={q.data?.can_edit ? <Button type="primary" icon={<AppstoreAddOutlined />} onClick={() => navigate("/course-library")}>Open the course library</Button> : undefined} />)
        : groups.map((g) => (
          <section key={g.key} className="lr-group" aria-label={g.title}>
            <h2 className="lr-group__title">{g.title} <span className="lr-group__count">{g.courses.length}</span></h2>
            <div className="lr-grid">{g.courses.map((c) => <CourseTile key={c.id} c={c} />)}</div>
          </section>
        ))}

      <Modal open={creating} title="New course" okText="Create and add contents" onOk={() => void create()} onCancel={() => setCreating(false)} destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ level: "beginner", track: "functional", category: "" }}>
          <FormJson form={form} kind="course" accepts={["courses"]} />
          <Form.Item name="title" label="Title" rules={[{ required: true, message: "Give the course a title" }]}><Input maxLength={300} autoFocus /></Form.Item>
          <Form.Item name="summary" label="One-line summary"><Input maxLength={500} /></Form.Item>
          <Form.Item name="level" label="Level">
            <Select options={Object.entries(LEVEL_LABEL).map(([value, label]) => ({ value, label }))} />
          </Form.Item>
          <div className="pr-grid--2" style={{ display: "grid", gap: 12 }}>
            <Form.Item name="track" label="Track">
              <Select options={tracks.map((t) => ({ value: t.key, label: t.label }))} onChange={() => form.setFieldValue("category", "")} />
            </Form.Item>
            <Form.Item noStyle shouldUpdate={(a, b) => a.track !== b.track}>
              {() => <Form.Item name="category" label="Category"><Select options={categoryOptions(tracks, form.getFieldValue("track"))} /></Form.Item>}
            </Form.Item>
          </div>
        </Form>
      </Modal>
    </PageContainer>
  );
}

/** Courses in catalogue order: each track, then its categories in the order the server lists them, "Other" last. */
function groupCourses(list: CourseCard[], tracks: TrackInfo[]) {
  const out: { key: string; title: string; courses: CourseCard[] }[] = [];
  for (const t of tracks) {
    for (const cat of [...t.categories, { key: "", label: "Other" }]) {
      const courses = list.filter((c) => c.track === t.key && c.category === cat.key);
      if (courses.length) out.push({ key: `${t.key}|${cat.key}`, title: `${t.label} · ${cat.label}`, courses });
    }
  }
  const known = new Set(out.flatMap((g) => g.courses.map((c) => c.id)));
  const rest = list.filter((c) => !known.has(c.id));  // a category the server no longer lists
  if (rest.length) out.push({ key: "rest", title: "Other", courses: rest });
  return out;
}

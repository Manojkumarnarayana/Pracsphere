import { DislikeOutlined, LikeOutlined, PlusOutlined, SearchOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Col, Input, Modal, Row, Select, Space, Table, Typography } from "antd";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { fromHtml, toHtml } from "../lib/format";
import { ErrorBox, fmtTime, Html, opts, Page, PageHead, plain, qs, StatusTag, useAct, useCan } from "../components/common";
import ToneTag from "../components/ui/StatusTag";
import SectionCard from "../components/ui/SectionCard";

export default function Kb() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const canWrite = useCan("member");
  const isAdmin = useCan("admin");
  const cats = useQuery({ queryKey: ["kb-cats"], queryFn: () => api<{ items: any[] }>("/kb/categories") });
  const q = useQuery({ queryKey: ["kb", f.q, f.category_id, f.status], queryFn: () => api<Page<any>>(`/kb/articles?${qs({ q: f.q, category_id: f.category_id, status: f.status, limit: 100 })}`) });
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const create = useAct((b) => api<any>("/kb/articles", { method: "POST", body: b }), [["kb"]], "Draft created");
  const addCat = useAct((b) => api("/kb/categories", { method: "POST", body: b }), [["kb-cats"]], "Category added");
  const cname = Object.fromEntries((cats.data?.items || []).map((c) => [c.id, c.name]));
  return (
    <div>
      <PageHead title="Knowledge base" sub="Firm procedures, checklists and how-tos; client-visible articles also appear in the client portal"
        extra={canWrite && <Button type="primary" icon={<PlusOutlined />} onClick={() => setAdding(true)}>New article</Button>} />
      <Row gutter={16}>
        <Col xs={24} md={6}>
          <SectionCard title="Categories" extra={isAdmin && <Button type="link" onClick={() => {
            const n = window.prompt("Category name");
            if (n) addCat.mutate({ name: n });
          }}>Add</Button>}>
            <div><a onClick={() => setSp(qs({ ...f, category_id: undefined }))} style={{ fontWeight: !f.category_id ? 600 : undefined }}>All</a></div>
            {(cats.data?.items || []).map((c) => <div key={c.id}><a onClick={() => setSp(qs({ ...f, category_id: c.id }))}
              style={{ fontWeight: f.category_id === c.id ? 600 : undefined }}>{c.name}</a></div>)}
          </SectionCard>
        </Col>
        <Col xs={24} md={18}>
          <Space style={{ marginBottom: 12 }} wrap>
            <Input.Search allowClear prefix={<SearchOutlined />} placeholder="Search published articles" style={{ width: 320 }} defaultValue={f.q}
              onSearch={(v) => setSp(qs({ ...f, q: v }))} />
            <Select allowClear placeholder="Status" style={{ width: 140 }} value={f.status} onChange={(v) => setSp(qs({ ...f, status: v }))} options={opts(["draft", "published", "archived"])} />
          </Space>
          {f.q && <Typography.Paragraph type="secondary">Search covers published articles only.</Typography.Paragraph>}
          <ErrorBox error={q.error} />
          <Table<any> rowKey="id" size="middle" loading={q.isLoading} dataSource={q.data?.items} onRow={(r) => ({ onClick: () => nav(`/kb/${r.slug}`), className: "clickable-row" })}
            columns={[
              { title: "Title", dataIndex: "title", render: (v, r) => <Space orientation="vertical" size={0}><Link to={`/kb/${r.slug}`}>{v}</Link>
                <span>{(r.tags || []).map((t: string) => <ToneTag tone="slate" key={t}>{t}</ToneTag>)}</span></Space> },
              { title: "Category", dataIndex: "category_id", width: 160, render: (c) => cname[c] || "—" },
              { title: "Status", dataIndex: "status", width: 110, render: (s) => <StatusTag s={s} /> },
              { title: "Visibility", dataIndex: "visibility", width: 130, render: (v) => (v === "client_visible" ? <ToneTag tone="blue">Client portal</ToneTag> : "Staff") },
              { title: "Helpful", width: 100, render: (_, r) => `${r.helpful?.yes || 0} / ${(r.helpful?.yes || 0) + (r.helpful?.no || 0)}` },
              { title: "Updated", dataIndex: "updated_at", width: 170, render: fmtTime },
            ]} />
        </Col>
      </Row>
      <Modal title="New article" open={adding} okButtonProps={{ disabled: title.trim().length < 2 }} onCancel={() => setAdding(false)}
        onOk={async () => { const a = await create.mutateAsync({ title, category_id: f.category_id || null }); setAdding(false); setTitle(""); nav(`/kb/${a.slug}?edit=1`); }}>
        <Input autoFocus placeholder="Title" value={title} onChange={(x) => setTitle(x.target.value)} />
      </Modal>
    </div>
  );
}

export function KbArticle() {
  const { slug } = useParams();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const canWrite = useCan("member");
  const isManager = useCan("manager");
  const q = useQuery({ queryKey: ["kb-article", slug], queryFn: () => api<any>(`/kb/articles/by-slug/${slug}`) });
  const a = q.data;
  const full = useQuery({ queryKey: ["kb-full", a?.id], enabled: !!a, queryFn: () => api<any>(`/kb/articles/${a.id}`) });
  const versions = useQuery({ queryKey: ["kb-versions", a?.id], enabled: !!a && sp.get("versions") === "1", queryFn: () => api<{ items: any[] }>(`/kb/articles/${a.id}/versions`) });
  const art = full.data || a;
  const inv = [["kb-article", slug], ["kb-full", a?.id], ["kb-versions", a?.id], ["kb"]];
  const patch = useAct((b) => api<any>(`/kb/articles/${a.id}`, { method: "PATCH", body: b }), inv, "Saved as a new draft version");
  const publish = useAct(() => api(`/kb/articles/${a.id}/publish`, { method: "POST", body: {} }), inv, "Published");
  const restore = useAct((vid) => api(`/kb/articles/${a.id}/versions/${vid}/restore`, { method: "POST" }), inv, "Restored as the newest draft");
  const vote = useAct((b) => api(`/kb/articles/${a.id}/feedback`, { method: "POST", body: b }), inv, "Thanks for the feedback");
  const editing = sp.get("edit") === "1";
  const [text, setText] = useState("");
  const [meta, setMeta] = useState({ title: "", slug: "", tags: "" });
  useEffect(() => {
    if (art?.draft) {
      setText(fromHtml(art.draft.content || ""));
      setMeta({ title: art.title, slug: art.slug, tags: (art.tags || []).join(", ") });
    }
  }, [art?.draft?.version_id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (a?.redirected_from && a.slug !== slug) nav(`/kb/${a.slug}`, { replace: true }); }, [a, slug, nav]);
  if (q.error) return <ErrorBox error={q.error} />;
  if (!art) return null;
  const shown = art.published || art.draft;
  return (
    <div>
      <PageHead title={<Space>{art.title}<StatusTag s={art.status} />{art.visibility === "client_visible" && <ToneTag tone="blue">Client portal</ToneTag>}</Space>}
        sub={<><Link to="/kb">Knowledge base</Link> · /kb/{art.slug}{art.published_at && ` · published ${fmtTime(art.published_at)}`}</>}
        extra={<>
          {canWrite && !editing && <Button onClick={() => setSp({ edit: "1" })}>Edit</Button>}
          {isManager && art.draft && art.draft.version_id !== art.published?.version_id && <Button type="primary" onClick={() => publish.mutate({})}>Publish v{art.draft.version_number}</Button>}
          {canWrite && <Button onClick={() => patch.mutate({ visibility: art.visibility === "client_visible" ? "staff" : "client_visible" })}>
            {art.visibility === "client_visible" ? "Make staff-only" : "Show in client portal"}</Button>}
          <Button onClick={() => setSp(sp.get("versions") === "1" ? {} : { versions: "1" })}>Versions</Button>
        </>} />
      {editing ? (
        <SectionCard>
          <Space orientation="vertical" style={{ width: "100%" }}>
            <Space wrap>
              <Input addonBefore="Title" value={meta.title} onChange={(x) => setMeta({ ...meta, title: x.target.value })} style={{ width: 360 }} />
              <Input addonBefore="Slug" value={meta.slug} onChange={(x) => setMeta({ ...meta, slug: x.target.value })} style={{ width: 300 }} />
              <Input addonBefore="Tags" value={meta.tags} onChange={(x) => setMeta({ ...meta, tags: x.target.value })} style={{ width: 280 }} />
            </Space>
            <Typography.Text type="secondary">Blank line between paragraphs · lines starting "- " make a list · "## " makes a heading. Changing the slug keeps the old address working.</Typography.Text>
            <Input.TextArea rows={16} value={text} onChange={(x) => setText(x.target.value)} />
            <Space>
              <Button type="primary" loading={patch.isPending} onClick={async () => {
                const out = await patch.mutateAsync({ title: meta.title, slug: meta.slug !== art.slug ? meta.slug : undefined, content: toHtml(text),
                  tags: meta.tags.split(",").map((t) => t.trim()).filter(Boolean) });
                nav(`/kb/${out.slug}`);
              }}>Save draft</Button>
              <Button onClick={() => setSp({})}>Cancel</Button>
            </Space>
          </Space>
        </SectionCard>
      ) : (
        <Row gutter={16}>
          <Col xs={24} lg={sp.get("versions") === "1" ? 16 : 24}>
            <SectionCard>
              {!art.published && <Alert type="info" showIcon style={{ marginBottom: 12 }} title="Not published yet: staff see the draft; search and the portal do not." />}
              {art.published && art.draft && art.draft.version_id !== art.published.version_id && <Alert type="warning" showIcon style={{ marginBottom: 12 }}
                title={`Draft v${art.draft.version_number} is newer than the published v${art.published.version_number}.`} />}
              {shown?.content ? <Html html={shown.content} /> : <Typography.Text type="secondary">No content yet</Typography.Text>}
              <div style={{ marginTop: 24, display: "flex", gap: 8, alignItems: "center" }}>
                <Typography.Text type="secondary">Was this helpful?</Typography.Text>
                <Button size="small" icon={<LikeOutlined />} type={art.my_vote?.helpful === true ? "primary" : "default"} onClick={() => vote.mutate({ helpful: true })}>{art.helpful?.yes || 0}</Button>
                <Button size="small" icon={<DislikeOutlined />} type={art.my_vote?.helpful === false ? "primary" : "default"} onClick={() => vote.mutate({ helpful: false })}>{art.helpful?.no || 0}</Button>
              </div>
            </SectionCard>
          </Col>
          {sp.get("versions") === "1" && <Col xs={24} lg={8}>
            <SectionCard title="Versions">
              <Table<any> rowKey="id" size="small" pagination={false} dataSource={versions.data?.items} columns={[
                { title: "v", dataIndex: "version_number", width: 40 }, { title: "By", dataIndex: "created_by" },
                { title: "", width: 80, render: (_, v) => canWrite && <Button size="small" type="link" onClick={() => restore.mutate(v.id)}>Restore</Button> }]}
                expandable={{ expandedRowRender: (v) => <Typography.Paragraph ellipsis={{ rows: 4 }}>{plain(v.content)}</Typography.Paragraph> }} />
            </SectionCard>
          </Col>}
        </Row>
      )}
    </div>
  );
}

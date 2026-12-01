import StatusTag from "../components/ui/StatusTag";
import PageHeader from "../components/ui/PageHeader";
import { ClockCircleOutlined, CopyOutlined, FileTextOutlined, SearchOutlined, StarFilled, StarOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Card, Col, Empty, Input, Row, Segmented, Space, Spin, Tooltip, Typography } from "antd";
import { useMemo, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { Category, Template, TemplateDetail } from "../api/types";
import { atLeast, useAuth } from "../auth";
import { errorText, ErrorBox } from "../components/common";
import ToneTag from "../components/ui/StatusTag";

export default function Library() {
  const { code } = useParams();
  const nav = useNavigate();
  const [lsp] = useSearchParams();
  // "New draft for <client>" from Client documents: carry the client and preselect it as a party where it fits
  const carry = lsp.get("client") ? `?client=${lsp.get("client")}&party=${lsp.get("client")}` : "";
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [view, setView] = useState<"all" | "favourites">("all");
  const cats = useQuery({ queryKey: ["categories"], queryFn: () => api<Category[]>("/categories") });
  const tpls = useQuery({ queryKey: ["templates"], queryFn: () => api<Template[]>("/templates") });
  const recent = useQuery({ queryKey: ["templates", "recent"], queryFn: () => api<Template[]>("/templates?recent=true") });

  const fav = useMutation({
    mutationFn: (t: Template) => api(`/templates/${t.id}/favourite`, { method: t.favourite ? "DELETE" : "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["templates"] }),
  });
  const customise = useMutation({
    mutationFn: (t: Template) => api<TemplateDetail>(`/templates/${t.id}/copy`, { method: "POST" }),
    onSuccess: (t) => { message.success("Copied. Edit and publish your version."); qc.invalidateQueries({ queryKey: ["templates"] }); nav(`/templates/${t.id}`); },
    onError: (e) => message.error(errorText(e)),
  });

  const cat = cats.data?.find((c) => c.code === code);
  const term = q.trim().toLowerCase();
  // sub-deeds (LIB-04) are listed under their main type unless the user is searching
  const subs = useMemo(() => {
    const m: Record<string, Template[]> = {};
    for (const t of tpls.data || []) if (t.parent_template_id) (m[t.parent_template_id] ||= []).push(t);
    return m;
  }, [tpls.data]);
  const shown = useMemo(() => (tpls.data || []).filter((t) =>
    (!code || t.category_code === code) && (view === "all" || t.favourite) && (term || view === "favourites" || !t.parent_template_id) &&
    (!term || `${t.title} ${t.sub_label} ${t.category_name}`.toLowerCase().includes(term))), [tpls.data, code, view, term]);

  if (cats.isLoading || tpls.isLoading) return <Spin />;
  const searching = !!term || view === "favourites";

  return (
    <div>
      <PageHeader title={cat ? cat.name : "Template library"}
        subtitle={cat ? <a onClick={() => nav("/library")}>All categories</a> : `${cats.data?.length} categories · ${tpls.data?.length} templates`}
        actions={
        <Space wrap>
          <Segmented value={view} onChange={(v) => setView(v as "all" | "favourites")} options={[{ value: "all", label: "All" }, { value: "favourites", label: "Favourites" }]} />
          <Input allowClear prefix={<SearchOutlined />} placeholder="Search templates" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 280 }} />
        </Space>
        } />
      <ErrorBox error={cats.error || tpls.error} />

      {!code && !searching && !!recent.data?.length && (
        <Card size="small" title={<Space><ClockCircleOutlined />Recently used</Space>} style={{ marginBottom: 16 }}>
          <Space wrap>{recent.data.map((t) => <Button key={t.id} onClick={() => nav(`/generate/${t.id}${carry}`)}>{t.sub_label || t.title}</Button>)}</Space>
        </Card>
      )}
      {!code && !searching ? (
        <Row gutter={[16, 16]} align="stretch">
          {cats.data?.map((c) => (
            <Col key={c.id} xs={24} sm={12} lg={8} xl={6} style={{ display: "flex" }}>
              <Card hoverable onClick={() => nav(`/library/${c.code}`)} style={{ width: "100%", height: "100%" }} styles={{ body: { padding: 16 } }}>
                <Space align="start">
                  <FileTextOutlined style={{ fontSize: 22, color: "var(--pr-primary)" }} />
                  <div>
                    <Typography.Text strong>{c.name}</Typography.Text>
                    <div><Typography.Text type="secondary">{c.template_count} template{c.template_count === 1 ? "" : "s"}</Typography.Text></div>
                  </div>
                </Space>
              </Card>
            </Col>
          ))}
        </Row>
      ) : shown.length === 0 ? <Empty description="No templates match" /> : (
        <Row gutter={[16, 16]}>
          {shown.map((t) => (
            <Col key={t.id} xs={24} md={12} xl={8}>
              <Card size="small" title={t.sub_label || t.title}
                extra={<Tooltip title={t.favourite ? "Remove favourite" : "Add to favourites"}>
                  <Button type="text" size="small" aria-label="Favourite" icon={t.favourite ? <StarFilled style={{ color: "var(--pr-orange)" }} /> : <StarOutlined />} onClick={() => fav.mutate(t)} />
                </Tooltip>}
                actions={[
                  <Button key="use" type="link" onClick={() => nav(`/generate/${t.id}${carry}`)}>Use template</Button>,
                  ...(atLeast(user, "admin") ? [<Button key="cp" type="link" icon={<CopyOutlined />} loading={customise.isPending} onClick={() => customise.mutate(t)}>Customise</Button>] : []),
                ]}>
                <Space wrap size={4}>
                  {searching && <ToneTag tone="slate">{t.category_name}</ToneTag>}
                  {t.is_system ? <StatusTag tone="blue">System</StatusTag> : <StatusTag tone="orange">Firm</StatusTag>}
                  {t.current_version_no && <ToneTag tone="slate">v{t.current_version_no}</ToneTag>}
                </Space>
                {!!subs[t.id]?.length && <div style={{ marginTop: 8 }}><Typography.Text type="secondary">Sub-deeds: </Typography.Text>
                  <Space wrap size={4}>{subs[t.id].map((x) => <Button key={x.id} size="small" type="dashed" onClick={() => nav(`/generate/${x.id}${carry}`)}>{x.sub_label || x.title}</Button>)}</Space></div>}
              </Card>
            </Col>
          ))}
        </Row>
      )}
    </div>
  );
}

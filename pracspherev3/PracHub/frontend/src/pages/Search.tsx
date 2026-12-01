import { ExportOutlined, SearchOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Input, Select, Space, Typography } from "antd";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { fmtDateTime } from "../components/common";
import PageContainer from "../components/layout/PageContainer";
import { EmptyState, ErrorState, errorStatus, LoadingState, PageHeader, SectionCard, StatusTag } from "../components/ui";

interface Hit { type: string; id: string; title: string; snippet: string; url: string; updated_at: string | null }
interface AppAnswer {
  app_key: string; name: string; status: "ok" | "timeout" | "error" | "denied"; detail: string; web_url?: string;
  types: string[]; truncated: boolean; latency_ms: number; count: number; items: Hit[];
}
interface Answer { query: string; total: number; not_answered: string[]; apps: AppAnswer[] }

const label = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

function AppStatus({ a }: { a: AppAnswer }) {
  if (a.status === "ok") return <StatusTag tone={a.count ? "green" : "slate"} data-testid={`status-${a.app_key}`}>{a.count} result{a.count === 1 ? "" : "s"}</StatusTag>;
  if (a.status === "denied") return <StatusTag tone="slate" data-testid={`status-${a.app_key}`}>No access</StatusTag>;
  return <StatusTag tone="orange" data-testid={`status-${a.app_key}`} title={a.detail}>Not answered</StatusTag>;
}

/** Links stay inside PracHub for its own records; other apps open in a new tab at web_url + the app's own path. */
function HitTitle({ a, h }: { a: AppAnswer; h: Hit }) {
  if (!a.web_url) return <Link to={h.url}>{h.title}</Link>;
  return <a href={a.web_url + h.url} target="_blank" rel="noopener noreferrer">{h.title} <ExportOutlined style={{ fontSize: 11 }} /></a>;
}

/** Search across apps (gap1 P1-08, contract 15). Each app answers with your own access; nothing is copied into PracHub. */
export default function Search() {
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const q = (params.get("q") || "").trim();
  const type = params.get("type") || "";
  const res = useQuery({
    queryKey: ["federated-search", q],
    enabled: q.length >= 2,
    staleTime: 0, gcTime: 0, retry: false,
    queryFn: ({ signal }) => api<Answer>(`/federated-search?${new URLSearchParams({ q, limit: "10" })}`, { signal }),
  });
  const types = Array.from(new Set((res.data?.apps || []).flatMap((a) => a.items.map((i) => i.type)))).sort();
  const apps = (res.data?.apps || []).map((a) => ({ ...a, shown: type ? a.items.filter((i) => i.type === type) : a.items }));
  const shownTotal = apps.reduce((n, a) => n + a.shown.length, 0);
  return (
    <PageContainer>
      <PageHeader title="Search" subtitle="Clients, documents, filings, jobs, notices and records across the apps you use. Each app shows only what you can open there." />
      <Space wrap style={{ marginBottom: 16 }}>
        <Input.Search key={q} defaultValue={q} placeholder="Search all apps (at least 2 characters)" allowClear enterButton={<SearchOutlined />}
          style={{ width: 420 }} maxLength={100} data-testid="search-page-input"
          onSearch={(v) => { const t = v.trim(); if (t.length >= 2) nav(`/search?q=${encodeURIComponent(t)}`); }} />
        <Select allowClear placeholder="All record types" style={{ width: 200 }} value={type || undefined} data-testid="type-filter"
          options={types.map((t) => ({ value: t, label: label(t) }))}
          onChange={(v) => { const p = new URLSearchParams(params); if (v) p.set("type", v); else p.delete("type"); setParams(p); }} />
      </Space>
      {q.length < 2 ? (
        <EmptyState title="Type at least 2 characters" description="Search by name, reference, form, GSTIN or PAN. Identifiers in results are masked." />
      ) : res.isLoading ? (
        <LoadingState />
      ) : res.isError ? (
        <ErrorState resource="search results" status={errorStatus(res.error)} onRetry={() => void res.refetch()} />
      ) : (
        <>
          {res.data && res.data.not_answered.length > 0 && (
            <Typography.Paragraph type="secondary" data-testid="not-answered-note">
              Not answered in time: {apps.filter((a) => res.data!.not_answered.includes(a.app_key)).map((a) => a.name).join(", ")}. Their results are missing; try again later.
            </Typography.Paragraph>
          )}
          {shownTotal === 0 && <EmptyState compact title="No results you can open" description="Nothing matched in the apps that answered. Records you have no access to are never shown." />}
          {apps.map((a) => (
            <SectionCard key={a.app_key} title={a.name} extra={<AppStatus a={a} />} style={{ marginBottom: 12 }}>
              <div data-testid={`app-${a.app_key}`}>
                {a.status !== "ok" ? (
                  <Typography.Text type="secondary">
                    {a.status === "denied" ? "This app did not accept your sign-in for search." : "This app did not answer in time, so its results are not shown."}
                  </Typography.Text>
                ) : a.shown.length === 0 ? (
                  <Typography.Text type="secondary">No matches you can open.</Typography.Text>
                ) : (
                  <ul className="pr-search-hits" style={{ listStyle: "none", margin: 0, padding: 0 }}>
                    {a.shown.map((h) => (
                      <li key={`${h.type}:${h.id}`} data-testid="search-hit" style={{ padding: "8px 0", borderBottom: "1px solid var(--pr-border)" }}>
                        <Space size={8}><StatusTag tone="blue" data-testid="hit-type">{label(h.type)}</StatusTag><HitTitle a={a} h={h} /></Space>
                        <div style={{ marginTop: 4, color: "var(--pr-text-secondary)" }}>
                          <Space size={12} wrap><span>{h.snippet}</span>{h.updated_at && <span style={{ fontSize: 12 }}>Updated {fmtDateTime(h.updated_at)}</span>}</Space>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
                {a.truncated && <Typography.Text type="secondary" style={{ fontSize: 12 }}>More matches exist; refine the search or open the app.</Typography.Text>}
              </div>
            </SectionCard>
          ))}
        </>
      )}
    </PageContainer>
  );
}

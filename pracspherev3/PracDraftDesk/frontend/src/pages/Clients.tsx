/** Client Document 360 (spec 02 REG-06) and documents between two parties (REG-07). Parties come from PracHub. */
import { PlusOutlined, SwapOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Button, Col, Empty, Row, Space, Table, Typography } from "antd";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { Party360, PartyAttrs, RegisterDoc, ROLE_LABEL } from "../api/types";
import { ErrorBox, fmtDate, StatusTag } from "../components/common";
import PartyPicker from "../components/PartyPicker";
import { TermTag } from "../components/RegisterPanel";
import KeyValueGrid from "../components/ui/KeyValueGrid";
import PageHeader from "../components/ui/PageHeader";
import SectionCard from "../components/ui/SectionCard";
import ToneTag from "../components/ui/StatusTag";

const cols = (withRole = false) => [
  { title: "Number", dataIndex: "draft_no", width: 150, render: (v: string, r: RegisterDoc) => <Link to={`/drafts/${r.id}`}>{v}</Link> },
  { title: "Document", dataIndex: "title", ellipsis: true },
  { title: "Category", dataIndex: "category_name", width: 180 },
  ...(withRole ? [{ title: "Role", dataIndex: "role", width: 130, render: (v: keyof typeof ROLE_LABEL) => <ToneTag tone="slate">{ROLE_LABEL[v] || v}</ToneTag> },
    { title: "Client", dataIndex: "client_name", width: 180, ellipsis: true }] : []),
  { title: "With", width: 220, ellipsis: true, render: (_: unknown, r: RegisterDoc) => r.parties.filter((p) => p.party_id !== r.client_party_id).map((p) => p.name).join(", ") },
  { title: "Status", dataIndex: "status", width: 150, render: (v: RegisterDoc["status"]) => <StatusTag status={v} /> },
  { title: "Expiry", dataIndex: "expiry_date", width: 170, render: (v: string | null, r: RegisterDoc) => (v ? <>{fmtDate(v)} <TermTag status={r.term_status} /></> : "") },
];

export default function Clients() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const partyId = sp.get("party") || "";
  const withId = sp.get("with") || "";
  const pq = useQuery({ queryKey: ["party", partyId], enabled: !!partyId, queryFn: () => api<PartyAttrs>(`/parties/${partyId}`), retry: false });
  const wq = useQuery({ queryKey: ["party", withId], enabled: !!withId, queryFn: () => api<PartyAttrs>(`/parties/${withId}`), retry: false });
  const c360 = useQuery({ queryKey: ["party360", partyId], enabled: !!partyId, queryFn: () => api<Party360>(`/register/parties/${partyId}`) });
  const between = useQuery({ queryKey: ["between", partyId, withId], enabled: !!partyId && !!withId,
    queryFn: () => api<{ total: number; items: RegisterDoc[] }>(`/register/between?a=${partyId}&b=${withId}`) });
  const setParam = (k: string, v: string | null) => { const n = new URLSearchParams(sp); if (v) n.set(k, v); else n.delete(k); setSp(n); };
  const d = c360.data;
  const name = pq.data?.name || d?.name || "";

  return (
    <div>
      <PageHeader title="Client documents" subtitle="Every document for a client or counterparty, whichever app or template produced it."
        actions={partyId && <Button type="primary" icon={<PlusOutlined />} onClick={() => nav(`/library?client=${partyId}`)}>New draft for {name || "client"}</Button>} />
      <SectionCard style={{ marginBottom: 16 }}>
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 12 }}>
          <div style={{ flex: "1 1 260px", maxWidth: 400, minWidth: 0 }} data-testid="c360-party" title="Clients and parties come from PracHub, the party master shared by every Prac app."><PartyPicker value={pq.data || null} placeholder="Search clients and parties"
            onChange={(p) => { const n = new URLSearchParams(); if (p) n.set("party", p.party_id); setSp(n); }} /></div>
          {partyId && <><Typography.Text type="secondary" style={{ whiteSpace: "nowrap" }}><SwapOutlined /> Documents with</Typography.Text>
            <div style={{ flex: "1 1 260px", maxWidth: 400, minWidth: 0 }} data-testid="c360-with"><PartyPicker value={wq.data || null} placeholder="Another party (optional)"
              onChange={(p) => setParam("with", p?.party_id || null)} /></div></>}
        </div>
      </SectionCard>
      <ErrorBox error={c360.error || between.error} />
      {!partyId && <Empty description="Pick a party to see its documents" />}
      {partyId && withId && (
        <SectionCard title={`Between ${name} and ${wq.data?.name || ""} · ${between.data?.total ?? 0}`} flush style={{ marginBottom: 16 }}>
          <Table<RegisterDoc> rowKey="id" size="small" pagination={false} loading={between.isLoading} dataSource={between.data?.items} scroll={{ x: 1300 }}
            data-testid="between-table"
            columns={[...cols(), {
              title: "Signed", width: 220, render: (_, r) => (r.signatories?.length
                ? <Space size={4} wrap>{r.signatories.map((s) => <ToneTag key={s.name} tone={s.signed_on ? "green" : "slate"}>{s.name}{s.signed_on ? ` ${fmtDate(s.signed_on)}` : ""}</ToneTag>)}</Space>
                : r.pending_signature ? <ToneTag tone="orange">Pending</ToneTag> : ""),
            }, { title: "Open obligations", dataIndex: "open_obligations", width: 130 }]} />
        </SectionCard>
      )}
      {d && (
        <>
          <SectionCard title={name} style={{ marginBottom: 16 }}>
            <KeyValueGrid items={[
              { label: "Documents", value: d.total },
              { label: "As client", value: d.as_client.length },
              { label: "As counterparty / other", value: d.as_other_party.length },
              { label: "Open obligations", value: d.open_obligations },
              { label: "By category", value: Object.entries(d.by_category).map(([k, v]) => `${k} (${v})`).join(", ") || "-" },
            ]} />
          </SectionCard>
          <Row gutter={16}>
            <Col xs={24} xl={17}>
              <SectionCard title={`Prepared for ${name} · ${d.as_client.length}`} flush style={{ marginBottom: 16 }}>
                <Table<RegisterDoc> rowKey="id" size="small" pagination={false} dataSource={d.as_client} columns={cols()} data-testid="as-client" scroll={{ x: 900 }} />
              </SectionCard>
              <SectionCard title={`${name} as another party · ${d.as_other_party.length}`} flush style={{ marginBottom: 16 }}>
                <Table<RegisterDoc> rowKey="id" size="small" pagination={false} dataSource={d.as_other_party} columns={cols(true)} scroll={{ x: 900 }} />
              </SectionCard>
            </Col>
            <Col xs={24} xl={7}>
              <SectionCard title="Related parties" flush>
                <Table rowKey="party_id" size="small" pagination={false} dataSource={d.related_parties}
                  columns={[
                    { title: "Party", dataIndex: "name", render: (v: string, r) => <a onClick={() => setParam("with", r.party_id)}>{v}</a> },
                    { title: "Docs", dataIndex: "documents", width: 60 },
                  ]} />
              </SectionCard>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}

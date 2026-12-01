import { useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Col, Descriptions, Empty, Row, Space, Tag } from "antd";
import List from "../components/List";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DupCandidate, Party } from "../api/types";
import { errorText, idLine, TypeTag } from "../components/common";
import SectionCard from "../components/ui/SectionCard";
import PageHeader from "../components/ui/PageHeader";
import PageContainer from "../components/layout/PageContainer";

function Side({ p }: { p: Party }) {
  return <Descriptions size="small" column={1} items={[
    { key: "n", label: "Name", children: <><Link to={`/parties/${p.id}`}>{p.display_name}</Link> <TypeTag p={p} /></> },
    { key: "i", label: "Identifier", children: idLine(p) || "—" },
    { key: "a", label: "Address", children: p.addresses.map((a) => [a.line1, a.city, a.pincode].filter(Boolean).join(", ")).join(" / ") || "—" },
    { key: "c", label: "Contacts", children: p.contacts.map((c) => c.value).join(", ") || "—" },
  ]} />;
}

export default function Duplicates() {
  const qc = useQueryClient();
  const { message } = App.useApp();
  const q = useQuery({ queryKey: ["dups"], queryFn: () => api<{ items: DupCandidate[] }>("/duplicates") });
  const decide = async (id: string, decision: string) => {
    try { await api(`/duplicates/${id}/decision`, { method: "POST", body: { decision } }); qc.invalidateQueries({ queryKey: ["dups"] }); }
    catch (e) { message.error(errorText(e)); }
  };
  return (
    <PageContainer>
      <PageHeader title="Possible duplicates" subtitle="Pairs that look alike but were below the automatic block. Merge them from the party page (admin), or mark them as different." />
      <List loading={q.isLoading} dataSource={q.data?.items} locale={{ emptyText: <Empty description="Nothing to review" /> }} renderItem={(c) => (
        <SectionCard style={{ marginBottom: 12 }} title={<Space>Score {c.score.toFixed(2)} {c.reasons.map((r) => <Tag key={r}>{r.replace(/_/g, " ")}</Tag>)}</Space>}
          extra={<Space><Button onClick={() => decide(c.id, "not_duplicate")}>Not a duplicate</Button><Button onClick={() => decide(c.id, "defer")}>Later</Button></Space>}>
          <Row gutter={16}><Col xs={24} md={12}><Side p={c.a} /></Col><Col xs={24} md={12}><Side p={c.b} /></Col></Row>
        </SectionCard>
      )} />
    </PageContainer>
  );
}

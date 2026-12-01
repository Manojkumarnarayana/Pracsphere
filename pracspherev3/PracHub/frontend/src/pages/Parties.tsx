import { PlusOutlined, SearchOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Button, Input, Select, Space, Table, Tag, Typography } from "antd";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { label, PartyListItem } from "../api/types";
import { atLeastLv, ErrorBox, idLine, PartyStatus, TypeTag, useMe, useMeta } from "../components/common";
import PartyForm from "../components/PartyForm";
import SectionCard from "../components/ui/SectionCard";
import PageHeader from "../components/ui/PageHeader";
import PageContainer from "../components/layout/PageContainer";

export default function Parties() {
  const nav = useNavigate();
  const me = useMe();
  const meta = useMeta();
  const [f, setF] = useState({ q: "", entity_type: "", role: "", status: "", page: 1, page_size: 50 });
  const [creating, setCreating] = useState(false);
  const p = new URLSearchParams({ page: String(f.page), page_size: String(f.page_size) });
  Object.entries(f).forEach(([k, v]) => v && !["page", "page_size"].includes(k) && p.set(k, String(v)));
  const q = useQuery({ queryKey: ["parties", p.toString()], queryFn: () => api<{ items: PartyListItem[]; total: number }>(`/parties?${p}`) });
  const set = (x: Partial<typeof f>) => setF({ ...f, page: 1, ...x });
  return (
    <PageContainer>
      <PageHeader title="Parties" subtitle="Every client, counterparty and contact, shared by all PracSphere apps"
        actions={atLeastLv(me.data?.party_level, "member") && <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreating(true)}>New party</Button>} />
      <SectionCard style={{ marginBottom: 12 }}>
        <Space wrap>
          <Input allowClear prefix={<SearchOutlined />} placeholder="Name, PAN, CIN, GSTIN, client code, mobile" style={{ width: 320, maxWidth: "100%" }}
            onChange={(e) => set({ q: e.target.value })} />
          <Select allowClear placeholder="Type" style={{ width: 200 }} value={f.entity_type || undefined} onChange={(v) => set({ entity_type: v || "" })}
            options={meta.data?.entity_types.map((t) => ({ value: t.value, label: t.label }))} />
          <Select allowClear placeholder="Role" style={{ width: 160 }} value={f.role || undefined} onChange={(v) => set({ role: v || "" })}
            options={meta.data?.roles.map((r) => ({ value: r, label: label(r) }))} />
          <Select allowClear placeholder="Status" style={{ width: 140 }} value={f.status || undefined} onChange={(v) => set({ status: v || "" })}
            options={["active", "inactive", "archived"].map((s) => ({ value: s, label: label(s) }))} />
        </Space>
      </SectionCard>
      <ErrorBox error={q.error} />
      <Table<PartyListItem> rowKey="id" size="middle" loading={q.isLoading} dataSource={q.data?.items} scroll={{ x: 800 }}
        onRow={(r) => ({ onClick: () => nav(`/parties/${r.id}`), style: { cursor: "pointer" } })}
        pagination={{ current: f.page, pageSize: f.page_size, total: q.data?.total, showSizeChanger: true, showTotal: (n) => `${n} parties`,
          onChange: (page, page_size) => setF({ ...f, page, page_size }) }}
        columns={[
          { title: "Name", dataIndex: "display_name", render: (v, r) => <><Link to={`/parties/${r.id}`} onClick={(e) => e.stopPropagation()}>{v}</Link> <PartyStatus p={r} /></> },
          { title: "Type", width: 230, render: (_, r) => <TypeTag p={r} /> },
          { title: "Identifier", width: 230, render: (_, r) => <Typography.Text style={{ fontFamily: "monospace", fontSize: 13 }}>{idLine(r)}</Typography.Text> },
          { title: "Roles", dataIndex: "roles", width: 200, render: (rs: string[]) => rs.map((x) => <Tag key={x}>{label(x)}</Tag>) },
          { title: "Client code", dataIndex: "client_code", width: 110 },
          { title: "City", dataIndex: "city", width: 140 },
        ]} />
      <PartyForm open={creating} onClose={() => setCreating(false)} onCreated={(x) => { setCreating(false); nav(`/parties/${x.id}`); }} />
    </PageContainer>
  );
}

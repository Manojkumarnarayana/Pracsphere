/** Document control centre (spec 02 REG-05): what is in review, awaiting signature, expiring and owed. */
import { PlusOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Col, Empty, Row, Table, Typography } from "antd";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { Dashboard as Dash, Obligation, RegisterDoc, Settings } from "../api/types";
import { atLeast, useAuth } from "../auth";
import { ErrorBox, fmtDate, StatusTag } from "../components/common";
import { TermTag } from "../components/RegisterPanel";
import PageHeader from "../components/ui/PageHeader";
import SectionCard from "../components/ui/SectionCard";
import StatCard, { countTone, StatGrid } from "../components/ui/StatCard";
import ToneTag from "../components/ui/StatusTag";

const docCols = (extra: object[] = []) => [
  { title: "Number", dataIndex: "draft_no", width: 150, render: (v: string, r: RegisterDoc) => <Link to={`/drafts/${r.id}`}>{v}</Link> },
  { title: "Document", dataIndex: "title", ellipsis: true },
  { title: "Client", dataIndex: "client_name", width: 200, render: (v: string, r: RegisterDoc) => (v ? <Link to={`/clients?party=${r.client_party_id}`}>{v}</Link> : <ToneTag tone="orange">No client</ToneTag>) },
  ...extra,
];

export default function Dashboard() {
  const nav = useNavigate();
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api<Dash>("/dashboard") });
  const d = q.data;
  const { user } = useAuth();
  const st = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/settings") });
  const noFirm = st.isSuccess && !st.data.firm?.name?.trim();
  return (
    <div>
      <PageHeader title="Documents and agreements" subtitle="Drafts, approvals, signatures, expiring agreements and obligations across every client."
        actions={<Button type="primary" icon={<PlusOutlined />} onClick={() => nav("/library")}>New draft</Button>} />
      <ErrorBox error={q.error} />
      {noFirm && <Alert type="warning" showIcon style={{ marginBottom: 16 }} data-testid="firm-profile-banner"
        title="Complete your firm profile — templates use it."
        description="Letterheads, firm bindings and signature blocks print the firm name and identifiers from Settings."
        action={atLeast(user, "admin") ? <Button size="small" onClick={() => nav("/settings")}>Open settings</Button> : undefined} />}
      {d && (
        <>
          <StatGrid minWidth={150}>
            <StatCard label="Active drafts" value={d.counts.active} tone={countTone(d.counts.active, "blue")} to="/drafts?status=active" />
            <StatCard label="In review" value={d.counts.in_review} tone={countTone(d.counts.in_review, "orange")} to="/drafts?status=in_review" />
            <StatCard label="Awaiting signature" value={d.counts.awaiting_signature} tone={countTone(d.counts.awaiting_signature, "purple")} to="/drafts?status=awaiting_signature" />
            <StatCard label="Expiring in 30 days" value={d.expiring.d30} tone={countTone(d.expiring.d30, "red")} to="/drafts?expiring=30" />
            <StatCard label="Expiring in 90 days" value={d.expiring.d90} tone={countTone(d.expiring.d90, "orange")} to="/drafts?expiring=90" />
            <StatCard label="Obligations overdue" value={d.obligations.overdue} tone={countTone(d.obligations.overdue, "red")} to="/obligations?overdue=true" />
            <StatCard label="Obligations due in 30 days" value={d.obligations.due_30} tone={countTone(d.obligations.due_30, "orange")} to="/obligations?due=30" />
            <StatCard label="No client linked" value={d.counts.no_client} tone={countTone(d.counts.no_client, "orange")} to="/drafts?no_client=true" />
          </StatGrid>
          <Row gutter={16}>
            <Col xs={24} xl={12}>
              <SectionCard title="Awaiting signature" flush style={{ marginBottom: 16 }}>
                <Table<RegisterDoc> rowKey="id" size="small" pagination={false} scroll={{ x: 520 }} dataSource={d.awaiting_signature_list}
                  locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Nothing awaiting signature" /> }}
                  columns={docCols([{ title: "Unsigned", dataIndex: "unsigned", width: 90, render: (v: number) => (v ? <ToneTag tone="orange">{v}</ToneTag> : "") }])} />
              </SectionCard>
            </Col>
            <Col xs={24} xl={12}>
              <SectionCard title="Expiring in the next 90 days" flush style={{ marginBottom: 16 }}>
                <Table<RegisterDoc> rowKey="id" size="small" pagination={false} scroll={{ x: 520 }} dataSource={d.expiring_list}
                  locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No agreements expiring" /> }}
                  columns={docCols([{ title: "Expires", dataIndex: "expiry_date", width: 170, render: (v: string, r: RegisterDoc) => <>{fmtDate(v)} <TermTag status={r.term_status} /></> }])} />
              </SectionCard>
            </Col>
            <Col xs={24} xl={12}>
              <SectionCard title="Upcoming obligations" flush extra={<Link to="/obligations">All obligations</Link>} style={{ marginBottom: 16 }}>
                <Table<Obligation> rowKey="id" size="small" pagination={false} scroll={{ x: 520 }} dataSource={d.upcoming_obligations}
                  locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No open obligations with a due date" /> }}
                  columns={[
                    { title: "Due", dataIndex: "due_date", width: 120, render: (v: string, r) => <>{fmtDate(v)}{r.overdue && <> <ToneTag tone="red">Overdue</ToneTag></>}</> },
                    { title: "Obligation", dataIndex: "title", ellipsis: true },
                    { title: "Document", dataIndex: "draft_no", width: 150, render: (v: string, r) => <Link to={`/drafts/${r.draft_id}`}>{v}</Link> },
                    { title: "Client", dataIndex: "client_name", width: 180, ellipsis: true },
                  ]} />
              </SectionCard>
            </Col>
            <Col xs={24} xl={12}>
              <SectionCard title="Recently updated" flush extra={<Link to="/drafts">All drafts</Link>} style={{ marginBottom: 16 }}>
                <Table<RegisterDoc> rowKey="id" size="small" pagination={false} scroll={{ x: 520 }} dataSource={d.recent}
                  columns={docCols([{ title: "Status", dataIndex: "status", width: 150, render: (v: RegisterDoc["status"]) => <StatusTag status={v} /> }])} />
              </SectionCard>
            </Col>
          </Row>
          <Typography.Text type="secondary">Executed agreements past their expiry date: {d.expiring.expired}</Typography.Text>
        </>
      )}
    </div>
  );
}

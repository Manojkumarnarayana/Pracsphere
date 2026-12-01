import { CopyOutlined } from "@ant-design/icons";
import type { Tone } from "../app/theme";
import ToneTag from "../components/ui/StatusTag";
import { useQuery } from "@tanstack/react-query";
import { App, Button, Calendar as AntCalendar, Checkbox, Col, Input, Row, Space, Table, Typography } from "antd";
import dayjs, { Dayjs } from "dayjs";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { DueBadge, EmployeePicker, ErrorBox, fmtDate, fmtTime, label, PageHead, PartyLink, qs, RiskTag, StatusTag, useMe } from "../components/common";
import SectionCard from "../components/ui/SectionCard";

const MODULES = ["audits", "appointments", "notices", "dsc"];
const MOD_LABEL: Record<string, string> = { audits: "Audits", appointments: "Appointments", notices: "Notices", dsc: "DSC" };
const MOD_LETTER: Record<string, string> = { audits: "A", appointments: "Ap", notices: "N", dsc: "D" };
const MOD_COLOR: Record<string, Tone> = { audits: "blue", appointments: "purple", notices: "orange", dsc: "red" };

export function CalendarPage() {
  const { message } = App.useApp();
  const me = useMe();
  const [month, setMonth] = useState<Dayjs>(dayjs());
  const [mods, setMods] = useState<string[]>(MODULES);
  const [emp, setEmp] = useState<string | undefined>();
  const from = month.startOf("month").subtract(7, "day").format("YYYY-MM-DD");
  const to = month.endOf("month").add(7, "day").format("YYYY-MM-DD");
  const q = useQuery({ queryKey: ["calendar", from, to, mods.join(","), emp], queryFn: () => api<{ items: any[] }>(`/calendar?${qs({ from, to, modules: mods.join(","), employee_id: emp })}`) });
  const ical = useQuery({ queryKey: ["ical"], queryFn: () => api<{ url: string }>("/calendar/ical-url") });
  const byDay: Record<string, any[]> = {};
  (q.data?.items || []).forEach((i) => (byDay[i.date] ||= []).push(i));
  return (
    <div>
      <PageHead title="Compliance calendar" sub="Report due dates, ADT-1 and appointment deadlines, notice replies and hearings, DSC expiry"
        extra={ical.data && <Button icon={<CopyOutlined />} onClick={() => { navigator.clipboard?.writeText(ical.data!.url); message.success("Calendar feed address copied"); }}>Subscribe (iCal)</Button>} />
      <SectionCard style={{ marginBottom: 12 }}>
        <Space wrap>
          <Checkbox.Group value={mods} onChange={(v) => setMods(v as string[])} options={MODULES.map((m) => ({ value: m, label: <ToneTag tone={MOD_COLOR[m] ?? "slate"}>{MOD_LABEL[m]}</ToneTag> }))} />
          <EmployeePicker placeholder="Anyone" style={{ width: 220 }} value={emp} onChange={(v) => setEmp(v)} />
          {me.data?.employee_id && <Button size="small" onClick={() => setEmp(me.data!.employee_id)}>Mine</Button>}
        </Space>
      </SectionCard>
      <ErrorBox error={q.error} />
      <SectionCard>
        <AntCalendar value={month} onPanelChange={(d) => setMonth(d)} onSelect={(d) => setMonth(d)}
          cellRender={(d, info) => {
            if (info.type !== "date") return info.originNode;
            const items = byDay[d.format("YYYY-MM-DD")] || [];
            return <div>{items.slice(0, 3).map((i, k) => <div key={k} style={{ fontSize: 11, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              <Link to={i.link}><ToneTag tone={MOD_COLOR[i.module] ?? "slate"} style={{ fontSize: 10, marginInlineEnd: 2, padding: "0 3px" }}>{MOD_LETTER[i.module]}</ToneTag>{i.title}</Link></div>)}
              {items.length > 3 && <Typography.Text type="secondary" style={{ fontSize: 11 }}>+{items.length - 3} more</Typography.Text>}</div>;
          }} />
      </SectionCard>
      <SectionCard title={`${month.format("MMMM YYYY")} list`} style={{ marginTop: 12 }}>
        <Table<any> rowKey="_k" size="small" pagination={false} dataSource={(q.data?.items || []).filter((i) => dayjs(i.date).isSame(month, "month")).map((x, k) => ({ ...x, _k: k }))}
          columns={[{ title: "Date", dataIndex: "date", width: 120, render: fmtDate }, { title: "Module", dataIndex: "module", width: 120, render: (m) => <ToneTag tone={MOD_COLOR[m] ?? "slate"}>{MOD_LABEL[m]}</ToneTag> },
            { title: "What", dataIndex: "title", render: (v, r) => <Link to={r.link}>{v}</Link> }, { title: "Client", render: (_, r) => <PartyLink p={r.party} /> }]} />
      </SectionCard>
    </div>
  );
}

/** Everything PracAudit holds for one PracHub party (the manifest's party_view_url). */
export function PartyView() {
  const { partyId } = useParams();
  const p = useQuery({ queryKey: ["party", partyId], queryFn: () => api<any>(`/parties/${partyId}`) });
  const eng = useQuery({ queryKey: ["engagements", "party", partyId], queryFn: () => api<any>(`/engagements?party_id=${partyId}&limit=100`) });
  const not = useQuery({ queryKey: ["notices", "party", partyId], queryFn: () => api<any>(`/notices?party_id=${partyId}&limit=100`) });
  const dsc = useQuery({ queryKey: ["dsc", "party", partyId], queryFn: () => api<any>(`/dsc?party_id=${partyId}&limit=100`) });
  const risk = useQuery({ queryKey: ["risk-client", partyId], retry: false, queryFn: () => api<any>(`/risk/clients/${partyId}`) });
  return (
    <div>
      <ErrorBox error={p.error} />
      <PageHead title={p.data?.name || "Client"} sub={<>{label(p.data?.entity_type)} {p.data?.primary_identifier && <span className="mono">· {p.data.primary_identifier}</span>}</>}
        extra={risk.data && <Link to={`/risk/${partyId}`}><RiskTag level={risk.data.latest.risk_level} score={risk.data.latest.score} /></Link>} />
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={12}><SectionCard title="Audits">
          <Table<any> rowKey="id" size="small" pagination={false} dataSource={eng.data?.items} columns={[
            { title: "Reference", dataIndex: "audit_reference", render: (v, r) => <Link to={`/audits/${r.id}`} className="mono">{v}</Link> },
            { title: "Type", dataIndex: "audit_type", render: label }, { title: "FY", dataIndex: "financial_year" }, { title: "Status", dataIndex: "status", render: (s) => <StatusTag s={s} /> }]} />
        </SectionCard></Col>
        <Col xs={24} xl={12}><SectionCard title="Notices">
          <Table<any> rowKey="id" size="small" pagination={false} dataSource={not.data?.items} columns={[
            { title: "Subject", dataIndex: "subject", render: (v, r) => <Link to={`/notices?open=${r.id}`}>{v}</Link> },
            { title: "Reply due", render: (_, r) => <DueBadge level={r.due_level} date={r.response_due_date} /> }, { title: "Status", dataIndex: "status", render: (s) => <StatusTag s={s} /> }]} />
        </SectionCard></Col>
        <Col xs={24} xl={12}><SectionCard title="DSC">
          <Table<any> rowKey="id" size="small" pagination={false} dataSource={dsc.data?.items} columns={[
            { title: "Holder", render: (_, r) => <Link to={`/dsc?open=${r.id}`}>{r.holder || "—"}</Link> }, { title: "Expiry", render: (_, r) => <DueBadge level={r.expiry_level} date={r.expiry_date} /> },
            { title: "Custody", dataIndex: "custody", render: (v) => v || "—" }]} />
        </SectionCard></Col>
      </Row>
    </div>
  );
}

export function AuditLogPage() {
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(sp.entries());
  const q = useQuery({ queryKey: ["audit-logs", sp.toString()], queryFn: () => api<any>(`/audit-logs?${qs({ ...f, limit: 50 })}`) });
  return (
    <div>
      <PageHead title="Audit log" sub="Every change in PracAudit, newest first (also sent to PracHub)" />
      <SectionCard style={{ marginBottom: 12 }}>
        <Space wrap>
          <Input allowClear placeholder="Action, e.g. engagement.*" style={{ width: 220 }} defaultValue={f.action} onPressEnter={(e) => setSp(qs({ ...f, action: (e.target as HTMLInputElement).value, page: undefined }))} />
          <Input allowClear placeholder="User" style={{ width: 180 }} defaultValue={f.user} onPressEnter={(e) => setSp(qs({ ...f, user: (e.target as HTMLInputElement).value, page: undefined }))} />
          <Input allowClear placeholder="Entity type" style={{ width: 160 }} defaultValue={f.entity_type} onPressEnter={(e) => setSp(qs({ ...f, entity_type: (e.target as HTMLInputElement).value, page: undefined }))} />
        </Space>
      </SectionCard>
      <ErrorBox error={q.error} />
      <Table<any> rowKey="id" size="small" loading={q.isLoading} dataSource={q.data?.items}
        pagination={{ current: Number(f.page || 1), pageSize: 50, total: q.data?.total, onChange: (p) => setSp(qs({ ...f, page: p })) }}
        columns={[{ title: "When", dataIndex: "ts", width: 170, render: fmtTime }, { title: "Who", dataIndex: "actor_name", width: 170 },
          { title: "Action", dataIndex: "action", width: 200, className: "mono" }, { title: "What", dataIndex: "label" }, { title: "Summary", dataIndex: "summary" }]} />
    </div>
  );
}

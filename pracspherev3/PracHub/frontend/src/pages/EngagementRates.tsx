import { useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, InputNumber, Space, Table, Typography } from "antd";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import { atLeastLv, errorText, fmtDateTime, fmtINR, useMe } from "../components/common";
import { ErrorState, LoadingState, SectionCard } from "../components/ui";

/** gap1 P2-05 (contract 10 fee terms): the hourly rate for time billing — for the whole engagement and per service.
 *  PracFinance prices approved PracWorkOS time with the service's rate, else the engagement's. People with member access set it. */

interface Rates {
  engagement_id: string; currency: string; hourly_rate: string | null; updated_at: string | null; updated_by: string | null;
  services: { code: string; name: string; hourly_rate: string | null; effective_rate: string | null }[];
}

const num = (v: string | null) => (v == null ? null : Number(v));

export default function EngagementRates({ engagementId }: { engagementId: string }) {
  const qc = useQueryClient();
  const me = useMe();
  const { message } = App.useApp();
  const q = useQuery({ queryKey: ["engagement-rates", engagementId], queryFn: () => api<Rates>(`/engagements/${engagementId}/rates`) });
  const canEdit = atLeastLv(me.data?.hub_level, "member");
  const [base, setBase] = useState<number | null>(null);
  const [svc, setSvc] = useState<Record<string, number | null>>({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!q.data) return;
    setBase(num(q.data.hourly_rate));
    setSvc(Object.fromEntries(q.data.services.map((s) => [s.code, num(s.hourly_rate)])));
  }, [q.data]);

  const save = async () => {
    setBusy(true);
    try {
      await api(`/engagements/${engagementId}/rates`, { method: "PUT", body: {
        hourly_rate: base, services: Object.entries(svc).map(([code, hourly_rate]) => ({ code, hourly_rate })) } });
      message.success("Hourly rates saved");
      qc.invalidateQueries({ queryKey: ["engagement-rates", engagementId] });
      qc.invalidateQueries({ queryKey: ["engagement-activity", engagementId] });
    } catch (e) {
      message.error(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <SectionCard title="Time billing rates" style={{ marginTop: 16 }}
      extra={canEdit && q.data && <Button type="primary" loading={busy} onClick={() => void save()} data-testid="rates-save">Save rates</Button>}>
      {q.isLoading ? <LoadingState rows={2} /> : q.isError || !q.data ? <ErrorState resource="rates" onRetry={() => void q.refetch()} /> : (
        <Space orientation="vertical" style={{ width: "100%" }}>
          <Typography.Text type="secondary">
            Approved time on time-billed checklist items in PracWorkOS is invoiced at these rates (INR per hour, the firm's own price).
            A service without its own rate uses the engagement rate.
          </Typography.Text>
          <Space>
            <span>Engagement rate</span>
            <InputNumber min={0} step={100} disabled={!canEdit} value={base} onChange={(v) => setBase(v == null ? null : Number(v))}
              suffix="/ h" placeholder="Not set" data-testid="rates-engagement" />
          </Space>
          <Table rowKey="code" size="small" pagination={false} dataSource={q.data.services}
            columns={[
              { title: "Service", render: (_, s) => `${s.code} — ${s.name}` },
              { title: "Own rate", render: (_, s) => <InputNumber min={0} step={100} disabled={!canEdit} value={svc[s.code] ?? null}
                  onChange={(v) => setSvc((all) => ({ ...all, [s.code]: v == null ? null : Number(v) }))} placeholder="Engagement rate" /> },
              { title: "Billed at", render: (_, s) => (s.effective_rate ? `${fmtINR(s.effective_rate)} / h` : "No rate: time cannot be billed") },
            ]} />
          {q.data.updated_at && <Typography.Text type="secondary">Last changed {fmtDateTime(q.data.updated_at)} by {q.data.updated_by}</Typography.Text>}
        </Space>
      )}
    </SectionCard>
  );
}

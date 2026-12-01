import StatusTag from "../components/ui/StatusTag";
import { useQuery } from "@tanstack/react-query";
import { Space, Tooltip } from "antd";
import List from "../components/List";
import { toneColors } from "../app/theme";
import { api } from "../api/client";
import { Tile } from "../api/types";
import { ErrorBox, fmtDateTime, StatusDot } from "../components/common";
import SectionCard from "../components/ui/SectionCard";
import PageHeader from "../components/ui/PageHeader";
import PageContainer from "../components/layout/PageContainer";

type Row = Tile & { checks: { at: string; status: string; latency_ms: number | null; detail: string }[] };
const COLOR: Record<string, string> = { up: toneColors.green.strong, degraded: toneColors.orange.strong, down: toneColors.red.strong };

export default function Status() {
  const q = useQuery({ queryKey: ["status"], queryFn: () => api<{ apps: Row[] }>("/status"), refetchInterval: 30_000 });
  return (
    <PageContainer>
      <PageHeader title="App status" subtitle="Checked every minute while the PracHub worker runs (last 30 checks shown)." />
      <ErrorBox error={q.error} />
      <SectionCard>
        <List loading={q.isLoading} dataSource={q.data?.apps} locale={{ emptyText: "No apps registered" }} renderItem={(a) => (
          <List.Item extra={<Space size={2}>{[...a.checks].reverse().map((c) => (
            <Tooltip key={c.at} title={`${fmtDateTime(c.at)}: ${c.status}${c.latency_ms != null ? `, ${c.latency_ms} ms` : ""}${c.detail ? `, ${c.detail}` : ""}`}>
              <span style={{ display: "inline-block", width: 6, height: 22, borderRadius: 2, background: COLOR[c.status] || toneColors.slate.strong }} />
            </Tooltip>))}</Space>}>
            <List.Item.Meta title={<Space><StatusDot status={a.status} />{a.name} <StatusTag status={a.status} /></Space>}
              description={a.last_checked_at ? `Last checked ${fmtDateTime(a.last_checked_at)}` : "Not checked yet"} />
          </List.Item>
        )} />
      </SectionCard>
    </PageContainer>
  );
}

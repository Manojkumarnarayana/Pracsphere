/** Leaderboard: points from quizzes, courses completed and contents done, per person in the firm. */
import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { useAuth } from "../auth";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, PageHeader, SectionCard, StatusTag, errorStatus, type DataColumn } from "../components/ui";

interface Row { rank: number; user_id: string; user_name: string; points: number; completed: number; courses: number; lessons_done: number }

export default function Leaderboard() {
  const q = useQuery({ queryKey: ["lr", "leaderboard"], queryFn: () => api<{ rows: Row[] }>("/learning/leaderboard") });
  const { user } = useAuth();
  const me = user?.pracauth_user_id;
  const columns: DataColumn<Row>[] = [
    { title: "Rank", dataIndex: "rank", align: "right", width: 80 },
    { title: "Person", dataIndex: "user_name", render: (v: string, r) => <>{v} {r.user_id === me && <StatusTag tone="blue">You</StatusTag>}</> },
    { title: "Points", dataIndex: "points", align: "right" },
    { title: "Courses completed", dataIndex: "completed", align: "right" },
    { title: "Courses joined", dataIndex: "courses", align: "right" },
    { title: "Contents done", dataIndex: "lessons_done", align: "right" },
  ];
  return (
    <PageContainer width="list" className="lr-stack">
      <PageHeader title="Leaderboard" subtitle="Points come from quizzes: the first try earns the most. Ties go to more completed courses." />
      <SectionCard flush>
        {q.isError ? <ErrorState resource="leaderboard" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
          <DataTable<Row> rowKey="user_id" size="small" loading={q.isLoading} columns={columns} dataSource={q.data?.rows ?? []} exportName="leaderboard"
            pagination={{ pageSize: 50, hideOnSinglePage: true }} locale={{ emptyText: <EmptyState compact title="Nobody has started a course yet" /> }} />
        )}
      </SectionCard>
    </PageContainer>
  );
}

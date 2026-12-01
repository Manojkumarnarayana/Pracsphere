/** Trash: articles moved to the trash (with what was inside them). Restore, or delete permanently. */
import { DeleteOutlined, RollbackOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { App, Button, Space } from "antd";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import { errMsg, fmtDate } from "../common";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, PageHeader, SectionCard, StatusTag, errorStatus, type DataColumn } from "../components/ui";
import { kKeys, useKbRefresh } from "../knowledge/api";
import { SECTION_LABEL, type Permission, type Section } from "../knowledge/types";

interface Row { id: string; title: string; icon: string; section: Section; permission: Permission; trashed_at: string;
  trashed_by_name: string; children: number; days_left: number; path: string }

export default function TrashPage() {
  const q = useQuery({ queryKey: kKeys.trash, queryFn: () => api<{ items: Row[]; retention_days: number }>("/knowledge/trash") });
  const refresh = useKbRefresh();
  const { message, modal } = App.useApp();

  const restore = async (r: Row) => {
    try {
      await api(`/knowledge/articles/${r.id}/restore`, { method: "POST" });
      refresh(r.id);
      void q.refetch();
      message.success(`Restored "${r.title || "Untitled"}"`);
    } catch (e) { message.error(errMsg(e)); }
  };
  const remove = (r: Row) => modal.confirm({
    title: `Delete "${r.title || "Untitled"}" permanently?`,
    content: `${r.children ? `It and the ${r.children} article(s) inside it` : "It"} will be gone for good, with versions and files. This cannot be undone.`,
    okText: "Delete permanently", okButtonProps: { danger: true },
    onOk: async () => {
      try { await api(`/knowledge/articles/${r.id}`, { method: "DELETE" }); void q.refetch(); }
      catch (e) { message.error(errMsg(e)); }
    },
  });

  const columns: DataColumn<Row>[] = [
    { title: "Article", dataIndex: "title", grid: { text: (r) => r.title || "Untitled" },
      render: (_, r) => <Link to={`/articles/${r.id}`}>{r.icon || "📄"} {r.title || "Untitled"}</Link> },
    { title: "Was in", dataIndex: "path", grid: { text: (r) => `${SECTION_LABEL[r.section]}${r.path ? ` / ${r.path}` : ""}` },
      render: (_, r) => `${SECTION_LABEL[r.section]}${r.path ? ` / ${r.path}` : ""}` },
    { title: "Inside it", dataIndex: "children", align: "right" },
    { title: "Moved on", dataIndex: "trashed_at", grid: { text: (r) => fmtDate(r.trashed_at) }, render: (v) => fmtDate(v) },
    { title: "By", dataIndex: "trashed_by_name" },
    { title: "Retention", dataIndex: "days_left", grid: { text: (r) => (r.days_left > 0 ? `${r.days_left} days left` : "Due for deletion") },
      render: (v: number) => <StatusTag tone={v > 7 ? "slate" : v > 0 ? "orange" : "red"}>{v > 0 ? `${v} days left` : "Due for deletion"}</StatusTag> },
    { key: "actions", width: 210, render: (_, r) => r.permission === "write" && (
      <Space size={6}>
        <Button size="small" icon={<RollbackOutlined />} onClick={() => void restore(r)}>Restore</Button>
        <Button size="small" danger icon={<DeleteOutlined />} onClick={() => remove(r)}>Delete</Button>
      </Space>
    ) },
  ];

  return (
    <PageContainer width="list" className="lr-stack">
      <PageHeader title="Trash" breadcrumbs={[{ label: "Knowledge", to: "/" }, { label: "Trash" }]}
        subtitle={`Articles stay here for ${q.data?.retention_days ?? 30} days so they can be restored. Deleting permanently is for the owner of the tree or a manager.`} />
      <SectionCard flush>
        {q.isError ? <ErrorState resource="trash" status={errorStatus(q.error)} onRetry={() => void q.refetch()} /> : (
          <DataTable<Row> rowKey="id" size="small" loading={q.isLoading} columns={columns} dataSource={q.data?.items ?? []}
            exportName="pracacademy-trash" pagination={{ pageSize: 50, hideOnSinglePage: true }}
            locale={{ emptyText: <EmptyState compact title="The trash is empty" /> }} />
        )}
      </SectionCard>
    </PageContainer>
  );
}

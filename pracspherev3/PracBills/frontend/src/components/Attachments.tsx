/** Supporting documents kept with a voucher, a payroll month or an audit file item: list, upload, view, remove. */
import { DeleteOutlined, EyeOutlined, PaperClipOutlined, UploadOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Input, Popconfirm, Select, Space, Upload } from "antd";
import { useState } from "react";

import { download, getToken } from "../api/client";
import { DataTable, EmptyState, SectionCard, StatusTag } from "./ui";
import { bapi, useBiz } from "../lib/biz";
import { dmy } from "../lib/format";

export interface Attachment {
  id: string; entity_type: string; entity_id: string; kind: string; kind_label: string; label: string; filename: string;
  content_type: string; size: number; printable: boolean; uploaded_by: string; created_at: string;
}
export type EntityType = "journal" | "payroll_month" | "audit_item";

/** Multipart POST under the current business (the JSON api helper sends JSON only). */
export async function uploadForm<T>(bid: string, path: string, fd: FormData): Promise<T> {
  const res = await fetch(`/api/b/${bid}${path}`, { method: "POST", body: fd, headers: { Authorization: `Bearer ${getToken() ?? ""}` } });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body?.detail?.message || (res.status === 401 ? "Your sign-in expired; reload the page and try again" : "Upload failed"));
  return body as T;
}

export function useKinds() {
  const { bid } = useBiz();
  return useQuery({ queryKey: ["attachment-kinds", bid], enabled: !!bid, staleTime: 3_600_000,
                    queryFn: () => bapi<{ key: string; label: string }[]>(bid, "/attachments/kinds") });
}

const size = (n: number) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

export async function openAttachment(bid: string, a: Attachment) {
  const res = await fetch(`/api/b/${bid}/attachments/${a.id}/file?inline=true`, { headers: { Authorization: `Bearer ${getToken() ?? ""}` } });
  if (!res.ok) throw new Error("The file could not be opened");
  const url = URL.createObjectURL(await res.blob());
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export default function Attachments({ entityType, entityId, defaultKind = "other", title = "Supporting documents", onChange }: {
  entityType: EntityType; entityId: string; defaultKind?: string; title?: string; onChange?: () => void;
}) {
  const { bid } = useBiz();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const kinds = useKinds();
  const [kind, setKind] = useState(defaultKind);
  const [label, setLabel] = useState("");
  const key = ["attachments", bid, entityType, entityId];
  const list = useQuery({ queryKey: key, enabled: !!entityId,
                          queryFn: () => bapi<Attachment[]>(bid, `/attachments?entity_type=${entityType}&entity_id=${entityId}`) });
  const done = () => { void qc.invalidateQueries({ queryKey: key }); void qc.invalidateQueries({ queryKey: ["evidence", bid] }); onChange?.(); };
  const add = useMutation({
    mutationFn: (f: File) => {
      const fd = new FormData();
      fd.append("entity_type", entityType); fd.append("entity_id", entityId); fd.append("kind", kind); fd.append("label", label); fd.append("file", f);
      return uploadForm<Attachment>(bid, "/attachments", fd);
    },
    onSuccess: (a) => { message.success(`${a.filename} attached`); setLabel(""); done(); },
    onError: (e: Error) => message.error(e.message),
  });
  const del = useMutation({ mutationFn: (id: string) => bapi(bid, `/attachments/${id}`, { method: "DELETE" }), onSuccess: done,
                            onError: (e: Error) => message.error(e.message) });
  return (
    <SectionCard flush title={<span><PaperClipOutlined /> {title}</span>}>
      <div className="pb-toolbar">
        <Space wrap>
          <Select size="small" style={{ width: 230 }} value={kind} onChange={setKind} aria-label="Document kind"
                  options={(kinds.data ?? []).map((k) => ({ value: k.key, label: k.label }))} />
          <Input size="small" style={{ width: 220 }} placeholder="Description (optional)" value={label} maxLength={200}
                 aria-label="Description" onChange={(e) => setLabel(e.target.value)} />
          <Upload showUploadList={false} multiple beforeUpload={(f) => { add.mutate(f); return false; }}>
            <Button size="small" icon={<UploadOutlined />} loading={add.isPending}>Attach file</Button>
          </Upload>
        </Space>
      </div>
      <DataTable size="small" rowKey="id" loading={list.isLoading} dataSource={list.data ?? []} pagination={false}
                 locale={{ emptyText: <EmptyState compact title="No documents attached yet" /> }}
                 columns={[
                   { title: "Kind", dataIndex: "kind_label", width: 200, render: (v) => <StatusTag tone="blue" outline>{v}</StatusTag> },
                   { title: "Description", dataIndex: "label", render: (v, r) => v || r.filename },
                   { title: "File", dataIndex: "filename", ellipsis: true },
                   { title: "Size", dataIndex: "size", width: 80, align: "right", render: size },
                   { title: "Added by", dataIndex: "uploaded_by", width: 140 },
                   { title: "Added on", dataIndex: "created_at", width: 100, render: (v) => dmy(v) },
                   { title: "", key: "a", width: 120, render: (_, r) => <Space size={4}>
                     <Button size="small" icon={<EyeOutlined />} aria-label={`Open ${r.filename}`}
                             onClick={() => openAttachment(bid, r).catch((e: Error) => message.error(e.message))} />
                     <Button size="small" aria-label={`Download ${r.filename}`}
                             onClick={() => download(`/b/${bid}/attachments/${r.id}/file`, undefined, r.filename, "GET")}>Save</Button>
                     <Popconfirm title={`Remove ${r.filename}?`} onConfirm={() => del.mutate(r.id)}>
                       <Button size="small" danger icon={<DeleteOutlined />} aria-label={`Remove ${r.filename}`} /></Popconfirm></Space> },
                 ]} />
    </SectionCard>
  );
}

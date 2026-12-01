/** Files shared in the person's conversations, and their own Notes. */
import { DeleteOutlined, DownloadOutlined, EyeOutlined, PlusOutlined, PushpinFilled, PushpinOutlined } from "@ant-design/icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Checkbox, Input, Modal, Radio, Space, Table, Tooltip } from "antd";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { del, keys, openFile, patch, post, type ChatFile, type Note, type Person } from "../api/chat";
import { EmptyState, optionsFrom, PageHeader, SectionCard, useColumnFilters } from "../components/ui";
import { dateTime, fileSize } from "../lib/format";

type FileRow = ChatFile & { kind: string; uploaded_by: Person | null; conversation_title: string | null };

export function Files() {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [type, setType] = useState("all");
  const [mine, setMine] = useState(false);
  const r = useQuery({ queryKey: [...keys.files, q, type, mine], queryFn: () => api<{ items: FileRow[] }>(`/files?q=${encodeURIComponent(q)}&type=${type}&mine=${mine}`) });
  const f = useColumnFilters<FileRow>();
  const rows = r.data?.items ?? [];
  return (
    <div className="pc-pagewrap">
      <PageHeader title="Files" subtitle="Files shared in your conversations." />
      <SectionCard flush>
        <div className="pc-toolbar">
          <Input.Search value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search files" allowClear aria-label="Search files" style={{ maxWidth: 280 }} />
          <Radio.Group size="small" optionType="button" value={type} onChange={(e) => setType(e.target.value)}
                       options={[{ value: "all", label: "All" }, { value: "image", label: "Images" }, { value: "document", label: "Documents" }, { value: "media", label: "Audio / video" }, { value: "other", label: "Others" }]} />
          <Checkbox checked={mine} onChange={(e) => setMine(e.target.checked)}>Shared by me</Checkbox>
          {f.active && <Button onClick={f.reset}>Reset</Button>}
        </div>
        <Table<FileRow> rowKey="id" size="small" loading={r.isLoading} dataSource={rows} pagination={{ pageSize: 50, hideOnSinglePage: true }} onChange={f.onChange}
          locale={{ emptyText: f.emptyText(<EmptyState title="No files yet" description="Files you and others share in chats show here." />) }}
          columns={[
            { title: "Name", dataIndex: "name", ellipsis: true, ...f.search("name", "name", (x) => x.name) },
            { title: "Size", width: 90, align: "right", render: (_, f) => fileSize(f.size) },
            { title: "Shared by", width: 160, ...f.choice("by", "shared by", optionsFrom(rows, (x) => x.uploaded_by?.name ?? ""), (x) => x.uploaded_by?.name ?? ""), render: (_, x) => x.uploaded_by?.name },
            { title: "In", width: 180, ellipsis: true, ...f.choice("in", "conversation", optionsFrom(rows, (x) => x.conversation_title ?? ""), (x) => x.conversation_title ?? ""), render: (_, f) => f.conversation_id ? <a onClick={() => navigate(`/c/${f.conversation_id}`)}>{f.conversation_title}</a> : "" },
            { title: "Shared on", width: 170, render: (_, f) => dateTime(f.created_at) },
            { title: "", width: 80, render: (_, f) => <Space size={2}>
                <Tooltip title="Open"><Button size="small" type="text" icon={<EyeOutlined />} aria-label={`Open ${f.name}`} onClick={() => void openFile(f, true)} /></Tooltip>
                <Tooltip title="Download"><Button size="small" type="text" icon={<DownloadOutlined />} aria-label={`Download ${f.name}`} onClick={() => void openFile(f)} /></Tooltip>
              </Space> },
          ]} />
      </SectionCard>
    </div>
  );
}

const COLORS = ["", "blue", "green", "orange", "red", "purple", "teal", "slate"];

export function Notes() {
  const qc = useQueryClient();
  const { modal } = App.useApp();
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState<Partial<Note> | null>(null);
  const r = useQuery({ queryKey: [...keys.notes, q], queryFn: () => api<{ items: Note[] }>(`/notes?q=${encodeURIComponent(q)}`) });
  const done = () => void qc.invalidateQueries({ queryKey: keys.notes });
  const save = async () => {
    if (!edit) return;
    const body = { title: edit.title ?? "", body: edit.body ?? "", color: edit.color ?? "", pinned: !!edit.pinned };
    if (edit.id) await patch(`/notes/${edit.id}`, body); else await post("/notes", body);
    setEdit(null);
    done();
  };
  return (
    <div className="pc-pagewrap">
      <PageHeader title="Notes" subtitle="Your own notes. Nobody else can see them."
                  actions={<Button type="primary" icon={<PlusOutlined />} onClick={() => setEdit({ title: "", body: "", color: COLORS[1 + Math.floor(Math.random() * (COLORS.length - 2))] })}>New note</Button>} />
      <Input.Search value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search notes" allowClear aria-label="Search notes" style={{ maxWidth: 320 }} />
      {r.data && !r.data.items.length && <SectionCard><EmptyState title={q ? "No notes match" : "No notes yet"} description="Jot down to-dos and ideas here." /></SectionCard>}
      <div className="pc-notes-grid">
        {(r.data?.items ?? []).map((n) => (
          <article key={n.id} className={`pc-note${n.color ? ` pc-note--${n.color}` : ""}`} onClick={() => setEdit(n)} tabIndex={0}
                   onKeyDown={(e) => { if (e.key === "Enter") setEdit(n); }}>
            <header>
              <h3>{n.title || "Untitled"}</h3>
              <Space size={0} onClick={(e) => e.stopPropagation()}>
                <Button size="small" type="text" icon={n.pinned ? <PushpinFilled /> : <PushpinOutlined />} aria-label={n.pinned ? "Unpin" : "Pin"}
                        onClick={async () => { await patch(`/notes/${n.id}`, { pinned: !n.pinned }); done(); }} />
                <Button size="small" type="text" icon={<DeleteOutlined />} aria-label="Delete note"
                        onClick={() => modal.confirm({ title: "Delete this note?", okText: "Delete", okButtonProps: { danger: true }, onOk: async () => { await del(`/notes/${n.id}`); done(); } })} />
              </Space>
            </header>
            <p>{n.body.slice(0, 400)}</p>
            <footer>{dateTime(n.updated_at)}</footer>
          </article>
        ))}
      </div>
      <Modal open={!!edit} title={edit?.id ? "Edit note" : "New note"} onCancel={() => setEdit(null)} onOk={() => void save()} okText="Save"
             maskClosable={false} destroyOnHidden
             okButtonProps={{ disabled: !edit?.title?.trim() && !edit?.body?.trim() }}>
        {edit && (
          <Space direction="vertical" style={{ width: "100%" }}>
            <Input autoFocus value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} placeholder="Title" aria-label="Title" maxLength={200} />
            <Input.TextArea value={edit.body} onChange={(e) => setEdit({ ...edit, body: e.target.value })} placeholder="Write your note" aria-label="Note" autoSize={{ minRows: 6 }} />
            <div className="pc-swatches" role="radiogroup" aria-label="Colour">
              {COLORS.map((c) => (
                <button key={c || "none"} type="button" role="radio" aria-checked={(edit.color ?? "") === c} aria-label={c || "No colour"}
                        className={`pc-swatch pc-note--${c || "none"}${(edit.color ?? "") === c ? " pc-swatch--on" : ""}`} onClick={() => setEdit({ ...edit, color: c })} />
              ))}
            </div>
            <Checkbox checked={!!edit.pinned} onChange={(e) => setEdit({ ...edit, pinned: e.target.checked })}>Pin to top</Checkbox>
          </Space>
        )}
      </Modal>
    </div>
  );
}

/** The learner's side of an assignment: status, due date and next action first, then what to hand in, the upload and
 * submit, and every earlier version with the reviewer's feedback. The server enforces every rule shown here. */
import { CheckSquareOutlined, DeleteOutlined, DownloadOutlined, PaperClipOutlined, SendOutlined, UploadOutlined } from "@ant-design/icons";
import { useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Input, Space } from "antd";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import { errMsg, fmtDate, fmtSize, openFile, upload } from "../common";
import { SectionCard, StatusTag } from "../components/ui";
import { putLesson, useLrRefresh } from "./api";
import { AssignmentStateTag, DueTag } from "./status";
import type { FileRef, LessonDetail, SubmissionOut } from "./types";

export function FileList({ files, onRemove }: { files: FileRef[]; onRemove?: (f: FileRef) => void }) {
  if (!files.length) return null;
  return (
    <ul className="lr-files">
      {files.map((f) => (
        <li key={f.id}>
          <PaperClipOutlined aria-hidden />
          <a onClick={() => void openFile(f.url, f.name)}>{f.name}</a>
          <span className="kb-muted">{fmtSize(f.size)}</span>
          <Button size="small" type="text" icon={<DownloadOutlined />} aria-label={`Download ${f.name}`} onClick={() => void openFile(f.url, f.name, true)} />
          {onRemove && <Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label={`Remove ${f.name}`} onClick={() => onRemove(f)} />}
        </li>
      ))}
    </ul>
  );
}

export function VersionList({ items, checklist }: { items: SubmissionOut[]; checklist: string[] }) {
  return (
    <ol className="lr-versions">
      {items.map((s) => (
        <li key={s.id} className="lr-version">
          <div className="lr-version__head">
            <strong>Version {s.version}</strong>
            <AssignmentStateTag state={s.status} />
            <span className="kb-muted">Submitted {fmtDate(s.submitted_at, true)}</span>
          </div>
          {s.note && <p className="lr-version__note">{s.note}</p>}
          <FileList files={s.files} />
          {s.reviewed_at && (
            <div className={`lr-feedback lr-feedback--${s.status}`}>
              <div className="lr-feedback__by">{s.reviewer_name} · {fmtDate(s.reviewed_at, true)}</div>
              {s.feedback ? <p>{s.feedback}</p> : <p className="kb-muted">No comments.</p>}
              {checklist.length > 0 && (
                <ul className="lr-checks">
                  {checklist.map((c, i) => <li key={i} className={s.checks[i] ? "lr-checks__ok" : "lr-checks__no"}>{s.checks[i] ? "✓" : "✗"} {c}</li>)}
                </ul>
              )}
            </div>
          )}
        </li>
      ))}
    </ol>
  );
}

export default function AssignmentPanel({ l, instructions }: { l: LessonDetail; instructions: ReactNode }) {
  const a = l.assignment!;
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const qc = useQueryClient();
  const refresh = useLrRefresh();
  const { message } = App.useApp();
  // The content may be cached by its id and by its readable link: refresh whichever copies hold it.
  const reload = () => {
    void qc.invalidateQueries({ queryKey: ["lr", "lesson"], predicate: (q) => (q.state.data as { id?: string } | undefined)?.id === l.id });
    refresh(l.course_id);
  };
  const latest = a.submissions[0];

  const addFiles = () => {
    const input = document.createElement("input");
    input.type = "file";
    input.multiple = true;
    input.onchange = async () => {
      const files = Array.from(input.files ?? []);
      setBusy(true);
      try {
        for (const f of files) await upload(`/learning/lessons/${l.id}/submission-files`, f);
      } catch (e) { message.error(errMsg(e)); } finally { setBusy(false); reload(); }
    };
    input.click();
  };
  const remove = async (f: FileRef) => {
    try { await api(`/learning/submission-files/${f.id}`, { method: "DELETE" }); reload(); } catch (e) { message.error(errMsg(e)); }
  };
  const submit = async () => {
    setBusy(true);
    try {
      const out = await api<LessonDetail>(`/learning/lessons/${l.id}/submissions`, { method: "POST", body: { note, file_ids: a.draft_files.map((f) => f.id) } });
      putLesson(qc, out);
      refresh(l.course_id);
      setNote("");
      message.success("Submitted for review");
    } catch (e) { message.error(errMsg(e)); } finally { setBusy(false); }
  };

  return (
    <>
      <SectionCard>
        <div className="lr-status">
          <div className="lr-status__row">
            <AssignmentStateTag state={a.state} />
            {a.state !== "approved" && <DueTag on={a.due_on} overdue={a.overdue} />}
            {!a.required && <StatusTag tone="slate" outline>Optional: not needed to complete the course</StatusTag>}
            {a.required && <StatusTag tone="purple" outline>Required to complete the course</StatusTag>}
          </div>
          <div className="lr-status__next"><strong>Next:</strong> {a.next_action}</div>
          <div className="kb-muted">Reviewer: {a.reviewer_name || "the course responsible"}{a.skill ? ` · Skill: ${a.skill}` : ""}</div>
        </div>
        {a.can_review && a.pending_reviews > 0 && (
          <Alert style={{ marginTop: 12 }} type="info" showIcon title={`${a.pending_reviews} submission(s) of this assignment are waiting for your review.`}
            action={<Link to="/reviews">Open reviews</Link>} />
        )}
      </SectionCard>

      {a.state === "changes_requested" && latest && (
        <Alert type="warning" showIcon title={`Changes requested by ${latest.reviewer_name}`}
          description={<span style={{ whiteSpace: "pre-wrap" }}>{latest.feedback}</span>} />
      )}

      <SectionCard title="Instructions">{instructions}</SectionCard>

      {(a.expected_output || a.samples.length > 0 || a.checklist.length > 0) && (
        <SectionCard title="What to hand in">
          {a.expected_output && <p style={{ whiteSpace: "pre-wrap" }}>{a.expected_output}</p>}
          {a.samples.length > 0 && <><div className="lr-label">Sample files</div><FileList files={a.samples} /></>}
          {a.checklist.length > 0 && (
            <>
              <div className="lr-label"><CheckSquareOutlined /> The reviewer checks</div>
              <ul className="lr-checklist">{a.checklist.map((c, i) => <li key={i}>{c}</li>)}</ul>
            </>
          )}
        </SectionCard>
      )}

      {l.enrolled && a.can_submit && (
        <SectionCard title={latest ? `Resubmit (version ${latest.version + 1})` : "Your work"}>
          <FileList files={a.draft_files} onRemove={(f) => void remove(f)} />
          <Space orientation="vertical" style={{ width: "100%" }}>
            <Button icon={<UploadOutlined />} loading={busy} onClick={addFiles}>{a.draft_files.length ? "Add more files" : "Upload files"}</Button>
            <Input.TextArea aria-label="Note for the reviewer" value={note} onChange={(e) => setNote(e.target.value)} autoSize={{ minRows: 2 }}
              maxLength={5000} placeholder="Note for the reviewer (optional)" />
            <Button type="primary" icon={<SendOutlined />} disabled={!a.draft_files.length} loading={busy} onClick={() => void submit()}>
              Submit for review
            </Button>
            {!a.draft_files.length && <span className="kb-muted">Upload at least one file to submit.</span>}
          </Space>
        </SectionCard>
      )}

      {a.submissions.length > 0 && (
        <SectionCard title="Submissions" extra={<span className="kb-muted">{a.submissions.length} version(s)</span>}>
          <VersionList items={a.submissions} checklist={a.checklist} />
        </SectionCard>
      )}
    </>
  );
}

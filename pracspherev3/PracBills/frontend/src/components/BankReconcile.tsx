/** Banking 2.0 part 06: the Reconcile tab as a checklist (root HARD RULE 3). Five items, each opened in any order; done ones
 * green with a tick, progress "n / 5 done". Finalise is the only locked action and shows every reason (evidence on the action:
 * difference 0, lines processed, coverage checked or acknowledged; maker-checker when the business turns reviews on). Every
 * figure comes from the server (services/bank_reconcile). Also: the bank reconciliation statement (PDF / CSV), the history
 * with kept versions, and the items outstanding at the opening date. */
import { BorderOutlined, CheckSquareFilled, DeleteOutlined, DownloadOutlined, FileTextOutlined, PlusOutlined, UndoOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Checkbox, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Radio, Space, Typography } from "antd";
import dayjs from "dayjs";
import { useEffect, useMemo, useRef, useState } from "react";

import { getToken } from "../api/client";
import { atLeast, useAuth } from "../auth";
import type { BankAcct } from "../lib/bank";
import { bapi, qs, useBiz } from "../lib/biz";
import { dmy, money, saveText, todayIso } from "../lib/format";
import { pdfName, saveElementAsPdf } from "../lib/pdf";
import { DataTable, EmptyState, LoadingState, SectionCard, StatCard, StatusTag } from "./ui";
import { FormJson } from "../components/ui";

type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export interface CheckItem { n: number; key: string; title: string; status: "done" | "warning" | "acknowledged" | "open"; done: boolean; summary: string; warning?: string; detail: Any }
export interface Blocker { code: string; item: string; message: string }

const signed = (v?: string | null) => (v === null || v === undefined ? "" : money(v));
const STATUS_TONE: Record<string, "blue" | "orange" | "green"> = { draft: "blue", submitted: "orange", reconciled: "green" };

/** The checklist item's short state, for the box and the tag. */
export function itemState(i: CheckItem): { tone: "green" | "orange" | "blue" | "slate"; label: string } {
  if (i.status === "acknowledged") return { tone: "green", label: "Acknowledged" };
  if (i.status === "warning") return { tone: "orange", label: "Done, check" };
  if (i.done) return { tone: "green", label: "Done" };
  return { tone: "slate", label: "Open" };
}

async function download(bid: string, path: string, name: string): Promise<void> {
  const res = await fetch(`/api/b/${bid}${path}`, { headers: { Authorization: `Bearer ${getToken() ?? ""}` } });
  if (!res.ok) throw new Error(res.status === 401 ? "Your sign-in expired; reload the page and try again" : "Download failed");
  saveText(name, await res.text());
}

// ---------------------------------------------------------------- the tab
export default function Reconcile({ bank, onShowLines, onChanged }: { bank: BankAcct; onShowLines: (ids: string[], label: string) => void; onChanged: () => void }) {
  const { bid } = useBiz();
  const qc = useQueryClient();
  const recs = useQuery({ queryKey: ["bank-recs", bid, bank.id], queryFn: () => bapi<Any>(bid, `/bank-accounts/${bank.id}/reconciliations`) });
  const [statement, setStatement] = useState<{ path: string; title: string } | null>(null);
  const items: Any[] = recs.data?.items ?? [];
  const open = items.find((r) => r.status === "draft" || r.status === "submitted");
  const refresh = () => { onChanged(); void qc.invalidateQueries({ queryKey: ["bank-rec", bid] }); void qc.invalidateQueries({ queryKey: ["bank-recs", bid] }); };
  if (recs.isLoading) return <LoadingState />;
  return (
    <div className="pb-recon">
      {open ? <OpenReconciliation rid={open.id} bank={bank} onShowLines={onShowLines} onChanged={refresh}
                                   onStatement={() => setStatement({ path: `/reconciliations/${open.id}/statement`, title: `Bank reconciliation statement to ${dmy(open.end_date)}` })} />
        : !bank.archived && <StartCard bank={bank} data={recs.data} onDone={refresh} />}
      {(recs.data?.opening_items?.length > 0 || (!items.length && bank.opening_date && !bank.archived)) && <OpeningItems bank={bank} onDone={refresh} />}
      <History bank={bank} data={recs.data} onChanged={refresh} onStatement={setStatement} />
      <StatementDrawer target={statement} onClose={() => setStatement(null)} />
    </div>
  );
}

// ---------------------------------------------------------------- start
function StartCard({ bank, data, onDone }: { bank: BankAcct; data: Any | undefined; onDone: () => void }) {
  const { bid } = useBiz();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const prop0 = data?.proposal ?? {};
  const [end, setEnd] = useState<string | null>(prop0.end_date ?? null);
  const prop = useQuery({ queryKey: ["bank-rec-prop", bid, bank.id, end], enabled: !!end,
                          queryFn: () => bapi<Any>(bid, `/bank-accounts/${bank.id}/reconciliation-proposal${qs({ end_date: end })}`) });
  useEffect(() => { form.setFieldsValue({ end_date: end ? dayjs(end) : dayjs(todayIso()) }); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  // the statement's figure for the chosen date; a date with none leaves the field empty for the person to type
  useEffect(() => { if (prop.data) form.setFieldsValue({ closing_balance: prop.data.closing_balance ? Number(prop.data.closing_balance) : undefined }); }, [prop.data]); // eslint-disable-line react-hooks/exhaustive-deps
  const typed = Form.useWatch("closing_balance", form);
  const start = useMutation({ mutationFn: (v: Any) => bapi(bid, `/bank-accounts/${bank.id}/reconciliations`, { method: "POST", body: { end_date: v.end_date.format("YYYY-MM-DD"), closing_balance: v.closing_balance === undefined || v.closing_balance === null ? null : String(v.closing_balance) } }),
                              onSuccess: onDone, onError: (e: Error) => message.error(e.message) });
  const stmt = prop.data?.closing_balance;
  const differs = stmt !== null && stmt !== undefined && typed !== undefined && typed !== null && Number(typed).toFixed(2) !== Number(stmt).toFixed(2);
  return (
    <SectionCard title="Start a reconciliation">
      <Typography.Paragraph type="secondary">
        From {data?.next_start ? dmy(data.next_start) : "the opening date"} at ₹ {money(data?.next_opening ?? 0)}
        {data?.items?.length ? " (the last finalised closing balance)" : Number(prop0.opening_items_total ?? 0) !== 0 ? " (the opening balance adjusted for the items outstanding then, below)" : ""}.
        The closing balance is taken from the imported statement; book entries already matched to statement lines are ticked for you.
      </Typography.Paragraph>
      <Form form={form} layout="vertical" size="small" className="pb-recon__start" onFinish={(v) => start.mutate(v)}>
        <Form.Item name="end_date" label="Statement end date" rules={[{ required: true }]}>
          <DatePicker format="DD-MM-YYYY" style={{ width: "100%" }}
                      onChange={(d) => { setEnd(d ? d.format("YYYY-MM-DD") : null); form.setFieldsValue({ closing_balance: undefined }); }} />
        </Form.Item>
        <Form.Item name="closing_balance" label="Closing balance (₹)" rules={[{ required: !stmt, message: "Type the bank's closing balance" }]}
                   extra={prop.data ? (stmt ? `Statement: ₹ ${money(stmt)}, ${prop.data.source}.` : prop.data.source) : undefined}>
          <InputNumber precision={2} style={{ width: "100%" }} />
        </Form.Item>
        <Form.Item label=" "><Button type="primary" htmlType="submit" loading={start.isPending}>Start</Button></Form.Item>
      </Form>
      {differs && <Alert type="warning" showIcon title={`The imported statement shows ₹ ${money(stmt)} at the end of ${dmy(end)}`} description="You can still start with the figure you typed; the checklist keeps the warning." />}
    </SectionCard>
  );
}

// ---------------------------------------------------------------- an open reconciliation: the checklist
function OpenReconciliation({ rid, bank, onShowLines, onChanged, onStatement }: {
  rid: string; bank: BankAcct; onShowLines: (ids: string[], label: string) => void; onChanged: () => void; onStatement: () => void;
}) {
  const { bid } = useBiz();
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const cur = useQuery({ queryKey: ["bank-rec", bid, rid], queryFn: () => bapi<Any>(bid, `/reconciliations/${rid}`) });
  const [sel, setSel] = useState<string | null>(null);
  const [asking, setAsking] = useState<null | "return" | "takeback">(null);
  const put = useMutation({ mutationFn: (body: Any) => bapi<Any>(bid, `/reconciliations/${rid}`, { method: "PUT", body }),
                            onSuccess: (r) => { qc.setQueryData(["bank-rec", bid, rid], r); onChanged(); }, onError: (e: Error) => message.error(e.message) });
  const post = useMutation({ mutationFn: ({ path, body }: { path: string; body?: Any }) => bapi<Any>(bid, `/reconciliations/${rid}/${path}`, { method: "POST", body }),
                             onSuccess: (r, v) => {
                               message.success(v.path === "complete" || v.path === "approve" ? "Reconciliation finalised" : v.path === "submit" ? "Submitted for review" : v.path === "acknowledge" ? "Acknowledged" : "Returned");
                               qc.setQueryData(["bank-rec", bid, rid], r); setAsking(null); onChanged();
                             }, onError: (e: Error) => message.error(e.message) });
  const del = useMutation({ mutationFn: () => bapi(bid, `/reconciliations/${rid}`, { method: "DELETE" }),
                            // drop it from the list first and refresh only after this panel is gone, so its detail query is not asked
                            // for again (404)
                            onSuccess: () => {
                              qc.setQueryData(["bank-recs", bid, bank.id], (o: Any | undefined) => o && { ...o, items: o.items.filter((x: Any) => x.id !== rid) });
                              qc.removeQueries({ queryKey: ["bank-rec", bid, rid], exact: true });
                              message.success("Discarded"); setTimeout(onChanged, 100);
                            }, onError: (e: Error) => message.error(e.message) });
  const r = cur.data;
  const list: CheckItem[] = r?.checklist?.items ?? [];
  useEffect(() => { if (r && sel === null) setSel((list.find((i) => !i.done) ?? list[0])?.key ?? null); }, [r]); // eslint-disable-line react-hooks/exhaustive-deps
  // a finalised reconciliation comes back without its checklist (it is kept as a version); this panel closes once the list
  // refreshes, so until then it shows as loading instead of reading the missing checklist (BK2-08: the page went blank)
  if (!r || !r.checklist) return <LoadingState />;
  const it = Object.fromEntries(list.map((i) => [i.key, i])) as Record<string, CheckItem>;
  const editable = r.status === "draft" && !bank.archived;
  const blockers: Blocker[] = r.blockers ?? [];
  const mine = !!user?.id && (r.submitted_by_id === user.id || r.created_by_id === user.id);
  const manager = atLeast(user, "manager");
  const done = r.checklist.done as number;
  return (
    <>
      <SectionCard title={`Reconciliation ${dmy(r.start_date)} to ${dmy(r.end_date)}`}
                   extra={<Space size={4} wrap><StatusTag tone={STATUS_TONE[r.status] ?? "blue"}>{r.status_label}</StatusTag>
                     <StatusTag tone={done === r.checklist.total ? "green" : "blue"} outline>{done} / {r.checklist.total} done</StatusTag></Space>}>
        {r.returned_note && r.status === "draft" && <Alert type="warning" showIcon style={{ marginBottom: 12 }} title="Returned by the reviewer" description={r.returned_note} />}
        {r.status === "submitted" && <Alert type="info" showIcon style={{ marginBottom: 12 }} title={`Submitted by ${r.submitted_by} on ${dmy(r.submitted_at?.slice(0, 10))}`}
                                            description={mine ? "A manager who did not prepare it approves it, or returns it with what to change." : manager ? "Check the checklist and the statement, then approve it or return it." : "Waiting for a manager to approve it."} />}
        <ul className="pb-recon__steps" aria-label="Reconciliation checklist">
          {list.map((i) => {
            const s = itemState(i);
            return (
              <li key={i.key}>
                <button type="button" className={`pb-recon__step${i.done ? " pb-recon__step--done" : ""}${sel === i.key ? " pb-recon__step--sel" : ""}`}
                        aria-pressed={sel === i.key} onClick={() => setSel(i.key)}>
                  <span aria-hidden className="pb-recon__box">{i.done ? <CheckSquareFilled /> : <BorderOutlined />}</span>
                  <span className="pb-recon__text">
                    <span className="pb-recon__title">{i.n}. {i.title}</span>
                    <span className="pb-recon__sum">{i.summary}</span>
                  </span>
                  <StatusTag tone={s.tone} outline={s.tone === "slate"}>{s.label}</StatusTag>
                </button>
              </li>);
          })}
        </ul>
        {sel && it[sel] && (
          <div className="pb-recon__detail" role="region" aria-label={it[sel].title}>
            {sel === "period" && <PeriodItem r={r} item={it.period} editable={editable} saving={put.isPending} onSave={(b) => put.mutate(b)} />}
            {sel === "coverage" && <CoverageItem item={it.coverage} editable={editable} saving={post.isPending} onShowLines={onShowLines}
                                                 onAck={(note) => post.mutate({ path: "acknowledge", body: { note } })} />}
            {sel === "lines" && <LinesItem item={it.lines} onShowLines={onShowLines} />}
            {sel === "cleared" && <ClearedItem r={r} item={it.cleared} editable={editable} saving={put.isPending} onTicks={(cleared) => put.mutate({ cleared })} />}
            {sel === "difference" && <DifferenceItem r={r} item={it.difference} />}
          </div>)}
      </SectionCard>
      <SectionCard title="Finalise" style={{ marginTop: 12 }}>
        {blockers.length > 0 ? (
          <Alert type="warning" showIcon title="Finalise needs" description={<ul className="pb-check__list">{blockers.map((b) => (
            <li key={b.code}><Button type="link" size="small" className="pb-recon__why" onClick={() => setSel(b.item)}>{b.message}</Button></li>))}</ul>} />
        ) : r.status === "draft" && <Alert type="success" showIcon title="Ready to finalise" description={r.reviewer_required ? "This business has reviews on: submit it, and a manager who did not start or submit it approves it." : "Finalising freezes the ticked entries until a manager reopens it."} />}
        <Space wrap style={{ marginTop: 12 }}>
          {r.status === "draft" && !r.reviewer_required && (
            <Popconfirm title={`Finalise the reconciliation to ${dmy(r.end_date)}?`} description="The ticked entries are frozen and the statement is kept." onConfirm={() => post.mutate({ path: "complete" })} disabled={blockers.length > 0}>
              <Button type="primary" disabled={blockers.length > 0 || bank.archived} loading={post.isPending}>Finalise</Button></Popconfirm>)}
          {r.status === "draft" && r.reviewer_required && <Button type="primary" disabled={blockers.length > 0 || bank.archived} loading={post.isPending} onClick={() => post.mutate({ path: "submit" })}>Submit for review</Button>}
          {r.status === "submitted" && manager && !mine && <Button type="primary" disabled={blockers.length > 0} loading={post.isPending} onClick={() => post.mutate({ path: "approve" })}>Approve and finalise</Button>}
          {r.status === "submitted" && manager && !mine && <Button onClick={() => setAsking("return")}>Return...</Button>}
          {r.status === "submitted" && mine && <Button onClick={() => setAsking("takeback")}>Take back...</Button>}
          {r.status === "submitted" && mine && <Typography.Text type="secondary">You prepared it: a manager who did not start or submit it approves it.</Typography.Text>}
          <Button icon={<FileTextOutlined />} onClick={onStatement}>Bank reconciliation statement</Button>
          {r.status === "draft" && <Popconfirm title="Discard this reconciliation?" description="Statements kept from earlier finalisations stay." onConfirm={() => del.mutate()}><Button>Discard</Button></Popconfirm>}
        </Space>
      </SectionCard>
      <ReasonModal open={!!asking} title={asking === "return" ? "Return to the preparer" : "Take it back"} okText={asking === "return" ? "Return" : "Take back"}
                   label={asking === "return" ? "What to change" : "Why"} saving={post.isPending} onClose={() => setAsking(null)}
                   onSave={(reason) => post.mutate({ path: "return", body: { reason } })} />
    </>
  );
}

function PeriodItem({ r, item, editable, saving, onSave }: { r: Any; item: CheckItem; editable: boolean; saving: boolean; onSave: (b: Any) => void }) {
  const [form] = Form.useForm();
  useEffect(() => { form.setFieldsValue({ end_date: dayjs(r.end_date), closing_balance: Number(r.closing_balance) }); }, [r.end_date, r.closing_balance]); // eslint-disable-line react-hooks/exhaustive-deps
  const st = item.detail?.statement_closing;
  return (
    <>
      <Typography.Paragraph type="secondary">The bank's closing balance on the statement end date. {st ? `The imported statement shows ₹ ${money(st)} (${item.detail.source}).` : item.detail?.source ? `No figure from the import: ${item.detail.source}.` : ""}</Typography.Paragraph>
      {item.warning && <Alert type="warning" showIcon style={{ marginBottom: 8 }} title={item.warning} />}
      <Form form={form} layout="vertical" size="small" className="pb-recon__start" disabled={!editable}
            onFinish={(v) => onSave({ end_date: v.end_date.format("YYYY-MM-DD"), closing_balance: String(v.closing_balance) })}>
        <FormJson form={form} kind="reconciliation" />
        <Form.Item name="end_date" label="Statement end date" rules={[{ required: true }]}><DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} /></Form.Item>
        <Form.Item name="closing_balance" label="Closing balance (₹)" rules={[{ required: true }]}><InputNumber precision={2} style={{ width: "100%" }} /></Form.Item>
        <Form.Item label=" ">
          <Space size={6} wrap>
            <Button htmlType="submit" loading={saving}>Save</Button>
            {st && Number(st) !== Number(r.closing_balance) && editable && <Button onClick={() => onSave({ closing_balance: st })}>Use ₹ {money(st)}</Button>}
          </Space>
        </Form.Item>
      </Form>
    </>
  );
}

function CoverageItem({ item, editable, saving, onShowLines, onAck }: { item: CheckItem; editable: boolean; saving: boolean; onShowLines: (ids: string[], label: string) => void; onAck: (note: string) => void }) {
  const [note, setNote] = useState("");
  const issues: Any[] = item.detail?.issues ?? [];
  const ack = item.detail?.acknowledged;
  return (
    <>
      <Typography.Paragraph type="secondary">Does the imported statement hold together over the period: running balances follow on, no statement period missing, no line imported twice, and it opens where the reconciliation opens.</Typography.Paragraph>
      {issues.length === 0 ? <Alert type="success" showIcon title="No breaks, gaps or duplicates in the period" />
        : <ul className="pb-check__list">{issues.map((i) => <li key={i.key}>{i.text}{" "}{i.line_ids?.length > 0 && <Button size="small" type="link" onClick={() => onShowLines(i.line_ids, "coverage")}>Show</Button>}</li>)}</ul>}
      {(item.detail?.notes ?? []).map((n: string) => <Alert key={n} type="info" showIcon style={{ marginTop: 8 }} title={n} />)}
      {ack && <Alert type="success" showIcon style={{ marginTop: 8 }} title={`Acknowledged by ${ack.by} on ${dmy(String(ack.at).slice(0, 10))}`} description={ack.note} />}
      {issues.length > 0 && !ack && editable && (
        <div className="pb-recon__ack">
          <Input.TextArea rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why these are in order (for example: the bank confirmed the missing entry)" aria-label="Acknowledgement note" />
          <Button disabled={note.trim().length < 3} loading={saving} onClick={() => onAck(note.trim())}>Acknowledge with this note</Button>
        </div>)}
    </>
  );
}

function LinesItem({ item, onShowLines }: { item: CheckItem; onShowLines: (ids: string[], label: string) => void }) {
  const ids: string[] = item.detail?.line_ids ?? [];
  return (
    <>
      <Typography.Paragraph type="secondary">Every statement line up to the end date is matched, recorded or excluded with a reason. Lines marked for investigation are still to process.</Typography.Paragraph>
      {ids.length ? (
        <Space wrap>
          <span>{item.summary} (net ₹ {money(item.detail.amount)}).</span>
          <Button size="small" type="primary" onClick={() => onShowLines(ids, "reconcile")}>Show {ids.length === 1 ? "it" : `these ${ids.length}`} in the statement</Button>
        </Space>) : <Alert type="success" showIcon title={item.summary} />}
    </>
  );
}

function ClearedItem({ r, item, editable, saving, onTicks }: { r: Any; item: CheckItem; editable: boolean; saving: boolean; onTicks: (keys: string[]) => void }) {
  const txns: Any[] = r.transactions ?? [];
  const cleared = useMemo(() => new Set<string>(txns.filter((t) => t.cleared).map((t) => t.key)), [txns]);
  const missing: string[] = item.detail?.missing ?? [];
  const toggle = (key: string, on: boolean) => { const next = new Set(cleared); if (on) next.add(key); else next.delete(key); onTicks([...next]); };
  return (
    <>
      <Typography.Paragraph type="secondary">Tick each entry the bank's statement shows by the end date. What stays unticked is listed in the statement as a deposit in transit or an unpresented payment.</Typography.Paragraph>
      <Space wrap style={{ marginBottom: 8 }}>
        <StatusTag tone="blue" outline>Deposits in transit ₹ {money(item.detail?.deposits_in_transit ?? 0)}</StatusTag>
        <StatusTag tone="blue" outline>Unpresented payments ₹ {money(item.detail?.unpresented_payments ?? 0)}</StatusTag>
        {missing.length > 0 && editable && <Button size="small" type="primary" loading={saving} onClick={() => onTicks([...cleared, ...missing])}>Tick the {missing.length} the statement confirms</Button>}
      </Space>
      <DataTable size="small" rowKey="key" dataSource={txns} pagination={txns.length > 50 ? { pageSize: 50, showSizeChanger: false } : false} loading={saving} scroll={{ x: 760 }}
                 locale={{ emptyText: <EmptyState compact title="No entries in the books up to the end date" /> }}
                 columns={[
                   { title: "Cleared", key: "c", width: 84, grid: { value: (t: Any) => (t.cleared ? "Cleared" : "Not cleared") },
                     render: (_, t: Any) => <Checkbox checked={t.cleared} disabled={!editable} aria-label={`Cleared: ${t.label} ${t.number ?? ""}`} onChange={(e) => toggle(t.key, e.target.checked)} /> },
                   { title: "Date", dataIndex: "date", render: dmy, width: 104, className: "pb-nowrap" },
                   { title: "Entry", key: "t", grid: { value: (t: Any) => `${t.label}${t.party ? `: ${t.party}` : ""}` }, render: (_, t: Any) => <>{t.label}{t.party ? `: ${t.party}` : ""}<div className="pb-muted">{t.number}</div></> },
                   { title: "Deposits", dataIndex: "deposit", align: "right", width: 120, render: signed },
                   { title: "Withdrawals", dataIndex: "withdrawal", align: "right", width: 120, render: signed },
                   { title: "Statement", key: "s", width: 140, grid: { value: (t: Any) => (t.on_statement ? "On statement" : t.statement_line_id ? "Linked, later" : "Not linked") },
                     render: (_, t: Any) => (t.on_statement ? <StatusTag tone="green" outline>On statement</StatusTag> : t.statement_line_id ? <StatusTag tone="blue" outline>Linked, later</StatusTag> : <span className="pb-muted">Not linked</span>) },
                 ]} />
    </>
  );
}

function DifferenceItem({ r, item }: { r: Any; item: CheckItem }) {
  return (
    <>
      <div className="pr-stat-grid pb-stats-4">
        <StatCard label="Opening balance" value={`₹ ${money(r.opening_balance)}`} tone="slate" />
        <StatCard label="Cleared" value={`₹ ${money(r.cleared_amount)} (${r.cleared_count})`} tone="blue" />
        <StatCard label="Statement closing" value={`₹ ${money(r.closing_balance)}`} tone="slate" />
        <StatCard label="Difference" value={`₹ ${money(r.difference)}`} tone={item.done ? "green" : "red"} />
      </div>
      <Typography.Paragraph type="secondary" style={{ marginTop: 8 }}>{item.summary}. There is no adjustment line: a difference is cleared by recording what is missing or correcting what is wrong (Review on the statement line, or Add transaction), then ticking it.</Typography.Paragraph>
    </>
  );
}

// ---------------------------------------------------------------- history and versions
function History({ bank, data, onChanged, onStatement }: { bank: BankAcct; data: Any | undefined; onChanged: () => void; onStatement: (t: { path: string; title: string }) => void }) {
  const { bid } = useBiz();
  const { user } = useAuth();
  const { message } = App.useApp();
  const [reopening, setReopening] = useState<Any | null>(null);
  const done: Any[] = (data?.items ?? []).filter((x: Any) => x.status === "reconciled");
  const latest = done[0];
  const earlier: Any[] = (data?.versions ?? []).filter((v: Any) => v.reopened_at);
  const reopen = useMutation({ mutationFn: ({ id, reason }: { id: string; reason: string }) => bapi(bid, `/reconciliations/${id}/reopen`, { method: "POST", body: { reason } }),
                               onSuccess: () => { message.success("Reopened; its statement is kept as a version"); setReopening(null); onChanged(); }, onError: (e: Error) => message.error(e.message) });
  return (
    <>
      <SectionCard flush title="Reconciliation history" style={{ marginTop: 12 }}>
        <DataTable size="small" rowKey="id" dataSource={done} pagination={false} scroll={{ x: 900 }}
                   locale={{ emptyText: <EmptyState compact title="Not reconciled yet" /> }}
                   columns={[
                     { title: "Period", key: "p", className: "pb-nowrap", grid: { value: (x: Any) => x.end_date }, render: (_, x: Any) => `${dmy(x.start_date)} to ${dmy(x.end_date)}` },
                     { title: "Closing balance", dataIndex: "closing_balance", align: "right", width: 140, render: (v) => money(v) },
                     { title: "Entries", dataIndex: "cleared_count", align: "right", width: 90 },
                     { title: "Prepared by", dataIndex: "prepared_by", width: 150 },
                     { title: "Approved by", dataIndex: "approved_by", width: 150, render: (v) => v || <span className="pb-muted">No review</span> },
                     { title: "Finalised", key: "f", width: 170, grid: { value: (x: Any) => x.reconciled_at }, render: (_, x: Any) => <>{x.reconciled_by}<div className="pb-muted">{dmy(x.reconciled_at?.slice(0, 10))}{x.version > 1 ? ` · version ${x.version}` : ""}</div></> },
                     { title: "", key: "a", width: 190, fixed: "right", render: (_, x: Any) => <Space size={4}>
                         <Button size="small" icon={<FileTextOutlined />} onClick={() => onStatement({ path: `/reconciliations/${x.id}/statement`, title: `Bank reconciliation statement to ${dmy(x.end_date)}` })}>Statement</Button>
                         {x.id === latest?.id && atLeast(user, "manager") && !bank.archived && <Button size="small" icon={<UndoOutlined />} onClick={() => setReopening(x)}>Reopen</Button>}</Space> },
                   ]} />
      </SectionCard>
      {earlier.length > 0 && (
        <SectionCard flush title="Earlier versions (reopened)" style={{ marginTop: 12 }}>
          <DataTable size="small" rowKey="id" dataSource={earlier} pagination={false} scroll={{ x: 820 }}
                     columns={[
                       { title: "Period", key: "p", className: "pb-nowrap", grid: { value: (v: Any) => v.end_date }, render: (_, v: Any) => `${dmy(v.start_date)} to ${dmy(v.end_date)}` },
                       { title: "Version", dataIndex: "version", align: "right", width: 90 },
                       { title: "Closing balance", dataIndex: "closing_balance", align: "right", width: 140, render: (v) => money(v) },
                       { title: "Finalised by", dataIndex: "finalised_by", width: 150 },
                       { title: "Reopened", key: "r", grid: { value: (v: Any) => `${v.reopened_by} ${v.reopen_reason}` }, render: (_, v: Any) => <>{v.reopened_by} on {dmy(v.reopened_at?.slice(0, 10))}<div className="pb-muted">{v.reopen_reason}</div></> },
                       { title: "", key: "a", width: 120, fixed: "right", render: (_, v: Any) => <Button size="small" icon={<FileTextOutlined />} onClick={() => onStatement({ path: `/reconciliation-versions/${v.id}`, title: `Version ${v.version}: statement to ${dmy(v.end_date)}` })}>Statement</Button> },
                     ]} />
        </SectionCard>)}
      <ReasonModal open={!!reopening} title={reopening ? `Reopen the reconciliation to ${dmy(reopening.end_date)}` : ""} okText="Reopen" label="Why it is reopened" saving={reopen.isPending}
                   intro="Its entries can change again. The statement as finalised is kept as a version, with your reason."
                   onClose={() => setReopening(null)} onSave={(reason) => reopening && reopen.mutate({ id: reopening.id, reason })} />
    </>
  );
}

function ReasonModal({ open, title, okText, label, intro, saving, onClose, onSave }: { open: boolean; title: string; okText: string; label: string; intro?: string; saving: boolean; onClose: () => void; onSave: (reason: string) => void }) {
  const [text, setText] = useState("");
  useEffect(() => { if (open) setText(""); }, [open]);
  return (
    <Modal open={open} title={title} onCancel={onClose} okText={okText} okButtonProps={{ loading: saving, disabled: text.trim().length < 3 }} onOk={() => onSave(text.trim())}>
      {intro && <Typography.Paragraph type="secondary">{intro}</Typography.Paragraph>}
      <Input.TextArea rows={3} maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} aria-label={label} placeholder={label} />
    </Modal>
  );
}

// ---------------------------------------------------------------- the bank reconciliation statement
export function StatementDrawer({ target, onClose }: { target: { path: string; title: string } | null; onClose: () => void }) {
  const { bid } = useBiz();
  const { message } = App.useApp();
  const sheet = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const q = useQuery({ queryKey: ["bank-brs", bid, target?.path], enabled: !!target, queryFn: () => bapi<Any>(bid, target?.path ?? "") });
  const st: Any | undefined = q.data ? (q.data.statement ?? q.data) : undefined;
  const name = st ? `BRS ${st.bank_key} ${st.end_date}${st.version ? ` v${st.version}` : ""}` : "BRS";
  const pdf = async () => {
    if (!sheet.current) return;
    setBusy(true);
    try { await saveElementAsPdf(sheet.current, pdfName("Bank reconciliation", `${st?.bank_key} ${st?.end_date}`)); } catch (e) { message.error(`Could not make the PDF: ${e instanceof Error ? e.message : String(e)}`); } finally { setBusy(false); }
  };
  return (
    <Drawer open={!!target} onClose={onClose} size={820} title={target?.title}
            extra={st && <Space size={6}>
              <Button size="small" icon={<DownloadOutlined />} loading={busy} onClick={() => void pdf()}>PDF</Button>
              <Button size="small" icon={<DownloadOutlined />} onClick={() => target && download(bid, `${target.path}?format=csv`, `${name}.csv`).catch((e: Error) => message.error(e.message))}>CSV</Button></Space>}>
      {!st ? <LoadingState /> : (
        <>
          {!st.kept && st.status !== "reconciled" && <Alert type="info" showIcon style={{ marginBottom: 12 }} title="Draft: computed now from the books and the statement" description="The statement is kept as it stands when the reconciliation is finalised." />}
          {st.note && <Alert type="info" showIcon style={{ marginBottom: 12 }} title={st.note} />}
          <div className="pb-sheet-wrap"><div className="pb-sheet pb-brs" ref={sheet}><BrsSheet st={st} /></div></div>
        </>)}
    </Drawer>
  );
}

/** The statement as a printed page (not a data table: a fixed layout with its own totals, like the P&L layout). */
export function BrsSheet({ st }: { st: Any }) {
  const rows = (items: Any[]) => items.map((x) => (
    <tr key={x.key ?? x.id}><td className="pb-nowrap">{x.date ? dmy(x.date) : ""}</td><td>{x.label ? `${x.label}${x.party ? `: ${x.party}` : ""}` : x.description}{x.number || x.reference ? <span className="pb-muted"> {x.number || x.reference}</span> : null}</td><td className="pb-brs__amt">{money(x.amount)}</td><td /></tr>));
  return (
    <>
      <div className="pb-sheet__head">
        <div><div className="pb-sheet__biz">{st.business}</div><div>{st.bank}{st.account_no ? ` · ${st.account_no}` : ""}</div></div>
        <div className="pb-sheet__title">Bank reconciliation statement<small>As on {dmy(st.end_date)} (period from {dmy(st.start_date)})</small>{st.version ? <small>Version {st.version}</small> : null}</div>
      </div>
      <table className="pb-brs__table">
        <tbody>
          <tr className="pb-brs__total"><td colSpan={3}>Balance as per bank statement on {dmy(st.end_date)}</td><td className="pb-brs__amt">{money(st.bank_balance)}</td></tr>
          <tr className="pb-brs__sec"><td colSpan={4}>Add: deposits in transit (in the books, not yet credited by the bank)</td></tr>
          {st.deposits_in_transit.items.length ? rows(st.deposits_in_transit.items) : <tr><td /><td className="pb-muted">None</td><td /><td /></tr>}
          <tr><td colSpan={3} className="pb-brs__sub">Total deposits in transit</td><td className="pb-brs__amt">{money(st.deposits_in_transit.total)}</td></tr>
          <tr className="pb-brs__sec"><td colSpan={4}>Less: unpresented payments (in the books, not yet debited by the bank)</td></tr>
          {st.unpresented_payments.items.length ? rows(st.unpresented_payments.items) : <tr><td /><td className="pb-muted">None</td><td /><td /></tr>}
          <tr><td colSpan={3} className="pb-brs__sub">Total unpresented payments</td><td className="pb-brs__amt">({money(st.unpresented_payments.total)})</td></tr>
          <tr className="pb-brs__total"><td colSpan={3}>Adjusted bank balance</td><td className="pb-brs__amt">{money(st.adjusted_bank_balance)}</td></tr>
          <tr className="pb-brs__total"><td colSpan={3}>Balance as per books on {dmy(st.end_date)}</td><td className="pb-brs__amt">{money(st.book_balance)}</td></tr>
          {st.lines_not_in_books.items.length > 0 && <>
            <tr className="pb-brs__sec"><td colSpan={4}>Statement lines not yet in the books</td></tr>
            {rows(st.lines_not_in_books.items)}
            <tr><td colSpan={3} className="pb-brs__sub">Net of these lines</td><td className="pb-brs__amt">{money(st.lines_not_in_books.total)}</td></tr></>}
          <tr className={`pb-brs__total${Number(st.difference) === 0 ? "" : " pb-brs__diff"}`}><td colSpan={3}>Difference</td><td className="pb-brs__amt">{money(st.difference)}</td></tr>
        </tbody>
      </table>
      <div className="pb-brs__foot">
        {st.prepared_by && <span>Prepared by {st.prepared_by}</span>}
        {st.approved_by && <span>Approved by {st.approved_by}</span>}
        {st.finalised_by && <span>Finalised by {st.finalised_by} on {dmy(String(st.finalised_at).slice(0, 10))}</span>}
      </div>
    </>
  );
}

// ---------------------------------------------------------------- items outstanding at the opening date
function OpeningItems({ bank, onDone }: { bank: BankAcct; onDone: () => void }) {
  const { bid } = useBiz();
  const { user } = useAuth();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const [adding, setAdding] = useState(false);
  const q = useQuery({ queryKey: ["bank-opening-items", bid, bank.id], queryFn: () => bapi<Any>(bid, `/bank-accounts/${bank.id}/opening-items`) });
  const done = () => { void q.refetch(); onDone(); };
  const add = useMutation({ mutationFn: (v: Any) => bapi(bid, `/bank-accounts/${bank.id}/opening-items`, { method: "POST", body: { ...v, item_date: v.item_date.format("YYYY-MM-DD"), amount: String(v.amount) } }),
                            onSuccess: () => { message.success("Added"); setAdding(false); form.resetFields(); done(); }, onError: (e: Error) => message.error(e.message) });
  const del = useMutation({ mutationFn: (id: string) => bapi(bid, `/opening-items/${id}`, { method: "DELETE" }), onSuccess: done, onError: (e: Error) => message.error(e.message) });
  const d = q.data;
  const can = atLeast(user, "manager") && d?.editable && !bank.archived;
  const cheques = -(d?.items ?? []).filter((x: Any) => Number(x.amount) < 0).reduce((t: number, x: Any) => t + Number(x.amount), 0);
  const deposits = (d?.items ?? []).filter((x: Any) => Number(x.amount) > 0).reduce((t: number, x: Any) => t + Number(x.amount), 0);
  return (
    <SectionCard flush title="Outstanding at the opening date" style={{ marginTop: 12 }}
                 extra={can && <Button size="small" icon={<PlusOutlined />} onClick={() => setAdding(true)}>Add item</Button>}>
      <Typography.Paragraph type="secondary" className="pb-recon__intro">
        Cheques issued and deposits made before {dmy(bank.opening_date)} that the bank had not cleared then. The opening balance already holds them, so they never post;
        the first reconciliation opens at what the bank held, ₹ {money(d?.bank_opening ?? bank.opening_balance ?? 0)}
        {cheques || deposits ? ` (the opening ₹ ${money(d?.book_opening ?? 0)}${cheques ? `, plus ₹ ${money(cheques)} of cheques not yet presented` : ""}${deposits ? `, less ₹ ${money(deposits)} of deposits not yet credited` : ""})` : ""},
        and each is matched to the statement line that clears it. {d && !d.editable ? "A reconciliation uses them now, so they cannot change." : ""}
      </Typography.Paragraph>
      <DataTable size="small" rowKey="id" dataSource={d?.items ?? []} pagination={false} loading={q.isLoading} scroll={{ x: 640 }}
                 locale={{ emptyText: <EmptyState compact title="None: every cheque and deposit before the opening date had cleared" /> }}
                 columns={[
                   { title: "Date", dataIndex: "date", render: dmy, width: 104, className: "pb-nowrap" },
                   { title: "Kind", dataIndex: "kind", width: 120, grid: { value: (x: Any) => (x.kind === "cheque" ? "Cheque issued" : "Deposit made") }, render: (v) => (v === "cheque" ? "Cheque issued" : "Deposit made") },
                   { title: "Details", key: "d", grid: { value: (x: Any) => `${x.description} ${x.reference}` }, render: (_, x: Any) => <>{x.description || "-"}{x.reference && <div className="pb-muted">Ref# {x.reference}</div>}</> },
                   { title: "Amount", dataIndex: "amount", align: "right", width: 120, render: (v) => money(String(Math.abs(Number(v)))) },
                   { title: "", key: "a", width: 60, render: (_, x: Any) => can && <Popconfirm title="Remove this item?" onConfirm={() => del.mutate(x.id)}><Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label="Remove" /></Popconfirm> },
                 ]} />
      <Modal open={adding} title="Outstanding at the opening date" onCancel={() => setAdding(false)} okText="Add" okButtonProps={{ loading: add.isPending }} onOk={() => form.submit()} destroyOnHidden>
        <Form form={form} layout="vertical" onFinish={(v) => add.mutate(v)} initialValues={{ kind: "cheque" }}>
          <FormJson form={form} kind="reconcile-item" />
          <Form.Item name="kind" label="What"><Radio.Group options={[{ value: "cheque", label: "Cheque issued, not yet presented" }, { value: "deposit", label: "Deposit made, not yet credited" }]} /></Form.Item>
          <Form.Item name="item_date" label="Date" rules={[{ required: true }]} extra={`Before ${dmy(bank.opening_date)}`}>
            <DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} disabledDate={(x) => !!bank.opening_date && !x.isBefore(dayjs(bank.opening_date), "day")} />
          </Form.Item>
          <Form.Item name="amount" label="Amount (₹)" rules={[{ required: true }]}><InputNumber min={0.01} precision={2} style={{ width: "100%" }} /></Form.Item>
          <Form.Item name="reference" label="Cheque number / reference"><Input maxLength={120} /></Form.Item>
          <Form.Item name="description" label="Details"><Input maxLength={300} placeholder="To whom, or from whom" /></Form.Item>
        </Form>
      </Modal>
    </SectionCard>
  );
}

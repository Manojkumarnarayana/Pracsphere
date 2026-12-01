/** Banking 2.0 part 01: the statement check (does the imported statement hold together), the opening balance proposed from
 * the statement, exclusion with a reason, and the statement import history. Every figure comes from the server. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { Alert, App, Button, DatePicker, Drawer, Form, Input, InputNumber, Modal, Select, Space, Typography } from "antd";
import dayjs from "dayjs";
import { useEffect, useState } from "react";

import { atLeast, useAuth } from "../auth";
import { undoEffect, type BankAcct } from "../lib/bank";
import { bapi, qs, useBiz } from "../lib/biz";
import { dmy, money } from "../lib/format";
import { DataTable, EmptyState, StatusTag } from "./ui";
import { FormJson } from "../components/ui";

type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export interface Reason { key: string; label: string }

export interface Integrity {
  lines: number; from: string | null; to: string | null; implied_opening: string | null; closing: string | null;
  deposits: string; withdrawals: string; balanced: boolean; ok: boolean; opening_set: boolean; rows_without_balance: number;
  breaks: Any[]; gaps: Any[]; possible_duplicates: { date: string; amount: string; description: string; line_ids: string[] }[];
  before_opening: string[];
}

export function useIntegrity(bankId: string, enabled = true) {
  const { bid } = useBiz();
  return useQuery({ queryKey: ["bank-integrity", bid, bankId], enabled: enabled && !!bankId,
                    queryFn: () => bapi<Integrity>(bid, `/bank-accounts/${bankId}/integrity`) });
}

/** "Show" filters the statement table to these line ids; "Exclude" asks for a reason first. */
export function StatementCheck({ bank, onShow, onExclude }: {
  bank: BankAcct; onShow: (ids: string[], label: string) => void; onExclude: (ids: string[], reason: string) => void;
}) {
  const q = useIntegrity(bank.id);
  const ig = q.data;
  if (!ig || ig.lines === 0) return null;
  const period = `${dmy(ig.from)} to ${dmy(ig.to)}`;
  const sum = `Opening ₹ ${money(ig.implied_opening)} + deposits ₹ ${money(ig.deposits)} - withdrawals ₹ ${money(ig.withdrawals)} = closing ₹ ${money(ig.closing)}`;
  const issues: { key: string; text: string; ids?: string[]; action?: React.ReactNode }[] = [];
  const breakIds = [...ig.breaks, ...ig.gaps].map((b) => b.line_id).filter(Boolean);
  if (ig.gaps.length) {
    issues.push({ key: "gaps", ids: ig.gaps.map((b) => b.line_id),
                  text: `${ig.gaps.length} place${ig.gaps.length > 1 ? "s" : ""} where the next statement does not start from the last one's balance (a statement period may be missing): first after ${dmy(ig.gaps[0].after_date)}, off by ₹ ${money(ig.gaps[0].difference)}.` });
  }
  if (ig.breaks.length) {
    issues.push({ key: "breaks", ids: ig.breaks.map((b) => b.line_id),
                  text: `${ig.breaks.length} line${ig.breaks.length > 1 ? "s" : ""} where the running balance does not follow from the line before (first on ${dmy(ig.breaks[0].date)}: expected ₹ ${money(ig.breaks[0].expected)}, statement shows ₹ ${money(ig.breaks[0].printed)}).` });
  }
  if (ig.possible_duplicates.length) {
    const ids = ig.possible_duplicates.flatMap((d) => d.line_ids);
    issues.push({ key: "dups", ids, text: `${ig.possible_duplicates.length} transaction${ig.possible_duplicates.length > 1 ? "s appear" : " appears"} in two imports (same date, amount and reference). Keep one and exclude the other as a duplicate.` });
  }
  if (ig.before_opening.length) {
    issues.push({ key: "before", ids: ig.before_opening,
                  text: `${ig.before_opening.length} line${ig.before_opening.length > 1 ? "s are" : " is"} dated before the opening balance date (${dmy(bank.opening_date)}); the opening balance already includes them.`,
                  action: <Button size="small" onClick={() => onExclude(ig.before_opening, "before_books")}>Exclude as before the books</Button> });
  }
  if (ig.ok) {
    return <Alert type="success" showIcon className="pb-check" title={`Statement checks out (${ig.lines} lines, ${period})`} description={sum} />;
  }
  return (
    <Alert type="warning" showIcon className="pb-check" title={`Check the statement (${ig.lines} lines, ${period})`}
           description={<>
             <div className="pb-muted">{sum}{ig.balanced ? "" : " does not hold over the whole statement."}</div>
             <ul className="pb-check__list">
               {issues.map((i) => (
                 <li key={i.key}><span>{i.text}</span>{" "}
                   <Space size={4}>{i.ids && i.ids.length > 0 && <Button size="small" type="link" onClick={() => onShow(i.ids ?? [], i.key)}>Show</Button>}{i.action}</Space>
                 </li>))}
             </ul>
             {breakIds.length > 0 && <div className="pb-muted">Nothing has been dropped: every line stays in the statement until you exclude it with a reason.</div>}
           </>} />
  );
}

/** Proposes the opening balance from the statement (the balance at the start of the chosen date) for a manager to confirm. */
export function OpeningSetup({ bank, onDone }: { bank: BankAcct; onDone: () => void }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const { bid } = useBiz();
  const sug = useQuery({ queryKey: ["bank-opening", bid, bank.id], enabled: !bank.opening_date,
                         queryFn: () => bapi<Any>(bid, `/bank-accounts/${bank.id}/opening-suggestion`) });
  if (bank.opening_date || bank.archived || !sug.data?.balance) return null;
  const s = sug.data;
  const manager = atLeast(user, "manager");
  return (
    <>
      <Alert type="info" showIcon className="pb-check" title="Set the opening balance before processing the statement"
             description={<>This account has no opening balance, so the books start at ₹ 0 and will not agree with the bank.
               The statement gives <strong>₹ {money(s.balance)}</strong> at the start of {dmy(s.date)} ({s.source}).
               {!manager && " Ask a manager to set it."}</>}
             action={manager && <Button size="small" type="primary" onClick={() => setOpen(true)}>Set opening balance</Button>} />
      <OpeningModal bank={bank} open={open} first={s} onClose={() => setOpen(false)} onDone={onDone} />
    </>
  );
}

function OpeningModal({ bank, open, first, onClose, onDone }: { bank: BankAcct; open: boolean; first: Any; onClose: () => void; onDone: () => void }) {
  const { bid } = useBiz();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const [on, setOn] = useState<string>(first?.date);
  useEffect(() => { if (open) { setOn(first?.date); form.setFieldsValue({ opening_date: dayjs(first?.date), opening_balance: Number(first?.balance) }); } }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  const sug = useQuery({ queryKey: ["bank-opening", bid, bank.id, on], enabled: open && !!on,
                         queryFn: () => bapi<Any>(bid, `/bank-accounts/${bank.id}/opening-suggestion${qs({ date: on })}`) });
  useEffect(() => { if (sug.data?.balance) form.setFieldsValue({ opening_balance: Number(sug.data.balance) }); }, [sug.data?.balance]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = useMutation({
    mutationFn: (v: Any) => bapi(bid, `/bank-accounts/${bank.id}/opening`, { method: "PUT", body: { opening_date: v.opening_date.format("YYYY-MM-DD"), opening_balance: String(v.opening_balance) } }),
    onSuccess: () => { message.success("Opening balance set"); onDone(); onClose(); }, onError: (e: Error) => message.error(e.message),
  });
  const s = sug.data;
  return (
    <Modal open={open} title={`Opening balance of ${bank.name}`} onCancel={onClose} okText="Set opening balance" okButtonProps={{ loading: save.isPending }} onOk={() => form.submit()}>
      <Typography.Paragraph type="secondary">The opening balance is what the bank held at the start of the opening date. It posts against Opening Balance Offset in the ledger; it cannot change once the account has a reconciliation.</Typography.Paragraph>
      <Form form={form} layout="vertical" onFinish={(v) => save.mutate(v)}>
        <FormJson form={form} kind="bank-statement-check" />
        <Form.Item name="opening_date" label="Opening date" rules={[{ required: true }]}>
          <DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} onChange={(d) => d && setOn(d.format("YYYY-MM-DD"))} />
        </Form.Item>
        <Form.Item name="opening_balance" label="Opening balance (₹)" rules={[{ required: true }]}
                   extra={s?.balance ? `Statement: ₹ ${money(s.balance)}, ${s.source}.` : s?.source}>
          <InputNumber style={{ width: "100%" }} precision={2} />
        </Form.Item>
      </Form>
      {s && s.lines_before > 0 && <Alert type="warning" showIcon title={`${s.lines_before} statement line${s.lines_before > 1 ? "s are" : " is"} dated before this date`} description="After saving you can exclude them as before the books." />}
      {s && s.book_before?.length > 0 && <Alert style={{ marginTop: 8 }} type="warning" showIcon title={`${s.book_before.length} transaction${s.book_before.length > 1 ? "s" : ""} in PracBills ${s.book_before.length > 1 ? "are" : "is"} dated before this date`} description="They will count on top of the opening balance; check the opening date." />}
    </Modal>
  );
}

/** Asks why the lines are left out of the books; a reason is required, a note is required for "Other". */
export function ExcludeModal({ ids, reason, reasons, onClose, onSave, saving }: {
  ids: string[] | null; reason?: string; reasons: Reason[]; onClose: () => void; saving: boolean;
  onSave: (body: { reason: string; note: string }) => void;
}) {
  const [form] = Form.useForm();
  const picked = Form.useWatch("reason", form);
  useEffect(() => { if (ids) form.setFieldsValue({ reason: reason, note: "" }); }, [ids]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Modal open={!!ids} title={ids && ids.length > 1 ? `Exclude ${ids.length} statement lines` : "Exclude statement line"} onCancel={onClose}
           okText="Exclude" okButtonProps={{ loading: saving }} onOk={() => form.submit()} destroyOnHidden>
      <Typography.Paragraph type="secondary">An excluded line stays in the statement but is left out of the books and of matching. The reason is kept in the audit log; you can restore the line later.</Typography.Paragraph>
      <Form form={form} layout="vertical" onFinish={(v) => onSave({ reason: v.reason, note: v.note ?? "" })}>
        <Form.Item name="reason" label="Why is it left out?" rules={[{ required: true, message: "Choose a reason" }]}>
          <Select options={reasons.map((r) => ({ value: r.key, label: r.label }))} />
        </Form.Item>
        <Form.Item name="note" label="Note" rules={[{ required: picked === "other", message: "Say why" }]}>
          <Input.TextArea rows={2} maxLength={1000} />
        </Form.Item>
      </Form>
    </Modal>
  );
}

/** Review later: what is missing to process this line (a bill, the client's answer). */
export function InvestigateModal({ open, onClose, onSave, saving }: { open: boolean; onClose: () => void; saving: boolean; onSave: (note: string) => void }) {
  const [note, setNote] = useState("");
  useEffect(() => { if (open) setNote(""); }, [open]);
  return (
    <Modal open={open} title="Mark for investigation" onCancel={onClose} okText="Mark" okButtonProps={{ loading: saving }} onOk={() => onSave(note)}>
      <Typography.Paragraph type="secondary">The line stays to process and shows under Investigate until the mark is cleared or the line is processed.</Typography.Paragraph>
      <Input.TextArea rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What is missing, or whom to ask" aria-label="What is missing" />
    </Modal>
  );
}

/** Undo (unmatch or uncategorize) a processed line: says what happens to its records and asks why, since every undo is
 * audited with its reason (I8, BK2-08). */
export function UndoModal({ line, onClose, onSave, saving }: { line: { status: string; links?: { origin: string }[] } | null; onClose: () => void; saving: boolean; onSave: (reason: string) => void }) {
  const [reason, setReason] = useState("");
  useEffect(() => { if (line) setReason(""); }, [line]);
  const matched = line?.status === "matched";
  const what = line ? undoEffect(line) : "";
  return (
    <Modal open={!!line} title={matched ? "Unmatch this line" : "Uncategorize this line"} onCancel={onClose} okText={matched ? "Unmatch" : "Uncategorize"}
           okButtonProps={{ loading: saving, disabled: !reason.trim() }} onOk={() => onSave(reason.trim())}>
      <Typography.Paragraph type="secondary">{what}</Typography.Paragraph>
      <Input.TextArea rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why (kept in the audit log)" aria-label="Why this line is undone" />
    </Modal>
  );
}

/** One file's own check: its running balance follows from row to row, or where it breaks. Files imported before
 * Banking 2.0 were not checked. */
export function FileCheck({ check }: { check?: Any }) {
  if (!check?.rows) return <StatusTag tone="slate" outline>Not checked</StatusTag>;
  if (check.balanced) return <StatusTag tone="green">Balances</StatusTag>;
  if (!check.breaks) return <StatusTag tone="slate" outline>No balances printed</StatusTag>;
  return <StatusTag tone="orange">{check.breaks} break{check.breaks === 1 ? "" : "s"}</StatusTag>;
}

/** Each statement file imported: its period, opening and closing balances, what was added or skipped, and its own check. */
export function ImportHistory({ bank, open, onClose }: { bank: BankAcct; open: boolean; onClose: () => void }) {
  const { bid } = useBiz();
  const q = useQuery({ queryKey: ["bank-imports", bid, bank.id], enabled: open, queryFn: () => bapi<Any[]>(bid, `/bank-accounts/${bank.id}/imports`) });
  return (
    <Drawer open={open} onClose={onClose} size={760} title={`Statements imported into ${bank.name}`}>
      <DataTable size="small" rowKey="id" loading={q.isLoading} dataSource={q.data ?? []} pagination={false} scroll={{ x: 700 }}
             locale={{ emptyText: <EmptyState compact title="No statement imported yet" /> }}
             expandable={{ rowExpandable: (r) => (r.errors?.length ?? 0) > 0, expandedRowRender: (r) => <ul className="pb-check__list">{r.errors.map((e: string) => <li key={e}>{e}</li>)}</ul> }}
             columns={[
               { title: "File", dataIndex: "file_name", render: (v, r) => <><div>{v || "-"}</div><div className="pb-muted">{dmy(r.created_at?.slice(0, 10))} · {r.created_by}</div></> },
               { title: "Period", key: "p", width: 190, className: "pb-nowrap", render: (_, r) => r.period_from ? `${dmy(r.period_from)} to ${dmy(r.period_to)}` : "-" },
               { title: "Opening", dataIndex: "opening_balance", width: 110, align: "right", render: (v) => (v ? money(v) : "-") },
               { title: "Closing", dataIndex: "closing_balance", width: 110, align: "right", render: (v) => (v ? money(v) : "-") },
               { title: "Lines", key: "n", width: 120, grid: { value: (r) => r.added }, render: (_, r) => <>{r.added} added{r.duplicates ? <div className="pb-muted">{r.duplicates} already there</div> : null}</> },
               { title: "Check", key: "c", width: 150, render: (_, r) => <FileCheck check={r.check} /> },
             ]} />
    </Drawer>
  );
}

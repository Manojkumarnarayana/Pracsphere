/** The review drawer of a statement line (Banking 2.0, BK2-04): one screen, decision first. The line and what is suggested
 * for it, then the choices that fit it: match entries already in the books, create a new entry (a customer / vendor payment
 * set against the party's bills with an explicit allocation), transfer to an own account or split the line, or leave it for
 * later. The accounting preview (Dr / Cr from the server's own posting code) opens on demand and stays as the person left it.
 * After a manual create, a prefilled rule is offered; saving it is a separate step the person confirms. */
import { DeleteOutlined, MoreOutlined, PlusOutlined, StopOutlined } from "@ant-design/icons";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Alert, App, Button, Checkbox, Col, Collapse, Drawer, Dropdown, Form, Input, InputNumber, Modal, Row, Segmented, Select, Space, Typography,
} from "antd";
import { useEffect, useMemo, useState } from "react";

import { DataTable, EmptyState, StatusTag } from "./ui";
import { PartySelect } from "./bills";
import MatchCandidates from "./MatchCandidates";
import { identText, NarrationChips, suggestionLabel, suggestionTag, type Line } from "./BankLine";
import {
  allocationSummary, allocationsBody, emiParts, oldestFirst, splitLeft, type BankAcct, type MatchCandidate, type OpenBill, type TxnType,
} from "../lib/bank";
import { bapi, useBiz } from "../lib/biz";
import { dmy, money } from "../lib/format";
import { AccountSelect, useAccounts } from "../pages/Accountant";
import { useProducts } from "../pages/Products";

type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
type Choice = "match" | "create" | "move" | "later";
type Cat = { id: string; name: string };
export interface RuleProposal { available: boolean; reason: string; matches?: number; rule?: Any }
interface ProcessResp { remembered?: Any; rule_proposal?: RuleProposal | null; created?: { key: string; amount: string }[] }

const PREVIEW_PREF = "pracbills.review.preview";
const readPref = () => { try { return window.localStorage.getItem(PREVIEW_PREF) === "open"; } catch { return false; } };
const writePref = (on: boolean) => { try { window.localStorage.setItem(PREVIEW_PREF, on ? "open" : "closed"); } catch { /* private window */ } };
const MONEY_TYPES = ["bank", "cash", "credit_card"];

function useDebounced<T>(v: T, ms: number): T {
  const [d, setD] = useState(v);
  useEffect(() => { const t = window.setTimeout(() => setD(v), ms); return () => window.clearTimeout(t); }, [v, ms]);
  return d;
}

function useCats(kind: "expense" | "income", enabled = true) {
  const { bid } = useBiz();
  return useQuery({ queryKey: ["cats", bid, kind], enabled: !!bid && enabled, queryFn: () => bapi<Cat[]>(bid, kind === "expense" ? "/expense-categories" : "/income-categories") });
}

// ---------------------------------------------------------------- allocation grid
/** A customer / vendor payment's bills with an amount each: allocated, unallocated (kept on account as an advance) and
 * whether it balances. Nothing is allocated until the person types it or presses Allocate oldest first. */
export function AllocationGrid({ partyId, direction, amount, value, onChange }: {
  partyId?: string; direction: "inward" | "outward"; amount: number; value: Record<string, number>; onChange: (v: Record<string, number>) => void;
}) {
  const { bid } = useBiz();
  const bills = useQuery({ queryKey: ["open-bills", bid, partyId, direction], enabled: !!partyId,
                           queryFn: () => bapi<OpenBill[]>(bid, `/payments/open-bills?party_id=${partyId}&direction=${direction}`) });
  const list = bills.data ?? [];
  const s = allocationSummary(amount, value, list);
  if (!partyId) return null;
  return (
    <div className="pb-alloc">
      <div className="pb-alloc__bar">
        <Typography.Text strong>{direction === "inward" ? "Bills this receipt settles" : "Bills this payment settles"}</Typography.Text>
        <Space size={4}>
          <Button size="small" disabled={!list.length} onClick={() => onChange(oldestFirst(list, amount))}>Allocate oldest first</Button>
          <Button size="small" disabled={!Object.keys(value).length} onClick={() => onChange({})}>Clear</Button>
        </Space>
      </div>
      {/* bills being allocated: S.No only, in the bills' own order (DESIGN.md section 6 exceptions, as journal lines being entered) */}
      <DataTable size="small" rowKey="id" loading={bills.isLoading} dataSource={list} pagination={false} sortable={false} filterable={false} scroll={{ x: 520 }}
                 locale={{ emptyText: <EmptyState compact title="No open bills" description="The whole amount stays on account as an advance." /> }}
                 columns={[
                   { title: "Bill", key: "n", render: (_, b: OpenBill) => <>{b.number || b.doc_label}<div className="pb-muted">{b.doc_date ? dmy(b.doc_date) : b.doc_label}</div></> },
                   { title: "Due", dataIndex: "balance_due", align: "right", width: 110, render: (v) => money(v) },
                   { title: "Allocate", key: "a", width: 150, align: "right", render: (_, b: OpenBill) => (
                     <InputNumber size="small" min={0} max={Number(b.balance_due)} precision={2} style={{ width: 130 }} aria-label={`Allocate to ${b.number || b.doc_label}`}
                                  value={value[b.id] ?? null} status={(value[b.id] ?? 0) > Number(b.balance_due) ? "error" : undefined}
                                  onChange={(v) => { const next = { ...value }; if (v) next[b.id] = Number(v); else delete next[b.id]; onChange(next); }} />) },
                 ]} />
      <div className="pb-alloc__sum">
        <span>Allocated <strong>₹ {money(s.allocated)}</strong></span>
        <span>Unallocated <strong>₹ {money(s.unallocated)}</strong></span>
        {s.over ? <StatusTag tone="red">{s.overBill ? `More than ${s.overBill}'s balance` : "More than the amount"}</StatusTag>
          : s.balanced ? <StatusTag tone="green">Allocation balances</StatusTag>
          : <StatusTag tone="blue" outline>₹ {money(s.unallocated)} stays on account (advance)</StatusTag>}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- accounting preview
function AccountingPreview({ lineId, lineText, body, hint }: { lineId: string; lineText: string; body: Any | null; hint: string }) {
  const { bid } = useBiz();
  const [open, setOpen] = useState(readPref);
  const key = useDebounced(body ? JSON.stringify(body) : "", 400);
  const q = useQuery({ queryKey: ["bank-preview", bid, lineId, key], enabled: open && !!key, retry: false, staleTime: 30_000,
                       queryFn: () => bapi<Any>(bid, `/statement-lines/${lineId}/preview`, { method: "POST", body: JSON.parse(key) }) });
  const content = !body ? <div className="pb-muted">{hint}</div>
    : q.isError ? <Alert type="warning" showIcon title="The preview could not be made" description={(q.error as Error).message} />
    : q.data && !q.data.ok ? <Alert type="warning" showIcon title="Saving this would be refused" description={q.data.error?.message} />
    : (
      <>
        {/* postings in the ledger's order (debits of each entry first): S.No only (DESIGN.md section 6 exceptions) */}
        <DataTable size="small" rowKey="n" loading={q.isFetching} dataSource={q.data?.postings ?? []} pagination={false}
                   sortable={false} filterable={false} scroll={{ x: 480 }}
                   columns={[
                     { title: "Account", key: "a", render: (_, r: Any) => <>{r.account}<div className="pb-muted">{r.label}{r.description && r.description !== lineText ? ` · ${r.description}` : ""}</div></> },
                     { title: "Debit", dataIndex: "debit", align: "right", width: 110, render: (v) => (v ? money(v) : "") },
                     { title: "Credit", dataIndex: "credit", align: "right", width: 110, render: (v) => (v ? money(v) : "") },
                   ]} />
        {q.data && <div className="pb-alloc__sum">
          <span>Total <strong>₹ {money(q.data.totals.debit)}</strong> Dr = <strong>₹ {money(q.data.totals.credit)}</strong> Cr</span>
          {q.data.touches_pl ? <StatusTag tone="blue" outline>Affects profit and loss</StatusTag> : <StatusTag tone="slate" outline>No income or expense</StatusTag>}
        </div>}
      </>
    );
  return (
    <Collapse size="small" className="pb-review__preview" activeKey={open ? ["p"] : []}
              onChange={(k) => { const on = (Array.isArray(k) ? k : [k]).includes("p"); setOpen(on); writePref(on); }}
              items={[{ key: "p", label: "Accounting preview", children: content }]} />
  );
}

// ---------------------------------------------------------------- a deposit that is a sale: the item and the customer
/** A sale received straight into the bank (card / POS settlement, UPI collection) becomes a paid GST sale invoice: the item
 * sold (its HSN and GST rate, the amount taken as GST inclusive) and the customer (empty: a walk-in B2C sale). */
export function SaleInvoiceFields({ name, span = 24 }: { name: (k: string) => (string | number)[] | string; span?: number }) {
  const products = useProducts(true);
  return <>
    <Col span={span}><Form.Item name={name("product_id")} label="Item sold" rules={[{ required: true, message: "Choose the item sold" }]}
                                extra="One line of this item; the amount is taken as GST inclusive at the item's rate.">
      <Select showSearch optionFilterProp="label" loading={products.isLoading} placeholder="e.g. Garments"
              options={(products.data ?? []).map((p) => ({ value: p.id, label: `${p.name}${p.hsn ? ` · HSN ${p.hsn}` : ""} · ${Number(p.tax_rate)}% GST` }))} /></Form.Item></Col>
    <Col span={span}><Form.Item name={name("party_id")} label="Customer" extra="Leave empty for a walk-in (B2C) sale.">
      <PartySelect kind="customer" onChange={() => undefined} style={{ width: "100%" }} placeholder="Walk-in customer (card / UPI sales)" /></Form.Item></Col>
  </>;
}

// ---------------------------------------------------------------- fields of one new entry (also the bank rule editor's)
export function EntryFields({ type, types, bankId, prefix = [], charges, compact }: {
  type?: string; types: TxnType[]; bankId: string; prefix?: (string | number)[]; charges?: boolean; compact?: boolean;
}) {
  const { meta } = useBiz();
  const t = types.find((x) => x.key === type);
  const exp = useCats("expense", t?.creates === "expense");
  const inc = useCats("income", t?.creates === "income");
  if (!t) return null;
  const n = (k: string) => [...prefix, k];
  const span = compact ? 12 : 24;
  return (
    <Row gutter={12}>
      {t.creates === "invoice" && <SaleInvoiceFields name={n} span={span} />}
      {t.creates === "payment" && <Col span={span}><Form.Item name={n("party_id")} label={t.key === "customer_payment" ? "Customer" : "Vendor"} rules={[{ required: true }]}>
        <PartySelect kind={t.key === "customer_payment" ? "customer" : "vendor"} onChange={() => undefined} style={{ width: "100%" }} /></Form.Item></Col>}
      {(t.creates === "expense" || t.creates === "income") && <>
        <Col span={compact ? 12 : 12}><Form.Item name={n("category_id")} label="Category"><Select allowClear showSearch optionFilterProp="label"
          options={((t.creates === "expense" ? exp.data : inc.data) ?? []).map((c) => ({ value: c.id, label: c.name }))} /></Form.Item></Col>
        <Col span={12}><Form.Item name={n("payee")} label={t.creates === "expense" ? "Paid to" : "Received from"}><Input maxLength={200} /></Form.Item></Col></>}
      {t.creates === "expense" && !compact && <>
        <Col span={12}><Form.Item name={n("tax_rate")} label="GST % in the amount"
                                  extra={charges ? "Bank charges carry 18% GST; input credit needs the bank's GST invoice." : undefined}>
          <Select options={(meta?.gst_rates ?? ["0"]).map((r) => ({ value: r, label: `${r}%` }))} /></Form.Item></Col>
        <Col span={12}><Form.Item name={n("gstin")} label="Supplier's GSTIN" extra="Input credit only with the supplier's GSTIN."
                                  normalize={(v: string) => (v || "").toUpperCase()}><Input maxLength={15} /></Form.Item></Col></>}
      {t.transfer && <Col span={span}><Form.Item name={n("account_id")} label={t.dir === "withdrawal" ? "To account" : "From account"} rules={[{ required: true }]}>
        <AccountSelect filter={(a) => (t.key === "card_payment" ? a.account_type === "credit_card" : MONEY_TYPES.includes(a.account_type)) && a.system_key !== `bank:${bankId}`} /></Form.Item></Col>}
      {t.creates === "bank_entry" && !t.transfer && <Col span={span}><Form.Item name={n("account_id")} label="Account"
                                  extra={compact ? undefined : t.default_account ? `Leave empty for ${t.default_account}.` : "Leave empty to park it in Suspense and reclassify later."}>
        <AccountSelect filter={(a) => a.system_key !== `bank:${bankId}`} /></Form.Item></Col>}
    </Row>
  );
}

// ---------------------------------------------------------------- choose entries by hand
function ManualMatch({ items, amount, saving, onMatch }: { items: MatchCandidate[]; amount: number; saving: boolean; onMatch: (body: Any) => void }) {
  const singles = useMemo(() => {
    const seen = new Set<string>();
    return items.filter((c) => c.type !== "group" && !seen.has(c.key) && seen.add(c.key));
  }, [items]);
  const [pick, setPick] = useState<Record<string, number>>({});
  const left = splitLeft(amount, Object.values(pick).map((v) => ({ amount: v })));
  if (!singles.length) return null;
  const openOf = (c: MatchCandidate) => Math.abs(Number(c.open_amount ?? c.amount));
  return (
    <Collapse size="small" className="pb-review__preview" items={[{ key: "m", label: "Choose entries yourself (part of an entry, or several)", children: (
      <>
        {/* entries being picked: S.No only, best match first (DESIGN.md section 6 exceptions) */}
        <DataTable size="small" rowKey="key" dataSource={singles} pagination={false} sortable={false} filterable={false} scroll={{ x: 480 }}
                   columns={[
                     { title: "Entry", key: "e", render: (_, c: MatchCandidate) => <>{c.label}{c.party ? `: ${c.party}` : ""} {c.number}<div className="pb-muted">{c.date ? dmy(c.date) : ""} · open ₹ {money(openOf(c))}</div></> },
                     { title: "Link", key: "a", width: 150, align: "right", render: (_, c: MatchCandidate) => (
                       <InputNumber size="small" min={0} max={openOf(c)} precision={2} style={{ width: 130 }} aria-label={`Link of ${c.number || c.label}`}
                                    value={pick[c.key] ?? null} onChange={(v) => setPick((p) => { const n = { ...p }; if (v) n[c.key] = Number(v); else delete n[c.key]; return n; })} />) },
                   ]} />
        <div className="pb-alloc__sum">
          <span>Chosen <strong>₹ {money(Math.abs(amount) - left)}</strong> of ₹ {money(Math.abs(amount))}</span>
          {left === 0 ? <StatusTag tone="green">Adds up to the line</StatusTag> : <StatusTag tone="orange" outline>₹ {money(Math.abs(left))} {left > 0 ? "left" : "too much"}</StatusTag>}
          <Button size="small" type="primary" disabled={left !== 0 || !Object.keys(pick).length} loading={saving}
                  onClick={() => onMatch({ links: Object.entries(pick).map(([key, v]) => ({ key, amount: v.toFixed(2) })) })}>Match chosen</Button>
        </div>
      </>) }]} />
  );
}

// ---------------------------------------------------------------- the drawer
export default function ReviewDrawer({ bank, line, types, open, onClose, onExclude, onDone }: {
  bank: BankAcct; line: Line | null; types: TxnType[]; open: boolean; onClose: () => void; onExclude: (ids: string[]) => void; onDone: () => void;
}) {
  const { bid } = useBiz();
  const { message } = App.useApp();
  const accounts = useAccounts();
  const [createForm] = Form.useForm();
  const [moveForm] = Form.useForm();
  const [choice, setChoice] = useState<Choice>("create");
  const [move, setMove] = useState<"transfer" | "split">("transfer");
  const [alloc, setAlloc] = useState<Record<string, number>>({});
  const [remember, setRemember] = useState(true);
  const [note, setNote] = useState("");
  const [offer, setOffer] = useState<RuleProposal | null>(null);
  const amount = line ? Math.abs(Number(line.amount)) : 0;
  const dir = line && Number(line.amount) > 0 ? "deposit" : "withdrawal";
  const choices = types.filter((t) => t.dir === dir);
  const cand = useQuery({ queryKey: ["bank-cand", bid, line?.id], enabled: !!line && open,
                          queryFn: () => bapi<MatchCandidate[]>(bid, `/statement-lines/${line?.id}/candidates?days=15`) });
  const ident = line?.parsed?.identifier ?? null;
  // what to post (a type or a split template) or, from a matching rule, an entry to link
  const sug = (line?.suggestion?.type || line?.suggestion?.kind === "match") && !line?.suggestion?.error ? line?.suggestion ?? null : null;
  const charges = line?.parsed?.channel === "charges";

  const fill = (s: Any | null) => {
    createForm.resetFields();
    moveForm.resetFields();
    setAlloc({});
    const st = s?.type ? types.find((t) => t.key === s.type) : undefined;
    // the bank's own charges: an expense with 18% GST inside (input credit only with the bank's GSTIN from its invoice)
    const bankCharge = charges && dir === "withdrawal";
    createForm.setFieldsValue({ type: st && !st.transfer ? s?.type : bankCharge ? "expense" : (line?.parsed?.type_suggestion || undefined),
                                category_id: s?.category_id, party_id: s?.party_id, product_id: s?.product_id,
                                payee: s?.payee ?? (bankCharge ? bank.bank_name || bank.name : undefined), account_id: st && !st.transfer ? s?.account_id : undefined, tax_rate: s?.tax_rate ?? (charges ? "18" : "0"), gstin: s?.gstin ?? "", note: line?.description ?? "" });
    moveForm.setFieldsValue({ account_id: st?.transfer ? s?.account_id : undefined, parts: s?.type === "split"
      ? (s.split as Any[]).map((p) => ({ kind: "create", type: p.type, amount: Number(p.amount), account_id: p.account_id, category_id: p.category_id,
                                         party_id: p.party_id, product_id: p.product_id, payee: p.payee, note: p.note }))
      : [{ kind: "create" }, { kind: "create" }] });
  };
  /** "Use it": a matching rule's entry is linked straight away; a split template opens the split; else the create form. */
  const applySuggestion = (s: Any) => {
    if (s.kind === "match") {
      if (s.links?.length) match.mutate({ links: s.links });
      else setChoice("match");
      return;
    }
    fill(s);
    if (s.type === "split") { setChoice("move"); setMove("split"); return; }
    setChoice(types.find((t) => t.key === s.type)?.transfer ? "move" : "create");
    setMove("transfer");
  };
  useEffect(() => {
    if (!open || !line) {  // closed: forget the half-filled forms, so nothing hidden keeps asking the server
      createForm.resetFields();
      moveForm.resetFields();
      setAlloc({});
      return;
    }
    fill(sug);
    const st = sug ? types.find((t) => t.key === sug.type) : undefined;
    setChoice(line.flag === "investigate" && !sug ? "later" : (line.candidates ?? 0) > 0 || sug?.kind === "match" ? "match" : st?.transfer || sug?.type === "split" ? "move" : "create");
    setMove(sug?.type === "split" ? "split" : "transfer");
    setRemember(true);
    setNote(line.note ?? "");
  }, [open, line?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const cv = Form.useWatch((v: Any) => v, createForm) as Any | undefined;
  const mv = Form.useWatch((v: Any) => v, moveForm) as Any | undefined;
  const ctype = types.find((t) => t.key === cv?.type);
  useEffect(() => { setAlloc({}); }, [cv?.party_id, cv?.type]);
  const partsLeft = splitLeft(amount, (mv?.parts ?? []) as { amount?: number }[]);

  const remembering = !!ident && remember;
  const body: Any | null = useMemo(() => {
    if (choice === "create") {
      if (!cv?.type || (ctype?.creates === "payment" && !cv.party_id)) return null;
      if (ctype?.creates === "invoice" && !cv.product_id) return null;
      const part = { type: cv.type, category_id: cv.category_id ?? null, party_id: cv.party_id ?? null, account_id: cv.account_id ?? null,
                     product_id: cv.product_id ?? null, payee: cv.payee ?? "", tax_rate: cv.tax_rate ?? "0", gstin: cv.gstin ?? "", note: cv.note ?? "" };
      return { mode: "create", parts: [part], ...(ctype?.creates === "payment" ? { allocations: allocationsBody(alloc) } : {}), remember_counterparty: remembering };
    }
    if (choice === "move" && move === "transfer") {
      if (!mv?.account_id) return null;
      return { mode: "transfer", parts: [{ account_id: mv.account_id, note: mv.note ?? "" }], remember_counterparty: remembering };
    }
    if (choice === "move" && move === "split") {
      const parts = (mv?.parts ?? []) as Any[];
      if (parts.length < 2 || parts.some((p) => !p?.amount || (p.kind === "match" ? !p.key : !p.type))) return null;
      return { mode: "split", parts: parts.map((p) => (p.kind === "match" ? { kind: "match", key: p.key, amount: Number(p.amount).toFixed(2) }
        : { kind: "create", type: p.type, amount: Number(p.amount).toFixed(2), account_id: p.account_id ?? null, category_id: p.category_id ?? null,
            party_id: p.party_id ?? null, product_id: p.product_id ?? null, payee: p.payee ?? "", note: p.note ?? "" })) };
    }
    return null;
  }, [choice, move, cv, mv, alloc, ctype, remembering]);

  const remembered = (r: Any) => { if (r?.remembered) message.info(`Remembered ${r.remembered.shown_as} as ${r.remembered.entry_label}${r.remembered.label ? `: ${r.remembered.label}` : ""}`); };
  const process = useMutation({
    mutationFn: (b: Any) => bapi<ProcessResp>(bid, `/statement-lines/${line?.id}/process`, { method: "POST", body: b }),
    onSuccess: (r) => { message.success("Saved"); remembered(r); onDone(); onClose(); if (r.rule_proposal?.available) setOffer(r.rule_proposal); },
    onError: (e: Error) => message.error(e.message),
  });
  const match = useMutation({ mutationFn: (b: Any) => bapi(bid, `/statement-lines/${line?.id}/match`, { method: "POST", body: { ...b, remember: remembering } }),
                              onSuccess: (r) => { message.success("Matched"); remembered(r); onDone(); onClose(); }, onError: (e: Error) => message.error(e.message) });
  const flag = useMutation({ mutationFn: (on: boolean) => bapi(bid, `/statement-lines/${line?.id}/flag`, { method: "POST", body: { flag: on ? "investigate" : "", note: on ? note : "" } }),
                             onSuccess: (_, on) => { message.success(on ? "Marked for investigation" : "Investigation mark cleared"); onDone(); onClose(); },
                             onError: (e: Error) => message.error(e.message) });

  const save = async () => {
    try {
      await (choice === "create" ? createForm : moveForm).validateFields();
    } catch { return; }
    if (!body) { message.warning(choice === "move" && move === "split" ? "Fill every part: its amount and what it is" : "Choose what this line is"); return; }
    process.mutate(body);
  };
  const rememberBox = ident && (
    <Checkbox checked={remember} onChange={(e) => setRemember(e.target.checked)} className="pb-remember">
      Remember {identText(ident)} for next time{ident.masked ? " (the bank masks this UPI ID, so it is only a suggestion)" : ""}
    </Checkbox>);
  const nCand = cand.data?.length ?? line?.candidates ?? 0;
  const options = [
    ...(nCand > 0 || cand.isLoading ? [{ value: "match", label: `Match existing (${nCand})` }] : []),
    { value: "create", label: "Create new" }, { value: "move", label: "Transfer / split" }, { value: "later", label: "Later" },
  ];
  const saving = process.isPending;
  const footer = (choice === "create" || choice === "move") ? (
    <Space style={{ justifyContent: "space-between", width: "100%" }} wrap>
      <span className="pb-muted">{choice === "move" && move === "split" ? (partsLeft === 0 ? "The parts add up to the line." : `₹ ${money(Math.abs(partsLeft))} ${partsLeft > 0 ? "left to split" : "more than the line"}`) : "Creates the entry and links the line to it."}</span>
      <Space><Button onClick={onClose}>Cancel</Button>
        <Button type="primary" loading={saving} disabled={choice === "move" && move === "split" && partsLeft !== 0} onClick={() => void save()}>
          {choice === "move" && move === "split" ? "Save split" : choice === "move" ? "Save transfer" : "Save"}</Button></Space>
    </Space>) : <Space style={{ justifyContent: "flex-end", width: "100%" }}><Button onClick={onClose}>Close</Button></Space>;

  return (
    <>
      <Drawer forceRender open={open && !!line} onClose={onClose} size={820} title="Review statement line" footer={footer}
              extra={line && <Dropdown trigger={["click"]} menu={{ items: [
                { key: "exclude", icon: <StopOutlined />, label: "Exclude from the books..." },
                line.flag === "investigate" ? { key: "unflag", label: "Clear investigation mark" } : { key: "flag", label: "Mark for investigation..." },
              ], onClick: ({ key }) => { if (key === "exclude") { onClose(); onExclude([line.id]); } else if (key === "flag") setChoice("later"); else flag.mutate(false); } }}>
                <Button icon={<MoreOutlined />} aria-label="More actions">More</Button></Dropdown>}>
        {line && <>
        <div className="pb-review__head">
          <div className="pb-review__amount">
            <StatusTag tone="blue" outline>{dir === "deposit" ? "Deposit" : "Withdrawal"}</StatusTag>
            <strong>₹ {money(amount)}</strong>
            {line.flag === "investigate" ? <StatusTag tone="purple">Investigate</StatusTag> : <StatusTag tone="orange" outline>To process</StatusTag>}
          </div>
          <div className="pb-muted">{dmy(line.date)} · {bank.name}{line.reference ? ` · Ref# ${line.reference}` : ""}{line.parsed?.utr && line.parsed.utr !== line.reference ? ` · UTR ${line.parsed.utr}` : ""}</div>
          <div className="pb-review__narr">{line.description}</div>
          <NarrationChips p={line.parsed} />
          {line.note && <div className="pb-muted">{line.flag === "investigate" ? "To find out: " : "Note: "}{line.note}</div>}
        </div>
        {sug ? (
          <Alert className="pb-review__sug" type={sug.confidence === "medium" ? "warning" : "success"} showIcon
                 title={<Space size={6} wrap><span>Suggested: {suggestionLabel(sug, types)}</span><StatusTag tone={sug.confidence === "medium" ? "orange" : "green"} outline>{suggestionTag(sug)}</StatusTag></Space>}
                 description={<>{sug.why}{sug.conflicts?.length > 0 && <ul className="pb-cand__why">{sug.conflicts.map((c: Any) => <li key={c.rule_id}>Rule {c.rule} says: {c.outcome}</li>)}</ul>}</>}
                 action={<Button size="small" loading={match.isPending} onClick={() => applySuggestion(sug)}>{sug.kind === "match" && sug.links?.length ? "Link it" : "Use it"}</Button>} />
        ) : line.parsed?.next_step ? (
          <Alert className="pb-review__sug" type="info" showIcon title={`Next: ${line.parsed.next_step}`}
                 description={line.parsed.reasons?.length ? <ul className="pb-cand__why">{line.parsed.reasons.map((r) => <li key={r}>{r}</li>)}</ul> : undefined} />
        ) : null}
        </>}
        <Segmented block className="pb-review__choice" value={choice} onChange={(v) => setChoice(v as Choice)} options={options} />

        {choice === "match" && line && (
          <div className="pb-review__pane">
            {rememberBox && <div>{rememberBox}</div>}
            <div className="pb-muted">Best first. Matching links the line to entries already in the books; it posts nothing (a bank's fee, when recorded, is the only new entry).</div>
            <MatchCandidates items={cand.data ?? []} loading={cand.isLoading} saving={match.isPending} onMatch={(b) => match.mutate(b)} />
            <ManualMatch key={line.id} items={cand.data ?? []} amount={amount} saving={match.isPending} onMatch={(b) => match.mutate(b)} />
          </div>
        )}

        <Form form={createForm} name="review_create" layout="vertical" size="small" className="pb-review__pane" hidden={choice !== "create"}>
          <Form.Item name="type" label="What is it?" rules={[{ required: true, message: "Choose what this line is" }]}>
            <Select options={choices.filter((t) => !t.transfer).map((t) => ({ value: t.key, label: t.label }))}
                    onChange={() => createForm.setFieldsValue({ account_id: undefined, party_id: undefined, category_id: undefined, product_id: undefined })} />
          </Form.Item>
          <EntryFields type={cv?.type} types={types} bankId={bank.id} charges={charges} />
          {ctype?.creates === "payment" && <AllocationGrid partyId={cv?.party_id} direction={ctype.key === "customer_payment" ? "inward" : "outward"} amount={amount} value={alloc} onChange={setAlloc} />}
          <Form.Item name="note" label="Description"><Input.TextArea rows={2} maxLength={500} /></Form.Item>
          {rememberBox}
        </Form>

        <Form form={moveForm} name="review_move" layout="vertical" size="small" className="pb-review__pane" hidden={choice !== "move"}>
          <Segmented size="small" value={move} onChange={(v) => setMove(v as "transfer" | "split")}
                     options={[{ value: "transfer", label: dir === "withdrawal" ? "Transfer to an own account" : "Transfer from an own account" }, { value: "split", label: "Split into parts" }]} />
          {move === "transfer" ? <>
            <Form.Item name="account_id" label={dir === "withdrawal" ? "To account" : "From account"} style={{ marginTop: 12 }}
                       extra="Money moving between your own bank, card and cash accounts: no income or expense." rules={[{ required: move === "transfer", message: "Choose the account" }]}>
              <AccountSelect filter={(a) => MONEY_TYPES.includes(a.account_type) && a.system_key !== `bank:${bank.id}`} /></Form.Item>
            <Form.Item name="note" label="Description"><Input maxLength={500} /></Form.Item>
            {rememberBox}
          </> : (
            <Form.List name="parts">
              {(fields, { add, remove }) => (
                <div className="pb-split">
                  <Space size={6} wrap>
                    <Button size="small" icon={<PlusOutlined />} onClick={() => add({ kind: "create", amount: partsLeft > 0 ? partsLeft : undefined })}>Add part</Button>
                    {dir === "withdrawal" && <Button size="small" onClick={() => moveForm.setFieldsValue({ parts: emiParts(accounts.data ?? []) })}>Loan EMI</Button>}
                    <span className="pb-muted">Each part is a new entry or an entry already in the books; the parts must add up to ₹ {money(amount)}.</span>
                  </Space>
                  {fields.map((f, i) => {
                    const p = (mv?.parts ?? [])[f.name] ?? {};
                    return (
                      <div key={f.key} className="pb-split__part">
                        <div className="pb-split__head">
                          <strong>Part {i + 1}</strong>
                          <Form.Item name={[f.name, "kind"]} noStyle><Segmented size="small" options={[{ value: "create", label: "New entry" }, { value: "match", label: "Existing entry" }]} /></Form.Item>
                          <Form.Item name={[f.name, "amount"]} noStyle rules={[{ required: true }]}>
                            <InputNumber size="small" min={0.01} precision={2} placeholder="Amount" aria-label={`Part ${i + 1} amount`} style={{ width: 130 }} /></Form.Item>
                          {fields.length > 2 && <Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label={`Remove part ${i + 1}`} onClick={() => remove(f.name)} />}
                        </div>
                        {p.kind === "match" ? (
                          <Form.Item name={[f.name, "key"]} label="Entry" rules={[{ required: true, message: "Choose the entry" }]}>
                            <Select showSearch optionFilterProp="label" options={(cand.data ?? []).filter((c) => c.type !== "group").map((c) => ({ value: c.key,
                              label: `${c.date ? dmy(c.date) : ""} ${c.label}${c.party ? `: ${c.party}` : ""} ${c.number} (₹ ${money(Math.abs(Number(c.open_amount ?? c.amount)))} open)` }))} /></Form.Item>
                        ) : <>
                          <Form.Item name={[f.name, "type"]} label="What is it?" rules={[{ required: true, message: "Choose what this part is" }]}>
                            <Select options={choices.map((t) => ({ value: t.key, label: t.label }))} /></Form.Item>
                          <EntryFields type={p.type} types={types} bankId={bank.id} prefix={[f.name]} compact />
                          <Form.Item name={[f.name, "note"]} label="Description"><Input maxLength={500} /></Form.Item>
                        </>}
                      </div>
                    );
                  })}
                  <div className="pb-alloc__sum">
                    <span>Parts <strong>₹ {money(amount - partsLeft)}</strong> of ₹ {money(amount)}</span>
                    {partsLeft === 0 ? <StatusTag tone="green">Adds up to the line</StatusTag> : <StatusTag tone="orange" outline>₹ {money(Math.abs(partsLeft))} {partsLeft > 0 ? "left" : "too much"}</StatusTag>}
                  </div>
                </div>
              )}
            </Form.List>
          )}
        </Form>

        {choice === "later" && line && (
          <div className="pb-review__pane">
            <Typography.Text strong>Mark for investigation</Typography.Text>
            <div className="pb-muted">The line stays to process and shows in the Investigate list with what is missing.</div>
            <Input.TextArea rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What to find out (the bill, who paid, ...)" aria-label="What to find out" />
            <Space wrap>
              <Button type="primary" loading={flag.isPending} onClick={() => flag.mutate(true)}>{line.flag === "investigate" ? "Save note" : "Mark for investigation"}</Button>
              {line.flag === "investigate" && <Button loading={flag.isPending} onClick={() => flag.mutate(false)}>Clear mark</Button>}
              <Button icon={<StopOutlined />} onClick={() => { onClose(); onExclude([line.id]); }}>Exclude from the books...</Button>
            </Space>
          </div>
        )}

        {(choice === "create" || choice === "move") && line && (
          <AccountingPreview lineId={line.id} lineText={line.description} body={body}
                             hint={choice === "move" && move === "split" ? "Fill every part to see its postings." : "Choose what this line is to see its postings."} />
        )}
      </Drawer>
      <RuleOffer offer={offer} types={types} onClose={() => setOffer(null)} />
    </>
  );
}

// ---------------------------------------------------------------- rule offered after a manual create
function RuleOffer({ offer, types, onClose }: { offer: RuleProposal | null; types: TxnType[]; onClose: () => void }) {
  const { bid } = useBiz();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  useEffect(() => { if (offer?.rule) form.setFieldsValue({ name: offer.rule.name, value: offer.rule.conditions?.all?.[0]?.value }); }, [offer]); // eslint-disable-line react-hooks/exhaustive-deps
  // the offered rule has one condition (the narration contains the text); the person may change the text and the name
  const save = useMutation({ mutationFn: (v: Any) => bapi(bid, "/bank-rules", { method: "POST", body: { ...offer?.rule, name: v.name,
                                 conditions: { all: [{ field: "description", op: "contains", value: v.value }] } } }),
                             onSuccess: () => { message.success("Rule saved; lines still to process were checked against it"); onClose(); },
                             onError: (e: Error) => message.error(e.message) });
  const t = types.find((x) => x.key === offer?.rule?.action?.type);
  return (
    <Modal open={!!offer?.available} title="Create a rule for next time?" onCancel={onClose} okText="Save rule" cancelText="Not now"
           okButtonProps={{ loading: save.isPending }} onOk={() => form.submit()}>
      <Typography.Paragraph type="secondary">
        {offer?.rule?.direction === "deposit" ? "Deposits" : "Withdrawals"} on this account whose narration contains the text below will be suggested
        as <strong>{t?.label ?? offer?.rule?.action?.type}</strong>. The rule only suggests; you still accept each line.
        {offer?.matches ? ` ${offer.matches} line${offer.matches > 1 ? "s" : ""} still to process match it now.` : ""}
      </Typography.Paragraph>
      <Form form={form} name="rule_offer" layout="vertical" size="small" onFinish={(v) => save.mutate(v)}>
        <Form.Item name="name" label="Rule name" rules={[{ required: true }]}><Input maxLength={150} /></Form.Item>
        <Form.Item name="value" label="Narration contains" extra={offer?.reason} rules={[{ required: true }]}><Input maxLength={200} /></Form.Item>
      </Form>
    </Modal>
  );
}

// ---------------------------------------------------------------- bulk: one category for several lines
export function BulkCategorizeModal({ bank, ids, dir, types, onClose, onDone }: {
  bank: BankAcct; ids: string[] | null; dir: "deposit" | "withdrawal" | null; types: TxnType[]; onClose: () => void; onDone: () => void;
}) {
  const { bid } = useBiz();
  const { message, modal } = App.useApp();
  const [form] = Form.useForm();
  const type = Form.useWatch("type", form);
  useEffect(() => { if (ids) { form.resetFields(); form.setFieldsValue({ tax_rate: "0" }); } }, [ids]); // eslint-disable-line react-hooks/exhaustive-deps
  const run = useMutation({
    mutationFn: (v: Any) => bapi<{ done: number; failed: Any[] }>(bid, `/bank-accounts/${bank.id}/statement-lines/bulk-categorize`, { method: "POST", body: { ...v, line_ids: ids } }),
    onSuccess: (r) => {
      message.success(`${r.done} line${r.done === 1 ? "" : "s"} recorded, each as its own entry`);
      if (r.failed.length) modal.warning({ title: `${r.failed.length} line${r.failed.length > 1 ? "s" : ""} could not be recorded`, width: 560,
        content: <ul className="pb-linklist">{r.failed.map((f) => <li key={f.id}><strong>{dmy(f.date)}</strong> {f.description}<div className="pb-muted">{f.message}</div></li>)}</ul> });
      onDone(); onClose();
    },
    onError: (e: Error) => message.error(e.message),
  });
  const t = types.find((x) => x.key === type);
  return (
    <Modal open={!!ids} title={`Apply one category to ${ids?.length ?? 0} line${ids?.length === 1 ? "" : "s"}`} onCancel={onClose} okText="Record them"
           okButtonProps={{ loading: run.isPending }} onOk={() => form.submit()} width={560}>
      <Typography.Paragraph type="secondary">Each line gets its own entry. Lines that cannot be recorded (another direction, a locked period) are listed and left to process.</Typography.Paragraph>
      <Form form={form} name="bulk_category" layout="vertical" size="small" onFinish={(v) => run.mutate({ payee: "", gstin: "", note: "", ...v })}>
        <Form.Item name="type" label="Record as" rules={[{ required: true }]}>
          <Select options={types.filter((x) => (!dir || x.dir === dir) && !x.transfer).map((x) => ({ value: x.key, label: `${x.dir === "deposit" ? "In" : "Out"}: ${x.label}` }))} />
        </Form.Item>
        <EntryFields type={type} types={types} bankId={bank.id} />
        {t?.creates === "invoice" && <Alert type="info" showIcon title="One invoice per line" description="Each line becomes its own paid GST sale invoice dated on the line's date, for the line's amount." />}
        {t?.creates === "payment" && <Alert type="info" showIcon title="Kept on account" description="A payment recorded in bulk is not set against bills; allocate it from the payment, or review the lines one by one." />}
      </Form>
    </Modal>
  );
}

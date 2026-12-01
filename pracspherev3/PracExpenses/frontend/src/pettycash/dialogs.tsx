import { Alert, App, Button, Checkbox, Input, Modal, Radio, Select } from "antd";
import { useState } from "react";

import { ApiError } from "../api/client";
import { useCategories, useEmployees } from "../expenses/api";
import { JsonPort, mergeKnown } from "../components/ui";
import { pc, useParties, usePcRefresh } from "./api";
import { HEAD_KIND_HINT, HEAD_KIND_LABEL, PARTY_KIND_LABEL, headMappingIssue, similarParties, type Head, type HeadKind, type Party, type PartyKind } from "./core";

export const errText = (e: unknown) => (e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e));

/** one-cashbook "Add New Party": name and type, phone and email. Addresses are not kept here (RULE 7): link the PracHub party instead. */
export function PartyDialog({ party, defaultKind = "supplier", onClose, onSaved }: { party: Party | null; defaultKind?: PartyKind; onClose: () => void;
  onSaved?: (p: Party) => void }) {
  const { message } = App.useApp();
  const refresh = usePcRefresh();
  const emps = useEmployees().data ?? [];
  const [f, setF] = useState({ name: party?.name ?? "", kind: (party?.kind ?? defaultKind) as PartyKind, phone: party?.phone ?? "", email: party?.email ?? "",
    employee_id: party?.employee_id ?? null as string | null, hub_party_id: party?.hub_party_id ?? "", active: party?.active ?? true });
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((x) => ({ ...x, [k]: v }));
  const all = useParties(true).data ?? [];
  const dups = f.name.trim().length >= 3 || f.phone || f.email ? similarParties(f, all, party?.id) : [];
  async function save() {
    try {
      const saved = party ? await pc.updateParty(party.id, f) : await pc.createParty(f);
      await refresh(); onSaved?.(saved); onClose();
    } catch (e) { message.error(errText(e)); }
  }
  return (
    <Modal open title={party ? party.name : "Add new party"} okText="Save party" okButtonProps={{ disabled: !f.name.trim() }} onOk={save} onCancel={onClose} destroyOnHidden>
      <JsonPort kind="cash-party" accepts={["cash-parties"]} value={f} onImport={(r) => setF((x) => { const m = mergeKnown(x, r); return { ...m, employee_id: emps.some((e) => e.id === m.employee_id) ? m.employee_id : x.employee_id }; })} />
      <label className="ex-field">Party name<Input autoFocus value={f.name} placeholder="e.g. Ramesh Kumar, Sharma & Sons" onChange={(e) => set("name", e.target.value)} /></label>
      <div className="ex-hint">The name you would recognise on a receipt: full name for a person, business name for a company.</div>
      {dups.length > 0 && <Alert type="warning" showIcon className="ex-dup" title="This may already be a party"
        description={<ul className="ex-tight">{dups.slice(0, 5).map(({ party: p, why }) => <li key={p.id}><b>{p.name}</b> ({PARTY_KIND_LABEL[p.kind]}{p.active ? "" : ", archived"}) · {why}</li>)}</ul>}
        action={onSaved && !party && dups[0].party.active ? <Button size="small" onClick={() => { onSaved(dups[0].party); onClose(); }}>Use {dups[0].party.name}</Button> : undefined} />}
      <div className="ex-field">Party type
        <Radio.Group optionType="button" value={f.kind} onChange={(e) => set("kind", e.target.value)}
          options={(Object.keys(PARTY_KIND_LABEL) as PartyKind[]).map((k) => ({ value: k, label: PARTY_KIND_LABEL[k] }))} />
      </div>
      {f.kind === "employee" && <label className="ex-field">Employee (for reimbursements)
        <Select allowClear showSearch optionFilterProp="label" value={f.employee_id ?? undefined} placeholder="Not linked"
          options={emps.filter((e) => e.active || e.id === f.employee_id).map((e) => ({ value: e.id, label: e.name }))} onChange={(v) => set("employee_id", v ?? null)} /></label>}
      <div className="ex-row">
        <label className="ex-field">Phone (optional)<Input value={f.phone} placeholder="+91 98765 43210" onChange={(e) => set("phone", e.target.value)} /></label>
        <label className="ex-field">Email (optional)<Input value={f.email} placeholder="contact@example.com" onChange={(e) => set("email", e.target.value)} /></label>
      </div>
      <label className="ex-field">PracHub party ID (optional)<Input value={f.hub_party_id} placeholder="Link to the party master for address and GSTIN" onChange={(e) => set("hub_party_id", e.target.value)} /></label>
      {(f.employee_id || f.hub_party_id) && <div className="ex-hint">Linked to {[f.employee_id && `employee ${emps.find((e) => e.id === f.employee_id)?.name ?? "(not found)"}`,
        f.hub_party_id && `PracHub party ${f.hub_party_id}`].filter(Boolean).join(" and ")}.</div>}
      {party && <Checkbox checked={f.active} onChange={(e) => set("active", e.target.checked)}>Active</Checkbox>}
    </Modal>
  );
}

/** one-cashbook "Add New Category": income / expense / receipt / payment, plus the ledger and (for expense) the expense category it follows. */
export function HeadDialog({ head, kinds, onClose, onSaved }: { head: Head | null; kinds?: HeadKind[]; onClose: () => void; onSaved?: (h: Head) => void }) {
  const { message } = App.useApp();
  const refresh = usePcRefresh();
  const cats = useCategories().data ?? [];
  const allowed = kinds ?? (Object.keys(HEAD_KIND_LABEL) as HeadKind[]);
  const [f, setF] = useState({ name: head?.name ?? "", kind: (head?.kind ?? allowed[0]) as HeadKind, ledger: head?.ledger ?? "",
    expense_category_id: head?.expense_category_id ?? null as string | null, active: head?.active ?? true });
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((x) => ({ ...x, [k]: v }));
  const cat = cats.find((c) => c.id === f.expense_category_id);
  const issue = headMappingIssue({ id: head?.id ?? "", ...f }, cats);
  async function save() {
    try {
      const body = { ...f, expense_category_id: f.kind === "expense" ? f.expense_category_id : null };
      const saved = head ? await pc.updateHead(head.id, body) : await pc.createHead(body);
      await refresh(); onSaved?.(saved); onClose();
    } catch (e) { message.error(errText(e)); }
  }
  return (
    <Modal open title={head ? head.name : "Add new head"} okText="Save" okButtonProps={{ disabled: !f.name.trim() }} onOk={save} onCancel={onClose} destroyOnHidden>
      <JsonPort kind="cash-head" accepts={["cash-heads"]} value={f} onImport={(r) => setF((x) => { const m = mergeKnown(x, r); const c = cats.find((k) => k.id === r.expense_category_id || k.name === r.expense_category_name);
        return { ...m, kind: allowed.includes(m.kind) ? m.kind : x.kind, expense_category_id: c?.id ?? null }; })} />
      <label className="ex-field">Head name<Input autoFocus value={f.name} placeholder="e.g. Tea & Snacks, Courier, Imprest top-up" onChange={(e) => set("name", e.target.value)} /></label>
      <div className="ex-field">Type
        <Radio.Group value={f.kind} onChange={(e) => set("kind", e.target.value)}
          options={allowed.map((k) => ({ value: k, label: `${HEAD_KIND_LABEL[k]} (${HEAD_KIND_HINT[k].toLowerCase()})` }))} />
      </div>
      <label className="ex-field">Ledger in the books<Input value={f.ledger} placeholder="e.g. Office Expenses" onChange={(e) => set("ledger", e.target.value)} /></label>
      {f.kind === "expense" && <label className="ex-field">Same as expense category (optional)
        <Select allowClear showSearch optionFilterProp="label" value={f.expense_category_id ?? undefined} placeholder="None"
          options={cats.map((c) => ({ value: c.id, label: `[${c.code}] ${c.path}` }))} onChange={(v) => {
            const c = cats.find((x) => x.id === v);
            setF((x) => ({ ...x, expense_category_id: v ?? null, ledger: x.ledger || c?.ledger_effective || "", name: x.name || c?.name || "" }));
          }} /></label>}
      {f.kind === "expense" && <div className="ex-hint">Linked heads add petty cash spends to the same category as expense claims, and cash reimbursements use them.</div>}
      {issue && <Alert type="warning" showIcon className="ex-gap" title="Check this mapping" description={<>{issue}. Petty cash is not posted to a ledger, so changing it changes
        reports from now on; the audit trail keeps the old ledger.</>}
        action={cat?.ledger_effective && f.ledger !== cat.ledger_effective ? <Button size="small" onClick={() => set("ledger", cat.ledger_effective)}>Use “{cat.ledger_effective}”</Button> : undefined} />}
      {head && <Checkbox checked={f.active} onChange={(e) => set("active", e.target.checked)}>Active</Checkbox>}
      {!kinds && head && <Alert type="info" showIcon className="ex-gap" title="A head already used on cash in cannot become a cash-out head (or the other way round)." />}
    </Modal>
  );
}

/** Delete an entry with a reason (the entry stays, marked deleted, and leaves the balance). */
export function DeleteDialog({ number, onClose, onOk }: { number: string; onClose: () => void; onOk: (reason: string) => Promise<unknown> }) {
  const [reason, setReason] = useState("");
  return (
    <Modal open title={`Delete ${number}?`} okText="Delete" okButtonProps={{ danger: true, disabled: reason.trim().length < 3 }} onCancel={onClose}
      onOk={async () => { await onOk(reason); onClose(); }}>
      <p className="ex-muted">The entry stays in the book's history (Show deleted) but no longer counts in the balance.</p>
      <label className="ex-field">Reason<Input autoFocus value={reason} placeholder="e.g. Entered twice" onChange={(e) => setReason(e.target.value)} /></label>
    </Modal>
  );
}

/** Refuse entries waiting approval, with a reason the recorder sees (18-11-2026). */
export function RefuseDialog({ count, onClose, onOk }: { count: number; onClose: () => void; onOk: (reason: string) => Promise<unknown> }) {
  const [reason, setReason] = useState("");
  return (
    <Modal open title={`Refuse ${count} entr${count > 1 ? "ies" : "y"}?`} okText="Refuse" okButtonProps={{ danger: true, disabled: reason.trim().length < 3 }} onCancel={onClose}
      onOk={async () => { await onOk(reason); onClose(); }}>
      <p className="ex-muted">Refused entries leave the balance. The person who recorded them sees the reason; when they correct and save, the entry waits for approval again.</p>
      <label className="ex-field">Reason<Input autoFocus value={reason} placeholder="e.g. No bill attached" onChange={(e) => setReason(e.target.value)} /></label>
    </Modal>
  );
}

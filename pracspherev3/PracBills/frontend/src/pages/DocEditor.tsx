import { DeleteOutlined, PlusOutlined, PrinterOutlined, SaveOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  App, AutoComplete, Button, Col, Collapse, DatePicker, Input, InputNumber, Radio, Row, Segmented, Select, Space, Switch, Typography,
} from "antd";
import dayjs from "dayjs";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";

import PageContainer from "../components/layout/PageContainer";
import { DragHandle, ErrorState, LoadingState, PageHeader, SectionCard, errorStatus, moveItem, useRowReorder, JsonPort, mergeKnown } from "../components/ui";
import { bankFilter, bankOptions, type BankAcct } from "../lib/bank";
import { bapi, docLabel, qs, useBiz } from "../lib/biz";
import { money, num, todayIso } from "../lib/format";
import { chargesTax, docTotals, isIntra, lineTax } from "../lib/gst";
import { integerWords } from "../lib/words";
import { PartyDrawer, type Party } from "./Parties";
import { ProductDrawer, useProducts, type Product } from "./Products";

export interface EditLine {
  key: string; product_id: string | null; name: string; note: string; hsn: string; qty: string; uom: string; rate: string;
  discount: string; discount_type: string; tax_rate: string; cess_rate: string; tax_category: string; no_itc: boolean; is_charge: boolean;
}

interface PartySnap { name: string; address: string; contact: string; phone: string; email?: string; gstin: string; state_code: string; registration_type?: string; pan?: string }

export interface EditDoc {
  doc_type: string; note_side: string; doc_date: string; due_date: string | null; party_id: string | null; party: PartySnap;
  place_of_supply: string; reverse_charge: boolean; invoice_type: string; ship_to: Record<string, string>; delivery_mode: string;
  transport: Record<string, string>; currency: string; exchange_rate: string; discount_mode: "pct" | "amt"; payment_type: string;
  bank_account_id: string | null; payment_reference: string; show_bank: boolean; terms: { title: string; detail: string }[];
  notes: string; remarks: string; status: string; ref_doc_id: string | null; against_number: string; against_date: string | null;
  note_reason: string; prefix: string; seq: number | null; postfix: string; number: string; lines: EditLine[];
}

let seqKey = 0;
const newKey = () => `l${++seqKey}`;
const blankLine = (isCharge = false, mode = "pct"): EditLine => ({ key: newKey(), product_id: null, name: "", note: "", hsn: "", qty: "1", uom: "",
  rate: "", discount: "0", discount_type: mode, tax_rate: "0", cess_rate: "0", tax_category: "taxable", no_itc: false, is_charge: isCharge });
const EMPTY_PARTY: PartySnap = { name: "", address: "", contact: "", phone: "", gstin: "", state_code: "" };
const CURRENCIES = ["USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD", "JPY", "CNY", "SAR"];

function toLines(raw: Record<string, unknown>[] | undefined, mode: string): EditLine[] {
  return (raw ?? []).map((l) => ({ ...blankLine(!!l.is_charge, mode), ...Object.fromEntries(Object.entries(l).map(([k, v]) => [k, v ?? ""])),
                                   key: newKey(), product_id: (l.product_id as string) || null, no_itc: !!l.no_itc, is_charge: !!l.is_charge } as EditLine));
}

function LinesGrid({ lines, setLines, charges, products, side, intra, chargeTax, mode, rates, uqc, onNewProduct }: {
  lines: EditLine[]; setLines: (l: EditLine[]) => void; charges: boolean; products: Product[]; side: string; intra: boolean;
  chargeTax: boolean; mode: string; rates: string[]; uqc: string[]; onNewProduct: (i: number) => void;
}) {
  const rows = lines.filter((l) => l.is_charge === charges);
  const others = lines.filter((l) => l.is_charge !== charges);
  const setRows = (r: EditLine[]) => setLines(charges ? [...others, ...r] : [...r, ...others]);
  const reorder = useRowReorder(rows.length, (from, to) => setRows(moveItem(rows, from, to)));
  const upd = (i: number, patch: Partial<EditLine>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const pick = (i: number, p: Product) => upd(i, {
    product_id: p.id, name: p.name, note: rows[i].note || p.note, hsn: p.hsn, uom: p.uom, tax_rate: p.tax_rate, cess_rate: p.cess_rate,
    tax_category: p.tax_category, no_itc: p.no_itc,
    rate: side === "purchase" ? p.purchase_price : p.sell_price,
    discount: side === "purchase" ? p.purchase_discount : p.sale_discount,
    discount_type: (side === "purchase" ? p.purchase_discount_type : p.sale_discount_type) || mode,
  });
  const pool = products.filter((p) => (charges ? p.item_type === "charge" : p.item_type !== "charge") && (side === "purchase" || !p.non_sellable));
  return (
    <table className={`pr-grid pb-lines${charges ? " pb-lines--charges" : ""}`}>
      <thead>
        <tr>
          <th className="pr-grid__handle" aria-label="Reorder" />
          <th style={{ width: 32 }}>Sr.</th>
          <th>{charges ? "Additional charge" : "Product / other charges"}</th>
          <th style={{ width: 90 }}>{charges ? "SAC" : "HSN/SAC"}</th>
          {!charges && <th style={{ width: 80 }}>Qty</th>}
          {!charges && <th style={{ width: 80 }}>UOM</th>}
          <th style={{ width: 110 }}>{charges ? "Amount" : "Price"}</th>
          {!charges && <th style={{ width: 90 }}>Discount {mode === "pct" ? "%" : "₹"}</th>}
          <th style={{ width: 90 }}>GST %</th>
          <th style={{ width: 110, textAlign: "right" }}>Total</th>
          <th style={{ width: 36 }} aria-label="Remove" />
        </tr>
      </thead>
      <tbody>
        {rows.map((l, i) => {
          const t = lineTax({ ...l, discount_type: mode }, intra, chargeTax);
          return (
            <tr key={l.key} {...reorder.rowProps(i)}>
              <td className="pr-grid__handle"><DragHandle {...reorder.handleProps(i, `line ${i + 1}`)} /></td>
              <td>{i + 1}</td>
              <td>
                <AutoComplete size="small" style={{ width: "100%" }} value={l.name} aria-label={`Line ${i + 1} name`}
                              placeholder={charges ? "Freight, packing ..." : "Enter product name"}
                              options={[...pool.filter((p) => p.name.toLowerCase().includes(l.name.toLowerCase())).slice(0, 30)
                                .map((p) => ({ value: p.id, label: `${p.name}${p.hsn ? ` · ${p.hsn}` : ""} · ₹ ${money(side === "purchase" ? p.purchase_price : p.sell_price)}` })),
                                ...(charges ? [] : [{ value: "__new__", label: "+ Add new product" }])]}
                              onSelect={(v: string) => { if (v === "__new__") onNewProduct(i); else { const p = pool.find((x) => x.id === v); if (p) pick(i, p); } }}
                              onChange={(v: string) => { if (v !== "__new__" && !pool.some((p) => p.id === v)) upd(i, { name: v, product_id: null }); }} />
                {!charges && <Input size="small" variant="borderless" className="pb-line-note" placeholder="Item note ..." aria-label={`Line ${i + 1} note`}
                                    value={l.note} onChange={(e) => upd(i, { note: e.target.value })} />}
              </td>
              {/* charges need their SAC too, or the GSTR-1 HSN summary row is rejected */}
              <td><Input size="small" value={l.hsn} aria-label={`Line ${i + 1} ${charges ? "SAC" : "HSN"}`} maxLength={8}
                         placeholder={charges ? "e.g. 996511" : undefined} onChange={(e) => upd(i, { hsn: e.target.value.trim() })} /></td>
              {!charges && <td><InputNumber size="small" value={l.qty} min="0" aria-label={`Line ${i + 1} quantity`} style={{ width: "100%" }}
                                            onChange={(v) => upd(i, { qty: v === null ? "" : String(v) })} stringMode /></td>}
              {!charges && <td><Select size="small" value={l.uom || undefined} showSearch aria-label={`Line ${i + 1} UOM`} style={{ width: "100%" }}
                                       options={uqc.map((u) => ({ value: u, label: u }))} onChange={(v) => upd(i, { uom: v })} /></td>}
              <td><InputNumber size="small" value={l.rate} aria-label={`Line ${i + 1} price`} style={{ width: "100%" }} stringMode
                               onChange={(v) => upd(i, { rate: v === null ? "" : String(v), ...(charges ? { qty: "1" } : {}) })} /></td>
              {!charges && <td><InputNumber size="small" value={l.discount} min="0" aria-label={`Line ${i + 1} discount`} style={{ width: "100%" }} stringMode
                                            onChange={(v) => upd(i, { discount: v === null ? "0" : String(v) })} /></td>}
              <td><Select size="small" value={l.tax_category === "taxable" ? l.tax_rate : l.tax_category} aria-label={`Line ${i + 1} GST rate`} style={{ width: "100%" }}
                          showSearch optionFilterProp="label" popupMatchSelectWidth={false}
                          options={[...rates.map((r) => ({ value: r, label: `${r}%` })), { value: "nil", label: "Nil" }, { value: "exempt", label: "Exempt" }, { value: "non_gst", label: "Non-GST" }]}
                          onChange={(v) => upd(i, ["nil", "exempt", "non_gst"].includes(v) ? { tax_category: v, tax_rate: "0" } : { tax_category: "taxable", tax_rate: v })} /></td>
              <td style={{ textAlign: "right" }} title={`Taxable ${money(t.taxable)}`}>{money(t.total)}</td>
              <td><Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label={`Remove line ${i + 1}`}
                          onClick={() => setRows(rows.filter((_, j) => j !== i))} /></td>
            </tr>
          );
        })}
      </tbody>
      <tfoot>
        <tr><td colSpan={charges ? 8 : 11}>
          <Button size="small" icon={<PlusOutlined />} onClick={() => setRows([...rows, blankLine(charges, mode)])}>{charges ? "Add additional charge" : "Add line"}</Button>
        </td></tr>
      </tfoot>
    </table>
  );
}

export default function DocEditor() {
  const { type = "sale_invoice", id } = useParams();
  const [sp] = useSearchParams();
  const fromId = sp.get("from");
  const toType = sp.get("as");
  const { bid, biz, meta } = useBiz();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { message, modal } = App.useApp();
  const t = meta?.doc_types.find((d) => d.key === type);
  const products = useProducts();
  const banks = useQuery({ queryKey: ["banks", bid], queryFn: () => bapi<BankAcct[]>(bid, "/bank-accounts") });
  const parties = useQuery({ queryKey: ["parties", bid, "all"], queryFn: () => bapi<Party[]>(bid, "/parties?enabled=true") });
  const [doc, setDoc] = useState<EditDoc | null>(null);
  const [partyDrawer, setPartyDrawer] = useState(false);
  const [productFor, setProductFor] = useState<number | null>(null);

  const existing = useQuery({ queryKey: ["doc", bid, id], enabled: !!id, queryFn: () => bapi<Record<string, any>>(bid, `/documents/${id}`) }); // eslint-disable-line @typescript-eslint/no-explicit-any
  const converted = useQuery({ queryKey: ["convert", bid, fromId, toType ?? type], enabled: !!fromId && !id,
                               queryFn: () => bapi<Record<string, any>>(bid, `/documents/${fromId}/convert`, { method: "POST", body: { to: toType ?? type } }) }); // eslint-disable-line @typescript-eslint/no-explicit-any
  const noteSideInit = type === "credit_note" || type === "debit_note" ? (sp.get("side") || "sale") : "";
  const numberQ = useQuery({ queryKey: ["next-number", bid, type, noteSideInit], enabled: !id && !!biz,
                             queryFn: () => bapi<{ prefix: string; seq: number; postfix: string; number: string }>(bid, `/documents/next-number${qs({ doc_type: type, note_side: noteSideInit, on: todayIso() })}`) });

  useEffect(() => {
    if (doc || !biz || !meta) return;
    const mode = biz.settings.discount_mode || "pct";
    if (id && existing.data) {
      const e = existing.data;
      setDoc({ ...e, party: { ...EMPTY_PARTY, ...e.party }, bank_account_id: null, payment_reference: "", seq: e.seq, terms: e.terms ?? [],
               discount_mode: e.discount_mode, lines: toLines(e.lines, e.discount_mode) } as EditDoc);
    } else if (!id && (!fromId || converted.data) && numberQ.data) {
      const c = converted.data ?? {};
      setDoc({
        doc_type: type, note_side: noteSideInit || c.note_side || "", doc_date: todayIso(), due_date: null, party_id: c.party_id ?? null,
        party: { ...EMPTY_PARTY, ...(c.party ?? {}) }, place_of_supply: c.place_of_supply ?? "", reverse_charge: !!c.reverse_charge,
        invoice_type: c.invoice_type ?? "regular", ship_to: c.ship_to ?? {}, delivery_mode: c.delivery_mode ?? "", transport: c.transport ?? {},
        currency: c.currency ?? (type === "multi_currency_invoice" ? "USD" : "INR"), exchange_rate: c.exchange_rate ?? "1", discount_mode: c.discount_mode ?? mode,
        payment_type: "credit", bank_account_id: null, payment_reference: "", show_bank: biz.settings.show_bank, terms: c.terms ?? biz.terms ?? [],
        notes: c.notes ?? "", remarks: c.source_label ? `From ${c.source_label}` : "", status: "final", ref_doc_id: c.ref_doc_id ?? null,
        against_number: c.against_number ?? "", against_date: c.against_date ?? null, note_reason: c.note_reason ?? "",
        prefix: numberQ.data.prefix, seq: null, postfix: numberQ.data.postfix, number: "",
        lines: c.lines ? toLines(c.lines, c.discount_mode ?? mode) : [blankLine(false, mode)],
      });
    }
  }, [doc, biz, meta, id, existing.data, converted.data, numberQ.data, fromId, type, noteSideInit]);

  const side = doc && (doc.doc_type === "credit_note" || doc.doc_type === "debit_note") && doc.note_side === "purchase" ? "purchase" : t?.side ?? "sale";
  const pos = doc ? (doc.invoice_type.startsWith("export") ? "96" : doc.place_of_supply || (side === "sale" ? doc.party.state_code || biz?.state_code || "" : biz?.state_code || "")) : "";
  const supplier = side === "sale" ? biz?.state_code ?? "" : doc?.party.state_code || biz?.state_code || "";
  const intra = !!doc && isIntra(supplier, pos, doc.invoice_type);
  const chargeTax = !!t?.taxed && !!doc && chargesTax(doc.invoice_type);
  const totals = useMemo(() => doc ? docTotals(doc.lines.filter((l) => l.name.trim()).map((l) => ({ ...l, discount_type: l.is_charge ? "pct" : doc.discount_mode })), intra, chargeTax, biz?.settings.round_off !== false) : null,
                         [doc, intra, chargeTax, biz]);
  const invoicesForNote = useQuery({
    queryKey: ["docs-for-note", bid, doc?.party_id, side], enabled: !!doc?.party_id && (type === "credit_note" || type === "debit_note"),
    queryFn: () => bapi<{ items: { id: string; number: string; doc_date: string; grand_total: string }[] }>(bid, `/documents${qs({ doc_type: side === "purchase" ? "purchase_invoice" : "sale_invoice", party_id: doc!.party_id, page_size: 200 })}`),
  });

  const save = useMutation({
    mutationFn: ({ body }: { body: Record<string, unknown>; then: "view" | "print" }) =>
      bapi<{ id: string; number: string; warnings: string[] }>(bid, id ? `/documents/${id}` : "/documents", { method: id ? "PUT" : "POST", body }),
    onSuccess: (r, v) => {
      message.success(`${docLabel(meta, type)} ${r.number} saved`);
      r.warnings?.forEach((w) => message.warning(w, 6));
      void qc.invalidateQueries({ queryKey: ["docs", bid] });
      void qc.invalidateQueries({ queryKey: ["doc", bid] });
      void qc.invalidateQueries({ queryKey: ["dashboard", bid] });
      if (v.then === "print") window.open(`/print/${type}/${r.id}`, "_blank");
      nav(`/docs/${type}/${r.id}`, { replace: true });
    },
    onError: (e: Error) => modal.error({ title: "Not saved", content: e.message }),
  });

  if (!biz || !meta || (id && existing.isLoading) || (!id && numberQ.isLoading) || (fromId && converted.isLoading)) {
    return <PageContainer width="detail"><LoadingState rows={10} /></PageContainer>;
  }
  const failed = existing.error || converted.error || numberQ.error;
  if (failed) return <PageContainer width="detail"><SectionCard><ErrorState resource="document" status={errorStatus(failed)} onRetry={() => nav(0)} /></SectionCard></PageContainer>;
  if (!doc || !t) return <PageContainer width="detail"><LoadingState rows={10} /></PageContainer>;

  const set = (patch: Partial<EditDoc>) => setDoc((d) => (d ? { ...d, ...patch } : d));
  const setParty = (patch: Partial<PartySnap>) => setDoc((d) => (d ? { ...d, party: { ...d.party, ...patch } } : d));
  const pickParty = async (pid: string) => {
    const p = await bapi<Party>(bid, `/parties/${pid}`);
    const addr = [p.address1, p.address2, p.landmark, p.city, p.state, p.pincode].filter(Boolean).join(", ");
    set({ party_id: p.id, place_of_supply: "", party: { name: p.name, address: addr, contact: p.contact_person, phone: p.phone, email: p.email,
          gstin: p.gstin, state_code: p.state_code, registration_type: p.registration_type, pan: p.pan },
          ship_to: {}, due_date: p.due_days && type !== "credit_note" ? dayjs(doc.doc_date).add(p.due_days, "day").format("YYYY-MM-DD") : doc.due_date });
  };
  const partyRec = parties.data?.find((p) => p.id === doc.party_id);
  const purchaseNumbered = !t.numbered_by_us || doc.note_side === "purchase";
  const accounting = t.accounting;
  const isNote = type === "credit_note" || type === "debit_note";
  const canInvoiceType = side === "sale" && accounting;

  const submit = (status: "final" | "draft", then: "view" | "print") => {
    const lines = doc.lines.filter((l) => l.name.trim()).map(({ key: _k, ...l }) => ({ ...l, discount_type: l.is_charge ? "pct" : doc.discount_mode,
      qty: l.qty || "1", rate: l.rate || "0", discount: l.discount || "0" }));
    if (!doc.party.name.trim()) return message.error(side === "purchase" ? "Choose the vendor" : "Enter the customer");
    if (!lines.length) return message.error("Add at least one product or service");
    if (purchaseNumbered && !doc.number.trim()) return message.error("Enter the bill number printed on the vendor's bill");
    const body = { ...doc, status, lines, place_of_supply: doc.place_of_supply || pos, seq: doc.seq || undefined,
                   number: purchaseNumbered ? doc.number : "", payment_type: accounting ? doc.payment_type : "credit",
                   // the loaded document carries round_off as an amount; the API wants the switch (business setting)
                   round_off: biz?.settings.round_off !== false };
    save.mutate({ body, then });
  };

  const title = `${id ? "Edit" : "Create"} ${t.label}${id ? ` ${existing.data?.number ?? ""}` : ""}`;
  return (
    <PageContainer width="detail">
      {doc && <JsonPort kind="bills-document" accepts={["bills-documents"]} value={doc} name={`${t.label} ${existing.data?.number ?? "new"}`}
        onImport={(r) => setDoc((x) => (x ? { ...mergeKnown(x, r, ["id", "number", "status", "seq", "lines"]), lines: Array.isArray(r.lines) ? (r.lines as typeof x.lines) : x.lines } : x))} />}
      <PageHeader title={title} breadcrumbs={[{ label: t.label, to: `/docs/${type}` }, { label: id ? String(existing.data?.number ?? "") : "New" }]}
                  subtitle={converted.data?.source_label ? `Filled from ${converted.data.source_label}; check and save.` : undefined}
                  actions={<Space>
                    <Button onClick={() => nav(-1)}>Back</Button>
                    <Button icon={<SaveOutlined />} loading={save.isPending} onClick={() => submit("draft", "view")}>Save draft</Button>
                    <Button icon={<PrinterOutlined />} loading={save.isPending} onClick={() => submit("final", "print")}>Save &amp; print</Button>
                    <Button type="primary" loading={save.isPending} onClick={() => submit("final", "view")}>Save</Button>
                  </Space>} />
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={12}>
          <SectionCard title={side === "purchase" ? "Vendor information" : "Customer information"}
                       extra={<Button size="small" icon={<PlusOutlined />} onClick={() => setPartyDrawer(true)}>Add new</Button>}>
            <div className="pb-form-grid">
              <label htmlFor="pb-party">M/S. *</label>
              <AutoComplete id="pb-party" size="small" value={doc.party.name} placeholder={side === "purchase" ? "Vendor name" : "Customer name or walk-in"}
                            options={(parties.data ?? []).filter((p) => (side === "purchase" ? p.kind !== "customer" : p.kind !== "vendor"))
                              .filter((p) => p.name.toLowerCase().includes(doc.party.name.toLowerCase())).slice(0, 30)
                              .map((p) => ({ value: p.id, label: p.gstin ? `${p.name} (${p.gstin})` : p.name }))}
                            onSelect={(v: string) => void pickParty(v)}
                            onChange={(v: string) => { if (!(parties.data ?? []).some((p) => p.id === v)) set({ party_id: null, party: { ...doc.party, name: v } }); }} />
              <label htmlFor="pb-addr">Address</label>
              <Input.TextArea id="pb-addr" size="small" rows={2} value={doc.party.address} onChange={(e) => setParty({ address: e.target.value })} />
              <label htmlFor="pb-contact">Contact person</label>
              <Input id="pb-contact" size="small" value={doc.party.contact} onChange={(e) => setParty({ contact: e.target.value })} />
              <label htmlFor="pb-phone">Phone no</label>
              <Input id="pb-phone" size="small" value={doc.party.phone} onChange={(e) => setParty({ phone: e.target.value })} />
              <label htmlFor="pb-gstin">GSTIN / PAN</label>
              <Input id="pb-gstin" size="small" value={doc.party.gstin} disabled={!!doc.party_id}
                     onChange={(e) => { const g = e.target.value.toUpperCase(); setParty({ gstin: g, ...(g.length >= 2 && /^\d\d/.test(g) ? { state_code: g.slice(0, 2) } : {}) }); }} />
              {t.taxed && <><label htmlFor="pb-rcm">Rev. charge</label>
                <Select id="pb-rcm" size="small" value={doc.reverse_charge ? "yes" : "no"} onChange={(v) => set({ reverse_charge: v === "yes" })}
                        options={[{ value: "no", label: "No" }, { value: "yes", label: "Yes" }]} /></>}
              <label htmlFor="pb-ship">Ship to</label>
              <Select id="pb-ship" size="small" allowClear placeholder="Same as billing" value={doc.ship_to.label || undefined}
                      options={(partyRec?.shipping ?? []).map((s) => ({ value: s.label || s.address, label: `${s.label ? s.label + ": " : ""}${s.address}` }))}
                      onChange={(v) => set({ ship_to: (partyRec?.shipping ?? []).find((s) => (s.label || s.address) === v) ?? {} })} />
              {t.taxed && <><label htmlFor="pb-pos">Place of supply *</label>
                <Select id="pb-pos" size="small" showSearch optionFilterProp="label" value={pos || undefined} disabled={doc.invoice_type.startsWith("export")}
                        onChange={(v) => set({ place_of_supply: v })} options={meta.states.map((s) => ({ value: s.code, label: `${s.code} - ${s.name}` }))} /></>}
            </div>
          </SectionCard>
        </Col>
        <Col xs={24} xl={12}>
          <SectionCard title={`${t.label} detail`}>
            <div className="pb-form-grid">
              {canInvoiceType && <><label htmlFor="pb-it">Invoice type</label>
                <Select id="pb-it" size="small" value={doc.invoice_type} onChange={(v) => set({ invoice_type: v })}
                        options={meta.invoice_types.map((x) => ({ value: x.key, label: x.label }))} /></>}
              {isNote && <><label id="pb-noteside-l">Note issued</label>
                <Segmented size="small" aria-labelledby="pb-noteside-l" value={doc.note_side} disabled={!!id}
                           onChange={(v) => set({ note_side: String(v), ref_doc_id: null, against_number: "" })}
                           options={[{ value: "sale", label: "By us, to a customer" }, { value: "purchase", label: "By a vendor, to us" }]} /></>}
              <label htmlFor="pb-no">{purchaseNumbered ? "Bill no. *" : `${t.label} no. *`}</label>
              {purchaseNumbered ? (
                <Input id="pb-no" size="small" value={doc.number} placeholder="As printed on the vendor's bill" onChange={(e) => set({ number: e.target.value })} />
              ) : (
                <Space.Compact size="small">
                  <Input aria-label="Prefix" style={{ width: 90 }} value={doc.prefix} placeholder="Prefix" onChange={(e) => set({ prefix: e.target.value })} />
                  <InputNumber id="pb-no" aria-label="Number" min={1} style={{ width: 90 }} value={doc.seq ?? numberQ.data?.seq ?? existing.data?.seq}
                               onChange={(v) => set({ seq: v ? Number(v) : null })} />
                  <Input aria-label="Postfix" style={{ width: 90 }} value={doc.postfix} placeholder="Postfix" onChange={(e) => set({ postfix: e.target.value })} />
                </Space.Compact>
              )}
              <label htmlFor="pb-date">Date *</label>
              <DatePicker id="pb-date" size="small" format="DD-MM-YYYY" allowClear={false} value={dayjs(doc.doc_date)}
                          onChange={(v) => v && set({ doc_date: v.format("YYYY-MM-DD") })} />
              {accounting && type !== "credit_note" && <><label htmlFor="pb-due">Due date</label>
                <DatePicker id="pb-due" size="small" format="DD-MM-YYYY" value={doc.due_date ? dayjs(doc.due_date) : null}
                            onChange={(v) => set({ due_date: v ? v.format("YYYY-MM-DD") : null })} /></>}
              {isNote && <>
                <label htmlFor="pb-against">Against {side === "purchase" ? "bill" : "invoice"}</label>
                <Select id="pb-against" size="small" allowClear showSearch optionFilterProp="label" value={doc.ref_doc_id ?? undefined}
                        placeholder={doc.party_id ? "Choose" : "Choose the party first"}
                        options={(invoicesForNote.data?.items ?? []).map((x) => ({ value: x.id, label: `${x.number} · ${x.doc_date} · ₹ ${money(x.grand_total)}` }))}
                        onChange={(v) => { const x = invoicesForNote.data?.items.find((i) => i.id === v); set({ ref_doc_id: v ?? null, against_number: x?.number ?? "", against_date: x?.doc_date ?? null }); }} />
                <label htmlFor="pb-reason">Reason</label>
                <Select id="pb-reason" size="small" value={doc.note_reason || undefined} onChange={(v) => set({ note_reason: v })}
                        options={meta.note_reasons.map((r) => ({ value: r, label: r }))} placeholder="Sales return, discount ..." />
              </>}
              {(type === "multi_currency_invoice" || doc.currency !== "INR") && <>
                <label htmlFor="pb-cur">Currency</label>
                <Space.Compact size="small">
                  <Select id="pb-cur" style={{ width: 100 }} value={doc.currency} onChange={(v) => set({ currency: v })} options={["INR", ...CURRENCIES].map((c) => ({ value: c, label: c }))} />
                  <InputNumber aria-label="Exchange rate" prefix="₹" placeholder="Rupees per unit" style={{ width: 200 }} value={doc.exchange_rate} stringMode min="0"
                               onChange={(v) => set({ exchange_rate: String(v ?? "1") })} />
                </Space.Compact>
              </>}
              <label htmlFor="pb-dm">Delivery</label>
              <Select id="pb-dm" size="small" allowClear placeholder="Select delivery mode" value={doc.delivery_mode || undefined}
                      onChange={(v) => set({ delivery_mode: v ?? "" })} options={meta.delivery_modes.map((m) => ({ value: m, label: m }))} />
            </div>
            <Collapse size="small" ghost items={[{ key: "t", label: doc.invoice_type.startsWith("export") ? "Transport and shipping bill" : "Transport details", children: (
              <div className="pb-form-grid">
                {([["contact", "Transport contact person"], ["phone", "Transport contact no."], ["transporter_id", "Transport ID"], ["vehicle_no", "Vehicle no."],
                   ["doc_no", "Transport document no"], ["doc_date", "Trans. doc date"],
                   ...(doc.invoice_type.startsWith("export") ? [["port_code", "Port code"], ["shipping_bill_no", "Shipping bill no."], ["shipping_bill_date", "Shipping bill date (DD-MM-YYYY)"]] : [])] as [string, string][])
                  .map(([k, label]) => (
                    <FragmentField key={k} id={`pb-t-${k}`} label={label} value={doc.transport[k] ?? ""} onChange={(v) => set({ transport: { ...doc.transport, [k]: v } })} />
                  ))}
              </div>) }]} />
          </SectionCard>
        </Col>
        <Col xs={24}>
          <SectionCard title="Product items" flush extra={<Space size={6}><span className="pb-muted">Discount</span>
            <Segmented size="small" value={doc.discount_mode} onChange={(v) => set({ discount_mode: v as "pct" | "amt" })} options={[{ value: "amt", label: "₹" }, { value: "pct", label: "%" }]} /></Space>}>
            <div className="pb-scroll">
              <LinesGrid lines={doc.lines} setLines={(l) => set({ lines: l })} charges={false} products={products.data ?? []} side={side} intra={intra}
                         chargeTax={chargeTax} mode={doc.discount_mode} rates={meta.gst_rates} uqc={meta.uqc} onNewProduct={(i) => setProductFor(i)} />
            </div>
          </SectionCard>
        </Col>
        <Col xs={24} xl={14}>
          <SectionCard title="Additional charges" flush>
            <div className="pb-scroll">
              <LinesGrid lines={doc.lines} setLines={(l) => set({ lines: l })} charges products={products.data ?? []} side={side} intra={intra}
                         chargeTax={chargeTax} mode="pct" rates={meta.gst_rates} uqc={meta.uqc} onNewProduct={() => undefined} />
            </div>
          </SectionCard>
          {accounting && (
            <SectionCard title="Payment" style={{ marginTop: 16 }}>
              <div className="pb-form-grid">
                <label id="pb-paytype-l">Payment type *</label>
                <Radio.Group size="small" optionType="button" aria-labelledby="pb-paytype-l" value={doc.payment_type} onChange={(e) => set({ payment_type: e.target.value })}
                             options={[{ value: "credit", label: "Credit" }, { value: "cash", label: "Cash" }, { value: "cheque", label: "Cheque" }, { value: "online", label: "Online" }]} />
                {doc.payment_type !== "credit" && doc.payment_type !== "cash" && <>
                  <label htmlFor="pb-bank">Bank account</label>
                  <Select id="pb-bank" size="small" allowClear value={doc.bank_account_id ?? undefined} onChange={(v) => set({ bank_account_id: v ?? null })}
                          showSearch filterOption={bankFilter} options={bankOptions(banks.data, doc.bank_account_id)} />
                  <label htmlFor="pb-ref">Cheque / UTR no.</label>
                  <Input id="pb-ref" size="small" value={doc.payment_reference} onChange={(e) => set({ payment_reference: e.target.value })} />
                </>}
                <label htmlFor="pb-showbank">Bank details</label>
                <Switch id="pb-showbank" checked={doc.show_bank} onChange={(v) => set({ show_bank: v })} checkedChildren="Print" unCheckedChildren="Hide" />
              </div>
            </SectionCard>
          )}
          <SectionCard title="Terms & condition / additional note" style={{ marginTop: 16 }}>
            {doc.terms.map((tm, i) => (
              <Row gutter={8} key={i} style={{ marginBottom: 6 }}>
                <Col span={7}><Input size="small" aria-label={`Term ${i + 1} title`} placeholder="Title" value={tm.title}
                                     onChange={(e) => set({ terms: doc.terms.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)) })} /></Col>
                <Col span={15}><Input.TextArea size="small" autoSize aria-label={`Term ${i + 1} detail`} placeholder="Detail" value={tm.detail}
                                               onChange={(e) => set({ terms: doc.terms.map((x, j) => (j === i ? { ...x, detail: e.target.value } : x)) })} /></Col>
                <Col span={2}><Button size="small" type="text" danger icon={<DeleteOutlined />} aria-label={`Remove term ${i + 1}`}
                                      onClick={() => set({ terms: doc.terms.filter((_, j) => j !== i) })} /></Col>
              </Row>
            ))}
            <Button size="small" icon={<PlusOutlined />} onClick={() => set({ terms: [...doc.terms, { title: "", detail: "" }] })}>Add notes</Button>
            <div style={{ marginTop: 12 }}>
              <Typography.Text type="secondary">Document note (printed)</Typography.Text>
              <Input.TextArea size="small" rows={2} value={doc.notes} onChange={(e) => set({ notes: e.target.value })} aria-label="Document note" />
              <Typography.Text type="secondary">Remarks (not visible on print)</Typography.Text>
              <Input.TextArea size="small" rows={2} value={doc.remarks} onChange={(e) => set({ remarks: e.target.value })} aria-label="Remarks" />
            </div>
          </SectionCard>
        </Col>
        <Col xs={24} xl={10}>
          {totals && (
            <SectionCard title="Totals">
              <table className="pb-totals">
                <tbody>
                  <tr><td>Total taxable</td><td>{money(totals.taxable)}</td></tr>
                  {intra ? <><tr><td>CGST</td><td>{money(totals.cgst)}</td></tr><tr><td>SGST</td><td>{money(totals.sgst)}</td></tr></>
                    : <tr><td>IGST</td><td>{money(totals.igst)}</td></tr>}
                  {totals.cess > 0 && <tr><td>Cess</td><td>{money(totals.cess)}</td></tr>}
                  <tr><td>Round off</td><td>{money(totals.round_off)}</td></tr>
                  <tr className="pb-totals__grand"><td>Grand total</td><td>{doc.currency === "INR" ? "₹" : doc.currency} {money(totals.grand_total)}</td></tr>
                  {doc.currency !== "INR" && <tr><td>In rupees</td><td>₹ {money(totals.grand_total * num(doc.exchange_rate))}</td></tr>}
                </tbody>
              </table>
              <Typography.Paragraph type="secondary" style={{ marginTop: 8, marginBottom: 0 }}>
                Total in words: {integerWords(totals.grand_total, doc.currency)}
              </Typography.Paragraph>
              {!chargeTax && t.taxed && <Typography.Paragraph type="secondary">No GST is charged on this {doc.invoice_type.startsWith("sez") ? "SEZ supply" : "export"} (LUT / bond).</Typography.Paragraph>}
              {t.taxed && pos && <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>{intra ? "Intra-state: CGST + SGST" : "Inter-state: IGST"} · place of supply {pos}</Typography.Paragraph>}
            </SectionCard>
          )}
        </Col>
      </Row>
      <PartyDrawer open={partyDrawer} defaultKind={side === "purchase" ? "vendor" : "customer"} onClose={() => setPartyDrawer(false)}
                   onSaved={(p) => { void qc.invalidateQueries({ queryKey: ["parties", bid] }); void pickParty(p.id); }} />
      <ProductDrawer open={productFor !== null} onClose={() => setProductFor(null)}
                     onSaved={(p) => {
                       const i = productFor ?? 0;
                       const rows = doc.lines.filter((l) => !l.is_charge);
                       const target = rows[i];
                       set({ lines: doc.lines.map((l) => l.key === target?.key ? { ...l, product_id: p.id, name: p.name, hsn: p.hsn, uom: p.uom,
                         tax_rate: p.tax_rate, tax_category: p.tax_category, rate: side === "purchase" ? p.purchase_price : p.sell_price } : l) });
                     }} />
    </PageContainer>
  );
}

function FragmentField({ id, label, value, onChange }: { id: string; label: string; value: string; onChange: (v: string) => void }) {
  return (<><label htmlFor={id}>{label}</label><Input id={id} size="small" value={value} onChange={(e) => onChange(e.target.value)} /></>);
}

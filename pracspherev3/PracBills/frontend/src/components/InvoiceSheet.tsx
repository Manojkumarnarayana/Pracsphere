/** The printed bill: business header, party, items, HSN tax table, totals in words, bank, terms and signature. */
import type { Business, Meta } from "../lib/biz";
import { stateName } from "../lib/biz";
import { dmy, money, qtyText } from "../lib/format";

export interface FullDoc {
  id: string; doc_type: string; doc_label: string; note_side: string; side: string; number: string; doc_date: string; due_date: string | null;
  party: Record<string, string>; place_of_supply: string; reverse_charge: boolean; invoice_type: string; ship_to: Record<string, string>;
  delivery_mode: string; transport: Record<string, string>; currency: string; exchange_rate: string; payment_type: string; show_bank: boolean;
  terms: { title: string; detail: string }[]; notes: string; remarks: string; status: string; against_number: string; against_date: string | null;
  note_reason: string; taxable: string; cgst: string; sgst: string; igst: string; cess: string; round_off: string; grand_total: string;
  amount_in_words: string; balance_due?: string; settled?: string; created_by: string; converts_to: string[]; ref_doc_id: string | null;
  lines: { name: string; note: string; hsn: string; qty: string; uom: string; rate: string; discount: string; discount_type: string;
           tax_rate: string; taxable: string; cgst: string; sgst: string; igst: string; cess: string; total: string; is_charge: boolean }[];
  tax_summary: { hsn: string; rate: string; taxable: string; cgst: string; sgst: string; igst: string; cess: string; total_tax: string }[];
  linked?: { id: string; doc_type: string; doc_label: string; number: string; grand_total: string }[];
  payments?: { id: string; number: string; pay_date: string; mode: string; amount: string; direction: string }[];
}

const TITLES: Record<string, string> = {
  quotation: "QUOTATION", proforma: "PROFORMA INVOICE", delivery_challan: "DELIVERY CHALLAN", purchase_order: "PURCHASE ORDER",
  sale_order: "SALE ORDER", job_work: "JOB WORK", service_request: "SERVICE REQUEST", packing_list: "PACKING LIST",
  credit_note: "CREDIT NOTE", debit_note: "DEBIT NOTE", purchase_invoice: "PURCHASE BILL", multi_currency_invoice: "EXPORT INVOICE",
};

export default function InvoiceSheet({ doc, biz, meta }: { doc: FullDoc; biz: Business; meta?: Meta }) {
  const intra = Number(doc.cgst) > 0 || (Number(doc.igst) === 0 && doc.place_of_supply === biz.state_code);
  const items = doc.lines.filter((l) => !l.is_charge);
  const charges = doc.lines.filter((l) => l.is_charge);
  const title = doc.doc_type === "sale_invoice" ? biz.settings.print.title_sale_invoice || "TAX INVOICE"
    : doc.invoice_type.startsWith("export") ? "EXPORT INVOICE" : TITLES[doc.doc_type] ?? doc.doc_label.toUpperCase();
  const cur = doc.currency === "INR" ? "₹" : doc.currency;
  const showTax = doc.doc_type !== "packing_list";
  const vendorIssued = doc.side === "purchase" && (doc.doc_type === "purchase_invoice" || doc.note_side === "purchase");
  return (
    <article className="pb-sheet" aria-label={`${title} ${doc.number}`}>
      <header className="pb-sheet__head">
        <div>
          <div className="pb-sheet__biz">{biz.legal_name || biz.name}</div>
          <div>{biz.address}{biz.city ? `, ${biz.city}` : ""}{biz.pincode ? ` - ${biz.pincode}` : ""}</div>
          <div>{[biz.phone && `Phone: ${biz.phone}`, biz.email && `Email: ${biz.email}`].filter(Boolean).join(" · ")}</div>
          {biz.gstin && <div><strong>GSTIN:</strong> {biz.gstin} · <strong>State:</strong> {biz.state_code}-{biz.state}</div>}
        </div>
        <div className="pb-sheet__title">
          <div>{title}</div>
          {doc.status === "draft" && <div className="pb-sheet__stamp">DRAFT</div>}
          {doc.status === "cancelled" && <div className="pb-sheet__stamp">CANCELLED</div>}
          {doc.invoice_type === "export_without_payment" && <small>Supply meant for export under LUT without payment of IGST</small>}
          {doc.invoice_type === "sez_without_payment" && <small>Supply to SEZ under LUT without payment of IGST</small>}
          {biz.settings.print.copies?.[0] && doc.side === "sale" && <small>{biz.settings.print.copies[0]}</small>}
        </div>
      </header>
      <section className="pb-sheet__parties">
        <div>
          <div className="pb-sheet__label">{vendorIssued ? "Vendor" : doc.side === "purchase" ? "To (vendor)" : "Bill to"}</div>
          <strong>{doc.party.name}</strong>
          <div>{doc.party.address}</div>
          {doc.party.phone && <div>Phone: {doc.party.phone}</div>}
          {doc.party.gstin && <div>GSTIN: {doc.party.gstin}</div>}
          {doc.party.state_code && <div>State: {doc.party.state_code}-{stateName(meta, doc.party.state_code)}</div>}
        </div>
        {doc.ship_to?.address && (
          <div>
            <div className="pb-sheet__label">Ship to</div>
            <div>{doc.ship_to.label}</div><div>{doc.ship_to.address}</div>
            {doc.ship_to.state_code && <div>State: {stateName(meta, doc.ship_to.state_code)}</div>}
          </div>
        )}
        <div className="pb-sheet__meta">
          <div><span>{vendorIssued ? "Bill no." : "Number"}</span><strong>{doc.number}</strong></div>
          <div><span>Date</span><strong>{dmy(doc.doc_date)}</strong></div>
          {doc.due_date && <div><span>Due date</span><strong>{dmy(doc.due_date)}</strong></div>}
          {showTax && <div><span>Place of supply</span><strong>{doc.place_of_supply}-{stateName(meta, doc.place_of_supply)}</strong></div>}
          {showTax && <div><span>Reverse charge</span><strong>{doc.reverse_charge ? "Yes" : "No"}</strong></div>}
          {doc.against_number && <div><span>Against</span><strong>{doc.against_number}{doc.against_date ? ` dt ${dmy(doc.against_date)}` : ""}</strong></div>}
          {doc.note_reason && <div><span>Reason</span><strong>{doc.note_reason}</strong></div>}
          {doc.delivery_mode && <div><span>Delivery</span><strong>{doc.delivery_mode}</strong></div>}
          {doc.transport?.vehicle_no && <div><span>Vehicle no.</span><strong>{doc.transport.vehicle_no}</strong></div>}
          {doc.transport?.shipping_bill_no && <div><span>Shipping bill</span><strong>{doc.transport.shipping_bill_no} {doc.transport.shipping_bill_date}</strong></div>}
          {doc.currency !== "INR" && <div><span>Exchange rate</span><strong>1 {doc.currency} = ₹ {doc.exchange_rate}</strong></div>}
        </div>
      </section>
      <table className="pb-sheet__items">
        <thead>
          <tr>
            <th>Sr.</th><th>Product / service</th><th>HSN/SAC</th><th className="r">Qty</th><th>UOM</th>
            {showTax && <th className="r">Rate</th>}{showTax && <th className="r">Disc.</th>}{showTax && <th className="r">GST %</th>}
            {showTax && <th className="r">Taxable</th>}{showTax && <th className="r">Total</th>}
          </tr>
        </thead>
        <tbody>
          {items.map((l, i) => (
            <tr key={i}>
              <td>{i + 1}</td>
              <td>{l.name}{l.note && <div className="pb-sheet__note">{l.note}</div>}</td>
              <td>{l.hsn}</td><td className="r">{qtyText(l.qty)}</td><td>{l.uom}</td>
              {showTax && <td className="r">{money(l.rate)}</td>}
              {showTax && <td className="r">{Number(l.discount) ? (l.discount_type === "pct" ? `${qtyText(l.discount)}%` : money(l.discount)) : ""}</td>}
              {showTax && <td className="r">{qtyText(l.tax_rate)}</td>}
              {showTax && <td className="r">{money(l.taxable)}</td>}
              {showTax && <td className="r">{money(l.total)}</td>}
            </tr>
          ))}
          {charges.map((l, i) => (
            <tr key={`c${i}`} className="pb-sheet__charge">
              <td />{showTax ? <><td>{l.name}</td><td>{l.hsn}</td><td colSpan={4} /></> : <td colSpan={4}>{l.name}</td>}
              {showTax && <td className="r">{qtyText(l.tax_rate)}</td>}{showTax && <td className="r">{money(l.taxable)}</td>}{showTax && <td className="r">{money(l.total)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      {showTax && (
        <section className="pb-sheet__bottom">
          <div>
            {biz.settings.print.show_hsn_summary && (
              <table className="pb-sheet__tax">
                <thead><tr><th>HSN/SAC</th><th className="r">Rate</th><th className="r">Taxable</th>
                  {intra ? <><th className="r">CGST</th><th className="r">SGST</th></> : <th className="r">IGST</th>}<th className="r">Total tax</th></tr></thead>
                <tbody>
                  {doc.tax_summary.map((r, i) => (
                    <tr key={i}><td>{r.hsn}</td><td className="r">{r.rate}%</td><td className="r">{money(r.taxable)}</td>
                      {intra ? <><td className="r">{money(r.cgst)}</td><td className="r">{money(r.sgst)}</td></> : <td className="r">{money(r.igst)}</td>}
                      <td className="r">{money(r.total_tax)}</td></tr>
                  ))}
                </tbody>
              </table>
            )}
            <p><strong>Total in words:</strong> {doc.amount_in_words}</p>
            {doc.show_bank && biz.bank?.account_no && doc.side === "sale" && (
              <p className="pb-sheet__bank"><strong>Bank details:</strong> {biz.bank.account_name} · {biz.bank.bank_name} · A/c {biz.bank.account_no} · IFSC {biz.bank.ifsc}
                {biz.bank.branch ? ` · ${biz.bank.branch}` : ""}{biz.bank.upi ? ` · UPI ${biz.bank.upi}` : ""}</p>
            )}
          </div>
          <table className="pb-sheet__sum">
            <tbody>
              <tr><td>Taxable amount</td><td className="r">{money(doc.taxable)}</td></tr>
              {Number(doc.cgst) > 0 && <tr><td>CGST</td><td className="r">{money(doc.cgst)}</td></tr>}
              {Number(doc.sgst) > 0 && <tr><td>SGST</td><td className="r">{money(doc.sgst)}</td></tr>}
              {Number(doc.igst) > 0 && <tr><td>IGST</td><td className="r">{money(doc.igst)}</td></tr>}
              {Number(doc.cess) > 0 && <tr><td>Cess</td><td className="r">{money(doc.cess)}</td></tr>}
              {Number(doc.round_off) !== 0 && <tr><td>Round off</td><td className="r">{money(doc.round_off)}</td></tr>}
              <tr className="pb-sheet__grand"><td>Grand total</td><td className="r">{cur} {money(doc.grand_total)}</td></tr>
            </tbody>
          </table>
        </section>
      )}
      <footer className="pb-sheet__foot">
        <div>
          {doc.notes && <p>{doc.notes}</p>}
          {doc.terms.filter((t) => t.title || t.detail).map((t, i) => <p key={i}><strong>{t.title}</strong>{t.title && t.detail ? ": " : ""}{t.detail}</p>)}
        </div>
        <div className="pb-sheet__sign">
          <div>For {biz.legal_name || biz.name}</div>
          <div className="pb-sheet__signspace" />
          <div>{biz.settings.print.signatory || "Authorised Signatory"}</div>
        </div>
      </footer>
    </article>
  );
}

"""Create, update and read documents: numbering, GST computation, paid-on-bill payments and stock warnings."""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import err, fy_of, iso, money, qty, sid
from ..models import Business, Document, DocumentLine, Party, Payment, PaymentAllocation, Product, User
from . import doctypes, gst
from . import settings as S
from .gst import Z, dec, r2
from .words import amount_in_words


# ---------------------------------------------------------------- numbering
def next_seq(db: Session, b: Business, doc_type: str, note_side: str, fy: str, prefix: str) -> int:
    cur = db.scalar(select(func.max(Document.seq)).where(Document.business_id == b.id, Document.doc_type == doc_type,
                                                         Document.note_side == note_side, Document.fy == fy,
                                                         Document.prefix == prefix))
    return (cur or 0) + 1


def number_taken(db: Session, b: Business, doc_type: str, note_side: str, fy: str, number: str, party_id,  # noqa: ANN001
                 exclude: uuid.UUID | None) -> bool:
    q = select(Document.id).where(Document.business_id == b.id, Document.doc_type == doc_type,
                                  Document.note_side == note_side, Document.fy == fy, Document.number == number)
    if not doctypes.TYPES[doc_type].numbered_by_us or note_side == "purchase":
        q = q.where(Document.party_id == party_id)  # vendors' numbers repeat across vendors
    if exclude:
        q = q.where(Document.id != exclude)
    return db.scalar(q.limit(1)) is not None


def preview_number(db: Session, b: Business, doc_type: str, note_side: str, d: date) -> dict[str, Any]:
    st = S.get(b)
    prefix = st["prefixes"].get(doc_type, "")
    postfix = st["postfixes"].get(doc_type, "")
    seq = next_seq(db, b, doc_type, note_side, fy_of(d), prefix)
    return {"prefix": prefix, "seq": seq, "postfix": postfix, "number": f"{prefix}{seq}{postfix}", "fy": fy_of(d)}


# ---------------------------------------------------------------- party snapshot
def party_snapshot(p: Party) -> dict[str, Any]:
    addr = ", ".join(x for x in (p.address1, p.address2, p.landmark, p.city, gst.STATES.get(p.state_code, ""),
                                 p.pincode) if x)
    return {"name": p.name, "address": addr, "contact": p.contact_person, "phone": p.phone, "email": p.email,
            "gstin": p.gstin, "pan": p.pan, "state_code": p.state_code, "registration_type": p.registration_type}


# ---------------------------------------------------------------- save
def _line_in(raw: dict[str, Any], doc_taxed: bool) -> gst.LineIn:
    return gst.LineIn(qty=dec(raw.get("qty"), Decimal("1")), rate=dec(raw.get("rate")), discount=dec(raw.get("discount")),
                      discount_type=raw.get("discount_type") or "pct",
                      tax_rate=dec(raw.get("tax_rate")) if doc_taxed else Z,
                      cess_rate=dec(raw.get("cess_rate")) if doc_taxed else Z,
                      tax_category=raw.get("tax_category") or "taxable")


def save(db: Session, b: Business, user: User, data: dict[str, Any], doc: Document | None = None) -> Document:
    dt = data["doc_type"]
    if dt not in doctypes.TYPES:
        raise err(422, "invalid_doc_type", f"Unknown document type {dt}")
    t = doctypes.TYPES[dt]
    note_side = (data.get("note_side") or "sale") if dt in doctypes.NOTES else ""
    side = doctypes.side_of(dt, note_side)
    d: date = data["doc_date"]
    fy = fy_of(d)
    st = S.get(b)

    party = None
    snap = dict(data.get("party") or {})
    if data.get("party_id"):
        party = db.get(Party, uuid.UUID(str(data["party_id"])))
        if party is None or party.business_id != b.id:
            raise err(422, "invalid_party", "Customer / vendor not found")
        snap = {**party_snapshot(party), **{k: v for k, v in snap.items() if v not in (None, "")}}
    elif t.accounting and side == "purchase":
        raise err(422, "party_required", "Choose the vendor")
    if not (snap.get("name") or "").strip():
        raise err(422, "party_required", "Enter the customer / vendor name")
    if snap.get("gstin"):
        snap["gstin"] = snap["gstin"].strip().upper()
        if not gst.valid_gstin(snap["gstin"]):
            raise err(422, "invalid_gstin", f"GSTIN {snap['gstin']} is not valid")
        snap.setdefault("state_code", gst.state_of_gstin(snap["gstin"]))
        if snap.get("registration_type") in (None, "", "unregistered", "consumer"):
            snap["registration_type"] = "regular"

    invoice_type = data.get("invoice_type") or "regular"
    if invoice_type not in gst.INVOICE_TYPES:
        raise err(422, "invalid_invoice_type", "Unknown invoice type")
    pos = data.get("place_of_supply") or ""
    if invoice_type.startswith("export"):
        pos = "96"
    if not pos:
        pos = (snap.get("state_code") or b.state_code) if side == "sale" else b.state_code
    if pos not in gst.STATES:
        raise err(422, "invalid_place_of_supply", "Choose the place of supply")
    supplier_state = b.state_code if side == "sale" else (snap.get("state_code") or gst.state_of_gstin(snap.get("gstin", "")) or b.state_code)
    intra = gst.is_intra(supplier_state=supplier_state, place_of_supply=pos, invoice_type=invoice_type)
    charge_tax = t.taxed and gst.charges_tax(invoice_type)

    raw_lines = [ln for ln in (data.get("lines") or []) if (ln.get("name") or "").strip()]
    if not raw_lines:
        raise err(422, "no_lines", "Add at least one product or service")

    # numbering
    if t.numbered_by_us and note_side != "purchase":
        prefix = data.get("prefix") if data.get("prefix") is not None else st["prefixes"].get(dt, "")
        postfix = data.get("postfix") if data.get("postfix") is not None else st["postfixes"].get(dt, "")
        if doc is not None and doc.fy == fy and prefix == doc.prefix and not data.get("seq"):
            seq = doc.seq
        else:
            seq = int(data.get("seq") or 0) or next_seq(db, b, dt, note_side, fy, prefix)
        number = f"{prefix}{seq}{postfix}"
    else:
        number = (data.get("number") or "").strip()
        if not number:
            raise err(422, "number_required", "Enter the bill number printed on the vendor's bill")
        prefix, postfix = "", ""
        seq = doc.seq if doc is not None else next_seq(db, b, dt, note_side, fy, "")
    pid = party.id if party else None
    if number_taken(db, b, dt, note_side, fy, number, pid, doc.id if doc else None):
        raise err(409, "duplicate_number", f"{t.label} {number} already exists in {fy}")

    if doc is None:
        doc = Document(tenant_id=b.tenant_id, business_id=b.id, doc_type=dt, created_by=user.display_name or user.email)
        db.add(doc)
    else:
        doc.lines.clear()
        db.flush()

    due = data.get("due_date") if dt != "credit_note" else None  # a credit note is owed by us, it does not fall due
    if due is None and dt != "credit_note" and t.accounting and (data.get("payment_type") or "credit") == "credit":
        days = (party.due_days if party and party.due_days is not None else st.get("default_due_days")) or 0
        due = d + timedelta(days=int(days)) if days else None

    doc.note_side, doc.fy, doc.prefix, doc.seq, doc.postfix, doc.number = note_side, fy, prefix, seq, postfix, number
    doc.doc_date, doc.due_date, doc.party_id, doc.party = d, due, pid, snap
    doc.place_of_supply, doc.reverse_charge, doc.invoice_type = pos, bool(data.get("reverse_charge")), invoice_type
    doc.ship_to = data.get("ship_to") or {}
    doc.delivery_mode = data.get("delivery_mode") or ""
    doc.transport = data.get("transport") or {}
    doc.currency = (data.get("currency") or "INR").upper()
    doc.exchange_rate = dec(data.get("exchange_rate"), Decimal("1")) if doc.currency != "INR" else Decimal("1")
    doc.discount_mode = data.get("discount_mode") or st["discount_mode"]
    doc.payment_type = data.get("payment_type") or "credit"
    doc.show_bank = bool(data.get("show_bank", st["show_bank"]))
    doc.terms = data.get("terms") if data.get("terms") is not None else (b.terms or [])
    doc.notes, doc.remarks = data.get("notes") or "", data.get("remarks") or ""
    doc.status = data.get("status") or "final"
    if doc.status not in ("draft", "final"):
        raise err(422, "invalid_status", "Status must be draft or final")
    doc.ref_doc_id = uuid.UUID(str(data["ref_doc_id"])) if data.get("ref_doc_id") else None
    doc.against_number, doc.against_date = data.get("against_number") or "", data.get("against_date")
    doc.note_reason = data.get("note_reason") or ""
    if doc.ref_doc_id and not doc.against_number:
        ref = db.get(Document, doc.ref_doc_id)
        if ref is not None and ref.business_id == b.id and dt in doctypes.NOTES:
            doc.against_number, doc.against_date = ref.number, ref.doc_date

    tot = {"taxable": Z, "cgst": Z, "sgst": Z, "igst": Z, "cess": Z, "total": Z}
    for i, raw in enumerate(raw_lines):
        li = _line_in(raw, t.taxed)
        lt = gst.line_tax(li, intra=intra, charge_tax=charge_tax)
        prod_id = uuid.UUID(str(raw["product_id"])) if raw.get("product_id") else None
        if prod_id:
            prod = db.get(Product, prod_id)
            if prod is None or prod.business_id != b.id:
                raise err(422, "invalid_product", f"Product on line {i + 1} not found")
        doc.lines.append(DocumentLine(
            position=i, is_charge=bool(raw.get("is_charge")), product_id=prod_id, name=raw["name"].strip()[:300],
            note=raw.get("note") or "", hsn=(raw.get("hsn") or "").strip(), qty=li.qty, uom=raw.get("uom") or "",
            rate=li.rate, discount=li.discount, discount_type=li.discount_type, tax_category=li.tax_category,
            tax_rate=li.tax_rate, cess_rate=li.cess_rate, no_itc=bool(raw.get("no_itc")),
            taxable=lt.taxable, cgst=lt.cgst, sgst=lt.sgst, igst=lt.igst, cess=lt.cess, total=lt.total))
        for k in ("taxable", "cgst", "sgst", "igst", "cess", "total"):
            tot[k] += getattr(lt, k)
    doc.taxable, doc.cgst, doc.sgst, doc.igst, doc.cess = (tot[k] for k in ("taxable", "cgst", "sgst", "igst", "cess"))
    round_on = data.get("round_off", st["round_off"]) is not False
    doc.round_off, doc.grand_total = gst.round_total(tot["total"], round_on)
    db.flush()
    sync_paid_on_bill(db, b, doc, data)
    return doc


def sync_paid_on_bill(db: Session, b: Business, doc: Document, data: dict[str, Any]) -> None:
    """Cash / cheque / online bills are paid in full on the bill: keep one payment linked to the document."""
    existing = db.scalars(select(Payment).where(Payment.source_document_id == doc.id)).first()
    paid = doc.payment_type != "credit" and doc.status == "final" and doctypes.party_sign(doc.doc_type, doc.note_side) != 0
    from .banking import check_not_reconciled, record_changed, unlink  # local import: banking imports this module's neighbours

    # a reconciled payment is frozen (services/banking.check_not_reconciled): the bill cannot delete it or move its money
    before = (existing.pay_date, existing.amount, existing.bank_account_id) if existing is not None else None
    if not paid:
        if existing is not None:
            check_not_reconciled(db, existing.bank_account_id, f"payment:{existing.id}")
            unlink(db, "payment", existing.id)  # a statement line matched to it is open again
            db.delete(existing)
        return
    sign = doctypes.party_sign(doc.doc_type, doc.note_side)
    direction = "inward" if sign > 0 else "outward"
    if existing is None or existing.direction != direction:
        if existing is not None:
            check_not_reconciled(db, existing.bank_account_id, f"payment:{existing.id}")
            unlink(db, "payment", existing.id)
            db.delete(existing)
            db.flush()
        from .payments import next_payment_seq, payment_number  # local import: payments imports documents

        fy = fy_of(doc.doc_date)
        seq = next_payment_seq(db, b, direction, fy)
        existing = Payment(tenant_id=b.tenant_id, business_id=b.id, direction=direction, fy=fy, seq=seq,
                           number=payment_number(b, direction, seq), source_document_id=doc.id)
        db.add(existing)
    existing.pay_date, existing.party_id, existing.party_name = doc.doc_date, doc.party_id, doc.party.get("name", "")
    existing.amount = r2(doc.grand_total * doc.exchange_rate)
    existing.mode = {"cash": "cash", "cheque": "cheque", "online": "online"}.get(doc.payment_type, "cash")
    if data.get("bank_account_id"):  # by id or bank key
        from .banking import check_open, find_bank  # local import: banking imports this module's neighbours

        ba = find_bank(db, b, data["bank_account_id"])
        if ba is None:
            raise err(422, "invalid_bank", "Bank account not found")
        if ba.id != existing.bank_account_id:
            check_open(ba)
        existing.bank_account_id = ba.id
    if before is not None and existing.id is not None and before != (existing.pay_date, existing.amount, existing.bank_account_id):
        check_not_reconciled(db, before[2], f"payment:{existing.id}")
    existing.reference = data.get("payment_reference") or existing.reference or ""
    existing.note = f"Paid on {doctypes.TYPES[doc.doc_type].label} {doc.number}"
    existing.allocations.clear()
    db.flush()
    existing.allocations.append(PaymentAllocation(document_id=doc.id, amount=existing.amount))
    record_changed(db, "payment", existing.id)


# ---------------------------------------------------------------- money owed on a document
def settled_map(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, Decimal]:
    """Payments set against each document plus final notes raised against it (in INR)."""
    if not ids:
        return {}
    out: dict[uuid.UUID, Decimal] = {}
    for did, amt in db.execute(select(PaymentAllocation.document_id, func.sum(PaymentAllocation.amount))
                               .where(PaymentAllocation.document_id.in_(ids)).group_by(PaymentAllocation.document_id)):
        out[did] = out.get(did, Z) + dec(amt)
    for ref, total, rate in db.execute(select(Document.ref_doc_id, Document.grand_total, Document.exchange_rate)
                                       .where(Document.ref_doc_id.in_(ids), Document.doc_type == "credit_note",
                                              Document.status == "final")):
        out[ref] = out.get(ref, Z) + r2(dec(total) * dec(rate, Decimal("1")))
    return out


def inr_total(doc: Document) -> Decimal:
    return r2(doc.grand_total * (doc.exchange_rate or Decimal("1")))


def balance_due(doc: Document, settled: Decimal) -> Decimal:
    if doc.status != "final" or doctypes.party_sign(doc.doc_type, doc.note_side) == 0:
        return Z
    if doc.doc_type == "credit_note" and doc.ref_doc_id:
        return Z  # consumed by the invoice it was raised against
    return max(inr_total(doc) - settled, Z)


# ---------------------------------------------------------------- stock warnings
def stock_warnings(db: Session, b: Business, doc: Document) -> list[str]:
    if doc.status != "final" or doctypes.stock_sign(doc.doc_type, doc.note_side, doc.note_reason) >= 0:
        return []
    from .stock import on_hand, tracks_stock  # local import

    out = []
    seen: set[uuid.UUID] = set()
    for ln in doc.lines:
        if not ln.product_id or ln.product_id in seen:
            continue
        seen.add(ln.product_id)
        p = db.get(Product, ln.product_id)
        if p is None or not tracks_stock(p):
            continue
        have = on_hand(db, b, p.id)
        if have < 0:
            out.append(f"{p.name}: stock is now {qty(have)} {p.uom}")
    return out


# ---------------------------------------------------------------- output
def line_out(ln: DocumentLine) -> dict[str, Any]:
    return {"id": str(ln.id), "position": ln.position, "is_charge": ln.is_charge, "product_id": sid(ln.product_id),
            "name": ln.name, "note": ln.note, "hsn": ln.hsn, "qty": qty(ln.qty), "uom": ln.uom, "rate": f"{ln.rate.normalize():f}" if ln.rate else "0",
            "discount": money(ln.discount), "discount_type": ln.discount_type, "tax_category": ln.tax_category,
            "tax_rate": qty(ln.tax_rate), "cess_rate": qty(ln.cess_rate), "no_itc": ln.no_itc, "taxable": money(ln.taxable),
            "cgst": money(ln.cgst), "sgst": money(ln.sgst), "igst": money(ln.igst), "cess": money(ln.cess), "total": money(ln.total)}


def doc_out(doc: Document, settled: Decimal | None = None, *, full: bool = False) -> dict[str, Any]:
    t = doctypes.TYPES[doc.doc_type]
    o: dict[str, Any] = {
        "id": str(doc.id), "doc_type": doc.doc_type, "doc_label": t.label, "note_side": doc.note_side,
        "side": doctypes.side_of(doc.doc_type, doc.note_side), "fy": doc.fy, "number": doc.number,
        "doc_date": iso(doc.doc_date), "due_date": iso(doc.due_date), "party_id": sid(doc.party_id),
        "party_name": doc.party.get("name", ""), "party_gstin": doc.party.get("gstin", ""),
        "place_of_supply": doc.place_of_supply, "invoice_type": doc.invoice_type, "payment_type": doc.payment_type,
        "status": doc.status, "currency": doc.currency, "taxable": money(doc.taxable),
        "tax": money(doc.cgst + doc.sgst + doc.igst + doc.cess), "grand_total": money(doc.grand_total),
        "ref_doc_id": sid(doc.ref_doc_id),
    }
    if settled is not None:
        o["settled"] = money(settled)
        o["balance_due"] = money(balance_due(doc, settled))
    if full:
        o.update({
            "prefix": doc.prefix, "seq": doc.seq, "postfix": doc.postfix, "party": doc.party,
            "reverse_charge": doc.reverse_charge, "ship_to": doc.ship_to, "delivery_mode": doc.delivery_mode,
            "transport": doc.transport, "exchange_rate": str(doc.exchange_rate), "discount_mode": doc.discount_mode,
            "show_bank": doc.show_bank, "terms": doc.terms, "notes": doc.notes, "remarks": doc.remarks,
            "against_number": doc.against_number, "against_date": iso(doc.against_date), "note_reason": doc.note_reason,
            "cgst": money(doc.cgst), "sgst": money(doc.sgst), "igst": money(doc.igst), "cess": money(doc.cess),
            "round_off": money(doc.round_off), "amount_in_words": amount_in_words(doc.grand_total, doc.currency),
            "created_by": doc.created_by, "created_at": iso(doc.created_at), "updated_at": iso(doc.updated_at),
            "lines": [line_out(ln) for ln in doc.lines], "converts_to": list(t.converts_to),
            "tax_summary": tax_summary(doc),
        })
    return o


def tax_summary(doc: Document) -> list[dict[str, Any]]:
    """HSN-wise tax table printed under the items."""
    rows: dict[tuple[str, str], dict[str, Decimal]] = {}
    for ln in doc.lines:
        k = (ln.hsn or "-", qty(ln.tax_rate) or "0")
        r = rows.setdefault(k, {"taxable": Z, "cgst": Z, "sgst": Z, "igst": Z, "cess": Z})
        for f in r:
            r[f] += getattr(ln, f)
    return [{"hsn": k[0], "rate": k[1], **{f: money(v) for f, v in r.items()},
             "total_tax": money(r["cgst"] + r["sgst"] + r["igst"] + r["cess"])} for k, r in sorted(rows.items())]

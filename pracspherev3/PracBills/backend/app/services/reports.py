"""Registers, outstanding, ledgers, profit and loss, stock, daybook and the dashboard.

Every report returns the same shape so one screen can show any of them:
{"key", "title", "columns": [{"key", "label", "type"}], "rows": [...], "totals": {...}, "notes": [...]}
Column types: text, date, money, qty, pct, link. Money values are strings with two decimals.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import iso, money, qty
from ..models import (Account, BankAccount, BankEntry, Business, Category, Document, DocumentLine, Expense, Journal,
                      JournalLine, Manufacture, OtherIncome, Party, Payment, Product)
from . import doctypes, stock
from .documents import balance_due, inr_total, settled_map
from .gst import STATES, Z, itc_claimable, r2
from .payments import opening_due


def col(key: str, label: str, typ: str = "text") -> dict[str, str]:
    return {"key": key, "label": label, "type": typ}


def report(key: str, title: str, columns: list[dict], rows: list[dict], total_keys: tuple[str, ...] = (),
           notes: list[str] | None = None) -> dict[str, Any]:
    totals: dict[str, str] = {}
    for k in total_keys:
        totals[k] = money(sum((Decimal(str(r.get(k) or 0)) for r in rows), Z))
    return {"key": key, "title": title, "columns": columns, "rows": rows, "totals": totals, "notes": notes or []}


def docs_in(db: Session, b: Business, types: tuple[str, ...], d1: date, d2: date, *, status: str | None = "final",
            party_id: uuid.UUID | None = None, note_side: str | None = None) -> list[Document]:
    q = select(Document).where(Document.business_id == b.id, Document.doc_type.in_(types),
                               Document.doc_date >= d1, Document.doc_date <= d2)
    if status:
        q = q.where(Document.status == status)
    if party_id:
        q = q.where(Document.party_id == party_id)
    if note_side is not None:
        q = q.where(Document.note_side == note_side)
    return list(db.scalars(q.order_by(Document.doc_date, Document.seq)))


def _side_docs(db: Session, b: Business, side: str, d1: date, d2: date, party_id=None) -> list[Document]:  # noqa: ANN001
    docs = docs_in(db, b, doctypes.ACCOUNTING, d1, d2, party_id=party_id)
    return [d for d in docs if doctypes.side_of(d.doc_type, d.note_side) == side]


def _signed(d: Document, v: Decimal) -> Decimal:
    """Credit notes reduce the register they sit in."""
    return -v if d.doc_type == "credit_note" else v


# ---------------------------------------------------------------- registers
def register(db: Session, b: Business, side: str, d1: date, d2: date, party_id=None) -> dict[str, Any]:  # noqa: ANN001
    docs = _side_docs(db, b, side, d1, d2, party_id)
    settled = settled_map(db, [d.id for d in docs])
    rows = []
    for d in docs:
        rate = d.exchange_rate or Decimal("1")
        rows.append({"id": str(d.id), "doc_type": d.doc_type, "date": iso(d.doc_date), "number": d.number,
                     "type": doctypes.TYPES[d.doc_type].label, "party": d.party.get("name", ""),
                     "gstin": d.party.get("gstin", ""), "pos": STATES.get(d.place_of_supply, d.place_of_supply),
                     "taxable": money(_signed(d, r2(d.taxable * rate))), "cgst": money(_signed(d, d.cgst)),
                     "sgst": money(_signed(d, d.sgst)), "igst": money(_signed(d, r2(d.igst * rate))),
                     "cess": money(_signed(d, d.cess)), "total": money(_signed(d, inr_total(d))),
                     "due": money(balance_due(d, settled.get(d.id, Z)))})
    cols = [col("date", "Date", "date"), col("number", "Number", "link"), col("type", "Type"), col("party", "Party"),
            col("gstin", "GSTIN"), col("pos", "Place of supply"), col("taxable", "Taxable", "money"),
            col("cgst", "CGST", "money"), col("sgst", "SGST", "money"), col("igst", "IGST", "money"),
            col("cess", "Cess", "money"), col("total", "Total", "money"), col("due", "Balance due", "money")]
    title = "Sales register" if side == "sale" else "Purchase register"
    return report(side, title, cols, rows, ("taxable", "cgst", "sgst", "igst", "cess", "total", "due"))


def product_register(db: Session, b: Business, side: str | None, d1: date, d2: date, types: tuple[str, ...] | None = None,
                     *, items_only: bool = False) -> dict[str, Any]:
    """Quantity and value by product (sale / purchase side, or the given non-accounting types). `items_only` leaves out
    additional charges (freight, packing ...), as the dashboard's best sellers do."""
    docs = docs_in(db, b, types or doctypes.ACCOUNTING, d1, d2)
    if side:
        docs = [d for d in docs if doctypes.side_of(d.doc_type, d.note_side) == side]
    agg: dict[str, dict[str, Any]] = {}
    for d in docs:
        sign = -1 if d.doc_type == "credit_note" else 1
        rate = d.exchange_rate or Decimal("1")
        for ln in d.lines:
            if items_only and ln.is_charge:
                continue
            k = str(ln.product_id or ln.name.lower())
            r = agg.setdefault(k, {"product": ln.name, "hsn": ln.hsn, "uom": ln.uom, "qty": Z, "taxable": Z, "tax": Z,
                                   "total": Z, "docs": 0})
            r["qty"] += sign * ln.qty
            r["taxable"] += sign * r2(ln.taxable * rate)
            r["tax"] += sign * (ln.cgst + ln.sgst + r2(ln.igst * rate) + ln.cess)
            r["total"] += sign * r2(ln.total * rate)
            r["docs"] += 1
    rows = [{**r, "qty": qty(r["qty"]), "taxable": money(r["taxable"]), "tax": money(r["tax"]), "total": money(r["total"]),
             "avg_rate": money(r["taxable"] / r["qty"]) if r["qty"] else None}
            for r in sorted(agg.values(), key=lambda x: -x["total"])]
    cols = [col("product", "Product / service"), col("hsn", "HSN/SAC"), col("uom", "UOM"), col("qty", "Qty", "qty"),
            col("avg_rate", "Avg rate", "money"), col("taxable", "Taxable", "money"), col("tax", "Tax", "money"),
            col("total", "Total", "money"), col("docs", "Lines")]
    title = {"sale": "Sales product report", "purchase": "Purchase product report"}.get(side or "", "Other document product report")
    return report(f"{side or 'other'}_products", title, cols, rows, ("taxable", "tax", "total"))


def other_documents(db: Session, b: Business, d1: date, d2: date, doc_type: str | None) -> dict[str, Any]:
    types = (doc_type,) if doc_type else tuple(k for k, t in doctypes.TYPES.items() if not t.accounting)
    docs = docs_in(db, b, types, d1, d2, status=None)
    rows = [{"id": str(d.id), "doc_type": d.doc_type, "date": iso(d.doc_date), "number": d.number,
             "type": doctypes.TYPES[d.doc_type].label, "party": d.party.get("name", ""), "status": d.status,
             "taxable": money(d.taxable), "total": money(d.grand_total)} for d in docs]
    cols = [col("date", "Date", "date"), col("number", "Number", "link"), col("type", "Type"), col("party", "Party"),
            col("status", "Status", "status"), col("taxable", "Taxable", "money"), col("total", "Total", "money")]
    return report("other_documents", "Other documents", cols, rows, ("taxable", "total"))


# ---------------------------------------------------------------- outstanding
def _age_bucket(days: int) -> str:
    if days <= 0:
        return "current"
    if days <= 15:
        return "d1_15"
    if days <= 30:
        return "d16_30"
    return "d30_plus"


def outstanding(db: Session, b: Business, side: str, as_of: date, party_id=None) -> dict[str, Any]:  # noqa: ANN001
    """Open bills on one side with ageing from the due date (or bill date when there is none)."""
    want = +1 if side == "sale" else -1
    docs = [d for d in docs_in(db, b, doctypes.ACCOUNTING, date(1900, 1, 1), as_of, party_id=party_id)
            if doctypes.party_sign(d.doc_type, d.note_side) == want]
    settled = settled_map(db, [d.id for d in docs])
    rows = []
    for d in docs:
        due = balance_due(d, settled.get(d.id, Z))
        if due <= 0:
            continue
        days = (as_of - (d.due_date or d.doc_date)).days
        rows.append({"id": str(d.id), "doc_type": d.doc_type, "date": iso(d.doc_date), "number": d.number,
                     "party": d.party.get("name", ""), "party_id": str(d.party_id) if d.party_id else None,
                     "due_date": iso(d.due_date), "total": money(inr_total(d)), "settled": money(settled.get(d.id, Z)),
                     "due": money(due), "overdue_days": max(days, 0), "bucket": _age_bucket(days)})
    # Opening balances on this side that payments have not settled yet (same figures as the party list and ledger).
    pq = select(Party).where(Party.business_id == b.id, Party.opening_type == ("dr" if side == "sale" else "cr"),
                             Party.opening_balance > 0)
    if party_id:
        pq = pq.where(Party.id == party_id)
    for p in db.scalars(pq.order_by(Party.name)):
        due = opening_due(db, b, p, "inward" if side == "sale" else "outward")
        if due <= 0:
            continue
        since = p.created_at.date() if p.created_at else as_of
        days = (as_of - since).days
        rows.insert(0, {"id": None, "doc_type": "opening", "date": None, "number": "Opening balance", "party": p.name,
                        "party_id": str(p.id), "due_date": None, "total": money(p.opening_balance),
                        "settled": money(p.opening_balance - due), "due": money(due), "overdue_days": max(days, 0),
                        "bucket": _age_bucket(days)})
    cols = [col("date", "Date", "date"), col("number", "Number", "link"), col("party", "Party"),
            col("due_date", "Due date", "date"), col("total", "Bill amount", "money"), col("settled", "Settled", "money"),
            col("due", "Balance due", "money"), col("overdue_days", "Overdue days")]
    out = report(f"{side}_outstanding", "Sales outstanding" if side == "sale" else "Purchase outstanding", cols, rows,
                 ("total", "settled", "due"))
    ageing = defaultdict(lambda: Z)
    for r in rows:
        ageing[r["bucket"]] += Decimal(r["due"])
    out["ageing"] = {k: money(ageing[k]) for k in ("current", "d1_15", "d16_30", "d30_plus")}
    return out


# ---------------------------------------------------------------- party ledger and balances
def _party_entries(db: Session, b: Business, party: Party, upto: date) -> list[dict[str, Any]]:
    out = []
    ob = party.opening_balance if party.opening_type == "dr" else -party.opening_balance
    if ob:
        out.append({"date": date(1900, 1, 1), "kind": "opening", "label": "Opening balance", "number": "", "amount": ob, "id": None})
    for d in docs_in(db, b, doctypes.ACCOUNTING, date(1900, 1, 1), upto, party_id=party.id):
        s = doctypes.party_sign(d.doc_type, d.note_side)
        if s:
            out.append({"date": d.doc_date, "kind": d.doc_type, "label": doctypes.TYPES[d.doc_type].label,
                        "number": d.number, "amount": s * inr_total(d), "id": str(d.id)})
    for p in db.scalars(select(Payment).where(Payment.business_id == b.id, Payment.party_id == party.id,
                                              Payment.pay_date <= upto)):
        s = -1 if p.direction == "inward" else +1
        out.append({"date": p.pay_date, "kind": f"payment_{p.direction}",
                    "label": "Payment received" if p.direction == "inward" else "Payment made", "number": p.number,
                    "amount": s * p.amount, "id": str(p.id)})
        if p.discount:
            out.append({"date": p.pay_date, "kind": "discount", "label": "Settlement discount", "number": p.number,
                        "amount": s * p.discount, "id": str(p.id)})
    # manual journal lines that name this party on Accounts Receivable / Payable
    jq = (select(Journal, JournalLine).join(JournalLine, JournalLine.journal_id == Journal.id)
          .join(Account, Account.id == JournalLine.account_id)
          .where(Journal.business_id == b.id, Journal.status == "published", Journal.journal_date <= upto,
                 JournalLine.party_id == party.id, Account.account_type.in_(("accounts_receivable", "accounts_payable"))))
    for j, ln in db.execute(jq):
        out.append({"date": j.journal_date, "kind": "journal", "label": "Journal", "number": j.number,
                    "amount": ln.debit - ln.credit, "id": str(j.id)})
    out.sort(key=lambda e: (e["date"], 0 if e["kind"] == "opening" else 1))
    return out


def party_balance(db: Session, b: Business, party: Party, upto: date) -> Decimal:
    return sum((e["amount"] for e in _party_entries(db, b, party, upto)), Z)


def party_ledger(db: Session, b: Business, party: Party, d1: date, d2: date) -> dict[str, Any]:
    entries = _party_entries(db, b, party, d2)
    opening = sum((e["amount"] for e in entries if e["date"] < d1), Z)
    rows = [{"date": None, "particulars": "Opening balance", "number": "", "debit": money(opening) if opening > 0 else None,
             "credit": money(-opening) if opening < 0 else None, "balance": _drcr(opening)}]
    bal = opening
    dr = cr = Z
    for e in entries:
        if e["date"] < d1:
            continue
        bal += e["amount"]
        dr += max(e["amount"], Z)
        cr += max(-e["amount"], Z)
        rows.append({"date": iso(e["date"]), "particulars": e["label"], "number": e["number"], "kind": e["kind"],
                     "id": e["id"], "debit": money(e["amount"]) if e["amount"] > 0 else None,
                     "credit": money(-e["amount"]) if e["amount"] < 0 else None, "balance": _drcr(bal)})
    cols = [col("date", "Date", "date"), col("particulars", "Particulars"), col("number", "Number", "link"),
            col("debit", "Debit", "money"), col("credit", "Credit", "money"), col("balance", "Balance", "drcr")]
    out = report("ledger", f"Ledger: {party.name}", cols, rows)
    out["totals"] = {"debit": money(dr), "credit": money(cr), "balance": _drcr(bal)}
    out["closing"] = money(bal)
    return out


def _drcr(v: Decimal) -> str:
    return f"{money(abs(v))} {'Dr' if v >= 0 else 'Cr'}"


def company_outstanding(db: Session, b: Business, as_of: date) -> dict[str, Any]:
    rows = []
    for p in db.scalars(select(Party).where(Party.business_id == b.id).order_by(Party.name)):
        bal = party_balance(db, b, p, as_of)
        if bal == 0:
            continue
        rows.append({"party_id": str(p.id), "party": p.name, "kind": p.kind, "phone": p.phone,
                     "receivable": money(bal) if bal > 0 else None, "payable": money(-bal) if bal < 0 else None})
    cols = [col("party", "Party"), col("kind", "Type"), col("phone", "Phone"), col("receivable", "Receivable", "money"),
            col("payable", "Payable", "money")]
    return report("company_outstanding", "Company outstanding", cols, rows, ("receivable", "payable"))


# ---------------------------------------------------------------- payments, expenses, income
def payments_report(db: Session, b: Business, direction: str, d1: date, d2: date) -> dict[str, Any]:
    ps = db.scalars(select(Payment).where(Payment.business_id == b.id, Payment.direction == direction,
                                          Payment.pay_date >= d1, Payment.pay_date <= d2).order_by(Payment.pay_date, Payment.seq))
    rows = [{"id": str(p.id), "date": iso(p.pay_date), "number": p.number, "party": p.party_name, "mode": p.mode,
             "reference": p.reference, "amount": money(p.amount), "discount": money(p.discount)} for p in ps]
    cols = [col("date", "Date", "date"), col("number", "Number"), col("party", "Party"), col("mode", "Mode"),
            col("reference", "Reference"), col("amount", "Amount", "money"), col("discount", "Discount", "money")]
    return report(f"{direction}_payments", "Inward payments" if direction == "inward" else "Outward payments", cols, rows,
                  ("amount", "discount"))


def expenses_report(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    cats = {c.id: c.name for c in db.scalars(select(Category).where(Category.business_id == b.id))}
    es = db.scalars(select(Expense).where(Expense.business_id == b.id, Expense.expense_date >= d1, Expense.expense_date <= d2)
                    .order_by(Expense.expense_date, Expense.seq))
    rows = [{"id": str(e.id), "date": iso(e.expense_date), "number": e.number, "category": cats.get(e.category_id, ""),
             "payee": e.payee, "mode": e.mode, "taxable": money(e.taxable), "gst": money(e.cgst + e.sgst + e.igst),
             "total": money(e.total), "itc": "Yes" if itc_claimable(e) and (e.cgst + e.sgst + e.igst) else "No"} for e in es]
    cols = [col("date", "Date", "date"), col("number", "Number"), col("category", "Category"), col("payee", "Paid to"),
            col("mode", "Mode"), col("taxable", "Amount", "money"), col("gst", "GST", "money"), col("total", "Total", "money"),
            col("itc", "ITC")]
    return report("expenses", "Daily expenses", cols, rows, ("taxable", "gst", "total"))


def income_report(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    cats = {c.id: c.name for c in db.scalars(select(Category).where(Category.business_id == b.id))}
    xs = db.scalars(select(OtherIncome).where(OtherIncome.business_id == b.id, OtherIncome.income_date >= d1,
                                              OtherIncome.income_date <= d2).order_by(OtherIncome.income_date, OtherIncome.seq))
    rows = [{"id": str(x.id), "date": iso(x.income_date), "number": x.number, "category": cats.get(x.category_id, ""),
             "from": x.received_from, "mode": x.mode, "amount": money(x.amount)} for x in xs]
    cols = [col("date", "Date", "date"), col("number", "Number"), col("category", "Category"), col("from", "Received from"),
            col("mode", "Mode"), col("amount", "Amount", "money")]
    return report("other_income", "Other income", cols, rows, ("amount",))


# ---------------------------------------------------------------- profit and loss (FIFO)
def _sale_lines(db: Session, b: Business, d1: date, d2: date) -> list[tuple[Document, DocumentLine, int]]:
    out = []
    for d in docs_in(db, b, doctypes.ACCOUNTING, d1, d2):
        s = doctypes.revenue_sign(d.doc_type, d.note_side)
        if s:
            out.extend((d, ln, s) for ln in d.lines)
    return out


def _profit_rows(db: Session, b: Business, d1: date, d2: date) -> list[dict[str, Any]]:
    fifo = stock.run(db, b, d2)
    returned = {mv.line_id: v for mv, v in fifo.ledger if mv.line_id and mv.qty > 0}
    rows = []
    for d, ln, s in _sale_lines(db, b, d1, d2):
        rate = d.exchange_rate or Decimal("1")
        revenue = s * r2(ln.taxable * rate)
        if s < 0:  # a sales return puts the goods back at the cost they went out at; other notes carry no cost
            cost = -returned.get(ln.id, Z)
        else:
            cost = fifo.line_cost.get(ln.id, Z)
        rows.append({"doc": d, "line": ln, "revenue": revenue, "cost": cost})
    return rows


def profit_loss(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    rows = _profit_rows(db, b, d1, d2)
    sales = sum((r["revenue"] for r in rows), Z)
    cogs = sum((r["cost"] for r in rows), Z)
    exp_rows = db.scalars(select(Expense).where(Expense.business_id == b.id, Expense.expense_date >= d1, Expense.expense_date <= d2))
    expenses = Z
    for e in exp_rows:
        expenses += e.taxable + (Z if itc_claimable(e) else e.cgst + e.sgst + e.igst)
    income = sum((x.amount for x in db.scalars(select(OtherIncome).where(
        OtherIncome.business_id == b.id, OtherIncome.income_date >= d1, OtherIncome.income_date <= d2))), Z)
    purchases = Z
    for d in docs_in(db, b, doctypes.ACCOUNTING, d1, d2):
        ps = doctypes.purchase_sign(d.doc_type, d.note_side)
        if ps:
            purchases += ps * r2(d.taxable * (d.exchange_rate or Decimal("1")))
    gross = sales - cogs
    net = gross - expenses + income
    lines = [("Sales (net of returns and notes)", sales), ("Cost of goods sold (FIFO)", -cogs), ("Gross profit", gross),
             ("Expenses", -expenses), ("Other income", income), ("Net profit", net)]
    out = report("profit_loss", "Profit & loss", [col("particulars", "Particulars"), col("amount", "Amount", "money")],
                 [{"particulars": k, "amount": money(v), "strong": k in ("Gross profit", "Net profit")} for k, v in lines],
                 notes=["Stock is valued first-in first-out. Purchases in the period: " + money(purchases) + " (taxable value).",
                        "Expenses are counted without GST only when the GST is claimable as input credit (marked claimable and the payee's GSTIN entered)."])
    out["summary"] = {"sales": money(sales), "cogs": money(cogs), "gross": money(gross), "expenses": money(expenses),
                      "income": money(income), "net": money(net), "purchases": money(purchases)}
    return out


def profit_by(db: Session, b: Business, d1: date, d2: date, by: str) -> dict[str, Any]:
    """Profit by bill, product, customer or day."""
    agg: dict[str, dict[str, Any]] = {}
    for r in _profit_rows(db, b, d1, d2):
        d, ln = r["doc"], r["line"]
        if by == "invoice":
            k, label, extra = str(d.id), d.number, {"id": str(d.id), "doc_type": d.doc_type, "date": iso(d.doc_date),
                                                    "party": d.party.get("name", "")}
        elif by == "product":
            k, label, extra = str(ln.product_id or ln.name.lower()), ln.name, {"hsn": ln.hsn}
        elif by == "customer":
            k, label, extra = str(d.party_id or d.party.get("name", "")), d.party.get("name", ""), {}
        else:
            k, label, extra = iso(d.doc_date), iso(d.doc_date), {}
        a = agg.setdefault(k, {"label": label, **extra, "qty": Z, "revenue": Z, "cost": Z})
        a["qty"] += (1 if r["revenue"] >= 0 else -1) * ln.qty
        a["revenue"] += r["revenue"]
        a["cost"] += r["cost"]
    rows = []
    for a in agg.values():
        profit = a["revenue"] - a["cost"]
        rows.append({**a, "qty": qty(a["qty"]), "revenue": money(a["revenue"]), "cost": money(a["cost"]),
                     "profit": money(profit), "margin": f"{(profit * 100 / a['revenue']).quantize(Decimal('0.01'))}" if a["revenue"] else None})
    if by == "day":
        rows.sort(key=lambda x: x["label"])
    elif by != "invoice":
        rows.sort(key=lambda x: -Decimal(x["profit"]))
    first = {"invoice": [col("date", "Date", "date"), col("label", "Invoice", "link"), col("party", "Customer")],
             "product": [col("label", "Product / service"), col("hsn", "HSN/SAC"), col("qty", "Qty", "qty")],
             "customer": [col("label", "Customer")], "day": [col("label", "Date", "date")]}[by]
    cols = first + [col("revenue", "Sales", "money"), col("cost", "Cost", "money"), col("profit", "Profit", "money"),
                    col("margin", "Margin %", "pct")]
    titles = {"invoice": "Bill wise profit & loss", "product": "Product wise profit & loss",
              "customer": "Customer wise profit & loss", "day": "Day wise profit & loss"}
    return report(f"profit_{by}", titles[by], cols, rows, ("revenue", "cost", "profit"))


# ---------------------------------------------------------------- stock
def stock_report(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    fifo = stock.run(db, b, d2)
    open_q: dict[uuid.UUID, Decimal] = defaultdict(lambda: Z)
    open_v: dict[uuid.UUID, Decimal] = defaultdict(lambda: Z)
    in_q: dict[uuid.UUID, Decimal] = defaultdict(lambda: Z)
    out_q: dict[uuid.UUID, Decimal] = defaultdict(lambda: Z)
    for mv, v in fifo.ledger:
        if mv.d < d1:
            open_q[mv.product_id] += mv.qty
            open_v[mv.product_id] += v
        elif mv.qty > 0:
            in_q[mv.product_id] += mv.qty
        else:
            out_q[mv.product_id] += -mv.qty
    rows = []
    for pid, p in sorted(fifo.products.items(), key=lambda kv: kv[1].name.lower()):
        st = fifo.states[pid]
        rows.append({"product_id": str(pid), "product": p.name, "uom": p.uom, "opening": qty(open_q[pid]),
                     "opening_value": money(open_v[pid]), "inward": qty(in_q[pid]), "outward": qty(out_q[pid]),
                     "closing": qty(st.qty()), "closing_value": money(st.value()),
                     "low_stock_alert": qty(p.low_stock_alert) if p.low_stock_alert is not None else None})
    cols = [col("product", "Product"), col("uom", "UOM"), col("opening", "Opening", "qty"),
            col("opening_value", "Opening value", "money"), col("inward", "Inward", "qty"), col("outward", "Outward", "qty"),
            col("closing", "Closing", "qty"), col("closing_value", "Closing value (FIFO)", "money")]
    return report("stock", "Stock report", cols, rows, ("opening_value", "closing_value"))


def product_stock_moves(db: Session, b: Business, product_id: uuid.UUID, d1: date, d2: date) -> dict[str, Any]:
    fifo = stock.run(db, b, d2)
    bal = Z
    rows = []
    opening = sum((mv.qty for mv, _ in fifo.ledger if mv.product_id == product_id and mv.d < d1), Z)
    bal = opening
    rows.append({"date": None, "particulars": "Opening", "inward": None, "outward": None, "balance": qty(opening)})
    for mv, v in fifo.ledger:
        if mv.product_id != product_id or mv.d < d1:
            continue
        bal += mv.qty
        rows.append({"date": iso(mv.d) if mv.d.year > 1900 else None, "particulars": mv.ref, "kind": mv.kind,
                     "inward": qty(mv.qty) if mv.qty > 0 else None, "outward": qty(-mv.qty) if mv.qty < 0 else None,
                     "value": money(v), "balance": qty(bal)})
    cols = [col("date", "Date", "date"), col("particulars", "Particulars"), col("inward", "In", "qty"),
            col("outward", "Out", "qty"), col("value", "Value", "money"), col("balance", "Balance", "qty")]
    return report("product_moves", "Stock movements", cols, rows)


def manufacture_report(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    fifo = stock.run(db, b, d2)
    names = {p.id: p.name for p in db.scalars(select(Product).where(Product.business_id == b.id))}
    value_by_mfg: dict[str, Decimal] = defaultdict(lambda: Z)
    for mv, v in fifo.ledger:
        if mv.kind == "manufactured":
            value_by_mfg[mv.ref_id] += v
    ms = db.scalars(select(Manufacture).where(Manufacture.business_id == b.id, Manufacture.mfg_date >= d1,
                                              Manufacture.mfg_date <= d2).order_by(Manufacture.mfg_date, Manufacture.seq))
    rows = []
    for m in ms:
        cost = value_by_mfg.get(str(m.id), Z)
        rows.append({"id": str(m.id), "date": iso(m.mfg_date), "number": m.number, "product": names.get(m.product_id, ""),
                     "qty": qty(m.qty), "components": ", ".join(f"{names.get(uuid.UUID(str(c['product_id'])), '?')} x {c['qty']}"
                                                                for c in m.components or []),
                     "cost": money(cost), "unit_cost": money(cost / m.qty) if m.qty else None})
    cols = [col("date", "Date", "date"), col("number", "Number"), col("product", "Product"), col("qty", "Qty", "qty"),
            col("components", "Components used"), col("cost", "Cost", "money"), col("unit_cost", "Unit cost", "money")]
    return report("manufacture", "Manufacture report", cols, rows, ("cost",))


def product_master(db: Session, b: Business) -> dict[str, Any]:
    summary = {s["product"].id: s for s in stock.summary(db, b)}
    rows = []
    for p in db.scalars(select(Product).where(Product.business_id == b.id).order_by(Product.name)):
        s = summary.get(p.id)
        rows.append({"product": p.name, "type": p.item_type, "hsn": p.hsn, "uom": p.uom, "tax_rate": qty(p.tax_rate),
                     "sell_price": money(p.sell_price), "purchase_price": money(p.purchase_price),
                     "stock": qty(s["qty"]) if s else None, "enabled": "Yes" if p.enabled else "No"})
    cols = [col("product", "Name"), col("type", "Type"), col("hsn", "HSN/SAC"), col("uom", "UOM"), col("tax_rate", "GST %"),
            col("sell_price", "Sell price", "money"), col("purchase_price", "Purchase price", "money"),
            col("stock", "Stock", "qty"), col("enabled", "Enabled")]
    return report("products", "Product report", cols, rows)


# ---------------------------------------------------------------- daybook and bank ledger
def daybook(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    rows = []
    for d in docs_in(db, b, doctypes.ACCOUNTING, d1, d2):
        s = doctypes.party_sign(d.doc_type, d.note_side)
        rows.append({"date": iso(d.doc_date), "type": doctypes.TYPES[d.doc_type].label + (" (vendor)" if d.note_side == "purchase" else ""),
                     "number": d.number, "id": str(d.id), "doc_type": d.doc_type, "party": d.party.get("name", ""),
                     "debit": money(inr_total(d)) if s > 0 else None, "credit": money(inr_total(d)) if s < 0 else None})
    for p in db.scalars(select(Payment).where(Payment.business_id == b.id, Payment.pay_date >= d1, Payment.pay_date <= d2)):
        rows.append({"date": iso(p.pay_date), "type": "Inward payment" if p.direction == "inward" else "Outward payment",
                     "number": p.number, "party": p.party_name, "debit": money(p.amount) if p.direction == "outward" else None,
                     "credit": money(p.amount) if p.direction == "inward" else None})
    for e in db.scalars(select(Expense).where(Expense.business_id == b.id, Expense.expense_date >= d1, Expense.expense_date <= d2)):
        rows.append({"date": iso(e.expense_date), "type": "Expense", "number": e.number, "party": e.payee,
                     "debit": money(e.total), "credit": None})
    for x in db.scalars(select(OtherIncome).where(OtherIncome.business_id == b.id, OtherIncome.income_date >= d1,
                                                  OtherIncome.income_date <= d2)):
        rows.append({"date": iso(x.income_date), "type": "Other income", "number": x.number, "party": x.received_from,
                     "debit": None, "credit": money(x.amount)})
    names = {a.id: a.name for a in db.scalars(select(Account).where(Account.business_id == b.id))}
    for j in db.scalars(select(Journal).where(Journal.business_id == b.id, Journal.status == "published",
                                              Journal.journal_date >= d1, Journal.journal_date <= d2)):
        dr = next((names.get(ln.account_id, "") for ln in j.lines if ln.debit), "")
        cr = next((names.get(ln.account_id, "") for ln in j.lines if ln.credit), "")
        rows.append({"date": iso(j.journal_date), "type": j.voucher_type or "Journal", "number": j.number, "id": str(j.id),
                     "href": f"/accountant/journals/{j.id}", "party": f"{dr} / {cr}", "narration": j.notes,
                     "debit": money(j.total), "credit": money(j.total)})
    rows.sort(key=lambda r: (r["date"], r["type"], r["number"]))
    cols = [col("date", "Date", "date"), col("type", "Type"), col("number", "Number", "link"), col("party", "Party"),
            col("debit", "Debit", "money"), col("credit", "Credit", "money")]
    return report("daybook", "Daybook", cols, rows, ("debit", "credit"))


def bank_ledger(db: Session, b: Business, acct: BankAccount, d1: date, d2: date) -> dict[str, Any]:
    """Every transaction through a bank account (services/banking.book_transactions), with a running balance."""
    from .banking import book_transactions  # local import: banking uses this module's neighbours
    txns = book_transactions(db, b, acct, d2)
    bal = sum((t.amount for t in txns if t.d < d1), Z)
    rows = [{"date": None, "particulars": "Opening balance", "number": "", "deposit": None, "withdrawal": None,
             "balance": money(bal)}]
    for t in txns:
        if t.d < d1:
            continue
        bal += t.amount
        rows.append({"date": iso(t.d), "particulars": t.label + (f": {t.party}" if t.party else "") + (f" ({t.note})" if t.note else ""),
                     "number": t.number, "key": t.key, "deposit": money(t.amount) if t.amount > 0 else None,
                     "withdrawal": money(-t.amount) if t.amount < 0 else None, "balance": money(bal)})
    cols = [col("date", "Date", "date"), col("particulars", "Particulars"), col("number", "Reference"),
            col("deposit", "Deposit", "money"), col("withdrawal", "Withdrawal", "money"), col("balance", "Balance", "money")]
    out = report("bank_ledger", f"Bank ledger: {acct.name}", cols, rows, ("deposit", "withdrawal"))
    out["closing"] = money(bal)
    return out


# ---------------------------------------------------------------- dashboard
def dashboard_totals(db: Session, b: Business, d1: date, d2: date) -> dict[str, Any]:
    """The money cards alone (sale, purchase, expense, income, received, paid), for comparing with another period."""
    def taxable(side: str) -> str:
        return money(sum((_signed(d, r2(d.taxable * (d.exchange_rate or 1))) for d in _side_docs(db, b, side, d1, d2)), Z))
    return {"period": {"from": iso(d1), "to": iso(d2)}, "sale": taxable("sale"), "purchase": taxable("purchase"),
            "expense": expenses_report(db, b, d1, d2)["totals"].get("total"), "income": income_report(db, b, d1, d2)["totals"].get("amount"),
            "inward_payments": payments_report(db, b, "inward", d1, d2)["totals"].get("amount"),
            "outward_payments": payments_report(db, b, "outward", d1, d2)["totals"].get("amount")}


def dashboard(db: Session, b: Business, d1: date, d2: date, today: date) -> dict[str, Any]:
    sale = _side_docs(db, b, "sale", d1, d2)
    pur = _side_docs(db, b, "purchase", d1, d2)

    def sums(docs: list[Document]) -> dict[str, str]:
        tx = sum((_signed(d, r2(d.taxable * (d.exchange_rate or 1))) for d in docs), Z)
        tax = sum((_signed(d, d.cgst + d.sgst + r2(d.igst * (d.exchange_rate or 1))) for d in docs), Z)
        cess = sum((_signed(d, d.cess) for d in docs), Z)
        bills = sum(1 for d in docs if d.doc_type not in doctypes.NOTES)  # notes adjust bills; they are not bills
        return {"taxable": money(tx), "gst": money(tax), "cess": money(cess), "count": bills}

    exp = expenses_report(db, b, d1, d2)["totals"]
    inc = income_report(db, b, d1, d2)["totals"]
    so = outstanding(db, b, "sale", today)
    po = outstanding(db, b, "purchase", today)
    stock_rows = stock.summary(db, b)
    states = defaultdict(int)
    for s in stock_rows:
        states[s["state"]] += 1
    # monthly series: the months of the period when it spans two or more (the last 24 at most, only its own dates),
    # otherwise the 12 months up to the period's end so a single month or day still has a trend beside it
    span = (d2.year - d1.year) * 12 + d2.month - d1.month + 1
    basis = "period" if span >= 2 else "last_12"
    count = min(span, 24) if basis == "period" else 12
    months: list[str] = []
    m = date(d2.year, d2.month, 1)
    for _ in range(count):
        months.insert(0, m.strftime("%Y-%m"))
        m = (m - timedelta(days=1)).replace(day=1)
    start = date(int(months[0][:4]), int(months[0][5:]), 1)
    if basis == "period":
        start = max(start, d1)
    series = {k: {"sale": Z, "purchase": Z, "sale_count": 0, "purchase_count": 0} for k in months}
    for side in ("sale", "purchase"):
        for d in _side_docs(db, b, side, start, d2):
            k = d.doc_date.strftime("%Y-%m")
            if k in series:
                series[k][side] += _signed(d, inr_total(d))
                series[k][f"{side}_count"] += 1
    prods = product_register(db, b, "sale", d1, d2, items_only=True)["rows"]
    custs: dict[str, Decimal] = defaultdict(lambda: Z)
    for d in sale:
        custs[d.party.get("name", "")] += _signed(d, inr_total(d))
    vends: dict[str, Decimal] = defaultdict(lambda: Z)
    for d in pur:
        vends[d.party.get("name", "")] += _signed(d, inr_total(d))
    inward = payments_report(db, b, "inward", d1, d2)["totals"]
    outward = payments_report(db, b, "outward", d1, d2)["totals"]
    return {
        "period": {"from": iso(d1), "to": iso(d2)},
        "sale": sums(sale), "purchase": sums(pur), "expense": exp.get("total"), "income": inc.get("amount"),
        "receivables": {"total": so["totals"]["due"], **so["ageing"]},
        "payables": {"total": po["totals"]["due"], **po["ageing"]},
        "inward_payments": inward.get("amount"), "outward_payments": outward.get("amount"),
        "inventory": {"products": len(stock_rows), "quantity": qty(sum((s["qty"] for s in stock_rows), Z)),
                      "in_stock": states["in_stock"], "low": states["low"], "zero": states["zero"],
                      "negative": states["negative"]},
        "monthly_basis": basis,
        "monthly": [{"month": k, "sale": money(v["sale"]), "purchase": money(v["purchase"]),
                     "sale_count": v["sale_count"], "purchase_count": v["purchase_count"]} for k, v in series.items()],
        "best_products": prods[:5], "least_products": list(reversed(prods[-5:])) if len(prods) > 5 else [],
        "low_stock": [{"product": s["product"].name, "qty": qty(s["qty"]), "uom": s["product"].uom, "state": s["state"]}
                      for s in stock_rows if s["state"] in ("low", "zero", "negative")][:10],
        "top_customers": [{"party": k, "total": money(v)} for k, v in sorted(custs.items(), key=lambda kv: -kv[1])[:5]],
        "top_vendors": [{"party": k, "total": money(v)} for k, v in sorted(vends.items(), key=lambda kv: -kv[1])[:5]],
        "sales_due": sorted(so["rows"], key=lambda r: -r["overdue_days"])[:5],
        "purchase_due": sorted(po["rows"], key=lambda r: -r["overdue_days"])[:5],
    }

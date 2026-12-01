"""Banking (as in Zoho Books): overview, bank transactions of every type, statement import, categorize / match, bank
rules and reconciliation. Bank account create / edit stays in routers/money.py."""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from types import SimpleNamespace
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..auth import at_least
from ..database import utcnow
from ..deps import as_uuid, biz_manager, biz_member, biz_viewer, err, fy_of, fy_range, iso, money, today_ist
from ..models import (Account, BankAccount, BankCounterparty, BankEntry, BankImport, BankLineLink, BankOpeningItem,
                      BankReconciliation, BankReconciliationVersion, BankRule, BankRuleVersion,
                      BankStatementLine, Business, Category, Document, Expense, OtherIncome, Party, Payment, Product)
from ..services import documents as D
from ..services import bank_match as BM
from ..services import bank_overview as OV
from ..services import bank_reconcile as BRC
from ..services import bank_rules as BR
from ..services import doctypes as DT
from ..services import banking as BK
from ..services import ledger as G
from ..services import locks as L
from ..services import payments as P
from ..services import settings as S
from ..services.gst import Z, r2
from .money import ExpenseIn, IncomeIn, _apply_expense, _apply_income, _next, bank_out

router = APIRouter(prefix="/b/{bid}", tags=["banking"])


def _log(db: Session, user, b: Business, request: Request | None, action: str, etype: str, eid, label: str,  # noqa: ANN001
         summary: str = "") -> None:
    audit.record(db, actor=user, action=action, entity_type=etype, entity_id=str(eid), label=label, summary=summary or action,
                 request=request, metadata={"business_id": str(b.id)})


def _bank(db: Session, b: Business, oid: str, writing: bool = False) -> BankAccount:
    """A bank account by id or bank key; `writing` refuses an archived (read-only) account."""
    a = BK.find_bank(db, b, oid)
    if a is None:
        raise err(404, "not_found", "Bank account not found")
    if writing:
        BK.check_open(a)
    return a


def _line(db: Session, b: Business, oid: str, lock: bool = False) -> BankStatementLine:
    """A statement line of this business. `lock` takes a row lock (PostgreSQL) so two requests processing the same line
    run one after the other and the second sees the first one's status (one record per line, never two)."""
    if lock:
        ln = db.scalar(select(BankStatementLine).where(BankStatementLine.id == as_uuid(oid))
                       .with_for_update().execution_options(populate_existing=True))
    else:
        ln = db.get(BankStatementLine, as_uuid(oid))
    if ln is None or ln.business_id != b.id:
        raise err(404, "not_found", "Statement line not found")
    return ln


# ---------------------------------------------------------------- overview (BK2-07: services/bank_overview)
@router.get("/banking")
def overview(fy: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"), brief: bool = False,
             ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """Banking overview, the control centre. Per account and in total: book balance (all records, today, F.Y. end), the
    latest statement balance and date, the queues (to process, exact matches, ready, investigate, exceptions), statement
    check issues, opening set or not, reconciled through, book items not reconciled, the bank - books difference with its
    causes, and `actions` (an ordered to-do list). `brief` returns the accounts' balances and counts without the queues
    and actions (the account page and pickers). Recent activity is for members and above."""
    b, user, db = ctx
    G.ensure_chart(db, b)
    db.commit()
    today = today_ist()
    fy_end = fy_range(fy or fy_of(today))[1]
    accounts = list(db.scalars(select(BankAccount).where(BankAccount.business_id == b.id)
                               .order_by(BankAccount.is_primary.desc(), BankAccount.name)))
    rows = []
    for a in accounts:
        if brief:
            unc = db.scalar(select(func.count()).select_from(BankStatementLine).where(
                BankStatementLine.bank_account_id == a.id, BankStatementLine.status == "uncategorized")) or 0
            last = BK.last_reconciled(db, a)
            sd, sb, _ = OV.statement_position(db, a)
            rows.append({**bank_out(a), "balance": money(BK.book_balance(db, b, a)),
                         "statement_balance": money(sb) if sb is not None else None, "statement_date": iso(sd),
                         "uncategorized": unc, "last_reconciled": iso(last.end_date) if last else None})
        else:
            rows.append({**bank_out(a), **OV.account_status(db, b, a, today, fy_end)})
    out: dict[str, Any] = {
        "accounts": rows,
        "totals": {k: money(sum((Decimal(r["balance"]) for r in rows if r["account_type"] == k), Z))
                   for k in ("bank", "credit_card")},
        "types": [{"key": k, "label": v["label"], "dir": v["dir"], "creates": v["creates"], "transfer": bool(v.get("transfer")),
                   "default_account": v.get("default")} for k, v in BK.ENTRY_TYPES.items()],
        "exclude_reasons": [{"key": k, "label": v} for k, v in BK.EXCLUDE_REASONS.items()]}
    if not brief:
        ov = OV.overview(db, b, accounts, rows, today, fy_end)
        out.update(ov)
        out["activity"] = OV.recent_activity(db, b) if at_least(user.level, "member") else None
    return out


# ---------------------------------------------------------------- book transactions
@router.get("/bank-accounts/{oid}/transactions")
def transactions(oid: str, date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
                 ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    b, _, db = ctx
    bank = _bank(db, b, oid)
    done = BK.reconciled_keys(db, bank)
    linked = BK.linked_keys(db, bank)
    amounts = BK.linked_amounts(db, bank)
    txns = BK.book_transactions(db, b, bank, date_to)
    bal = Z
    rows = []
    for t in txns:
        bal += t.amount
        if date_from and t.d < date_from:
            continue
        rows.append({**t.out(), "balance": money(bal), "reconciled": t.key in done, "statement_line_id": linked.get(t.key),
                     "linked_amount": money(abs(amounts[t.key])) if t.key in amounts else None})
    rows.reverse()
    return {"items": rows, "total": len(rows), "balance": money(bal)}


class AllocationIn(BaseModel):
    document_id: str  # a bill of the party, or "opening" for its opening balance
    amount: Decimal = Field(gt=0)


class TxnIn(BaseModel):
    type: str
    date: date
    amount: Decimal = Field(gt=0)
    account_id: str | None = None  # the other side: transfer account, equity, income or expense account
    category_id: str | None = None  # expense / other income category
    party_id: str | None = None  # customer / vendor payment; sale invoice: the customer (none: a walk-in B2C sale)
    product_id: str | None = None  # sale invoice: the item sold (its HSN and GST rate)
    payee: str = ""
    tax_rate: Decimal = Decimal("0")
    gstin: str = ""
    reference: str = Field("", max_length=120)
    note: str = ""
    remember: bool = False  # categorize only: remember the line's counterparty as this (BK2-02)
    # customer / vendor payment: the bills it settles (BK2-04). Given: exactly these, the rest stays on account. None: the
    # oldest bills first, kept only for rule suggestions and API callers of Add transaction that send none.
    allocations: list[AllocationIn] | None = Field(None, max_length=200)


def _create_txn(db: Session, b: Business, bank: BankAccount, body: TxnIn, who: str = "") -> tuple[str, str]:
    """Record a bank transaction of a Zoho type; returns (kind, id) of what was created."""
    BK.check_open(bank)
    t = BK.ENTRY_TYPES.get(body.type)
    if t is None:
        raise err(422, "invalid_type", "Choose the transaction type")
    amount = r2(body.amount)
    if t["creates"] == "invoice":
        return "payment", str(_sale_invoice(db, b, bank, body, amount, who).id)
    if t["creates"] == "payment":
        direction = "inward" if body.type == "customer_payment" else "outward"
        L.check(b, "sales" if direction == "inward" else "purchases", body.date)
        if not body.party_id:
            raise err(422, "party_required", "Choose the customer" if direction == "inward" else "Choose the vendor")
        party = db.get(Party, as_uuid(body.party_id))
        if party is None or party.business_id != b.id:
            raise err(422, "invalid_party", "Customer / vendor not found")
        if body.allocations is not None:  # explicit (the review drawer): checked with the bills locked
            allocs = _check_allocations(db, b, party, direction, amount, body.allocations)
        else:
            left, allocs = amount, []
            for o in P.open_bills(db, b, party.id, direction):  # the oldest bills first (rule suggestions only)
                if left <= 0:
                    break
                take = min(left, Decimal(o["balance_due"]))
                allocs.append({"document_id": o["id"], "amount": take})
                left -= take
        pay = P.save(db, b, {"direction": direction, "pay_date": body.date, "party_id": str(party.id), "amount": amount,
                             "mode": "online", "bank_account_id": str(bank.id), "reference": body.reference, "note": body.note,
                             "allocations": allocs})
        return "payment", str(pay.id)
    if t["creates"] == "expense":
        L.check(b, "purchases", body.date)
        rate = body.tax_rate or Z
        taxable = r2(amount * 100 / (100 + rate)) if rate else amount
        e = Expense(tenant_id=b.tenant_id, business_id=b.id, taxable=Z, total=Z)
        ein = ExpenseIn(expense_date=body.date, category_id=body.category_id, payee=body.payee, gstin=body.gstin, taxable=taxable,
                        tax_rate=rate, itc_eligible=bool(body.gstin), mode="online", bank_account_id=str(bank.id),
                        bill_no=body.reference, note=body.note)
        _apply_expense(db, b, e, ein)
        if e.total != amount:  # GST rounding: keep the bank amount exact (the record moves what the bank moved, I2)
            for k in (1, -1, 2, -2, 3, -3):
                ein.taxable = taxable + Decimal(k) / 100
                _apply_expense(db, b, e, ein)
                if e.total == amount:
                    break
            if e.total != amount:  # equal CGST / SGST halves cannot make this total: the bank's invoice splits it unevenly
                ein.taxable = taxable
                _apply_expense(db, b, e, ein)
                diff = amount - e.total
                if e.sgst:
                    e.sgst += diff
                elif e.igst:
                    e.igst += diff
                else:
                    e.taxable += diff
                e.total = amount
        fy = fy_of(body.date)
        e.fy, e.seq = fy, _next(db, Expense, b, fy)
        e.number = f"{S.get(b)['series_prefix']['expense']}{e.seq}"
        db.add(e)
        db.flush()
        return "expense", str(e.id)
    if t["creates"] == "income":
        L.check(b, "banking", body.date)
        x = OtherIncome(tenant_id=b.tenant_id, business_id=b.id, amount=Z)
        _apply_income(db, b, x, IncomeIn(income_date=body.date, category_id=body.category_id, received_from=body.payee,
                                         amount=amount, mode="online", bank_account_id=str(bank.id), note=body.note))
        fy = fy_of(body.date)
        x.fy, x.seq = fy, _next(db, OtherIncome, b, fy)
        x.number = f"{S.get(b)['series_prefix']['income']}{x.seq}"
        db.add(x)
        db.flush()
        return "income", str(x.id)
    # a bank entry against a ledger account
    L.check(b, "banking", body.date)
    keys = G.ensure_chart(db, b)
    acct = None
    if body.account_id:
        acct = db.get(Account, as_uuid(body.account_id))
        if acct is None or acct.business_id != b.id:
            raise err(422, "invalid_account", "Account not found")
    elif t.get("default"):
        acct = db.scalar(select(Account).where(Account.business_id == b.id, Account.name == t["default"]))
    if t.get("transfer"):
        if acct is None or acct.account_type not in BK.MONEY_ACCOUNT_TYPES:
            raise err(422, "transfer_account", "Choose the bank, card or cash account the money moves to or from")
        if acct.system_key == f"bank:{bank.id}":
            raise err(422, "transfer_account", "A transfer needs another account")
        if body.type == "card_payment" and acct.account_type != "credit_card":
            raise err(422, "transfer_account", "Choose the credit card being paid")
    if acct is None:
        acct = keys["suspense"]
    e = BankEntry(tenant_id=b.tenant_id, business_id=b.id, bank_account_id=bank.id, entry_date=body.date, kind=t["dir"],
                  entry_type=body.type, account_id=acct.id, amount=amount, reference=body.reference, note=body.note)
    db.add(e)
    db.flush()
    return "bank_entry", str(e.id)


WALK_IN = "Walk-in customer (card / UPI sales)"


def _sale_invoice(db: Session, b: Business, bank: BankAccount, body: TxnIn, amount: Decimal, who: str) -> Payment:
    """A deposit that is itself a sale (a card / POS settlement, a UPI collection): a final GST sale invoice of one item whose
    total, GST included, is exactly the bank amount, paid in full on the bill into this bank account. Returns the bill's
    payment, which is what the statement line is linked to (the invoice carries the sale, GST and GSTR-1)."""
    L.check(b, "sales", body.date)
    if not body.product_id:
        raise err(422, "product_required", "Choose the item sold")
    prod = db.get(Product, as_uuid(body.product_id))
    if prod is None or prod.business_id != b.id:
        raise err(422, "invalid_product", "Item not found")
    party_id, snap = None, {}
    if body.party_id:
        party = db.get(Party, as_uuid(body.party_id))
        if party is None or party.business_id != b.id:
            raise err(422, "invalid_party", "Customer not found")
        party_id = str(party.id)
    else:
        snap = {"name": (body.payee or WALK_IN).strip()[:200], "state_code": b.state_code, "registration_type": "consumer"}
    taxed = prod.tax_category == "taxable"
    rate = prod.tax_rate if taxed else Z
    taxable = r2(amount * 100 / (100 + rate)) if rate else amount
    line = {"product_id": str(prod.id), "name": prod.name, "hsn": prod.hsn, "uom": prod.uom, "qty": "1", "rate": str(taxable),
            "tax_rate": str(rate), "cess_rate": "0", "tax_category": prod.tax_category}
    data = {"doc_type": "sale_invoice", "doc_date": body.date, "party_id": party_id, "party": snap, "payment_type": "online",
            "bank_account_id": str(bank.id), "payment_reference": body.reference, "round_off": False, "status": "final",
            "remarks": (body.note or "")[:500], "lines": [line]}
    user = SimpleNamespace(display_name=who or "Banking", email=who or "Banking")
    doc = D.save(db, b, user, data)
    for k in (1, -1, 2, -2, 3, -3):  # GST rounding: find the taxable value whose total is the bank amount to the paisa
        if doc.grand_total == amount:
            break
        line["rate"] = str(taxable + Decimal(k) / 100)
        doc = D.save(db, b, user, data, doc)
    if doc.grand_total != amount:  # equal CGST / SGST halves cannot make it: the paise left go to round off
        doc.round_off = r2(amount - doc.grand_total + doc.round_off)
        doc.grand_total = amount
        db.flush()
        D.sync_paid_on_bill(db, b, doc, data)
    pay = db.scalars(select(Payment).where(Payment.source_document_id == doc.id)).first()
    if pay is None or pay.amount != amount:
        raise err(500, "invoice_payment", "The invoice's payment could not be recorded")
    return pay


@router.post("/bank-accounts/{oid}/transactions", status_code=201)
def add_transaction(oid: str, body: TxnIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    kind, tid = _create_txn(db, b, bank, body, user.display_name or user.email)
    _log(db, user, b, request, f"bank.{body.type}", kind, tid, bank.name,
         f"{BK.ENTRY_TYPES[body.type]['label']} {money(body.amount)} on {bank.name}")
    db.commit()
    return {"kind": kind, "id": tid, "key": f"{kind}:{tid}"}


def _entry(db: Session, b: Business, oid: str) -> BankEntry:
    e = db.get(BankEntry, as_uuid(oid))
    if e is None or e.business_id != b.id:
        raise err(404, "not_found", "Bank transaction not found")
    return e


def _entry_frozen(db: Session, e: BankEntry) -> None:
    key = f"bank_entry:{e.id}"
    BK.check_not_reconciled(db, e.bank_account_id, key)
    other = BK.bank_of_ledger_account(db, e.account_id)
    if other is not None:
        BK.check_not_reconciled(db, other.id, key)


@router.delete("/bank-entries/{oid}", status_code=204)
def delete_entry(oid: str, request: Request, ctx=Depends(biz_manager)) -> None:  # noqa: ANN001
    b, user, db = ctx
    e = _entry(db, b, oid)
    L.check(b, "banking", e.entry_date)
    _entry_frozen(db, e)
    BK.unlink(db, "bank_entry", e.id)
    _log(db, user, b, request, "bank.delete", "bank_entry", e.id, e.reference or e.entry_type, "Bank transaction deleted")
    db.delete(e)
    db.commit()


# ---------------------------------------------------------------- statement import
def _read(raw: bytes) -> tuple[list[str], list[list[str]]]:
    if len(raw) > 10 * 1024 * 1024:
        raise err(413, "too_large", "The file is larger than 10 MB")
    try:
        return BK.read_csv(raw)
    except ValueError as e:
        raise err(422, "invalid_file", f"This file cannot be read as a CSV statement: {e}") from None


@router.post("/bank-accounts/{oid}/statements/preview")
async def preview_statement(oid: str, file: UploadFile = File(...), ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, _, db = ctx
    _bank(db, b, oid)
    headers, rows = _read(await file.read())
    return {"headers": headers, "sample": rows[:8], "rows": len(rows), "mapping": BK.guess_mapping(headers),
            "date_formats": list(BK.DATE_FORMATS)}


@router.post("/bank-accounts/{oid}/statements", status_code=201)
async def import_statement(oid: str, request: Request, file: UploadFile = File(...), mapping: str = Form("{}"),
                           date_format: str = Form(""), ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    headers, rows = _read(await file.read())
    try:
        m = json.loads(mapping or "{}") or BK.guess_mapping(headers)
        parsed, errors = BK.parse_statement(headers, rows, m, date_format or None)
    except ValueError as e:
        raise err(422, "invalid_mapping", str(e)) from None
    if not parsed:
        raise err(422, "no_lines", "No transactions were found in the file" + (f" ({errors[0]})" if errors else ""))
    parsed = BK.file_order(parsed)  # oldest first, as the running balance follows
    check = BK.integrity_of_file(parsed)
    imp = BankImport(tenant_id=b.tenant_id, business_id=b.id, bank_account_id=bank.id, file_name=(file.filename or "")[:200],
                     created_by=user.display_name or user.email, period_from=check["period_from"],
                     period_to=check["period_to"], opening_balance=check["opening"], closing_balance=check["closing"],
                     errors=errors[:200], integrity=check["summary"])
    db.add(imp)
    db.flush()
    seq = db.scalar(select(func.max(BankStatementLine.seq)).where(BankStatementLine.bank_account_id == bank.id)) or 0
    existing = set(db.scalars(select(BankStatementLine.dedupe_key).where(BankStatementLine.bank_account_id == bank.id)))
    seen: dict[str, int] = {}
    added: list[BankStatementLine] = []
    dup = 0
    for p in parsed:
        base = BK.dedupe_key(p["date"], p["description"], p["reference"], p["withdrawal"], p["deposit"], p["balance"])
        n = seen.get(base, 0)  # two identical lines in one file are both real (two equal charges on one day)
        seen[base] = n + 1
        key = base if n == 0 else BK.dedupe_key(p["date"], p["description"], p["reference"], p["withdrawal"], p["deposit"],
                                                 p["balance"], n)
        if key in existing:
            dup += 1
            continue
        seq += 1
        ln = BankStatementLine(tenant_id=b.tenant_id, business_id=b.id, bank_account_id=bank.id, import_id=imp.id,
                               line_date=p["date"], description=p["description"], reference=p["reference"],
                               withdrawal=p["withdrawal"], deposit=p["deposit"], balance=p["balance"], dedupe_key=key, seq=seq)
        db.add(ln)
        added.append(ln)
    imp.lines_added, imp.duplicates = len(added), dup
    db.flush()
    # rules only suggest here; nothing is posted at import (lines a rule marks ready are posted by Post ready lines)
    suggested = BK.apply_rules(db, b, added)
    ready = sum(1 for ln in added if (ln.suggestion or {}).get("ready"))
    _log(db, user, b, request, "bank.import", "bank_import", imp.id, imp.file_name,
         f"Statement {imp.file_name}: {len(added)} lines, {dup} duplicates skipped"
         + ("" if check["summary"]["balanced"] else "; running balance does not follow"))
    db.commit()
    return {"import_id": str(imp.id), "added": len(added), "duplicates": dup, "errors": errors[:20], "suggested": suggested,
            "ready": ready, "file_check": _import_out(imp), "integrity": BK.integrity(db, bank)}


@router.get("/bank-accounts/{oid}/imports")
def list_imports(oid: str, ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    b, _, db = ctx
    bank = _bank(db, b, oid)
    return [_import_out(i) for i in db.scalars(select(BankImport).where(BankImport.bank_account_id == bank.id)
                                               .order_by(BankImport.created_at.desc()))]


def _import_out(i: BankImport) -> dict[str, Any]:
    return {"id": str(i.id), "file_name": i.file_name, "added": i.lines_added, "duplicates": i.duplicates,
            "created_by": i.created_by, "created_at": iso(i.created_at), "period_from": iso(i.period_from),
            "period_to": iso(i.period_to), "opening_balance": money(i.opening_balance),
            "closing_balance": money(i.closing_balance), "errors": i.errors or [], "check": i.integrity or {}}


@router.delete("/bank-imports/{oid}", status_code=204)
def delete_import(oid: str, request: Request, ctx=Depends(biz_manager)) -> None:  # noqa: ANN001
    b, user, db = ctx
    imp = db.get(BankImport, as_uuid(oid))
    if imp is None or imp.business_id != b.id:
        raise err(404, "not_found", "Import not found")
    if db.scalar(select(func.count()).select_from(BankLineLink).join(BankStatementLine, BankStatementLine.id == BankLineLink.line_id)
                 .where(BankStatementLine.import_id == imp.id)):
        raise err(409, "in_use", "Some lines of this statement are matched or categorized; undo those first")
    _log(db, user, b, request, "bank.import_delete", "bank_import", imp.id, imp.file_name, "Statement import removed")
    db.delete(imp)
    db.commit()


@router.get("/bank-accounts/{oid}/statement-lines")
def list_lines(oid: str, status: str | None = None, flag: str | None = None, ids: str | None = None,
               ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """Statement lines newest first (the bank's order reversed). `status=categorized` covers matched and categorized;
    `flag=investigate` the lines marked for investigation; `ids` a comma list (the integrity panel's "Show")."""
    b, _, db = ctx
    bank = _bank(db, b, oid)
    q = select(BankStatementLine).where(BankStatementLine.bank_account_id == bank.id)
    if status == "categorized":
        q = q.where(BankStatementLine.status.in_(("matched", "categorized")))
    elif status:
        q = q.where(BankStatementLine.status == status)
    if flag:
        q = q.where(BankStatementLine.flag == flag)
    if ids:
        q = q.where(BankStatementLine.id.in_([as_uuid(x) for x in ids.split(",") if x.strip()]))
    lines = list(db.scalars(q.order_by(BankStatementLine.line_date.desc(), BankStatementLine.seq.desc(),
                                       BankStatementLine.created_at.desc())))
    counts = dict(db.execute(select(BankStatementLine.status, func.count()).where(BankStatementLine.bank_account_id == bank.id)
                             .group_by(BankStatementLine.status)).all())
    # the same queues the overview counts (services/bank_overview), so the two screens cannot disagree
    queues: dict[str, int] = OV.line_queues(db, bank)
    done = BK.reconciled_keys(db, bank)
    items = [BK.line_out(ln, done) for ln in lines]
    open_lines = [(it, ln) for it, ln in zip(items, lines) if ln.status == "uncategorized"]
    exact = 0
    if counts.get("uncategorized"):
        mctx = BM.Context(db, b, bank)
        for it, ln in open_lines:
            sm = BM.summary(BM.candidates(db, b, ln, ctx=mctx, budget=4000))
            it["candidates"], it["match"] = sm["count"], sm
        # the Approve exact matches count is over every line still to process, not only the ones listed (Level 1 does not
        # depend on groups); OV.exact_count is what the overview shows
        listed = {ln.id for _, ln in open_lines}
        others = [ln for ln in OV.open_lines(db, bank) if ln.id not in listed]
        exact = sum(1 for it, _ in open_lines if it["match"]["exact"]) + (OV.exact_count(db, b, bank, others, mctx)
                                                                          if others else 0)
    queues["exact"] = exact
    return {"items": items, "total": len(items), "counts": counts, "queues": queues}


@router.get("/statement-lines/{oid}/candidates")
def candidates(oid: str, days: int = Query(BM.DEFAULT_DAYS, ge=0, le=60), ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    """Scored match candidates, best first: single records (level 1 exact, 2 strong, 4 amount only), groups and
    settlements (level 3, with the fee when the bank kept one) and partial links. Each keeps the book transaction's fields
    (key, date, amount, label, number, party) and adds level, score, reasons, link_amount and `links` (what to send to
    match)."""
    b, _, db = ctx
    return BM.candidates(db, b, _line(db, b, oid), days=days)


class LinkIn(BaseModel):
    key: str
    amount: Decimal | None = Field(None, gt=0)  # how much of the record; default: what the line needs (one record)


class FeeIn(BaseModel):
    """The bank's deduction on a settlement (or its charge on a payment): recorded with the match so the line closes."""
    amount: Decimal = Field(gt=0)
    category_id: str | None = None  # an expense category: the fee becomes an expense (GST input credit with a GSTIN)
    account_id: str | None = None  # or a ledger account: the fee becomes a bank entry (default Bank Fees and Charges)
    tax_rate: Decimal = Decimal("0")  # GST % inside the fee (18 on bank charges)
    gstin: str = Field("", max_length=15)  # the bank's GSTIN, for input credit
    payee: str = Field("", max_length=200)
    note: str = Field("", max_length=500)


class MatchIn(BaseModel):
    key: str | None = None  # one record for the whole line (the first release's body)
    links: list[LinkIn] = Field(default_factory=list, max_length=50)
    fee: FeeIn | None = None
    remember: bool = False  # remember the line's counterparty as what it was matched to (BK2-02)


def _remember(db: Session, b: Business, user, request: Request, ln: BankStatementLine,  # noqa: ANN001
              target: dict[str, Any] | None) -> dict[str, Any] | None:
    """A person ticked Remember: keep the line's counterparty (audited), then refresh the suggestions of the lines still to
    process, so the business's other lines from the same payee show it straight away."""
    cp, before = BK.remember(db, b, ln, target or {}, user.display_name or user.email)
    if cp is None:
        return None
    out = BK.counterparty_out(db, cp)
    _log(db, user, b, request, "bank.counterparty.remember", "bank_counterparty", cp.id, out["shown_as"],
         f"Remembered {out['shown_as']} as {out['entry_label']} {cp.label}".strip()
         + (f" (was {before})" if before and before != f"{out['entry_label']} {cp.label}".strip() else ""))
    _rerun_rules(db, b)
    return out


@router.post("/statement-lines/{oid}/match")
def match_line(oid: str, body: MatchIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Link the line to one or more book records, each for all or part of what is open of it; with `fee`, the bank's
    deduction is recorded in the same transaction (an expense, or a bank entry) so the line closes exactly. Matching
    posts nothing (I4); the fee is the only record created, and only when asked."""
    b, user, db = ctx
    ln = _line(db, b, oid, lock=True)
    bank = db.get(BankAccount, ln.bank_account_id)
    BK.check_open(bank)
    L.check(b, "banking", ln.line_date)
    if ln.status != "uncategorized":
        raise err(409, "already_done", "This line is already matched or categorized")
    wanted = list(body.links) or ([LinkIn(key=body.key)] if body.key else [])
    if not wanted:
        raise err(422, "no_links", "Choose what this line is matched to")
    need = abs(BK.line_amount(ln))
    open_of = {r.t.key: r.left for r in BM.Context(db, b, bank).recs}
    pairs: list[tuple[str, Decimal]] = []
    for x in wanted:
        if x.amount is not None:
            pairs.append((x.key, r2(x.amount)))
        elif len(wanted) == 1 and body.fee is None:
            pairs.append((x.key, need))
        else:
            pairs.append((x.key, open_of.get(x.key, need)))
    created: list[tuple[str, Decimal]] = []
    fee_note = ""
    if body.fee is not None:
        linked = sum((a for _, a in pairs), Z)
        expect = linked - need if BK.line_amount(ln) > 0 else need - linked
        fee = r2(body.fee.amount)
        if expect <= 0 or fee != expect:
            raise err(422, "fee_mismatch", f"The chosen transactions add up to {money(linked)} and the line is {money(need)}"
                      + (f": the fee is {money(expect)}" if expect > 0 else ": there is no fee to record"))
        pct = BM.tolerance_pct(b)
        if fee > r2(linked * pct / 100):
            raise err(422, "fee_too_large", f"A fee of {money(fee)} is more than {pct}% of {money(linked)}; record the "
                                            "difference as its own transaction, or change the fee limit in settings")
        kind, tid = _create_fee(db, b, bank, ln, body.fee, fee)
        created.append((f"{kind}:{tid}", fee))
        fee_note = f"; fee {money(fee)} recorded as {kind}:{tid}"
    keys = {k for k, _ in pairs}
    level = score = None
    for c in BM.candidates(db, b, ln, days=BK.MAX_MATCH_DAYS):
        if {x["key"] for x in c["links"]} == keys:
            level, score = c["level"], c["score"]
            break
    who = user.display_name or user.email
    BK.link(db, b, ln, pairs, "matched", created=created, level=level, score=score, who=who)
    _log(db, user, b, request, "bank.match", "statement_line", ln.id, ln.description[:80],
         "Matched to " + ", ".join(f"{k} ({money(a)})" for k, a in pairs)
         + (f" (level {level}, score {score})" if level else " (chosen by hand)") + fee_note)
    first = pairs[0][0].split(":", 1)
    remembered = _remember(db, b, user, request, ln, BK.target_of_record(db, ln, first[0], first[1])) if body.remember else None
    db.commit()
    return {**BK.line_out(ln), "remembered": remembered}


def _create_fee(db: Session, b: Business, bank: BankAccount, ln: BankStatementLine, fee: FeeIn,
                amount: Decimal) -> tuple[str, str]:
    """The fee as an expense (a category or GST given) or a bank entry against a ledger account (default Bank Fees and
    Charges)."""
    note = (fee.note or f"Bank's fee on {ln.line_date.strftime('%d-%m-%Y')} {ln.description}")[:500]
    if fee.category_id or fee.tax_rate:
        return _create_txn(db, b, bank, TxnIn(type="expense", date=ln.line_date, amount=amount, category_id=fee.category_id,
                                              payee=fee.payee or bank.bank_name or bank.name, tax_rate=fee.tax_rate,
                                              gstin=fee.gstin, reference=ln.reference[:120], note=note))
    account_id = fee.account_id
    if not account_id:
        G.ensure_chart(db, b)
        acct = db.scalar(select(Account).where(Account.business_id == b.id, Account.name == "Bank Fees and Charges"))
        account_id = str(acct.id) if acct else None
    return _create_txn(db, b, bank, TxnIn(type="other_withdrawal", date=ln.line_date, amount=amount, account_id=account_id,
                                          reference=ln.reference[:120], note=note))


@router.post("/bank-accounts/{oid}/approve-exact")
def approve_exact(oid: str, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Link every line still to process that has exactly one level 1 (exact reference) match. Posts nothing (I4); lines
    with a tie, a lower level or in a locked period are left for a person, and the reply says why."""
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    lines = list(db.scalars(select(BankStatementLine).where(BankStatementLine.bank_account_id == bank.id,
                                                            BankStatementLine.status == "uncategorized")
                            .order_by(BankStatementLine.line_date, BankStatementLine.seq).with_for_update()))
    mctx = BM.Context(db, b, bank)
    who = user.display_name or user.email
    linked, skipped = [], []
    for ln in lines:
        cands = BM.candidates(db, b, ln, ctx=mctx, groups=False)
        exact = [c for c in cands if c["level"] == 1]
        if len(exact) != 1:
            continue
        c = exact[0]
        try:
            with db.begin_nested():
                L.check(b, "banking", ln.line_date)
                BK.link(db, b, ln, [(c["key"], Decimal(c["link_amount"]))], "matched", level=1, score=c["score"], who=who)
        except Exception as e:  # noqa: BLE001
            detail = getattr(e, "detail", None)
            skipped.append({"id": str(ln.id), "code": detail.get("code") if isinstance(detail, dict) else "error",
                            "message": detail.get("message") if isinstance(detail, dict) else str(e)})
            continue
        mctx.take(c["key"], Decimal(c["link_amount"]))
        _log(db, user, b, request, "bank.match", "statement_line", ln.id, ln.description[:80],
             f"Matched to {c['key']} ({c['link_amount']}) (level 1, exact: {c['reasons'][0]})")
        linked.append({"id": str(ln.id), "key": c["key"], "label": f"{c['label']} {c['number']}".strip()})
    _log(db, user, b, request, "bank.approve_exact", "bank_account", bank.id, bank.name,
         f"{len(linked)} exact matches approved" + (f", {len(skipped)} skipped" if skipped else ""))
    db.commit()
    return {"linked": len(linked), "lines": linked, "skipped": skipped, "posted": 0}


def _from_suggestion(ln: BankStatementLine) -> TxnIn:
    s = ln.suggestion or {}
    return TxnIn(type=s.get("type", ""), date=ln.line_date, amount=abs(BK.line_amount(ln)), account_id=s.get("account_id"),
                 category_id=s.get("category_id"), party_id=s.get("party_id"), product_id=s.get("product_id"), payee=s.get("payee", ""),
                 tax_rate=Decimal(str(s.get("tax_rate") or "0")), gstin=s.get("gstin", ""),  # BK2-08: the rule's GST was dropped
                 reference=ln.reference[:120], note=(s.get("note") or ln.description)[:500])


def _categorize(db: Session, b: Business, ln: BankStatementLine, body: TxnIn, who: str = "", *,
                oldest_first: bool = False) -> str:
    """Create one record from the line and link it (origin created): a thin wrapper of _process (mode create). A payment
    is set against the bills in `body.allocations`; with none, it stays on account, unless `oldest_first` (a rule's or a
    remembered payee's suggestion) settles the oldest bills first. Returns the record's key."""
    part = PartIn(type=body.type, account_id=body.account_id, category_id=body.category_id, party_id=body.party_id,
                  product_id=body.product_id, payee=body.payee, tax_rate=body.tax_rate, gstin=body.gstin,
                  reference=body.reference, note=body.note, allocations=body.allocations)
    res = _process(db, b, ln, ProcessIn(mode="create", parts=[part]), who, oldest_first=oldest_first)
    return res.created[0][0]


@router.post("/statement-lines/{oid}/categorize")
def categorize_line(oid: str, body: TxnIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    ln = _line(db, b, oid, lock=True)
    L.check(b, "banking", ln.line_date)
    key = _categorize(db, b, ln, body, user.display_name or user.email)
    _log(db, user, b, request, "bank.categorize", "statement_line", ln.id, ln.description[:80],
         f"{BK.ENTRY_TYPES[body.type]['label']}: {key.replace(':', ' ', 1)}")
    remembered = None
    if body.remember:
        remembered = _remember(db, b, user, request, ln, {"entry_type": body.type, "party_id": body.party_id,
                                                          "category_id": body.category_id, "account_id": body.account_id,
                                                          "payee": body.payee})
    db.commit()
    return {**BK.line_out(ln), "remembered": remembered}


# ---------------------------------------------------------------- review drawer: process / preview (BK2-04)
class PartIn(BaseModel):
    """One part of what a statement line becomes: a record created from it (a type and its fields, as Add transaction) or an
    existing book record matched for an amount (split only)."""
    kind: Literal["create", "match"] = "create"
    amount: Decimal | None = Field(None, gt=0)  # split: this part; create / transfer: the line's amount
    key: str | None = None  # match: the book record ("<kind>:<id>")
    type: str = ""
    account_id: str | None = None
    category_id: str | None = None
    party_id: str | None = None
    product_id: str | None = None  # sale invoice: the item sold
    payee: str = Field("", max_length=200)
    tax_rate: Decimal = Decimal("0")
    gstin: str = Field("", max_length=15)
    reference: str = Field("", max_length=120)
    note: str = Field("", max_length=500)
    allocations: list[AllocationIn] | None = Field(None, max_length=200)  # a customer / vendor payment's invoices


class ProcessIn(BaseModel):
    mode: Literal["create", "split", "transfer"]
    parts: list[PartIn] = Field(min_length=1, max_length=20)
    allocations: list[AllocationIn] | None = Field(None, max_length=200)  # create: the payment's allocation across invoices
    remember_counterparty: bool = False


TRANSFER_TYPES = {k for k, v in BK.ENTRY_TYPES.items() if v.get("transfer")}


@dataclass
class Processed:
    created: list[tuple[str, Decimal]]  # (key, amount) of records made from the line
    matched: list[tuple[str, Decimal]]
    records: list[Any]  # the ORM rows created, for the preview's postings
    parts: list[PartIn]


def _check_allocations(db: Session, b: Business, party: Party, direction: str, amount: Decimal,
                       allocs: list[AllocationIn]) -> list[dict[str, Any]]:
    """An explicit allocation of a payment across the party's open bills, checked with the bills locked (PostgreSQL), so two
    lines cannot settle the same bill twice: each bill belongs to the party and is still open, no bill gets more than its
    balance, and the allocations do not add up to more than the payment. What is not allocated stays on account."""
    ids = [as_uuid(a.document_id) for a in allocs if a.document_id != P.OPENING]
    if ids:
        db.execute(select(Document.id).where(Document.id.in_(ids)).with_for_update())
    open_by_id = {o["id"]: o for o in P.open_bills(db, b, party.id, direction)}
    want = 1 if direction == "inward" else -1
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for a in allocs:
        did, amt = str(a.document_id), r2(a.amount)
        if did in seen:
            raise err(422, "duplicate_allocation", "The same bill is chosen twice")
        seen.add(did)
        o = open_by_id.get(did)
        if o is None:
            if did == P.OPENING:
                raise err(422, "invalid_allocation", f"{party.name} has no opening balance left to settle")
            doc = db.get(Document, as_uuid(did))
            if doc is None or doc.business_id != b.id or doc.status != "final":
                raise err(422, "invalid_allocation", "A chosen bill was not found")
            if doc.party_id != party.id:
                raise err(422, "wrong_party", f"{doc.number} is a bill of {(doc.party or {}).get('name') or 'another party'}, "
                                              f"not {party.name}")
            if DT.party_sign(doc.doc_type, doc.note_side) != want:
                raise err(422, "invalid_allocation", f"{doc.number} cannot be settled by a "
                                                     f"{'receipt' if want > 0 else 'payment'}")
            raise err(422, "already_settled", f"{doc.number} is already settled")
        due = Decimal(o["balance_due"])
        name = o.get("number") or o.get("doc_label") or "The bill"
        if amt > due:
            raise err(422, "over_allocated", f"{name}: {money(amt)} is more than what is due on it ({money(due)})")
        out.append({"document_id": did, "amount": amt})
    total = sum((x["amount"] for x in out), Z)
    if total > amount:
        raise err(422, "over_allocated", f"The bills add up to {money(total)}; the payment is {money(amount)}")
    return out


def _process(db: Session, b: Business, ln: BankStatementLine, body: ProcessIn, who: str, *,
             oldest_first: bool = False) -> Processed:
    """Make what the person chose from one line, in the request's transaction: the records (each through the same code as Add
    transaction), then the links (services/banking.link: I3 one set per line, I5 the links equal the line). Writes no audit:
    the routes do (the preview rolls everything back)."""
    if ln.status != "uncategorized":
        raise err(409, "already_done", "This line is already matched or categorized")
    bank = db.get(BankAccount, ln.bank_account_id)
    BK.check_open(bank)
    want = BK.line_direction(ln)
    need = abs(BK.line_amount(ln))
    parts = [p.model_copy(deep=True) for p in body.parts]
    if body.mode in ("create", "transfer"):
        if len(parts) != 1 or parts[0].kind != "create":
            raise err(422, "one_part", "Create and transfer make one entry from the line; use split for several")
        parts[0].amount = need
        if body.mode == "create" and body.allocations is not None:
            parts[0].allocations = body.allocations
        if body.mode == "transfer":
            if parts[0].type not in TRANSFER_TYPES:
                parts[0].type = "transfer_out" if want == "withdrawal" else "transfer_in"
            if not parts[0].account_id:
                raise err(422, "transfer_account", "Choose the bank, card or cash account the money moves to or from")
    else:
        if len(parts) < 2:
            raise err(422, "split_parts", "A split needs two or more parts")
        if any(p.amount is None for p in parts):
            raise err(422, "invalid_amount", "Enter the amount of every part")
        total = sum((r2(p.amount) for p in parts), Z)
        if total != need:
            raise err(422, "parts_differ", f"The parts add up to {money(total)}; the line is {money(need)}"
                                           + (f" ({money(need - total)} left)" if total < need else ""))
    created: list[tuple[str, Decimal]] = []
    matched: list[tuple[str, Decimal]] = []
    records: list[Any] = []
    extra: list[Any] = []  # records made alongside (a sale invoice behind its payment), after `records` so labels stay aligned
    for i, p in enumerate(parts, 1):
        amt = r2(p.amount)
        if p.kind == "match":
            if not p.key:
                raise err(422, "no_links", f"Part {i}: choose the entry it is matched to")
            matched.append((p.key, amt))
            continue
        t = BK.ENTRY_TYPES.get(p.type)
        if t is None or t["dir"] != want:
            raise err(422, "invalid_type", f"{'Part ' + str(i) + ': t' if body.mode == 'split' else 'T'}his line is a {want}; choose a "
                                           f"{'money in' if want == 'deposit' else 'money out'} type")
        if t["creates"] != "payment" and p.allocations:
            raise err(422, "invalid_allocation", "Only a customer or vendor payment is set against bills")
        txn = TxnIn(type=p.type, date=ln.line_date, amount=amt, account_id=p.account_id, category_id=p.category_id,
                    party_id=p.party_id, product_id=p.product_id, payee=p.payee, tax_rate=p.tax_rate, gstin=p.gstin,
                    reference=(p.reference or ln.reference)[:120], note=(p.note or ln.description)[:500],
                    allocations=p.allocations if p.allocations is not None or oldest_first else [])
        kind, tid = _create_txn(db, b, bank, txn, who)
        created.append((f"{kind}:{tid}", amt))
        records.append(db.get(BK.RECORD_MODELS[kind], uuid.UUID(tid)))
        if t["creates"] == "invoice":  # the invoice's own postings (sales and output GST) for the preview
            extra.append(db.get(Document, records[-1].source_document_id))
    BK.link(db, b, ln, matched, "matched", created=created, who=who)
    ln.flag = ""  # processed: no longer to investigate
    return Processed(created, matched, records + extra, parts)


def _target_of_part(p: PartIn) -> dict[str, Any]:
    return {"entry_type": p.type, "party_id": p.party_id, "category_id": p.category_id, "account_id": p.account_id,
            "product_id": p.product_id, "payee": p.payee}


def _rule_value(ln: BankStatementLine) -> tuple[str, str]:
    """What a rule made from this line would look for in the narration: (value, why), or ("", why not)."""
    p = BK.parsed_of(ln)
    desc = (ln.description or "").lower()
    if p.get("vpa") and p.get("vpa_masked"):
        return "", "The bank masks this UPI ID, so a rule on it would catch other payees too"
    if p.get("vpa") and p["vpa"].lower() in desc:
        return p["vpa"], "the UPI ID"
    if p.get("counterparty") and len(p["counterparty"]) >= 4 and p["counterparty"].lower() in desc:
        return p["counterparty"], "the name in the narration"
    head = re.split(r"\d{3,}", ln.description or "", maxsplit=1)[0].strip(" /-_:.,")
    if len(head) >= 4:
        return head[:200], "the start of the narration"
    return "", "The narration has nothing steady to look for (only numbers that change every time)"


def _rule_proposal(db: Session, b: Business, ln: BankStatementLine, p: PartIn) -> dict[str, Any]:
    """A posting rule prefilled from a line just recorded by hand: same account and direction, the counterparty or narration
    pattern as its one condition, the same action, mode suggest. Not saved: the person confirms it with POST /bank-rules.
    `matches` counts lines still to process it would catch."""
    value, why = _rule_value(ln)
    if not value:
        return {"available": False, "reason": why}
    t = BK.ENTRY_TYPES[p.type]
    action = {k: v for k, v in (("type", p.type), ("account_id", p.account_id), ("category_id", p.category_id),
                                ("party_id", p.party_id), ("product_id", p.product_id), ("payee", p.payee)) if v}
    if t["creates"] == "payment":
        action["allocate"] = "on_account"
    direction = BK.line_direction(ln)
    conditions = {"all": [{"field": "description", "op": "contains", "value": value}]}
    probe = BankRule(name="", kind="posting", bank_account_id=ln.bank_account_id, direction=direction, conditions=conditions,
                     action=action)
    others = db.scalars(select(BankStatementLine).where(BankStatementLine.bank_account_id == ln.bank_account_id,
                                                        BankStatementLine.status == "uncategorized",
                                                        BankStatementLine.id != ln.id))
    return {"available": True, "reason": f"Looks for {why}", "matches": sum(1 for x in others if BR.catches(probe, BR.facts(x))),
            "rule": {"name": f"{t['label']}: {value}"[:150], "kind": "posting", "bank_account_id": str(ln.bank_account_id),
                     "direction": direction, "conditions": conditions, "action": action, "mode": "suggest",
                     "status": "active", "stop": True}}


@router.post("/statement-lines/{oid}/process")
def process_line(oid: str, body: ProcessIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """The review drawer's create / transfer / split, in one transaction: checks the party, the bills (locked, open, not
    over-settled), the locks and the line's direction; creates the records, links them (origin created; a split may also
    match existing entries) and writes audit + outbox. A second request for the same line is refused (409, I3). After a
    single create the reply carries `rule_proposal`, a prefilled posting rule the person may save with POST /bank-rules."""
    b, user, db = ctx
    ln = _line(db, b, oid, lock=True)
    L.check(b, "banking", ln.line_date)
    who = user.display_name or user.email
    res = _process(db, b, ln, body, who)
    label = {"create": "Recorded", "transfer": "Transfer", "split": f"Split in {len(res.parts)}"}[body.mode]
    _log(db, user, b, request, f"bank.process.{body.mode}", "statement_line", ln.id, ln.description[:80],
         f"{label}: " + ", ".join([f"created {k} ({money(a)})" for k, a in res.created]
                                  + [f"matched {k} ({money(a)})" for k, a in res.matched]))
    remembered = proposal = None
    if body.mode != "split":
        if body.remember_counterparty:
            remembered = _remember(db, b, user, request, ln, _target_of_part(res.parts[0]))
        proposal = _rule_proposal(db, b, ln, res.parts[0])
    db.commit()
    return {**BK.line_out(ln), "created": [{"key": k, "amount": money(a)} for k, a in res.created],
            "remembered": remembered, "rule_proposal": proposal}


@router.post("/statement-lines/{oid}/preview")
def preview_line(oid: str, body: ProcessIn, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """The accounting preview: the Dr / Cr postings the same body would make, built by running the same code in a savepoint
    and posting the records with the ledger's own functions (services/ledger.record_postings), then rolling it all back.
    Nothing is saved (I1). The same checks as process apply: a body Save would refuse answers 200 with `ok` false and the
    `error` Save would give (the drawer asks while the person types, so a half-filled form is not a failed request); a line
    already processed is 409."""
    b, user, db = ctx
    ln = _line(db, b, oid)
    if ln.status != "uncategorized":
        raise err(409, "already_done", "This line is already matched or categorized")
    sp = db.begin_nested()
    try:
        try:
            L.check(b, "banking", ln.line_date)  # as process_line: the line's own period
            res = _process(db, b, ln, body, "")
        except HTTPException as e:
            detail = e.detail if isinstance(e.detail, dict) else {"code": "error", "message": str(e.detail)}
            return {"ok": False, "error": detail, "postings": [], "totals": {"debit": money(Z), "credit": money(Z)},
                    "touches_pl": False, "created": [], "matched": []}
        posts = G.record_postings(db, b, res.records)
        names = {a.id: a for a in db.scalars(select(Account).where(Account.business_id == b.id))}
        labels = {str(r.id): k for (k, _), r in zip(res.created, res.records)}
        rows = []
        for n, x in enumerate(posts, 1):
            a = names.get(x.account_id)
            grp = G.group_of(a.account_type) if a else ""
            rows.append({"n": n, "record": labels.get(x.source_id or "", ""), "label": x.label, "account_id": str(x.account_id),
                         "account": a.name if a else "", "account_type": a.account_type if a else "", "group": grp,
                         "debit": money(x.amount) if x.amount > 0 else None,
                         "credit": money(-x.amount) if x.amount < 0 else None, "description": x.description})
        out = {"ok": True, "postings": rows,
               "totals": {"debit": money(sum((x.amount for x in posts if x.amount > 0), Z)),
                          "credit": money(-sum((x.amount for x in posts if x.amount < 0), Z))},
               "touches_pl": any(r["group"] in G.PL_GROUPS for r in rows),
               "created": [{"kind": k.split(":", 1)[0], "amount": money(a)} for k, a in res.created],
               "matched": [{"key": k, "amount": money(a)} for k, a in res.matched]}
    finally:
        sp.rollback()
        db.rollback()
    return out


class BulkCategorizeIn(BaseModel):
    line_ids: list[str] = Field(min_length=1, max_length=500)
    type: str
    account_id: str | None = None
    category_id: str | None = None
    party_id: str | None = None
    product_id: str | None = None
    payee: str = Field("", max_length=200)
    tax_rate: Decimal = Decimal("0")
    gstin: str = Field("", max_length=15)
    note: str = Field("", max_length=500)


@router.post("/bank-accounts/{oid}/statement-lines/bulk-categorize")
def bulk_categorize(oid: str, body: BulkCategorizeIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Apply one category to several lines: each line gets its own record (a payment is kept on account, never set against
    bills here), in one transaction with a savepoint per line; lines that cannot be recorded are listed with the reason and
    left to process."""
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    ids = [as_uuid(x) for x in body.line_ids]
    lines = list(db.scalars(select(BankStatementLine).where(BankStatementLine.id.in_(ids))
                            .order_by(BankStatementLine.line_date, BankStatementLine.seq).with_for_update()))
    if len(lines) != len(set(ids)) or any(ln.bank_account_id != bank.id for ln in lines):
        raise err(404, "not_found", "Some statement lines are not in this account")
    if body.type not in BK.ENTRY_TYPES:
        raise err(422, "invalid_type", "Choose the transaction type")
    who = user.display_name or user.email
    part = PartIn(type=body.type, account_id=body.account_id, category_id=body.category_id, party_id=body.party_id,
                  product_id=body.product_id, payee=body.payee, tax_rate=body.tax_rate, gstin=body.gstin, note=body.note)
    done, failed = [], []
    for ln in lines:
        try:
            with db.begin_nested():
                L.check(b, "banking", ln.line_date)
                res = _process(db, b, ln, ProcessIn(mode="create", parts=[part], allocations=[]), who)
        except Exception as e:  # noqa: BLE001
            detail = getattr(e, "detail", None)
            failed.append({"id": str(ln.id), "date": iso(ln.line_date), "description": ln.description[:80],
                           "code": detail.get("code") if isinstance(detail, dict) else "error",
                           "message": detail.get("message") if isinstance(detail, dict) else str(e)})
            continue
        key = res.created[0][0]
        done.append({"id": str(ln.id), "key": key})
        _log(db, user, b, request, "bank.process.create", "statement_line", ln.id, ln.description[:80],
             f"Recorded (bulk {BK.ENTRY_TYPES[body.type]['label']}): created {key} ({money(res.created[0][1])})")
    _log(db, user, b, request, "bank.bulk_categorize", "bank_account", bank.id, bank.name,
         f"{len(done)} lines recorded as {BK.ENTRY_TYPES[body.type]['label']}" + (f", {len(failed)} failed" if failed else ""))
    db.commit()
    return {"done": len(done), "lines": done, "failed": failed}


class AcceptIn(BaseModel):
    only_ready: bool = False  # only lines a rule marked ready to post
    line_ids: list[str] | None = None  # only these lines (the ones ticked on the screen, or retried from the exception queue)


def _split_parts(sug: dict[str, Any]) -> list[PartIn]:
    return [PartIn(kind="create", amount=Decimal(x["amount"]), type=x["type"], account_id=x.get("account_id"),
                   category_id=x.get("category_id"), party_id=x.get("party_id"), product_id=x.get("product_id"),
                   payee=x.get("payee", ""), tax_rate=Decimal(str(x.get("tax_rate") or "0")), gstin=x.get("gstin", ""),
                   note=x.get("note", ""))
            for x in sug.get("split") or []]


def _post_suggestion(db: Session, b: Business, ln: BankStatementLine, sug: dict[str, Any], who: str) -> str:
    """Do what one line's suggestion says, in the caller's savepoint: link the record a matching rule found (posts nothing,
    I4), make the parts of a split template, or create the one record (a payment follows the rule's allocation option; a
    remembered payee's settles the oldest bills first, spec 09 Q-16). Returns posted | linked."""
    if sug.get("kind") == "match":
        BK.link(db, b, ln, [(x["key"], Decimal(x["amount"])) for x in sug.get("links") or []], "matched", who=who)
        return "linked"
    if sug.get("type") == "split":
        _process(db, b, ln, ProcessIn(mode="split", parts=_split_parts(sug)), who)
        return "posted"
    oldest = sug.get("source") == "memory" or sug.get("allocate") == "oldest_first"
    _categorize(db, b, ln, _from_suggestion(ln), who, oldest_first=oldest)
    return "posted"


@router.post("/bank-accounts/{oid}/accept-suggestions")
def accept_suggestions(oid: str, request: Request, body: AcceptIn | None = None,
                       ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Post (or, for a matching rule, link) the suggestions of lines still to process, each in its own savepoint. A line that
    fails keeps its suggestion and goes to the exception queue with the reason (`exception`); nothing is half-posted. Lines
    already in the queue are tried again only when named in `line_ids` (Retry)."""
    b, user, db = ctx
    body = body or AcceptIn()
    bank = _bank(db, b, oid, writing=True)
    who = user.display_name or user.email
    q = (select(BankStatementLine).where(BankStatementLine.bank_account_id == bank.id,
                                         BankStatementLine.status == "uncategorized")
         .order_by(BankStatementLine.line_date, BankStatementLine.seq).with_for_update())
    if body.line_ids is not None:
        q = q.where(BankStatementLine.id.in_([as_uuid(x) for x in body.line_ids]))
    done = {"posted": 0, "linked": 0}
    failed = []
    for ln in list(db.scalars(q)):
        sug = {k: v for k, v in (ln.suggestion or {}).items() if k != "error"}
        if ln.exception and body.line_ids is None:
            continue
        if not BK.bulk_ok(sug) or (body.only_ready and not sug.get("ready")):
            continue
        try:
            with db.begin_nested():
                L.check(b, "banking", ln.line_date)
                how = _post_suggestion(db, b, ln, sug, who)
                if sug.get("source") == "memory":
                    cp = db.get(BankCounterparty, as_uuid(sug["counterparty_id"]))
                    if cp is not None:
                        cp.times_used, cp.last_line_id, cp.last_used_on = cp.times_used + 1, ln.id, ln.line_date
            done[how] += 1
        except Exception as e:  # noqa: BLE001
            detail = getattr(e, "detail", None)
            code = detail.get("code") if isinstance(detail, dict) else "error"
            msg = detail.get("message") if isinstance(detail, dict) else str(e)
            ln.suggestion = sug
            ln.exception = {"code": code, "message": msg, "at": iso(utcnow()), "by": who[:200], "source": sug.get("source"),
                            "rule_id": sug.get("rule_id"), "rule": sug.get("rule")}
            failed.append({"id": str(ln.id), "code": code, "message": msg})
    _log(db, user, b, request, "bank.accept_rules", "bank_account", bank.id, bank.name,
         f"{done['posted']} lines posted and {done['linked']} linked from suggestions"
         + (f", {len(failed)} failed (exception queue)" if failed else ""))
    db.commit()
    return {"categorized": done["posted"] + done["linked"], "posted": done["posted"], "linked": done["linked"], "failed": failed}


@router.get("/bank-accounts/{oid}/exceptions")
def exceptions(oid: str, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """The exception queue: lines still to process whose one-click posting failed, oldest first, each with the stored reason
    (code, message, when, by whom, the rule)."""
    b, _, db = ctx
    bank = _bank(db, b, oid)
    items = [OV.exception_out(ln) for ln in OV.exception_lines(db, bank)]
    return {"items": items, "total": len(items)}


class UncategorizeIn(BaseModel):
    delete_transaction: bool = True
    reason: str = Field("", max_length=500)  # why the line is undone (I8: every undo keeps who, when and why)


@router.post("/statement-lines/{oid}/uncategorize")
def uncategorize_line(oid: str, body: UncategorizeIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Undo a line: matched records only lose the link (they stay in the books); records created from the line (a
    categorization, a fee) are deleted unless asked to keep them. Refused while any of its records is reconciled, and without a
    reason (I8: the audit row names the records and keeps the reason)."""
    b, user, db = ctx
    ln = _line(db, b, oid, lock=True)
    L.check(b, "banking", ln.line_date)
    if ln.status not in ("matched", "categorized") or not ln.links:
        raise err(409, "not_categorized", "This line is not matched or categorized")
    links = list(ln.links)
    for x in links:
        BK.check_not_reconciled(db, ln.bank_account_id, x.key)
    reason = body.reason.strip()
    if not reason:
        raise err(422, "reason_required", "Say why this line is undone")
    book = {t.key: t for t in BK.reconcilable(db, b, db.get(BankAccount, ln.bank_account_id))}

    def said(x: BankLineLink) -> str:  # the record in words, as the account's transactions list names it
        t = book.get(x.key)
        what = f"{t.label} {t.number}".strip() if t else x.key
        return f"{what} {money(abs(x.amount))} ({x.origin})"
    deleted = []
    if body.delete_transaction:
        for x in links:
            if x.origin != "created":
                continue
            row = db.get(BK.RECORD_MODELS[x.kind], uuid.UUID(x.record_id)) if x.kind in BK.RECORD_MODELS else None
            if row is None:
                continue
            if isinstance(row, BankEntry):
                _entry_frozen(db, row)
            others = db.scalar(select(func.count()).select_from(BankLineLink).where(
                BankLineLink.kind == x.kind, BankLineLink.record_id == x.record_id, BankLineLink.line_id != ln.id))
            if others:  # linked to another line as well: it stays
                continue
            _check_record_lock(b, row)  # deleting it is refused in a locked period, as its own delete route refuses
            db.delete(row)
            deleted.append(x)
    summary = "Undone: " + ", ".join(said(x) for x in links)
    if deleted:
        summary += "; deleted " + ", ".join(said(x).rsplit(" (", 1)[0] for x in deleted)
    summary += f". Reason: {reason}"
    BK.reopen(ln)
    db.flush()
    BK.suggest(db, b, [ln])
    _log(db, user, b, request, "bank.uncategorize", "statement_line", ln.id, ln.description[:80], summary)
    db.commit()
    return BK.line_out(ln)


def _check_record_lock(b: Business, row: Any) -> None:  # noqa: ANN401
    """The transaction lock of a record's own module on its date (routers/money.py checks the same on delete)."""
    if isinstance(row, Payment):
        L.check(b, "sales" if row.direction == "inward" else "purchases", row.pay_date)
    elif isinstance(row, Expense):
        L.check(b, "purchases", row.expense_date)
    elif isinstance(row, OtherIncome):
        L.check(b, "banking", row.income_date)
    elif isinstance(row, BankEntry):
        L.check(b, "banking", row.entry_date)


class ExcludeIn(BaseModel):
    reason: str = ""
    note: str = Field("", max_length=1000)


def _exclude(ln: BankStatementLine, restore: bool, body: ExcludeIn) -> str:
    """Exclude (with a reason) or restore one line; returns the audit summary."""
    if restore:
        if ln.status != "excluded":
            raise err(409, "not_excluded", "This line is not excluded")
        was = BK.EXCLUDE_REASONS.get(ln.exclude_reason, ln.exclude_reason or "no reason")
        ln.status, ln.exclude_reason, ln.note = "uncategorized", "", ""
        return f"Restored (was excluded: {was})"
    if ln.status != "uncategorized":
        raise err(409, "already_done", "Undo the match or categorization first")
    if body.reason not in BK.EXCLUDE_REASONS:
        raise err(422, "reason_required", "Choose why this line is left out of the books")
    if body.reason == "other" and not body.note.strip():
        raise err(422, "note_required", "Say why this line is left out of the books")
    ln.status, ln.exclude_reason, ln.note, ln.flag, ln.exception = "excluded", body.reason, body.note.strip(), "", {}
    return f"Excluded: {BK.EXCLUDE_REASONS[body.reason]}" + (f" ({ln.note})" if ln.note else "")


@router.post("/statement-lines/{oid}/exclude")
def exclude_line(oid: str, request: Request, restore: bool = False, body: ExcludeIn | None = None,
                 ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    ln = _line(db, b, oid, lock=True)
    BK.check_open(db.get(BankAccount, ln.bank_account_id))
    summary = _exclude(ln, restore, body or ExcludeIn())
    _log(db, user, b, request, "bank.restore" if restore else "bank.exclude", "statement_line", ln.id, ln.description[:80],
         summary)
    db.commit()
    return BK.line_out(ln)


class BulkIn(BaseModel):
    action: Literal["exclude", "restore", "flag", "unflag"]
    line_ids: list[str] = Field(min_length=1, max_length=2000)
    reason: str = ""
    note: str = Field("", max_length=1000)


@router.post("/bank-accounts/{oid}/statement-lines/bulk")
def bulk_lines(oid: str, body: BulkIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Exclude (with one reason), restore, flag for investigation or clear the flag on several lines in one transaction:
    all of them or none (the first refusal names its line)."""
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    ids = [as_uuid(x) for x in body.line_ids]
    lines = list(db.scalars(select(BankStatementLine).where(BankStatementLine.id.in_(ids)).with_for_update()))
    if len(lines) != len(set(ids)) or any(ln.bank_account_id != bank.id for ln in lines):
        raise err(404, "not_found", "Some statement lines are not in this account")
    for ln in lines:
        try:
            if body.action in ("exclude", "restore"):
                summary = _exclude(ln, body.action == "restore", ExcludeIn(reason=body.reason, note=body.note))
            elif body.action == "flag":
                if ln.status != "uncategorized":
                    raise err(409, "already_done", "Only lines still to process can be marked for investigation")
                ln.flag, ln.note = "investigate", body.note.strip() or ln.note
                summary = "Marked for investigation" + (f": {ln.note}" if ln.note else "")
            else:
                ln.flag = ""
                summary = "Investigation mark cleared"
        except Exception as e:
            detail = getattr(e, "detail", None)
            if isinstance(detail, dict):
                detail["message"] = f"{ln.line_date.strftime('%d-%m-%Y')} {ln.description[:60]}: {detail['message']}"
            raise
        _log(db, user, b, request, f"bank.{body.action}", "statement_line", ln.id, ln.description[:80], summary)
    db.commit()
    return {"done": len(lines), "action": body.action}


class FlagIn(BaseModel):
    flag: Literal["investigate", ""] = "investigate"
    note: str = Field("", max_length=1000)


@router.post("/statement-lines/{oid}/flag")
def flag_line(oid: str, body: FlagIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Review later: mark a line still to process for investigation, with what is missing (or clear the mark)."""
    b, user, db = ctx
    ln = _line(db, b, oid, lock=True)
    if body.flag and ln.status != "uncategorized":
        raise err(409, "already_done", "Only lines still to process can be marked for investigation")
    ln.flag = body.flag
    if body.note.strip() or not body.flag:
        ln.note = body.note.strip()
    _log(db, user, b, request, "bank.flag" if body.flag else "bank.unflag", "statement_line", ln.id, ln.description[:80],
         ("Marked for investigation" + (f": {ln.note}" if ln.note else "")) if body.flag else "Investigation mark cleared")
    db.commit()
    return BK.line_out(ln)


# ---------------------------------------------------------------- statement integrity and opening balance
@router.get("/bank-accounts/{oid}/integrity")
def statement_integrity(oid: str, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    b, _, db = ctx
    return BK.integrity(db, _bank(db, b, oid))


@router.get("/bank-accounts/{oid}/opening-suggestion")
def opening_suggestion(oid: str, on: date | None = Query(None, alias="date"), ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """What the opening balance should be on a date, from the imported statement: the balance at the start of that day.
    Default date: the first day of the month of the first statement line (when no line falls before it)."""
    b, _, db = ctx
    bank = _bank(db, b, oid)
    lines = BK.statement_lines(db, bank)
    if on is None:
        on = OV.default_opening_date(bank, lines)
    if on is None:
        return {"date": None, "balance": None, "source": "import a statement first", "book_before": [], "lines_before": 0,
                "current": {"opening_date": iso(bank.opening_date), "opening_balance": money(bank.opening_balance)}}
    bal, source = BK.statement_balance_at_start(db, bank, on)
    book_before = [t.out() for t in BK.book_transactions(db, b, bank) if t.kind != "opening" and t.d < on]
    return {"date": iso(on), "balance": money(bal), "source": source, "book_before": book_before,
            "lines_before": sum(1 for x in lines if x.line_date < on and x.status != "excluded"),
            "has_reconciliation": bool(db.scalar(select(func.count()).select_from(BankReconciliation).where(
                BankReconciliation.bank_account_id == bank.id))),
            "current": {"opening_date": iso(bank.opening_date), "opening_balance": money(bank.opening_balance)}}


class OpeningIn(BaseModel):
    opening_date: date
    opening_balance: Decimal


@router.put("/bank-accounts/{oid}/opening")
def set_opening(oid: str, body: OpeningIn, request: Request, ctx=Depends(biz_manager)) -> dict[str, Any]:  # noqa: ANN001
    """Set the account's opening balance and date (it posts against Opening Balance Offset in the ledger)."""
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    check_opening_change(db, b, bank, body.opening_date, r2(body.opening_balance))
    old = f"{money(bank.opening_balance)} on {iso(bank.opening_date) or '-'}"
    bank.opening_date, bank.opening_balance = body.opening_date, r2(body.opening_balance)
    _log(db, user, b, request, "bank.opening", "bank_account", bank.id, bank.name,
         f"Opening balance {old} -> {money(bank.opening_balance)} on {iso(bank.opening_date)}")
    db.commit()
    return {**bank_out(bank), "integrity": BK.integrity(db, bank)}


def check_opening_change(db: Session, b: Business, bank: BankAccount, new_date: date | None, new_balance: Decimal) -> None:
    """An opening balance cannot move under a reconciliation, nor into or out of a locked Banking period."""
    if new_date == bank.opening_date and new_balance == bank.opening_balance:
        return
    if db.scalar(select(func.count()).select_from(BankReconciliation).where(BankReconciliation.bank_account_id == bank.id)):
        raise err(409, "reconciled", "This account has reconciliations; undo and delete them before changing its opening balance")
    items = BK.opening_items(db, bank)
    if items and (new_date is None or any(x.item_date >= new_date for x in items)):
        raise err(422, "opening_items", "Items outstanding at the opening date must be dated before it; change or remove "
                                        "them first (Reconcile tab)")
    L.check(b, "banking", *[d for d in (bank.opening_date, new_date) if d])


# ---------------------------------------------------------------- bank rules 2.0 (BK2-05, services/bank_rules)
class RuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    kind: Literal["matching", "posting"] = "posting"
    bank_account_id: str | None = None
    direction: Literal["deposit", "withdrawal", "any"] = "any"
    conditions: dict[str, Any] | None = None  # {"all" | "any": [{field, op, value} | group]}
    action: dict[str, Any] = Field(default_factory=dict)
    mode: Literal["suggest", "ready"] | None = None
    status: Literal["active", "disabled"] = "active"
    priority: int | None = Field(None, ge=0, le=100000)
    stop: bool = True
    note: str = Field("", max_length=500)  # why it changes (kept on the version and in the audit)
    acknowledge_conflicts: bool = False  # saving an active ready rule that other rules contradict
    # the first rule format (BK2-01..04 callers): one text test and an amount range, used when `conditions` is not given
    field: Literal["description", "reference"] = "description"
    operator: Literal["contains", "starts_with", "equals"] = "contains"
    value: str | None = Field(None, max_length=200)
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None
    auto_apply: bool | None = None
    position: int | None = None


def rule_out(r: BankRule, names: BR.Names, st: dict[str, Any] | None = None) -> dict[str, Any]:
    out = {"id": str(r.id), "name": r.name, "kind": r.kind, "bank_account_id": str(r.bank_account_id) if r.bank_account_id else None,
           "direction": r.direction, "conditions": r.conditions or {}, "action": r.action or {}, "mode": r.mode, "status": r.status,
           "version": r.version, "priority": r.priority, "stop": bool(r.stop), "sentence": BR.sentence(r, names),
           "problems": BR.problems(r, names), "auto_apply": r.mode == "ready", "position": r.priority,
           "created_at": iso(r.created_at), "updated_at": iso(r.updated_at)}
    if st is not None:
        out["stats"] = st
    return out


def _rule(db: Session, b: Business, oid: str) -> BankRule:
    r = db.get(BankRule, as_uuid(oid))
    if r is None or r.business_id != b.id:
        raise err(404, "not_found", "Rule not found")
    return r


def _apply_rule(db: Session, b: Business, r: BankRule, body: RuleIn, *, new: bool) -> None:
    """Check the body and put it on the rule (conditions and action normalised by services/bank_rules)."""
    tree = body.conditions
    if tree is None:
        if not (body.value or "").strip():
            raise err(422, "invalid_condition", "Add at least one condition")
        tree = BR.legacy_conditions(body.field, body.operator, body.value, body.amount_min, body.amount_max)
    conditions = BR.validate_conditions(db, b, tree)
    action = BR.validate_action(db, b, body.kind, body.direction, body.action)
    r.bank_account_id = _bank(db, b, body.bank_account_id).id if body.bank_account_id else None
    r.name, r.kind, r.direction, r.conditions, r.action = body.name.strip(), body.kind, body.direction, conditions, action
    r.mode = body.mode or ("ready" if body.auto_apply else "suggest")
    r.status, r.stop = body.status, body.stop
    if body.priority is not None:
        r.priority = body.priority
    elif body.position is not None:
        r.priority = body.position
    elif new:  # last of its kind
        top = db.scalar(select(func.max(BankRule.priority)).where(BankRule.business_id == b.id, BankRule.kind == body.kind))
        r.priority = (top + 1) if top is not None else 0


GATED = ("kind", "bank_account_id", "direction", "conditions", "action", "mode", "status", "priority", "stop")


def _gate(db: Session, b: Business, r: BankRule, ack: bool, before: dict[str, Any] | None) -> None:
    """An active ready rule that other active rules contradict on lines still to process saves only with the conflicts
    acknowledged (409 rule_conflicts with the count and sample lines otherwise). Checked when such a rule is made, switched
    on, made ready, or its conditions, outcome or order change."""
    if r.status != "active" or r.mode != "ready" or ack:
        return
    if before is not None and all(before.get(k) == BR.snapshot(r).get(k) for k in GATED):
        return
    sim = BR.simulate(db, b, r, "unprocessed")
    n = sim["conflicts"]["count"]
    if n:
        raise err(409, "rule_conflicts", f"On {n} line{'s' if n > 1 else ''} still to process another active rule says "
                                         "something else. Look at them, then save again to acknowledge the conflicts",
                  conflicts=n, items=sim["conflicts"]["items"][:10])


@router.get("/bank-rules")
def list_rules(ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    """Matching rules then posting rules, each in priority order, with their sentence, problems (what they name was
    deleted) and, over the lines still to process, how many each catches, carries its suggestion and conflicts on."""
    b, _, db = ctx
    rules = BR.order(list(db.scalars(select(BankRule).where(BankRule.business_id == b.id))))
    names = BR.Names.load(db, b)
    st = BR.stats(db, b, rules) if rules else {}
    return [rule_out(r, names, st.get(str(r.id))) for r in rules]


@router.get("/bank-rules/meta")
def rules_meta(ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """What the condition builder offers: fields with their tests, channels, allocation options."""
    return {"fields": [{"key": k, "label": v["label"], "type": v["type"], "ops": list(BR.OPS_BY_TYPE[v["type"]])}
                       for k, v in BR.FIELDS.items()],
            "ops": BR.OP_WORDS, "channels": [{"key": k, "label": v} for k, v in BK.N.CHANNELS.items() if k != "unknown"],
            "allocate": [{"key": k, "label": v} for k, v in BR.ALLOCATE.items()], "max_depth": BR.MAX_DEPTH,
            "max_conditions": BR.MAX_CONDITIONS}


@router.post("/bank-rules", status_code=201)
def create_rule(body: RuleIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    r = BankRule(id=uuid.uuid4(), tenant_id=b.tenant_id, business_id=b.id, name="", version=1)
    _apply_rule(db, b, r, body, new=True)
    _gate(db, b, r, body.acknowledge_conflicts, None)
    db.add(r)
    db.flush()
    who = user.display_name or user.email
    names = BR.Names.load(db, b)
    BR.add_version(db, r, who, body.note.strip() or "Created")
    _rerun_rules(db, b)
    _log(db, user, b, request, "bank_rule.create", "bank_rule", r.id, r.name, f"Rule {r.name} (v1): {BR.sentence(r, names)}"
         + (f" ({body.note.strip()})" if body.note.strip() else ""))
    db.commit()
    return rule_out(r, names)


@router.put("/bank-rules/{oid}")
def update_rule(oid: str, body: RuleIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Change a rule: a new version row with the whole rule and what changed (audited). Saving it unchanged writes no version."""
    b, user, db = ctx
    r = _rule(db, b, oid)
    before = BR.snapshot(r)
    _apply_rule(db, b, r, body, new=False)
    names = BR.Names.load(db, b)
    after = BR.snapshot(r)
    if before == after:
        _log(db, user, b, request, "bank_rule.update", "bank_rule", r.id, r.name, "Saved unchanged")
        db.commit()
        return rule_out(r, names)
    _gate(db, b, r, body.acknowledge_conflicts, before)
    r.version += 1
    change = BR.what_changed(before, after, names)
    note = body.note.strip()
    BR.add_version(db, r, user.display_name or user.email, f"{note}: {change}" if note else change)
    _rerun_rules(db, b)
    _log(db, user, b, request, "bank_rule.update", "bank_rule", r.id, r.name, f"v{r.version}: {change}" + (f" ({note})" if note else ""))
    db.commit()
    return rule_out(r, names)


@router.delete("/bank-rules/{oid}", status_code=204)
def delete_rule(oid: str, request: Request, reason: str = Query("", max_length=500), ctx=Depends(biz_member)) -> None:  # noqa: ANN001
    b, user, db = ctx
    r = _rule(db, b, oid)
    names = BR.Names.load(db, b)
    _log(db, user, b, request, "bank_rule.delete", "bank_rule", r.id, r.name,
         f"Rule deleted at v{r.version}: {BR.sentence(r, names)}" + (f" ({reason.strip()})" if reason.strip() else ""))
    db.delete(r)
    db.flush()
    _rerun_rules(db, b)
    db.commit()


@router.get("/bank-rules/{oid}/versions")
def rule_versions(oid: str, ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    """The rule's history, newest first: who changed it, when, why, and the whole rule as it was (its sentence too)."""
    b, _, db = ctx
    r = _rule(db, b, oid)
    names = BR.Names.load(db, b)
    return [{"version": v.version, "changed_by": v.changed_by, "changed_at": iso(v.changed_at), "note": v.note,
             "current": v.version == r.version, "snapshot": v.snapshot, "sentence": BR.sentence(v.snapshot, names)}
            for v in db.scalars(select(BankRuleVersion).where(BankRuleVersion.rule_id == r.id)
                                .order_by(BankRuleVersion.version.desc()))]


class RollbackIn(BaseModel):
    version: int = Field(ge=1)
    note: str = Field("", max_length=500)
    acknowledge_conflicts: bool = False


def _body_of(snap: dict[str, Any]) -> RuleIn:
    return RuleIn(name=snap["name"], kind=snap["kind"], bank_account_id=snap.get("bank_account_id"), direction=snap["direction"],
                  conditions=snap["conditions"], action=snap["action"], mode=snap["mode"], status=snap["status"],
                  priority=snap["priority"], stop=snap["stop"])


@router.post("/bank-rules/{oid}/rollback")
def rollback_rule(oid: str, body: RollbackIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Put the rule back as it was in an earlier version: the snapshot is checked again (what it names must still exist) and
    saved as a new version, so the history keeps every step (audited)."""
    b, user, db = ctx
    r = _rule(db, b, oid)
    v = db.scalar(select(BankRuleVersion).where(BankRuleVersion.rule_id == r.id, BankRuleVersion.version == body.version))
    if v is None:
        raise err(404, "not_found", f"Version {body.version} of this rule was not found")
    if v.version == r.version:
        raise err(409, "current", "That is the version in use")
    before = BR.snapshot(r)
    _apply_rule(db, b, r, _body_of(v.snapshot), new=False)
    _gate(db, b, r, body.acknowledge_conflicts, before)
    r.version += 1
    names = BR.Names.load(db, b)
    change = BR.what_changed(before, BR.snapshot(r), names) or "no difference"
    note = body.note.strip()
    BR.add_version(db, r, user.display_name or user.email, f"Rolled back to version {v.version}" + (f" ({note})" if note else "")
                   + f": {change}")
    _rerun_rules(db, b)
    _log(db, user, b, request, "bank_rule.rollback", "bank_rule", r.id, r.name,
         f"Rolled back to version {v.version} (now v{r.version}): {change}" + (f" ({note})" if note else ""))
    db.commit()
    return rule_out(r, names)


class ReorderIn(BaseModel):
    kind: Literal["matching", "posting"]
    ids: list[str] = Field(min_length=1, max_length=500)


@router.post("/bank-rules/reorder")
def reorder_rules(body: ReorderIn, request: Request, ctx=Depends(biz_member)) -> list[dict[str, Any]]:  # noqa: ANN001
    """Set the order of one kind's rules (all of them, first = priority 0). Each rule whose priority changes gets a version."""
    b, user, db = ctx
    rules = {str(r.id): r for r in db.scalars(select(BankRule).where(BankRule.business_id == b.id, BankRule.kind == body.kind))}
    if sorted(body.ids) != sorted(rules):
        raise err(422, "invalid_order", f"Send every {body.kind} rule once, in the new order")
    who = user.display_name or user.email
    moved = []
    for i, rid in enumerate(body.ids):
        r = rules[rid]
        if r.priority != i:
            was = r.priority
            moved.append(f"{r.name} {was} -> {i}")
            r.priority = i
            r.version += 1
            BR.add_version(db, r, who, f"Order changed: priority {was} -> {i}")
    if moved:
        _rerun_rules(db, b)
        _log(db, user, b, request, "bank_rule.reorder", "bank_account", b.id, f"{body.kind} rules", "Order: " + "; ".join(moved))
    db.commit()
    return list_rules((b, user, db))


class SimulateIn(BaseModel):
    rule: RuleIn | None = None  # a draft (the editor's form); with rule_id, the draft of that rule's next version
    rule_id: str | None = None  # a saved rule as it is
    scope: Literal["unprocessed", "all"] = "unprocessed"
    bank_account_id: str | None = None


@router.post("/bank-rules/simulate")
def simulate_rule(body: SimulateIn, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """Run a rule over the statement lines without changing anything (I1): lines it catches, where it would be the
    suggestion (or what comes first), conflicts with other active rules, and with scope `all` how often it agrees with what
    the person did on lines already processed. Everything is rolled back; nothing is posted, linked or audited."""
    b, _, db = ctx
    saved = _rule(db, b, body.rule_id) if body.rule_id else None
    if body.rule is None and saved is None:
        raise err(422, "no_rule", "Give the rule to simulate")
    draft = BankRule(id=saved.id if saved else uuid.uuid4(), tenant_id=b.tenant_id, business_id=b.id, name="",
                     version=saved.version if saved else 1, priority=saved.priority if saved else 0)
    try:
        _apply_rule(db, b, draft, body.rule if body.rule is not None else _body_of(BR.snapshot(saved)), new=saved is None)
        bank_id = _bank(db, b, body.bank_account_id).id if body.bank_account_id else None
        return BR.simulate(db, b, draft, body.scope, bank_id)
    finally:
        db.rollback()


@router.post("/bank-rules/describe")
def describe_rule(body: RuleIn, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """The rule editor asks while the person types: the draft's sentence, or why Save would refuse it (200 with `ok` false
    and the error, as the review drawer's preview does). Saves nothing."""
    b, _, db = ctx
    draft = BankRule(id=uuid.uuid4(), tenant_id=b.tenant_id, business_id=b.id, name="", version=1, priority=0)
    try:
        try:
            _apply_rule(db, b, draft, body, new=False)
        except HTTPException as e:
            detail = e.detail if isinstance(e.detail, dict) else {"code": "error", "message": str(e.detail)}
            return {"ok": False, "error": detail, "sentence": ""}
        names = BR.Names.load(db, b)
        return {"ok": True, "sentence": BR.sentence(draft, names), "problems": BR.problems(draft, names),
                "conditions": draft.conditions, "action": draft.action}
    finally:
        db.rollback()


def _rerun_rules(db: Session, b: Business) -> None:
    """Suggestions follow the rules and the remembered counterparties: re-run them over every line still to process."""
    db.flush()  # the session does not autoflush: rules and lines just changed are read as they are now
    BK.apply_rules(db, b, list(db.scalars(select(BankStatementLine).where(BankStatementLine.business_id == b.id,
                                                                          BankStatementLine.status == "uncategorized"))))


# ---------------------------------------------------------------- remembered counterparties (BK2-02)
@router.get("/counterparties")
def list_counterparties(ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    b, _, db = ctx
    rows = db.scalars(select(BankCounterparty).where(BankCounterparty.business_id == b.id)
                      .order_by(BankCounterparty.disabled, BankCounterparty.times_used.desc(), BankCounterparty.identifier))
    return [BK.counterparty_out(db, c) for c in rows]


class CounterpartyIn(BaseModel):
    entry_type: str
    party_id: str | None = None
    category_id: str | None = None
    account_id: str | None = None
    own_bank_account_id: str | None = None
    payee: str = Field("", max_length=200)
    disabled: bool = False


def _counterparty(db: Session, b: Business, oid: str) -> BankCounterparty:
    cp = db.get(BankCounterparty, as_uuid(oid))
    if cp is None or cp.business_id != b.id:
        raise err(404, "not_found", "Remembered payee not found")
    return cp


@router.put("/counterparties/{oid}")
def update_counterparty(oid: str, body: CounterpartyIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Change what a remembered payee is recorded as, or switch it off (it then suggests nothing)."""
    b, user, db = ctx
    cp = _counterparty(db, b, oid)
    t = BK.ENTRY_TYPES.get(body.entry_type)
    if t is None:
        raise err(422, "invalid_type", "Choose what this payee's lines are")
    targets = {k: v for k, v in (("party_id", body.party_id), ("category_id", body.category_id), ("account_id", body.account_id),
                                 ("own_bank_account_id", body.own_bank_account_id)) if v}
    own = BK.bank_of_ledger_account(db, as_uuid(body.account_id)) if body.account_id else None
    if own is not None and own.business_id == b.id:  # one of the business's bank accounts: kept as that bank (a transfer)
        targets.pop("account_id")
        targets["own_bank_account_id"] = str(own.id)
    if len(targets) > 1:
        raise err(422, "one_target", "Choose one: a customer / vendor, a category, an account or one of your bank accounts")
    if t["creates"] == "payment" and "party_id" not in targets:
        raise err(422, "party_required", "Choose the customer or vendor")
    if t.get("transfer") and not ({"account_id", "own_bank_account_id"} & targets.keys()):
        raise err(422, "transfer_account", "Choose the account the money moves to or from")
    for k, model in (("party_id", Party), ("category_id", Category), ("account_id", Account), ("own_bank_account_id", BankAccount)):
        if k in targets:
            row = db.get(model, as_uuid(targets[k]))
            if row is None or row.business_id != b.id:
                raise err(422, "invalid_target", "That customer, vendor, category or account was not found")
    before = f"{BK.ENTRY_TYPES.get(cp.entry_type, {}).get('label', cp.entry_type)} {cp.label}".strip()
    was_disabled = cp.disabled
    cp.entry_type = body.entry_type
    for k in ("party_id", "category_id", "account_id", "own_bank_account_id"):
        setattr(cp, k, as_uuid(targets[k]) if k in targets else None)
    cp.payee, cp.disabled = body.payee.strip(), body.disabled
    db.flush()
    db.refresh(cp)
    out = BK.counterparty_out(db, cp)
    cp.label = (out["target"] or {}).get("name") or cp.payee
    after = f"{out['entry_label']} {cp.label}".strip()
    what = (f"Switched off {out['shown_as']}" if body.disabled and not was_disabled
            else f"Switched on {out['shown_as']}" if was_disabled and not body.disabled else "")
    if before != after:
        what = (what + "; " if what else "") + f"{out['shown_as']}: {before} -> {after}"
    _log(db, user, b, request, "bank.counterparty.update", "bank_counterparty", cp.id, out["shown_as"], what or "Saved unchanged")
    _rerun_rules(db, b)
    db.commit()
    return BK.counterparty_out(db, cp)


@router.delete("/counterparties/{oid}", status_code=204)
def delete_counterparty(oid: str, request: Request, ctx=Depends(biz_member)) -> None:  # noqa: ANN001
    """Forget a remembered payee. Lines already recorded stay as they are."""
    b, user, db = ctx
    cp = _counterparty(db, b, oid)
    shown = BK.counterparty_out(db, cp)["shown_as"]
    _log(db, user, b, request, "bank.counterparty.delete", "bank_counterparty", cp.id, shown,
         f"Forgot {shown} (was {BK.ENTRY_TYPES.get(cp.entry_type, {}).get('label', cp.entry_type)} {cp.label})".strip())
    db.delete(cp)
    db.flush()
    _rerun_rules(db, b)
    db.commit()


# ---------------------------------------------------------------- reconciliation (a checklist, BK2-06: services/bank_reconcile)
def _who(user) -> str:  # noqa: ANN001
    return (user.display_name or user.email or "")[:200]


def _open_rec(db: Session, bank: BankAccount) -> BankReconciliation | None:
    return db.scalar(select(BankReconciliation).where(BankReconciliation.bank_account_id == bank.id,
                                                      BankReconciliation.status.in_(("draft", "submitted"))).limit(1))


@router.get("/bank-accounts/{oid}/reconciliations")
def list_reconciliations(oid: str, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """The account's reconciliations (newest first) with who prepared, approved and finalised each, the earlier versions of
    reopened ones, and what the next one would start from."""
    b, _, db = ctx
    bank = _bank(db, b, oid)
    start, opening = BK.next_period_start(db, bank)
    rows = [BRC.out(db, b, r) for r in db.scalars(
        select(BankReconciliation).where(BankReconciliation.bank_account_id == bank.id)
        .order_by(BankReconciliation.end_date.desc(), BankReconciliation.created_at.desc()))]
    return {"items": rows, "next_start": iso(start), "next_opening": money(opening), "reviewer_required": BRC.reviewer_on(b),
            "proposal": BRC.proposal(db, b, bank), "versions": [BRC.version_out(v) for v in BRC.versions(db, bank)],
            "opening_items": [_opening_item_out(x) for x in BK.opening_items(db, bank)]}


@router.get("/bank-accounts/{oid}/reconciliation-proposal")
def reconciliation_proposal(oid: str, end_date: date | None = Query(None), ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """The closing balance the imported statement gives at the end of `end_date` (default: the last statement line's date)."""
    b, _, db = ctx
    return BRC.proposal(db, b, _bank(db, b, oid), end_date)


class ReconcileIn(BaseModel):
    end_date: date
    closing_balance: Decimal | None = None  # None: the imported statement's balance on the end date
    start_date: date | None = None
    note: str = ""


@router.post("/bank-accounts/{oid}/reconciliations", status_code=201)
def start_reconciliation(oid: str, body: ReconcileIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    if _open_rec(db, bank) is not None:
        raise err(409, "draft_open", "Finish or delete the reconciliation already in progress")
    start, opening = BK.next_period_start(db, bank)
    last = BK.last_reconciled(db, bank)
    if last and body.end_date <= last.end_date:
        raise err(422, "invalid_period", f"This account is reconciled up to {last.end_date.strftime('%d-%m-%Y')}")
    closing = body.closing_balance
    if closing is None:
        closing, source = BRC.statement_balance_at_end(db, bank, body.end_date)
        if closing is None:
            raise err(422, "closing_required", f"Type the closing balance from the bank's statement ({source})")
    r = BankReconciliation(tenant_id=b.tenant_id, business_id=b.id, bank_account_id=bank.id,
                           start_date=body.start_date or start or body.end_date.replace(day=1), end_date=body.end_date,
                           opening_balance=opening, closing_balance=r2(closing), note=body.note,
                           created_by=_who(user), created_by_id=str(user.id))
    if r.start_date > r.end_date:
        raise err(422, "invalid_period", "The end date is before the start of the period")
    # tick what the statement already confirms: book items linked in full to statement lines up to the end date
    done = BK.reconciled_keys(db, bank)
    r.cleared = sorted(k for k in BK.statement_cleared_keys(db, b, bank, body.end_date) if k not in done)
    db.add(r)
    db.flush()
    _log(db, user, b, request, "bank.reconcile_start", "bank_reconciliation", r.id, bank.name,
         f"Reconciliation {r.start_date.isoformat()} to {body.end_date.isoformat()} started, closing {money(r.closing_balance)}")
    db.commit()
    return BRC.out(db, b, r, full=True)


def _rec(db: Session, b: Business, oid: str) -> BankReconciliation:
    r = db.get(BankReconciliation, as_uuid(oid))
    if r is None or r.business_id != b.id:
        raise err(404, "not_found", "Reconciliation not found")
    return r


@router.get("/reconciliations/{oid}")
def get_reconciliation(oid: str, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    """A reconciliation with its checklist (n / 5 done), what blocks Finalise and the book items to tick."""
    b, _, db = ctx
    return BRC.out(db, b, _rec(db, b, oid), full=True)


class ReconcileUpdate(BaseModel):
    cleared: list[str] | None = None  # None: keep the ticks (those after a new end date drop off)
    closing_balance: Decimal | None = None
    end_date: date | None = None
    note: str | None = None


def _editable(r: BankReconciliation) -> None:
    if r.status == "submitted":
        raise err(409, "submitted", "It is waiting for review; the reviewer returns it to change it")
    if r.status != "draft":
        raise err(409, "reconciled", "Reopen the reconciliation to change it")


@router.put("/reconciliations/{oid}")
def update_reconciliation(oid: str, body: ReconcileUpdate, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Checklist items 1 and 4: the period's end date and closing balance, and the ticks. Any order, any time while open."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    _editable(r)
    bank = db.get(BankAccount, r.bank_account_id)
    changed = []
    if body.end_date and body.end_date != r.end_date:
        last = BK.last_reconciled(db, bank)
        if (last and body.end_date <= last.end_date) or body.end_date < r.start_date:
            raise err(422, "invalid_period", "The end date must be after the start of the period")
        changed.append(f"end date {r.end_date.isoformat()} -> {body.end_date.isoformat()}")
        r.end_date = body.end_date
    if body.closing_balance is not None and r2(body.closing_balance) != r.closing_balance:
        changed.append(f"closing {money(r.closing_balance)} -> {money(r2(body.closing_balance))}")
        r.closing_balance = r2(body.closing_balance)
    if body.note is not None:
        r.note = body.note
    allowed = {t.key for t in BK.reconcilable(db, b, bank, r.end_date)} - BK.reconciled_keys(db, bank, r.id)
    if body.cleared is None:
        r.cleared = sorted(k for k in (r.cleared or []) if k in allowed)
    else:
        bad = [k for k in body.cleared if k not in allowed]
        if bad:
            raise err(422, "invalid_transaction", "Some ticked transactions are not in this account up to the statement date")
        r.cleared = sorted(set(body.cleared))
    if changed:
        _log(db, user, b, request, "bank.reconcile_edit", "bank_reconciliation", r.id, bank.name, "; ".join(changed))
    db.commit()
    return BRC.out(db, b, r, full=True)


class AckIn(BaseModel):
    note: str = Field(min_length=3, max_length=1000)


@router.post("/reconciliations/{oid}/acknowledge")
def acknowledge_coverage(oid: str, body: AckIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Checklist item 2: accept the statement's coverage issues as they are now, with a note (audited). New issues need a
    new acknowledgement."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    _editable(r)
    issues, _ = BRC.View(db, b, r).coverage()
    if not issues:
        raise err(409, "nothing_to_acknowledge", "The statement has no coverage issues in this period")
    r.coverage_ack = {"keys": [i["key"] for i in issues], "note": body.note.strip(), "by": _who(user), "at": iso(utcnow())}
    _log(db, user, b, request, "bank.reconcile_ack", "bank_reconciliation", r.id, str(r.bank_account_id),
         f"Acknowledged {len(issues)} statement coverage issue(s): {body.note.strip()}")
    db.commit()
    return BRC.out(db, b, r, full=True)


def _ready(db: Session, b: Business, r: BankReconciliation) -> None:
    """The evidence lock on Finalise (and on Submit): every reason shown, the first as the error code."""
    blockers = BRC.View(db, b, r).blockers()
    if blockers:
        raise HTTPException(422, detail={"code": blockers[0]["code"], "message": "; ".join(x["message"] for x in blockers),
                                         "reasons": blockers})


@router.post("/reconciliations/{oid}/complete")
def complete_reconciliation(oid: str, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Finalise. Needs difference 0, every statement line up to the end date processed and the coverage checked or
    acknowledged; with reviews on (`banking.reconcile_reviewer`) it goes through submit and approve instead."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    if r.status == "reconciled":
        raise err(409, "reconciled", "Already reconciled")
    if BRC.reviewer_on(b):
        raise err(409, "review_required", "This business has reviews on: submit it, and a manager other than you approves it")
    _ready(db, b, r)
    BRC.finalise(db, b, r, _who(user))
    _log(db, user, b, request, "bank.reconcile", "bank_reconciliation", r.id, str(r.bank_account_id),
         f"Reconciled up to {r.end_date.isoformat()} (version {r.version}): {len(r.cleared)} transactions, closing "
         f"{money(r.closing_balance)}")
    db.commit()
    return BRC.out(db, b, r, full=True)


@router.post("/reconciliations/{oid}/submit")
def submit_reconciliation(oid: str, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """Maker: hand a ready reconciliation to a reviewer (reviews on only). It is frozen until approved or returned."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    if r.status != "draft":
        raise err(409, "not_draft", "Only a reconciliation in progress can be submitted")
    if not BRC.reviewer_on(b):
        raise err(409, "no_review", "Reviews are off for this business: finalise it")
    _ready(db, b, r)
    r.status, r.submitted_by, r.submitted_by_id, r.submitted_at, r.returned_note = "submitted", _who(user), str(user.id), utcnow(), ""
    _log(db, user, b, request, "bank.reconcile_submit", "bank_reconciliation", r.id, str(r.bank_account_id),
         f"Submitted for review: up to {r.end_date.isoformat()}, closing {money(r.closing_balance)}")
    db.commit()
    return BRC.out(db, b, r, full=True)


@router.post("/reconciliations/{oid}/approve")
def approve_reconciliation(oid: str, request: Request, ctx=Depends(biz_manager)) -> dict[str, Any]:  # noqa: ANN001
    """Checker: a manager other than the person who started it and the person who submitted it approves, which finalises
    it (the evidence is checked again)."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    if r.status != "submitted":
        raise err(409, "not_submitted", "Only a reconciliation waiting for review can be approved")
    if r.submitted_by_id == str(user.id):
        raise err(403, "same_user", "You submitted this reconciliation; a manager other than you approves it")
    if r.created_by_id and r.created_by_id == str(user.id):
        raise err(403, "same_user", "You started this reconciliation; a manager who did not prepare it approves it")
    _ready(db, b, r)
    r.approved_by, r.approved_by_id, r.approved_at = _who(user), str(user.id), utcnow()
    BRC.finalise(db, b, r, _who(user))
    _log(db, user, b, request, "bank.reconcile_approve", "bank_reconciliation", r.id, str(r.bank_account_id),
         f"Approved and finalised up to {r.end_date.isoformat()} (prepared by {r.submitted_by}, version {r.version})")
    db.commit()
    return BRC.out(db, b, r, full=True)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/reconciliations/{oid}/return")
def return_reconciliation(oid: str, body: ReasonIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    """The reviewer sends it back with what to change (a manager), or the person who submitted it takes it back."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    if r.status != "submitted":
        raise err(409, "not_submitted", "Only a reconciliation waiting for review can be returned")
    if r.submitted_by_id != str(user.id) and not at_least(user.level, "manager"):
        raise err(403, "forbidden", "A manager returns a reconciliation (or the person who submitted it takes it back)")
    who = r.submitted_by
    r.status, r.returned_note = "draft", body.reason.strip()
    r.submitted_by, r.submitted_by_id, r.submitted_at = "", "", None
    _log(db, user, b, request, "bank.reconcile_return", "bank_reconciliation", r.id, str(r.bank_account_id),
         f"Returned to {who or 'the preparer'}: {body.reason.strip()}")
    db.commit()
    return BRC.out(db, b, r, full=True)


@router.post("/reconciliations/{oid}/reopen")
def reopen_reconciliation(oid: str, body: ReasonIn, request: Request, ctx=Depends(biz_manager)) -> dict[str, Any]:  # noqa: ANN001
    """Reopen the latest finalised reconciliation (manager, reason required). Its statement stays as a version."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    bank = db.get(BankAccount, r.bank_account_id)
    last = BK.last_reconciled(db, bank)
    if r.status != "reconciled" or last is None or last.id != r.id:
        raise err(409, "not_latest", "Only the latest reconciliation can be reopened")
    ver = db.scalar(select(BankReconciliationVersion).where(BankReconciliationVersion.reconciliation_id == r.id)
                    .order_by(BankReconciliationVersion.version.desc()).limit(1))
    if ver is None:  # finalised before statements were kept: keep the statement as it stands now, before it opens
        snap = BRC.snapshot(db, b, r)
        snap["statement"].update(status="reconciled", version=max(r.version, 1), finalised_by=r.reconciled_by,
                                 finalised_at=iso(r.reconciled_at),
                                 note="Finalised before reports were kept: computed from the records when it was reopened.")
        ver = BankReconciliationVersion(tenant_id=r.tenant_id, business_id=r.business_id, bank_account_id=r.bank_account_id,
                                        reconciliation_id=r.id, version=max(r.version, 1), start_date=r.start_date,
                                        end_date=r.end_date, closing_balance=r.closing_balance, snapshot=snap,
                                        prepared_by=r.created_by or r.reconciled_by, approved_by=r.approved_by,
                                        finalised_by=r.reconciled_by, finalised_at=r.reconciled_at or utcnow())
        db.add(ver)
        r.version = ver.version
    ver.reopened_by, ver.reopened_at, ver.reopen_reason = _who(user), utcnow(), body.reason.strip()
    r.status, r.reconciled_by, r.reconciled_at, r.snapshot = "draft", "", None, {}
    r.submitted_by, r.submitted_by_id, r.submitted_at = "", "", None
    r.approved_by, r.approved_by_id, r.approved_at = "", "", None
    _log(db, user, b, request, "bank.reconcile_reopen", "bank_reconciliation", r.id, bank.name,
         f"Reopened (version {r.version} kept): {body.reason.strip()}")
    db.commit()
    return BRC.out(db, b, r, full=True)


@router.post("/reconciliations/{oid}/undo")
def undo_reconciliation(oid: str, body: ReasonIn, request: Request, ctx=Depends(biz_manager)) -> dict[str, Any]:  # noqa: ANN001
    """The first name of Reopen (kept for callers); a reason is required."""
    return reopen_reconciliation(oid, body, request, ctx)


@router.delete("/reconciliations/{oid}", status_code=204)
def delete_reconciliation(oid: str, request: Request, ctx=Depends(biz_member)) -> None:  # noqa: ANN001
    """Discard a reconciliation in progress. Versions kept from earlier finalisations stay."""
    b, user, db = ctx
    r = _rec(db, b, oid)
    if r.status == "submitted":
        raise err(409, "submitted", "It is waiting for review; return it first")
    if r.status != "draft":
        raise err(409, "reconciled", "Reopen the reconciliation first")
    _log(db, user, b, request, "bank.reconcile_discard", "bank_reconciliation", r.id, str(r.bank_account_id),
         f"Reconciliation up to {r.end_date.isoformat()} discarded")
    db.delete(r)
    db.commit()


def _statement_response(st: dict[str, Any], fmt: str, name: str) -> Any:  # noqa: ANN401
    if fmt == "csv":
        return Response(BRC.statement_csv(st), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
    return st


@router.get("/reconciliations/{oid}/statement")
def reconciliation_statement(oid: str, fmt: Literal["json", "csv"] = Query("json", alias="format"),
                             ctx=Depends(biz_viewer)) -> Any:  # noqa: ANN001, ANN401
    """The bank reconciliation statement: bank balance, deposits in transit, unpresented payments, adjusted balance, the
    balance as per books on the end date (the general ledger's engine), statement lines not in the books, difference. A
    finalised reconciliation returns the statement kept at finalise."""
    b, _, db = ctx
    r = _rec(db, b, oid)
    st = BRC.statement(db, b, r)
    return _statement_response(st, fmt, f"BRS {st.get('bank_key', '')} {r.end_date.isoformat()}")


@router.get("/bank-accounts/{oid}/reconciliation-versions")
def reconciliation_versions(oid: str, ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    b, _, db = ctx
    return [BRC.version_out(v) for v in BRC.versions(db, _bank(db, b, oid))]


@router.get("/reconciliation-versions/{oid}")
def reconciliation_version(oid: str, fmt: Literal["json", "csv"] = Query("json", alias="format"),
                           ctx=Depends(biz_viewer)) -> Any:  # noqa: ANN001, ANN401
    """One finalisation as it was kept: its statement and checklist, and who reopened it and why."""
    b, _, db = ctx
    v = db.get(BankReconciliationVersion, as_uuid(oid))
    if v is None or v.business_id != b.id:
        raise err(404, "not_found", "Version not found")
    o = BRC.version_out(v, full=True)
    if fmt == "csv":
        return _statement_response(o["statement"], fmt, f"BRS {o['statement'].get('bank_key', '')} {v.end_date.isoformat()} v{v.version}")
    return o


# ---------------------------------------------------------------- items outstanding at the opening date (BK2-06)
def _opening_item_out(x: BankOpeningItem) -> dict[str, Any]:
    return {"id": str(x.id), "key": f"opening_item:{x.id}", "date": iso(x.item_date), "description": x.description,
            "reference": x.reference, "amount": money(x.amount), "kind": "deposit" if x.amount > 0 else "cheque",
            "created_by": x.created_by}


class OpeningItemIn(BaseModel):
    item_date: date
    kind: Literal["cheque", "deposit"]  # a cheque issued (money still to leave) or a deposit made (still to arrive)
    amount: Decimal = Field(gt=0)
    description: str = Field("", max_length=300)
    reference: str = Field("", max_length=120)


def _opening_items_open(db: Session, b: Business, bank: BankAccount, d: date) -> None:
    """Items can change until the account's first reconciliation uses them, and only for dates before the opening date."""
    if db.scalar(select(func.count()).select_from(BankReconciliation).where(BankReconciliation.bank_account_id == bank.id)):
        raise err(409, "reconciled", "A reconciliation uses the items outstanding at the opening date; delete or reopen "
                                     "and delete it to change them")
    if bank.opening_date is None:
        raise err(422, "no_opening", "Set the account's opening balance and date first")
    if d >= bank.opening_date:
        raise err(422, "invalid_date", f"An item outstanding at the opening date is dated before "
                                       f"{bank.opening_date.strftime('%d-%m-%Y')}; later ones are ordinary transactions")
    L.check(b, "banking", bank.opening_date)


@router.get("/bank-accounts/{oid}/opening-items")
def list_opening_items(oid: str, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    b, _, db = ctx
    bank = _bank(db, b, oid)
    items = BK.opening_items(db, bank)
    total = sum((x.amount for x in items), Z)
    return {"items": [_opening_item_out(x) for x in items], "total": money(total),
            "bank_opening": money(bank.opening_balance - total), "book_opening": money(bank.opening_balance),
            "opening_date": iso(bank.opening_date),
            "editable": not db.scalar(select(func.count()).select_from(BankReconciliation).where(
                BankReconciliation.bank_account_id == bank.id))}


@router.post("/bank-accounts/{oid}/opening-items", status_code=201)
def add_opening_item(oid: str, body: OpeningItemIn, request: Request, ctx=Depends(biz_manager)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    bank = _bank(db, b, oid, writing=True)
    _opening_items_open(db, b, bank, body.item_date)
    x = BankOpeningItem(tenant_id=b.tenant_id, business_id=b.id, bank_account_id=bank.id, item_date=body.item_date,
                        description=body.description.strip(), reference=body.reference.strip(),
                        amount=r2(body.amount) * (-1 if body.kind == "cheque" else 1), created_by=_who(user))
    db.add(x)
    db.flush()
    _log(db, user, b, request, "bank.opening_item.create", "bank_opening_item", x.id, bank.name,
         f"Outstanding at opening: {body.kind} {money(x.amount)} of {body.item_date.isoformat()} {x.reference}".strip())
    _rerun_rules(db, b)
    db.commit()
    return _opening_item_out(x)


def _opening_item(db: Session, b: Business, oid: str) -> BankOpeningItem:
    x = db.get(BankOpeningItem, as_uuid(oid))
    if x is None or x.business_id != b.id:
        raise err(404, "not_found", "Item not found")
    return x


@router.put("/opening-items/{oid}")
def update_opening_item(oid: str, body: OpeningItemIn, request: Request, ctx=Depends(biz_manager)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    x = _opening_item(db, b, oid)
    bank = _bank(db, b, str(x.bank_account_id), writing=True)
    _opening_items_open(db, b, bank, body.item_date)
    before = f"{money(x.amount)} of {x.item_date.isoformat()}"
    amount = r2(body.amount) * (-1 if body.kind == "cheque" else 1)
    if amount != x.amount or body.item_date != x.item_date:
        BK.unlink(db, "opening_item", x.id)  # statement lines matched to it are processed again
    x.item_date, x.amount = body.item_date, amount
    x.description, x.reference = body.description.strip(), body.reference.strip()
    _log(db, user, b, request, "bank.opening_item.update", "bank_opening_item", x.id, bank.name,
         f"Outstanding at opening: {before} -> {money(x.amount)} of {x.item_date.isoformat()}")
    db.flush()
    _rerun_rules(db, b)
    db.commit()
    return _opening_item_out(x)


@router.delete("/opening-items/{oid}", status_code=204)
def delete_opening_item(oid: str, request: Request, ctx=Depends(biz_manager)) -> None:  # noqa: ANN001
    b, user, db = ctx
    x = _opening_item(db, b, oid)
    bank = _bank(db, b, str(x.bank_account_id), writing=True)
    _opening_items_open(db, b, bank, x.item_date)
    BK.unlink(db, "opening_item", x.id)
    _log(db, user, b, request, "bank.opening_item.delete", "bank_opening_item", x.id, bank.name,
         f"Outstanding at opening removed: {money(x.amount)} of {x.item_date.isoformat()} {x.reference}".strip())
    db.delete(x)
    db.flush()
    _rerun_rules(db, b)
    db.commit()


__all__ = ["router", "IntegrityError"]

from __future__ import annotations

import uuid

import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session, selectinload

from .. import audit
from .. import access as ACC
from ..db import get_db
from ..gst.periods import periods_covered
from ..gst.recon import parse_date
from ..gst.states import resolve_state
from ..invoice_service import InvoiceValidationError, compute_invoice, find_duplicate, save_invoice
from ..models import Invoice, User
from ..security import current_user
from ..schemas import InvoiceIn, InvoiceOut
from .common import get_taxpayer_or_404

router = APIRouter(prefix="/api/invoices", tags=["invoices"])

TEMPLATE_COLUMNS = [
    "invoice_no", "invoice_date", "doc_type", "supply_type", "party_name", "party_gstin", "place_of_supply",
    "reverse_charge", "itc_eligible", "hsn", "description", "uqc", "quantity", "taxable_value", "rate",
    "supply_nature", "cess", "original_invoice_no", "original_invoice_date", "zero_rated_lut", "itc_reversal_type",
    "shipping_bill_no", "shipping_bill_date", "port_code",
]


def _422(errors: list[dict]):
    raise HTTPException(422, {"errors": errors})


def _inv_event(db, request, user, tp, inv: Invoice, verb: str) -> None:
    kind = "sales" if inv.direction == "outward" else "purchase"
    audit.taxpayer_activity(db, request, user, tp, f"invoice.{verb}", "invoice", inv.id,
                            f"{inv.invoice_no} {inv.invoice_date.isoformat()} ({tp.gstin})",
                            f"{kind.capitalize()} {inv.doc_type.replace('_', ' ')} {inv.invoice_no} {verb}, value Rs {inv.invoice_value}",
                            {"direction": inv.direction, "doc_type": inv.doc_type, "return_period": inv.return_period})


@router.get("", response_model=dict)
def list_invoices(
    taxpayer_id: uuid.UUID, direction: str | None = None, period: str | None = None, quarterly: bool = False,
    doc_type: str | None = None, supply_type: str | None = None, search: str | None = None,
    skip: int = 0, limit: int = 100, db: Session = Depends(get_db),
):
    get_taxpayer_or_404(db, taxpayer_id)
    q = db.query(Invoice).filter(Invoice.taxpayer_id == taxpayer_id)
    if direction:
        q = q.filter(Invoice.direction == direction)
    if period:
        q = q.filter(Invoice.return_period.in_(periods_covered(period, quarterly)))
    if doc_type:
        q = q.filter(Invoice.doc_type == doc_type)
    if supply_type:
        q = q.filter(Invoice.supply_type == supply_type)
    if search:
        like = f"%{search}%"
        q = q.filter(Invoice.invoice_no.ilike(like) | Invoice.party_name.ilike(like) | Invoice.party_gstin.ilike(like))
    total = q.count()
    rows = (q.options(selectinload(Invoice.lines)).order_by(Invoice.invoice_date.desc(), Invoice.id.desc())
            .offset(skip).limit(min(limit, 500)).all())
    return {"total": total, "items": [InvoiceOut.model_validate(r) for r in rows]}


@router.post("", response_model=InvoiceOut, status_code=201)
def create_invoice(body: InvoiceIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    tp = get_taxpayer_or_404(db, body.taxpayer_id)
    try:
        inv = save_invoice(db, tp, body)
    except InvoiceValidationError as ex:
        db.rollback()
        _422(ex.errors)
    _inv_event(db, request, user, tp, inv, "created")
    db.commit()
    return InvoiceOut.model_validate(inv)


@router.get("/import/template", response_class=PlainTextResponse)
def import_template():
    sample = [
        "INV-001,2026-04-05,invoice,b2b,Acme Traders,27AAPFU0939F1ZV,27,N,Y,8471,Laptop,NOS,2,100000,18,taxable,0,,,N,,,,",
        "INV-001,2026-04-05,invoice,b2b,Acme Traders,27AAPFU0939F1ZV,27,N,Y,998314,Installation,NOS,1,5000,18,taxable,0,,,N,,,,",
    ]
    return "\n".join([",".join(TEMPLATE_COLUMNS), *sample]) + "\n"


def _b(v: str | None, default=False) -> bool:
    if v is None or v.strip() == "":
        return default
    return v.strip().upper() in ("Y", "YES", "TRUE", "1")


def _dec(v: str | None, field: str, default: str | None = None) -> Decimal:
    s = (v or "").replace(",", "").strip()
    if s == "":
        if default is None:
            raise ValueError(f"{field} is required")
        return Decimal(default)
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"{field}: '{v}' is not a number")


@router.post("/import")
async def import_csv(
    request: Request, taxpayer_id: uuid.UUID = Form(...), direction: str = Form(...), dry_run: bool = Form(False),
    file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user),
):
    tp = get_taxpayer_or_404(db, taxpayer_id)
    if direction not in ("outward", "inward"):
        raise HTTPException(422, "direction must be outward or inward")
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    rd = csv.DictReader(io.StringIO(raw))
    if not rd.fieldnames:
        raise HTTPException(422, "Empty CSV")
    cols = {c.strip().lower(): c for c in rd.fieldnames}
    missing = [c for c in ("invoice_no", "invoice_date", "hsn", "taxable_value", "rate") if c not in cols]
    if missing:
        raise HTTPException(422, f"Missing required column(s): {', '.join(missing)}")

    errors: list[dict] = []
    groups: dict[tuple, dict] = {}
    total_rows = 0
    for n, row in enumerate(rd, start=2):
        total_rows += 1
        g = lambda k: (row.get(cols[k]) if k in cols else None)  # noqa: E731
        g_ = lambda k: (g(k) or "").strip()  # noqa: E731
        inv_no = g_("invoice_no")
        row_errs: list[dict] = []

        def e(field, msg):
            row_errs.append({"row": n, "invoice_no": inv_no, "field": field, "message": msg})

        if not inv_no:
            e("invoice_no", "required")
        try:
            idate = parse_date(g_("invoice_date"))
        except Exception as ex:
            idate = None
            e("invoice_date", str(ex))
        try:
            line = {
                "hsn": g_("hsn"), "description": g_("description") or None, "uqc": g_("uqc") or "NOS",
                "quantity": _dec(g("quantity"), "quantity", "1"), "taxable_value": _dec(g("taxable_value"), "taxable_value"),
                "rate": _dec(g("rate"), "rate"), "supply_nature": g_("supply_nature").lower() or "taxable",
                "cess": _dec(g("cess"), "cess", "0"),
            }
        except ValueError as ex:
            line = None
            e("line", str(ex))
        pos = None
        if g_("place_of_supply"):
            pos = resolve_state(g_("place_of_supply"))
            if not pos:
                e("place_of_supply", f"Unknown state '{g_('place_of_supply')}'")
        oidate = None
        if g_("original_invoice_date"):
            try:
                oidate = parse_date(g_("original_invoice_date"))
            except Exception as ex:
                e("original_invoice_date", str(ex))
        sbdate = None
        if g_("shipping_bill_date"):
            try:
                sbdate = parse_date(g_("shipping_bill_date"))
            except Exception as ex:
                e("shipping_bill_date", str(ex))
        if row_errs:
            errors.extend(row_errs)
            key = (inv_no, g_("doc_type").lower() or "invoice", g_("party_gstin").upper())
            groups.setdefault(key, {"rows": [], "bad": True})["bad"] = True
            continue
        key = (inv_no, g_("doc_type").lower() or "invoice", g_("party_gstin").upper())
        grp = groups.setdefault(key, {"rows": [], "bad": False})
        hdr = {
            "taxpayer_id": taxpayer_id, "direction": direction, "doc_type": g_("doc_type").lower() or "invoice",
            "supply_type": g_("supply_type").lower() or ("b2b" if g_("party_gstin") else ("b2cs" if direction == "outward" else "unregistered")),
            "invoice_no": inv_no, "invoice_date": idate, "party_name": g_("party_name") or None,
            "party_gstin": g_("party_gstin").upper(), "place_of_supply": pos,
            "reverse_charge": _b(g("reverse_charge")), "itc_eligible": _b(g("itc_eligible"), True),
            "zero_rated_lut": _b(g("zero_rated_lut")), "itc_reversal_type": g_("itc_reversal_type") or None,
            "original_invoice_no": g_("original_invoice_no") or None, "original_invoice_date": oidate,
            "shipping_bill_no": g_("shipping_bill_no") or None, "shipping_bill_date": sbdate, "port_code": g_("port_code") or None,
        }
        if grp["rows"] and grp["rows"][0][1]["invoice_date"] != idate:
            errors.append({"row": n, "invoice_no": inv_no, "field": "invoice_date", "message": "Rows of one invoice must share the same date"})
            grp["bad"] = True
        grp["rows"].append((n, hdr, line))

    created, failed = 0, 0
    for key, grp in groups.items():
        rows = grp["rows"]
        if grp["bad"] or not rows:
            failed += 1
            continue
        first_row, hdr, _ = rows[0]
        try:
            payload = InvoiceIn(**hdr, lines=[r[2] for r in rows])
            calc = compute_invoice(tp, payload)
            if find_duplicate(db, calc["header"]):
                raise InvoiceValidationError([{"field": "invoice_no", "message": "Duplicate invoice already exists"}])
            if not dry_run:
                save_invoice(db, tp, payload)
            created += 1
        except InvoiceValidationError as ex:
            failed += 1
            for er in ex.errors:
                errors.append({"row": first_row, "invoice_no": key[0], **er})
        except ValidationError as ex:
            failed += 1
            for er in ex.errors():
                errors.append({"row": first_row, "invoice_no": key[0], "field": ".".join(str(x) for x in er["loc"]), "message": er["msg"]})
    if not dry_run:
        if created:
            audit.taxpayer_activity(db, request, user, tp, "invoice.imported", "taxpayer", tp.id, f"{tp.legal_name} ({tp.gstin})",
                                    f"Imported {created} {'sales' if direction == 'outward' else 'purchase'} document(s) from CSV",
                                    {"direction": direction, "created": created, "failed": failed})
        db.commit()
    errors.sort(key=lambda x: x["row"])
    return {"total_rows": total_rows, "invoices_found": len(groups), "created": created, "failed": failed,
            "errors": errors, "dry_run": dry_run}


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: uuid.UUID, db: Session = Depends(get_db)):
    inv = db.get(Invoice, invoice_id)
    if not inv or not ACC.can_open(db, inv.taxpayer_id):
        raise HTTPException(404, "Invoice not found")
    return InvoiceOut.model_validate(inv)


@router.put("/{invoice_id}", response_model=InvoiceOut)
def update_invoice(invoice_id: uuid.UUID, body: InvoiceIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    inv = db.get(Invoice, invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    tp = get_taxpayer_or_404(db, inv.taxpayer_id)
    body.taxpayer_id = tp.id
    try:
        save_invoice(db, tp, body, existing=inv)
    except InvoiceValidationError as ex:
        db.rollback()
        _422(ex.errors)
    _inv_event(db, request, user, tp, inv, "updated")
    db.commit()
    return InvoiceOut.model_validate(inv)


@router.delete("/{invoice_id}", status_code=204)
def delete_invoice(invoice_id: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    inv = db.get(Invoice, invoice_id)
    if not inv or not ACC.can_open(db, inv.taxpayer_id):
        raise HTTPException(404, "Invoice not found")
    _inv_event(db, request, user, inv.taxpayer, inv, "deleted")
    db.delete(inv)
    db.commit()

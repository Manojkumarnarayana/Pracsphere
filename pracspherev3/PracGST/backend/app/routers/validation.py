"""Data checks with explanations (gap1 P2-01): one-off field checks and a scan of a period's invoices."""
from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..gst import validation as V
from ..models import Invoice
from .common import get_taxpayer_or_404, require_period

router = APIRouter(prefix="/api/validate", tags=["data checks"])


class FieldsIn(BaseModel):
    gstin: str | None = Field(default=None, max_length=40)
    state_code: str | None = Field(default=None, max_length=40)
    hsn: str | None = Field(default=None, max_length=20)
    rate: str | None = Field(default=None, max_length=10)
    turnover: Decimal = Field(default=Decimal(0), ge=0)
    b2b: bool = True


@router.post("/fields")
def check_fields(body: FieldsIn):
    checks = V.check_fields(gstin=body.gstin, state_code=body.state_code, hsn=body.hsn, rate=body.rate,
                            turnover=body.turnover, b2b=body.b2b)
    return {"checks": checks, "ok": all(c["ok"] for c in checks)}


@router.get("/period")
def check_period(taxpayer_id: uuid.UUID, period: str, db: Session = Depends(get_db)):
    """Every invoice of the period (both directions) with the checks it fails. Only problems are listed."""
    tp = get_taxpayer_or_404(db, taxpayer_id)
    require_period(period)
    invs = (db.query(Invoice).options(selectinload(Invoice.lines))
            .filter(Invoice.taxpayer_id == tp.id, Invoice.return_period == period, Invoice.is_cancelled.is_(False))
            .order_by(Invoice.direction, Invoice.invoice_date, Invoice.invoice_no).all())
    rows = []
    for inv in invs:
        probs = V.scan_invoice(inv, tp.aggregate_turnover)
        if probs:
            rows.append({"invoice_id": inv.id, "direction": inv.direction, "invoice_no": inv.invoice_no,
                         "invoice_date": inv.invoice_date, "party_name": inv.party_name or "", "problems": probs})
    return {"taxpayer_id": tp.id, "period": period, "checked": len(invs), "with_problems": len(rows),
            "hsn_min_digits": V.hsn_min_digits(tp.aggregate_turnover), "rows": rows}

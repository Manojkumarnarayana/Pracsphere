"""Books vs filed returns and the GSTR-9 comparison (gap1 P2-01).

Filed GSTR-1 / GSTR-3B figures are typed in per month (no portal calls) and kept in `return_workings` with return types
`F-GSTR-1` / `F-GSTR-3B` (decision D35: inputs without an invoice source). The books side comes from the GSTR-1 and
GSTR-3B builders on PracGST's own registers; GSTR-2B ITC from the imported 2B rows. Pure logic: `gst/returns_recon.py`.
Outputs carry the gap1 P0-07 rate-set status (tax figures depend on the unverified set).
"""
from __future__ import annotations

import re
import uuid
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import audit, rate_register
from ..db import get_db
from ..gst import returns_recon as RR
from ..gst.gstr1 import build_gstr1
from ..gst.periods import fy_of_period, fy_periods, periods_covered
from ..invoice_service import get_setting
from ..models import Gstr2bEntry, ReturnWorking, Taxpayer, User
from ..security import current_user
from .common import get_taxpayer_or_404, require_period
from .gstr import _build3b, _cur_gt, _invoices, _quarterly

router = APIRouter(prefix="/api", tags=["annual return and reconciliation"])

FILED_TYPES = {"GSTR-1": "F-GSTR-1", "GSTR-3B": "F-GSTR-3B"}
HEADS = RR.HEADS


class FiledIn(BaseModel):
    taxpayer_id: uuid.UUID
    return_type: str  # GSTR-1 | GSTR-3B
    period: str  # MMYYYY
    figures: dict[str, Any]


def _num(v: Any, field: str) -> float:
    try:
        d = Decimal(str(v if v not in (None, "") else 0))
    except Exception:  # noqa: BLE001
        raise HTTPException(422, {"field": field, "message": "Enter a number"}) from None
    if abs(d) > Decimal("1e15"):
        raise HTTPException(422, {"field": field, "message": "Amount too large"})
    return float(round(d, 2))


def _heads_in(d: Any, field: str) -> dict:
    d = d if isinstance(d, dict) else {}
    return {h: _num(d.get(h), f"{field}.{h}") for h in HEADS}


def clean_figures(return_type: str, f: dict) -> dict:
    if return_type == "GSTR-1":
        return {"taxable": _num(f.get("taxable"), "taxable"), **_heads_in(f, "figures")}
    return {"taxable": _num(f.get("taxable"), "taxable"), "tax": _heads_in(f.get("tax"), "tax"),
            "itc": _heads_in(f.get("itc"), "itc")}


def _filed(db: Session, tp_id, return_type: str, period: str) -> dict | None:
    w = db.query(ReturnWorking).filter_by(taxpayer_id=tp_id, return_type=FILED_TYPES[return_type], period=period).first()
    return dict(w.data) if w and w.data else None


def books_month(db: Session, tp: Taxpayer, period: str) -> tuple[dict, dict]:
    """(GSTR-1 net liability from the books, GSTR-3B output tax and net ITC from the books) for one return period."""
    q = _quarterly(tp, None)
    g1 = build_gstr1(tp, _invoices(db, tp, periods_covered(period, q), "outward"), period, q, _cur_gt(db, tp, period))
    s = g1["summary"]
    books1 = {"taxable": s["net_taxable"], "igst": s["net_igst"], "cgst": s["net_cgst"], "sgst": s["net_sgst"],
              "cess": s["net_cess"]}
    b3 = _build3b(db, tp, period, q)
    t31 = b3["tables"]["3.1"]
    tax = {h: round(float(t31["a_outward_taxable"].get(h, 0)) + float(t31["b_zero_rated"].get(h, 0)), 2) for h in HEADS}
    itc = {h: round(float(b3["tables"]["4"]["C_net_itc"].get(h, 0)), 2) for h in HEADS}
    taxable = round(float(t31["a_outward_taxable"].get("taxable", 0)) + float(t31["b_zero_rated"].get("taxable", 0)), 2)
    return books1, {"taxable": taxable, "tax": tax, "itc": itc}


def itc_2b(db: Session, tp: Taxpayer, periods: list[str]) -> dict | None:
    rows = db.query(Gstr2bEntry).filter(Gstr2bEntry.taxpayer_id == tp.id, Gstr2bEntry.period.in_(periods),
                                        Gstr2bEntry.source == "2B").all()
    if not rows:
        return None
    out = {h: 0.0 for h in HEADS}
    for e in rows:
        if not e.itc_available:
            continue
        s = -1 if e.doc_type == "credit_note" else 1
        for h in HEADS:
            out[h] = round(out[h] + s * float(getattr(e, h) or 0), 2)
    return out


def _fy(fy: str) -> list[str]:
    if not re.fullmatch(r"\d{4}-\d{2}", fy or "") or int(fy[5:]) != (int(fy[:4]) + 1) % 100:
        raise HTTPException(422, "fy must look like 2025-26")
    return fy_periods(fy)


def _tol(db: Session) -> float:
    try:
        return float(get_setting(db, "tolerance_value"))
    except ValueError:
        return 1.0


def month_data(db: Session, tp: Taxpayer, period: str) -> dict:
    books1, books3b = books_month(db, tp, period)
    q = _quarterly(tp, None)
    return {"period": period, "books1": books1, "books3b": books3b, "filed1": _filed(db, tp.id, "GSTR-1", period),
            "filed3b": _filed(db, tp.id, "GSTR-3B", period), "itc_2b": itc_2b(db, tp, periods_covered(period, q))}


@router.get("/filed-summaries")
def list_filed(taxpayer_id: uuid.UUID, fy: str, db: Session = Depends(get_db)):
    tp = get_taxpayer_or_404(db, taxpayer_id)
    periods = _fy(fy)
    out = []
    for p in periods:
        out.append({"period": p, "gstr1": _filed(db, tp.id, "GSTR-1", p), "gstr3b": _filed(db, tp.id, "GSTR-3B", p)})
    return out


@router.put("/filed-summaries")
def put_filed(body: FiledIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    tp = get_taxpayer_or_404(db, body.taxpayer_id)
    if body.return_type not in FILED_TYPES:
        raise HTTPException(422, {"field": "return_type", "message": "return_type must be GSTR-1 or GSTR-3B"})
    require_period(body.period)
    data = clean_figures(body.return_type, body.figures or {})
    rt = FILED_TYPES[body.return_type]
    w = (db.query(ReturnWorking).filter_by(taxpayer_id=tp.id, return_type=rt, period=body.period).first()
         or ReturnWorking(taxpayer_id=tp.id, return_type=rt, period=body.period))
    w.data = data
    db.add(w)
    audit.record(db, actor=user, action="filed_summary.saved", entity_type="return_working", entity_id=f"{rt}:{body.period}",
                 label=f"{body.return_type} {body.period} filed figures", party_id=tp.party_id, request=request, emit=False,
                 summary=f"Filed {body.return_type} figures entered for {body.period}")
    db.commit()
    return {"taxpayer_id": tp.id, "return_type": body.return_type, "period": body.period, "figures": data}


@router.get("/filed-summaries/books")
def books_figures(taxpayer_id: uuid.UUID, period: str, db: Session = Depends(get_db)):
    """The books' figures for a month in the filed-figures shape, to copy as a starting point."""
    tp = get_taxpayer_or_404(db, taxpayer_id)
    require_period(period)
    b1, b3 = books_month(db, tp, period)
    return {"period": period, "gstr1": b1, "gstr3b": b3}


@router.get("/returns-recon")
def returns_recon(taxpayer_id: uuid.UUID, period: str, db: Session = Depends(get_db)):
    """One month: books vs GSTR-1 filed, books vs GSTR-3B filed, GSTR-1 vs GSTR-3B, GSTR-3B ITC vs GSTR-2B, books ITC vs
    GSTR-3B, each with a category and an action note."""
    tp = get_taxpayer_or_404(db, taxpayer_id)
    require_period(period)
    m = month_data(db, tp, period)
    rows = RR.month_rows(period, m["books1"], m["books3b"], m["filed1"], m["filed3b"], m["itc_2b"], _tol(db))
    return {"taxpayer_id": tp.id, "period": period, "rows": rows, "books": {"gstr1": m["books1"], "gstr3b": m["books3b"]},
            "filed": {"gstr1": m["filed1"], "gstr3b": m["filed3b"]}, "itc_2b": m["itc_2b"],
            "counts": {c: sum(1 for r in rows if r["category"] == c) for c in RR.CATEGORY_LABEL},
            "rates": rate_register.status(db)}


@router.get("/gstr9")
def gstr9(taxpayer_id: uuid.UUID, fy: str, db: Session = Depends(get_db)):
    """GSTR-9 working: tables 4, 6, 8 and 9 with books / filed / difference, month rows and explanations."""
    tp = get_taxpayer_or_404(db, taxpayer_id)
    periods = _fy(fy)
    if tp.filing_frequency == "quarterly":
        periods = [p for p in periods if int(p[:2]) in (6, 9, 12, 3)]
    months = [month_data(db, tp, p) for p in periods]
    res = RR.gstr9(fy, months, _tol(db))
    notes = list(res["notes"])
    if tp.registration_type == "composition":
        notes.insert(0, "Composition taxpayers file GSTR-4, not GSTR-9; shown for information only.")
    res["notes"] = notes
    return {"taxpayer_id": tp.id, "gstin": tp.gstin, **res, "rates": rate_register.status(db)}


__all__ = ["router", "fy_of_period"]

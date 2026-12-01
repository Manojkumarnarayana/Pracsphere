"""IMS (Invoice Management System) working: record accept / reject / pending on each inward document of GSTR-2B / 2A.

A record of the decision only: PracGST never writes to the GST portal. The decision is then keyed in on the portal.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db
from ..gst import ims as IMS
from ..gst.tax import D
from ..models import Gstr2bEntry, Invoice, ReconResult, User
from ..security import current_user
from .common import get_taxpayer_or_404, require_period

router = APIRouter(prefix="/api/ims", tags=["ims"])

NOTICE = ("Record of the IMS decision only. PracGST does not save anything on the GST portal: take the same action in "
          "IMS on the portal before GSTR-2B is generated.")
Action = Literal["accepted", "rejected", "pending"]


class ActionIn(BaseModel):
    action: Action | None = None  # None clears the decision (back to "no action")
    note: str | None = Field(default=None, max_length=300)


class BulkIn(BaseModel):
    taxpayer_id: uuid.UUID
    period: str
    source: Literal["2A", "2B"] = "2B"
    action: Action | None = None
    entry_ids: list[uuid.UUID] | None = None  # None = every document of the period that has no action yet
    supplier_gstin: str | None = Field(default=None, max_length=15)  # with entry_ids None: only this supplier
    note: str | None = Field(default=None, max_length=300)


def _entries(db: Session, taxpayer_id: uuid.UUID, period: str, source: str) -> list[Gstr2bEntry]:
    return (db.query(Gstr2bEntry).filter_by(taxpayer_id=taxpayer_id, period=period, source=source.upper())
            .order_by(Gstr2bEntry.supplier_gstin, Gstr2bEntry.invoice_date, Gstr2bEntry.invoice_no).all())


def _ser(e: Gstr2bEntry, matched: dict) -> dict:
    inside = IMS.in_ims(e.reverse_charge, e.itc_available)
    state = e.ims_action if e.ims_action in IMS.ACTIONS else IMS.NO_ACTION
    m = matched.get(e.id)
    return {
        "id": e.id, "supplier_gstin": e.supplier_gstin, "supplier_name": e.supplier_name, "doc_type": e.doc_type,
        "invoice_no": e.invoice_no, "invoice_date": e.invoice_date, "invoice_value": float(D(e.invoice_value)),
        "taxable_value": float(D(e.taxable_value)), "tax": float(IMS.tax_of(e)), "in_ims": inside,
        "outside_reason": None if inside else IMS.OUTSIDE_IMS_REASON,
        "action": e.ims_action, "state": state if inside else "outside_ims", "effect": IMS.HELP[state] if inside else IMS.OUTSIDE_IMS_REASON,
        "note": e.ims_note, "by": e.ims_by, "at": e.ims_at,
        "books": m,  # the purchase the 2B reconciliation paired with this document, if it was run
    }


def _matched(db: Session, taxpayer_id: uuid.UUID, period: str) -> dict:
    """entry id -> {category, invoice_no, itc_claimed} from the last 2B reconciliation of the period."""
    out = {}
    rows = (db.query(ReconResult, Invoice).outerjoin(Invoice, ReconResult.invoice_id == Invoice.id)
            .filter(ReconResult.taxpayer_id == taxpayer_id, ReconResult.period == period, ReconResult.entry_id.isnot(None)).all())
    for r, inv in rows:
        out[r.entry_id] = {"category": r.category, "invoice_id": inv.id if inv else None, "invoice_no": inv.invoice_no if inv else None,
                           "itc_claimed": bool(inv and inv.itc_eligible and inv.return_period == period and not inv.is_cancelled)}
    return out


def conflicts_of(entries: list[Gstr2bEntry], matched: dict) -> list[dict]:
    """Documents rejected or kept pending whose purchase still claims ITC in the books for this period."""
    out = []
    for e in entries:
        m = matched.get(e.id)
        if e.ims_action in ("rejected", "pending") and m and m["itc_claimed"]:
            out.append({"entry_id": e.id, "supplier_gstin": e.supplier_gstin, "invoice_no": e.invoice_no, "action": e.ims_action,
                        "tax": float(IMS.tax_of(e)), "book_invoice_no": m["invoice_no"],
                        "message": f"{e.ims_action.capitalize()} in IMS but ITC is claimed in the books for this period: "
                                   "move the purchase to a later period or mark its ITC not eligible."})
    return out


@router.get("")
def list_documents(taxpayer_id: uuid.UUID, period: str, source: str = "2B", db: Session = Depends(get_db)):
    tp = get_taxpayer_or_404(db, taxpayer_id)
    require_period(period)
    ents = _entries(db, tp.id, period, source)
    matched = _matched(db, tp.id, period)
    return {"notice": NOTICE, "taxpayer_id": tp.id, "period": period, "source": source.upper(), "summary": IMS.summarise(ents),
            "conflicts": conflicts_of(ents, matched), "help": IMS.HELP, "items": [_ser(e, matched) for e in ents]}


def _apply(e: Gstr2bEntry, action: str | None, note: str | None, user: User) -> str | None:
    """Sets the decision; returns a warning to show, or raises 422 when the action is not allowed on this document."""
    err, warn = IMS.check_action(action, e.doc_type, e.reverse_charge, e.itc_available)
    if err:
        raise HTTPException(422, err)
    e.ims_action, e.ims_note = action, (note or None)
    e.ims_by = user.username if action else None
    e.ims_at = datetime.now(timezone.utc) if action else None
    return warn


@router.put("/{entry_id}")
def set_action(entry_id: uuid.UUID, body: ActionIn, request: Request, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    e = db.get(Gstr2bEntry, entry_id)
    if not e:
        raise HTTPException(404, "Document not found")
    tp = get_taxpayer_or_404(db, e.taxpayer_id)
    warn = _apply(e, body.action, body.note, user)
    audit.record(db, actor=user, action="ims.actioned", entity_type="gstr2b_entry", entity_id=e.id,
                 label=f"{e.invoice_no} {e.period} ({tp.gstin})", party_id=tp.party_id, request=request, emit=False,
                 summary=f"IMS {e.period}: {e.invoice_no} of {e.supplier_gstin} {body.action or 'cleared'}", metadata={"action": body.action})
    db.commit()
    return {**_ser(e, _matched(db, tp.id, e.period)), "warning": warn}


@router.post("/bulk")
def bulk(body: BulkIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """One action on many documents: the ids given, or every document with no action yet (optionally one supplier)."""
    tp = get_taxpayer_or_404(db, body.taxpayer_id)
    require_period(body.period)
    ents = _entries(db, tp.id, body.period, body.source)
    if body.entry_ids is not None:
        want = set(body.entry_ids)
        chosen = [e for e in ents if e.id in want]
    else:
        chosen = [e for e in ents if e.ims_action is None and (not body.supplier_gstin or e.supplier_gstin == body.supplier_gstin.upper())]
    changed, skipped, warnings = 0, [], []
    for e in chosen:
        err, _ = IMS.check_action(body.action, e.doc_type, e.reverse_charge, e.itc_available)
        if err:
            skipped.append({"entry_id": e.id, "invoice_no": e.invoice_no, "reason": err})
            continue
        warn = _apply(e, body.action, body.note, user)
        if warn:
            warnings.append({"entry_id": e.id, "invoice_no": e.invoice_no, "warning": warn})
        changed += 1
    audit.taxpayer_activity(db, request, user, tp, "ims.bulk_actioned", "taxpayer", tp.id, f"{tp.legal_name} ({tp.gstin})",
                            f"IMS {body.period}: {changed} document(s) {body.action or 'cleared'}",
                            {"period": body.period, "action": body.action, "changed": changed, "skipped": len(skipped)})
    db.commit()
    return {"changed": changed, "skipped": skipped, "warnings": warnings, "summary": IMS.summarise(ents)}

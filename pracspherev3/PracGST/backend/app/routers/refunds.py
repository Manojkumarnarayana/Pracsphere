"""Refund claims (RFD-01 and RFD-10 for UIN holders) tracked as a checklist: prepare, review (another person),
file (ARN), acknowledged (RFD-02), sanctioned (RFD-06), paid (RFD-05). Record keeping only; nothing is filed."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from sqlalchemy.orm import object_session

from .. import audit, rate_register
from ..config import settings
from .. import access as ACC
from ..db import get_db
from ..gst.extras import REFUND_SANCTION_DAYS, refund_interest
from ..gst.periods import parse_period
from ..gst.returns import derive_status
from ..models import RefundClaim, User
from ..schemas import RefundClaimIn, RefundClaimPatch
from ..security import current_user
from .common import get_taxpayer_or_404

router = APIRouter(prefix="/api/refund-claims", tags=["refunds"])

STEPS = ["figures_prepared", "reviewed", "filed", "acknowledged", "sanctioned", "paid"]
LABELS = {
    "figures_prepared": "Refund working and documents prepared",
    "reviewed": "Reviewed and approved by a second person",
    "filed": "Application filed on the portal (ARN recorded)",
    "acknowledged": "Acknowledgement received (RFD-02)",
    "sanctioned": "Refund order received (RFD-06)",
    "paid": "Refund received in the bank (RFD-05)",
}
KIND_LABEL = {"zero_rated": "ITC on zero-rated supplies (LUT)", "inverted": "Inverted duty structure",
              "with_payment": "Tax paid on exports / SEZ", "deemed_export": "Deemed exports",
              "excess_cash": "Excess cash ledger balance", "uin": "UIN holder (RFD-10)"}


def _lock(c: RefundClaim, ticked: dict, key: str, user: User | None) -> str | None:
    """Only maker-checker and the evidence a step needs; never step order (repo HARD RULE 3)."""
    if key == "reviewed":
        prep = ticked.get("figures_prepared")
        if not prep:
            return "Approval needs the prepared working to review."
        if settings.maker_checker and user is not None and prep.get("by_id") == str(user.id):
            return "You prepared this claim; a different person must approve it (maker-checker)."
        sess = object_session(c)  # gap1 P0-07: approving the working as final needs a verified rate set
        st = rate_register.status(sess) if sess is not None else {"verified": False, "lock_reason": rate_register.WARNING}
        if not st["verified"]:
            return st["lock_reason"]
    if key == "filed" and "reviewed" not in ticked:
        return "Filing opens after a second person has approved the claim (maker-checker) and needs the ARN."
    if key == "sanctioned" and not (c.amount_sanctioned or c.amount_rejected):
        return "Enter the amount sanctioned (or rejected) from the order first."
    if key == "paid" and not c.paid_date:
        return "Enter the date the refund was received first."
    return None


def _out(c: RefundClaim, user: User | None = None) -> dict:
    ticked = dict(c.checklist or {})
    steps = []
    for k in STEPS:
        t = ticked.get(k)
        reason = None if t else _lock(c, ticked, k, user)
        steps.append({"key": k, "label": LABELS[k], "done": bool(t), "by": (t or {}).get("by"), "at": (t or {}).get("at"),
                      "locked": bool(reason), "lock_reason": reason})
    d = {col.name: getattr(c, col.name) for col in RefundClaim.__table__.columns if col.name != "checklist"}
    d["kind_label"] = KIND_LABEL.get(c.kind, c.kind)
    d["steps"], d["steps_total"] = steps, len(steps)
    d["steps_done"] = sum(1 for s in steps if s["done"])
    sess = object_session(c)
    d["rates"] = rate_register.status(sess) if sess is not None else None  # banner flag (gap1 P0-07)
    d["interest_on_delay"] = refund_interest(c.amount_sanctioned, c.filed_date, c.paid_date)
    d["sanction_due_by"] = c.filed_date + timedelta(days=REFUND_SANCTION_DAYS) if c.filed_date else None
    return d


def _get(db: Session, cid) -> RefundClaim:
    c = db.get(RefundClaim, cid)
    if not c or not ACC.can_open(db, c.taxpayer_id):  # gap1 P0-07 per-client access
        raise HTTPException(404, "Refund claim not found")
    return c


@router.get("")
def list_claims(taxpayer_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    get_taxpayer_or_404(db, taxpayer_id)
    rows = db.query(RefundClaim).filter_by(taxpayer_id=taxpayer_id).order_by(RefundClaim.created_at.desc()).all()
    return [_out(c, user) for c in rows]


@router.post("", status_code=201)
def create_claim(body: RefundClaimIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    tp = get_taxpayer_or_404(db, body.taxpayer_id)
    fm, fy = parse_period(body.from_period)
    tm, ty = parse_period(body.to_period)
    if (ty, tm) < (fy, fm):
        raise HTTPException(422, "to_period is before from_period")
    if body.kind == "uin" and tp.registration_type != "uin":
        raise HTTPException(422, "RFD-10 refunds are for UIN holders")
    c = RefundClaim(taxpayer_id=tp.id, kind=body.kind, from_period=body.from_period, to_period=body.to_period,
                    amount_claimed=body.amount_claimed, notes=body.notes, checklist={})
    db.add(c)
    db.flush()
    audit.taxpayer_activity(db, request, user, tp, "refund_claim.created", "refund_claim", c.id,
                            f"{KIND_LABEL[body.kind]} {body.from_period}-{body.to_period}",
                            f"Refund claim started: {KIND_LABEL[body.kind]}, Rs {body.amount_claimed}", {"kind": body.kind})
    db.commit()
    return _out(c, user)


@router.patch("/{cid}")
def patch_claim(cid: uuid.UUID, body: RefundClaimPatch, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = _get(db, cid)
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "arn" and v is not None:
            v = v.strip() or None
        setattr(c, k, v)
    if "filed" in (c.checklist or {}) and not c.arn:
        raise HTTPException(422, "A filed claim keeps its ARN; untick Filed to clear it")
    db.commit()
    return _out(c, user)


@router.put("/{cid}/steps/{key}")
def set_step(cid: uuid.UUID, key: str, body: dict, request: Request, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    c = _get(db, cid)
    if key not in STEPS:
        raise HTTPException(404, f"No step '{key}'")
    done = bool(body.get("done"))
    ticked = dict(c.checklist or {})
    if done and key not in ticked:
        reason = _lock(c, ticked, key, user)
        if reason:
            raise HTTPException(422, reason)
        if key == "filed":
            if body.get("arn"):
                c.arn = str(body["arn"]).strip()
            if body.get("filed_date"):
                c.filed_date = date.fromisoformat(str(body["filed_date"]))
            if not c.arn:
                raise HTTPException(422, "ARN is required to tick Filed")
            c.filed_date = c.filed_date or datetime.now(timezone.utc).date()
        ticked[key] = {"by": user.username, "by_id": str(user.id),
                       "at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")}
    elif not done and key in ticked:
        if "filed" in ticked and key in ("figures_prepared", "reviewed"):
            raise HTTPException(422, "Untick Filed first")
        ticked.pop(key)
        if key == "figures_prepared":
            ticked.pop("reviewed", None)
    c.checklist = ticked
    c.status = "paid" if "paid" in ticked else derive_status(set(ticked))
    tp = get_taxpayer_or_404(db, c.taxpayer_id)
    audit.taxpayer_activity(db, request, user, tp, "refund_claim.step_changed", "refund_claim", c.id,
                            f"{KIND_LABEL.get(c.kind, c.kind)} {c.from_period}-{c.to_period}",
                            f"Refund claim: {LABELS[key]} {'done' if done else 'reopened'}", {"step": key, "done": done})
    db.commit()
    return _out(c, user)


@router.delete("/{cid}", status_code=204)
def delete_claim(cid: uuid.UUID, db: Session = Depends(get_db)):
    c = _get(db, cid)
    if "filed" in (c.checklist or {}):
        raise HTTPException(422, "A filed claim cannot be deleted; untick Filed first")
    db.delete(c)
    db.commit()

from __future__ import annotations

import uuid

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import access as ACC
from .. import portal_filings
from ..db import get_db
from ..gst.periods import add_months, fy_of_period, period_of
from ..gst.returns import apply_override, schedule_for_fy
from ..gst.tax import D
from ..models import Invoice, ReconResult, ReturnFiling, Taxpayer
from .recon import CATEGORIES
from .returns import _overrides, to_out

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# How far back the dashboard looks for scheduled returns that are missing from the Returns tracker. Without this a
# client whose FY schedule was never generated showed "0 overdue, 0 due" in a filing week (Sai, 2026-11-14).
UNTRACKED_LOOKBACK_DAYS = 45
DUE_SOON_DAYS = 7


def _iso(d) -> str | None:
    return d.isoformat() if d else None


def _untracked(db: Session, tps: dict, scope: list, names: dict, today: date) -> list[dict]:
    """Returns the statutory schedule says are due between UNTRACKED_LOOKBACK_DAYS ago and DUE_SOON_DAYS ahead but
    that have no row in the tracker (filed or not). They are reported as "not in tracker", never as overdue: the
    registration date is not stored, so a newly registered client may not owe the earliest of them."""
    lo, hi = today - timedelta(days=UNTRACKED_LOOKBACK_DAYS), today + timedelta(days=DUE_SOON_DAYS)
    fys = sorted({fy_of_period(period_of(lo)), fy_of_period(period_of(today))})
    tracked = {(r.taxpayer_id, r.return_type, r.period) for r in db.query(
        ReturnFiling.taxpayer_id, ReturnFiling.return_type, ReturnFiling.period).filter(ReturnFiling.taxpayer_id.in_(scope))}
    overrides = _overrides(db)
    out = []
    for tid in scope:
        tp = tps.get(tid)
        if tp is None:
            continue
        for fy in fys:
            for item in schedule_for_fy(tp.registration_type, tp.filing_frequency, tp.state_code, fy, tp.aggregate_turnover,
                                        bool(tp.is_ecom_operator), bool(tp.is_tds_deductor), bool(tp.is_isd)):
                item = apply_override(item, overrides, tp.state_code)
                if (tid, item["return_type"], item["period"]) in tracked or not lo <= item["due_date"] <= hi:
                    continue
                out.append({"id": f"untracked:{tid}:{item['return_type']}:{item['period']}", "taxpayer_id": str(tid),
                            "taxpayer_name": names.get(tid), "return_type": item["return_type"], "period": item["period"],
                            "due_date": item["due_date"].isoformat(), "days_to_due": (item["due_date"] - today).days,
                            "fy": fy, "status": "not_in_tracker", "tracked": False})
    return sorted(out, key=lambda o: (o["due_date"], o["taxpayer_name"] or "", o["return_type"]))


@router.get("")
def dashboard(taxpayer_id: uuid.UUID | None = None, db: Session = Depends(get_db)):
    today = date.today()
    tps = {t.id: t for t in ACC.scope(db.query(Taxpayer), Taxpayer.id, db).filter(Taxpayer.is_active.is_(True)).all()}
    if taxpayer_id:
        ACC.ensure_can_open(db, taxpayer_id)  # gap1 P0-07 per-client access
    scope = [taxpayer_id] if taxpayer_id else list(tps)

    # returns
    q = db.query(ReturnFiling).filter(ReturnFiling.taxpayer_id.in_(scope), ReturnFiling.status != "filed")
    pending = [to_out(r, today) for r in q.order_by(ReturnFiling.due_date).all()]
    names = {t.id: (t.trade_name or t.legal_name) for t in tps.values()}

    def row(o):
        d = o.model_dump()
        d["taxpayer_name"] = names.get(o.taxpayer_id)
        d["days_to_due"] = (o.due_date - today).days
        return d

    # a return the GST portal lists as filed (Refresh returns filing status) is not overdue, even before the tracker is ticked
    on_portal = portal_filings.filed_on_portal(db, scope)
    portal_filed = []
    for o in [o for o in pending if (o.taxpayer_id, o.return_type, o.period) in on_portal]:
        portal_filed.append({**row(o), "portal_filed_on": _iso(on_portal[(o.taxpayer_id, o.return_type, o.period)]), "tracked": True})
    pending = [o for o in pending if (o.taxpayer_id, o.return_type, o.period) not in on_portal]
    overdue = [row(o) for o in pending if o.overdue]
    soon = [row(o) for o in pending if not o.overdue and o.due_date <= today + timedelta(days=DUE_SOON_DAYS)]
    upcoming = [row(o) for o in pending if not o.overdue][:10]
    untracked = []
    for u in _untracked(db, tps, scope, names, today):
        key = (uuid.UUID(u["taxpayer_id"]), u["return_type"], u["period"])
        if key in on_portal:
            portal_filed.append({**u, "portal_filed_on": _iso(on_portal[key])})
        else:
            untracked.append(u)
    portal_filed.sort(key=lambda r: (str(r["due_date"]), r.get("taxpayer_name") or "", r["return_type"]))
    filed = db.query(ReturnFiling).filter(ReturnFiling.taxpayer_id.in_(scope), ReturnFiling.status == "filed").count()

    # liability trend (output tax net of notes; ITC net of notes)
    invs = db.query(Invoice).filter(Invoice.taxpayer_id.in_(scope), Invoice.is_cancelled.is_(False)).all()
    agg: dict[str, dict] = defaultdict(lambda: {"output_tax": Decimal(0), "itc": Decimal(0)})
    for i in invs:
        s = -1 if i.doc_type == "credit_note" else 1
        tax = D(i.igst) + D(i.cgst) + D(i.sgst) + D(i.cess)
        if i.direction == "outward" and not i.reverse_charge:
            agg[i.return_period]["output_tax"] += s * tax
        elif i.direction == "inward" and i.itc_eligible:
            agg[i.return_period]["itc"] += s * tax
    end = max(agg, key=lambda p: (int(p[2:]), int(p[:2])), default=period_of(today))
    trend = []
    for k in range(-5, 1):
        p = add_months(end, k)
        v = agg.get(p, {"output_tax": Decimal(0), "itc": Decimal(0)})
        trend.append({"period": p, "output_tax": float(v["output_tax"]), "itc": float(v["itc"]),
                      "net_payable": float(max(v["output_tax"] - v["itc"], Decimal(0)))})

    # recon
    rq = db.query(ReconResult).filter(ReconResult.taxpayer_id.in_(scope))
    counts = {c: 0 for c in CATEGORIES}
    at_risk, unclaimed = Decimal(0), Decimal(0)
    for r in rq.all():
        counts[r.category] += 1
        if not r.action:
            at_risk += D(r.itc_at_risk)
            unclaimed += D(r.itc_unclaimed)

    return {
        "taxpayers": len(scope),
        "returns": {"overdue": overdue, "due_soon": soon, "upcoming": upcoming, "overdue_count": len(overdue),
                    "due_soon_count": len(soon), "filed_count": filed, "pending_count": len(pending),
                    "untracked": untracked, "untracked_count": len(untracked),
                    "portal_filed": portal_filed, "portal_filed_count": len(portal_filed),
                    "tracked_count": db.query(ReturnFiling).filter(ReturnFiling.taxpayer_id.in_(scope)).count()},
        "liability_trend": trend,
        "itc_at_risk": float(at_risk), "itc_unclaimed": float(unclaimed),
        "recon": {"counts": counts, "total": sum(counts.values())},
    }

"""Engagement time-billing rates (gap1 P2-05, PLATFORM-CONTRACTS.md contract 10 "fee terms").

* `GET /api/engagements/{id}/rates`: the hourly rate for the whole engagement and per engagement service, with the
  effective rate per service (service rate, else the engagement rate). PracHub viewer, or a service key with
  `engagements:read` (pracfinance prices approved pracworkos time with it).
* `PUT /api/engagements/{id}/rates`: a person with PracHub member access sets them (fee terms are commercial data;
  service keys are refused). `null` removes a rate. Every change is audited (`engagement.updated`).
"""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..actors import Actor, engagement_access
from ..database import get_db
from ..models.engagements import Engagement
from ..models.time_rates import EngagementRate
from ..services import engagements as E

router = APIRouter(tags=["engagements"])
read = engagement_access("viewer", "engagements:read")
write = engagement_access("member", "engagements:write")
Rate = Decimal | None


class ServiceRateIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    hourly_rate: Rate = Field(default=None, ge=0, max_digits=18, decimal_places=2)


class RatesIn(BaseModel):
    hourly_rate: Rate = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    services: list[ServiceRateIn] = Field(default_factory=list, max_length=50)


def _money(v: Decimal | None) -> str | None:
    return f"{v:.2f}" if v is not None else None


def rates_dict(db: Session, e: Engagement) -> dict:
    rows = {r.service_code: r for r in db.scalars(select(EngagementRate).where(EngagementRate.engagement_id == e.id)).all()}
    base = rows.get("")
    services = []
    for es in e.services:
        own = rows.get(es.service.code)
        effective = own.hourly_rate if own else (base.hourly_rate if base else None)
        services.append({"code": es.service.code, "name": es.service.name, "hourly_rate": _money(own.hourly_rate if own else None),
                         "effective_rate": _money(effective)})
    latest = max(rows.values(), key=lambda r: r.updated_at, default=None)
    return {"engagement_id": str(e.id), "reference": e.reference, "currency": "INR",
            "hourly_rate": _money(base.hourly_rate if base else None), "services": services,
            "updated_at": E._ts(latest.updated_at) if latest else None,  # noqa: SLF001
            "updated_by": latest.updated_by if latest else None}


@router.get("/engagements/{eid}/rates")
def get_rates(eid: str, actor: Actor = Depends(read), db: Session = Depends(get_db)):
    return rates_dict(db, E.get_engagement(db, actor.tenant_id, eid))


@router.put("/engagements/{eid}/rates")
def put_rates(eid: str, body: RatesIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    if actor.kind != "staff":
        raise E.err(403, "person_required", "Only a person sets an engagement's fee terms")
    e = E.get_engagement(db, actor.tenant_id, eid)
    codes = {es.service.code for es in e.services}
    unknown = sorted({s.code for s in body.services} - codes)
    if unknown:
        raise E.err(422, "service_not_on_engagement", f"Not services of {e.reference}: {', '.join(unknown)}")
    wanted = {"": body.hourly_rate, **{s.code: s.hourly_rate for s in body.services}}
    rows = {r.service_code: r for r in db.scalars(select(EngagementRate).where(EngagementRate.engagement_id == e.id)).all()}
    changed = {}
    for code, rate in wanted.items():
        row = rows.get(code)
        if rate is None:
            if row is not None:
                db.delete(row)
                changed[code or "engagement"] = None
            continue
        if row is None:
            db.add(EngagementRate(tenant_id=e.tenant_id, engagement_id=e.id, service_code=code, hourly_rate=rate,
                                  updated_by=actor.name))
        elif row.hourly_rate != rate:
            row.hourly_rate, row.updated_by = rate, actor.name
        else:
            continue
        changed[code or "engagement"] = _money(rate)
    if changed:
        db.flush()
        E.record(db, actor, "engagement.updated", e, f"Hourly rates changed: {', '.join(sorted(changed))}",
                 metadata={"engagement_id": str(e.id), "rates": changed})
    db.commit()
    db.refresh(e)
    return rates_dict(db, e)

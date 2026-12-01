from datetime import UTC, datetime, timedelta
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.support_ops import slo_definitions, slo_measurements
from app.modules.cmdb.service import get_ci
from app.modules.devops.service import serialize
from app.modules.slo.schema import SLOCreate, SLOMeasurementCreate

async def create_slo(payload: SLOCreate, *, actor_id: str):
    ci = await get_ci(payload.service_ci_key)
    if ci["ci_class"] not in {"business_service", "application_service", "application"}:
        raise HTTPException(status_code=400, detail="SLO must be attached to a service/application CI")
    now = datetime.now(UTC)
    document = {
        **payload.model_dump(),
        "service_ci_key": ci["key"],
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }
    pg = await current_pg()
    try:
        # savepoint: a duplicate key must not abort the request's unit of work
        async with pg.begin_nested():
            stored = await q.insert(pg, slo_definitions, document)
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="SLO key already exists") from exc
    return serialize(stored) or {}

async def list_slos():
    documents = await q.find(await current_pg(), slo_definitions, order_by=slo_definitions.c.name.asc(), limit=2000)
    return [serialize(document) or {} for document in documents], len(documents)

async def add_measurement(payload: SLOMeasurementCreate):
    pg = await current_pg()
    slo = await q.get(pg, slo_definitions, slo_definitions.c.key == payload.slo_key)
    if slo is None:
        raise HTTPException(status_code=404, detail="SLO not found")
    if payload.good_events > payload.total_events:
        raise HTTPException(status_code=400, detail="good_events cannot exceed total_events")
    stored = await q.insert(pg, slo_measurements, {
        "slo_key": payload.slo_key,
        "total_events": payload.total_events,
        "good_events": payload.good_events,
        "measured_at": payload.measured_at or datetime.now(UTC),
        "metadata": payload.metadata,
        "created_at": datetime.now(UTC),
    })
    return serialize(stored) or {}

async def get_slo_status(*, slo_key: str):
    pg = await current_pg()
    slo = await q.get(pg, slo_definitions, slo_definitions.c.key == slo_key)
    if slo is None:
        raise HTTPException(status_code=404, detail="SLO not found")
    start = datetime.now(UTC) - timedelta(days=int(slo.get("window_days", 30)))
    rows = await q.find(pg, slo_measurements, slo_measurements.c.slo_key == slo_key,
                        slo_measurements.c.measured_at >= start, limit=100000)
    total = sum(int(row.get("total_events", 0)) for row in rows)
    good = sum(int(row.get("good_events", 0)) for row in rows)
    bad = max(0, total - good)
    actual = (good / total) * 100 if total > 0 else 100.0
    target = float(slo["target_percent"])
    budget = max(0.0, 100.0 - target)
    consumed = max(0.0, 100.0 - actual)
    remaining = max(0.0, budget - consumed)
    return {
        "slo_key": slo_key,
        "service_ci_key": slo["service_ci_key"],
        "target_percent": round(target, 4),
        "actual_percent": round(actual, 4) if total else None,
        "error_budget_percent": round(budget, 4),
        "error_budget_remaining_percent": round(remaining, 4) if total else None,
        "total_events": total,
        "good_events": good,
        "bad_events": bad,
        "window_days": int(slo.get("window_days", 30)),
        "status": "unknown" if not total else "healthy" if actual >= target else "breached",
    }

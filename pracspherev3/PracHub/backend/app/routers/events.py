"""Activity events: ingest from apps (contract 04 s6) and the unified feed (EVT)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import audit
from .. import events as hub_events
from ..actors import Actor, service_only
from ..auth import admin, get_current_user
from ..database import get_db
from ..models import ActivityEvent, User
from ..schemas import IngestIn
from ..services import feed
from ..services.parties import err

router = APIRouter()
MAX_BODY = 1_048_576


def event_out(e: ActivityEvent) -> dict:
    return {"event_id": str(e.event_id), "app_key": e.app_key, "occurred_at": e.occurred_at.isoformat().replace("+00:00", "Z"),
            "actor": {"user_id": e.actor_user_id, "name": e.actor_name, "kind": e.actor_kind}, "action": e.action,
            "entity": {"type": e.entity_type, "id": e.entity_id, "label": e.entity_label, "url": e.entity_url},
            "party_id": e.party_id, "party_ids_extra": e.party_ids_extra, "summary": e.summary, "metadata": e.meta}


@router.post("/events/ingest")
async def ingest(request: Request, db: Session = Depends(get_db), actor: Actor = Depends(service_only("events:write"))):
    """Batch of 1-500 events; idempotent on event_id; per-event accepted / duplicate / rejected."""
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise err(413, "too_large", "Body larger than 1 MB")
    try:
        body = IngestIn.model_validate_json(raw)
    except Exception as e:  # noqa: BLE001
        raise err(422, "invalid_input", f"Invalid batch: {str(e)[:200]}")
    app_key = actor.service.app_key if actor.service else ""
    results = []
    seen: set[str] = set()
    for ev in body.events:
        eid = str(ev.get("event_id"))
        if ev.get("app_key") != app_key:
            results.append({"event_id": eid, "status": "rejected", "reason": "app_mismatch"})
            continue
        if actor.service and actor.service.tenant_id and ev.get("tenant_id") != actor.service.tenant_id:
            results.append({"event_id": eid, "status": "rejected", "reason": "tenant_mismatch"})
            continue
        try:
            if eid in seen:
                results.append({"event_id": eid, "status": "duplicate"})
                continue
            ok = feed.store_event(db, ev)
            seen.add(eid)
            if ok:
                hub_events.fan_out_ingested(db, ev, app_key)
            results.append({"event_id": eid, "status": "accepted" if ok else "duplicate"})
        except feed.EventRejected as e:
            results.append({"event_id": eid, "status": "rejected", "reason": str(e)})
    db.commit()
    return {"results": results}


def _visible(user: User):  # noqa: ANN202
    lv = user.level
    return feed.visible_query(user.tenant_id, getattr(user, "_app_levels", {}), lv in ("admin", "manager"), lv == "admin")


def _dt(d: date | None, end: bool = False) -> datetime | None:
    if d is None:
        return None
    return datetime.combine(d, time.max if end else time.min, tzinfo=timezone.utc)


@router.get("/events")
def events(user: User = Depends(get_current_user), db: Session = Depends(get_db), app_key: str | None = None,
           party_id: str | None = None, actor_user_id: str | None = None, action: str | None = None,
           entity_type: str | None = None, from_: date | None = Query(None, alias="from"), to: date | None = None,
           q: str | None = None, before: str | None = None, limit: int = Query(50, ge=1, le=200), mine: bool = False):
    """Feed for the signed-in person; cursor = `before` (occurred_at ISO of the last item)."""
    stmt = _visible(user)
    if app_key:
        stmt = stmt.where(ActivityEvent.app_key == app_key)
    if party_id:
        stmt = stmt.where(feed.party_clause([party_id]))
    if mine:
        stmt = stmt.where(ActivityEvent.actor_user_id == user.pracauth_user_id)
    elif actor_user_id:
        stmt = stmt.where(ActivityEvent.actor_user_id == actor_user_id)
    if action:
        stmt = stmt.where(ActivityEvent.action.like(action.rstrip("*") + "%"))
    if entity_type:
        stmt = stmt.where(ActivityEvent.entity_type == entity_type)
    if from_:
        stmt = stmt.where(ActivityEvent.occurred_at >= _dt(from_))
    if to:
        stmt = stmt.where(ActivityEvent.occurred_at <= _dt(to, True))
    if q:
        for w in q.split()[:5]:
            stmt = stmt.where(or_(ActivityEvent.summary.ilike(f"%{w}%"), ActivityEvent.entity_label.ilike(f"%{w}%"),
                                  ActivityEvent.actor_name.ilike(f"%{w}%")))
    if before:
        try:
            stmt = stmt.where(ActivityEvent.occurred_at < datetime.fromisoformat(before.replace("Z", "+00:00")))
        except ValueError:
            raise err(400, "invalid_cursor", "before must be an ISO timestamp")
    rows = db.scalars(stmt.order_by(ActivityEvent.occurred_at.desc()).limit(limit + 1)).all()
    items = [event_out(e) for e in rows[:limit]]
    return {"items": items, "next_before": items[-1]["occurred_at"] if len(rows) > limit else None}


@router.get("/events/export")
def export(request: Request, from_: date = Query(..., alias="from"), to: date = Query(...), user: User = Depends(admin),
           db: Session = Depends(get_db)):
    rows = db.scalars(_visible(user).where(ActivityEvent.occurred_at >= _dt(from_), ActivityEvent.occurred_at <= _dt(to, True))
                      .order_by(ActivityEvent.occurred_at)).all()
    from ..services.exports import csv_text  # gap1 P2-08: formula-safe cells (labels and summaries come from other apps)
    body = csv_text(["occurred_at", "app_key", "actor", "action", "entity_type", "entity_id", "entity_label", "party_id", "summary"],
                    ([e.occurred_at.isoformat(), e.app_key, e.actor_name, e.action, e.entity_type, e.entity_id, e.entity_label,
                      e.party_id or "", e.summary] for e in rows))
    audit.record(db, actor=user, action="events.export", entity_type="events", summary=f"{from_} to {to}, {len(rows)} rows",
                 request=request, emit=False)
    db.commit()
    return Response(body, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="activity-{from_}-{to}.csv"'})


@router.get("/events/{event_id}")
def one(event_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = db.scalar(_visible(user).where(ActivityEvent.event_id == event_id))
    if e is None:
        raise err(404, "not_found", "Event not found")
    return event_out(e)

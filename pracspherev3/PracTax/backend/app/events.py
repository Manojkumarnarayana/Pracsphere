"""Delivers outbox events to PracHub POST /api/events/ingest (at-least-once; PracHub dedupes on event_id).

Each pass first queues due-soon reminders (queue_due_soon), then sends. Hourly it also re-pushes every notice to the
PracHub notice register (notice_register.sync_all, gap1 P1-04).
Run once:        python -m app.events
Run as worker:   python -m app.events --loop   (docker-compose `worker` service; never an OS scheduled task)
"""
from __future__ import annotations

import logging
import sys
import time
from datetime import date, datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import notice_register
from .config import settings
from .database import SessionLocal
from .models import OutboxEvent

log = logging.getLogger("practax.events")
BATCH = 100
MAX_BACKOFF_S = 3600


def _headers() -> dict[str, str]:
    """PracHub needs the firm for a key that is not bound to one tenant (scope events:write)."""
    tenant = settings.pracauth_tenant_id or settings.pracauth_tenant
    return {"X-Prac-Service-Key": settings.hub_service_key, **({"X-Prac-Tenant": tenant} if tenant else {})}


def send_pending(db: Session, http: httpx.Client | None = None, limit: int = BATCH) -> dict[str, int]:
    """One delivery pass. Returns counts {sent, failed, pending}."""
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(OutboxEvent).where(OutboxEvent.sent_at.is_(None), OutboxEvent.next_attempt_at <= now)
                      .order_by(OutboxEvent.created_at).limit(limit)).all()
    if not rows:
        return {"sent": 0, "failed": 0, "pending": 0}
    if not settings.hub_service_key:
        return {"sent": 0, "failed": 0, "pending": len(rows)}  # not configured: keep them for later
    own = http is None
    http = http or httpx.Client(timeout=10.0)
    try:
        r = http.post(settings.hub_url + "/api/events/ingest", json={"events": [x.payload for x in rows]},
                      headers=_headers())
        ok = r.status_code in (200, 202)
        err = "" if ok else f"HTTP {r.status_code}: {r.text[:200]}"
    except httpx.HTTPError as e:
        ok, err = False, f"{type(e).__name__}: {e}"[:500]
    finally:
        if own:
            http.close()
    for x in rows:
        if ok:
            x.sent_at = now
        else:
            x.attempts += 1
            x.last_error = err
            x.next_attempt_at = now + timedelta(seconds=min(MAX_BACKOFF_S, 2 ** min(x.attempts, 12)))
    db.commit()
    return {"sent": len(rows) if ok else 0, "failed": 0 if ok else len(rows), "pending": 0}


DUE_SOON_DAYS = 3


def queue_due_soon(db: Session, days: int = DUE_SOON_DAYS, today: date | None = None) -> int:
    """advance_tax.due_soon once per client, instalment and due date, when an advance-tax instalment with a shortfall
    falls due within `days` days, for clients linked to a PracHub party and shared with the client (portal_visible)."""
    from . import audit
    from .audit import SystemActor
    from .models import Client
    from .routers.advance_tax import get_position
    from .tax.util import fy_of

    today = today or date.today()
    fy = fy_of(today)
    n = 0
    for c in db.scalars(select(Client).where(Client.portal_visible.is_(True), Client.party_id.isnot(None),
                                             Client.active.is_(True), Client.advance_tax_applicable.is_(True))):
        pos = get_position(c.id, fy, today, db)
        if not pos["applicable"]:
            continue
        for row in pos["schedule"]:
            due = row["due_date"]
            if row["status"] == "paid" or not (today <= due <= today + timedelta(days=days)) or row["shortfall"] <= 0:
                continue
            key = f"adv_due:{c.id}:{fy}:{row['instalment']}:{due.isoformat()}"
            if db.scalar(select(OutboxEvent.id).where(OutboxEvent.dedupe_key == key)) is not None:
                continue
            audit.record(db, actor=SystemActor("PracTax"), action="advance_tax.due_soon", entity_type="advance_tax",
                         entity_id=f"{c.id}-{fy}-{row['instalment']}", label=f"instalment {row['instalment']} FY {fy}",
                         party_id=c.party_id, dedupe_key=key, summary=f"Advance tax instalment {row['instalment']} due on {due.isoformat()}",
                         metadata={"fy": fy, "instalment": row["instalment"], "due": due.isoformat()})
            n += 1
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return n


def main(argv: list[str]) -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    loop = "--loop" in argv
    last_reminders = 0.0
    while True:
        with SessionLocal() as db:
            if time.monotonic() - last_reminders >= 3600 or not loop:  # reminders hourly; sending every pass
                queue_due_soon(db)
                notice_register.sync_all(db)  # gap1 P1-04: repairs failed register pushes
                last_reminders = time.monotonic()
            res = send_pending(db)
        if res["sent"] or res["failed"]:
            log.info("outbox: %s", res)
        if not loop:
            return
        time.sleep(5 if res["sent"] == BATCH else 15)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])

"""Delivers outbox events to PracHub `POST /api/events/ingest` (at-least-once; Hub dedupes on event_id).

Run once:        python -m app.events
Run as worker:   python -m app.events --loop   (docker-compose `worker` service; never an OS scheduled task)
"""
from __future__ import annotations

import logging
import sys
import time
from datetime import timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import SessionLocal, utcnow
from .models import OutboxEvent

log = logging.getLogger("prac.events")
BATCH = 100
MAX_BACKOFF_S = 3600



def _tenant_header(rows, s) -> dict[str, str]:  # noqa: ANN001
    """PracHub requires X-Prac-Tenant for a service key not bound to one firm; it stores each event's own tenant_id."""
    tenant = next((x.payload.get("tenant_id") for x in rows if x.payload.get("tenant_id")), None) \
        or s.pracauth_tenant_id or s.pracauth_tenant
    return {"X-Prac-Tenant": tenant} if tenant else {}

def send_pending(db: Session, http: httpx.Client | None = None, limit: int = BATCH) -> dict[str, int]:
    """One delivery pass. Returns counts {sent, failed, pending}."""
    s = get_settings()
    now = utcnow()
    rows = db.scalars(select(OutboxEvent).where(OutboxEvent.sent_at.is_(None), OutboxEvent.next_attempt_at <= now)
                      .order_by(OutboxEvent.created_at).limit(limit)).all()
    if not rows:
        return {"sent": 0, "failed": 0, "pending": 0}
    if not s.hub_service_key:
        return {"sent": 0, "failed": 0, "pending": len(rows)}  # not configured: keep them for later
    own = http is None
    http = http or httpx.Client(timeout=10.0)
    try:
        r = http.post(s.hub_url.rstrip("/") + "/api/events/ingest", json={"events": [x.payload for x in rows]},
                      headers={"X-Prac-Service-Key": s.hub_service_key, **_tenant_header(rows, s)})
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


def main(argv: list[str]) -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    loop = "--loop" in argv
    while True:
        with SessionLocal() as db:
            res = send_pending(db)
        if res["sent"] or res["failed"]:
            log.info("outbox: %s", res)
        if not loop:
            return
        time.sleep(5 if res["sent"] == BATCH else 15)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])

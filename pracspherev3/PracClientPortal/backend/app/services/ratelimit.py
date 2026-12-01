"""Rate limits (spec 05 s5). Fixed windows counted in the database (decision D-13), so limits survive restarts and
hold across API workers. Exceeding a limit -> 429 `rate_limited` with Retry-After."""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import utcnow
from ..models import RateHit

# class -> (limit, window seconds)
LIMITS = {
    "exchange": (20, 300),  # per IP
    "read": (300, 300),
    "download": (60, 300),
    "upload": (30, 3600),
    "create": (10, 3600),  # tickets, service requests
    "decision": (20, 3600),  # draft decisions, payment starts
    "invite": (10, 86400),
}


def _now() -> float:  # tests pin this
    return time.time()


def hit(db: Session, cls: str, subject: str, n: int = 1) -> None:
    if not get_settings().rate_limits_enabled:
        return
    limit, window = LIMITS[cls]
    now = _now()
    start = int(now // window) * window
    key = f"{cls}:{subject}:{start}"[:160]
    end = datetime.fromtimestamp(start + window, tz=timezone.utc)
    for _ in range(2):
        row = db.get(RateHit, key)
        if row is None:
            row = RateHit(key=key, count=0, window_end=end)
            db.add(row)
            try:
                db.flush()
            except IntegrityError:  # another worker created it first
                db.rollback()
                continue
        break
    if row.count + n > limit:
        db.rollback()
        raise HTTPException(429, {"code": "rate_limited", "message": "Too many requests; please wait and try again"},
                            headers={"Retry-After": str(max(1, int(start + window - now)))})
    row.count += n
    db.commit()


def cleanup(db: Session) -> int:
    n = db.execute(delete(RateHit).where(RateHit.window_end < utcnow())).rowcount or 0
    db.commit()
    return n

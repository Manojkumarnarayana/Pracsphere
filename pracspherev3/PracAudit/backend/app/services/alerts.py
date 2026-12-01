"""Alert events for PracHub notifications (INT-HUB-07), once per level crossing (spec 05 s9, AC-19).

`announce()` compares the item's level with the last one announced (`alert_marks`); only a change emits an event,
so the nightly jobs can run any number of times a day without repeating notifications.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..audit import SystemActor
from ..database import utcnow
from ..models import AlertMark

QUIET = {"ok", "none", "done", "not_due"}


def announce(db: Session, *, tenant: str, kind: str, entity_type: str, entity_id: str, level: str, label: str,
             party_id: str | None = None, summary: str = "") -> bool:
    mark = db.scalar(select(AlertMark).where(AlertMark.tenant_id == tenant, AlertMark.kind == kind, AlertMark.entity_id == entity_id))
    if mark is not None and mark.level == level:
        return False
    if mark is None:
        mark = AlertMark(tenant_id=tenant, kind=kind, entity_id=entity_id, level=level)
        db.add(mark)
    else:
        mark.level, mark.changed_at = level, utcnow()
    if level in QUIET:
        return False
    audit.record(db, actor=SystemActor("nightly alerts"), action=kind, entity_type=entity_type, entity_id=entity_id, label=label,
                 party_id=party_id, summary=summary or f"{label}: {level}", metadata={"level": level}, tenant_id=tenant)
    return True

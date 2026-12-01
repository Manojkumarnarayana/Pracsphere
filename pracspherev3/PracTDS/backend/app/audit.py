"""Audit trail + activity events (PLATFORM-CONTRACTS.md, contract 2).

`record()` adds an AuditLog row and an OutboxEvent row to the caller's session. It never commits: the caller commits
both together with the change itself, so a rolled-back change leaves no audit or event behind.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from .config import get_settings
from .database import utcnow
from .models import AuditLog, OutboxEvent, User


class SystemActor:
    def __init__(self, name: str = "system", kind: str = "system") -> None:
        self.name, self.kind = name, kind


def client_ip(request: Request | None) -> str:
    if request is None:
        return ""
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def record(db: Session, *, actor: User | SystemActor | None, action: str, entity_type: str, entity_id: str = "",
           label: str = "", party_id: str | uuid.UUID | None = None, summary: str = "", metadata: dict[str, Any] | None = None,
           request: Request | None = None, emit: bool = True, event_action: str | None = None,
           tenant_id: str | None = None) -> AuditLog:
    s = get_settings()
    if isinstance(actor, User):
        a_id, a_name, a_kind = actor.pracauth_user_id, actor.display_name or actor.email, "staff"
    elif isinstance(actor, SystemActor):
        a_id, a_name, a_kind = None, actor.name, actor.kind
    else:
        a_id, a_name, a_kind = None, "system", "system"
    ev_id = uuid.uuid4()
    now = utcnow()
    pid = str(party_id) if party_id else None
    # SEC-02: the audit log is tenant-scoped like every business table (same rule as deps.tenant_of)
    tenant = tenant_id or (actor.tenant_id if isinstance(actor, User) and actor.tenant_id else None) or s.pracauth_tenant_id or "default"
    row = AuditLog(id=ev_id, ts=now, tenant_id=tenant, actor_user_id=a_id, actor_name=a_name[:200], actor_kind=a_kind, action=action[:80],
                   entity_type=entity_type[:60], entity_id=str(entity_id)[:64], entity_label=label[:300], party_id=pid,
                   summary=summary, ip=client_ip(request), meta=metadata or {})
    db.add(row)
    if emit:
        payload = {
            "event_id": str(ev_id), "occurred_at": now.isoformat().replace("+00:00", "Z"), "app_key": s.app_key,
            "tenant_id": tenant,
            "actor": {"user_id": a_id, "name": a_name, "kind": a_kind},
            "action": event_action or action, "entity": {"type": entity_type, "id": str(entity_id), "label": label},
            "party_id": pid, "summary": summary, "ip": row.ip, "metadata": metadata or {},
        }
        db.add(OutboxEvent(id=ev_id, payload=payload, created_at=now, next_attempt_at=now))
    return row

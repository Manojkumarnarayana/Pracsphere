from typing import Optional

from fastapi import Request
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AuditLog, User


def client_ip(request: Optional[Request]) -> str:
    if request is None:
        return ""
    if get_settings().trust_proxy:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def log(db: Session, request: Optional[Request], user: Optional[User], action: str,
        entity_type: str = "", entity_id: Optional[int] = None, detail: str = "",
        username: Optional[str] = None) -> None:
    """Add an audit row to the current transaction (caller commits). The hash chain is filled in at flush
    (app/audit_chain.py), so rows are tamper-evident without callers doing anything."""
    from . import audit_chain

    db.add(audit_chain.mark(AuditLog(
        user_id=user.id if user else None,
        username=(user.username if user else (username or ""))[:64],
        action=action[:64], entity_type=entity_type[:32], entity_id=entity_id,
        detail=detail[:2000], ip=client_ip(request),
    )))

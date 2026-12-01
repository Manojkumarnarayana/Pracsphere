"""Federated search (PLATFORM-CONTRACTS.md contract 15, gap1 P1-08): `GET /api/search` for PracHub.

Same rule as the Audits and Notices screens: the signed-in person (PracAuth token) with at least viewer on PracAudit
reads the engagements and notices of their own tenant; every query below is filtered by `tenant_of(user)`, so another
firm's records never match. Returned: reference, client name, type, year, status, authority and subject, with PAN- and
Aadhaar-like values masked. Never internal notes, the notice summary, staff assignments, fees or DSC data
(decision P108-A1).
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import err, tenant_of, viewer
from ..models import Engagement, Notice, User
from ..models.platform import PartySnapshot
from ..services import parties
from .mcp_tools import mask

router = APIRouter(tags=["search"])

TYPES = ("engagement", "notice")


def _iso(v: datetime | None) -> str | None:
    if v is None:
        return None
    return (v if v.tzinfo else v.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _types(types: str | None) -> list[str]:
    if not types:
        return list(TYPES)
    want = [t.strip().lower() for t in types.split(",") if t.strip()]
    if not want or any(t not in TYPES for t in want):
        raise err(422, "invalid_types", "types must be a comma list of: " + ", ".join(TYPES))
    return want


def _snip(*bits: str | None) -> str:
    return mask(" · ".join(b for b in bits if b))[:200]


@router.get("/search")
def search(q: str = Query(..., min_length=2, max_length=100), types: str | None = Query(None, max_length=100),
           limit: int = Query(5, ge=1, le=20), user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    """Contract 15 (gap1 P1-08): federated search for PracHub; engagements and notices of the caller's tenant only."""
    term = q.strip()
    if len(term) < 2:
        raise err(422, "query_too_short", "Enter at least 2 characters")
    want = _types(types)
    tenant = tenant_of(user)
    like = f"%{term}%"
    party_ids = select(PartySnapshot.party_id).where(PartySnapshot.name.ilike(like))
    items: list[dict] = []
    truncated = False
    if "engagement" in want:
        rows = db.scalars(select(Engagement).where(Engagement.tenant_id == tenant, or_(
            Engagement.audit_reference.ilike(like), Engagement.party_id.in_(party_ids)))
            .order_by(Engagement.updated_at.desc()).limit(limit + 1)).all()
        truncated |= len(rows) > limit
        snaps = parties.names(db, [e.party_id for e in rows[:limit]])
        for e in rows[:limit]:
            client = (parties.label(snaps, e.party_id) or {}).get("name")
            items.append({"type": "engagement", "id": str(e.id), "title": mask(e.audit_reference),
                          "snippet": _snip(client, e.audit_type.replace("_", " "), e.financial_year, e.status),
                          "url": f"/audits/{e.id}", "updated_at": _iso(e.updated_at)})
    if "notice" in want:
        rows = db.scalars(select(Notice).where(Notice.tenant_id == tenant, or_(
            Notice.subject.ilike(like), Notice.notice_reference_no.ilike(like), Notice.party_id.in_(party_ids)))
            .order_by(Notice.updated_at.desc()).limit(limit + 1)).all()
        truncated |= len(rows) > limit
        snaps = parties.names(db, [n.party_id for n in rows[:limit]])
        for n in rows[:limit]:
            client = (parties.label(snaps, n.party_id) or {}).get("name")
            items.append({"type": "notice", "id": str(n.id), "title": mask(n.subject)[:200],
                          "snippet": _snip(client, n.authority, n.notice_reference_no,
                                           f"reply due {n.response_due_date.isoformat()}" if n.response_due_date else None,
                                           n.status),
                          "url": f"/notices?open={n.id}", "updated_at": _iso(n.updated_at)})
    return {"app_key": "pracaudit", "query": term, "types": list(TYPES), "items": items, "truncated": truncated}

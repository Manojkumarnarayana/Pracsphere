"""PracSphere platform routes (PLATFORM-CONTRACTS.md): app manifest (contract 3) and PracHub party webhook (contract 1).

Outside /api/v1, like the portal feed. The webhook takes PracHub's service key with scope `events` (an entry in
PRACSPHERE_SERVICE_KEYS) and works inside the PracSupport tenant that serves the firm (PRACSPHERE_TENANT_KEY).
PracSupport keeps PracHub party ids on customer organisations and on tickets raised through the portal. On
`party.merged` both are re-pointed to the survivor. Other `party.*` events are acknowledged and ignored.
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from app.core.config import get_settings
from app.db.tables.records import records
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.requests import customer_organizations
from app.modules.tenancy.scope import tenant_scope
from app.platform.records.repository import update_docs

router = APIRouter(tags=["PracSphere platform"])

NAV = [
    {"label": "Tickets", "path": "/incidents", "min_level": "viewer"},
    {"label": "Customers", "path": "/customers", "min_level": "viewer"},
    {"label": "Knowledge base", "path": "/knowledge", "min_level": "viewer"},
]


@router.get("/api/manifest")
def manifest() -> dict[str, Any]:
    s = get_settings()
    web = (getattr(s, "pracsphere_web_url", "") or "https://support.db2.in").rstrip("/")
    return {
        "manifest_version": 1, "app_key": "pracsupport", "name": "PracSupport",
        "description": "Client support desk: tickets, service requests and the knowledge base", "icon": "customer-service",
        "web_url": web, "api_url": web, "health_url": web + "/api/v1/health", "version": s.app_version,
        "levels": ["admin", "manager", "member", "viewer"], "nav": NAV,
        "portal_feeds": ["tickets"] if s.pracsphere_service_keys else [],
        "mcp": {"url": "/api/mcp", "transport": "streamable-http"},  # contract 9: tools for PracMCP
    }


def _events_caller(key: str) -> str | None:
    digest = hashlib.sha256(key.encode()).hexdigest()
    found = None
    for entry in (get_settings().pracsphere_service_keys or "").split(";"):
        parts = entry.strip().split(":")
        if len(parts) != 3:
            continue
        name, sha, scopes = parts
        if hmac.compare_digest(sha.lower(), digest) and "events" in scopes.split("|"):
            found = name
    return found


class PartyEvent(BaseModel):
    action: str
    party_id: str | None = None
    tenant_id: str | None = None
    entity: dict | None = None
    metadata: dict = {}


@router.post("/api/events/party")
async def party_event(body: PartyEvent, request: Request, x_prac_service_key: str = Header(default="")) -> dict[str, Any]:
    s = get_settings()
    name = _events_caller(x_prac_service_key) if x_prac_service_key else None
    if name is None:
        raise HTTPException(401, {"code": "invalid_service_key", "message": "Unknown or missing service key"})
    if s.pracsphere_tenant_id and body.tenant_id and body.tenant_id != s.pracsphere_tenant_id:
        return {"ignored": "another firm"}
    if body.action != "party.merged":
        return {"ignored": body.action}
    survivor = body.metadata.get("survivor_id") or body.metadata.get("merged_into_id") or body.party_id
    merged = body.metadata.get("merged_id")
    if not survivor or not merged:
        raise HTTPException(422, {"code": "invalid_input", "message": "metadata.survivor_id and metadata.merged_id are required"})
    if survivor == merged:
        return {"repointed": 0}
    from app.modules.tenancy.service import get_tenant_by_key

    tenant = await get_tenant_by_key(s.pracsphere_tenant_key)
    if tenant is None:
        raise HTTPException(503, {"code": "tenant_missing", "message": "The PracSupport tenant for PracSphere does not exist"})
    with tenant_scope(str(tenant["_id"]), str(tenant["key"]), user_id=f"svc:{name}", workspace_role="system"):
        orgs = await q.update(await current_pg(), customer_organizations, customer_organizations.c.party_id == merged,
                              set_={"party_id": survivor})
        n_tickets = await update_docs(records.c.party_id == merged, set_={"party_id": survivor})
    n_orgs = len(orgs)
    return {"repointed": n_orgs + n_tickets, "customer_organizations": n_orgs, "tickets": n_tickets}

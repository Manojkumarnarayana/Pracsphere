"""Who may read the client-portal feeds (PLATFORM-CONTRACTS.md contract 5; gap1 P1-03).

Fail closed, in this order:
  * the feeds are off (404 `portal_disabled`) unless PORTAL_ENABLED is true;
  * `X-Prac-Service-Key` must hold scope `portal` (401 / 403);
  * `X-Prac-Tenant` is required (400 `tenant_required`) and must be this firm when PRACAUTH_TENANT_ID is set (403);
  * `X-Prac-On-Behalf-Of` (the client's PracAuth user id, kept for audit) is required (422);
  * a party is served only after staff switched on "Share on client portal" for it in this tenant (`portal_shares`);
    anything else is an empty list, so the portal cannot tell an unshared party from an unknown one.
Every query then filters by `tenant_id == X-Prac-Tenant` and the party id from the path.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models.portal_share import PortalShare
from .service_auth import ServiceCaller, require_service


def portal_enabled() -> bool:
    return os.getenv("PORTAL_ENABLED", "").strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class PortalCaller:
    name: str
    tenant: str
    on_behalf_of: str


def portal_caller(caller: ServiceCaller = Depends(require_service("portal")), x_prac_tenant: str | None = Header(default=None),
                  x_prac_on_behalf_of: str | None = Header(default=None)) -> PortalCaller:
    if not portal_enabled():
        raise HTTPException(404, {"code": "portal_disabled", "message": "Client-portal feeds are not enabled"})
    tenant = (x_prac_tenant or "").strip()
    if not tenant:
        raise HTTPException(400, {"code": "tenant_required", "message": "X-Prac-Tenant is required"})
    firm = get_settings().pracauth_tenant_id
    if firm and tenant != firm:
        raise HTTPException(403, {"code": "wrong_tenant", "message": "This app serves another firm"})
    who = (x_prac_on_behalf_of or "").strip()
    if not who:
        raise HTTPException(422, {"code": "invalid_input", "message": "X-Prac-On-Behalf-Of is required"})
    return PortalCaller(caller.name, tenant[:64], who[:64])


def is_shared(db: Session, tenant: str, party_id: str) -> bool:
    row = db.scalar(select(PortalShare).where(PortalShare.tenant_id == tenant, PortalShare.party_id == party_id))
    return bool(row and row.shared)


def mask_tail(value: str, keep: int = 4) -> str:
    v = (value or "").strip()
    return ("*" * max(len(v) - keep, 0) + v[-keep:]) if v else ""

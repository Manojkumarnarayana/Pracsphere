"""Retention and purge endpoints (PLATFORM-CONTRACTS.md contract 13, gap1 P1-09).

GET  /api/governance/retention   PracHub service key (scope `governance`) + X-Prac-Tenant, or a person with manager+
POST /api/governance/purge       same key, or a person with admin; dry run unless dry_run=false and confirm=true

Deletion also needs GOVERNANCE_PURGE_ENABLED=true here and PracHub's legal holds (fail closed); see governance_engine.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import get_settings
from ..database import get_db
from ..deps import tenant_of
from ..service_auth import caller_for_key
from ..services import governance_engine as G
from ..services import retention
from ..vendor.pracauth_client import at_least

router = APIRouter(prefix="/governance", tags=["governance"])
_bearer = HTTPBearer(auto_error=False)


class PurgeIn(BaseModel):
    dry_run: bool = True
    class_key: str | None = Field(default=None, max_length=60)
    party_id: str | None = Field(default=None, max_length=64)
    subject_email: str | None = Field(default=None, max_length=254)
    request_ref: str = Field(default="", max_length=120)
    confirm: bool = False


def _caller(minimum: str):
    """(tenant, actor) for a PracHub service key with scope `governance`, or a signed-in person with `minimum`."""

    def dep(request: Request, db: Session = Depends(get_db), creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
            x_prac_service_key: str | None = Header(default=None), x_prac_tenant: str | None = Header(default=None)):
        if x_prac_service_key and creds is None:
            caller = caller_for_key(x_prac_service_key)
            if caller is None:
                raise HTTPException(401, {"code": "invalid_service_key", "message": "Unknown or missing service key"})
            if "governance" not in caller.scopes:
                raise HTTPException(403, {"code": "scope_denied", "message": "Service key lacks scope governance"})
            s = get_settings()
            tenant = x_prac_tenant or s.pracauth_tenant_id or "default"
            return tenant, G.audit.SystemActor(f"{caller.name} (service)", "system")
        user = get_current_user(request, creds, db)
        if not at_least(user.level, minimum):
            raise HTTPException(403, {"code": "insufficient_level", "message": f"Requires {minimum} access"})
        return tenant_of(user), user

    return dep


@router.get("/retention")
def get_retention(who=Depends(_caller("manager")), db: Session = Depends(get_db)):  # noqa: ANN001
    tenant, _ = who
    return G.summary(db, tenant, retention.classes())


@router.post("/purge")
def post_purge(body: PurgeIn, request: Request, who=Depends(_caller("admin")), db: Session = Depends(get_db)):  # noqa: ANN001
    tenant, actor = who
    try:
        return G.purge(db, tenant, retention.classes(), dry_run=body.dry_run, class_key=body.class_key,
                       party_id=body.party_id, subject_email=body.subject_email, request_ref=body.request_ref,
                       confirm=body.confirm, actor=actor, request=request)
    except G.PurgeRefused as e:
        raise HTTPException(e.status, {"code": e.code, "message": e.message})

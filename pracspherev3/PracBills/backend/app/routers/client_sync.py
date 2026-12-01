"""Client sync with PracHub, the central client master (PLATFORM-CONTRACTS.md contract 25).

PracHub's "Client sync" page asks every app which clients it holds, shows what is linked, what only needs linking and
what is missing, and can link or add a client here. PracBills's client record is the **business** whose books it keeps
(the business's own customers and vendors stay in PracBills, decision D-04). Routes take the signed-in person's own token.

    GET  /api/client-sync           the firm's businesses, with GSTIN, PAN, TAN and PracHub party
    POST /api/client-sync/link      link a business to a party, or unlink it (party_id null)
    POST /api/client-sync/create    add a business for a party and link it
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, hub_client
from ..database import get_db, utcnow
from ..deps import err, iso, load_business, manager, tenant_of, viewer
from ..models import Business, User
from . import businesses as B

router = APIRouter(prefix="/client-sync", tags=["client-sync"])
KIND, NEEDS = "business", ""
# PracHub entity type -> PracBills constitution (routers/businesses.py CONSTITUTIONS); unknown ones are left blank
CONSTITUTION = {"sole_proprietorship": "proprietorship", "individual": "proprietorship", "partnership_firm": "partnership",
                "llp": "llp", "company": "private_limited", "huf": "huf", "trust": "trust", "society": "society"}


def item(b: Business) -> dict[str, Any]:
    return {"id": str(b.id), "kind": KIND, "name": b.legal_name or b.name, "gstin": b.gstin, "pan": b.pan, "tan": b.tan,
            "cin": b.cin, "party_id": b.hub_party_id, "active": b.is_active, "url": "/setup", "updated_at": iso(b.updated_at)}


@router.get("")
def roster(user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(Business).where(Business.tenant_id == tenant_of(user)).order_by(Business.name)).all()
    return {"app_key": "pracbills", "kind": KIND, "needs": NEEDS, "can_create": True, "items": [item(b) for b in rows],
            "generated_at": iso(utcnow())}


def _party(request: Request, party_id: str) -> dict[str, Any]:
    try:
        p = hub_client.get_party(party_id, token=getattr(request.state, "access_token", None))
    except hub_client.HubUnavailable:
        raise err(503, "hub_unavailable", "PracHub (party master) is unreachable") from None
    if p is None:
        raise err(422, "unknown_party", "Party not found in PracHub")
    if p.get("status") == "merged" and p.get("merged_into_id"):
        raise err(422, "party_merged", f"Party was merged into {p['merged_into_id']}; link that one")
    return p


class LinkIn(BaseModel):
    id: str
    party_id: str | None = Field(default=None, max_length=64)


@router.post("/link")
def link(body: LinkIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)) -> dict[str, Any]:
    b = load_business(db, user, body.id)
    previous = b.hub_party_id
    if body.party_id:
        p = _party(request, body.party_id)
        b.hub_party_id = str(p["id"])
        summary = f"Linked to PracHub party {hub_client.snapshot(p)['name']}"
    else:
        b.hub_party_id, summary = None, "Unlinked from its PracHub party"
    if b.hub_party_id != previous:
        audit.record(db, actor=user, action="business.party_linked" if b.hub_party_id else "business.party_unlinked",
                     entity_type="business", entity_id=str(b.id), label=b.name, party_id=b.hub_party_id or previous,
                     summary=summary, metadata={"previous_party_id": previous} if previous else {}, request=request)
    db.commit()
    return item(b)


class CreateIn(BaseModel):
    party_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    entity_type: str = ""
    gstin: str = ""
    pan: str = ""
    tan: str = ""
    cin: str = ""
    state_code: str = ""
    email: str = ""
    phone: str = ""


@router.post("/create", status_code=201)
def create(body: CreateIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)) -> dict[str, Any]:
    p = _party(request, body.party_id)
    pid = str(p["id"])
    if db.scalar(select(Business.id).where(Business.tenant_id == tenant_of(user), Business.hub_party_id == pid)) and not body.gstin:
        raise err(409, "duplicate", "This party already has a business in PracBills")
    gstin = body.gstin.strip().upper()
    if gstin and db.scalar(select(Business.id).where(Business.tenant_id == tenant_of(user), Business.gstin == gstin)):
        raise err(409, "duplicate", f"GSTIN {gstin} is already a business in PracBills")
    state = body.state_code.strip() or gstin[:2]
    if not state:
        raise err(422, "state_required", "PracBills needs the business's state. Add a GSTIN or an address with the state to the party in PracHub.")
    made = B.create_business(B.BusinessIn(name=body.name, legal_name=body.name, gstin=gstin, pan=body.pan.strip().upper(),
                                          state_code=state, tan=body.tan.strip().upper(), cin=body.cin.strip().upper(),
                                          constitution=CONSTITUTION.get(body.entity_type, ""), email=body.email, phone=body.phone,
                                          hub_party_id=pid), request, user, db)
    return item(load_business(db, user, made["id"]))

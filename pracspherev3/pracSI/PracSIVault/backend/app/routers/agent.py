"""PracAgent access, approvals and the executor lease (spec 04 section 5, spec 05 section 3).

Flow: PracAgent (service scope `agent`) finds a usable item for the person it works for -> asks to use it for one
action -> the vault checks the person's `use` permission, the item's agent settings and whether the action needs a
person's approval -> once allowed, PracAgent receives a single-use lease handle (never the secret) -> it hands the
handle to the executor (pracBrowser / pracAgentChromeEX, scope `redeem`), which redeems it once, inside its own
process, to type the credential into the portal -> PracAgent reports the result. Every step is audited without the
secret. The language model never sees a secret, so nothing can leak into chat.
"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, crypto, pracauth_recheck
from ..audit import SystemActor
from ..auth import member
from ..config import get_settings
from ..database import get_db, utcnow
from ..models import AgentRequest, User, VaultItem
from ..permissions import perms_for, user_perms
from ..schemas import AgentRequestIn, AgentRequestOut, DecisionIn, ItemOut, RedeemIn, RedeemOut
from ..service_auth import ServiceCaller, require_service
from ..vendor.pracauth_client import at_least
from .items import err, tenant_of

router = APIRouter(tags=["agent"])
OPEN = ("pending_approval", "approved")


def svc_tenant(x_prac_tenant: str | None = Header(default=None)) -> str:
    """Tenant named by a service call (PracAuth tenant id or the deployment's tenant slug)."""
    s = get_settings()
    t = (x_prac_tenant or "").strip() or s.pracauth_tenant_id or s.pracauth_tenant
    if s.pracauth_tenant_id and t not in (s.pracauth_tenant_id, s.pracauth_tenant):
        raise err(403, "wrong_tenant", "This vault serves another firm")
    return t


def same_firm(named: str, row_tenant: str) -> bool:
    """A service names its firm by PracAuth tenant id or by this deployment's slug; rows hold the tenant id."""
    s = get_settings()
    return named in (row_tenant, s.pracauth_tenant_id or "\0") or (named == s.pracauth_tenant and
                                                                   (not s.pracauth_tenant_id or row_tenant == s.pracauth_tenant_id))


def lease_hash(lease: str) -> str:
    return hashlib.sha256(lease.encode()).hexdigest()


def approval_actions(item: VaultItem) -> set[str]:
    base = {a.strip() for a in get_settings().approval_actions.split(",") if a.strip()}
    return base | {a.strip() for a in item.approval_actions if a.strip()}


def _person(db: Session, tenant: str, uid: str) -> User:
    p = db.scalars(select(User).where(User.pracauth_user_id == uid)).first()
    if p is None or not same_firm(tenant, p.tenant_id):
        raise err(422, "unknown_person", "PracAgent must act for a person who uses PracSIVault")
    if not p.is_active:
        raise err(403, "person_revoked", "That person's vault access has been revoked")
    try:  # and PracAuth must still say ACTIVE with an app:pracsivault grant (pracauth_recheck.py)
        live = pracauth_recheck.check(p.pracauth_user_id)
    except pracauth_recheck.PersonRevoked:
        raise err(403, "person_revoked", "PracSphere sign-in says this person may no longer use PracSIVault") from None
    except pracauth_recheck.RecheckUnavailable:
        raise err(503, "pracauth_unavailable", "Cannot confirm this person with PracSphere sign-in right now") from None
    if live and live != p.level:
        p.level = live  # the grant wins, up or down
    if live and pracauth_recheck.tenant_id(p.pracauth_user_id) != p.tenant_id:
        raise err(403, "person_revoked", "The person's office authority has changed")
    p._platform_admin = pracauth_recheck.platform_admin(p.pracauth_user_id)
    return p


def _req_out(r: AgentRequest, db: Session, lease: str | None = None) -> AgentRequestOut:
    o = AgentRequestOut.model_validate(r)
    item = db.get(VaultItem, r.item_id)
    o.item_title = item.title if item else ""
    o.lease = lease
    return o


def _issue_lease(r: AgentRequest) -> str:
    lease = "lease_" + secrets.token_urlsafe(32)
    r.lease_hash = lease_hash(lease)
    r.lease_expires_at = utcnow() + timedelta(seconds=get_settings().lease_ttl_seconds)
    return lease


def _actor(caller: ServiceCaller) -> SystemActor:
    return SystemActor(name=caller.name, kind="service")


# ---------------- PracAgent (service scope `agent`) ----------------
@router.get("/agent/items", response_model=list[ItemOut])
def agent_items(on_behalf_of: str, party_id: str | None = None, portal: str | None = None,
                caller: ServiceCaller = Depends(require_service("agent")), tenant: str = Depends(svc_tenant),
                db: Session = Depends(get_db)):
    """Items PracAgent may use for this person: metadata and masks only (pracAiSync's directory reads this too)."""
    if not get_settings().agent_service_requests:
        raise err(403, "use_pracmcp", "Use a person-authenticated connection for credential metadata")
    return usable_items(db, _person(db, tenant, on_behalf_of), party_id, portal)


def usable_items(db: Session, person: User, party_id: str | None = None, portal: str | None = None) -> list[ItemOut]:
    q = select(VaultItem).where(VaultItem.tenant_id == person.tenant_id, VaultItem.status == "active",
                                VaultItem.agent_access == "use")
    if party_id:
        q = q.where(VaultItem.party_id == party_id)
    if portal:
        q = q.where(VaultItem.portal == portal.lower())
    res = []
    for it in db.scalars(q.order_by(VaultItem.title)).all():
        p = user_perms(it, person)
        if p.use:
            o = ItemOut.model_validate(it)
            from ..client_data import safe_public
            o.public = safe_public(it.public)
            o.my_permissions = {"use": True}
            res.append(o)
    return res


@router.post("/agent/requests", response_model=AgentRequestOut, status_code=201)
def agent_request(body: AgentRequestIn, request: Request, caller: ServiceCaller = Depends(require_service("agent")),
                  tenant: str = Depends(svc_tenant), db: Session = Depends(get_db)):
    if not get_settings().agent_service_requests:
        raise err(403, "use_pracmcp", "PracAgent asks for credentials through pracMCP, signed in as the person "
                                      "(AGENT_SERVICE_REQUESTS is off)")
    person = _person(db, tenant, body.on_behalf_of)
    return create_request(db, request, person, body, agent=caller.name, actor=_actor(caller))


def create_request(db: Session, request: Request, person: User, body: AgentRequestIn, *, agent: str,
                   actor: SystemActor) -> AgentRequestOut:
    """Shared by the service-key route and the MCP tool (where `person` is the PracAuth-signed-in caller)."""
    item = db.get(VaultItem, body.item_id)
    if item is None or item.tenant_id != person.tenant_id:
        raise err(404, "not_found", "Item not found")
    if item.status != "active":
        raise err(409, "archived", "Item is archived")
    if item.agent_access != "use":
        raise err(403, "agent_off", "PracAgent is not allowed to use this item")
    if not user_perms(item, person).use:
        raise err(403, "no_use", "The person PracAgent works for may not use this item")
    action = body.action.strip().lower()
    if item.agent_actions and action not in {a.lower() for a in item.agent_actions}:
        raise err(403, "action_not_allowed", "This action is not allowed for the item")
    if body.party_id and item.party_id and body.party_id != item.party_id:
        raise err(422, "party_mismatch", "This credential belongs to another client")
    needs = action in approval_actions(item)
    r = AgentRequest(tenant_id=person.tenant_id, item_id=item.id, agent=agent, on_behalf_of=person.pracauth_user_id,
                     on_behalf_name=person.display_name or person.email, action=action, purpose=body.purpose,
                     task_ref=body.task_ref, party_id=body.party_id or item.party_id, note=body.note,
                     status="pending_approval" if needs else "approved", needs_approval=needs)
    db.add(r)
    db.flush()
    lease = None if needs else _issue_lease(r)
    audit.record(db, actor=actor, action="agent.request", entity_type="vault_item", entity_id=str(item.id),
                 label=item.title, party_id=item.party_id, request=request, tenant_id=person.tenant_id,
                 summary=f"{agent} for {r.on_behalf_name}: {action} ({body.purpose})"
                         + (" - waiting for approval" if needs else ""),
                 metadata={"request_id": str(r.id), "action": action, "purpose": body.purpose, "task_ref": body.task_ref,
                           "on_behalf_of": r.on_behalf_of, "needs_approval": needs})
    db.commit()
    return _req_out(r, db, lease)


@router.get("/agent/requests/{request_id}", response_model=AgentRequestOut)
def agent_request_status(request_id: uuid.UUID, caller: ServiceCaller = Depends(require_service("agent")),
                         tenant: str = Depends(svc_tenant), db: Session = Depends(get_db)):
    """Poll an approval. The lease is handed out once, on the first poll after approval."""
    if not get_settings().agent_service_requests:
        raise err(403, "use_pracmcp", "Use a person-authenticated connection")
    r = db.get(AgentRequest, request_id)
    if r is None or not same_firm(tenant, r.tenant_id) or r.agent != caller.name:
        raise err(404, "not_found", "Request not found")
    return poll_request(db, r)


def poll_request(db: Session, r: AgentRequest) -> AgentRequestOut:
    lease = None
    if r.status == "approved" and not r.lease_hash and r.used_at is None:
        lease = _issue_lease(r)
        db.commit()
    elif r.status == "approved" and r.lease_expires_at and r.lease_expires_at < utcnow() and r.used_at is None:
        r.status, r.lease_hash = "expired", ""
        db.commit()
    return _req_out(r, db, lease)


class ResultIn(BaseModel):
    ok: bool
    summary: str = Field(default="", max_length=1000)
    outputs: dict[str, str] = Field(default_factory=dict)  # e.g. {"srn": "...", "vault_doc": "..."} - no secrets


@router.post("/agent/requests/{request_id}/result", status_code=204)
def agent_result(request_id: uuid.UUID, body: ResultIn, request: Request,
                 caller: ServiceCaller = Depends(require_service("agent")), tenant: str = Depends(svc_tenant),
                 db: Session = Depends(get_db)):
    if not get_settings().agent_service_requests:
        raise err(403, "use_pracmcp", "Use a person-authenticated connection")
    r = db.get(AgentRequest, request_id)
    if r is None or not same_firm(tenant, r.tenant_id) or r.agent != caller.name:
        raise err(404, "not_found", "Request not found")
    record_result(db, request, r, body, _actor(caller))


def record_result(db: Session, request: Request, r: AgentRequest, body: "ResultIn", actor: SystemActor) -> None:
    item = db.get(VaultItem, r.item_id)
    audit.record(db, actor=actor, action="agent.result", entity_type="vault_item", entity_id=str(r.item_id),
                 label=item.title if item else "", party_id=r.party_id, request=request, tenant_id=r.tenant_id,
                 summary=f"{r.action} {'done' if body.ok else 'failed'}: {body.summary}"[:1000],
                 metadata={"request_id": str(r.id), "ok": body.ok, "outputs": {k: str(v)[:200] for k, v in body.outputs.items()}})
    db.commit()


# ---------------- executor (service scope `redeem`) ----------------
@router.post("/agent/leases/redeem", response_model=RedeemOut)
def redeem(body: RedeemIn, request: Request, caller: ServiceCaller = Depends(require_service("redeem")),
           tenant: str = Depends(svc_tenant), db: Session = Depends(get_db)):
    """Single use; person and grant rechecked against PracAuth's bounded cache before secret release (AGT-05).

    The request row is locked (SELECT ... FOR UPDATE) until this transaction ends, so two executors redeeming the
    same lease at once are serialised: the second one re-reads the row after the first commits, finds the lease
    hash cleared and gets 404. Without the lock both could pass the `used_at` check and both receive the secret.
    """
    r = db.scalars(select(AgentRequest).where(AgentRequest.lease_hash == lease_hash(body.lease))
                   .with_for_update()).first()
    if r is None or not same_firm(tenant, r.tenant_id):
        raise err(404, "bad_lease", "Unknown or already used lease")
    now = utcnow()
    if r.status != "approved" or r.used_at is not None:
        raise err(409, "lease_closed", f"Lease is {r.status}")
    if r.lease_expires_at is None or r.lease_expires_at < now:
        r.status, r.lease_hash = "expired", ""
        db.commit()
        raise err(410, "lease_expired", "Lease expired; ask again")
    item = db.get(VaultItem, r.item_id)
    try:
        person = _person(db, r.tenant_id, r.on_behalf_of)
    except HTTPException as e:
        # Temporary identity outages must not consume the lease; confirmed revocation must.
        if e.status_code == 503:
            raise
        r.status, r.lease_hash = "revoked", ""
        audit.record(db, actor=_actor(caller), action="agent.use_refused", entity_type="vault_item",
                     entity_id=str(r.item_id), party_id=r.party_id, request=request, tenant_id=r.tenant_id,
                     summary="Person no longer authorised; lease refused",
                     metadata={"request_id": str(r.id), "code": e.detail["code"]})
        db.commit()
        raise
    ok = (item is not None and item.tenant_id == r.tenant_id and person.tenant_id == r.tenant_id
          and item.status == "active" and item.agent_access == "use"
          and (not item.agent_actions or r.action in {a.lower() for a in item.agent_actions})
          and (not r.party_id or not item.party_id or r.party_id == item.party_id)
          and (r.action not in approval_actions(item)
               or (r.decided_by and r.decided_by != r.on_behalf_of and r.decided_at is not None))
          and perms_for(item, person.pracauth_user_id, person.level, active=person.is_active).use)
    if not ok:
        r.status, r.lease_hash = "revoked", ""
        audit.record(db, actor=_actor(caller), action="agent.use_refused", entity_type="vault_item",
                     entity_id=str(r.item_id), label=item.title if item else "", party_id=r.party_id, request=request,
                     tenant_id=r.tenant_id, summary="Access changed after approval; lease refused",
                     metadata={"request_id": str(r.id)})
        db.commit()
        raise err(403, "access_changed", "Access was revoked after this request was approved")
    try:
        secret = crypto.decrypt_fields(item.wrapped_key, item.secret_ct)
    except crypto.VaultKeyError as e:
        raise err(503, "vault_keys", str(e))
    r.status, r.used_at, r.used_by, r.lease_hash = "used", now, caller.name, ""
    audit.record(db, actor=_actor(caller), action="agent.use", entity_type="vault_item", entity_id=str(item.id),
                 label=item.title, party_id=item.party_id, request=request, tenant_id=r.tenant_id,
                 summary=f"{r.agent} via {caller.name} for {r.on_behalf_name}: {r.action} ({r.purpose})",
                 metadata={"request_id": str(r.id), "fields": sorted(secret), "version": item.version,
                           "task_ref": r.task_ref})
    db.commit()
    from ..client_data import safe_public, CLIENT_KINDS, permitted_fields
    if item.kind in CLIENT_KINDS:
        secret = permitted_fields(secret)
    else:
        secret = {k: v for k, v in secret.items() if k in {"username", "user_id", "password", "api_key", "api_secret", "client_secret"}}
    safe = safe_public(item.public)
    if item.kind == "credential" and item.public.get("username") and "username" not in safe:
        secret.setdefault("username", str(item.public["username"]))
    return RedeemOut(item_id=item.id, request_id=r.id, action=r.action, portal=item.portal, public=safe,
                     secret=secret)


# ---------------- people: approvals and agent activity ----------------
def may_approve(item: VaultItem, r: AgentRequest, user: User) -> bool:
    if user.pracauth_user_id == r.on_behalf_of:  # maker-checker: not your own request
        return False
    p = user_perms(item, user)
    return p.share or (at_least(user.level, "manager") and p.any)


@router.get("/approvals", response_model=list[AgentRequestOut])
def approvals(user: User = Depends(member), db: Session = Depends(get_db), status: str = "pending_approval"):
    q = select(AgentRequest).where(AgentRequest.tenant_id == tenant_of(user))
    if status != "all":
        q = q.where(AgentRequest.status == status)
    res = []
    for r in db.scalars(q.order_by(AgentRequest.created_at.desc()).limit(200)).all():
        item = db.get(VaultItem, r.item_id)
        if item is not None and may_approve(item, r, user):
            res.append(_req_out(r, db))
    return res


@router.get("/agent/activity", response_model=list[AgentRequestOut])
def activity(user: User = Depends(member), db: Session = Depends(get_db), mine: bool = False,
             limit: int = Query(100, ge=1, le=500)):
    """PracAgent requests on items this person can see (or made on their behalf)."""
    q = select(AgentRequest).where(AgentRequest.tenant_id == tenant_of(user))
    if mine:
        q = q.where(AgentRequest.on_behalf_of == user.pracauth_user_id)
    res = []
    for r in db.scalars(q.order_by(AgentRequest.created_at.desc()).limit(limit)).all():
        item = db.get(VaultItem, r.item_id)
        if item is not None and user_perms(item, user).any:
            res.append(_req_out(r, db))
    return res


def _decide(request_id: uuid.UUID, approve: bool, body: DecisionIn, request: Request, user: User,
            db: Session) -> AgentRequestOut:
    r = db.get(AgentRequest, request_id)
    if r is None or r.tenant_id != tenant_of(user):
        raise err(404, "not_found", "Request not found")
    item = db.get(VaultItem, r.item_id)
    if item is None or not may_approve(item, r, user):
        raise err(403, "cannot_approve", "You cannot decide this request (it is yours, or you do not manage this item)")
    if r.status != "pending_approval":
        raise err(409, "already_decided", f"Request is {r.status}")
    r.status = "approved" if approve else "denied"
    r.decided_by, r.decided_by_name = user.pracauth_user_id, user.display_name or user.email
    r.decided_at, r.decision_note = utcnow(), body.note
    audit.record(db, actor=user, action="agent.approve" if approve else "agent.deny", entity_type="vault_item",
                 entity_id=str(item.id), label=item.title, party_id=item.party_id, request=request,
                 summary=f"{'Approved' if approve else 'Denied'} {r.agent} {r.action} for {r.on_behalf_name}"
                         + (f": {body.note}" if body.note else ""),
                 metadata={"request_id": str(r.id)})
    db.commit()
    return _req_out(r, db)


@router.post("/approvals/{request_id}/approve", response_model=AgentRequestOut)
def approve(request_id: uuid.UUID, body: DecisionIn, request: Request, user: User = Depends(member),
            db: Session = Depends(get_db)):
    return _decide(request_id, True, body, request, user, db)


@router.post("/approvals/{request_id}/deny", response_model=AgentRequestOut)
def deny(request_id: uuid.UUID, body: DecisionIn, request: Request, user: User = Depends(member),
         db: Session = Depends(get_db)):
    return _decide(request_id, False, body, request, user, db)


@router.post("/agent/requests/{request_id}/cancel", response_model=AgentRequestOut)
def cancel(request_id: uuid.UUID, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    """The person PracAgent works for (or an approver) stops an open request."""
    r = db.get(AgentRequest, request_id)
    if r is None or r.tenant_id != tenant_of(user):
        raise err(404, "not_found", "Request not found")
    item = db.get(VaultItem, r.item_id)
    if r.on_behalf_of != user.pracauth_user_id and not (item and may_approve(item, r, user)):
        raise err(403, "cannot_cancel", "You cannot cancel this request")
    if r.status not in OPEN:
        raise err(409, "closed", f"Request is {r.status}")
    r.status, r.lease_hash = "revoked", ""
    audit.record(db, actor=user, action="agent.cancel", entity_type="vault_item", entity_id=str(r.item_id),
                 label=item.title if item else "", party_id=r.party_id, request=request,
                 summary=f"Cancelled {r.agent} {r.action}", metadata={"request_id": str(r.id)})
    db.commit()
    return _req_out(r, db)

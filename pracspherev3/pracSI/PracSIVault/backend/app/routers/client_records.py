"""Person-bound client access and full-value records (CLT-01..08)."""
from __future__ import annotations

import uuid
from copy import deepcopy
from typing import Literal
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from .. import audit, client_access as access, crypto, hub_client
from ..auth import get_current_user, get_client
from ..client_data import CLIENT_KINDS, permitted_fields, release_status
from ..database import get_db, utcnow
from ..masking import FieldRefused, norm_key
from ..models import AgentRequest, ClientAssignment, PiiToken, User, VaultItem
from ..vendor.pracauth_client import AuthError, PracAuthUnavailable, app_level
from .items import err

router = APIRouter(tags=["client records"])
PURPOSES = frozenset({"accounting", "taxation", "kyc", "gst_filing", "roc_filing", "drafting", "tds_filing",
                      "income_tax", "audit", "payroll", "client_service", "internal_ops", "tax_filing",
                      "legal_matter", "support", "onboarding", "other"})


def fresh_person(request: Request, user: User = Depends(get_current_user)) -> User:
    """Raw-value release and assignment administration require a current session/person, not a stale role claim."""
    try:
        session = object_session(user)
        if session is not None:
            local = session.get(User, user.id, populate_existing=True)
            if local is None:
                raise err(401, "identity_revoked", "Current sign-in is no longer authorised")
            user = local  # Local offboarding/tenant changes must beat an earlier ORM snapshot.
        client = get_client()
        token = request.state.access_token
        principal = client.verify(token)
        state = client.introspect(token)
        view = client.get_user(user.pracauth_user_id)
    except AuthError:
        raise err(401, "identity_revoked", "Current sign-in is no longer authorised") from None
    except PracAuthUnavailable:
        raise err(503, "identity_unavailable", "Cannot confirm current identity") from None
    if (not user.is_active or principal.sub != user.pracauth_user_id or principal.tenant_id != user.tenant_id
            or not principal.session_id or not state.get("active") or state.get("sub") != principal.sub
            or state.get("sid") != principal.session_id or state.get("tid") != principal.tenant_id or not view
            or view.get("id") != principal.sub
            or view.get("tenant_id") != user.tenant_id or str(view.get("status", "")).upper() != "ACTIVE"):
        raise err(401, "identity_revoked", "Current sign-in is no longer authorised")
    level = app_level(view.get("roles") or [], "pracsivault")
    if level is None:
        raise err(403, "app_access_denied", "Current sign-in has no vault access")
    user.level = level
    user._platform_admin = "platform:admin" in (view.get("roles") or [])
    return user


def owner(user: User = Depends(fresh_person)) -> User:
    if not access.is_owner(user):
        raise err(403, "owner_required", "Office owner authority is required")
    return user


def check_scope(db: Session, user: User, parties: list[str], purpose: str, *, access_token: str | None = None) -> None:
    if purpose not in PURPOSES:
        raise err(422, "unknown_purpose", "Use a supported office processing purpose")
    if not parties or any(not p or not access.may_access(db, user, p) for p in parties):
        raise err(404, "client_not_found", "Client not found")
    # Owner authority is all OFFICE clients, not every syntactically valid UUID.
    # Locally known client links are tenant-bound; first use resolves through the real master API.
    for party in parties:
        known = (db.scalar(select(ClientAssignment.id).where(ClientAssignment.tenant_id == user.tenant_id,
                                                           ClientAssignment.party_id == party))
                 or db.scalar(select(VaultItem.id).where(VaultItem.tenant_id == user.tenant_id, VaultItem.party_id == party))
                 or db.scalar(select(PiiToken.token).where(PiiToken.tenant_id == user.tenant_id, PiiToken.party_id == party)))
        if known:
            continue
        try:
            master = hub_client.get_party(party, token=access_token) if access_token else None
        except hub_client.HubUnavailable:
            raise err(503, "hub_unavailable", "Cannot confirm the office client master") from None
        if master is None:
            raise err(404, "client_not_found", "Client not found")


class ScopeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    party_ids: list[str] = Field(min_length=1, max_length=50)
    purpose: str = Field(min_length=2, max_length=40)


class ScopeOut(BaseModel):
    party_ids: list[str]
    purpose: str
    allowed: bool
    data_class: Literal["personal_sensitive"] = "personal_sensitive"


class AssignmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(min_length=1, max_length=64)


class AssignmentOut(BaseModel):
    party_id: str
    user_id: str
    active: bool


class AccessMeOut(BaseModel):
    user_id: str
    tenant_id: str
    is_owner: bool
    assigned_party_ids: list[str]
    data_class: Literal["personal_sensitive"] = "personal_sensitive"


@router.get("/client-access/me", response_model=AccessMeOut)
def access_me(response: Response, user: User = Depends(fresh_person), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return AccessMeOut(user_id=user.pracauth_user_id, tenant_id=user.tenant_id, is_owner=access.is_owner(user),
                       assigned_party_ids=access.assigned_ids(db, user))


class PersonOut(BaseModel):
    user_id: str
    name: str


class MigrationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    apply: bool = False
    data_class: Literal["personal_sensitive"] = "personal_sensitive"


class MigrationOut(BaseModel):
    apply: bool
    inspected: int
    affected: int
    migrated: int


@router.post("/client-access/migrate-public", response_model=MigrationOut)
def migrate_public(body: MigrationIn, response: Response, user: User = Depends(owner), db: Session = Depends(get_db)):
    from ..public_migration import migrate
    try:
        result = migrate(db, user, apply=body.apply)
    except crypto.VaultKeyError:
        db.rollback()
        raise err(503, "vault_keys", "Encrypted storage repair is unavailable") from None
    except FieldRefused:
        db.rollback()
        raise err(409, "client_record_needs_repair", "Legacy storage contains an unsupported field format") from None
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return MigrationOut(**result)


@router.get("/client-access/people", response_model=list[PersonOut])
def client_people(response: Response, user: User = Depends(owner), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return [PersonOut(user_id=p.pracauth_user_id, name=p.display_name) for p in db.scalars(
        select(User).where(User.tenant_id == user.tenant_id, User.is_active.is_(True)).order_by(User.display_name))]


@router.post("/client-access/check", response_model=ScopeOut)
def check_access(body: ScopeIn, response: Response, request: Request, user: User = Depends(fresh_person), db: Session = Depends(get_db)):
    check_scope(db, user, body.party_ids, body.purpose, access_token=request.state.access_token)
    response.headers["Cache-Control"] = "no-store"
    return ScopeOut(party_ids=body.party_ids, purpose=body.purpose, allowed=True)


@router.get("/client-access/{party_id}/assignments", response_model=list[AssignmentOut])
def assignments(party_id: str, user: User = Depends(owner), db: Session = Depends(get_db)):
    return [AssignmentOut(party_id=r.party_id, user_id=r.user_id, active=r.revoked_at is None)
            for r in db.scalars(select(ClientAssignment).where(ClientAssignment.tenant_id == user.tenant_id,
                                                              ClientAssignment.party_id == party_id))]


@router.put("/client-access/{party_id}/assignments", response_model=AssignmentOut)
def assign(party_id: str, body: AssignmentIn, request: Request, user: User = Depends(owner), db: Session = Depends(get_db)):
    target = db.scalar(select(User).where(User.tenant_id == user.tenant_id, User.pracauth_user_id == body.user_id,
                                         User.is_active.is_(True)))
    if target is None:
        raise err(422, "unknown_person", "The employee must first sign in to this office's vault")
    hub_client.require_party_snapshot(party_id, request.state.access_token)
    row = db.scalar(select(ClientAssignment).where(ClientAssignment.tenant_id == user.tenant_id,
                                                  ClientAssignment.party_id == party_id, ClientAssignment.user_id == body.user_id))
    if row is None:
        row = ClientAssignment(tenant_id=user.tenant_id, party_id=party_id, user_id=body.user_id,
                               granted_by=user.pracauth_user_id, created_at=utcnow())
        db.add(row)
    else:
        row.revoked_at, row.granted_by = None, user.pracauth_user_id
    audit.record(db, actor=user, action="client.assignment.grant", entity_type="client_assignment", party_id=party_id,
                 metadata={"user_id": body.user_id}, request=request)
    db.commit()
    return AssignmentOut(party_id=party_id, user_id=body.user_id, active=True)


@router.delete("/client-access/{party_id}/assignments/{user_id}", response_model=AssignmentOut)
def unassign(party_id: str, user_id: str, request: Request, user: User = Depends(owner), db: Session = Depends(get_db)):
    row = db.scalar(select(ClientAssignment).where(ClientAssignment.tenant_id == user.tenant_id,
                                                  ClientAssignment.party_id == party_id, ClientAssignment.user_id == user_id))
    if row is None:
        raise err(404, "not_found", "Assignment not found")
    row.revoked_at = utcnow()
    for run in db.scalars(select(AgentRequest).where(AgentRequest.tenant_id == user.tenant_id,
                          AgentRequest.party_id == party_id, AgentRequest.on_behalf_of == user_id,
                          AgentRequest.status.in_(("pending_approval", "approved")))):
        run.status, run.lease_hash = "revoked", ""
    audit.record(db, actor=user, action="client.assignment.revoke", entity_type="client_assignment", party_id=party_id,
                 metadata={"user_id": user_id}, request=request)
    db.commit()
    return AssignmentOut(party_id=party_id, user_id=user_id, active=False)


class RecordOut(BaseModel):
    item_id: uuid.UUID
    party_id: str
    kind: str
    fields: dict[str, str]
    data_class: Literal["personal_sensitive"] = "personal_sensitive"
    field_status: dict[str, str] = Field(default_factory=dict)


def final_scope(db: Session, request: Request, user: User, parties: list[str], purpose: str) -> User:
    """Release-time identity and assignment guard shared by REST and MCP reads."""
    user = fresh_person(request, user)
    check_scope(db, user, parties, purpose, access_token=request.state.access_token)
    return user


def _record_state(row: VaultItem) -> tuple:
    return (row.tenant_id, row.link_type, row.party_id, row.kind, row.status, row.version,
            row.wrapped_key, row.secret_ct, deepcopy(row.public))


def _token_state(row: PiiToken) -> tuple:
    return (row.tenant_id, row.party_id, row.field_type, row.released_at, row.wrapped_key, row.ciphertext)


def read_records(party_id: str, purpose: str, request: Request, user: User, db: Session,
                 *, offset: int = 0, limit: int | None = None, include_fields: list[str] | None = None,
                 fields_only: bool = False) -> tuple[list[RecordOut], bool, dict[uuid.UUID, list[str]]]:
    """Own-app release implementation. Optional stable paging never decrypts discarded rows."""
    check_scope(db, user, [party_id], purpose, access_token=request.state.access_token)
    query = select(VaultItem).where(VaultItem.tenant_id == user.tenant_id, VaultItem.link_type == "party",
                     VaultItem.party_id == party_id, VaultItem.kind.in_(CLIENT_KINDS), VaultItem.status == "active").order_by(VaultItem.id)
    if limit is not None:
        query = query.offset(offset).limit(limit + 1)
    rows = list(db.scalars(query))
    has_more = limit is not None and len(rows) > limit
    if has_more:
        rows = rows[:limit]
    states = {row.id: _record_state(row) for row in rows}
    result, field_names = [], {}
    for row in rows:
        try:
            values = {**row.public, **crypto.decrypt_fields(row.wrapped_key, row.secret_ct)}
        except crypto.VaultKeyError:
            raise err(503, "vault_keys", "Encrypted client data is unavailable") from None
        # Discover names without serializing legacy values. A malformed unselected
        # field must not prevent safe discovery or another complete field batch.
        permitted_names = set(permitted_fields({key: "" for key in values}))
        field_names[row.id] = sorted({norm_key(key) for key in permitted_names})
        selected = {} if fields_only else {key: value for key, value in values.items()
            if key in permitted_names and (include_fields is None or norm_key(key) in include_fields)}
        if any(not isinstance(value, str) for value in selected.values()):
            raise err(409, "client_record_needs_repair", "A selected business field needs a supported original format")
        fields = permitted_fields(selected)
        result.append(RecordOut(item_id=row.id, party_id=party_id, kind=row.kind, fields=fields,
            field_status=release_status(values)))
    for item_id, state in states.items():
        current = db.get(VaultItem, item_id, populate_existing=True)
        if current is None or _record_state(current) != state:
            raise err(404, "client_record_changed", "Client information changed; request it again")
    user = final_scope(db, request, user, [party_id], purpose)
    audit.record(db, actor=user, action="client.records.read", entity_type="client", entity_id=party_id,
                 party_id=party_id, metadata={"purpose": purpose, "count": len(result)}, request=request)
    db.commit()
    return result, has_more, field_names


@router.get("/parties/{party_id}/records", response_model=list[RecordOut])
def records(party_id: str, purpose: str, request: Request, response: Response,
            user: User = Depends(fresh_person), db: Session = Depends(get_db)):
    result, _, _ = read_records(party_id, purpose, request, user, db)
    response.headers["Cache-Control"] = "no-store"
    return result


class ResolveIn(ScopeIn):
    tokens: list[str] = Field(min_length=1, max_length=200)


class ResolvedToken(BaseModel):
    token: str
    party_id: str
    type: str
    value: str
    data_class: str = "personal_sensitive"
    field_status: dict[str, str] = Field(default_factory=dict)
    restriction_code: Literal["regulated_data_restricted"] | None = None


class ResolveOut(BaseModel):
    items: list[ResolvedToken]
    data_class: str = "personal_sensitive"


@router.post("/client-access/resolve", response_model=ResolveOut)
def resolve(body: ResolveIn, request: Request, response: Response,
            user: User = Depends(fresh_person), db: Session = Depends(get_db)):
    check_scope(db, user, body.party_ids, body.purpose, access_token=request.state.access_token)
    verified, states = [], {}
    for token in dict.fromkeys(body.tokens):
        row = db.get(PiiToken, token)
        if (row is None or row.tenant_id != user.tenant_id or row.released_at is not None or not row.party_id
                or row.party_id not in body.party_ids or not permitted_fields({row.field_type: "check"})):
            raise err(404, "not_found", "Authorised client token not found")
        verified.append(row)
        states[row.token] = _token_state(row)
    items = []
    for row in verified:
        try:
            value = crypto.decrypt_fields(row.wrapped_key, row.ciphertext).get("v", "")
        except crypto.VaultKeyError:
            raise err(503, "vault_keys", "Encrypted client data is unavailable") from None
        if not isinstance(value, str):
            raise err(409, "client_record_needs_repair", "A selected business field needs a supported original format")
        regulated = norm_key(row.field_type) in {"aadhaar", "aadhaar_number", "uid"}
        items.append(ResolvedToken(token=row.token, party_id=row.party_id, type=row.field_type,
            value="[REGULATED_AADHAAR_FIELD_RESTRICTED]" if regulated else permitted_fields({row.field_type: value})[row.field_type],
            field_status=release_status({row.field_type: value}),
            restriction_code="regulated_data_restricted" if regulated else None))
    for token, state in states.items():
        current = db.get(PiiToken, token, populate_existing=True)
        if current is None or _token_state(current) != state:
            raise err(404, "not_found", "Authorised client token not found")
    user = final_scope(db, request, user, body.party_ids, body.purpose)
    for party in sorted({row.party_id for row in verified}):
        audit.record(db, actor=user, action="client.tokens.resolve", entity_type="client_tokens", party_id=party,
                     metadata={"purpose": body.purpose, "count": sum(row.party_id == party for row in verified)}, request=request)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return ResolveOut(items=items)

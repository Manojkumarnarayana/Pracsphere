"""PracClientPortal feed: `/api/portal/parties/{party_id}/tickets...` (PracClientPortal spec 06 s3-4).

Not under /api/v1: these routes take no user token. The caller is a service with `X-Prac-Service-Key` (scope `portal`,
keys in PRACSPHERE_SERVICE_KEYS, only their SHA-256 stored), `X-Prac-Tenant` (must equal PRACSPHERE_TENANT_ID) and
`X-Prac-On-Behalf-Of` (the client's PracAuth user id, recorded on writes). The portal has already checked that the
client may see the party; this side checks that every ticket returned or changed belongs to that party.
Data is read and written inside the PracSupport tenant PRACSPHERE_TENANT_KEY.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import get_settings
from app.db import query as q
from app.db.base import new_id, split
from app.db.engine import current_pg
from app.db.tables.notifications import pracsphere_idempotency
from app.modules.incidents.schema import IncidentCreate, IncidentUpdate
from app.modules.incidents.service import cancel_incident, create_incident, get_incident, update_incident
from app.modules.tenancy.scope import tenant_scope
from app.platform.audit.service import write_audit_event
from app.platform.records.repository import find_docs, order, update_record


from . import service as svc

router = APIRouter(prefix="/api/portal/parties/{party_id}", tags=["PracSphere client portal"])


def _deny(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


def caller_for(key: str) -> str | None:
    """Caller name for a presented key with scope `portal`, or None."""
    digest = hashlib.sha256(key.encode()).hexdigest()
    for entry in (get_settings().pracsphere_service_keys or "").split(";"):
        parts = entry.strip().split(":")
        if len(parts) != 3:
            continue
        name, sha, scopes = parts
        if hmac.compare_digest(sha.lower(), digest) and "portal" in scopes.split("|"):
            return name
    return None


class Caller(BaseModel):
    name: str
    on_behalf_of: str


async def portal_caller(request: Request, x_prac_service_key: str = Header(default=""), x_prac_tenant: str = Header(default=""),
                        x_prac_on_behalf_of: str = Header(default="")):  # noqa: ANN201
    """Service-key check, then run the request inside the configured PracSupport tenant."""
    s = get_settings()
    if not s.pracsphere_service_keys:
        raise _deny(404, "not_enabled", "The PracSphere portal feed is not enabled")
    name = caller_for(x_prac_service_key) if x_prac_service_key else None
    if name is None:
        raise _deny(401, "invalid_service_key", "Invalid service key")
    if not s.pracsphere_tenant_id or x_prac_tenant != s.pracsphere_tenant_id:
        raise _deny(403, "wrong_tenant", "This PracSupport serves another firm")
    from app.modules.tenancy.service import get_tenant_by_key

    tenant = await get_tenant_by_key(s.pracsphere_tenant_key)
    if tenant is None:
        raise _deny(503, "tenant_missing", "The PracSupport tenant for the portal does not exist")
    with tenant_scope(str(tenant["_id"]), str(tenant["key"]), user_id=f"svc:{name}", workspace_role="system"):
        yield Caller(name=name, on_behalf_of=x_prac_on_behalf_of[:100])


async def owned(party_id: str, number: str) -> dict[str, Any]:
    t = await get_incident(number)
    if t is None or t.get("record_type") != svc.RECORD_TYPE or await svc.ticket_party(t) != party_id:
        raise _deny(404, "not_found", "Not found")  # another party's ticket looks exactly like a missing one
    return t


def _actor(c: Caller) -> str:
    return f"pracsphere:{c.on_behalf_of or c.name}"


# ---------------- reads ----------------
@router.get("/tickets")
async def list_tickets(party_id: str, c: Caller = Depends(portal_caller)):
    conds = await svc.party_filter(party_id)
    docs = await find_docs(*conds, order_by=order("updated_at", -1), limit=200)

    return {"items": [svc.item(svc_doc(d), party_id) for d in docs], "next_cursor": None,
            "generated_at": svc.iso(datetime.now(UTC))}


def svc_doc(d: dict[str, Any]) -> dict[str, Any]:
    d = dict(d)
    if "_id" in d:
        d["id"] = str(d.pop("_id"))
    return d


@router.get("/tickets/{number}")
async def ticket(party_id: str, number: str, c: Caller = Depends(portal_caller)):
    t = await owned(party_id, number)
    return {**svc.item(t, party_id), "description": t.get("description") or "", "replies": await svc.public_replies(number)}


# ---------------- writes ----------------
class Requester(BaseModel):
    model_config = ConfigDict(extra="ignore")
    client_user_id: str = Field(default="", max_length=100)
    name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=320)


class TicketIn(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=10000)
    category: str = Field(default="general", max_length=100)
    service_request_id: str = Field(default="", max_length=64)
    requester: Requester = Field(default_factory=Requester)


class ReplyIn(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=10000)
    author: str = Field(default="", max_length=200)
    author_kind: Literal["client", "staff"] = "client"  # staff = the firm answering from the portal's request queue


async def _idem_get(key: str) -> dict | None:
    if not key:
        return None
    t = pracsphere_idempotency
    row = await q.get(await current_pg(), t, t.c.key == key[:200])
    return row["response"] if row else None


async def _idem_put(key: str, response: dict) -> None:
    if key:  # first response wins ($setOnInsert): a key already stored is left as it is
        values = split(pracsphere_idempotency, {"key": key[:200], "response": response, "created_at": datetime.now(UTC)})
        values["id"] = new_id()
        await (await current_pg()).execute(
            pg_insert(pracsphere_idempotency).values(**values).on_conflict_do_nothing(index_elements=["key"]))


@router.post("/tickets", status_code=201)
async def create_ticket(party_id: str, body: TicketIn, c: Caller = Depends(portal_caller),
                        idempotency_key: str = Header(default="")):
    if (done := await _idem_get(idempotency_key)) is not None:
        return done
    orgs = await svc.org_ids_for_party(party_id)
    who = body.requester
    t = await create_incident(IncidentCreate(
        short_description=body.subject, description=body.description or None, caller=(who.email or who.name or None),
        category=body.category or None, channel="pracsphere_portal", source_persona=svc.CLIENT_PERSONA,
        customer_organization_id=orgs[0] if len(orgs) == 1 else None), actor_id=_actor(c))
    t = await update_record(t["number"], svc.RECORD_TYPE, {
        "party_id": party_id, "pracsphere_service_request_id": body.service_request_id or None,
        "pracsphere_requester": who.model_dump()}) or t
    out = svc.item(t, party_id)
    await _idem_put(idempotency_key, out)
    return out


@router.post("/tickets/{number}/replies", status_code=201)
async def reply(party_id: str, number: str, body: ReplyIn, c: Caller = Depends(portal_caller),
                idempotency_key: str = Header(default="")):
    if (done := await _idem_get(idempotency_key)) is not None:
        return done
    t = await owned(party_id, number)
    if t["state"] == "cancelled":
        raise _deny(409, "ticket_closed", "This ticket is closed")
    staff = body.author_kind == "staff"
    who = "Your firm" if staff else (t.get("pracsphere_requester") or {}).get("name") or "Client"
    await write_audit_event(entity_type=svc.RECORD_TYPE, entity_id=number, action="incident.commented", actor_id=_actor(c),
                            metadata={"body": body.body, "visibility": "public", "author_name": body.author or who,
                                      "author_persona": svc.STAFF_PERSONA if staff else svc.CLIENT_PERSONA})
    updates: dict[str, Any] = {"updated_at": datetime.now(UTC), "updated_by": _actor(c)}
    waiting = not staff and t.get("state") == "on_hold" and t.get("hold_reason") in (None, "", "awaiting_customer")
    if waiting:
        updates["customer_responded_at"] = datetime.now(UTC)
    await update_record(number, svc.RECORD_TYPE, updates)
    if waiting:  # the same rule as the employee portal: the customer's answer moves the ticket back into progress
        t = await update_incident(number, IncidentUpdate(state="in_progress"), actor_id=_actor(c))
    out = {"id": number, "status": svc.portal_status(await get_incident(number) or t)}
    await _idem_put(idempotency_key, out)
    return out


@router.post("/tickets/{number}/close")
async def close(party_id: str, number: str, c: Caller = Depends(portal_caller)):
    """The client is done: a resolved ticket becomes closed; an open one is cancelled. Closed/cancelled: no change."""
    t = await owned(party_id, number)
    if t["state"] == "resolved":
        try:
            t = await update_incident(number, IncidentUpdate(state="closed"), actor_id=_actor(c))
        except ValueError as e:  # e.g. an older ticket resolved without notes
            raise _deny(409, "not_closable", str(e)) from e
    elif t["state"] in svc.OPEN_STATES:
        t = await cancel_incident(number, actor_id=_actor(c))  # writes incident.cancelled with the state change
    return {"id": number, "status": svc.portal_status(t)}


@router.post("/tickets/{number}/reopen")
async def reopen(party_id: str, number: str, c: Caller = Depends(portal_caller)):
    """Same rule as the employee portal: only resolved or closed tickets can be reopened."""
    t = await owned(party_id, number)
    if t["state"] not in {"resolved", "closed"}:
        raise _deny(409, "not_reopenable", "Only resolved or closed tickets can be reopened")
    t = await update_incident(number, IncidentUpdate(state="in_progress"), actor_id=_actor(c))
    await write_audit_event(entity_type=svc.RECORD_TYPE, entity_id=number, action="incident.reopened", actor_id=_actor(c),
                            metadata={"body": "Reopened by the client in the portal", "author_persona": svc.CLIENT_PERSONA})
    return {"id": number, "status": svc.portal_status(t)}


class StatusIn(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    status: Literal["in_progress", "waiting_on_client", "completed", "rejected"]
    note: str = Field(default="", max_length=2000)
    author: str = Field(default="", max_length=200)


@router.post("/tickets/{number}/status")
async def set_status(party_id: str, number: str, body: StatusIn, c: Caller = Depends(portal_caller)):
    """Firm staff changed the request in the portal's queue (PracClientPortal D-28). Portal names map to PracSupport states:
    in_progress -> in_progress (reopens a resolved/closed ticket), waiting_on_client -> on_hold awaiting the customer,
    completed -> resolved (with a resolution note), rejected -> cancelled. Already there: no change (safe to repeat)."""
    t = await owned(party_id, number)
    state, actor = t.get("state"), _actor(c)
    if svc.portal_status(t) == body.status or (body.status == "completed" and state in {"resolved", "closed"}) \
            or (body.status == "rejected" and state == "cancelled"):
        return {"id": number, "status": svc.portal_status(t)}
    note = body.note or {"completed": "Completed by the firm in the client portal", "rejected": "Declined by the firm in the client portal",
                         "waiting_on_client": "Waiting for the client (set in the client portal)",
                         "in_progress": "In progress (set in the client portal)"}[body.status]
    if body.status == "rejected":
        if state not in svc.OPEN_STATES:
            raise _deny(409, "not_cancellable", "Only open tickets can be cancelled")
        t = await cancel_incident(number, actor_id=actor)
    elif body.status == "completed":
        t = await update_incident(number, IncidentUpdate(state="resolved", resolution_notes=note, resolution_code="other"),
                                  actor_id=actor)
    elif body.status == "waiting_on_client":
        if state not in svc.OPEN_STATES:
            raise _deny(409, "not_open", "Reopen the ticket first")
        t = await update_incident(number, IncidentUpdate(state="on_hold"), actor_id=actor)
        t = await update_record(number, svc.RECORD_TYPE, {"hold_reason": "awaiting_customer"}) or t
    else:
        reopening = state in {"resolved", "closed"}
        if state == "cancelled":
            raise _deny(409, "not_reopenable", "A cancelled ticket cannot be reopened")
        t = await update_incident(number, IncidentUpdate(state="in_progress"), actor_id=actor)
        if reopening:
            await write_audit_event(entity_type=svc.RECORD_TYPE, entity_id=number, action="incident.reopened", actor_id=actor,
                                    metadata={"body": note, "author_persona": svc.STAFF_PERSONA})
    return {"id": number, "status": svc.portal_status(t)}

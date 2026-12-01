"""Executor fill for a person (spec 02 EXE-01..06, spec 04 section 5a; decided by Sai 2026-11-05).

The pracBrowser desktop browser has a "Fill sign-in from vault" button. The person signed in on that desktop (a paired
device, re-checked against PracAuth by pracBrowser) is on a portal login page with a client selected. pracBrowser's
backend (service scope `fill`) lists the credentials that person may use there, then asks for one of them; the value
goes back once, `Cache-Control: no-store`, and the desktop types it into the user ID and password boxes only (it never
clicks sign in; captcha and OTP stay with the person).

This is a person's own use, not PracAgent's: it does not look at `agent_access` and does not use the agent request /
lease path (which stays for PracAgent, behind AGENT_SERVICE_REQUESTS). It needs:
* the person's own permission on the item (`FILL_PERMISSION`, default `use`; `view` implies `use`),
* ALLOW_HUMAN_REVEAL on (no secret reaches a person's machine when it is off),
* the page host belonging to the item (portal key or `public.login_url`, `app/portal_hosts.py`),
* the same firm, an active item of kind `credential`, the person active here and in PracAuth, the client matching.

pracSI rule 9 note: the person is named by `on_behalf_of` next to a machine key. This is allowed only for scope `fill`,
which is issued to pracBrowser alone: pracBrowser authenticated the person with their paired device token (itself
re-checked against PracAuth), and this vault re-checks the person against PracAuth again (`_person`). Every fill is
audited (`item.fill`, ids and host only) and rate limited per person.
"""
from __future__ import annotations

import threading
import time
import uuid
from collections import deque

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import audit, crypto
from ..config import get_settings
from ..database import get_db
from ..models import User, VaultItem
from ..permissions import Perms, user_perms
from ..portal_hosts import host_matches, norm_host, portal_key
from ..schemas import ItemOut
from ..service_auth import ServiceCaller, require_service
from .agent import _person, svc_tenant
from .items import err

router = APIRouter(tags=["executor"])

FILL_FIELDS = ("username", "user_id", "password")  # the only secret fields a sign-in fill hands out


class FillIn(BaseModel):
    item_id: uuid.UUID
    on_behalf_of: str = Field(min_length=1, max_length=64)  # PracAuth user id of the person at the desktop
    executor: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9][a-z0-9._\-]*$")  # e.g. pracbrowser-desktop
    portal_host: str = Field(min_length=1, max_length=300)  # host of the tab's sign-in page
    party_id: str | None = Field(default=None, max_length=64)  # the client selected at the desktop
    purpose: str = Field(min_length=2, max_length=40)


class FillOut(BaseModel):
    item_id: uuid.UUID
    portal: str
    public: dict
    secret: dict[str, str]


# ---- light per-person rate limit (in process, like pracBrowser's pairing limiter) ----
_rate_lock = threading.Lock()
_rate: dict[str, deque] = {}


def reset_rate_limit() -> None:
    """Tests start each case with an empty limiter."""
    with _rate_lock:
        _rate.clear()


def _rate_ok(key: str) -> bool:
    limit = get_settings().fill_per_minute
    now = time.monotonic()
    with _rate_lock:
        q = _rate.setdefault(key, deque())
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


def _may_fill(p: Perms) -> bool:
    return p.view if get_settings().fill_permission == "view" else p.use


def _party_ok(item: VaultItem, party_id: str | None) -> bool:
    """Same rule as PracAgent requests: an item linked to a client is used only for that client; firm and personal
    items (no party) may be used whichever client is selected."""
    return not (party_id and item.party_id and party_id != item.party_id)


@router.get("/executor/items", response_model=list[ItemOut])
def executor_items(on_behalf_of: str, party_id: str | None = None, portal: str | None = None, host: str | None = None,
                   caller: ServiceCaller = Depends(require_service("fill")), tenant: str = Depends(svc_tenant),
                   db: Session = Depends(get_db)):
    """Credentials this person may fill for this client on this portal: metadata and masks only, never a value.

    `host` (the tab's host) narrows to items that `POST /executor/fill` would accept for that page; `portal` to a
    portal key. With `party_id`, items of other clients are left out (firm and personal items stay)."""
    person = _person(db, tenant, on_behalf_of)
    q = select(VaultItem).where(VaultItem.tenant_id == person.tenant_id, VaultItem.status == "active",
                                VaultItem.kind == "credential")
    if party_id:
        q = q.where(or_(VaultItem.party_id == party_id, VaultItem.party_id.is_(None)))
    if portal:
        q = q.where(VaultItem.portal == portal_key(portal))
    want = norm_host(host) if host else ""
    if host and not want:
        raise err(422, "invalid_host", "host must be a bare host name, such as www.mca.gov.in")
    res = []
    for it in db.scalars(q.order_by(VaultItem.title)).all():
        p = user_perms(it, person)
        if not _may_fill(p) or (want and not host_matches(want, it.portal, it.public)):
            continue
        o = ItemOut.model_validate(it)
        from ..client_data import safe_public
        o.public = safe_public(it.public)
        o.my_permissions = {"use": True, "fill": True}
        res.append(o)
    return res


def _refuse(db: Session, request: Request, caller: ServiceCaller, person: User, item: VaultItem, body: FillIn,
            host: str, status: int, code: str, message: str):
    """Audit a refused fill (code and ids only), then raise."""
    audit.record(db, actor=person, action="item.fill_refused", entity_type="vault_item", entity_id=str(item.id),
                 label=item.title, party_id=item.party_id, request=request, tenant_id=person.tenant_id,
                 summary=f"Sign-in fill refused on {host or 'unknown host'} ({code}) via {body.executor}",
                 metadata={"code": code, "executor": body.executor, "service": caller.name, "portal_host": host,
                           "party_id": body.party_id, "purpose": body.purpose})
    db.commit()
    raise err(status, code, message)


@router.post("/executor/fill", response_model=FillOut)
def executor_fill(body: FillIn, request: Request, response: Response,
                  caller: ServiceCaller = Depends(require_service("fill")), tenant: str = Depends(svc_tenant),
                  db: Session = Depends(get_db)):
    """Hand the user ID and password of one credential to the executor once, for the person's own sign-in.

    The value is never stored, logged or put in an audit row; the audit row `item.fill` holds ids, executor and host."""
    s = get_settings()
    if not s.allow_human_reveal:
        raise err(403, "human_fill_off", "This vault does not hand secrets to people (ALLOW_HUMAN_REVEAL is off)")
    person = _person(db, tenant, body.on_behalf_of)
    if not _rate_ok(f"{person.tenant_id}:{person.pracauth_user_id}"):
        raise err(429, "rate_limited", "Too many sign-in fills; wait a minute")
    item = db.get(VaultItem, body.item_id)
    if item is None or item.tenant_id != person.tenant_id:
        raise err(404, "not_found", "Item not found")
    p = user_perms(item, person)
    if not p.any:
        raise err(404, "not_found", "Item not found")  # do not confirm that it exists
    host = norm_host(body.portal_host)
    if item.status != "active":
        raise err(409, "archived", "Item is archived")
    if item.kind != "credential":
        raise err(422, "not_a_credential", "Only portal logins (kind credential) can fill a sign-in")
    if not _may_fill(p):
        _refuse(db, request, caller, person, item, body, host, 403, "no_use" if s.fill_permission == "use" else "no_view",
                f"You do not have the {s.fill_permission} permission on this credential")
    if not _party_ok(item, body.party_id):
        _refuse(db, request, caller, person, item, body, host, 422, "party_mismatch",
                "This credential belongs to another client")
    if not host or not host_matches(host, item.portal, item.public):
        _refuse(db, request, caller, person, item, body, host, 422, "credential_portal_mismatch",
                "This credential is not for this site; it was not filled")
    try:
        fields = crypto.decrypt_fields(item.wrapped_key, item.secret_ct)
    except crypto.VaultKeyError as e:
        raise err(503, "vault_keys", str(e))
    secret = {k: v for k, v in fields.items() if k in FILL_FIELDS}
    audit.record(db, actor=person, action="item.fill", entity_type="vault_item", entity_id=str(item.id),
                 label=item.title, party_id=item.party_id, request=request, tenant_id=person.tenant_id,
                 summary=f"Sign-in filled on {host} via {body.executor} ({body.purpose})",
                 metadata={"executor": body.executor, "service": caller.name, "portal_host": host,
                           "portal": item.portal, "party_id": body.party_id, "purpose": body.purpose,
                           "fields": sorted(secret), "version": item.version})
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    from ..client_data import safe_public
    public = safe_public(item.public)
    if item.public.get("username") and "username" not in public:
        secret.setdefault("username", str(item.public["username"]))
    return FillOut(item_id=item.id, portal=item.portal, public=public, secret=secret)

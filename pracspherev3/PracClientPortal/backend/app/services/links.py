"""Invites and party links (spec 02 ACC, LNK).

An invite ties an e-mail to one PracHub party with a portal role. The portal asks PracAuth to create the person in
the client tenant (PracAuth e-mails the set-password link) or finds the existing person (ACC-03: one identity, more
links). The link starts `invited` and becomes `active` at the person's next sign-in.
"""
from __future__ import annotations

import re

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, hub_client
from ..auth import get_client
from ..config import get_settings
from ..database import utcnow
from ..models import ClientUser, Invite, PartyLink, User
from ..models.portal import ROLES
from ..vendor.pracauth_client import PracAuthUnavailable
from . import feeds
from .party_scope import ROLE_RANK, deny

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _pracauth_client_user(email: str, name: str) -> tuple[str, str]:
    """(pracauth user id, display name) of the person in the client tenant, creating them with an invitation."""
    s = get_settings()
    if not s.client_tenant_id:
        raise deny(503, "client_tenant_missing", "CLIENT_TENANT_ID is not configured")
    c = get_client()
    try:
        code, out = c.create_user(s.client_tenant_id, email, display_name=name, roles=[], invite=True)
        if code == 409:
            found = c.find_user(s.client_tenant_id, email) or {}
            return str(found.get("id") or ""), str(found.get("display_name") or name)
        if code == 201:
            u = out.get("user") or out
            return str(u.get("id") or ""), name
        raise deny(502, "pracauth_error", f"PracSphere sign-in refused the invitation (HTTP {code})")
    except PracAuthUnavailable:
        raise deny(503, "pracauth_unavailable", "PracSphere sign-in is unreachable; try again")


def create_invite(db: Session, *, firm: str, party_id: str, email: str, role: str, by_kind: str, by_name: str,
                  actor: User | ClientUser, request: Request | None, needs_approval: bool = False, name: str = "",
                  hub_token: str | None = None) -> Invite:
    email = (email or "").strip().lower()
    if not EMAIL.match(email):
        raise deny(422, "invalid_email", "Enter a valid e-mail address")
    if role not in ROLES:
        raise deny(422, "invalid_role", "Role must be owner, member or viewer")
    party = hub_client.lookup_party(party_id, token=hub_token, tenant=firm)
    if not hub_client.is_client(party):
        raise deny(422, "party_not_client", "This party is not marked as a client in PracHub")
    pid = str(party["id"])
    pending = db.scalar(select(Invite).where(Invite.firm_tenant_id == firm, Invite.party_id == pid, Invite.email == email,
                                             Invite.status.in_(["pending", "awaiting_approval"])))
    if pending is not None:
        raise deny(409, "invite_exists", "An invitation for this person and client is already open")
    inv = Invite(firm_tenant_id=firm, party_id=pid, email=email, role=role, requested_by_kind=by_kind, requested_by=by_name,
                 status="awaiting_approval" if needs_approval else "pending")
    db.add(inv)
    db.flush()
    audit.record(db, actor=actor, action="link.invite", entity_type="invite", entity_id=str(inv.id), label=email, party_id=pid,
                 summary=f"{role} for {party.get('display_name')}" + (" (awaiting approval)" if needs_approval else ""), request=request)
    if not needs_approval:
        materialize(db, inv, party, actor, request, name=name)
    db.commit()
    return inv


def materialize(db: Session, inv: Invite, party: dict, actor: User | ClientUser, request: Request | None, name: str = "") -> PartyLink:
    """Create or find the PracAuth client user and the link (status invited)."""
    pa_id, display = _pracauth_client_user(inv.email, name or inv.email.split("@")[0])
    if not pa_id:
        raise deny(502, "pracauth_error", "PracSphere sign-in did not return the person")
    cu = db.scalar(select(ClientUser).where(ClientUser.pracauth_user_id == pa_id))
    if cu is None:
        cu = ClientUser(pracauth_user_id=pa_id, email=inv.email, display_name=display or name or inv.email)
        db.add(cu)
        db.flush()
    link = db.scalar(select(PartyLink).where(PartyLink.firm_tenant_id == inv.firm_tenant_id, PartyLink.client_user_id == cu.id,
                                             PartyLink.party_id == inv.party_id))
    snap = hub_client.portal_snapshot(party)
    by = actor.display_name or actor.email
    if link is None:
        link = PartyLink(firm_tenant_id=inv.firm_tenant_id, client_user_id=cu.id, party_id=inv.party_id, party_snapshot=snap,
                         role=inv.role, status="invited", invited_by=by, invited_at=utcnow())
        db.add(link)
    elif link.status in ("active", "invited"):
        raise deny(409, "invite_exists", "This person already has access to this client")
    else:  # suspended or revoked earlier: invite again
        link.status, link.role, link.party_snapshot, link.invited_by, link.invited_at = "invited", inv.role, snap, by, utcnow()
        link.revoked_at, link.revoke_reason = None, ""
    db.flush()
    inv.pracauth_user_id, inv.link_id, inv.status = pa_id, link.id, "pending"
    return link


def approve(db: Session, inv: Invite, staff: User, request: Request | None) -> Invite:
    if inv.status != "awaiting_approval":
        raise deny(409, "not_awaiting_approval", "This invitation is not waiting for approval")
    party = hub_client.lookup_party(inv.party_id, tenant=inv.firm_tenant_id)
    if not hub_client.is_client(party):
        raise deny(422, "party_not_client", "This party is no longer a client")
    inv.approved_by = staff.display_name or staff.email
    materialize(db, inv, party, staff, request)
    audit.record(db, actor=staff, action="link.approve", entity_type="invite", entity_id=str(inv.id), label=inv.email,
                 party_id=inv.party_id, request=request)
    db.commit()
    return inv


def set_link(db: Session, link: PartyLink, staff: User, request: Request | None, *, role: str | None = None,
             status: str | None = None, reason: str = "") -> PartyLink:
    """ACC-05: suspend / revoke / reactivate, or change the role. Takes effect on the client's next request."""
    if role is not None:
        if role not in ROLES:
            raise deny(422, "invalid_role", "Role must be owner, member or viewer")
        link.role = role
    if status is not None:
        if status not in ("active", "suspended", "revoked"):
            raise deny(422, "invalid_status", "Status must be active, suspended or revoked")
        if status == "active" and link.status == "revoked":
            raise deny(409, "link_revoked", "Revoked access cannot be reactivated; invite the person again")
        if status == "active" and not hub_client.is_client(hub_client.lookup_party(link.party_id, tenant=link.firm_tenant_id)):
            raise deny(422, "party_not_client", "This party is no longer a client")
        link.status = status
        if status == "revoked":
            link.revoked_at, link.revoke_reason = utcnow(), reason[:300]
        if status in ("suspended", "revoked"):
            feeds.purge(db, link.firm_tenant_id, link.party_id)
            for inv in db.scalars(select(Invite).where(Invite.link_id == link.id, Invite.status == "pending")).all():
                inv.status = "cancelled"
    audit.record(db, actor=staff, action=f"link.{status}" if status else "link.role", entity_type="link", entity_id=str(link.id),
                 label=link.client_user.email, party_id=link.party_id, summary=reason or (f"role {role}" if role else ""), request=request)
    db.commit()
    _maybe_end_sessions(db, link)
    return link


def _maybe_end_sessions(db: Session, link: PartyLink) -> None:
    """SEC 9: when the person has no usable link left, ask PracAuth to end their sessions."""
    left = db.scalar(select(PartyLink).where(PartyLink.client_user_id == link.client_user_id, PartyLink.status.in_(["active", "invited"])))
    if left is None:
        try:
            get_client()._admin("POST", f"/v1/admin/users/{link.client_user.pracauth_user_id}/revoke-sessions")
        except Exception:  # noqa: BLE001  (next request is refused anyway: 403 no_active_party)
            pass


# ---------------- PracHub party events ----------------
def repoint(db: Session, firm: str, merged_id: str, survivor_id: str, snapshot: dict | None) -> int:
    """LNK-04: links to the merged party move to the survivor; duplicates collapse to the highest role."""
    n = 0
    for lk in db.scalars(select(PartyLink).where(PartyLink.party_id == merged_id)).all():
        other = db.scalar(select(PartyLink).where(PartyLink.firm_tenant_id == lk.firm_tenant_id, PartyLink.client_user_id == lk.client_user_id,
                                                  PartyLink.party_id == survivor_id))
        if other is not None:
            if ROLE_RANK[lk.role] > ROLE_RANK[other.role]:
                other.role = lk.role
            if other.status in ("suspended", "revoked") and lk.status in ("active", "invited"):
                other.status = lk.status
            lk.status, lk.revoked_at, lk.revoke_reason = "revoked", utcnow(), f"merged into {survivor_id}"
        else:
            lk.party_id = survivor_id
            if snapshot:
                lk.party_snapshot = snapshot
        n += 1
    for inv in db.scalars(select(Invite).where(Invite.party_id == merged_id)).all():
        inv.party_id = survivor_id
    feeds.purge(db, firm, merged_id)
    feeds.purge(db, firm, survivor_id)
    from ..models import ServiceRequest
    for sr in db.scalars(select(ServiceRequest).where(ServiceRequest.party_id == merged_id)).all():
        sr.party_id = survivor_id
    return n


def suspend_party(db: Session, firm: str, party_id: str, reason: str) -> int:
    """LNK-05: the party is no longer a client -> its links are suspended and its cache purged."""
    n = 0
    for lk in db.scalars(select(PartyLink).where(PartyLink.party_id == party_id, PartyLink.status.in_(["active", "invited"]))).all():
        lk.status, lk.revoke_reason, n = "suspended", reason[:300], n + 1
    feeds.purge(db, firm, party_id)
    return n


def refresh_snapshot(db: Session, party_id: str, party: dict) -> int:
    snap = hub_client.portal_snapshot(party)
    n = 0
    for lk in db.scalars(select(PartyLink).where(PartyLink.party_id == party_id)).all():
        lk.party_snapshot, n = snap, n + 1
    return n

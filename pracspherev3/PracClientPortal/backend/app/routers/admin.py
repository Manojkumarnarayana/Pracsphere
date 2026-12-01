"""Staff admin (spec 04 "Admin"). Staff tokens of the firm tenant with an `app:pracclientportal:<level>` grant only;
client tokens get 403 wrong_tenant (auth.user_for_principal)."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, time, timezone

import nh3
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit, hub_client
from ..auth import admin, get_client, manager, member
from ..config import get_settings
from ..database import get_db, utcnow
from ..models import (Announcement, AuditLog, Branding, ClientUser, Invite, PartyLink, PartyModuleOverride, PortalSettings,
                      PreviewSession, ServiceCatalogueItem, ServiceRequest, ServiceRequestMessage, TermsVersion, User)
from ..models.portal import DEFAULT_MODULES, MODULES, SR_STATUSES
from ..services import feeds, firms, links, mfa, notify, support_sync, svg, views
from ..services.party_scope import Ctx, active_links, deny, enabled_modules, settings_for
from ..vendor.pracauth_client import PracAuthUnavailable

router = APIRouter(prefix="/admin")
ALLOWED_TAGS = {"p", "br", "strong", "b", "em", "i", "u", "ul", "ol", "li", "a", "h3", "h4", "blockquote"}


def firm(user: User) -> str:
    """The staff member's own firm (their PracAuth tenant, accepted only if this deployment serves it - D-26)."""
    return user.tenant_id


def staff_name(u: User) -> str:
    return u.display_name or u.email


def _uuid(v) -> uuid.UUID:  # noqa: ANN001
    try:
        return uuid.UUID(str(v))
    except ValueError:
        raise deny(404, "not_found", "Not found")


# ---------------- overview ----------------
@router.get("/overview")
def overview(user: User = Depends(member), db: Session = Depends(get_db)):
    f = firm(user)
    count = lambda q: db.scalar(select(func.count()).select_from(q.subquery())) or 0  # noqa: E731
    return {"active_links": count(select(PartyLink).where(PartyLink.firm_tenant_id == f, PartyLink.status == "active")),
            "invited_links": count(select(PartyLink).where(PartyLink.firm_tenant_id == f, PartyLink.status == "invited")),
            "awaiting_approval": count(select(Invite).where(Invite.firm_tenant_id == f, Invite.status == "awaiting_approval")),
            "open_service_requests": count(select(ServiceRequest).where(ServiceRequest.firm_tenant_id == f,
                                                                        ServiceRequest.status.in_(["submitted", "in_progress", "waiting_on_client"]))),
            "sources": {s: {"connected": s in feeds.sources(), "circuit": feeds.breaker(s).state} for s in feeds.SOURCES},
            "level": user.level}


@router.get("/parties/search")
def party_search(q: str = Query(min_length=2), request: Request = None, user: User = Depends(member)):  # noqa: B008
    """Party picker for invites: PracHub search with the staff member's own token; marks which are clients."""
    try:
        items = hub_client.search_parties(q, limit=20, token=request.state.access_token)
    except hub_client.HubUnavailable:
        raise deny(503, "hub_unavailable", "PracHub (party master) is unreachable")
    out = []
    for p in items:
        roles = p.get("roles")
        out.append({"party_id": str(p.get("id") or p.get("party_id")), **hub_client.portal_snapshot(p),
                    "is_client": hub_client.is_client(p) if roles is not None else None})
    return {"items": out}


# ---------------- access ----------------
def link_out(lk: PartyLink) -> dict:
    cu = lk.client_user
    return {"id": str(lk.id), "party_id": lk.party_id, "party": lk.party_snapshot, "role": lk.role, "status": lk.status,
            "client_user": {"id": str(cu.id), "email": cu.email, "display_name": cu.display_name,
                            "last_login_at": views.iso(cu.last_login_at), "terms_version": cu.terms_version_accepted,
                            "mfa_enabled": cu.mfa_enabled},
            "invited_by": lk.invited_by, "invited_at": views.iso(lk.invited_at), "activated_at": views.iso(lk.activated_at),
            "revoked_at": views.iso(lk.revoked_at), "revoke_reason": lk.revoke_reason}


@router.get("/access")
def access(user: User = Depends(manager), db: Session = Depends(get_db), party_id: str | None = None, email: str | None = None,
           status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    q = select(PartyLink).join(ClientUser).where(PartyLink.firm_tenant_id == firm(user))
    if party_id:
        q = q.where(PartyLink.party_id == party_id)
    if email:
        q = q.where(ClientUser.email.like(f"%{email.strip().lower()}%"))
    if status:
        q = q.where(PartyLink.status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(PartyLink.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    mfa.refresh_known(db, list({lk.client_user.id: lk.client_user for lk in rows}.values()))  # ADM-02 "MFA on", live from PracAuth
    db.commit()
    return {"items": [link_out(lk) for lk in rows], "total": total}


def invite_out(i: Invite) -> dict:
    return {"id": str(i.id), "party_id": i.party_id, "email": i.email, "role": i.role, "status": i.status,
            "requested_by_kind": i.requested_by_kind, "requested_by": i.requested_by, "approved_by": i.approved_by,
            "created_at": views.iso(i.created_at)}


@router.get("/invites")
def invites(user: User = Depends(manager), db: Session = Depends(get_db), status: str | None = None):
    q = select(Invite).where(Invite.firm_tenant_id == firm(user))
    q = q.where(Invite.status == status) if status else q.where(Invite.status.in_(["pending", "awaiting_approval"]))
    return {"items": [invite_out(i) for i in db.scalars(q.order_by(Invite.created_at.desc()).limit(500)).all()]}


class InviteIn(BaseModel):
    party_id: str
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(default="", max_length=200)
    role: str = Field(pattern="^(owner|member|viewer)$")


@router.post("/invites", status_code=201)
def invite(body: InviteIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    inv = links.create_invite(db, firm=firm(user), party_id=body.party_id, email=body.email, role=body.role, by_kind="staff",
                              by_name=staff_name(user), actor=user, request=request, name=body.name, hub_token=request.state.access_token)
    return invite_out(inv)


@router.post("/invites/bulk")
async def bulk_invite(request: Request, file: UploadFile = File(...), user: User = Depends(admin), db: Session = Depends(get_db)):
    """ADM-08: CSV columns party (PAN, CIN, GSTIN, LLPIN, client code or party id), email, role[, name]."""
    raw = (await file.read(2 * 1024 * 1024 + 1))
    if len(raw) > 2 * 1024 * 1024:
        raise deny(413, "file_too_large", "The CSV can be at most 2 MB")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise deny(422, "invalid_csv", "Save the file as UTF-8 CSV")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or not {"party", "email", "role"} <= {k.strip().lower() for k in rows[0]}:
        raise deny(422, "invalid_csv", "Columns needed: party, email, role (and optional name)")
    out = []
    for n, row in enumerate(rows[:500], start=2):
        r = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        ident = r.get("party", "")
        try:
            pid = _resolve_party(ident, request.state.access_token)
            inv = links.create_invite(db, firm=firm(user), party_id=pid, email=r.get("email", ""), role=r.get("role", "").lower(),
                                      by_kind="staff", by_name=staff_name(user), actor=user, request=request, name=r.get("name", ""),
                                      hub_token=request.state.access_token)
            out.append({"row": n, "party": ident, "email": r.get("email"), "status": "invited", "invite_id": str(inv.id)})
        except Exception as e:  # noqa: BLE001  (report per row, keep going)
            db.rollback()
            d = getattr(e, "detail", None) or {"code": "error", "message": str(e)}
            out.append({"row": n, "party": ident, "email": r.get("email"), "status": "rejected",
                        "reason": d.get("message") if isinstance(d, dict) else str(d)})
    return {"results": out, "invited": sum(1 for x in out if x["status"] == "invited"),
            "rejected": sum(1 for x in out if x["status"] == "rejected")}


def _resolve_party(ident: str, token: str | None) -> str:
    if not ident:
        raise deny(422, "unknown_party", "Party is empty")
    try:
        uuid.UUID(ident)
        return ident
    except ValueError:
        pass
    try:
        items = hub_client.search_parties(ident, limit=10, token=token)
    except hub_client.HubUnavailable:
        raise deny(503, "hub_unavailable", "PracHub is unreachable")
    want = ident.strip().upper()
    exact = []
    for p in items:
        full = hub_client.get_party(str(p.get("id")), token=token) or {}
        vals = {str(i.get("value", "")).upper() for i in full.get("identifiers") or []}
        code = str((full.get("client_profile") or {}).get("client_code") or "").upper()
        if want in vals or want == code:
            exact.append(str(full.get("id")))
    if len(exact) != 1:
        raise deny(422, "unknown_party", "No single PracHub party has this identifier" if not exact else "More than one party matches")
    return exact[0]


@router.post("/invites/{inv_id}/approve")
def approve_invite(inv_id: str, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    inv = db.get(Invite, _uuid(inv_id))
    if inv is None or inv.firm_tenant_id != firm(user):
        raise deny(404, "not_found", "Not found")
    return invite_out(links.approve(db, inv, user, request))


@router.post("/invites/{inv_id}/cancel")
def cancel_invite(inv_id: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    inv = db.get(Invite, _uuid(inv_id))
    if inv is None or inv.firm_tenant_id != firm(user):
        raise deny(404, "not_found", "Not found")
    if inv.status not in ("pending", "awaiting_approval"):
        raise deny(409, "invite_closed", "This invitation is already closed")
    inv.status = "cancelled"
    if inv.link_id:
        lk = db.get(PartyLink, inv.link_id)
        if lk is not None and lk.status == "invited":
            lk.status, lk.revoked_at, lk.revoke_reason = "revoked", utcnow(), "invitation cancelled"
    audit.record(db, actor=user, action="link.invite_cancel", entity_type="invite", entity_id=str(inv.id), label=inv.email,
                 party_id=inv.party_id, request=request)
    db.commit()
    return invite_out(inv)


class LinkPatch(BaseModel):
    role: str | None = Field(default=None, pattern="^(owner|member|viewer)$")
    status: str | None = Field(default=None, pattern="^(active|suspended|revoked)$")
    reason: str = Field(default="", max_length=300)


@router.patch("/links/{link_id}")
def patch_link(link_id: str, body: LinkPatch, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    lk = db.get(PartyLink, _uuid(link_id))
    if lk is None or lk.firm_tenant_id != firm(user):
        raise deny(404, "not_found", "Not found")
    return link_out(links.set_link(db, lk, user, request, role=body.role, status=body.status, reason=body.reason))


def _client_user(db: Session, cid: str, fid: str) -> ClientUser:
    cu = db.get(ClientUser, _uuid(cid))
    if cu is None or db.scalar(select(PartyLink.id).where(PartyLink.client_user_id == cu.id, PartyLink.firm_tenant_id == fid)) is None:
        raise deny(404, "not_found", "Not found")
    return cu


@router.post("/client-users/{cid}/password-reset", status_code=202)
def password_reset(cid: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """ACC-06: PracAuth e-mails the reset link; the portal never sees or sets passwords."""
    cu = _client_user(db, cid, firm(user))
    try:
        get_client().forgot_password(cu.email, tenant=get_settings().client_tenant)
    except PracAuthUnavailable:
        raise deny(503, "pracauth_unavailable", "PracSphere sign-in is unreachable")
    audit.record(db, actor=user, action="client.password_reset", entity_type="client_user", entity_id=str(cu.id), label=cu.email,
                 request=request)
    db.commit()
    return {"status": "sent"}


@router.post("/client-users/{cid}/unlock")
def unlock(cid: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    cu = _client_user(db, cid, firm(user))
    try:
        r = get_client()._admin("POST", f"/v1/admin/users/{cu.pracauth_user_id}/unlock")
    except PracAuthUnavailable:
        raise deny(503, "pracauth_unavailable", "PracSphere sign-in is unreachable")
    if r.status_code not in (200, 204):
        raise deny(502, "pracauth_error", f"PracSphere sign-in refused (HTTP {r.status_code})")
    audit.record(db, actor=user, action="client.unlock", entity_type="client_user", entity_id=str(cu.id), label=cu.email, request=request)
    db.commit()
    return {"status": "unlocked"}


# ---------------- settings, modules, branding, terms ----------------
def settings_out(s: PortalSettings) -> dict:
    return {"modules": {m: bool((s.modules or {}).get(m, DEFAULT_MODULES[m])) for m in MODULES}, "owners_can_invite": s.owners_can_invite,
            "invite_needs_approval": s.invite_needs_approval, "members_can_pay": s.members_can_pay,
            "client_free_upload": s.client_free_upload, "minimal_email": s.minimal_email,
            "mfa_required_for_owners": s.mfa_required_for_owners, "show_preview_to_client": s.show_preview_to_client,
            "upload_max_mb": s.upload_max_mb, "updated_by": s.updated_by, "updated_at": views.iso(s.updated_at),
            "upload_max_mb_ceiling": get_settings().upload_max_mb}


class SettingsIn(BaseModel):
    modules: dict[str, bool] | None = None
    owners_can_invite: bool | None = None
    invite_needs_approval: bool | None = None
    members_can_pay: bool | None = None
    client_free_upload: bool | None = None
    minimal_email: bool | None = None
    mfa_required_for_owners: bool | None = None
    show_preview_to_client: bool | None = None
    upload_max_mb: int | None = Field(default=None, ge=1, le=100)


@router.get("/settings")
def get_portal_settings(user: User = Depends(manager), db: Session = Depends(get_db)):
    s = settings_for(db, firm(user))
    db.commit()
    return settings_out(s)


@router.put("/settings")
def put_portal_settings(body: SettingsIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = settings_for(db, firm(user))
    data = body.model_dump(exclude_none=True)
    if "modules" in data:
        unknown = set(data["modules"]) - set(MODULES)
        if unknown:
            raise deny(422, "invalid_module", f"Unknown module {', '.join(sorted(unknown))}")
        s.modules = {**(s.modules or {}), **data.pop("modules")}
    if data.get("upload_max_mb", 0) > get_settings().upload_max_mb:  # firm-configurable down, not up (SEC-UPL-01)
        raise deny(422, "invalid_input", f"Uploads cannot exceed {get_settings().upload_max_mb} MB")
    for k, v in data.items():
        setattr(s, k, v)
    s.updated_by = staff_name(user)
    audit.record(db, actor=user, action="settings.update", entity_type="settings", entity_id=firm(user), summary=", ".join(sorted(body.model_dump(
        exclude_none=True))), request=request)
    db.commit()
    return settings_out(s)


@router.get("/parties/{party_id}/modules")
def get_overrides(party_id: str, user: User = Depends(manager), db: Session = Depends(get_db)):
    rows = db.scalars(select(PartyModuleOverride).where(PartyModuleOverride.firm_tenant_id == firm(user),
                                                        PartyModuleOverride.party_id == party_id)).all()
    return {"overrides": {r.module: r.enabled for r in rows}, "effective": enabled_modules(db, firm(user), party_id)}


class OverridesIn(BaseModel):
    overrides: dict[str, bool | None]  # None removes the override


@router.put("/parties/{party_id}/modules")
def put_overrides(party_id: str, body: OverridesIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    for m, v in body.overrides.items():
        if m not in MODULES:
            raise deny(422, "invalid_module", f"Unknown module {m}")
        row = db.scalar(select(PartyModuleOverride).where(PartyModuleOverride.firm_tenant_id == firm(user), PartyModuleOverride.party_id == party_id,
                                                          PartyModuleOverride.module == m))
        if v is None:
            if row is not None:
                db.delete(row)
        elif row is None:
            db.add(PartyModuleOverride(firm_tenant_id=firm(user), party_id=party_id, module=m, enabled=v))
        else:
            row.enabled = v
    feeds.purge(db, firm(user), party_id)
    audit.record(db, actor=user, action="settings.party_modules", entity_type="party", entity_id=party_id, party_id=party_id,
                 summary=", ".join(f"{k}={v}" for k, v in body.overrides.items()), request=request)
    db.commit()
    return get_overrides(party_id, user, db)


def _logo_url(b: Branding) -> str:
    f = firms.by_tenant(b.firm_tenant_id)  # the slug picks the firm on a deployment serving several (D-26)
    return "/api/public/branding/logo" + (f"?firm={f.slug}" if f else "")


def branding_out(b: Branding | None) -> dict:
    s = get_settings()
    return {"display_name": (b.display_name if b else "") or s.app_name, "primary_color": b.primary_color if b else "#1f4e79",
            "support_email": b.support_email if b else "", "support_phone": b.support_phone if b else "",
            "footer_text": b.footer_text if b else "", "has_logo": bool(b and b.logo), "logo_url": _logo_url(b) if b and b.logo else None}


class BrandingIn(BaseModel):
    display_name: str = Field(default="", max_length=200)
    primary_color: str = Field(default="#1f4e79", pattern="^#[0-9a-fA-F]{6}$")
    support_email: str = Field(default="", max_length=254)
    support_phone: str = Field(default="", max_length=30)
    footer_text: str = Field(default="", max_length=500)


@router.get("/branding")
def get_branding(user: User = Depends(manager), db: Session = Depends(get_db)):
    return branding_out(db.get(Branding, firm(user)))


@router.put("/branding")
def put_branding(body: BrandingIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    b = db.get(Branding, firm(user)) or Branding(firm_tenant_id=firm(user))
    db.add(b)
    for k, v in body.model_dump().items():
        setattr(b, k, v.strip() if isinstance(v, str) else v)
    b.updated_by = staff_name(user)
    audit.record(db, actor=user, action="branding.update", entity_type="branding", entity_id=firm(user), request=request)
    db.commit()
    return branding_out(b)


LOGO_MAGIC = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff", "image/webp": b"RIFF"}


@router.post("/branding/logo")
async def put_logo(request: Request, file: UploadFile = File(...), user: User = Depends(admin), db: Session = Depends(get_db)):
    """ADM-05: PNG, JPEG, WebP or SVG up to 512 KB. An SVG is rebuilt from an allowlist (services/svg.py) before it is kept."""
    data = await file.read(512 * 1024 + 1)
    if len(data) > 512 * 1024:
        raise deny(413, "file_too_large", "The logo can be at most 512 KB")
    ctype = next((t for t, m in LOGO_MAGIC.items() if data.startswith(m) and (t != "image/webp" or data[8:12] == b"WEBP")), None)
    if ctype is None and svg.looks_like_svg(data):
        try:
            data, ctype = svg.sanitise(data), "image/svg+xml"
        except svg.SvgRejected as e:
            raise deny(415, "svg_rejected", f"This SVG cannot be used: {e}")
    if ctype is None:
        raise deny(415, "file_type_blocked", "Use a PNG, JPEG, WebP or SVG image")
    b = db.get(Branding, firm(user)) or Branding(firm_tenant_id=firm(user))
    db.add(b)
    b.logo, b.logo_type, b.updated_by = data, ctype, staff_name(user)
    audit.record(db, actor=user, action="branding.update", entity_type="branding", entity_id=firm(user), summary="logo", request=request)
    db.commit()
    return branding_out(b)


@router.delete("/branding/logo")
def delete_logo(request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    b = db.get(Branding, firm(user))
    if b is not None:
        b.logo, b.logo_type = None, ""
        audit.record(db, actor=user, action="branding.update", entity_type="branding", entity_id=firm(user), summary="logo removed", request=request)
        db.commit()
    return branding_out(b)


@router.get("/terms")
def terms(user: User = Depends(manager), db: Session = Depends(get_db)):
    rows = db.scalars(select(TermsVersion).where(TermsVersion.firm_tenant_id == firm(user)).order_by(TermsVersion.version.desc())).all()
    return {"items": [{"version": t.version, "body": t.body, "published_at": views.iso(t.published_at), "published_by": t.published_by}
                      for t in rows]}


class TermsIn(BaseModel):
    body: str = Field(min_length=20, max_length=50000)


@router.post("/terms", status_code=201)
def publish_terms(body: TermsIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """ACC-07: a new version makes every client accept again at their next visit."""
    last = db.scalar(select(func.max(TermsVersion.version)).where(TermsVersion.firm_tenant_id == firm(user))) or 0
    t = TermsVersion(firm_tenant_id=firm(user), version=last + 1, body=body.body.strip(), published_by=staff_name(user))
    db.add(t)
    audit.record(db, actor=user, action="terms.publish", entity_type="terms", entity_id=str(t.version), label=f"v{t.version}", request=request)
    db.commit()
    return {"version": t.version}


# ---------------- announcements ----------------
class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body_html: str = Field(default="", max_length=20000)
    audience: dict = Field(default_factory=lambda: {"all": True})
    priority: str = Field(default="normal", pattern="^(normal|high)$")
    publish_from: datetime | None = None
    publish_until: datetime | None = None


def ann_out(a: Announcement) -> dict:
    return {"id": str(a.id), "title": a.title, "body_html": a.body_html, "audience": a.audience, "priority": a.priority,
            "publish_from": views.iso(a.publish_from), "publish_until": views.iso(a.publish_until), "created_by": a.created_by,
            "created_at": views.iso(a.created_at), "updated_at": views.iso(a.updated_at), "notified_at": views.iso(a.notified_at),
            "email_sent_at": views.iso(a.email_sent_at)}


def _clean_audience(aud: dict) -> dict:
    if aud.get("all"):
        return {"all": True}
    return {"party_ids": [str(x) for x in aud.get("party_ids") or []][:500],
            "party_types": [str(x) for x in aud.get("party_types") or []][:20]}


@router.get("/announcements")
def list_announcements(user: User = Depends(manager), db: Session = Depends(get_db)):
    rows = db.scalars(select(Announcement).where(Announcement.firm_tenant_id == firm(user), Announcement.deleted_at.is_(None))
                      .order_by(Announcement.created_at.desc())).all()
    return {"items": [ann_out(a) for a in rows]}


@router.post("/announcements", status_code=201)
def create_announcement(body: AnnouncementIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    a = Announcement(firm_tenant_id=firm(user), title=body.title.strip(), body_html=nh3.clean(body.body_html, tags=ALLOWED_TAGS),
                     audience=_clean_audience(body.audience), priority=body.priority, publish_from=body.publish_from,
                     publish_until=body.publish_until, created_by=staff_name(user))
    db.add(a)
    db.flush()
    notify.announce(db, a)
    audit.record(db, actor=user, action="announcement.create", entity_type="announcement", entity_id=str(a.id), label=a.title, request=request)
    db.commit()
    return ann_out(a)


@router.put("/announcements/{ann_id}")
def update_announcement(ann_id: str, body: AnnouncementIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    a = db.get(Announcement, _uuid(ann_id))
    if a is None or a.firm_tenant_id != firm(user) or a.deleted_at:
        raise deny(404, "not_found", "Not found")
    a.title, a.body_html, a.audience = body.title.strip(), nh3.clean(body.body_html, tags=ALLOWED_TAGS), _clean_audience(body.audience)
    a.priority, a.publish_from, a.publish_until = body.priority, body.publish_from, body.publish_until
    notify.announce(db, a)  # no-op once notified or while not yet published
    audit.record(db, actor=user, action="announcement.update", entity_type="announcement", entity_id=str(a.id), label=a.title, request=request)
    db.commit()
    return ann_out(a)


@router.delete("/announcements/{ann_id}", status_code=204)
def delete_announcement(ann_id: str, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    a = db.get(Announcement, _uuid(ann_id))
    if a is None or a.firm_tenant_id != firm(user) or a.deleted_at:
        raise deny(404, "not_found", "Not found")
    a.deleted_at = utcnow()
    audit.record(db, actor=user, action="announcement.delete", entity_type="announcement", entity_id=str(a.id), label=a.title, request=request)
    db.commit()
    return Response(status_code=204)


# ---------------- service catalogue and requests ----------------
class CatalogueIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=1000)
    route_to: str = Field(default="queue", pattern="^(queue|pracsupport)$")
    pracsupport_category: str = Field(default="", max_length=80)
    attachments_required: bool = False
    is_correction: bool = False
    active: bool = True
    sort_order: int = 0


def cat_out(c: ServiceCatalogueItem) -> dict:
    return {"id": str(c.id), "name": c.name, "description": c.description, "route_to": c.route_to,
            "pracsupport_category": c.pracsupport_category, "attachments_required": c.attachments_required,
            "is_correction": c.is_correction, "active": c.active, "sort_order": c.sort_order}


@router.get("/service-catalogue")
def list_catalogue(user: User = Depends(member), db: Session = Depends(get_db)):
    rows = db.scalars(select(ServiceCatalogueItem).where(ServiceCatalogueItem.firm_tenant_id == firm(user))
                      .order_by(ServiceCatalogueItem.sort_order, ServiceCatalogueItem.name)).all()
    return {"items": [cat_out(c) for c in rows]}


@router.post("/service-catalogue", status_code=201)
def create_catalogue(body: CatalogueIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = ServiceCatalogueItem(firm_tenant_id=firm(user), **body.model_dump())
    db.add(c)
    db.flush()
    audit.record(db, actor=user, action="catalogue.create", entity_type="service_catalogue", entity_id=str(c.id), label=c.name, request=request)
    db.commit()
    return cat_out(c)


@router.put("/service-catalogue/{cid}")
def update_catalogue(cid: str, body: CatalogueIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    c = db.get(ServiceCatalogueItem, _uuid(cid))
    if c is None or c.firm_tenant_id != firm(user):
        raise deny(404, "not_found", "Not found")
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    audit.record(db, actor=user, action="catalogue.update", entity_type="service_catalogue", entity_id=str(c.id), label=c.name, request=request)
    db.commit()
    return cat_out(c)


@router.get("/service-requests")
def staff_srs(user: User = Depends(member), db: Session = Depends(get_db), status: str | None = None, party_id: str | None = None,
              q: str | None = None, page: int = Query(1, ge=1)):
    stmt = select(ServiceRequest).where(ServiceRequest.firm_tenant_id == firm(user))
    if status:
        stmt = stmt.where(ServiceRequest.status == status)
    else:
        stmt = stmt.where(ServiceRequest.status.in_(["submitted", "in_progress", "waiting_on_client"]))
    if party_id:
        stmt = stmt.where(ServiceRequest.party_id == party_id)
    if q:
        stmt = stmt.where(or_(ServiceRequest.number.ilike(f"%{q}%"), ServiceRequest.party_name.ilike(f"%{q}%"),
                              ServiceRequest.description.ilike(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(ServiceRequest.updated_at.desc()).offset((page - 1) * 50).limit(50)).all()
    return {"items": [views.sr_out(r) for r in rows], "total": total}


def _sr(db: Session, sr_id: str, fid: str) -> ServiceRequest:
    r = db.get(ServiceRequest, _uuid(sr_id))
    if r is None or r.firm_tenant_id != fid:
        raise deny(404, "not_found", "Not found")
    return r


@router.get("/service-requests/{sr_id}")
def staff_sr(sr_id: str, user: User = Depends(member), db: Session = Depends(get_db)):
    return views.sr_out(_sr(db, sr_id, firm(user)), messages=True)


class SRPatch(BaseModel):
    status: str | None = None
    assigned_to: str | None = Field(default=None, max_length=200)
    message: str | None = Field(default=None, max_length=10000)


@router.patch("/service-requests/{sr_id}")
def update_sr(sr_id: str, body: SRPatch, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    """SRQ-04: staff update status, assignment and reply; the client is notified in the inbox."""
    r = _sr(db, sr_id, firm(user))
    changes = []
    if body.status:
        if body.status not in SR_STATUSES:
            raise deny(422, "invalid_status", f"Status must be one of {', '.join(SR_STATUSES)}")
        if body.status != r.status:
            r.status = body.status
            r.completed_at = utcnow() if body.status in ("completed", "rejected") else None
            changes.append(f"status {body.status}")
    if body.assigned_to is not None:
        r.assigned_to = body.assigned_to.strip()
        changes.append("assigned")
    if body.message and body.message.strip():
        r.messages.append(ServiceRequestMessage(author_kind="staff", author_name=staff_name(user), body=body.message.strip()))
        changes.append("reply")
    if not changes:
        return views.sr_out(r, messages=True)
    r.updated_at = utcnow()
    if "reply" in changes or any(c.startswith("status") for c in changes):
        notify.add(db, firm(user), r.client_user_id, party_id=r.party_id, category="service_request", kind="service_request.updated",
                   params={"label": r.number}, link_path=f"/requests/{r.id}")
    audit.record(db, actor=user, action="service_request.update", entity_type="service_request", entity_id=str(r.id), label=r.number,
                 party_id=r.party_id, summary=", ".join(changes), request=request)
    db.commit()
    support_sync.push(db, r, staff=user)  # D-28: reply and status reach the PracSupport ticket (retried by the worker if down)
    db.commit()
    return views.sr_out(r, messages=True)


# ---------------- activity, audit export ----------------
def _audit_query(party_id: str | None, actor: str | None, action: str | None, from_: date | None, to: date | None):  # noqa: ANN202
    q = select(AuditLog)
    if party_id:
        q = q.where(AuditLog.party_id == party_id)
    if actor:
        q = q.where(or_(AuditLog.actor_name.ilike(f"%{actor}%"), AuditLog.entity_label.ilike(f"%{actor}%")))
    if action:
        q = q.where(AuditLog.action.like(action.rstrip("*") + "%"))
    if from_:
        q = q.where(AuditLog.ts >= datetime.combine(from_, time.min, tzinfo=timezone.utc))
    if to:
        q = q.where(AuditLog.ts <= datetime.combine(to, time.max, tzinfo=timezone.utc))
    return q


def audit_out(r: AuditLog) -> dict:
    return {"id": str(r.id), "at": views.iso(r.ts), "actor_kind": r.actor_kind, "actor_name": r.actor_name, "action": r.action,
            "entity_type": r.entity_type, "entity_id": r.entity_id, "label": r.entity_label, "party_id": r.party_id, "summary": r.summary,
            "ip": r.ip}


@router.get("/activity")
def activity(user: User = Depends(manager), db: Session = Depends(get_db), party_id: str | None = None, actor: str | None = None,
             action: str | None = None, from_: date | None = Query(None, alias="from"), to: date | None = None,
             page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    """ADM-06: client logins, uploads, approvals, payments started, requests raised (and staff actions)."""
    q = _audit_query(party_id, actor, action, from_, to)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AuditLog.ts.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [audit_out(r) for r in rows], "total": total}


@router.get("/audit/export")
def export(request: Request, party_id: str, from_: date = Query(..., alias="from"), to: date = Query(...), user: User = Depends(admin),
           db: Session = Depends(get_db)):
    """AUD-03: CSV of the portal audit for one party and date range; the export itself is audited."""
    rows = db.scalars(_audit_query(party_id, None, None, from_, to).order_by(AuditLog.ts)).all()
    audit.record(db, actor=user, action="export.audit", entity_type="party", entity_id=party_id, party_id=party_id,
                 summary=f"{from_}..{to}, {len(rows)} rows", request=request)
    db.commit()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["time_utc", "actor_kind", "actor", "action", "entity_type", "entity_id", "label", "summary", "ip"])
    for r in rows:
        w.writerow([views.iso(r.ts), r.actor_kind, r.actor_name, r.action, r.entity_type, r.entity_id, r.entity_label, r.summary, r.ip])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="portal-audit-{party_id[:8]}-{from_}-{to}.csv"'})


# ---------------- preview as client (SEC-IMP-*) ----------------
class PreviewIn(BaseModel):
    client_user_id: uuid.UUID
    party_id: str
    reason: str = Field(min_length=10, max_length=500)


def _preview_ctx(db: Session, sid: str, user: User, request: Request) -> Ctx:
    ps = db.get(PreviewSession, _uuid(sid))
    if ps is None or ps.firm_tenant_id != firm(user) or ps.ended_at is not None or ps.staff_user_id != user.id:
        raise deny(404, "preview_not_found", "Preview session not found or ended")
    if (utcnow() - ps.started_at).total_seconds() > 3600:
        ps.ended_at = utcnow()
        db.commit()
        raise deny(410, "preview_expired", "Preview sessions last one hour; start a new one")
    cu = db.get(ClientUser, ps.client_user_id)
    lks = [lk for lk in active_links(db, firm(user), cu.id) if lk.party_id == ps.party_id]
    if not lks:
        raise deny(403, "party_not_linked", "This person no longer has access to this client")
    return Ctx(firm=firm(user), user=cu, links=lks, preview=ps, staff=user, ip=audit.client_ip(request))


@router.post("/preview", status_code=201)
def start_preview(body: PreviewIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    cu = db.get(ClientUser, body.client_user_id)
    if cu is None or not any(lk.party_id == body.party_id for lk in active_links(db, firm(user), cu.id)):
        raise deny(422, "party_not_linked", "This person has no active access to this client")
    ps = PreviewSession(firm_tenant_id=firm(user), staff_user_id=user.id, staff_name=staff_name(user), client_user_id=cu.id,
                        party_id=body.party_id, reason=body.reason.strip())
    db.add(ps)
    db.flush()
    audit.record(db, actor=user, action="preview.start", entity_type="client_user", entity_id=str(cu.id), label=cu.email,
                 party_id=body.party_id, summary=body.reason.strip()[:300], request=request, metadata={"preview_session": str(ps.id)})
    db.commit()
    return {"session_id": str(ps.id), "client_user": {"id": str(cu.id), "email": cu.email, "display_name": cu.display_name},
            "party_id": body.party_id}


@router.post("/preview/{sid}/end")
def end_preview(sid: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    ps = db.get(PreviewSession, _uuid(sid))
    if ps is None or ps.staff_user_id != user.id:
        raise deny(404, "preview_not_found", "Not found")
    if ps.ended_at is None:
        ps.ended_at = utcnow()
        audit.record(db, actor=user, action="preview.end", entity_type="client_user", entity_id=str(ps.client_user_id),
                     party_id=ps.party_id, request=request, metadata={"preview_session": str(ps.id)})
        db.commit()
    return {"ended": True}


PREVIEW_VIEWS = {
    "me": lambda db, c, pid, q: views.me(db, c),
    "dashboard": lambda db, c, pid, q: views.dashboard(db, c, pid),
    "action-needed": lambda db, c, pid, q: views.action_needed(db, c, pid),
    "profile": lambda db, c, pid, q: views.profile(db, c, pid),
    "documents": lambda db, c, pid, q: views.feed_list(db, c, "documents", pid, q),
    "document-requests": lambda db, c, pid, q: views.feed_list(db, c, "document-requests", pid),
    "document-folders": lambda db, c, pid, q: views.feed_list(db, c, "document-folders", pid),
    "invoices": lambda db, c, pid, q: views.feed_list(db, c, "invoices", pid, q),
    "receipts": lambda db, c, pid, q: views.feed_list(db, c, "receipts", pid),
    "filings": lambda db, c, pid, q: views.filings(db, c, q.get("kind", "roc"), pid),
    "compliance-calendar": lambda db, c, pid, q: views.calendar(db, c, pid, int(q.get("days", 90))),
    "matters": lambda db, c, pid, q: views.feed_list(db, c, "matters", pid),
    "tickets": lambda db, c, pid, q: views.feed_list(db, c, "tickets", pid, q),
    "drafts": lambda db, c, pid, q: views.feed_list(db, c, "drafts", pid),
    "service-requests": lambda db, c, pid, q: views.service_requests(db, c, pid),
    "service-catalogue": lambda db, c, pid, q: views.catalogue(db, c),
    "announcements": lambda db, c, pid, q: views.announcements(db, c, pid),
}


@router.get("/preview/{sid}/{view}")
def preview_view(sid: str, view: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Read-only mirror of the client's screens for one party; every page view is audited (SEC-IMP-03)."""
    ctx = _preview_ctx(db, sid, user, request)
    if view not in PREVIEW_VIEWS:
        raise deny(404, "not_found", "This page cannot be previewed")
    q = {k: v for k, v in request.query_params.items() if k in ("kind", "days", "status", "folder", "fy", "q", "cursor")}
    out = PREVIEW_VIEWS[view](db, ctx, ctx.preview.party_id, q)
    audit.record(db, actor=user, action="preview.view", entity_type="client_user", entity_id=str(ctx.user.id), label=view,
                 party_id=ctx.preview.party_id, request=request, metadata={"preview_session": sid})
    db.commit()
    return {"preview": {"session_id": sid, "client": ctx.user.display_name or ctx.user.email, "party_id": ctx.preview.party_id}, **out}


@router.get("/preview/{sid}/{view}/{rest:path}")
def preview_nested(sid: str, view: str, rest: str, user: User = Depends(admin)):
    """Downloads and item pages are not part of a preview (SEC-IMP-04)."""
    raise deny(403, "preview_no_download", "Downloads are not available in preview")


@router.api_route("/preview/{sid}/{rest:path}", methods=["POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def preview_write(sid: str, rest: str, user: User = Depends(admin)):
    if rest == "end":  # handled above; kept for clarity
        raise deny(404, "not_found", "Not found")
    raise deny(405, "preview_read_only", "Preview is read only")

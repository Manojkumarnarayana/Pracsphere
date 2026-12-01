"""Share a saved draft version with a client party for review in PracClientPortal, and the portal feed that serves it.

Staff (manager+) share a saved version with one or more of the draft's parties. PracClientPortal reads
`GET /api/portal/parties/{party_id}/drafts...` with its service key (scope `portal`) and forwards the client owner's
decision. A decision applies to the exact shared version: any other version gets 409 `version_mismatch` (portal
spec DRF-03/04). The portal never edits drafts.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..audit import SystemActor
from ..auth import manager, viewer
from ..services import notify
from ..database import get_db, utcnow
from ..models import Draft, DraftComment, DraftShare, DraftVersion, TemplateVersion, User
from ..service_auth import ServiceCaller, require_service
from ..services.export_pdf import html_to_pdf
from ..services.sanitize import clean
from .drafts import _draft

router = APIRouter()
APPROVED = ("approved", "exported", "executed")


def _iso(v):  # noqa: ANN001, ANN202
    return v.isoformat().replace("+00:00", "Z") if v else None


def share_out(s: DraftShare) -> dict:
    return {"id": str(s.id), "party_id": s.party_id, "version_no": s.version_no, "status": s.status, "note": s.note,
            "shared_by_name": s.shared_by_name, "shared_at": _iso(s.shared_at), "decided_at": _iso(s.decided_at),
            "decided_by_name": s.decided_by_name, "decided_by_email": s.decided_by_email, "comment": s.comment}


# ---------------- staff ----------------
class ShareIn(BaseModel):
    party_ids: list[str] = Field(default_factory=list)  # empty = every party on the draft
    version_no: int | None = None  # default: the latest saved version
    note: str = Field(default="", max_length=1000)


@router.get("/drafts/{did}/shares")
def list_shares(did: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    d = _draft(db, did, user)
    rows = db.scalars(select(DraftShare).where(DraftShare.draft_id == d.id).order_by(DraftShare.shared_at.desc())).all()
    return [share_out(s) for s in rows]


@router.post("/drafts/{did}/shares", status_code=201)
def share(did: uuid.UUID, body: ShareIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    d = _draft(db, did, user)
    if d.status == "archived":
        raise HTTPException(409, {"code": "bad_status", "message": "Archived drafts cannot be shared"})
    vno = body.version_no or db.scalar(select(DraftVersion.version_no).where(DraftVersion.draft_id == d.id)
                                       .order_by(DraftVersion.version_no.desc()))
    if not vno or db.scalar(select(DraftVersion).where(DraftVersion.draft_id == d.id, DraftVersion.version_no == vno)) is None:
        raise HTTPException(422, {"code": "version_required", "message": "Save a version before sharing it with the client"})
    on_draft = {p.party_id: p for p in d.parties}
    targets = body.party_ids or list(on_draft)
    if not targets:
        raise HTTPException(422, {"code": "no_parties", "message": "This draft has no parties to share with"})
    unknown = [p for p in targets if p not in on_draft]
    if unknown:
        raise HTTPException(422, {"code": "party_not_on_draft", "message": "Share only with parties on this draft"})
    out = []
    for pid in dict.fromkeys(targets):
        if db.scalar(select(DraftShare).where(DraftShare.draft_id == d.id, DraftShare.party_id == pid, DraftShare.version_no == vno)):
            raise HTTPException(409, {"code": "already_shared", "message": f"Version {vno} is already shared with this party"})
        for old in db.scalars(select(DraftShare).where(DraftShare.draft_id == d.id, DraftShare.party_id == pid,
                                                       DraftShare.status.in_(["awaiting_review", "changes_requested", "approved"]))).all():
            old.status = "superseded"  # DRF-04: an earlier approval does not carry over
        s = DraftShare(draft_id=d.id, party_id=pid, version_no=vno, note=body.note.strip(), shared_by=user.pracauth_user_id,
                       shared_by_name=user.display_name or user.email)
        db.add(s)
        db.flush()
        name = (on_draft[pid].snapshot or {}).get("name", "")
        audit.record(db, actor=user, action="draft.share", event_action="draft.shared", entity_type="draft", entity_id=str(d.id),
                     label=f"{d.title} v{vno}", party_id=pid, summary=f"Shared version {vno} with {name}".strip(), request=request,
                     metadata={"version": vno, "share_id": str(s.id)})
        out.append(share_out(s))
    db.commit()
    return out


@router.post("/drafts/{did}/shares/{sid}/withdraw")
def withdraw(did: uuid.UUID, sid: uuid.UUID, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    d = _draft(db, did, user)
    s = db.get(DraftShare, sid)
    if s is None or s.draft_id != d.id:
        raise HTTPException(404, {"code": "not_found", "message": "Share not found"})
    if s.status in ("withdrawn", "superseded"):
        raise HTTPException(409, {"code": "bad_status", "message": "This share is no longer open"})
    s.status = "withdrawn"
    audit.record(db, actor=user, action="draft.share_withdraw", event_action="draft.withdrawn", entity_type="draft", entity_id=str(d.id),
                 label=f"{d.title} v{s.version_no}", party_id=s.party_id, request=request, metadata={"version": s.version_no})
    db.commit()
    return share_out(s)


# ---------------- portal feed (service key, scope "portal") ----------------
def _portal_caller(caller: ServiceCaller = Depends(require_service("portal"))) -> ServiceCaller:
    return caller


def _latest(db: Session, tenant: str, party_id: str, did: str | None = None) -> list[tuple[DraftShare, Draft]]:
    q = (select(DraftShare, Draft).join(Draft, Draft.id == DraftShare.draft_id)
         .where(DraftShare.party_id == party_id, Draft.tenant_id == tenant, Draft.deleted_at.is_(None),
                DraftShare.status != "superseded"))
    if did is not None:
        try:
            q = q.where(Draft.id == uuid.UUID(did))
        except ValueError:
            return []
    return list(db.execute(q.order_by(DraftShare.shared_at.desc())).all())


def feed_item(s: DraftShare, d: Draft) -> dict:
    return {"id": str(d.id), "party_id": s.party_id, "title": d.title, "draft_no": d.draft_no, "instrument_type": d.category.name,
            "template": d.template.title, "version": s.version_no, "status": s.status, "note": s.note,
            "dates": {"shared": _iso(s.shared_at), "decided": _iso(s.decided_at)}, "decided_by": s.decided_by_name,
            "comment": s.comment if s.status == "changes_requested" else "", "links": {"pdf": f"drafts/{d.id}/pdf?version={s.version_no}"}}


def _tenant(x_prac_tenant: str | None) -> str:
    if not x_prac_tenant:
        raise HTTPException(400, {"code": "tenant_required", "message": "X-Prac-Tenant is required"})
    return x_prac_tenant


@router.get("/portal/parties/{party_id}/drafts")
def portal_drafts(party_id: str, caller: ServiceCaller = Depends(_portal_caller), db: Session = Depends(get_db),
                  x_prac_tenant: str | None = Header(default=None)):
    rows = _latest(db, _tenant(x_prac_tenant), party_id)
    seen, items = set(), []
    for s, d in rows:  # newest share per draft
        if d.id not in seen:
            seen.add(d.id)
            items.append(feed_item(s, d))
    return {"items": items, "next_cursor": None, "generated_at": _iso(utcnow())}


def _one(db: Session, tenant: str, party_id: str, did: str) -> tuple[DraftShare, Draft]:
    rows = _latest(db, tenant, party_id, did)
    if not rows:
        raise HTTPException(404, {"code": "not_found", "message": "Not found"})
    return rows[0]


@router.get("/portal/parties/{party_id}/drafts/{did}")
def portal_draft(party_id: str, did: str, caller: ServiceCaller = Depends(_portal_caller), db: Session = Depends(get_db),
                 x_prac_tenant: str | None = Header(default=None)):
    return feed_item(*_one(db, _tenant(x_prac_tenant), party_id, did))


@router.get("/portal/parties/{party_id}/drafts/{did}/pdf")
def portal_pdf(party_id: str, did: str, request: Request, version: int | None = None, caller: ServiceCaller = Depends(_portal_caller),
               db: Session = Depends(get_db), x_prac_tenant: str | None = Header(default=None),
               x_prac_on_behalf_of: str | None = Header(default=None)):
    """The exact shared version as PDF (DRF-02); watermarked until the firm has approved the draft internally."""
    s, d = _one(db, _tenant(x_prac_tenant), party_id, did)
    if s.status == "withdrawn" or (version is not None and version != s.version_no):
        raise HTTPException(404, {"code": "not_found", "message": "This version is not shared"})
    v = db.scalar(select(DraftVersion).where(DraftVersion.draft_id == d.id, DraftVersion.version_no == s.version_no))
    tv = db.get(TemplateVersion, d.template_version_id)
    top = float((tv.export_settings or {}).get("top_margin_mm", 20))
    data = html_to_pdf(clean(v.body_html), title=d.title, watermark=d.status not in APPROVED, top_margin_mm=top)
    audit.record(db, actor=SystemActor(caller.name, "service"), action="draft.portal_view", entity_type="draft", entity_id=str(d.id),
                 label=f"{d.title} v{s.version_no}", party_id=party_id, summary=f"client {x_prac_on_behalf_of or ''}".strip(),
                 request=request, emit=False)
    db.commit()
    safe = "".join(ch for ch in f"{d.draft_no} {d.title} v{s.version_no}" if ch.isalnum() or ch in " -_.")[:120]
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{safe}.pdf"', "Cache-Control": "no-store"})


class PortalDecision(BaseModel):
    version: int
    decision: str = Field(pattern="^(approve|request_changes)$")
    comment: str = Field(default="", max_length=5000)
    by: dict = Field(default_factory=dict)  # {client_user_id, name, email}
    ip: str = Field(default="", max_length=64)
    at: str | None = None


@router.post("/portal/parties/{party_id}/drafts/{did}/decision")
def portal_decision(party_id: str, did: str, body: PortalDecision, request: Request, caller: ServiceCaller = Depends(_portal_caller),
                    db: Session = Depends(get_db), x_prac_tenant: str | None = Header(default=None)):
    s, d = _one(db, _tenant(x_prac_tenant), party_id, did)
    if body.version != s.version_no:
        raise HTTPException(409, {"code": "version_mismatch", "message": f"Version {s.version_no} is the one shared now; please review it"})
    status = "approved" if body.decision == "approve" else "changes_requested"
    if s.status == status and s.decided_by_id == str(body.by.get("client_user_id") or ""):
        return feed_item(s, d)  # the portal retried the same decision
    if s.status != "awaiting_review":
        raise HTTPException(409, {"code": "not_awaiting_review", "message": "This draft is not waiting for your review"})
    if status == "changes_requested" and not body.comment.strip():
        raise HTTPException(422, {"code": "comment_required", "message": "Please say what should change"})
    who = str(body.by.get("name") or body.by.get("email") or "client")[:200]
    s.status, s.decided_at, s.comment, s.decision_ip = status, utcnow(), body.comment.strip(), body.ip[:64]
    s.decided_by_id, s.decided_by_name, s.decided_by_email = str(body.by.get("client_user_id") or "")[:64], who, str(body.by.get("email") or "")[:254]
    text = ("Client approved" if status == "approved" else "Client asked for changes") + f" (version {s.version_no}, {who})"
    db.add(DraftComment(draft_id=d.id, version_no=s.version_no, body=text + (f": {s.comment}" if s.comment else ""),
                        author_user_id=s.decided_by_id or caller.name, author_name=who, author_kind="client"))
    audit.record(db, actor=SystemActor(f"{who} via {caller.name}", "client"), action=f"draft.client_{body.decision}",
                 event_action="draft.client_approved" if status == "approved" else "draft.client_changes_requested",
                 entity_type="draft", entity_id=str(d.id), label=f"{d.title} v{s.version_no}", party_id=party_id, summary=text,
                 request=request, metadata={"version": s.version_no, "ip": s.decision_ip, "client_user_id": s.decided_by_id})
    notify.send(db, tenant_id=d.tenant_id, user_ids={d.prepared_by, s.shared_by}, kind=f"client_{status}", draft=d,
                title=f"{text}: {d.draft_no} {d.title}", body=s.comment)
    db.commit()
    return feed_item(s, d)

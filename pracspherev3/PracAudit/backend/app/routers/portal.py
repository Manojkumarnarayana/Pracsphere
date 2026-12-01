"""Portal feeds for PracClientPortal (SEC-05, INT-PORTAL-01, AC-03): service key with scope `portal`, read only, one party
per call, no internal notes. Shape follows PracClientPortal spec 06 s3: {items: [{id, party_id, title, status, dates}], next_cursor}."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..deps import iso
from ..config import get_settings
from ..deps import err
from ..models import Deliverable, Engagement, KbArticle, KbVersion, Notice, NoticeHearing
from ..service_auth import ServiceCaller, require_service
from ..services import dsc_source, rules

router = APIRouter(prefix="/portal")
portal_key = require_service("portal")


def feed(items: list[dict]) -> dict:
    return {"items": items, "next_cursor": None, "generated_at": iso(utcnow())}


def _tenant_filter(q, model, tenant: str | None):  # noqa: ANN001, ANN202
    return q.where(model.tenant_id == tenant) if tenant else q


@router.get("/parties/{party_id}/deliverables")
def deliverables(party_id: str, caller: ServiceCaller = Depends(portal_key), db: Session = Depends(get_db),
                 x_prac_tenant: str | None = Header(default=None)):
    q = _tenant_filter(select(Deliverable, Engagement).join(Engagement, Engagement.id == Deliverable.engagement_id)
                       .where(Engagement.party_id == party_id, Deliverable.client_visible.is_(True),
                              Deliverable.status.in_(["issued", "acknowledged"])), Engagement, x_prac_tenant)
    return feed([{"id": str(d.id), "party_id": e.party_id, "title": d.title, "status": d.status, "deliverable_type": d.deliverable_type,
                  "financial_year": e.financial_year, "audit_type": e.audit_type, "vault_document_id": d.vault_document_id or None,
                  "dates": {"issued": iso(d.issued_at), "acknowledged": iso(d.acknowledged_at)}}
                 for d, e in db.execute(q.order_by(Deliverable.issued_at.desc())).all()])


@router.get("/parties/{party_id}/notices")
def notices(party_id: str, caller: ServiceCaller = Depends(portal_key), db: Session = Depends(get_db),
            x_prac_tenant: str | None = Header(default=None)):
    today = rules.today_ist()
    out = []
    for n in db.scalars(_tenant_filter(select(Notice).where(Notice.party_id == party_id), Notice, x_prac_tenant)
                        .order_by(Notice.response_due_date)).all():
        hearings = [d for h in db.scalars(select(NoticeHearing).where(NoticeHearing.notice_id == n.id)).all()
                    for d in (h.hearing_date, h.next_hearing_date) if d and d >= today]
        out.append({"id": str(n.id), "party_id": n.party_id, "title": n.subject, "status": n.status, "authority": n.authority,
                    "reference": n.notice_reference_no, "due_level": rules.notice_due_level(n.status, n.response_due_date, today),
                    "dates": {"notice": iso(n.notice_date), "due": iso(n.response_due_date), "next_hearing": iso(min(hearings)) if hearings else None}})
    return feed(out)  # summary text and internal notes are never returned


@router.get("/parties/{party_id}/dsc")
def dsc(party_id: str, caller: ServiceCaller = Depends(portal_key), db: Session = Depends(get_db),
        x_prac_tenant: str | None = Header(default=None)):
    """gap1 P1-05: the register is PracROC's; this feed passes it on for the party (no PAN, serials reduced to the last four)."""
    tenant = x_prac_tenant or get_settings().pracauth_tenant_id
    if not tenant:
        raise err(503, "dsc_source_not_configured", "No firm tenant to ask PracROC for")
    try:
        certs = dsc_source.list_register(tenant, party_id=party_id)
    except dsc_source.DscSourceError as e:
        raise err(503, e.code, e.message) from None
    out = [{"id": c["id"], "party_id": party_id, "title": f"{c['class_type'].replace('_', ' ').title()} ({c['provider']})".strip(),
            "status": c["status"], "custody": c["custody"], "expiry_level": c["expiry_level"], "dates": {"expiry": c["expiry_date"]}}
           for c in certs if c["status"] != "revoked"]
    return feed(out)


@router.get("/kb")
def kb(caller: ServiceCaller = Depends(portal_key), db: Session = Depends(get_db), x_prac_tenant: str | None = Header(default=None)):
    out = []
    for a in db.scalars(_tenant_filter(select(KbArticle).where(KbArticle.visibility == "client_visible", KbArticle.status == "published"),
                                       KbArticle, x_prac_tenant).order_by(KbArticle.title)).all():
        v = db.get(KbVersion, a.published_version_id) if a.published_version_id else None
        out.append({"id": str(a.id), "title": a.title, "slug": a.slug, "tags": a.tags, "content_html": v.content if v else "",
                    "dates": {"published": iso(a.published_at)}})
    return feed(out)

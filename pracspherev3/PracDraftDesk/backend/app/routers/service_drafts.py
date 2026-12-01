"""Event-driven drafts (gap1 P2-07, decision D-36): another PracSphere app asks for a draft from a template, prefilled
from PracHub parties and its own values, e.g. pracROC (a board meeting or a transaction -> board resolution) or
PracLicenses (partnership registration -> Form No. 1).

    POST /api/service/drafts          X-Prac-Service-Key (scope `drafts`), X-Prac-Tenant, Idempotency-Key
    GET  /api/service/drafts?source_ref=...   the caller's drafts for one source record, with status and lifecycle

The draft is created in status `draft` (never submitted or approved for the caller; maker-checker stays with staff).
The same Idempotency-Key from the same caller returns the same draft (200, `created: false`); the same key with a
different payload is refused (409 `idempotency_conflict`). Parties are PracHub `party_id`s only (contract 1).
"""
from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit, hub_client
from ..audit import SystemActor
from ..config import get_settings
from ..database import get_db
from ..models import Draft, DraftVersion, Template, TemplateVersion
from ..schemas import ServiceDraftIn
from ..service_auth import ServiceCaller, require_service
from ..services import notify, tenant
from ..services.bindings import missing_required, prefill
from ..services.numbering import next_draft_no
from ..services.parties import party_attributes
from ..services.register import check_term, derive_term, lifecycle
from .drafts import EVENT_NAMES, _event_meta, _pick_client, _render, _search_text, _set_parties
from .parties_util import relations_for, resolve_parties

router = APIRouter()


def _tenant(x_prac_tenant: str | None) -> str:
    if not x_prac_tenant or not x_prac_tenant.strip():
        raise HTTPException(400, {"code": "tenant_required", "message": "X-Prac-Tenant is required"})
    return x_prac_tenant.strip()[:64]


def _brief(d: Draft, created: bool) -> dict:
    s = get_settings()
    return {"id": str(d.id), "draft_no": d.draft_no, "title": d.title, "status": d.status,
            "lifecycle": lifecycle(d.status, d.effective_date, d.expiry_date, d.notice_period_days),
            "template_code": d.template.code, "source_app": d.source_app, "source_ref": d.source_ref,
            "engagement_id": d.engagement_id, "client_party_id": d.client_party_id, "created": created,
            "url": f"{s.web_url.rstrip('/')}/drafts/{d.id}"}


def _template(db: Session, tenant_id: str, code: str) -> tuple[Template, TemplateVersion]:
    """The firm's own template with that code wins over the system library one."""
    rows = db.scalars(select(Template).where(Template.code == code, Template.is_active,
                                             or_(Template.tenant_id == tenant_id, Template.tenant_id.is_(None)))).unique().all()
    t = next((x for x in rows if x.tenant_id == tenant_id), None) or next(iter(rows), None)
    v = db.get(TemplateVersion, t.current_version_id) if t and t.current_version_id else None
    if t is None or v is None or v.status == "draft":
        raise HTTPException(422, {"code": "unknown_template", "message": f"No published template {code!r}"})
    return t, v


def _fingerprint(body: ServiceDraftIn) -> str:
    return hashlib.sha256(json.dumps(body.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


def _out(db: Session, d: Draft, created: bool) -> dict:
    v = db.get(TemplateVersion, d.template_version_id)
    out = _brief(d, created)
    out["missing"] = missing_required(v.field_defs, d.working_values or {})
    return out


@router.post("/service/drafts", status_code=201)
def request_draft(body: ServiceDraftIn, request: Request, caller: ServiceCaller = Depends(require_service("drafts")),
                  x_prac_tenant: str | None = Header(default=None),
                  idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Another app asks for a prefilled draft (gap1 P2-07, spec 06 s8): headers X-Prac-Tenant and Idempotency-Key; 201 new, 200 the same draft for the same key, 409 `idempotency_conflict` for another payload; created as `draft`."""
    tid = _tenant(x_prac_tenant)
    key = (idempotency_key or "").strip()
    if not key:
        raise HTTPException(422, {"code": "idempotency_key_required", "message": "Send an Idempotency-Key header"})
    key = key[:160]
    fp = _fingerprint(body)
    prior = db.scalar(select(Draft).where(Draft.tenant_id == tid, Draft.source_app == caller.name, Draft.request_key == key))
    if prior is not None:
        if (prior.instrument or {}).get("_request_fingerprint") != fp:
            raise HTTPException(409, {"code": "idempotency_conflict",
                                      "message": "This Idempotency-Key was used for a different request"})
        return JSONResponse(_out(db, prior, False), status_code=200)

    t, v = _template(db, tid, body.template_code)
    request.state.access_token = None  # PracHub is called with this app's service key
    parties = resolve_parties(body.parties, request, v.party_slots)
    ts = tenant.get(db, tid)
    relations = relations_for(v.field_defs, parties, None)
    values = prefill(v.field_defs, parties, None, body.values, firm=tenant.firm_values(ts), relations=relations)
    term = derive_term(v.field_defs, values)
    check_term(term["effective_date"], term["expiry_date"])
    r = _render(v, values, parties, tenant.firm_values(ts))
    who = body.requested_by_name.strip() or caller.name
    d = Draft(tenant_id=tid, draft_no=next_draft_no(db, tid, tenant.numbering_prefix(ts)),
              title=(body.title or t.title)[:300], category_id=t.category_id, template_id=t.id, template_version_id=v.id,
              priority="medium", due_date=body.due_date, source_app=caller.name[:40], source_ref=body.source_ref[:120],
              prepared_by=f"service:{caller.name}"[:64], prepared_by_name=f"Requested by {who}"[:200],
              working_body_html=r.html, working_values=values, body_is_generated=True, tags=[],
              effective_date=term["effective_date"], expiry_date=term["expiry_date"],
              notice_period_days=term["notice_period_days"], engagement_id=body.engagement_id, request_key=key,
              instrument={"_request_fingerprint": fp, **({"_request_note": body.note} if body.note else {})})
    db.add(d)
    db.flush()
    client = _pick_client(parties, body.client_party_id)
    _set_parties(d, parties)
    if client:
        on = next((p for p in d.parties if p.party_id == client), None)
        if on is None:
            try:
                found = hub_client.get_party(client, token=None)
            except hub_client.HubUnavailable:
                raise HTTPException(503, {"code": "hub_unavailable", "message": "PracHub (party master) is unreachable"})
            if found is None:
                raise HTTPException(422, {"code": "unknown_party", "message": f"Client {client} not found in PracHub"})
            name = party_attributes(found).get("name") or ""
        else:
            name = on.snapshot.get("name") or ""
            on.role = "client"
        d.client_party_id, d.client_name = client, str(name)[:300]
    d.search_text = _search_text(d)
    db.add(DraftVersion(draft_id=d.id, version_no=1, body_html=d.working_body_html, values=d.working_values,
                        party_snapshot=[{"slot_key": p.slot_key, "slot_index": p.slot_index, "party_id": p.party_id,
                                         "snapshot": p.snapshot, "role": p.role} for p in d.parties],
                        comment=f"Requested by {caller.name}", author_user_id=f"service:{caller.name}"[:64],
                        author_name=f"Requested by {who}"[:200]))
    d.current_version_no = 1
    db.flush()
    db.refresh(d)
    audit.record(db, actor=SystemActor(caller.name, "service"), action="draft.request", entity_type="draft",
                 entity_id=str(d.id), label=f"{d.draft_no} {d.title}", party_id=d.client_party_id,
                 summary=f"from {t.code} v{v.version_no} for {caller.name} {body.source_ref}".strip(),
                 metadata=_event_meta(d) | {"engagement_id": d.engagement_id}, request=request, emit=True,
                 event_action=EVENT_NAMES["draft.request"], tenant_id=tid)
    notify.send(db, tenant_id=tid, user_ids=notify.reviewers_of(db, tid), kind="draft_requested", draft=d,
                title=f"Draft requested by {caller.name}: {d.draft_no} {d.title}", body=body.note)
    try:
        db.commit()
    except IntegrityError:  # a concurrent request with the same key won the race
        db.rollback()
        prior = db.scalar(select(Draft).where(Draft.tenant_id == tid, Draft.source_app == caller.name,
                                              Draft.request_key == key))
        if prior is None:
            raise
        return JSONResponse(_out(db, prior, False), status_code=200)
    return _out(db, d, True)


@router.get("/service/drafts")
def caller_drafts(caller: ServiceCaller = Depends(require_service("drafts")), x_prac_tenant: str | None = Header(default=None),
                  source_ref: str | None = Query(None, max_length=120), engagement_id: str | None = Query(None, max_length=64),
                  db: Session = Depends(get_db)):
    """The caller's own drafts (never another app's), by source record or engagement."""
    tid = _tenant(x_prac_tenant)
    if not source_ref and not engagement_id:
        raise HTTPException(422, {"code": "filter_required", "message": "Pass source_ref or engagement_id"})
    stmt = select(Draft).where(Draft.tenant_id == tid, Draft.source_app == caller.name, Draft.deleted_at.is_(None))
    if source_ref:
        stmt = stmt.where(Draft.source_ref == source_ref)
    if engagement_id:
        stmt = stmt.where(Draft.engagement_id == engagement_id)
    rows = db.scalars(stmt.order_by(Draft.created_at.desc()).limit(100)).unique().all()
    return {"items": [_brief(d, False) for d in rows]}

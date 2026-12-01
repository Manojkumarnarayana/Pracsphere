"""Execution and lifecycle (gap1 P2-07): stamp-duty reference and stamp details, clause checks, termination,
renewal reminders and the e-sign adapter.

Rule 3: these are checklist steps worked in any order. Locks: maker-checker (sending for e-sign opens after approval)
and evidence (execution needs the stamp details, `routers/drafts.py:execute`). Stamp duty is never computed (D-08).
"""
from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..audit import SystemActor
from ..auth import manager, member, viewer
from ..database import get_db, utcnow
from ..models import Draft, DraftSignatory, TemplateVersion, User
from ..schemas import ObligationOut, RenewalReminderIn, SignatoryOut, StampIn, TerminateIn
from ..service_auth import ServiceCaller, require_service
from ..services import esign, stamp_duty, tenant
from ..services.bindings import missing_required
from ..services.execution import ensure_renewal
from ..services.export_pdf import html_to_pdf
from ..services.sanitize import clean
from .drafts import _detail, _draft, _rec, _ver, clause_checks

router = APIRouter()
SIGNABLE = ("approved", "exported", "executed")


# ---------------- stamp duty (D-32, D-33) ----------------
@router.get("/stamp-duty/states")
def stamp_states(user: User = Depends(viewer)):
    """States with a stamp-duty reference (Telangana, Andhra Pradesh) and the stamp modes."""
    return {"states": stamp_duty.states(), "modes": stamp_duty.MODES, "disclaimer": stamp_duty.reference()["disclaimer"]}


@router.get("/stamp-duty")
def stamp_lookup(state: str = Query(..., min_length=2, max_length=4), instrument: str | None = None,
                 user: User = Depends(viewer)):
    """Cited, unverified reference for one state and instrument kind. Never an amount."""
    return stamp_duty.guidance(state.upper(), instrument)


@router.get("/drafts/{did}/stamp-duty")
def draft_stamp(did: uuid.UUID, state: str | None = Query(None, max_length=4), user: User = Depends(viewer),
                db: Session = Depends(get_db)):
    """Stamp-duty reference for this draft (state = ?state, else the recorded one, else TG), whether stamp details are needed before execution, what is recorded and what is missing. Never an amount."""
    d = _draft(db, did, user)
    inst = d.instrument or {}
    st = (state or inst.get("stamp_state") or "TG").upper()
    ref = stamp_duty.instrument_for(d.category.code, d.template.code)
    recorded = {k: inst.get(k) for k in stamp_duty.STAMP_KEYS if inst.get(k) not in (None, "")}
    return {"guidance": stamp_duty.guidance(st, ref), "required": stamp_duty.evidence_required(d.category.instrument_kind),
            "recorded": recorded, "missing": stamp_duty.missing_evidence(inst)}


@router.put("/drafts/{did}/stamp")
def record_stamp(did: uuid.UUID, body: StampIn, request: Request, user: User = Depends(member),
                 db: Session = Depends(get_db)):
    """Record the stamp details (any status but archived; they describe the instrument, not its text)."""
    d = _draft(db, did, user)
    if d.status == "archived":
        raise HTTPException(409, {"code": "draft_locked", "message": "Draft is archived; unarchive it first"})
    data = stamp_duty.clean_stamp(body.model_dump(mode="json"))
    if body.stamp_mode == "not_applicable" and not body.stamp_not_applicable_reason.strip():
        raise HTTPException(422, {"code": "reason_required", "message": "Say why stamp duty does not apply",
                                  "keys": ["stamp_not_applicable_reason"]})
    if body.stamp_mode != "not_applicable":
        need = [k for k in ("stamp_certificate_no", "stamp_duty_paid") if data.get(k) in (None, "")]
        if need:
            raise HTTPException(422, {"code": "missing_required", "message": "Certificate / paper number and amount paid "
                                      "are needed", "keys": need})
        data.pop("stamp_not_applicable_reason", None)
    ref = stamp_duty.guidance((data.get("stamp_state") or "TG"), stamp_duty.instrument_for(d.category.code, d.template.code))
    data["stamp_article"] = ref["article"]
    data["stamp_reference_version"] = ref["version"]
    keep = {k: v for k, v in (d.instrument or {}).items() if k not in stamp_duty.STAMP_KEYS}
    d.instrument = {**keep, **data}
    _rec(db, d, user, "draft.stamp", request, f"stamp {data['stamp_mode']}", emit=False)
    db.commit()
    return _detail(db, d)


# ---------------- clause checks ----------------
@router.get("/drafts/{did}/checks")
def draft_checks(did: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    """Clause checks: explained warnings (required clauses, dates in order, notice or lock-in vs term, party names vs PracHub); never a lock."""
    d = _draft(db, did, user)
    v = db.get(TemplateVersion, d.template_version_id)
    items = clause_checks(d, v)
    return {"items": items, "count": len(items)}


# ---------------- lifecycle ----------------
@router.post("/drafts/{did}/terminate")
def terminate(did: uuid.UUID, body: TerminateIn, request: Request, user: User = Depends(member),
              db: Session = Depends(get_db)):
    """Record that an executed instrument was terminated (date and reason). Evidence: only an executed instrument."""
    d = _draft(db, did, user)
    if d.status != "executed":
        raise HTTPException(409, {"code": "bad_status", "message": "Only an executed instrument can be terminated"})
    if body.terminated_on > date.today():
        raise HTTPException(422, {"code": "invalid_date", "message": "Termination date cannot be in the future",
                                  "keys": ["terminated_on"]})
    if d.effective_date and body.terminated_on < d.effective_date:
        raise HTTPException(422, {"code": "invalid_date", "message": "Termination date is before the effective date",
                                  "keys": ["terminated_on"]})
    d.status, d.terminated_on, d.termination_reason = "terminated", body.terminated_on, body.reason.strip()
    _rec(db, d, user, "draft.terminate", request, f"{body.terminated_on.isoformat()}: {body.reason.strip()}"[:500])
    db.commit()
    return _detail(db, d)


@router.post("/drafts/{did}/reinstate")
def reinstate(did: uuid.UUID, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    """Undo a termination recorded by mistake (manager)."""
    d = _draft(db, did, user)
    if d.status != "terminated":
        raise HTTPException(409, {"code": "bad_status", "message": "Draft is not terminated"})
    d.status, d.terminated_on, d.termination_reason = "executed", None, ""
    _rec(db, d, user, "draft.reinstate", request, emit=False)
    db.commit()
    return _detail(db, d)


@router.post("/drafts/{did}/renewal-reminder", response_model=ObligationOut)
def renewal_reminder(did: uuid.UUID, body: RenewalReminderIn, request: Request, user: User = Depends(member),
                     db: Session = Depends(get_db)):
    """One open renewal reminder per document (idempotent): due on the notice-by date, else 30 days before expiry."""
    d = _draft(db, did, user)
    if d.status == "archived":
        raise HTTPException(409, {"code": "draft_locked", "message": "Draft is archived; unarchive it first"})
    if body.due_date is None and d.expiry_date is None:
        raise HTTPException(422, {"code": "no_expiry", "message": "Set the expiry date (Register tab) or pick a due date",
                                  "keys": ["due_date"]})
    o, created = ensure_renewal(db, d, created_by=user.pracauth_user_id, due=body.due_date, owner_name=body.owner_name)
    if created:
        _rec(db, d, user, "obligation.create", request, o.title, emit=False)
    db.commit()
    out = ObligationOut.model_validate(o)
    out.overdue = bool(o.done_at is None and o.due_date and o.due_date < date.today())
    return out


# ---------------- e-sign adapter (D-34) ----------------
@router.get("/esign/status")
def esign_status(user: User = Depends(viewer)):
    """Whether an e-sign provider is configured (`ESIGN_PROVIDER`; none ships, Q-07/Q-15)."""
    return esign.status()


@router.post("/drafts/{did}/signatories/{sid}/esign", response_model=SignatoryOut)
def send_for_esign(did: uuid.UUID, sid: uuid.UUID, request: Request, user: User = Depends(member),
                   db: Session = Depends(get_db)):
    """Send one signatory the approved PDF through the configured e-sign provider (after approval); 409 `esign_not_configured` when there is none (no fake signing)."""
    p = esign.provider()
    if p is None:
        raise HTTPException(409, {"code": "esign_not_configured", "message": esign.status()["message"]})
    d = _draft(db, did, user)
    if d.status not in SIGNABLE:
        raise HTTPException(409, {"code": "not_approved", "message": "A draft is sent for signature only after it is approved"})
    v = db.get(TemplateVersion, d.template_version_id)
    if missing_required(v.field_defs, d.working_values):
        raise HTTPException(409, {"code": "incomplete", "message": "Fill the required fields first"})
    s = db.scalar(select(DraftSignatory).where(DraftSignatory.id == sid, DraftSignatory.draft_id == d.id))
    if s is None:
        raise HTTPException(404, {"code": "not_found", "message": "Signatory not found"})
    if s.signed_on:
        raise HTTPException(409, {"code": "signed", "message": f"{s.name} has already signed"})
    ts = tenant.get(db, user.tenant_id)
    pdf = html_to_pdf(clean(_ver(db, d, d.current_version_no).body_html), title=d.title, watermark=False,
                      top_margin_mm=tenant.top_margin(ts, v), letterhead_html="")
    try:
        ref = p.send(esign.SignRequest(draft_id=str(d.id), draft_no=d.draft_no, title=d.title, signatory_id=str(s.id),
                                       signer_name=s.name, capacity=s.capacity, order=s.sort_order, pdf=pdf))
    except esign.EsignError as e:
        raise HTTPException(502, {"code": "esign_failed", "message": str(e)[:300]}) from None
    s.status, s.method, s.provider_ref, s.sent_at, s.status_at, s.declined_reason = \
        "sent", p.method, str(ref)[:120], utcnow(), utcnow(), ""
    _rec(db, d, user, "signatory.update", request, f"{s.name} sent for {p.method} via {p.name}")
    db.commit()
    return s


class EsignEvent(BaseModel):
    provider_ref: str = Field(min_length=1, max_length=120)
    event: str = Field(pattern="^(signed|declined)$")
    signed_on: date | None = None
    reason: str = Field(default="", max_length=1000)


@router.post("/service/esign/events", response_model=SignatoryOut)
def esign_event(body: EsignEvent, caller: ServiceCaller = Depends(require_service("esign")),
                x_prac_tenant: str | None = Header(default=None), db: Session = Depends(get_db)):
    """The provider (through its PracSphere connector) reports a signature or a refusal for one signer."""
    if not x_prac_tenant:
        raise HTTPException(400, {"code": "tenant_required", "message": "X-Prac-Tenant is required"})
    s = db.scalar(select(DraftSignatory).where(DraftSignatory.provider_ref == body.provider_ref,
                                               DraftSignatory.tenant_id == x_prac_tenant))
    if s is None:
        raise HTTPException(404, {"code": "not_found", "message": "No signatory with that provider reference"})
    d = db.get(Draft, s.draft_id)
    if body.event == "signed":
        on = body.signed_on or date.today()
        s.signed_on, s.status, s.recorded_by_name, s.declined_reason = on, "signed", f"{caller.name} (e-sign)", ""
    else:
        s.status, s.declined_reason = "declined", body.reason.strip() or "Declined at the e-sign provider"
    s.status_at = utcnow()
    audit.record(db, actor=SystemActor(caller.name, "service"), action="signatory.update", entity_type="draft",
                 entity_id=str(d.id), label=f"{d.draft_no} {d.title}", party_id=d.client_party_id,
                 summary=f"{s.name} {s.status} (e-sign)", tenant_id=d.tenant_id, emit=False)
    db.commit()
    return s

"""Data governance console API (gap1 P1-09, PLATFORM-CONTRACTS.md contract 13).

People need a real PracHub grant: viewer reads lineage and the contract monitor; manager reads the console, places
holds and logs deletion requests; member records consents; admin releases holds, approves and executes deletion
requests (never their own), runs access reviews and manages app keys. Apps call two routes with a PracHub service key
holding `governance:read`: active holds for their own app, and the consent check.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import auth
from ..actors import Actor, engagement_access
from ..database import get_db
from ..models import AccessReview, Consent, DeletionRequest, GovernanceAppKey, GovernanceRun, LegalHold, Party, User
from ..services import governance as G
from ..services import governance_monitor as M
from ..services.governance_lineage import LINEAGE, RETENTION_APPS

router = APIRouter(prefix="/governance", tags=["governance"])
reader = engagement_access("viewer", "governance:read")  # people, or apps with a key: holds and consent check


def _people(minimum: str):
    """People only (no service keys), with a real PracHub grant of at least `minimum`."""
    dep_level = auth.require_level(minimum)

    def dep(user: User = Depends(dep_level)) -> Actor:
        return Actor(tenant_id=user.tenant_id, name=user.display_name or user.email, kind="staff", level=user.level,
                     user=user, app_levels=getattr(user, "_app_levels", {}))

    return dep


viewer, member, manager, admin = _people("viewer"), _people("member"), _people("manager"), _people("admin")


def _person(actor: Actor) -> None:
    if actor.kind != "staff":
        raise G.err(403, "person_required", "Only a person can do this")


def _parties(db: Session, ids: set) -> dict:  # noqa: ANN001
    ids = {i for i in ids if i}
    return {p.id: p for p in db.scalars(select(Party).where(Party.id.in_(ids))).all()} if ids else {}


# ---------------- schemas ----------------
class HoldIn(BaseModel):
    scope: Literal["party", "engagement", "record", "app"]
    party_id: str | None = None
    engagement_id: str | None = None
    app_key: str | None = Field(default=None, max_length=40)
    record_type: str | None = Field(default=None, max_length=40)
    record_id: str | None = Field(default=None, max_length=64)
    matter_ref: str = Field(default="", max_length=120)
    reason: str = Field(min_length=3, max_length=2000)


class NoteIn(BaseModel):
    note: str = Field(default="", max_length=2000)


class ConsentIn(BaseModel):
    party_id: str
    purpose: str = Field(min_length=2, max_length=60)
    channel: Literal["email", "sms", "whatsapp", "phone", "post", "portal"]
    given_on: date | None = None
    evidence_note: str = Field(default="", max_length=2000)
    evidence_document_id: str | None = Field(default=None, max_length=64)


class WithdrawIn(BaseModel):
    withdrawn_on: date | None = None
    note: str = Field(default="", max_length=2000)


class RequestIn(BaseModel):
    party_id: str | None = None
    subject_email: str | None = Field(default=None, max_length=254)
    subject_label: str = Field(default="", max_length=200)
    received_on: date | None = None
    channel: str = Field(default="", max_length=40)
    details: str = Field(default="", max_length=4000)


class AnswerIn(BaseModel):
    answered_on: date | None = None
    note: str = Field(default="", max_length=2000)


class ReviewIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    app_key: str = Field(default="", max_length=40)
    due_on: date | None = None


class DecisionIn(BaseModel):
    decision: Literal["keep", "remove"]
    note: str = Field(default="", max_length=2000)


class AppKeyIn(BaseModel):
    key: str | None = Field(default=None, min_length=8, max_length=200)
    api_url: str = Field(default="", max_length=300, pattern=r"^$|^https?://")
    enabled: bool = True


class DryRunIn(BaseModel):
    class_key: str | None = Field(default=None, max_length=60)


# ---------------- overview ----------------
@router.get("/summary")
def summary(actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    t = actor.tenant_id
    count = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(m.tenant_id == t, *w)) or 0  # noqa: E731
    return {"holds_active": count(LegalHold, LegalHold.status == "active"),
            "requests_open": count(DeletionRequest, DeletionRequest.executed_at.is_(None), DeletionRequest.status == "open"),
            "reviews_open": count(AccessReview, AccessReview.status == "open"),
            "consents": count(Consent), "apps_with_keys": len(G.configured_apps(db, t)),
            "contract_failures": sum(1 for a in M.latest(db, t) if a["status"] == "fail")}


# ---------------- legal holds ----------------
@router.get("/holds")
def list_holds(actor: Actor = Depends(manager), db: Session = Depends(get_db), status: str | None = None,
               party_id: str | None = None):
    stmt = select(LegalHold).where(LegalHold.tenant_id == actor.tenant_id)
    if status:
        stmt = stmt.where(LegalHold.status == status)
    if party_id:
        stmt = stmt.where(LegalHold.party_id == G._uuid(party_id, "Party"))
    rows = db.scalars(stmt.order_by(LegalHold.created_at.desc())).all()
    ps = _parties(db, {h.party_id for h in rows})
    return {"items": [G.hold_dict(h, ps.get(h.party_id)) for h in rows], "total": len(rows)}


@router.post("/holds", status_code=201)
def place_hold(body: HoldIn, actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    h = G.place_hold(db, actor, body.model_dump())
    db.commit()
    return G.hold_dict(h, db.get(Party, h.party_id) if h.party_id else None)


@router.post("/holds/{hid}/release")
def release_hold(hid: str, body: NoteIn, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    if not body.note.strip():
        raise G.err(422, "note_required", "Say why the hold is released")
    h = G.release_hold(db, actor, hid, body.note)
    db.commit()
    return G.hold_dict(h)


@router.get("/holds/active")
def active_holds(app_key: str = Query(min_length=2, max_length=40), actor: Actor = Depends(reader),
                 db: Session = Depends(get_db)):
    """Contract 13: what `app_key` must not delete. A service key may ask only for its own app."""
    if actor.kind == "service" and actor.service is not None and actor.service.app_key != app_key:
        raise G.err(403, "app_key_mismatch", "A service key reads the holds of its own app only")
    return G.active_holds_for_app(db, actor.tenant_id, app_key)


# ---------------- consents ----------------
@router.get("/consents")
def list_consents(actor: Actor = Depends(viewer), db: Session = Depends(get_db), party_id: str | None = None,
                  status: str | None = None):
    _person(actor)
    stmt = select(Consent).where(Consent.tenant_id == actor.tenant_id)
    if party_id:
        stmt = stmt.where(Consent.party_id == G._uuid(party_id, "Party"))
    if status:
        stmt = stmt.where(Consent.status == status)
    rows = db.scalars(stmt.order_by(Consent.created_at.desc()).limit(500)).all()
    ps = _parties(db, {c.party_id for c in rows})
    return {"items": [G.consent_dict(c, ps.get(c.party_id)) for c in rows], "total": len(rows)}


@router.post("/consents", status_code=201)
def record_consent(body: ConsentIn, actor: Actor = Depends(member), db: Session = Depends(get_db)):
    _person(actor)
    c = G.record_consent(db, actor, body.model_dump())
    db.commit()
    return G.consent_dict(c, db.get(Party, c.party_id))


@router.post("/consents/{cid}/withdraw")
def withdraw_consent(cid: str, body: WithdrawIn, actor: Actor = Depends(member), db: Session = Depends(get_db)):
    _person(actor)
    c = G.withdraw_consent(db, actor, cid, body.withdrawn_on, body.note)
    db.commit()
    return G.consent_dict(c)


@router.get("/consents/check")
def check_consent(party_id: str, purpose: str = Query(min_length=2, max_length=60),
                  channel: str = Query(min_length=2, max_length=12), actor: Actor = Depends(reader),
                  db: Session = Depends(get_db)):
    """Contract 13, for PracCommunications (P1-06): may this party be contacted for this purpose on this channel?"""
    return G.check_consent(db, actor.tenant_id, party_id, purpose, channel)


# ---------------- retention across apps ----------------
@router.get("/retention")
def retention(actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    return G.retention_overview(db, actor.tenant_id)


@router.post("/retention/{app_key}/dry-run")
def retention_dry_run(app_key: str, body: DryRunIn, actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    run = G.retention_dry_run(db, actor, app_key, body.class_key)
    db.commit()
    return G.run_dict(run)


@router.get("/runs")
def runs(actor: Actor = Depends(manager), db: Session = Depends(get_db), app_key: str | None = None,
         limit: int = Query(50, ge=1, le=200)):
    _person(actor)
    stmt = select(GovernanceRun).where(GovernanceRun.tenant_id == actor.tenant_id)
    if app_key:
        stmt = stmt.where(GovernanceRun.app_key == app_key)
    return {"items": [G.run_dict(r) for r in db.scalars(stmt.order_by(GovernanceRun.run_at.desc()).limit(limit)).all()]}


# ---------------- deletion requests ----------------
@router.get("/requests")
def list_requests(actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    rows = db.scalars(select(DeletionRequest).where(DeletionRequest.tenant_id == actor.tenant_id)
                      .order_by(DeletionRequest.created_at.desc())).all()
    ps = _parties(db, {r.party_id for r in rows})
    return {"items": [G.request_dict(db, r, actor, ps.get(r.party_id)) for r in rows], "total": len(rows)}


@router.post("/requests", status_code=201)
def create_request(body: RequestIn, actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    r = G.create_request(db, actor, body.model_dump())
    db.commit()
    return G.request_dict(db, r, actor, db.get(Party, r.party_id) if r.party_id else None, with_runs=True)


@router.get("/requests/{rid}")
def get_request(rid: str, actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    r = G.get_request(db, actor.tenant_id, rid)
    return G.request_dict(db, r, actor, db.get(Party, r.party_id) if r.party_id else None, with_runs=True)


@router.post("/requests/{rid}/dry-run")
def request_dry_run(rid: str, actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    r = G.get_request(db, actor.tenant_id, rid)
    G.request_dry_run(db, actor, r)
    db.commit()
    return G.request_dict(db, r, actor, db.get(Party, r.party_id) if r.party_id else None, with_runs=True)


@router.post("/requests/{rid}/approve")
def approve_request(rid: str, body: NoteIn, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    r = G.get_request(db, actor.tenant_id, rid)
    G.approve_request(db, actor, r, body.note)
    db.commit()
    return G.request_dict(db, r, actor, db.get(Party, r.party_id) if r.party_id else None, with_runs=True)


@router.post("/requests/{rid}/execute")
def execute_request(rid: str, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    r = G.get_request(db, actor.tenant_id, rid)
    G.execute_request(db, actor, r)
    db.commit()
    return G.request_dict(db, r, actor, db.get(Party, r.party_id) if r.party_id else None, with_runs=True)


@router.post("/requests/{rid}/answer")
def answer_request(rid: str, body: AnswerIn, actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    r = G.get_request(db, actor.tenant_id, rid)
    G.answer_request(db, actor, r, body.answered_on, body.note)
    db.commit()
    return G.request_dict(db, r, actor, db.get(Party, r.party_id) if r.party_id else None, with_runs=True)


# ---------------- access reviews ----------------
@router.get("/access-reviews")
def list_reviews(actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    rows = db.scalars(select(AccessReview).where(AccessReview.tenant_id == actor.tenant_id)
                      .order_by(AccessReview.created_at.desc())).all()
    return {"items": [G.review_dict(db, r) for r in rows]}


@router.post("/access-reviews", status_code=201)
def start_review(body: ReviewIn, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    rv = G.start_review(db, actor, body.title, body.app_key, body.due_on)
    db.commit()
    return G.review_dict(db, rv, with_items=True)


@router.get("/access-reviews/{rid}")
def get_review(rid: str, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    return G.review_dict(db, G.get_review(db, actor.tenant_id, rid), with_items=True)


@router.post("/access-reviews/{rid}/items/{iid}/decision")
def decide(rid: str, iid: str, body: DecisionIn, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    i = G.decide_item(db, actor, G.get_review(db, actor.tenant_id, rid), iid, body.decision, body.note)
    db.commit()
    return G.item_dict(i)


@router.post("/access-reviews/{rid}/items/{iid}/removed")
def removed(rid: str, iid: str, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    """Record that an admin removed this grant in PracAuth. PracHub does not revoke anything itself."""
    _person(actor)
    i = G.mark_removed(db, actor, G.get_review(db, actor.tenant_id, rid), iid)
    db.commit()
    return G.item_dict(i)


@router.post("/access-reviews/{rid}/close")
def close_review(rid: str, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    rv = G.get_review(db, actor.tenant_id, rid)
    G.close_review(db, actor, rv)
    db.commit()
    return G.review_dict(db, rv)


# ---------------- lineage and contract monitor ----------------
@router.get("/lineage")
def lineage(actor: Actor = Depends(viewer)):
    _person(actor)
    return {"items": LINEAGE, "retention_apps": RETENTION_APPS}


@router.get("/contracts")
def contracts(actor: Actor = Depends(viewer), db: Session = Depends(get_db)):
    _person(actor)
    return {"items": M.latest(db, actor.tenant_id), "every_minutes": M.EVERY_S // 60}


@router.post("/contracts/check")
def check_now(actor: Actor = Depends(manager), db: Session = Depends(get_db)):
    _person(actor)
    M.run_checks(db)
    return {"items": M.latest(db, actor.tenant_id), "every_minutes": M.EVERY_S // 60}


# ---------------- app keys ----------------
@router.get("/app-keys")
def app_keys(actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    rows = db.scalars(select(GovernanceAppKey).where(GovernanceAppKey.tenant_id == actor.tenant_id)
                      .order_by(GovernanceAppKey.app_key)).all()
    return {"items": [G.app_key_dict(k) for k in rows], "retention_apps": RETENTION_APPS}


@router.put("/app-keys/{app_key}")
def put_app_key(app_key: str, body: AppKeyIn, actor: Actor = Depends(admin), db: Session = Depends(get_db)):
    _person(actor)
    if not app_key.replace("_", "").isalnum() or app_key != app_key.lower():
        raise G.err(422, "invalid_app_key", "App keys are lower-case letters and digits")
    k = G.set_app_key(db, actor, app_key, body.key, body.api_url, body.enabled)
    db.commit()
    return G.app_key_dict(k)

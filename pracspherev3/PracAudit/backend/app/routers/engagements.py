"""Engagements, team, independence, program tailoring, work papers, review notes, CARO, Form 3CD, findings, deliverables,
sign-off and reopen (spec 02 ENG, FND, REV, DLV; spec 05 s2-s5)."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import hashlib

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit, vault_client
from ..auth import at_least
from ..config import get_settings
from ..database import get_db, utcnow
from ..deps import Paging, as_uuid, err, iso, manager, member, owned, tenant_of, token, viewer
from ..models import (CaroResponse, Deliverable, Engagement, EngagementProcedure, EngagementStatusHistory, Finding,
                      IndependenceDeclaration, PartySnapshot, ProgramTemplate, ReviewNote, TaxAuditClause, TeamMember, User, WorkPaper,
                      WorkPaperDocument)
from ..models.engagements import (AUDIT_TYPES, DELIVERABLE_TYPES, OPINIONS, REPORT_INCLUSION, TEAM_ROLES, UDIN_DELIVERABLES)
from ..services import parties, quality, rules, staff
from ..services.seeds import CARO_CLAUSES, FORM_3CD_CLAUSES
from ..services.text import clean_html

router = APIRouter()
TYPE_CODE = {"statutory": "SA", "tax_audit": "TA", "internal": "IA", "secretarial": "SEC", "cost": "CA", "stock": "STK",
             "concurrent": "CON", "bank_branch": "BB", "other": "OTH"}
OPEN_FINDING = ("open", "management_responded", "carried_forward")


def who(u: User) -> str:
    return u.display_name or u.email


# ---------------- helpers ----------------
def eng_or_404(db: Session, eid: Any, user: User) -> Engagement:
    return owned(db, Engagement, eid, user)


def unlocked(e: Engagement) -> Engagement:
    if e.status in rules.LOCKED:
        raise err(409, "signed_off_locked", "The engagement is signed off; reopen it with a reason to change it")
    if e.status == "cancelled":
        raise err(409, "engagement_cancelled", "The engagement is cancelled")
    return e


def membership(db: Session, e: Engagement, user: User) -> TeamMember | None:
    return db.scalar(select(TeamMember).where(TeamMember.engagement_id == e.id, TeamMember.pracauth_user_id == user.pracauth_user_id))


def can_edit(db: Session, e: Engagement, user: User, need: str = "edit") -> TeamMember | None:
    """SEC-04: managers and admins may act on any engagement; members only on engagements where they are on the team with
    `edit` (or, for reviews, `review`) access."""
    tm = membership(db, e, user)
    if at_least(user.level, "manager"):
        return tm
    ok = {"edit": ("edit", "review"), "review": ("review",), "read": ("edit", "review", "read")}[need]
    if tm is None or tm.access not in ok:
        raise err(403, "not_on_team", "You are not on this engagement's team with the access this needs")
    return tm


def history(db: Session, e: Engagement, to: str, user: User | str, reason: str = "") -> None:
    db.add(EngagementStatusHistory(engagement_id=e.id, from_status=e.status, to_status=to,
                                   changed_by=user if isinstance(user, str) else who(user), reason=reason[:500]))
    e.status = to


def snap(db: Session, pid: str) -> dict | None:
    return parties.label(parties.names(db, [pid]), pid)


def eng_out(db: Session, e: Engagement, snaps: dict | None = None) -> dict:
    snaps = snaps if snaps is not None else parties.names(db, [e.party_id])
    return {"id": str(e.id), "audit_reference": e.audit_reference, "party_id": e.party_id, "party": parties.label(snaps, e.party_id),
            "audit_type": e.audit_type, "financial_year": e.financial_year, "status": e.status,
            "engagement_partner_employee_id": e.engagement_partner_employee_id, "engagement_partner_name": e.engagement_partner_name,
            "audit_manager_employee_id": e.audit_manager_employee_id, "audit_manager_name": e.audit_manager_name,
            "opinion_type": e.opinion_type, "caro_applicable": e.caro_applicable, "caro_confirmed_by": e.caro_confirmed_by,
            "tax_audit_form": e.tax_audit_form, "planned_fieldwork_start": iso(e.planned_fieldwork_start),
            "planned_completion": iso(e.planned_completion), "report_due_date": iso(e.report_due_date),
            "budget_hours": float(e.budget_hours or 0), "representation_received_on": iso(e.representation_received_on),
            "representation_document_id": e.representation_document_id, "eqcr_required": e.eqcr_required,
            "eqcr_cleared_at": iso(e.eqcr_cleared_at), "eqcr_cleared_by": e.eqcr_cleared_by, "signed_off_at": iso(e.signed_off_at),
            "signed_off_by": e.signed_off_by, "udin": e.udin, "sign_place": e.sign_place, "reopened_count": e.reopened_count,
            "carried_forward_from_id": str(e.carried_forward_from_id) if e.carried_forward_from_id else None,
            "appointment_id": str(e.appointment_id) if e.appointment_id else None, "program_version": e.program_version,
            "locked": e.status in rules.LOCKED, "created_at": iso(e.created_at), "updated_at": iso(e.updated_at)}


def new_reference(db: Session, tenant: str, audit_type: str, fy: str) -> str:
    prefix = f"{TYPE_CODE.get(audit_type, 'OTH')}/{fy}/"
    refs = db.scalars(select(Engagement.audit_reference).where(Engagement.tenant_id == tenant,
                                                               Engagement.audit_reference.like(prefix + "%"))).all()
    n = max([int(r[len(prefix):]) for r in refs if r[len(prefix):].isdigit()] or [0]) + 1
    return f"{prefix}{n:03d}"


def copy_program(db: Session, e: Engagement, template: ProgramTemplate) -> None:
    order = 0
    for a in template.areas:
        for p in a.procedures:
            db.add(EngagementProcedure(engagement_id=e.id, area_code=a.code, area_name=a.name, code=p.code, objective=p.objective,
                                       procedure_text=p.procedure_text, sa_reference=p.sa_reference, assertion=p.assertion,
                                       required_evidence=list(p.required_evidence or []), reporting_items=list(p.reporting_items or []),
                                       sampling_required=bool(p.sampling_required), sort_order=order))
            order += 1
    e.program_template_id, e.program_version = template.id, template.version


# ---------------- engagements ----------------
class EngagementIn(BaseModel):
    party_id: str
    audit_type: str
    financial_year: str
    audit_reference: str | None = Field(default=None, max_length=40)
    engagement_partner_employee_id: str = ""
    engagement_partner_name: str = ""
    audit_manager_employee_id: str = ""
    audit_manager_name: str = ""
    planned_fieldwork_start: date | None = None
    planned_completion: date | None = None
    report_due_date: date | None = None
    budget_hours: Decimal = Decimal(0)
    program_template_id: str | None = None
    appointment_id: str | None = None
    caro_applicable: bool = False
    tax_audit_form: str = ""
    eqcr_required: bool = False


class EngagementPatch(BaseModel):
    engagement_partner_employee_id: str | None = None
    engagement_partner_name: str | None = None
    audit_manager_employee_id: str | None = None
    audit_manager_name: str | None = None
    planned_fieldwork_start: date | None = None
    planned_completion: date | None = None
    report_due_date: date | None = None
    budget_hours: Decimal | None = None
    caro_applicable: bool | None = None
    tax_audit_form: str | None = None
    eqcr_required: bool | None = None
    representation_received_on: date | None = None
    representation_document_id: str | None = None
    opinion_type: str | None = None


@router.get("/engagements")
def list_engagements(user: User = Depends(viewer), db: Session = Depends(get_db), paging: Paging = Depends(),
                     status: str | None = None, audit_type: str | None = None, financial_year: str | None = None,
                     party_id: str | None = None, partner: str | None = None, q: str | None = None, overdue: bool = False):
    t = tenant_of(user)
    query = select(Engagement).where(Engagement.tenant_id == t)
    if status:
        query = query.where(Engagement.status.in_(status.split(",")))
    if audit_type:
        query = query.where(Engagement.audit_type == audit_type)
    if financial_year:
        query = query.where(Engagement.financial_year == financial_year)
    if party_id:
        query = query.where(Engagement.party_id == party_id)
    if partner:
        query = query.where(Engagement.engagement_partner_employee_id == partner)
    if q:
        query = query.where(Engagement.audit_reference.ilike(f"%{q}%"))
    if overdue:
        query = query.where(Engagement.report_due_date < rules.today_ist(),
                            Engagement.status.in_(["planning", "fieldwork", "review", "on_hold"]))
    res = paging.apply(db, query.order_by(Engagement.created_at.desc()))
    snaps = parties.names(db, [r.party_id for r in res["items"]])
    res["items"] = [eng_out(db, r, snaps) for r in res["items"]]
    return res


@router.post("/engagements", status_code=201)
def create_engagement(body: EngagementIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    t = tenant_of(user)
    if body.audit_type not in AUDIT_TYPES:
        raise err(422, "invalid_audit_type", f"Audit type must be one of {', '.join(AUDIT_TYPES)}")
    if not rules.fy_valid(body.financial_year):
        raise err(422, "invalid_financial_year", "Financial year looks like 2026-27")
    if body.tax_audit_form not in ("", "3CA", "3CB"):
        raise err(422, "invalid_form", "Tax audit form is 3CA or 3CB")
    snapp = parties.require(db, t, body.party_id, token(request))
    ref = (body.audit_reference or "").strip() or new_reference(db, t, body.audit_type, body.financial_year)
    if db.scalar(select(Engagement.id).where(Engagement.tenant_id == t, Engagement.audit_reference == ref)):
        raise err(409, "duplicate_reference", f"Audit reference {ref} is already used")
    if body.program_template_id:
        tpl = owned(db, ProgramTemplate, body.program_template_id, user)
    else:
        tpl = db.scalar(select(ProgramTemplate).where(ProgramTemplate.tenant_id == t, ProgramTemplate.audit_type == body.audit_type,
                                                      ProgramTemplate.status == "active").order_by(ProgramTemplate.version.desc()))
    pe, pn, _ = staff.employee_ref(db, body.engagement_partner_employee_id, body.engagement_partner_name, token(request), tenant_of(user))
    me, mn, _ = staff.employee_ref(db, body.audit_manager_employee_id, body.audit_manager_name, token(request), tenant_of(user))
    e = Engagement(tenant_id=t, created_by=user.pracauth_user_id, audit_reference=ref, party_id=snapp.party_id,
                   audit_type=body.audit_type, financial_year=body.financial_year, engagement_partner_employee_id=pe,
                   engagement_partner_name=pn, audit_manager_employee_id=me, audit_manager_name=mn,
                   planned_fieldwork_start=body.planned_fieldwork_start, planned_completion=body.planned_completion,
                   report_due_date=body.report_due_date, budget_hours=body.budget_hours, caro_applicable=body.caro_applicable,
                   tax_audit_form=body.tax_audit_form, eqcr_required=body.eqcr_required,
                   appointment_id=uuid.UUID(body.appointment_id) if body.appointment_id else None)
    db.add(e)
    db.flush()
    db.add(EngagementStatusHistory(engagement_id=e.id, from_status="", to_status="planning", changed_by=who(user), reason="created"))
    if tpl is not None:
        copy_program(db, e, tpl)
    # partner and manager join the team (they still declare independence themselves)
    for eid, name, role in ((pe, pn, "partner"), (me, mn, "manager")):
        if eid:
            prof = staff.lookup(db, eid, token(request), tenant_of(user)) or {}
            db.add(TeamMember(engagement_id=e.id, employee_id=eid, employee_name=name, role=role, access="review",
                              pracauth_user_id=prof.get("pracauth_user_id", "")))
    audit.record(db, actor=user, action="engagement.create", entity_type="engagement", entity_id=str(e.id), label=ref,
                 party_id=e.party_id, summary=f"{e.audit_type} {e.financial_year}", request=request)
    db.commit()
    return eng_detail(db, e, user, request)


def blockers(db: Session, e: Engagement, to: str) -> list[dict]:
    """Conditions of spec 05 s2 for moving `e` to `to`, first failing first."""
    out: list[dict] = []
    if to == "fieldwork":
        team = db.scalars(select(TeamMember).where(TeamMember.engagement_id == e.id)).all()
        roles = {m.role for m in team}
        if not {"partner", "manager"} <= roles:
            out.append({"code": "team_incomplete", "message": "The team needs an engagement partner and a manager"})
        declared = set(db.scalars(select(IndependenceDeclaration.employee_id).where(IndependenceDeclaration.engagement_id == e.id)).all())
        missing = [m.employee_name or m.employee_id for m in team if m.employee_id not in declared]
        if missing:
            out.append({"code": "independence_missing", "message": "Independence declarations missing: " + ", ".join(missing)})
    elif to == "review":
        n = db.scalar(select(func.count()).select_from(WorkPaper).where(WorkPaper.engagement_id == e.id, WorkPaper.status == "draft")) or 0
        if n:
            out.append({"code": "workpapers_not_prepared", "message": f"{n} work paper(s) are still drafts"})
    elif to == "signed_off":
        n = db.scalar(select(func.count()).select_from(WorkPaper).where(WorkPaper.engagement_id == e.id, WorkPaper.status != "cleared")) or 0
        if n:
            out.append({"code": "workpapers_not_cleared", "message": f"{n} work paper(s) are not cleared"})
        open_notes = db.scalar(select(func.count()).select_from(ReviewNote).join(WorkPaper, WorkPaper.id == ReviewNote.work_paper_id)
                               .where(WorkPaper.engagement_id == e.id, ReviewNote.status != "closed")) or 0
        if open_notes:
            out.append({"code": "open_review_notes", "message": f"{open_notes} review note(s) are not closed"})
        if not e.representation_received_on:
            out.append({"code": "representation_missing", "message": "Record the written representation letter (SA 580)"})
        if e.eqcr_required and not e.eqcr_cleared_at:
            out.append({"code": "eqcr_not_cleared", "message": "The EQCR reviewer has not cleared the engagement"})
        # gap1 P2-04: the partner signs after the quality review: review points cleared, done procedures second-reviewed
        out += [r for r in quality.review_state(db, e)["reasons"] if r["code"] != "eqcr_not_cleared"]
    elif to == "issued":
        if not db.scalar(select(Deliverable.id).where(Deliverable.engagement_id == e.id, Deliverable.status.in_(["issued", "acknowledged"]))):
            out.append({"code": "deliverable_not_issued", "message": "Issue a deliverable first"})
    elif to == "closed":
        if not db.scalar(select(Deliverable.id).where(Deliverable.engagement_id == e.id, Deliverable.status.in_(["issued", "acknowledged"]))):
            out.append({"code": "deliverable_not_issued", "message": "Issue the report deliverable first (Deliverables tab)"})
        n = db.scalar(select(func.count()).select_from(Finding).where(
            Finding.engagement_id == e.id, Finding.risk_rating == "high", Finding.status.in_(OPEN_FINDING),
            Finding.accepted_by_partner_reason == "")) or 0
        if n:
            out.append({"code": "high_risk_findings_open", "message": f"{n} high-risk finding(s) are open and not accepted by the partner"})
    return out


LIFECYCLE_STEPS = [
    ("team", "Team and independence"),
    ("programme", "Programme procedures done"),
    ("workpapers", "Work papers prepared"),
    ("review", "Work papers cleared and review notes closed"),
    ("quality_review", "Quality review cleared (review points, second review, EQCR)"),
    ("representation", "Written representation received (SA 580)"),
    ("sign_off", "Partner sign-off"),
    ("issued", "Report issued"),
    ("closed", "Engagement closed"),
]


# What a person does to complete each step (gap1 P1-05: every row of the checklist can be acted on, in any order).
STEP_ACTIONS = {"team": "open_team", "programme": "open_programme", "workpapers": "open_workpapers", "review": "open_workpapers",
                "quality_review": "open_quality_review",
                "representation": "record_representation", "sign_off": "sign_off", "issued": "open_deliverables", "closed": "close"}
NEEDS_SIGN_OFF = "Needs the partner's sign-off first (reviewer approval, maker-checker)."


def lifecycle(db: Session, e: Engagement) -> dict:
    """The engagement as a checklist (HARD RULE 3; gap1 P1-05): every step can be worked on in any order; done steps are
    green; progress is n / total. A step is locked only by its own evidence or by maker-checker, with the reason:
    sign-off needs its evidence (work papers cleared by a reviewer other than the preparer, review notes closed, the
    representation letter, EQCR); issuing and closing come after the review and open only once the partner has signed
    off; closing also needs an issued report deliverable and no open high-risk finding. Order between the other steps
    is a hint ("usually done before ..."), never a lock."""
    status = e.status
    pre = blockers(db, e, "fieldwork")
    prep = blockers(db, e, "review")
    sign = {b["code"]: b["message"] for b in blockers(db, e, "signed_off")}
    signed = status in ("signed_off", "issued", "closed")
    prog = quality.programme_progress(db, e)
    qr = quality.review_state(db, e)
    done = {
        "team": not pre,
        "programme": prog["total"] > 0 and prog["done"] == prog["total"],
        "quality_review": qr["cleared"] and prog["done"] > 0,
        "workpapers": not prep,
        "review": not ({"workpapers_not_cleared", "open_review_notes", "eqcr_not_cleared"} & set(sign)),
        "representation": bool(e.representation_received_on),
        "sign_off": signed,
        "issued": status in ("issued", "closed"),
        "closed": status == "closed",
    }
    locks: dict[str, str] = {}
    hints: dict[str, str] = {}
    if status in ("on_hold", "cancelled"):
        for c in ("sign_off", "issued", "closed"):
            locks[c] = "The engagement is on hold; resume it first." if status == "on_hold" else "The engagement is cancelled."
    elif not signed:
        if sign:
            locks["sign_off"] = "; ".join(sign.values())
        locks["issued"] = NEEDS_SIGN_OFF
        locks["closed"] = NEEDS_SIGN_OFF
    elif status != "closed":
        closing = blockers(db, e, "closed")
        if status == "signed_off" and not done["issued"]:
            hints["issued"] = "Issue the report deliverable on the Deliverables tab."
        if closing:
            locks["closed"] = "; ".join(b["message"] for b in closing)
        if not done["issued"] and not qr["cleared"]:  # gap1 P2-04: the report goes out only after the review (maker-checker)
            locks["issued"] = "Quality review not cleared: " + "; ".join(r["message"] for r in qr["reasons"])
    if pre:
        hints["team"] = "Usually done before fieldwork: " + "; ".join(b["message"] for b in pre)
    if prep:
        hints["workpapers"] = "Usually done before review: " + "; ".join(b["message"] for b in prep)
    if not done["programme"]:
        hints["programme"] = (f"{prog['done']} / {prog['total']} procedures done; each needs its own evidence (Programme tab)"
                              if prog["total"] else "No programme applied yet (Programme tab: Apply programme)")
    if not done["quality_review"]:
        hints["quality_review"] = "; ".join(r["message"] for r in qr["reasons"]) or "Mark procedures done and have them reviewed"
    if not signed and prog["total"] and prog["done"] < prog["total"]:
        hints["sign_off"] = f"{prog['total'] - prog['done']} programme procedure(s) not done yet (the partner decides)"
    steps = [{"code": c, "label": lab, "done": done[c], "locked": c in locks and not done[c],
              "lock_reason": None if done[c] else locks.get(c), "hint": hints.get(c), "action": STEP_ACTIONS[c]}
             for c, lab in LIFECYCLE_STEPS]
    return {"steps": steps, "done": sum(1 for s in steps if s["done"]), "total": len(steps)}


NEXT = {"planning": "fieldwork", "fieldwork": "review", "review": "signed_off", "signed_off": "issued", "issued": "closed"}


def eng_detail(db: Session, e: Engagement, user: User, request: Request | None = None) -> dict:
    out = eng_out(db, e)
    wp = db.execute(select(WorkPaper.status, func.count()).where(WorkPaper.engagement_id == e.id).group_by(WorkPaper.status)).all()
    out["work_paper_counts"] = {s: n for s, n in wp}
    out["open_review_notes"] = db.scalar(select(func.count()).select_from(ReviewNote).join(WorkPaper, WorkPaper.id == ReviewNote.work_paper_id)
                                         .where(WorkPaper.engagement_id == e.id, ReviewNote.status != "closed")) or 0
    out["open_findings"] = db.scalar(select(func.count()).select_from(Finding).where(Finding.engagement_id == e.id,
                                                                                      Finding.status.in_(OPEN_FINDING))) or 0
    nxt = NEXT.get(e.status)
    out["next_status"] = nxt
    out["next_blockers"] = blockers(db, e, nxt) if nxt else []
    out["lifecycle"] = lifecycle(db, e)
    tm = membership(db, e, user)
    out["my_role"] = tm.role if tm else None
    out["my_access"] = tm.access if tm else None
    actual = staff.timesheet_hours(e.audit_reference, token(request) if request else None)
    out["actual_hours"] = float(actual) if actual is not None else None
    out["history"] = [{"from": h.from_status, "to": h.to_status, "by": h.changed_by, "at": iso(h.changed_at), "reason": h.reason}
                      for h in db.scalars(select(EngagementStatusHistory).where(EngagementStatusHistory.engagement_id == e.id)
                                          .order_by(EngagementStatusHistory.changed_at)).all()]
    return out


@router.get("/engagements/{eid}")
def get_engagement(eid: str, request: Request, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    parties.refresh_if_stale(db, e.tenant_id, e.party_id, token(request))
    db.commit()
    return eng_detail(db, e, user, request)


@router.patch("/engagements/{eid}")
def patch_engagement(eid: str, body: EngagementPatch, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    data = body.model_dump(exclude_unset=True)
    if "opinion_type" in data and data["opinion_type"] not in OPINIONS + [""]:
        raise err(422, "invalid_opinion", f"Opinion is one of {', '.join(OPINIONS)}")
    if "tax_audit_form" in data and data["tax_audit_form"] not in ("", "3CA", "3CB"):
        raise err(422, "invalid_form", "Tax audit form is 3CA or 3CB")
    for role in ("engagement_partner", "audit_manager"):
        if f"{role}_employee_id" in data:
            i, n, _ = staff.employee_ref(db, data.pop(f"{role}_employee_id"), data.pop(f"{role}_name", None), token(request), tenant_of(user))
            setattr(e, f"{role}_employee_id", i)
            setattr(e, f"{role}_name", n)
    if data.get("caro_applicable") is not None and data["caro_applicable"] != e.caro_applicable:
        e.caro_confirmed_by = who(user)  # ENG-09 / spec 05 s5: a partner or manager confirms the suggestion
    for k, v in data.items():
        setattr(e, k, v)
    audit.record(db, actor=user, action="engagement.update", entity_type="engagement", entity_id=str(e.id), label=e.audit_reference,
                 party_id=e.party_id, summary=", ".join(sorted(body.model_dump(exclude_unset=True))), request=request)
    db.commit()
    return eng_detail(db, e, user, request)


class TransitionIn(BaseModel):
    to_status: str
    reason: str = Field(default="", max_length=500)


@router.post("/engagements/{eid}/transition")
def transition(eid: str, body: TransitionIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    to = body.to_status
    if to == "signed_off":
        raise err(409, "use_signoff", "Sign off with the sign-off action (opinion, UDIN, place)")
    if not rules.transition_allowed(e.status, to):
        raise err(409, "invalid_transition", f"Cannot move from {e.status} to {to}")
    if to in ("on_hold", "cancelled") and not body.reason.strip():
        raise err(422, "reason_required", "Give a reason")
    if to not in rules.HINT_ONLY:  # fieldwork / review: hints only (HARD RULE 3); the other steps are evidence locks
        b = blockers(db, e, to)
        if b:
            raise err(409, b[0]["code"], b[0]["message"], blockers=b)
    frm = e.status
    history(db, e, to, user, body.reason)
    audit.record(db, actor=user, action="engagement.status_change", entity_type="engagement", entity_id=str(e.id),
                 label=e.audit_reference, party_id=e.party_id, summary=f"{frm} -> {to}" + (f": {body.reason}" if body.reason else ""),
                 metadata={"from": frm, "to": to}, request=request)
    db.commit()
    return eng_detail(db, e, user, request)


class SignoffIn(BaseModel):
    opinion_type: str
    udin: str
    sign_place: str = Field(min_length=2, max_length=100)


def is_partner(db: Session, e: Engagement, user: User) -> bool:
    tm = membership(db, e, user)
    return (tm is not None and tm.role == "partner") or user.level == "admin"


@router.post("/engagements/{eid}/signoff")
def signoff(eid: str, body: SignoffIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    """REV-01..03, spec 05 s2: atomic; checks, then writes the sign-off, locks the work papers, audits and emits."""
    e = eng_or_404(db, eid, user)
    if e.status not in rules.WORKING:  # gap1 P1-05: from planning, fieldwork or review alike (HARD RULE 3)
        raise err(409, "invalid_transition", f"The engagement is {e.status}; sign-off is possible while it is being worked on")
    if not is_partner(db, e, user):
        raise err(403, "not_partner", "Only the engagement partner (or an admin) signs off")
    if body.opinion_type not in OPINIONS:
        raise err(422, "opinion_missing", f"Choose the opinion: {', '.join(OPINIONS)}")
    udin = body.udin.strip().upper()
    if not rules.udin_valid(udin):
        raise err(422, "invalid_udin", "UDIN is 18 characters: YY + 6-digit membership number + 10 letters/digits")
    b = blockers(db, e, "signed_off")
    if b:
        raise err(409, b[0]["code"], b[0]["message"], blockers=b)
    partner = staff.lookup(db, e.engagement_partner_employee_id, token(request), tenant_of(user)) or {}
    mno = str(partner.get("icai_membership_no") or "").strip()
    if mno.isdigit() and udin[2:8] != mno.zfill(6):
        raise err(422, "udin_membership_mismatch", f"The UDIN does not carry the partner's membership number {mno}")
    e.opinion_type, e.udin, e.sign_place = body.opinion_type, udin, body.sign_place.strip()
    e.signed_off_at, e.signed_off_by = utcnow(), who(user)
    history(db, e, "signed_off", user, f"opinion {body.opinion_type}")
    audit.record(db, actor=user, action="engagement.signoff", entity_type="engagement", entity_id=str(e.id), label=e.audit_reference,
                 party_id=e.party_id, summary=f"Signed off: {body.opinion_type} opinion at {e.sign_place}",
                 metadata={"opinion": body.opinion_type}, request=request)  # no UDIN in events or logs (NFR-09)
    db.commit()
    return eng_detail(db, e, user, request)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/engagements/{eid}/reopen")
def reopen(eid: str, body: ReasonIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    if e.status not in ("signed_off", "issued"):
        raise err(409, "invalid_transition", "Only a signed-off or issued engagement can be reopened")
    e.reopened_count += 1
    e.signed_off_at = None
    history(db, e, "review", user, body.reason)
    audit.record(db, actor=user, action="engagement.reopen", entity_type="engagement", entity_id=str(e.id), label=e.audit_reference,
                 party_id=e.party_id, summary=f"Reopened: {body.reason}", request=request)
    db.commit()
    return eng_detail(db, e, user, request)


@router.post("/engagements/{eid}/eqcr-clear")
def eqcr_clear(eid: str, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    tm = membership(db, e, user)
    if not e.eqcr_required:
        raise err(409, "eqcr_not_required", "EQCR is not required for this engagement")
    if not ((tm and tm.role == "eqcr") or user.level == "admin"):
        raise err(403, "not_eqcr", "Only the EQCR reviewer clears the engagement")
    # gap1 P2-04 maker-checker: the engagement quality review is independent of the engagement partner
    if tm and (tm.role == "partner" or (e.engagement_partner_employee_id and tm.employee_id == e.engagement_partner_employee_id)):
        raise err(409, "eqcr_is_partner", "The engagement partner cannot clear their own engagement quality review")
    e.eqcr_cleared_at, e.eqcr_cleared_by = utcnow(), who(user)
    audit.record(db, actor=user, action="engagement.eqcr_clear", entity_type="engagement", entity_id=str(e.id),
                 label=e.audit_reference, party_id=e.party_id, request=request)
    db.commit()
    return eng_detail(db, e, user, request)


@router.post("/engagements/{eid}/carry-forward", status_code=201)
def carry_forward(eid: str, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    """ENG-07: next financial year's engagement with the program, permanent-file work papers and open findings."""
    old = eng_or_404(db, eid, user)
    t = tenant_of(user)
    fy = rules.next_fy(old.financial_year)
    if db.scalar(select(Engagement.id).where(Engagement.tenant_id == t, Engagement.party_id == old.party_id,
                                             Engagement.audit_type == old.audit_type, Engagement.financial_year == fy,
                                             Engagement.status != "cancelled")):
        raise err(409, "already_exists", f"An engagement for {fy} already exists")
    e = Engagement(tenant_id=t, created_by=user.pracauth_user_id, audit_reference=new_reference(db, t, old.audit_type, fy),
                   party_id=old.party_id, audit_type=old.audit_type, financial_year=fy,
                   engagement_partner_employee_id=old.engagement_partner_employee_id, engagement_partner_name=old.engagement_partner_name,
                   audit_manager_employee_id=old.audit_manager_employee_id, audit_manager_name=old.audit_manager_name,
                   budget_hours=old.budget_hours, caro_applicable=old.caro_applicable, tax_audit_form=old.tax_audit_form,
                   eqcr_required=old.eqcr_required, carried_forward_from_id=old.id, appointment_id=old.appointment_id,
                   program_template_id=old.program_template_id, program_version=old.program_version)
    db.add(e)
    db.flush()
    db.add(EngagementStatusHistory(engagement_id=e.id, from_status="", to_status="planning", changed_by=who(user),
                                   reason=f"carried forward from {old.audit_reference}"))
    proc_map: dict[uuid.UUID, uuid.UUID] = {}
    for p in db.scalars(select(EngagementProcedure).where(EngagementProcedure.engagement_id == old.id,
                                                          EngagementProcedure.removed.is_(False))).all():
        np = EngagementProcedure(engagement_id=e.id, area_code=p.area_code, area_name=p.area_name, code=p.code, objective=p.objective,
                                 procedure_text=p.procedure_text, sa_reference=p.sa_reference, assertion=p.assertion, sort_order=p.sort_order)
        db.add(np)
        db.flush()
        proc_map[p.id] = np.id
    for m in db.scalars(select(TeamMember).where(TeamMember.engagement_id == old.id, TeamMember.role.in_(["partner", "manager"]))).all():
        db.add(TeamMember(engagement_id=e.id, employee_id=m.employee_id, employee_name=m.employee_name, role=m.role, access=m.access,
                          pracauth_user_id=m.pracauth_user_id))
    for w in db.scalars(select(WorkPaper).where(WorkPaper.engagement_id == old.id, WorkPaper.permanent_file.is_(True))).all():
        nw = WorkPaper(engagement_id=e.id, procedure_id=proc_map.get(w.procedure_id) if w.procedure_id else None, ref_code=w.ref_code,
                       title=w.title, conclusion="", permanent_file=True)
        for d in w.documents:
            nw.documents.append(WorkPaperDocument(vault_document_id=d.vault_document_id, evidence_role=d.evidence_role, title=d.title))
        db.add(nw)
    n = 0
    for f in db.scalars(select(Finding).where(Finding.engagement_id == old.id, Finding.status.in_(OPEN_FINDING))
                        .order_by(Finding.finding_number)).all():
        n += 1
        db.add(Finding(engagement_id=e.id, finding_number=n, title=f.title, condition=f.condition, criteria=f.criteria, cause=f.cause,
                       effect=f.effect, recommendation=f.recommendation, risk_rating=f.risk_rating,
                       management_response=f.management_response, owner_name=f.owner_name, target_date=f.target_date,
                       status="open", report_inclusion=f.report_inclusion, carried_forward_from_id=f.id))
        if old.status not in rules.LOCKED:
            f.status = "carried_forward"
    audit.record(db, actor=user, action="engagement.carry_forward", entity_type="engagement", entity_id=str(e.id),
                 label=e.audit_reference, party_id=e.party_id, summary=f"From {old.audit_reference}; {n} open finding(s)", request=request)
    db.commit()
    return eng_detail(db, e, user, request)


# ---------------- team and independence ----------------
class TeamIn(BaseModel):
    employee_id: str
    employee_name: str = ""
    role: str
    assigned_areas: list[str] = []
    access: str = "edit"


def team_out(db: Session, e: Engagement) -> list[dict]:
    decl = {d.employee_id: d for d in db.scalars(select(IndependenceDeclaration).where(IndependenceDeclaration.engagement_id == e.id)).all()}
    return [{"id": str(m.id), "employee_id": m.employee_id, "employee_name": m.employee_name, "role": m.role,
             "assigned_areas": m.assigned_areas, "access": m.access, "linked": bool(m.pracauth_user_id),
             "independence": ({"declared_at": iso(decl[m.employee_id].declared_at), "conflicts_disclosed": decl[m.employee_id].conflicts_disclosed}
                              if m.employee_id in decl else None)}
            for m in db.scalars(select(TeamMember).where(TeamMember.engagement_id == e.id).order_by(TeamMember.role)).all()]


@router.get("/engagements/{eid}/team")
def get_team(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    return {"items": team_out(db, eng_or_404(db, eid, user))}


@router.put("/engagements/{eid}/team")
def put_team(eid: str, body: list[TeamIn], request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    if len({m.employee_id for m in body}) != len(body):
        raise err(422, "duplicate_member", "A person can be on the team once")
    for m in body:
        if m.role not in TEAM_ROLES or m.access not in ("edit", "review", "read"):
            raise err(422, "invalid_role", f"Role is one of {', '.join(TEAM_ROLES)}; access is edit, review or read")
    existing = {m.employee_id: m for m in db.scalars(select(TeamMember).where(TeamMember.engagement_id == e.id)).all()}
    keep = set()
    for m in body:
        eid_, name, pa = staff.employee_ref(db, m.employee_id, m.employee_name, token(request), tenant_of(user))
        row = existing.get(eid_) or TeamMember(engagement_id=e.id, employee_id=eid_)
        row.employee_name, row.role, row.assigned_areas, row.access = name, m.role, m.assigned_areas, m.access
        row.pracauth_user_id = pa or row.pracauth_user_id or ""
        db.add(row)
        keep.add(eid_)
        if m.role == "partner":
            e.engagement_partner_employee_id, e.engagement_partner_name = eid_, name
        if m.role == "manager" and not e.audit_manager_employee_id:
            e.audit_manager_employee_id, e.audit_manager_name = eid_, name
    for k, row in existing.items():
        if k not in keep:
            db.delete(row)
    audit.record(db, actor=user, action="engagement.team", entity_type="engagement", entity_id=str(e.id), label=e.audit_reference,
                 party_id=e.party_id, summary=f"{len(body)} member(s)", request=request)
    db.commit()
    return {"items": team_out(db, e)}


class IndependenceIn(BaseModel):
    employee_id: str | None = None  # managers may record for someone (signed paper declaration)
    conflicts_disclosed: str = Field(default="", max_length=4000)
    declaration_text_version: str = "v1"


@router.post("/engagements/{eid}/independence", status_code=201)
def declare(eid: str, body: IndependenceIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    if body.employee_id and body.employee_id != (membership(db, e, user).employee_id if membership(db, e, user) else None):
        if not at_least(user.level, "manager"):
            raise err(403, "self_only", "Declare for yourself; a manager can record a paper declaration for others")
        tm = db.scalar(select(TeamMember).where(TeamMember.engagement_id == e.id, TeamMember.employee_id == body.employee_id))
    else:
        tm = membership(db, e, user)
    if tm is None:
        raise err(403, "not_on_team", "Only team members declare independence for this engagement")
    if db.scalar(select(IndependenceDeclaration.id).where(IndependenceDeclaration.engagement_id == e.id,
                                                          IndependenceDeclaration.employee_id == tm.employee_id)):
        raise err(409, "already_declared", "Already declared")
    db.add(IndependenceDeclaration(engagement_id=e.id, employee_id=tm.employee_id, conflicts_disclosed=body.conflicts_disclosed,
                                   declaration_text_version=body.declaration_text_version, recorded_by=who(user)))
    audit.record(db, actor=user, action="engagement.independence", entity_type="engagement", entity_id=str(e.id),
                 label=e.audit_reference, party_id=e.party_id, summary=f"Independence declared by {tm.employee_name}", request=request)
    db.commit()
    return {"items": team_out(db, e)}


# ---------------- procedures (program tailoring) ----------------
def proc_out(p: EngagementProcedure, db: Session | None = None) -> dict:
    d = {"id": str(p.id), "area_code": p.area_code, "area_name": p.area_name, "code": p.code, "objective": p.objective,
         "procedure_text": p.procedure_text, "sa_reference": p.sa_reference, "assertion": p.assertion, "sort_order": p.sort_order,
         "removed": p.removed, "required_evidence": p.required_evidence or [], "reporting_items": p.reporting_items or [],
         "sampling_required": p.sampling_required, "status": p.status, "conclusion": p.conclusion, "done_by": p.done_by,
         "done_by_user_id": p.done_by_user_id,
         "done_at": iso(p.done_at), "reviewed_by": p.reviewed_by, "reviewed_at": iso(p.reviewed_at)}
    if db is not None:  # gap1 P2-04: the procedure as a checklist row, with its own evidence lock
        ev = quality.evidence_state(db, p)
        d["evidence"] = ev
        d["done"] = p.status == "done"
        d["locked"] = p.status != "done" and bool(ev["missing"])
        d["lock_reason"] = ("Needs " + ", ".join(ev["missing"])) if d["locked"] else None
    return d


@router.get("/engagements/{eid}/procedures")
def get_procedures(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    items = [proc_out(p, db) for p in db.scalars(select(EngagementProcedure).where(EngagementProcedure.engagement_id == e.id)
                                                 .order_by(EngagementProcedure.sort_order)).all()]
    prog = quality.programme_progress(db, e)
    return {"items": items, "done": prog["done"], "reviewed": prog["reviewed"], "total": prog["total"]}


class ProcedureIn(BaseModel):
    id: str | None = None
    area_code: str = Field(min_length=1, max_length=20)
    area_name: str = ""
    code: str = Field(min_length=1, max_length=20)
    objective: str = ""
    procedure_text: str = ""
    sa_reference: str = ""
    assertion: str = ""
    removed: bool = False
    required_evidence: list[str] | None = None
    reporting_items: list[str] | None = None
    sampling_required: bool | None = None


@router.patch("/engagements/{eid}/procedures")
def tailor(eid: str, body: list[ProcedureIn], request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    top = db.scalar(select(func.max(EngagementProcedure.sort_order)).where(EngagementProcedure.engagement_id == e.id)) or 0
    for p in body:
        if p.id:
            row = db.get(EngagementProcedure, uuid.UUID(p.id))
            if row is None or row.engagement_id != e.id:
                raise err(404, "not_found", "Procedure not found")
        else:
            top += 1
            row = EngagementProcedure(engagement_id=e.id, sort_order=top)
            db.add(row)
        for k in ("area_code", "area_name", "code", "objective", "procedure_text", "sa_reference", "assertion", "removed"):
            setattr(row, k, getattr(p, k))
        for k in ("required_evidence", "reporting_items", "sampling_required"):
            if getattr(p, k) is not None:
                setattr(row, k, getattr(p, k))
    audit.record(db, actor=user, action="engagement.program_tailor", entity_type="engagement", entity_id=str(e.id),
                 label=e.audit_reference, party_id=e.party_id, summary=f"{len(body)} procedure change(s)", request=request)
    db.commit()
    return get_procedures(eid, user, db)


# ---------------- work papers ----------------
def wp_out(db: Session, w: WorkPaper, notes: bool = False) -> dict:
    d = {"id": str(w.id), "engagement_id": str(w.engagement_id), "procedure_id": str(w.procedure_id) if w.procedure_id else None,
         "ref_code": w.ref_code, "title": w.title, "status": w.status, "conclusion": w.conclusion,
         "preparer_employee_id": w.preparer_employee_id, "preparer_name": w.preparer_name, "prepared_at": iso(w.prepared_at),
         "reviewer_employee_id": w.reviewer_employee_id, "reviewer_name": w.reviewer_name, "reviewed_at": iso(w.reviewed_at),
         "xref_ids": w.xref_ids, "permanent_file": w.permanent_file, "updated_at": iso(w.updated_at),
         "documents": [{"id": str(x.id), "vault_document_id": x.vault_document_id, "evidence_role": x.evidence_role, "title": x.title}
                       for x in w.documents]}
    open_notes = db.scalar(select(func.count()).select_from(ReviewNote).where(ReviewNote.work_paper_id == w.id, ReviewNote.status != "closed")) or 0
    d["open_review_notes"] = open_notes
    if notes:
        d["review_notes"] = [note_out(n) for n in db.scalars(select(ReviewNote).where(ReviewNote.work_paper_id == w.id)
                                                             .order_by(ReviewNote.raised_at)).all()]
    return d


def note_out(n: ReviewNote) -> dict:
    return {"id": str(n.id), "work_paper_id": str(n.work_paper_id), "text": n.text, "status": n.status, "raised_by": n.raised_by,
            "raised_at": iso(n.raised_at), "cleared_by": n.cleared_by, "cleared_at": iso(n.cleared_at), "clearance_text": n.clearance_text,
            "closed_by": n.closed_by, "closed_at": iso(n.closed_at)}


def wp_or_404(db: Session, wid: str, user: User) -> tuple[WorkPaper, Engagement]:
    w = db.get(WorkPaper, as_uuid(wid))
    if w is None:
        raise err(404, "not_found", "Not found")
    return w, eng_or_404(db, w.engagement_id, user)


@router.get("/engagements/{eid}/workpapers")
def list_wps(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    return {"items": [wp_out(db, w) for w in db.scalars(select(WorkPaper).where(WorkPaper.engagement_id == e.id)
                                                        .order_by(WorkPaper.ref_code)).all()]}


class WorkPaperIn(BaseModel):
    ref_code: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=2, max_length=200)
    procedure_id: str | None = None
    conclusion: str = ""
    permanent_file: bool = False
    xref_ids: list[str] = []


@router.post("/engagements/{eid}/workpapers", status_code=201)
def create_wp(eid: str, body: WorkPaperIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    can_edit(db, e, user)
    if body.procedure_id:
        p = db.get(EngagementProcedure, uuid.UUID(body.procedure_id))
        if p is None or p.engagement_id != e.id:
            raise err(422, "unknown_procedure", "That procedure is not part of this engagement")
    w = WorkPaper(engagement_id=e.id, procedure_id=uuid.UUID(body.procedure_id) if body.procedure_id else None, ref_code=body.ref_code,
                  title=body.title, conclusion=clean_html(body.conclusion), permanent_file=body.permanent_file, xref_ids=body.xref_ids)
    db.add(w)
    db.flush()
    audit.record(db, actor=user, action="workpaper.create", entity_type="work_paper", entity_id=str(w.id), label=f"{w.ref_code} {w.title}",
                 party_id=e.party_id, request=request)
    db.commit()
    return wp_out(db, w, notes=True)


@router.get("/workpapers/{wid}")
def get_wp(wid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    w, _ = wp_or_404(db, wid, user)
    return wp_out(db, w, notes=True)


class WorkPaperPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    ref_code: str | None = Field(default=None, max_length=20)
    conclusion: str | None = None
    status: str | None = None
    permanent_file: bool | None = None
    xref_ids: list[str] | None = None


@router.patch("/workpapers/{wid}")
def patch_wp(wid: str, body: WorkPaperPatch, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    """ENG-05: draft -> prepared (preparer) -> reviewed (reviewer, not the preparer) -> cleared (no open review notes)."""
    w, e = wp_or_404(db, wid, user)
    unlocked(e)
    tm = can_edit(db, e, user, "edit")
    me_id = tm.employee_id if tm else staff.employee_for_user(user)
    me_name = (tm.employee_name if tm else "") or who(user)
    for k in ("title", "ref_code", "permanent_file", "xref_ids"):
        v = getattr(body, k)
        if v is not None:
            setattr(w, k, v)
    if body.conclusion is not None:
        w.conclusion = clean_html(body.conclusion)
    action = "workpaper.update"
    if body.status and body.status != w.status:
        to = body.status
        if to == "prepared":
            w.preparer_employee_id, w.preparer_name, w.prepared_at = me_id, me_name, utcnow()
        elif to in ("reviewed", "cleared"):
            can_edit(db, e, user, "review")
            if w.status == "draft":
                raise err(409, "not_prepared", "Mark the work paper prepared first")
            if to == "reviewed" and w.preparer_employee_id == me_id:
                raise err(409, "self_review", "The preparer cannot review their own work paper")
            if to == "cleared":
                if db.scalar(select(ReviewNote.id).where(ReviewNote.work_paper_id == w.id, ReviewNote.status != "closed")):
                    raise err(409, "open_review_notes", "Close the review notes first")
            if to == "reviewed" or not w.reviewer_employee_id:
                w.reviewer_employee_id, w.reviewer_name, w.reviewed_at = me_id, me_name, utcnow()
            action = "workpaper.review"
        elif to != "draft":
            raise err(422, "invalid_status", "Status is draft, prepared, reviewed or cleared")
        w.status = to
    audit.record(db, actor=user, action=action, entity_type="work_paper", entity_id=str(w.id), label=f"{w.ref_code} {w.title}",
                 party_id=e.party_id, summary=f"status {w.status}", request=request)
    db.commit()
    return wp_out(db, w, notes=True)


class WpDocIn(BaseModel):
    vault_document_id: str = Field(min_length=1, max_length=64)
    evidence_role: str = "working"
    title: str = ""


@router.post("/workpapers/{wid}/documents", status_code=201)
def add_wp_doc(wid: str, body: WpDocIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    w, e = wp_or_404(db, wid, user)
    unlocked(e)
    can_edit(db, e, user)
    if body.evidence_role not in ("source", "working", "conclusion"):
        raise err(422, "invalid_role", "Evidence role is source, working or conclusion")
    w.documents.append(WorkPaperDocument(vault_document_id=body.vault_document_id, evidence_role=body.evidence_role, title=body.title))
    audit.record(db, actor=user, action="workpaper.document_add", entity_type="work_paper", entity_id=str(w.id), label=w.ref_code,
                 party_id=e.party_id, request=request)
    db.commit()
    return wp_out(db, w, notes=True)


@router.delete("/workpapers/{wid}/documents/{doc_id}")
def del_wp_doc(wid: str, doc_id: str, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    w, e = wp_or_404(db, wid, user)
    unlocked(e)
    can_edit(db, e, user)
    d = next((x for x in w.documents if str(x.id) == doc_id), None)
    if d is None:
        raise err(404, "not_found", "Not found")
    w.documents.remove(d)
    audit.record(db, actor=user, action="workpaper.document_remove", entity_type="work_paper", entity_id=str(w.id), label=w.ref_code,
                 party_id=e.party_id, request=request)
    db.commit()
    return wp_out(db, w, notes=True)


class NoteIn(BaseModel):
    text: str = Field(min_length=2, max_length=4000)


@router.get("/workpapers/{wid}/review-notes")
def list_notes(wid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    w, _ = wp_or_404(db, wid, user)
    return {"items": wp_out(db, w, notes=True)["review_notes"]}


@router.post("/workpapers/{wid}/review-notes", status_code=201)
def raise_note(wid: str, body: NoteIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    w, e = wp_or_404(db, wid, user)
    unlocked(e)
    can_edit(db, e, user, "review")
    n = ReviewNote(work_paper_id=w.id, raised_by=who(user), text=body.text)
    db.add(n)
    if w.status == "cleared":
        w.status = "reviewed"
    db.flush()
    audit.record(db, actor=user, action="review_note.raise", entity_type="review_note", entity_id=str(n.id), label=w.ref_code,
                 party_id=e.party_id, request=request)
    db.commit()
    return note_out(n)


def note_or_404(db: Session, nid: str, user: User) -> tuple[ReviewNote, WorkPaper, Engagement]:
    n = db.get(ReviewNote, as_uuid(nid))
    if n is None:
        raise err(404, "not_found", "Not found")
    w, e = wp_or_404(db, str(n.work_paper_id), user)
    return n, w, e


class ClearIn(BaseModel):
    text: str = Field(default="", max_length=4000)


@router.post("/review-notes/{nid}/clear")
def clear_note(nid: str, body: ClearIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    n, w, e = note_or_404(db, nid, user)
    unlocked(e)
    can_edit(db, e, user)
    if n.status != "open":
        raise err(409, "not_open", "Only an open note can be cleared")
    n.status, n.cleared_by, n.cleared_at, n.clearance_text = "cleared", who(user), utcnow(), body.text
    audit.record(db, actor=user, action="review_note.clear", entity_type="review_note", entity_id=str(n.id), label=w.ref_code,
                 party_id=e.party_id, request=request)
    db.commit()
    return note_out(n)


@router.post("/review-notes/{nid}/close")
def close_note(nid: str, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    n, w, e = note_or_404(db, nid, user)
    unlocked(e)
    if n.status != "cleared":
        raise err(409, "not_cleared", "The preparer clears the note before the reviewer closes it")
    n.status, n.closed_by, n.closed_at = "closed", who(user), utcnow()
    audit.record(db, actor=user, action="review_note.close", entity_type="review_note", entity_id=str(n.id), label=w.ref_code,
                 party_id=e.party_id, request=request)
    db.commit()
    return note_out(n)


# ---------------- CARO 2020 and Form 3CD ----------------
@router.get("/engagements/{eid}/caro")
def get_caro(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    have = {c.clause for c in db.scalars(select(CaroResponse).where(CaroResponse.engagement_id == e.id)).all()}
    if e.caro_applicable and e.status not in rules.LOCKED and len(have) < len(CARO_CLAUSES):
        for clause, title in CARO_CLAUSES:
            if clause not in have:
                db.add(CaroResponse(engagement_id=e.id, clause=clause, title=title))
        db.commit()
    order = {c: i for i, (c, _) in enumerate(CARO_CLAUSES)}
    rows = sorted(db.scalars(select(CaroResponse).where(CaroResponse.engagement_id == e.id)).all(), key=lambda r: order.get(r.clause, 99))
    snapp = db.get(PartySnapshot, e.party_id)
    return {"caro_applicable": e.caro_applicable, "confirmed_by": e.caro_confirmed_by,
            "suggestion": rules.caro_suggestion(snapp.attrs if snapp else None),
            "items": [{"clause": r.clause, "title": r.title, "applicability": r.applicability, "response": r.response, "remark": r.remark,
                       "work_paper_id": str(r.work_paper_id) if r.work_paper_id else None} for r in rows]}


class CaroIn(BaseModel):
    clause: str
    applicability: str = "applicable"
    response: str = ""
    remark: str = ""
    work_paper_id: str | None = None


@router.put("/engagements/{eid}/caro")
def put_caro(eid: str, body: list[CaroIn], request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    can_edit(db, e, user)
    if not e.caro_applicable:
        raise err(409, "caro_not_applicable", "CARO is not marked applicable for this engagement")
    rows = {c.clause: c for c in db.scalars(select(CaroResponse).where(CaroResponse.engagement_id == e.id)).all()}
    titles = dict(CARO_CLAUSES)
    for c in body:
        if c.clause not in titles:
            raise err(422, "unknown_clause", f"Unknown CARO clause {c.clause}")
        if c.applicability not in ("applicable", "not_applicable", "not_applicable_by_exemption"):
            raise err(422, "invalid_applicability", "Applicability is applicable, not_applicable or not_applicable_by_exemption")
        r = rows.get(c.clause) or CaroResponse(engagement_id=e.id, clause=c.clause, title=titles[c.clause])
        r.applicability, r.response, r.remark = c.applicability, c.response, c.remark
        r.work_paper_id = uuid.UUID(c.work_paper_id) if c.work_paper_id else None
        db.add(r)
    audit.record(db, actor=user, action="engagement.caro", entity_type="engagement", entity_id=str(e.id), label=e.audit_reference,
                 party_id=e.party_id, summary=f"{len(body)} clause(s)", request=request)
    db.commit()
    return get_caro(eid, user, db)


@router.get("/engagements/{eid}/form-3cd")
def get_3cd(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    if e.audit_type != "tax_audit":
        raise err(409, "not_tax_audit", "Form 3CD applies to tax audits")
    have = {c.form_3cd_clause for c in db.scalars(select(TaxAuditClause).where(TaxAuditClause.engagement_id == e.id)).all()}
    if e.status not in rules.LOCKED and len(have) < len(FORM_3CD_CLAUSES):
        for clause, title in FORM_3CD_CLAUSES:
            if clause not in have:
                db.add(TaxAuditClause(engagement_id=e.id, form_3cd_clause=clause, title=title))
        db.commit()
    order = {c: i for i, (c, _) in enumerate(FORM_3CD_CLAUSES)}
    rows = sorted(db.scalars(select(TaxAuditClause).where(TaxAuditClause.engagement_id == e.id)).all(),
                  key=lambda r: order.get(r.form_3cd_clause, 99))
    return {"tax_audit_form": e.tax_audit_form, "items": [{"clause": r.form_3cd_clause, "title": r.title, "status": r.status,
                                                           "reporting_text": r.reporting_text,
                                                           "work_paper_id": str(r.work_paper_id) if r.work_paper_id else None} for r in rows]}


class Form3cdIn(BaseModel):
    clause: str
    status: str = "pending"
    reporting_text: str = ""
    work_paper_id: str | None = None


@router.put("/engagements/{eid}/form-3cd")
def put_3cd(eid: str, body: list[Form3cdIn], request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    can_edit(db, e, user)
    if e.audit_type != "tax_audit":
        raise err(409, "not_tax_audit", "Form 3CD applies to tax audits")
    rows = {c.form_3cd_clause: c for c in db.scalars(select(TaxAuditClause).where(TaxAuditClause.engagement_id == e.id)).all()}
    titles = dict(FORM_3CD_CLAUSES)
    for c in body:
        if c.clause not in titles or c.status not in ("pending", "done", "not_applicable"):
            raise err(422, "invalid_clause", f"Unknown clause or status for {c.clause}")
        r = rows.get(c.clause) or TaxAuditClause(engagement_id=e.id, form_3cd_clause=c.clause, title=titles[c.clause])
        r.status, r.reporting_text = c.status, c.reporting_text
        r.work_paper_id = uuid.UUID(c.work_paper_id) if c.work_paper_id else None
        db.add(r)
    audit.record(db, actor=user, action="engagement.form_3cd", entity_type="engagement", entity_id=str(e.id), label=e.audit_reference,
                 party_id=e.party_id, summary=f"{len(body)} clause(s)", request=request)
    db.commit()
    return get_3cd(eid, user, db)


# ---------------- findings ----------------
def finding_out(f: Finding) -> dict:
    return {"id": str(f.id), "engagement_id": str(f.engagement_id), "work_paper_id": str(f.work_paper_id) if f.work_paper_id else None,
            "finding_number": f.finding_number, "title": f.title, "condition": f.condition, "criteria": f.criteria, "cause": f.cause,
            "effect": f.effect, "recommendation": f.recommendation, "risk_rating": f.risk_rating,
            "management_response": f.management_response, "owner_name": f.owner_name, "target_date": iso(f.target_date),
            "status": f.status, "report_inclusion": f.report_inclusion, "accepted_by_partner": f.accepted_by_partner,
            "accepted_by_partner_reason": f.accepted_by_partner_reason,
            "carried_forward_from_id": str(f.carried_forward_from_id) if f.carried_forward_from_id else None,
            "created_at": iso(f.created_at)}


class FindingIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    work_paper_id: str | None = None
    condition: str = ""
    criteria: str = ""
    cause: str = ""
    effect: str = ""
    recommendation: str = ""
    risk_rating: str = "medium"
    management_response: str = ""
    owner_name: str = ""
    target_date: date | None = None
    status: str = "open"
    report_inclusion: str = "none"


def _check_finding(d: dict) -> None:
    if d.get("risk_rating", "medium") not in ("low", "medium", "high"):
        raise err(422, "invalid_rating", "Risk rating is low, medium or high")
    if d.get("status", "open") not in ("open", "management_responded", "resolved", "closed", "carried_forward"):
        raise err(422, "invalid_status", "Unknown finding status")
    if d.get("report_inclusion", "none") not in REPORT_INCLUSION:
        raise err(422, "invalid_inclusion", f"Report inclusion is one of {', '.join(REPORT_INCLUSION)}")


@router.get("/engagements/{eid}/findings")
def list_findings(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    return {"items": [finding_out(f) for f in db.scalars(select(Finding).where(Finding.engagement_id == e.id)
                                                          .order_by(Finding.finding_number)).all()]}


@router.post("/engagements/{eid}/findings", status_code=201)
def create_finding(eid: str, body: FindingIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    e = unlocked(eng_or_404(db, eid, user))
    can_edit(db, e, user)
    d = body.model_dump()
    _check_finding(d)
    n = (db.scalar(select(func.max(Finding.finding_number)).where(Finding.engagement_id == e.id)) or 0) + 1
    f = Finding(engagement_id=e.id, finding_number=n, **{**d, "work_paper_id": uuid.UUID(d["work_paper_id"]) if d["work_paper_id"] else None})
    db.add(f)
    db.flush()
    audit.record(db, actor=user, action="finding.create", entity_type="finding", entity_id=str(f.id), label=f"#{n} {f.title}",
                 party_id=e.party_id, summary=f"{f.risk_rating} risk", request=request)
    db.commit()
    return finding_out(f)


def finding_or_404(db: Session, fid: str, user: User) -> tuple[Finding, Engagement]:
    f = db.get(Finding, as_uuid(fid))
    if f is None:
        raise err(404, "not_found", "Not found")
    return f, eng_or_404(db, f.engagement_id, user)


@router.get("/findings/{fid}")
def get_finding(fid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    return finding_out(finding_or_404(db, fid, user)[0])


class FindingPatch(BaseModel):
    title: str | None = None
    condition: str | None = None
    criteria: str | None = None
    cause: str | None = None
    effect: str | None = None
    recommendation: str | None = None
    risk_rating: str | None = None
    management_response: str | None = None
    owner_name: str | None = None
    target_date: date | None = None
    status: str | None = None
    report_inclusion: str | None = None


@router.patch("/findings/{fid}")
def patch_finding(fid: str, body: FindingPatch, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    f, e = finding_or_404(db, fid, user)
    unlocked(e)
    can_edit(db, e, user)
    d = body.model_dump(exclude_unset=True)
    _check_finding({**finding_out(f), **d})
    for k, v in d.items():
        setattr(f, k, v)
    if d.get("management_response") and f.status == "open":
        f.status = "management_responded"
    audit.record(db, actor=user, action="finding.close" if d.get("status") == "closed" else "finding.update", entity_type="finding",
                 entity_id=str(f.id), label=f"#{f.finding_number} {f.title}", party_id=e.party_id, summary=", ".join(sorted(d)), request=request)
    db.commit()
    return finding_out(f)


@router.post("/findings/{fid}/accept")
def accept_finding(fid: str, body: ReasonIn, request: Request, user: User = Depends(manager), db: Session = Depends(get_db)):
    """FND-04: the partner accepts an open high-risk finding with a reason, which unblocks closure."""
    f, e = finding_or_404(db, fid, user)
    if not is_partner(db, e, user):
        raise err(403, "not_partner", "Only the engagement partner (or an admin) accepts a finding")
    f.accepted_by_partner, f.accepted_by_partner_reason = who(user), body.reason
    audit.record(db, actor=user, action="finding.accept", entity_type="finding", entity_id=str(f.id), label=f"#{f.finding_number} {f.title}",
                 party_id=e.party_id, summary=body.reason, request=request)
    db.commit()
    return finding_out(f)


# ---------------- deliverables ----------------
def deliv_out(d: Deliverable) -> dict:
    return {"id": str(d.id), "engagement_id": str(d.engagement_id), "deliverable_type": d.deliverable_type, "title": d.title,
            "due_date": iso(d.due_date), "status": d.status, "delivery_method": d.delivery_method, "vault_document_id": d.vault_document_id,
            "udin": d.udin, "issued_at": iso(d.issued_at), "acknowledged_at": iso(d.acknowledged_at), "client_visible": d.client_visible}


class DeliverableIn(BaseModel):
    deliverable_type: str
    title: str = Field(min_length=2, max_length=200)
    due_date: date | None = None
    delivery_method: str = "email"
    vault_document_id: str = ""
    udin: str = ""
    client_visible: bool = False


@router.get("/engagements/{eid}/deliverables")
def list_deliverables(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    return {"items": [deliv_out(d) for d in db.scalars(select(Deliverable).where(Deliverable.engagement_id == e.id)
                                                       .order_by(Deliverable.created_at)).all()]}


@router.post("/engagements/{eid}/deliverables", status_code=201)
def create_deliverable(eid: str, body: DeliverableIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    e = eng_or_404(db, eid, user)
    if e.status in ("closed", "cancelled"):
        raise err(409, "signed_off_locked", "The engagement is closed")
    can_edit(db, e, user)
    if body.deliverable_type not in DELIVERABLE_TYPES or body.delivery_method not in ("email", "portal", "hand"):
        raise err(422, "invalid_type", "Unknown deliverable type or delivery method")
    d = Deliverable(engagement_id=e.id, **{**body.model_dump(), "udin": body.udin.strip().upper()})
    db.add(d)
    db.flush()
    audit.record(db, actor=user, action="deliverable.create", entity_type="deliverable", entity_id=str(d.id), label=d.title,
                 party_id=e.party_id, request=request)
    db.commit()
    return deliv_out(d)


MAX_DELIVERABLE_BYTES = 25 * 1024 * 1024
DELIVERABLE_LABELS = {"audit_report": "Audit report", "management_letter": "Management letter", "tax_audit_report": "Tax audit report",
                      "caro_annexure": "CARO annexure", "certificate": "Certificate", "secretarial_report": "Secretarial audit report",
                      "other": "Audit document"}


@router.post("/deliverables/{did}/document", status_code=201)
def file_deliverable_document(did: str, request: Request, file: UploadFile = File(...), note: str = Form(""),
                              user: User = Depends(member), db: Session = Depends(get_db)):
    """Upload the final document of a draft deliverable; it is filed in PracVault for the engagement's party (contract 6)
    and its `vault_document_id` is linked here. Uploading a corrected file before issue files a new document."""
    d = db.get(Deliverable, as_uuid(did))
    if d is None:
        raise err(404, "not_found", "Not found")
    e = eng_or_404(db, d.engagement_id, user)
    can_edit(db, e, user)
    if d.status != "draft":
        raise err(409, "deliverable_issued", "An issued deliverable cannot be changed")
    if not vault_client.configured():
        raise err(503, "vault_not_configured", "PracVault is not set up for this app; paste the PracVault document id instead")
    data = file.file.read(MAX_DELIVERABLE_BYTES + 1)
    if not data:
        raise err(422, "file_required", "Choose the file to upload")
    if len(data) > MAX_DELIVERABLE_BYTES:
        raise err(413, "file_too_large", "The file is larger than 25 MB")
    digest = hashlib.sha256(data).hexdigest()
    try:
        doc = vault_client.file_document(
            tenant=e.tenant_id, party_id=e.party_id, filename=(file.filename or "document.pdf")[:200], data=data,
            mime=file.content_type or "application/octet-stream", title=d.title, doc_type=DELIVERABLE_LABELS.get(d.deliverable_type, "Audit document"),
            financial_year=e.financial_year, folder=f"{get_settings().vault_folder}/{e.financial_year}", client_visible=d.client_visible,
            source_ref=f"{e.audit_reference} {d.deliverable_type}"[:120], note=note[:500], idempotency_key=f"pracaudit:{d.id}:{digest[:32]}")
    except vault_client.VaultUnavailable:
        raise err(503, "vault_unavailable", "PracVault is not reachable; try again shortly") from None
    except vault_client.VaultRefused as x:
        if x.code == "no_client":
            raise err(409, "no_vault_client", "This party has no client file in PracVault yet; add the client in PracVault first") from None
        raise err(502, "vault_refused", x.message) from None
    d.vault_document_id = str(doc["vault_document_id"])
    audit.record(db, actor=user, action="deliverable.file_to_vault", entity_type="deliverable", entity_id=str(d.id), label=d.title,
                 party_id=e.party_id, summary=f"PracVault document {d.vault_document_id} ({len(data)} B)", request=request, emit=False)
    db.commit()
    return deliv_out(d)


class DeliverablePatch(BaseModel):
    title: str | None = None
    due_date: date | None = None
    delivery_method: str | None = None
    vault_document_id: str | None = None
    udin: str | None = None
    status: str | None = None
    acknowledged_at: date | None = None
    client_visible: bool | None = None


@router.patch("/deliverables/{did}")
def patch_deliverable(did: str, body: DeliverablePatch, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    d = db.get(Deliverable, as_uuid(did))
    if d is None:
        raise err(404, "not_found", "Not found")
    e = eng_or_404(db, d.engagement_id, user)
    can_edit(db, e, user)
    data = body.model_dump(exclude_unset=True)
    if d.status in ("issued", "acknowledged"):
        # NFR-06: an issued deliverable is immutable; only acknowledgement and portal visibility change
        extra = set(data) - {"status", "acknowledged_at", "client_visible"}
        if extra or data.get("status") not in (None, "acknowledged", d.status):
            raise err(409, "deliverable_issued", "An issued deliverable cannot be changed")
    if "udin" in data and data["udin"]:
        data["udin"] = data["udin"].strip().upper()
    for k, v in data.items():
        if k != "status":
            setattr(d, k, v)
    action = "deliverable.update"
    if data.get("status") == "issued" and d.status == "draft":
        if e.status not in ("signed_off", "issued"):
            raise err(409, "not_signed_off", "Sign off the engagement before issuing")
        if d.deliverable_type in UDIN_DELIVERABLES and not rules.udin_valid(d.udin):
            raise err(422, "invalid_udin", "A valid UDIN is required to issue this deliverable")
        if not d.vault_document_id:
            raise err(422, "document_required", "Link the issued document (PracVault document id)")
        qr = quality.review_state(db, e)  # gap1 P2-04: no report goes out before the quality review is cleared
        if not qr["cleared"]:
            raise err(409, "review_not_cleared", "Quality review not cleared: " + "; ".join(r["message"] for r in qr["reasons"]),
                      blockers=qr["reasons"])
        d.status, d.issued_at = "issued", utcnow()
        action = "deliverable.issue"
        if e.status == "signed_off":
            history(db, e, "issued", user, f"deliverable issued: {d.title}")
    elif data.get("status") == "acknowledged":
        if d.status != "issued":
            raise err(409, "not_issued", "Issue the deliverable first")
        d.status = "acknowledged"
        d.acknowledged_at = d.acknowledged_at or rules.today_ist()
    elif data.get("status") not in (None, d.status):
        raise err(422, "invalid_status", "Status is draft, issued or acknowledged")
    audit.record(db, actor=user, action=action, entity_type="deliverable", entity_id=str(d.id), label=d.title, party_id=e.party_id,
                 summary=", ".join(sorted(data)), request=request)
    db.commit()
    return deliv_out(d)


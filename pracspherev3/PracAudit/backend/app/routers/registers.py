"""Notices (NTC) and the DSC register (DSC: kept in PracROC since gap1 P1-05, read-only here)."""
from __future__ import annotations

from datetime import date, time

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import at_least
from ..database import get_db, utcnow
from ..deps import Paging, as_uuid, err, iso, member, owned, tenant_of, token, viewer
from ..models import Notice, NoticeDocument, NoticeHearing, NoticeReply, NoticeStatusHistory, User
from ..models.registers import NOTICE_AUTHORITIES, NOTICE_STATUSES
from ..services import dsc_source, notice_register, parties, rules, staff

router = APIRouter()


def who(u: User) -> str:
    return u.display_name or u.email


# ======================= notices =======================
def next_hearing(db: Session, n: Notice) -> date | None:
    today = rules.today_ist()
    dates = []
    for h in db.scalars(select(NoticeHearing).where(NoticeHearing.notice_id == n.id)).all():
        dates += [d for d in (h.hearing_date, h.next_hearing_date) if d and d >= today]
    return min(dates) if dates else None


def notice_out(db: Session, n: Notice, snaps: dict | None = None, full: bool = False) -> dict:
    snaps = snaps if snaps is not None else parties.names(db, [n.party_id])
    today = rules.today_ist()
    nh = next_hearing(db, n)
    d = {"id": str(n.id), "party_id": n.party_id, "party": parties.label(snaps, n.party_id), "authority": n.authority,
         "jurisdiction": n.jurisdiction, "notice_type": n.notice_type, "notice_reference_no": n.notice_reference_no,
         "notice_date": iso(n.notice_date), "received_date": iso(n.received_date), "response_due_date": iso(n.response_due_date),
         "subject": n.subject, "summary": n.summary, "priority": n.priority, "status": n.status,
         "assigned_to_employee_id": n.assigned_to_employee_id, "assigned_to_name": n.assigned_to_name, "filed_via": n.filed_via,
         "mail_message_id": n.mail_message_id, "due_level": rules.notice_due_level(n.status, n.response_due_date, today),
         "next_hearing_date": iso(nh), "hearing_level": rules.notice_due_level(n.status, nh, today) if nh else None,
         "created_at": iso(n.created_at), "updated_at": iso(n.updated_at)}
    if full:
        d["internal_notes"] = n.internal_notes
        d["history"] = [{"old_status": h.old_status, "new_status": h.new_status, "changed_by": h.changed_by, "changed_at": iso(h.changed_at),
                         "remarks": h.remarks} for h in db.scalars(select(NoticeStatusHistory).where(NoticeStatusHistory.notice_id == n.id)
                                                                   .order_by(NoticeStatusHistory.changed_at)).all()]
        d["hearings"] = [hearing_out(h) for h in db.scalars(select(NoticeHearing).where(NoticeHearing.notice_id == n.id)
                                                            .order_by(NoticeHearing.hearing_date)).all()]
        d["replies"] = [reply_out(r) for r in db.scalars(select(NoticeReply).where(NoticeReply.notice_id == n.id)
                                                         .order_by(NoticeReply.reply_date)).all()]
        d["documents"] = [{"id": str(x.id), "vault_document_id": x.vault_document_id, "title": x.title, "uploaded_by": x.uploaded_by}
                          for x in db.scalars(select(NoticeDocument).where(NoticeDocument.notice_id == n.id)).all()]
    return d


def hearing_out(h: NoticeHearing) -> dict:
    return {"id": str(h.id), "hearing_date": iso(h.hearing_date), "hearing_time": h.hearing_time.strftime("%H:%M") if h.hearing_time else None,
            "venue": h.venue, "mode": h.mode, "attendee_employee_id": h.attendee_employee_id, "attendee_name": h.attendee_name,
            "outcome": h.outcome, "next_hearing_date": iso(h.next_hearing_date)}


def reply_out(r: NoticeReply) -> dict:
    return {"id": str(r.id), "reply_date": iso(r.reply_date), "reply_reference_no": r.reply_reference_no, "reply_type": r.reply_type,
            "filed_via": r.filed_via, "vault_document_id": r.vault_document_id, "draft_id": r.draft_id}


class NoticeIn(BaseModel):
    party_id: str
    authority: str
    jurisdiction: str = ""
    notice_type: str = ""
    notice_reference_no: str = ""
    notice_date: date | None = None
    received_date: date | None = None
    response_due_date: date | None = None
    subject: str = Field(min_length=2, max_length=300)
    summary: str = ""
    internal_notes: str = ""
    priority: str = "medium"
    assigned_to_employee_id: str = ""
    assigned_to_name: str = ""
    mail_message_id: str = ""
    filed_via: str = ""


class NoticePatch(BaseModel):
    authority: str | None = None
    jurisdiction: str | None = None
    notice_type: str | None = None
    notice_reference_no: str | None = None
    notice_date: date | None = None
    received_date: date | None = None
    response_due_date: date | None = None
    subject: str | None = None
    summary: str | None = None
    internal_notes: str | None = None
    priority: str | None = None
    status: str | None = None
    remarks: str = ""
    assigned_to_employee_id: str | None = None
    assigned_to_name: str | None = None
    filed_via: str | None = None


def _notice_check(d: dict) -> None:
    if d.get("priority") and d["priority"] not in ("low", "medium", "high", "urgent"):
        raise err(422, "invalid_priority", "Priority is low, medium, high or urgent")
    if d.get("status") and d["status"] not in NOTICE_STATUSES:
        raise err(422, "invalid_status", f"Status is one of {', '.join(NOTICE_STATUSES)}")
    if d.get("authority") is not None and not str(d["authority"]).strip():
        raise err(422, "authority_required", "Choose the authority")


def _notice_query(user: User, status: str | None, authority: str | None, assignee: str | None, party_id: str | None, q: str | None):
    query = select(Notice).where(Notice.tenant_id == tenant_of(user))
    if status:
        query = query.where(Notice.status.in_(status.split(",")))
    if authority:
        query = query.where(Notice.authority == authority)
    if assignee:
        query = query.where(Notice.assigned_to_employee_id == assignee)
    if party_id:
        query = query.where(Notice.party_id == party_id)
    if q:
        query = query.where(Notice.subject.ilike(f"%{q}%") | Notice.notice_reference_no.ilike(f"%{q}%"))
    return query


@router.get("/notices")
def list_notices(user: User = Depends(viewer), db: Session = Depends(get_db), paging: Paging = Depends(), status: str | None = None,
                 due_level: str | None = None, authority: str | None = None, assignee: str | None = None, party_id: str | None = None,
                 q: str | None = None):
    query = _notice_query(user, status, authority, assignee, party_id, q).order_by(Notice.response_due_date.is_(None),
                                                                                    Notice.response_due_date, Notice.created_at.desc())
    if due_level:  # computed in IST: filter after loading (registers are small)
        rows = [n for n in db.scalars(query).all()
                if rules.notice_due_level(n.status, n.response_due_date, rules.today_ist()) in due_level.split(",")]
        snaps = parties.names(db, [n.party_id for n in rows])
        page = rows[(paging.page - 1) * paging.limit: paging.page * paging.limit]
        return {"items": [notice_out(db, n, snaps) for n in page], "total": len(rows), "page": paging.page, "limit": paging.limit}
    res = paging.apply(db, query)
    snaps = parties.names(db, [n.party_id for n in res["items"]])
    res["items"] = [notice_out(db, n, snaps) for n in res["items"]]
    return res


@router.get("/notices/summary")
def notices_summary(user: User = Depends(viewer), db: Session = Depends(get_db)):
    """NTC-05: counts per due level for the summary cards."""
    today = rules.today_ist()
    out = {k: 0 for k in rules.DUE_LEVELS}
    for n in db.scalars(select(Notice).where(Notice.tenant_id == tenant_of(user))).all():
        out[rules.notice_due_level(n.status, n.response_due_date, today)] += 1
    out["open"] = sum(v for k, v in out.items() if k != "none")
    return out


@router.get("/notices/register.xlsx")
def notices_xlsx(request: Request, user: User = Depends(viewer), db: Session = Depends(get_db), status: str | None = None,
                 authority: str | None = None):
    """NFR-13: the notices register as XLSX (at most 50,000 rows); internal notes are not exported."""
    from ..services.xlsx import MAX_ROWS, xlsx

    rows = db.scalars(_notice_query(user, status, authority, None, None, None).order_by(Notice.response_due_date).limit(MAX_ROWS)).all()
    snaps = parties.names(db, [n.party_id for n in rows])
    today = rules.today_ist()
    data = [[parties.label(snaps, n.party_id)["name"], n.authority, n.notice_type, n.notice_reference_no, iso(n.notice_date),
             iso(n.received_date), iso(n.response_due_date), rules.notice_due_level(n.status, n.response_due_date, today), n.subject,
             n.status, n.assigned_to_name] for n in rows]
    resp = xlsx(["Client", "Authority", "Type", "Reference", "Notice date", "Received", "Reply due", "Due level", "Subject", "Status",
                 "Assigned to"], data, "notices-register")
    audit.record(db, actor=user, action="notice.export", entity_type="report", entity_id="notices", label="notices-register.xlsx",
                 request=request, emit=False)
    db.commit()
    return resp


@router.post("/notices", status_code=201)
def create_notice(body: NoticeIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    d = body.model_dump()
    _notice_check(d)
    t = tenant_of(user)
    snap = parties.require(db, t, body.party_id, token(request))
    eid, name, _ = staff.employee_ref(db, body.assigned_to_employee_id, body.assigned_to_name, token(request), tenant_of(user))
    n = Notice(tenant_id=t, created_by=user.pracauth_user_id, **{**d, "party_id": snap.party_id, "assigned_to_employee_id": eid,
                                                                  "assigned_to_name": name})
    db.add(n)
    db.flush()
    db.add(NoticeStatusHistory(notice_id=n.id, old_status="", new_status="received", changed_by=who(user), remarks="logged"))
    audit.record(db, actor=user, action="notice.create", entity_type="notice", entity_id=str(n.id), label=n.subject, party_id=n.party_id,
                 summary=f"{n.authority} {n.notice_reference_no}".strip(), request=request)
    db.commit()
    notice_register.push(db, n.id)  # gap1 P1-04: PracHub notice register (never raises)
    return notice_out(db, n, full=True)


@router.get("/notices/{nid}")
def get_notice(nid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    return notice_out(db, owned(db, Notice, nid, user), full=True)


@router.patch("/notices/{nid}")
def patch_notice(nid: str, body: NoticePatch, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    n = owned(db, Notice, nid, user)
    d = body.model_dump(exclude_unset=True)
    remarks = d.pop("remarks", "")
    _notice_check(d)
    if "assigned_to_employee_id" in d:
        n.assigned_to_employee_id, n.assigned_to_name, _ = staff.employee_ref(db, d.pop("assigned_to_employee_id"),
                                                                              d.pop("assigned_to_name", None), token(request), tenant_of(user))
    new_status = d.pop("status", None)
    for k, v in d.items():
        setattr(n, k, v)
    action, summary = "notice.update", ", ".join(sorted(body.model_dump(exclude_unset=True)))
    if new_status and new_status != n.status:  # NTC-02: every change in the history, and an event (AC-17)
        db.add(NoticeStatusHistory(notice_id=n.id, old_status=n.status, new_status=new_status, changed_by=who(user), remarks=remarks[:500]))
        action, summary = "notice.status_change", f"{n.status} -> {new_status}" + (f": {remarks}" if remarks else "")
        n.status = new_status
    audit.record(db, actor=user, action=action, entity_type="notice", entity_id=str(n.id), label=n.subject, party_id=n.party_id,
                 summary=summary, metadata={"status": n.status}, request=request)
    db.commit()
    notice_register.push(db, n.id)  # gap1 P1-04: PracHub notice register (never raises)
    return notice_out(db, n, full=True)


class HearingIn(BaseModel):
    hearing_date: date
    hearing_time: time | None = None
    venue: str = ""
    mode: str = "physical"
    attendee_employee_id: str = ""
    attendee_name: str = ""
    outcome: str = ""
    next_hearing_date: date | None = None


@router.get("/notices/{nid}/hearings")
def list_hearings(nid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    n = owned(db, Notice, nid, user)
    return {"items": notice_out(db, n, full=True)["hearings"]}


@router.post("/notices/{nid}/hearings", status_code=201)
def add_hearing(nid: str, body: HearingIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    n = owned(db, Notice, nid, user)
    if body.mode not in ("physical", "virtual"):
        raise err(422, "invalid_mode", "Mode is physical or virtual")
    eid, name, _ = staff.employee_ref(db, body.attendee_employee_id, body.attendee_name, token(request), tenant_of(user))
    h = NoticeHearing(notice_id=n.id, **{**body.model_dump(), "attendee_employee_id": eid, "attendee_name": name})
    db.add(h)
    if n.status not in ("closed", "dropped", "appeal_filed") and (body.hearing_date >= rules.today_ist() or body.next_hearing_date):
        if n.status != "hearing_scheduled":
            db.add(NoticeStatusHistory(notice_id=n.id, old_status=n.status, new_status="hearing_scheduled", changed_by=who(user),
                                       remarks=f"hearing on {body.hearing_date}"))
            n.status = "hearing_scheduled"
    db.flush()
    audit.record(db, actor=user, action="notice.hearing", entity_type="notice", entity_id=str(n.id), label=n.subject, party_id=n.party_id,
                 summary=f"Hearing {body.hearing_date}", request=request)
    db.commit()
    notice_register.push(db, n.id)  # gap1 P1-04: PracHub notice register (never raises)
    return notice_out(db, n, full=True)


class ReplyIn(BaseModel):
    reply_date: date
    reply_reference_no: str = ""
    reply_type: str = "written"
    filed_via: str = ""
    vault_document_id: str = ""
    draft_id: str = ""


@router.get("/notices/{nid}/replies")
def list_replies(nid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    return {"items": notice_out(db, owned(db, Notice, nid, user), full=True)["replies"]}


@router.post("/notices/{nid}/replies", status_code=201)
def add_reply(nid: str, body: ReplyIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    n = owned(db, Notice, nid, user)
    if body.reply_type not in ("written", "online", "in_person"):
        raise err(422, "invalid_type", "Reply type is written, online or in_person")
    db.add(NoticeReply(notice_id=n.id, **body.model_dump()))
    if n.status in ("received", "under_review", "reply_drafted"):
        db.add(NoticeStatusHistory(notice_id=n.id, old_status=n.status, new_status="replied", changed_by=who(user),
                                   remarks=f"reply {body.reply_reference_no}".strip()))
        n.status = "replied"
    audit.record(db, actor=user, action="notice.reply", entity_type="notice", entity_id=str(n.id), label=n.subject, party_id=n.party_id,
                 summary=f"Reply on {body.reply_date}", request=request)
    db.commit()
    notice_register.push(db, n.id)  # gap1 P1-04: PracHub notice register (never raises)
    return notice_out(db, n, full=True)


class DocIn(BaseModel):
    vault_document_id: str = Field(min_length=1, max_length=64)
    title: str = ""


@router.post("/notices/{nid}/documents", status_code=201)
def add_notice_doc(nid: str, body: DocIn, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    n = owned(db, Notice, nid, user)
    db.add(NoticeDocument(notice_id=n.id, vault_document_id=body.vault_document_id, title=body.title, uploaded_by=who(user)))
    audit.record(db, actor=user, action="notice.document_add", entity_type="notice", entity_id=str(n.id), label=n.subject,
                 party_id=n.party_id, request=request)
    db.commit()
    return notice_out(db, n, full=True)


@router.delete("/notices/{nid}/documents/{doc_id}")
def del_notice_doc(nid: str, doc_id: str, request: Request, user: User = Depends(member), db: Session = Depends(get_db)):
    n = owned(db, Notice, nid, user)
    d = db.get(NoticeDocument, as_uuid(doc_id))
    if d is None or d.notice_id != n.id:
        raise err(404, "not_found", "Not found")
    db.delete(d)
    audit.record(db, actor=user, action="notice.document_remove", entity_type="notice", entity_id=str(n.id), label=n.subject,
                 party_id=n.party_id, request=request)
    db.commit()
    return notice_out(db, n, full=True)


# ======================= DSC register (kept in PracROC) =======================
# gap1 P1-05 (decision D1): PracROC owns the one DSC register. PracAudit shows it read-only through
# services/dsc_source.py; the old write routes answer 410 with where to go instead. The PracAudit tables
# dsc_certificates / dsc_custody / dsc_renewals stay as legacy rows until Sai copies them to PracROC
# (tools/export_dsc_for_pracroc.py, then PracROC scripts/import_dsc_from_pracaudit.py) and drops them on purpose.
def _source_error(e: dsc_source.DscSourceError):  # noqa: ANN202
    return err(404 if e.code == "not_found" else 503, e.code, e.message)


def _register(user: User, party_id: str | None = None, expiring_within: int | None = None) -> list[dict]:
    try:
        return dsc_source.list_register(tenant_of(user), party_id=party_id, expiring_within=expiring_within)
    except dsc_source.DscSourceError as e:
        raise _source_error(e) from None


def _owner() -> dict:
    return {"owner": "pracroc", "owner_url": dsc_source.owner_url(), "read_only": True, "note": dsc_source.OWNER_NOTE}


@router.get("/dsc")
def list_dsc(user: User = Depends(viewer), paging: Paging = Depends(), party_id: str | None = None,
             level: str | None = None, custody: str | None = None, q: str | None = None):
    rows = _register(user, party_id=party_id)
    if level:
        rows = [c for c in rows if c["expiry_level"] in level.split(",")]
    if custody:
        rows = [c for c in rows if custody.lower() in (c["custody"] or "").lower()]
    if q:
        ql = q.lower()
        rows = [c for c in rows if ql in (c["holder"] + " " + c["provider"] + " " + c["organisation"]).lower()]
    page = rows[(paging.page - 1) * paging.limit: paging.page * paging.limit]
    return {"items": page, "total": len(rows), "page": paging.page, "limit": paging.limit, **_owner()}


@router.get("/dsc/expiring")
def dsc_expiring(user: User = Depends(viewer), days: int = Query(30, ge=0, le=365)):
    return {"items": [c for c in _register(user, expiring_within=days) if c["status"] != "revoked"], **_owner()}


@router.get("/dsc/{did}")
def get_dsc(did: str, user: User = Depends(viewer)):
    try:
        return {**dsc_source.get_one(tenant_of(user), did), **_owner()}
    except dsc_source.DscSourceError as e:
        raise _source_error(e) from None


def dsc_moved() -> None:
    raise err(410, "dsc_moved", dsc_source.OWNER_NOTE)


@router.post("/dsc", status_code=201)
def create_dsc(user: User = Depends(member)):
    dsc_moved()


@router.patch("/dsc/{did}")
def patch_dsc(did: str, user: User = Depends(member)):
    dsc_moved()


@router.post("/dsc/{did}/custody")
def change_custody(did: str, user: User = Depends(member)):
    dsc_moved()


@router.post("/dsc/{did}/renew")
def renew_dsc(did: str, user: User = Depends(member)):
    dsc_moved()


@router.get("/meta/notice-authorities")
def authorities(user: User = Depends(viewer)):
    return {"items": NOTICE_AUTHORITIES}

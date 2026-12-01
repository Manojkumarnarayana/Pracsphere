"""Shared notice register and staff notifications (gap1 P1-04, PLATFORM-CONTRACTS.md contract "Notice register (P1-04)").

Register: people need a real PracHub grant (viewer reads, member records manual notices; decision D-32). Apps push their
notices with a PracHub service key holding `notices:write` (`notices:read` to read) and act as member at most; a key
writes only its own app's notices. Every query is scoped to the caller's tenant.
Notifications: personal, for people with a PracHub grant (viewer and above).
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..actors import Actor, engagement_access
from ..auth import viewer
from ..database import get_db, utcnow
from ..models import ActivityEvent, Engagement, Notification, Party, User
from ..schemas_notices import NoticeManualIn, NoticePatch, NoticeSourceIn, NotificationPrefsIn
from ..services import notices as N
from ..services import notifications as NF
from ..services import parties as P

router = APIRouter()
read = engagement_access("viewer", "notices:read")
write = engagement_access("member", "notices:write")
APP_KEY = Path(min_length=2, max_length=40, pattern=r"^[a-z0-9]+$")
RECORD_TYPE = Path(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
RECORD_ID = Path(min_length=1, max_length=64)


def _person(actor: Actor) -> None:
    if actor.kind != "staff":
        raise P.err(403, "person_required", "Only a person can do this")


def _full(db: Session, n, today=None) -> dict:  # noqa: ANN001
    party = db.get(Party, n.party_id) if n.party_id else None
    eng = db.get(Engagement, n.engagement_id) if n.engagement_id else None
    return N.notice_dict(n, party, today, eng)


# ---------------- register: reads ----------------
@router.get("/notices")
def list_notices(actor: Actor = Depends(read), db: Session = Depends(get_db), q: str | None = None,
                 authority: str | None = None, kind: str | None = None, stage: str | None = None, owning_app: str | None = None,
                 assignee: str | None = Query(None, description="PracAuth user id, or 'none' for unassigned"),
                 party_id: uuid.UUID | None = None, engagement_id: uuid.UUID | None = None,
                 due_within: int | None = Query(None, ge=0, le=366, description="action date within N days (open notices)"),
                 overdue: bool | None = None, open_only: bool = False, include_removed: bool = False,
                 page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    """The register, soonest action date first. `due_within=7|30` and `overdue=true` are computed in IST."""
    today = N.today_ist()
    pids = None
    if party_id:
        pids = [P.resolve_final(db, P.get_party(db, actor.tenant_id, party_id)).id]
        pids += list(db.scalars(select(Party.id).where(Party.merged_into_id == pids[0])).all())
    rows = N.list_notices(db, actor.tenant_id, authority=authority, kind=kind, stage=stage, owning_app=owning_app,
                          assignee_user_id=assignee, party_ids=pids, engagement_id=engagement_id, q=q,
                          open_only=open_only or due_within is not None or bool(overdue), include_removed=include_removed)
    rows = [n for n in rows if N.in_window(n, today, due_within, overdue)]
    rows.sort(key=lambda n: N.sort_key(n, today))
    total = len(rows)
    rows = rows[(page - 1) * page_size: page * page_size]
    parties = {p.id: p for p in db.scalars(select(Party).where(Party.id.in_({n.party_id for n in rows if n.party_id}))).all()}
    return {"items": [N.notice_dict(n, parties.get(n.party_id), today) for n in rows], "total": total, "page": page,
            "page_size": page_size, "today": today.isoformat()}


@router.get("/notices/summary")
def notices_summary(actor: Actor = Depends(read), db: Session = Depends(get_db)):
    """Counts for the stat cards: open, overdue, due in 7 and 30 days, open per authority."""
    return N.summary(db, actor.tenant_id, N.today_ist())


@router.get("/notices/people")
def notice_people(actor: Actor = Depends(read), db: Session = Depends(get_db)):
    """People with PracHub access in this firm (assignee picker for manual entries)."""
    return {"items": N.people(db, actor.tenant_id)}


@router.get("/notices/sources/{app_key}/{record_type}/{record_id}")
def get_by_source(app_key: str = APP_KEY, record_type: str = RECORD_TYPE, record_id: str = RECORD_ID,
                  actor: Actor = Depends(read), db: Session = Depends(get_db)):
    """The register entry of an app's notice (apps use it to show "in the PracHub register")."""
    from ..models import Notice

    n = db.scalar(select(Notice).where(Notice.tenant_id == actor.tenant_id, Notice.owning_app == app_key,
                                       Notice.record_type == record_type, Notice.record_id == record_id))
    if n is None:
        raise P.err(404, "not_found", "Notice not found")
    return _full(db, n)


# ---------------- register: writes from apps ----------------
@router.put("/notices/sources/{app_key}/{record_type}/{record_id}")
def upsert_from_source(body: NoticeSourceIn, response: Response, app_key: str = APP_KEY, record_type: str = RECORD_TYPE,
                       record_id: str = RECORD_ID, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    """Create or refresh the register entry of an app's notice. 201 the first time, 200 afterwards (`result` updated,
    unchanged or stale). Send the whole notice each time its dates, amounts or status change."""
    n, result = N.upsert_from_source(db, actor, app_key, record_type, record_id, body.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(n)
    response.status_code = 201 if result == "created" else 200
    return {**_full(db, n), "result": result}


@router.delete("/notices/sources/{app_key}/{record_type}/{record_id}")
def remove_from_source(app_key: str = APP_KEY, record_type: str = RECORD_TYPE, record_id: str = RECORD_ID,
                       actor: Actor = Depends(write), db: Session = Depends(get_db)):
    """The app deleted its notice: the entry stays in the register as removed (hidden unless include_removed=true)."""
    n = N.remove_from_source(db, actor, app_key, record_type, record_id)
    db.commit()
    return {"id": str(n.id), "removed": True}


# ---------------- register: manual entries and detail ----------------
@router.post("/notices", status_code=201)
def create_manual(body: NoticeManualIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    """Record a notice in PracHub itself (owning app prachub), for an authority whose app keeps no notices."""
    _person(actor)
    n = N.create_manual(db, actor, body.model_dump())
    db.commit()
    db.refresh(n)
    return _full(db, n)


@router.get("/notices/{nid}")
def get_notice(nid: str, actor: Actor = Depends(read), db: Session = Depends(get_db)):
    return _full(db, N.get_notice(db, actor.tenant_id, nid))


@router.patch("/notices/{nid}")
def patch_notice(nid: str, body: NoticePatch, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    """Manual entries: any field. App-owned entries: only `engagement_id` (409 owned_by_app otherwise)."""
    _person(actor)
    n = N.get_notice(db, actor.tenant_id, nid)
    changed = N.patch(db, actor, n, body.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(n)
    return {**_full(db, n), "changed_fields": changed}


@router.get("/notices/{nid}/activity")
def notice_activity(nid: str, actor: Actor = Depends(read), db: Session = Depends(get_db), limit: int = Query(50, ge=1, le=200)):
    n = N.get_notice(db, actor.tenant_id, nid)
    rows = db.scalars(select(ActivityEvent).where(ActivityEvent.tenant_id == actor.tenant_id, ActivityEvent.app_key == "prachub",
                                                  ActivityEvent.entity_type == "notice", ActivityEvent.entity_id == str(n.id))
                      .order_by(ActivityEvent.occurred_at.desc()).limit(limit)).all()
    return {"items": [{"event_id": str(r.event_id), "occurred_at": r.occurred_at.isoformat().replace("+00:00", "Z"),
                       "action": r.action, "summary": r.summary, "actor_name": r.actor_name, "actor_kind": r.actor_kind}
                      for r in rows]}


# ---------------- notifications (personal) ----------------
@router.get("/notifications")
def my_notifications(user: User = Depends(viewer), db: Session = Depends(get_db), unread: bool = False,
                     limit: int = Query(50, ge=1, le=200)):
    """Your notifications, newest due date first. Opening the list creates any that are due (no need to wait for the
    worker)."""
    today = N.today_ist()
    NF.ensure_for(db, user, today)
    stmt = select(Notification).where(Notification.tenant_id == user.tenant_id, Notification.user_id == user.pracauth_user_id)
    if unread:
        stmt = stmt.where(Notification.read_at.is_(None))
    rows = db.scalars(stmt.order_by(Notification.read_at.is_not(None), Notification.due_date, Notification.created_at.desc())
                      .limit(limit)).all()
    return {"items": [NF.notification_dict(x, today) for x in rows], "unread": NF.unread_count(db, user)}


@router.get("/notifications/count")
def my_count(user: User = Depends(viewer), db: Session = Depends(get_db)):
    """Unread count for the bell (also creates due notifications)."""
    NF.ensure_for(db, user)
    return {"unread": NF.unread_count(db, user)}


@router.post("/notifications/read-all")
def read_all(user: User = Depends(viewer), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.tenant_id == user.tenant_id,
                                                 Notification.user_id == user.pracauth_user_id,
                                                 Notification.read_at.is_(None))).all()
    now = utcnow()
    for x in rows:
        x.read_at = now
    db.commit()
    return {"marked": len(rows), "unread": 0}


@router.post("/notifications/{xid}/read")
def read_one(xid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    try:
        u = uuid.UUID(xid)
    except ValueError:
        raise P.err(404, "not_found", "Notification not found") from None
    x = db.scalar(select(Notification).where(Notification.id == u, Notification.tenant_id == user.tenant_id,
                                             Notification.user_id == user.pracauth_user_id))
    if x is None:
        raise P.err(404, "not_found", "Notification not found")
    if x.read_at is None:
        x.read_at = utcnow()
        db.commit()
    return {"id": str(x.id), "read_at": x.read_at.isoformat().replace("+00:00", "Z"), "unread": NF.unread_count(db, user)}


@router.get("/notifications/prefs")
def get_prefs(user: User = Depends(viewer), db: Session = Depends(get_db)):
    return NF.prefs_dict(NF.get_prefs(db, user.tenant_id, user.pracauth_user_id))


@router.put("/notifications/prefs")
def put_prefs(body: NotificationPrefsIn, user: User = Depends(viewer), db: Session = Depends(get_db)):
    p = NF.save_prefs(db, user, body.model_dump(exclude_unset=True))
    db.commit()
    return NF.prefs_dict(p)


@router.get("/notifications/digest/preview")
def digest_preview(user: User = Depends(viewer), db: Session = Depends(get_db)):
    """The daily e-mail as it would be sent to you now (nothing is sent)."""
    return NF.digest(db, user)

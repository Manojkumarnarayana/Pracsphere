"""Shared notice register rules (gap1 P1-04, PLATFORM-CONTRACTS.md contract "Notice register (P1-04)").

Apps own their notices and push them here with an upsert keyed on (tenant, owning_app, record_type, record_id); PracHub
never edits an app's notice. Manual entries (owning_app "prachub") are for authorities whose app keeps no notices.
Stages are recorded status, never locks (HARD RULE 3). Routers stay thin; callers commit.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from .. import audit
from ..actors import Actor
from ..audit import SystemActor
from ..database import utcnow
from ..models import Engagement, Notice, Party, User
from ..models.notices import AUTHORITIES, KINDS, OPEN_STAGES, STAGES
from ..vendor.pracauth_client import LEVELS
from . import parties as P

err = P.err
IST = timezone(timedelta(hours=5, minutes=30))
HUB_APP = "prachub"
AUTHORITY_LABELS = {"gst": "GST", "income_tax": "Income tax", "tds": "TDS", "roc_mca": "ROC / MCA", "rbi_fema": "RBI / FEMA",
                    "labour": "Labour", "court": "Court / tribunal", "other": "Other"}
DUE_KIND_LABELS = {"reply_due": "Reply due", "hearing": "Hearing", "limitation": "Appeal limitation"}
# fields an app (or a person, for manual entries) may set; everything else is PracHub's own
SOURCE_FIELDS = ("party_id", "party_label", "engagement_id", "authority", "act", "section", "kind", "reference_no", "subject",
                 "period", "issue_date", "received_date", "reply_due", "hearing_dates", "order_date", "outcome",
                 "demand_amount", "amount_paid", "amount_stayed", "appeal_level", "limitation_date", "stage",
                 "legal_matter_id", "legal_matter_url", "assignee_user_id", "assignee_name", "record_url", "source_status")
MANUAL_FIELDS = tuple(f for f in SOURCE_FIELDS if f not in ("record_url", "source_status")) + ("notes",)


def today_ist() -> date:
    return datetime.now(IST).date()


# ---------------- helpers ----------------
def _d(v):  # noqa: ANN001, ANN202
    return v.isoformat() if v is not None else None


def _ts(v):  # noqa: ANN001, ANN202
    return v.isoformat().replace("+00:00", "Z") if v is not None else None


def _money(v: Decimal | None) -> str | None:
    return None if v is None else f"{Decimal(v):.2f}"


def _uuid(v: Any, what: str) -> uuid.UUID:
    try:
        return v if isinstance(v, uuid.UUID) else uuid.UUID(str(v))
    except ValueError:
        raise err(404, "not_found", f"{what} not found") from None


def _actor_audit(actor: Actor):  # noqa: ANN202
    return actor.user if actor.user is not None else SystemActor(actor.name, "service")


def hearing_list(n: Notice) -> list[date]:
    out = []
    for s in n.hearing_dates or []:
        try:
            out.append(date.fromisoformat(str(s)[:10]))
        except ValueError:
            continue
    return sorted(set(out))


def due_items(n: Notice, today: date) -> list[tuple[str, date]]:
    """Dates that need action on an open notice: the reply due while no reply is filed, each hearing from today on,
    and the appeal limitation date until an appeal is filed. Closed or removed notices have none."""
    if n.removed or n.stage not in OPEN_STAGES:
        return []
    items: list[tuple[str, date]] = []
    if n.reply_due and n.stage == "received":
        items.append(("reply_due", n.reply_due))
    items += [("hearing", h) for h in hearing_list(n) if h >= today]
    if n.limitation_date and n.stage != "appeal_filed":
        items.append(("limitation", n.limitation_date))
    return sorted(items, key=lambda x: x[1])


def next_due(n: Notice, today: date) -> tuple[str, date] | None:
    items = due_items(n, today)
    return items[0] if items else None


def due_level(n: Notice, today: date) -> str:
    nd = next_due(n, today)
    if nd is None:
        return "none"
    days = (nd[1] - today).days
    return "overdue" if days < 0 else "due_7" if days <= 7 else "due_30" if days <= 30 else "later"


def notice_dict(n: Notice, party: Party | None = None, today: date | None = None, engagement: Engagement | None = None) -> dict:
    today = today or today_ist()
    nd = next_due(n, today)
    return {
        "id": str(n.id), "owning_app": n.owning_app, "record_type": n.record_type, "record_id": n.record_id,
        "record_url": n.record_url, "source_status": n.source_status, "source_updated_at": _ts(n.source_updated_at),
        "app_owned": n.owning_app != HUB_APP, "removed": n.removed,
        "party_id": str(n.party_id) if n.party_id else None, "party": P.snapshot(party) if party else None,
        "party_label": (party.display_name if party else n.party_label) or "",
        "engagement_id": str(n.engagement_id) if n.engagement_id else None,
        "engagement": {"id": str(engagement.id), "reference": engagement.reference, "title": engagement.title} if engagement else None,
        "authority": n.authority, "authority_label": AUTHORITY_LABELS.get(n.authority, n.authority), "act": n.act,
        "section": n.section, "kind": n.kind, "reference_no": n.reference_no, "subject": n.subject, "period": n.period,
        "issue_date": _d(n.issue_date), "received_date": _d(n.received_date), "reply_due": _d(n.reply_due),
        "hearing_dates": [h.isoformat() for h in hearing_list(n)], "order_date": _d(n.order_date), "outcome": n.outcome,
        "demand_amount": _money(n.demand_amount), "amount_paid": _money(n.amount_paid), "amount_stayed": _money(n.amount_stayed),
        "appeal_level": n.appeal_level, "limitation_date": _d(n.limitation_date), "stage": n.stage,
        "legal_matter_id": n.legal_matter_id or None, "legal_matter_url": n.legal_matter_url or None,
        "assignee_user_id": n.assignee_user_id, "assignee_name": n.assignee_name or None, "notes": n.notes,
        "next_due": {"kind": nd[0], "label": DUE_KIND_LABELS[nd[0]], "date": nd[1].isoformat(), "days": (nd[1] - today).days}
        if nd else None,
        "due_level": due_level(n, today), "version": n.version, "created_by": n.created_by, "updated_by": n.updated_by,
        "created_at": _ts(n.created_at), "updated_at": _ts(n.updated_at),
    }


def record(db: Session, actor: Actor, action: str, n: Notice, summary: str, metadata: dict | None = None,
           emit: bool = True) -> None:
    # the label carries no reference number: the feed is shown to anyone with an app grant (data class internal)
    audit.record(db, actor=_actor_audit(actor), action=action, entity_type="notice", entity_id=str(n.id),
                 label=f"{AUTHORITY_LABELS.get(n.authority, n.authority)} {n.kind} ({n.owning_app})",
                 party_id=str(n.party_id) if n.party_id else None, summary=summary, metadata=metadata or {}, emit=emit,
                 tenant_id=actor.tenant_id)


def get_notice(db: Session, tenant_id: str, nid: str | uuid.UUID) -> Notice:
    n = db.scalar(select(Notice).where(Notice.id == _uuid(nid, "Notice"), Notice.tenant_id == tenant_id))
    if n is None:
        raise err(404, "not_found", "Notice not found")
    return n


# ---------------- validation ----------------
def _clean(db: Session, tenant_id: str, data: dict) -> dict:
    """Checks the lists and the cross-references; resolves a merged party to its survivor."""
    out = dict(data)
    if "authority" in out and out["authority"] not in AUTHORITIES:
        raise err(422, "invalid_authority", f"Authority is one of {', '.join(AUTHORITIES)}")
    if "kind" in out and out["kind"] not in KINDS:
        raise err(422, "invalid_kind", f"Kind is one of {', '.join(KINDS)}")
    if "stage" in out and out["stage"] not in STAGES:
        raise err(422, "invalid_stage", f"Stage is one of {', '.join(STAGES)}")
    if out.get("party_id"):
        try:
            p = P.get_party(db, tenant_id, out["party_id"])
        except Exception:  # noqa: BLE001  (404 from another tenant or a bad id)
            raise err(422, "unknown_party", "party_id is not a party of this firm in PracHub") from None
        p = P.resolve_final(db, p)
        out["party_id"] = p.id
    elif "party_id" in out:
        out["party_id"] = None
    if out.get("engagement_id"):
        try:
            e = db.scalar(select(Engagement).where(Engagement.id == _uuid(out["engagement_id"], "Engagement"),
                                                   Engagement.tenant_id == tenant_id))
        except Exception:  # noqa: BLE001
            e = None
        if e is None:
            raise err(422, "unknown_engagement", "engagement_id is not an engagement of this firm")
        if out.get("party_id") and e.party_id != out["party_id"]:
            raise err(422, "engagement_party_mismatch", "The engagement belongs to another client")
        out["engagement_id"] = e.id
    elif "engagement_id" in out:
        out["engagement_id"] = None
    if "hearing_dates" in out:
        out["hearing_dates"] = sorted({d.isoformat() if isinstance(d, date) else str(d)[:10] for d in (out["hearing_dates"] or [])})
    if out.get("assignee_user_id"):
        u = db.scalar(select(User).where(User.pracauth_user_id == out["assignee_user_id"], User.tenant_id == tenant_id))
        if u is None:
            # an app may know a person PracHub has not seen yet: keep the name, drop the unknown id (no notifications
            # can be routed to someone who never signed in to PracHub)
            out["assignee_user_id"] = None
        elif not out.get("assignee_name"):
            out["assignee_name"] = u.display_name or u.email
    for k in ("demand_amount", "amount_paid", "amount_stayed"):
        if out.get(k) is not None:
            out[k] = Decimal(str(out[k])).quantize(Decimal("0.01"))
    return out


def _apply(n: Notice, data: dict, fields: tuple[str, ...]) -> list[str]:
    changed = []
    for k in fields:
        if k not in data:
            continue
        v = data[k] if data[k] is not None or k not in ("party_label", "act", "section", "reference_no", "subject", "period",
                                                         "outcome", "appeal_level", "legal_matter_id", "legal_matter_url",
                                                         "assignee_name", "record_url", "source_status", "notes") else ""
        if k == "hearing_dates" and v is None:
            v = []
        if getattr(n, k) != v:
            setattr(n, k, v)
            changed.append(k)
    return changed


# ---------------- writes from apps ----------------
def upsert_from_source(db: Session, actor: Actor, app_key: str, record_type: str, record_id: str, data: dict) -> tuple[Notice, str]:
    """Create or refresh the register entry of an app's notice. Returns (notice, created | updated | unchanged | stale).

    Idempotent: the same body again changes nothing and writes no audit row or event. A body whose `source_updated_at` is
    older than the stored one is ignored (pushes can arrive out of order). Removed entries come back when pushed again."""
    if actor.kind == "service" and actor.service is not None and app_key != actor.service.app_key:
        raise err(403, "app_key_mismatch", "A service key may register only its own app's notices")
    if app_key == HUB_APP:
        raise err(422, "reserved_app_key", "prachub is reserved for manual entries")
    record_id = record_id.strip()
    src_ts: datetime | None = data.pop("source_updated_at", None)
    if src_ts is not None and src_ts.tzinfo is None:
        src_ts = src_ts.replace(tzinfo=timezone.utc)
    clean = _clean(db, actor.tenant_id, data)
    n = db.scalar(select(Notice).where(Notice.tenant_id == actor.tenant_id, Notice.owning_app == app_key,
                                       Notice.record_type == record_type, Notice.record_id == record_id))
    if n is None:
        n = Notice(tenant_id=actor.tenant_id, owning_app=app_key, record_type=record_type, record_id=record_id,
                   source_updated_at=src_ts, created_by=actor.label, updated_by=actor.label, hearing_dates=[])
        _apply(n, clean, SOURCE_FIELDS)
        db.add(n)
        db.flush()
        record(db, actor, "notice.registered", n, f"{app_key} registered a {AUTHORITY_LABELS.get(n.authority)} {n.kind}",
               metadata={"owning_app": app_key, "record_type": record_type, "stage": n.stage})
        return n, "created"
    if src_ts is not None and n.source_updated_at is not None and src_ts < n.source_updated_at:
        return n, "stale"
    changed = _apply(n, clean, SOURCE_FIELDS)
    if n.removed:
        n.removed = False
        changed.append("removed")
    if src_ts is not None and n.source_updated_at != src_ts:
        n.source_updated_at = src_ts
    if not changed:
        return n, "unchanged"
    n.version += 1
    n.updated_by = actor.label
    n.updated_at = utcnow()
    record(db, actor, "notice.updated", n, f"{app_key} updated the notice: {', '.join(changed)}",
           metadata={"changed_fields": changed, "stage": n.stage})
    return n, "updated"


def remove_from_source(db: Session, actor: Actor, app_key: str, record_type: str, record_id: str) -> Notice:
    if actor.kind == "service" and actor.service is not None and app_key != actor.service.app_key:
        raise err(403, "app_key_mismatch", "A service key may remove only its own app's notices")
    n = db.scalar(select(Notice).where(Notice.tenant_id == actor.tenant_id, Notice.owning_app == app_key,
                                       Notice.record_type == record_type, Notice.record_id == record_id.strip()))
    if n is None:
        raise err(404, "not_found", "Notice not found")
    if not n.removed:
        n.removed = True
        n.version += 1
        n.updated_by = actor.label
        record(db, actor, "notice.removed", n, f"{app_key} deleted the notice; kept in the register as removed")
    return n


# ---------------- manual entries (owning app PracHub) ----------------
def create_manual(db: Session, actor: Actor, data: dict) -> Notice:
    clean = _clean(db, actor.tenant_id, data)
    nid = uuid.uuid4()
    n = Notice(id=nid, tenant_id=actor.tenant_id, owning_app=HUB_APP, record_type="notice", record_id=str(nid),
               created_by=actor.label, updated_by=actor.label, hearing_dates=[])
    _apply(n, clean, MANUAL_FIELDS)
    db.add(n)
    db.flush()
    record(db, actor, "notice.created", n, f"Recorded a {AUTHORITY_LABELS.get(n.authority)} {n.kind} in PracHub",
           metadata={"stage": n.stage})
    return n


def patch(db: Session, actor: Actor, n: Notice, data: dict) -> list[str]:
    """Manual entries: any field. App-owned entries: only the engagement link (everything else belongs to the app)."""
    if n.owning_app != HUB_APP:
        other = set(data) - {"engagement_id"}
        if other:
            raise err(409, "owned_by_app", f"This notice is kept in {n.owning_app}; change it there",
                      fields=sorted(other), owning_app=n.owning_app)
        if "engagement_id" in data and data["engagement_id"] and n.party_id is not None:
            data = {**data, "party_id": n.party_id}
            clean = _clean(db, actor.tenant_id, data)
            clean.pop("party_id", None)
        else:
            clean = _clean(db, actor.tenant_id, data)
        changed = _apply(n, clean, ("engagement_id",))
    else:
        clean = _clean(db, actor.tenant_id, data)
        changed = _apply(n, clean, MANUAL_FIELDS)
    if changed:
        n.version += 1
        n.updated_by = actor.label
        n.updated_at = utcnow()
        record(db, actor, "notice.updated", n, f"Updated: {', '.join(changed)}", metadata={"changed_fields": changed, "stage": n.stage})
    return changed


# ---------------- reads ----------------
def list_notices(db: Session, tenant_id: str, *, authority: str | None = None, kind: str | None = None, stage: str | None = None,
                 owning_app: str | None = None, assignee_user_id: str | None = None, party_ids: list[uuid.UUID] | None = None,
                 engagement_id: uuid.UUID | None = None, q: str | None = None, open_only: bool = False,
                 include_removed: bool = False) -> list[Notice]:
    stmt = select(Notice).where(Notice.tenant_id == tenant_id)
    if not include_removed:
        stmt = stmt.where(Notice.removed.is_(False))
    if authority:
        stmt = stmt.where(Notice.authority.in_(authority.split(",")))
    if kind:
        stmt = stmt.where(Notice.kind.in_(kind.split(",")))
    if stage:
        stmt = stmt.where(Notice.stage.in_(stage.split(",")))
    elif open_only:
        stmt = stmt.where(Notice.stage.in_(OPEN_STAGES))
    if owning_app:
        stmt = stmt.where(Notice.owning_app == owning_app)
    if assignee_user_id == "none":
        stmt = stmt.where(Notice.assignee_user_id.is_(None))
    elif assignee_user_id:
        stmt = stmt.where(Notice.assignee_user_id == assignee_user_id)
    if party_ids is not None:
        stmt = stmt.where(Notice.party_id.in_(party_ids))
    if engagement_id:
        stmt = stmt.where(Notice.engagement_id == engagement_id)
    if q:
        like = f"%{q.strip().lower()}%"
        party_match = select(Party.id).where(Party.tenant_id == tenant_id, Party.display_name.ilike(like))
        stmt = stmt.where(or_(Notice.reference_no.ilike(like), Notice.subject.ilike(like), Notice.section.ilike(like),
                              Notice.party_label.ilike(like), Notice.party_id.in_(party_match)))
    return list(db.scalars(stmt.order_by(Notice.updated_at.desc())).all())


def in_window(n: Notice, today: date, due_within: int | None, overdue: bool | None) -> bool:
    nd = next_due(n, today)
    if overdue is not None:
        is_over = nd is not None and nd[1] < today
        if overdue != is_over:
            return False
    if due_within is not None:
        # "due in N days": any action date from today to today + N (overdue items are shown by overdue=true)
        return any(today <= d <= today + timedelta(days=due_within) for _, d in due_items(n, today))
    return True


def sort_key(n: Notice, today: date):  # noqa: ANN201
    nd = next_due(n, today)
    return (nd is None, nd[1] if nd else date.max, n.reference_no)


def summary(db: Session, tenant_id: str, today: date) -> dict:
    rows = list_notices(db, tenant_id, open_only=True)
    out = {"open": len(rows), "overdue": 0, "due_7": 0, "due_30": 0, "by_authority": {}}
    for n in rows:
        out["by_authority"][n.authority] = out["by_authority"].get(n.authority, 0) + 1
        if in_window(n, today, None, True):
            out["overdue"] += 1
        if in_window(n, today, 7, None):
            out["due_7"] += 1
        if in_window(n, today, 30, None):
            out["due_30"] += 1
    return out


def people(db: Session, tenant_id: str) -> list[dict]:
    rows = db.scalars(select(User).where(User.tenant_id == tenant_id, User.is_active.is_(True), User.level.in_(LEVELS))
                      .order_by(User.display_name)).all()
    return [{"user_id": u.pracauth_user_id, "name": u.display_name or u.email, "level": u.level} for u in rows]


def repoint_party(db: Session, merged_id: uuid.UUID, survivor_id: uuid.UUID) -> int:
    """Party merge (contract 1): register entries follow the survivor, like engagements (D-29)."""
    return db.execute(update(Notice).where(Notice.party_id == merged_id).values(party_id=survivor_id)).rowcount or 0

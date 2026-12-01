"""Client 360 and the practice dashboard (gap1 P2-08; decisions D-P208-5 to D-P208-8).

Client 360 (`GET /api/parties/{pid}/360`):
* PracHub's own panels, in process: profile, identifiers (masked to the last 4), related parties and groups, engagements,
  due dates (compliance calendar, P1-07), notices (register, P1-04), recent correspondence (P1-06). Engagements, due dates,
  notices and correspondence need a real PracHub grant, as on their own pages; a notice owned by another app is shown only
  to people who hold that app's grant (or platform admins), so nothing appears that the person could not open there.
* Other apps' panels, live (PLATFORM-CONTRACTS.md "Party 360 feed (gap1 P2-08)"): every enabled app that declares
  `party_360` in its manifest and for which the person holds a grant is asked in parallel with the person's own PracAuth
  token; each app has its own timeout and fails closed on its own (a bad answer drops that app only). Nothing is stored.

Practice dashboard (`GET /api/practice-dashboard`): engagements by status, overdue engagements, notices due, unbilled work,
by owner. PracHub data only.
"""
from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (AppRegistration, ClientProfile, Engagement, EngagementLink, Notice, Party, PartyGroup,
                      PartyGroupMember, PartyRelationship, User)
from . import comms as C
from . import engagements as E
from . import net
from . import notices as N
from . import parties as P
from . import party_rules as R
from .federated_search import TYPE_RE, mask_value, valid_url

# The panels the batch asks for, by the app that owns the data (others that declare party_360 are shown too).
EXPECTED: list[tuple[str, str, str]] = [
    ("pracworkos", "jobs", "Open jobs"),
    ("pracvault", "documents", "Documents"),
    ("pracfinance", "invoices", "Invoices and outstanding"),
]
MAX_SECTIONS = 10
MAX_ITEMS = 50
OPEN_ENG = ("draft", "active", "on_hold")


def iso(v: datetime | None) -> str | None:
    if v is None:
        return None
    v = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    return v.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def today_ist() -> date:
    return N.today_ist()


def fy_of(d: date) -> str:
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


# ---------------- PracHub's own panels ----------------
def profile(db: Session, p: Party) -> dict:
    cp = p.client_profile
    contacts = [{"kind": c.kind, "value": C.mask(c.value), "is_primary": c.is_primary} for c in p.contacts if c.is_primary]
    addr = next((a for a in p.addresses if a.is_primary), p.addresses[0] if p.addresses else None)
    return {"id": str(p.id), "display_name": p.display_name, "legal_name": p.legal_name, "entity_type": p.entity_type,
            "entity_type_label": R.ENTITY_TYPES.get(p.entity_type, {}).get("label", p.entity_type), "sub_type": p.sub_type,
            "status": p.status, "client_code": cp.client_code if cp else None,
            "client_status": cp.client_status if cp else None,
            "roles": [r.role for r in p.roles if r.until is None],
            "date_of_birth_or_incorporation": p.date_of_birth_or_incorporation.isoformat() if p.date_of_birth_or_incorporation else None,
            "tags": p.tags or [], "kyc_verified": p.kyc_verified,
            "place": ", ".join(x for x in (addr.city if addr else "", R.STATE_CODES.get(addr.state_code or "", "") if addr else "") if x),
            "primary_contacts": contacts, "completeness": P.completeness(p), "updated_at": iso(p.updated_at)}


def identifiers(p: Party) -> list[dict]:
    return [{"type": i.id_type, "value": mask_value(i.value), "status": i.status, "is_primary": i.is_primary}
            for i in sorted(p.identifiers, key=lambda i: (i.status != "active", i.id_type))]


def related(db: Session, p: Party) -> dict:
    rels = db.scalars(select(PartyRelationship).where(
        (PartyRelationship.from_party_id == p.id) | (PartyRelationship.to_party_id == p.id))).all()
    today = date.today()
    items = []
    for r in rels:
        other_id = r.to_party_id if r.from_party_id == p.id else r.from_party_id
        other = db.get(Party, other_id)
        if other is None or other.tenant_id != p.tenant_id:
            continue
        spec = R.REL_TYPES.get(r.rel_type, {})
        outgoing = r.from_party_id == p.id
        items.append({"party_id": str(other.id), "display_name": other.display_name, "entity_type": other.entity_type,
                      "relation": (r.rel_type if outgoing else spec.get("inverse", r.rel_type)).replace("_", " "),
                      "active": r.to_date is None or r.to_date > today, "designation": r.designation})
    items.sort(key=lambda x: (not x["active"], x["display_name"]))
    groups = db.execute(select(PartyGroup.id, PartyGroup.name, PartyGroup.kind).join(
        PartyGroupMember, PartyGroupMember.group_id == PartyGroup.id).where(PartyGroupMember.party_id == p.id)).all()
    out_groups = []
    for gid, name, kind in groups:
        members = db.execute(select(Party.id, Party.display_name).join(PartyGroupMember, PartyGroupMember.party_id == Party.id)
                             .where(PartyGroupMember.group_id == gid, Party.id != p.id).limit(20)).all()
        out_groups.append({"id": str(gid), "name": name, "kind": kind,
                           "members": [{"party_id": str(m[0]), "display_name": m[1]} for m in members]})
    return {"relationships": items, "groups": out_groups}


def engagements(db: Session, p: Party) -> list[dict]:
    rows = db.scalars(E.list_query(p.tenant_id, party_ids=E.party_ids_with_merged(db, p))
                      .order_by(Engagement.created_at.desc())).all()
    out = []
    for e in rows:
        total, done = E.checklist_progress(e)
        kinds: dict[str, int] = {}
        for k in db.scalars(select(EngagementLink.kind).where(EngagementLink.engagement_id == e.id)):
            kinds[k] = kinds.get(k, 0) + 1
        out.append({"id": str(e.id), "reference": e.reference, "title": e.title, "status": e.status,
                    "owner_name": e.owner_name or None, "start_date": e.start_date.isoformat() if e.start_date else None,
                    "end_date": e.end_date.isoformat() if e.end_date else None, "setup_done": done, "setup_total": total,
                    "links": kinds, "services": [s.service.code for s in e.services if s.service]})
    return out


def due_dates(db: Session, p: Party, today: date) -> dict:
    """Compliance calendar items from 30 days back to 90 days ahead (this FY and, near the year end, the next)."""
    from . import compliance as CE

    lo, hi = today - timedelta(days=30), today + timedelta(days=90)
    fys = sorted({fy_of(lo), fy_of(today), fy_of(hi)})
    items, needs_input, unverified = [], 0, 0
    for fy in fys:
        cal = CE.calendar(db, p, fy)
        needs_input = max(needs_input, len(cal.get("needs_input") or []))
        for it in cal.get("items") or []:
            d = it.get("due_date")
            if not d or not (lo.isoformat() <= d <= hi.isoformat()):
                continue
            unverified += 0 if it.get("verified") else 1
            items.append({"rule_code": it.get("rule_code"), "title": it.get("title") or it.get("rule_code"),
                          "form": it.get("form"), "period": it.get("period"), "due_date": d,
                          "extended": bool(it.get("extension")), "verified": bool(it.get("verified")),
                          "overdue": d < today.isoformat(), "linked": len(it.get("links") or [])})
    items.sort(key=lambda i: (i["due_date"], i["rule_code"] or ""))
    from .compliance import UNVERIFIED_WARNING
    return {"items": items[:40], "truncated": len(items) > 40, "needs_input": needs_input,
            "warning": UNVERIFIED_WARNING if unverified else "", "window": {"from": lo.isoformat(), "to": hi.isoformat()}}


def visible_notice(n: Notice, levels: dict[str, str], platform_admin: bool) -> bool:
    """A notice owned by another app is shown only to people who hold that app's grant (never more than the app shows)."""
    return platform_admin or n.owning_app == N.HUB_APP or n.owning_app in levels


def notices(db: Session, p: Party, levels: dict[str, str], platform_admin: bool, today: date) -> dict:
    rows = N.list_notices(db, p.tenant_id, party_ids=E.party_ids_with_merged(db, p))
    shown = [n for n in rows if visible_notice(n, levels, platform_admin)]
    hidden = len(rows) - len(shown)
    shown.sort(key=lambda n: (n.stage == "closed",) + N.sort_key(n, today))
    items = []
    for n in shown[:30]:
        nd = N.next_due(n, today)
        items.append({"id": str(n.id), "authority": N.AUTHORITY_LABELS.get(n.authority, n.authority), "kind": n.kind,
                      "section": n.section, "subject": n.subject, "period": n.period, "stage": n.stage,
                      "owning_app": n.owning_app, "next_due": {"label": N.DUE_KIND_LABELS[nd[0]], "date": nd[1].isoformat(),
                                                               "days": (nd[1] - today).days} if nd else None,
                      "due_level": N.due_level(n, today)})
    return {"items": items, "open": sum(1 for n in shown if n.stage != "closed"), "hidden_other_apps": hidden}


def correspondence(db: Session, p: Party) -> list[dict]:
    rows = C.timeline(db, p.tenant_id, party_ids=E.party_ids_with_merged(db, p), limit=10)
    return [{"id": str(m.id), "direction": m.direction, "channel": m.channel, "subject": m.subject or m.template_code,
             "status": m.status, "to": C.mask(m.to_address) if m.direction == "outbound" else C.mask(m.from_address),
             "source_app": m.source_app, "created_at": iso(m.created_at)} for m in rows]


# ---------------- other apps, live (contract "Party 360 feed (gap1 P2-08)") ----------------
@dataclass
class AppPanel:
    app_key: str
    name: str
    status: str = "error"  # ok | timeout | error | denied | not_offered | no_grant
    detail: str = ""
    web_url: str = ""
    sections: list[dict] = field(default_factory=list)
    ms: int = 0

    def out(self) -> dict:
        return {"app_key": self.app_key, "name": self.name, "status": self.status, "detail": self.detail,
                "web_url": self.web_url, "latency_ms": self.ms, "sections": self.sections}


def feed_url(app: AppRegistration, party_id: str) -> str | None:
    s = (app.manifest or {}).get("party_360")
    if not isinstance(s, dict):
        return None
    path = s.get("url") or "/api/party-360/{party_id}"
    if not isinstance(path, str) or "{party_id}" not in path:
        return None
    path = path.replace("{party_id}", party_id)
    if not valid_url(path):
        return None
    base = app.manifest_url
    base = base[: -len("/api/manifest")] if base.endswith("/api/manifest") else app.api_url.rstrip("/")
    return base.rstrip("/") + path


def _short(v: object, n: int) -> str:
    return str(v)[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def clean_feed(data: object, app_key: str, party_id: str) -> list[dict]:
    """Validate an app's 200 answer; raises ValueError when the answer as a whole breaks the contract."""
    if not isinstance(data, dict) or data.get("app_key") != app_key or str(data.get("party_id")) != party_id \
            or not isinstance(data.get("sections"), list):
        raise ValueError("answer does not follow the party 360 feed contract")
    out = []
    for sec in data["sections"][:MAX_SECTIONS]:
        if not isinstance(sec, dict) or not (isinstance(sec.get("key"), str) and TYPE_RE.match(sec["key"])) \
                or not isinstance(sec.get("title"), str) or not isinstance(sec.get("items"), list):
            raise ValueError("section breaks the contract shape")
        items = []
        for it in sec["items"][:MAX_ITEMS]:
            if not isinstance(it, dict):
                raise ValueError("item is not an object")
            title, url, rid = it.get("title"), it.get("url"), it.get("id")
            if not (isinstance(title, str) and title.strip() and isinstance(rid, (str, int)) and valid_url(url)):
                raise ValueError("item breaks the contract shape")
            amt = it.get("amount")
            items.append({"type": _short(it.get("type"), 40), "id": str(rid)[:64], "title": title.strip()[:300],
                          "status": _short(it.get("status"), 40), "date": _short(it.get("date"), 40),
                          "amount": _short(amt, 30) if amt is not None else None,
                          "snippet": _short(it.get("snippet"), 200), "url": url})
        totals = {}
        for k, v in (sec.get("totals") or {}).items() if isinstance(sec.get("totals"), dict) else []:
            if isinstance(k, str) and TYPE_RE.match(k) and isinstance(v, (str, int, float)) and not isinstance(v, bool):
                totals[k] = str(v)[:40]
        out.append({"key": sec["key"], "title": sec["title"].strip()[:100], "items": items, "totals": totals,
                    "truncated": bool(sec.get("truncated")) or len(sec["items"]) > MAX_ITEMS,
                    "count": int(sec["count"]) if isinstance(sec.get("count"), int) and not isinstance(sec.get("count"), bool) else len(items)})
    return out


def ask(app_key: str, url: str, token: str, party_id: str, timeout: float) -> AppPanel:
    r = AppPanel(app_key=app_key, name=app_key)
    t0 = time.monotonic()
    try:
        with net.client(timeout) as c:
            resp = c.get(url, params={"limit": 10}, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        if resp.status_code in (401, 403):
            r.status, r.detail = "denied", f"HTTP {resp.status_code}"
        elif resp.status_code != 200:
            r.status, r.detail = "error", f"HTTP {resp.status_code}"
        else:
            r.sections, r.status = clean_feed(resp.json(), app_key, party_id), "ok"
    except httpx.TimeoutException:
        r.status, r.detail = "timeout", "no answer in time"
    except (httpx.HTTPError, ValueError) as e:
        r.status, r.detail, r.sections = "error", type(e).__name__, []
    r.ms = int((time.monotonic() - t0) * 1000)
    return r


def federate(db: Session, *, token: str, party_id: str, levels: dict[str, str], platform_admin: bool) -> list[AppPanel]:
    s = get_settings()
    timeout = float(s.client360_app_timeout_s)
    regs = {a.app_key: a for a in db.scalars(select(AppRegistration).where(AppRegistration.enabled.is_(True)))
            if a.app_key != s.app_key}
    expected = {k: name for k, _sec, name in EXPECTED}
    panels: dict[str, AppPanel] = {}
    targets: dict[str, tuple[str, str]] = {}
    keys = list(dict.fromkeys([k for k, _s, _n in EXPECTED] + sorted(regs)))
    for key in keys:
        app = regs.get(key)
        url = feed_url(app, party_id) if app else None
        if url is None:
            if key in expected:
                panels[key] = AppPanel(app_key=key, name=app.name if app else key, status="not_offered",
                                       detail="This app does not offer a client 360 feed yet",
                                       web_url=(app.web_url.rstrip("/") if app else ""))
            continue
        if not platform_admin and key not in levels:
            panels[key] = AppPanel(app_key=key, name=app.name, status="no_grant", detail="You have no access to this app",
                                   web_url=app.web_url.rstrip("/"))
            continue  # never asked (the app would refuse anyway)
        targets[key] = (app.name, url)
        panels[key] = AppPanel(app_key=key, name=app.name, web_url=app.web_url.rstrip("/"))
    if targets:
        pool = ThreadPoolExecutor(max_workers=min(16, len(targets)), thread_name_prefix="client360")
        try:
            futures = {pool.submit(ask, k, url, token, party_id, timeout): k for k, (_n, url) in targets.items()}
            done, _ = wait(futures, timeout=timeout + 1.0)
            for fut, key in futures.items():
                name, _url = targets[key]
                if fut in done and fut.exception() is None:
                    r = fut.result()
                else:
                    r = AppPanel(app_key=key, name=name, status="timeout", detail="no answer in time", ms=int(timeout * 1000))
                r.name, r.web_url = name, panels[key].web_url
                panels[key] = r
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
    order = {k: i for i, k in enumerate(keys)}
    return sorted(panels.values(), key=lambda x: order.get(x.app_key, 999))


def build(db: Session, user: User, p: Party, token: str) -> dict:
    from ..vendor.pracauth_client import LEVELS

    today = today_ist()
    levels = getattr(user, "_app_levels", {}) or {}
    platform_admin = bool(getattr(user, "_platform_admin", False))
    hub = user.level in LEVELS
    denied = {"status": "no_access", "detail": "You need PracHub access to see this panel"}
    out: dict[str, Any] = {"party": profile(db, p), "identifiers": identifiers(p), "related": related(db, p),
                           "generated_at": iso(datetime.now(timezone.utc)), "hub_access": hub}
    if hub:
        out["engagements"] = {"status": "ok", "items": engagements(db, p)}
        try:
            out["due_dates"] = {"status": "ok", **due_dates(db, p, today)}
        except Exception as e:  # noqa: BLE001  (a calendar problem must not hide the other panels)
            out["due_dates"] = {"status": "error", "detail": type(e).__name__, "items": []}
        out["notices"] = {"status": "ok", **notices(db, p, levels, platform_admin, today)}
        out["correspondence"] = {"status": "ok", "items": correspondence(db, p)}
    else:
        for k in ("engagements", "due_dates", "notices", "correspondence"):
            out[k] = {**denied, "items": []}
    apps = federate(db, token=token, party_id=str(p.id), levels=levels, platform_admin=platform_admin)
    out["apps"] = [a.out() for a in apps]
    out["not_answered"] = [a.app_key for a in apps if a.status in ("timeout", "error")]
    return out


# ---------------- practice dashboard ----------------
def dashboard(db: Session, tenant_id: str, *, owner_user_id: str | None, today: date | None = None) -> dict:
    today = today or today_ist()
    engs = list(db.scalars(select(Engagement).where(Engagement.tenant_id == tenant_id)).all())
    links: dict[uuid.UUID, set[str]] = {}
    for eid, kind in db.execute(select(EngagementLink.engagement_id, EngagementLink.kind).where(EngagementLink.tenant_id == tenant_id)):
        links.setdefault(eid, set()).add(kind)
    party_names = dict(db.execute(select(Party.id, Party.display_name).where(Party.tenant_id == tenant_id)).all())
    owners: dict[str, dict] = {}

    def row(uid: str | None, name: str) -> dict:
        key = uid or ""
        if key not in owners:
            owners[key] = {"owner_user_id": uid, "owner_name": name or ("Unassigned" if not uid else uid),
                           "engagements_open": 0, "engagements_overdue": 0, "unbilled": 0, "notices_open": 0,
                           "notices_overdue": 0, "notices_due_7": 0}
        elif name and owners[key]["owner_name"] in ("", uid):
            owners[key]["owner_name"] = name
        return owners[key]

    by_status: dict[str, int] = {s: 0 for s in ("draft", "active", "on_hold", "completed", "cancelled")}
    overdue, unbilled = [], []
    for e in engs:
        if owner_user_id and e.owner_user_id != owner_user_id:
            continue
        by_status[e.status] = by_status.get(e.status, 0) + 1
        r = row(e.owner_user_id, e.owner_name)
        brief = {"id": str(e.id), "reference": e.reference, "title": e.title, "status": e.status,
                 "party_id": str(e.party_id), "party_name": party_names.get(e.party_id, ""),
                 "owner_name": e.owner_name or None, "end_date": e.end_date.isoformat() if e.end_date else None}
        if e.status in OPEN_ENG:
            r["engagements_open"] += 1
            if e.end_date and e.end_date < today:
                r["engagements_overdue"] += 1
                overdue.append({**brief, "days_overdue": (today - e.end_date).days})
        k = links.get(e.id, set())
        if e.status in ("active", "on_hold", "completed") and "work" in k and "invoice" not in k:
            r["unbilled"] += 1
            unbilled.append(brief)
    notice_rows = N.list_notices(db, tenant_id, open_only=True,
                                 assignee_user_id=owner_user_id if owner_user_id else None)
    due_soon = []
    n_over = n_7 = 0
    for n in notice_rows:
        r = row(n.assignee_user_id, n.assignee_name)
        r["notices_open"] += 1
        nd = N.next_due(n, today)
        if nd and nd[1] < today:
            r["notices_overdue"] += 1
            n_over += 1
        if N.in_window(n, today, 7, None):
            r["notices_due_7"] += 1
            n_7 += 1
        if nd and nd[1] <= today + timedelta(days=30):
            due_soon.append({"id": str(n.id), "authority": N.AUTHORITY_LABELS.get(n.authority, n.authority),
                             "section": n.section, "subject": n.subject, "stage": n.stage,
                             "party_name": party_names.get(n.party_id, n.party_label) if n.party_id else n.party_label,
                             "assignee_name": n.assignee_name or None, "next_due": {"label": N.DUE_KIND_LABELS[nd[0]],
                                                                                    "date": nd[1].isoformat(), "days": (nd[1] - today).days}})
    overdue.sort(key=lambda x: -x["days_overdue"])
    due_soon.sort(key=lambda x: x["next_due"]["date"])
    unbilled.sort(key=lambda x: x["reference"])
    by_owner = sorted(owners.values(), key=lambda r: (r["owner_user_id"] is None, (r["owner_name"] or "").lower()))
    return {"as_of": today.isoformat(), "owner_user_id": owner_user_id,
            "totals": {"engagements": sum(by_status.values()), "engagements_open": sum(by_status[s] for s in OPEN_ENG),
                       "engagements_overdue": len(overdue), "unbilled": len(unbilled), "notices_open": len(notice_rows),
                       "notices_overdue": n_over, "notices_due_7": n_7},
            "engagements_by_status": by_status, "by_owner": by_owner,
            "overdue_engagements": overdue[:50], "unbilled_engagements": unbilled[:50], "notices_due": due_soon[:50]}


__all__ = ["build", "dashboard", "clean_feed", "feed_url", "EXPECTED", "ClientProfile"]

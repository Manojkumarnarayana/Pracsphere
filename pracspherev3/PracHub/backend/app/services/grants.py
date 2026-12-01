"""Entitlements -> PracAuth grants (ENT-02..04). PracHub never grants access itself; it asks PracAuth.

A change is stored as `pending_sync` first, then pushed. Changing a level grants the new level before revoking every
other level PracAuth holds for that app (read live, so grants made outside PracHub are cleaned up too), so the person
never loses access mid-change. Failures stay pending and the worker retries with backoff.

PracAuth is the source of truth. `sync_people` reads the tenant's people and grants from PracAuth, adopts grants
PracHub has no row for, and reports drift (a local level PracAuth does not hold) instead of silently changing it.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import get_client
from ..config import get_settings
from ..database import utcnow
from ..models import Subscription, User, UserAppAccess
from ..vendor.pracauth_client import LEVELS, PLATFORM_ADMIN, PracAuthUnavailable, app_level


def active_subscription(db: Session, tenant_id: str, app_key: str, today: date | None = None) -> Subscription | None:
    t = today or date.today()
    return db.scalar(select(Subscription).where(Subscription.tenant_id == tenant_id, Subscription.app_key == app_key,
                                                Subscription.valid_from <= t,
                                                or_(Subscription.valid_to.is_(None), Subscription.valid_to >= t))
                     .order_by(Subscription.valid_from.desc()))


def seats_used(db: Session, tenant_id: str, app_key: str, exclude_user=None) -> int:  # noqa: ANN001
    q = select(func.count()).select_from(UserAppAccess).where(UserAppAccess.tenant_id == tenant_id,
                                                               UserAppAccess.app_key == app_key,
                                                               UserAppAccess.state.in_(["active", "pending_sync"]))
    if exclude_user is not None:
        q = q.where(UserAppAccess.user_id != exclude_user)
    return db.scalar(q) or 0


def current(db: Session, user: User, app_key: str) -> UserAppAccess | None:
    return db.scalar(select(UserAppAccess).where(UserAppAccess.user_id == user.id, UserAppAccess.app_key == app_key,
                                                 UserAppAccess.state != "revoked"))


def _pracauth_roles(user: User) -> list[str]:
    found = get_client().find_user(user.tenant_id, user.email) if user.email else None
    if not found or found.get("id") != user.pracauth_user_id:
        raise PracAuthUnavailable("person not found in PracAuth")
    return list(found.get("roles") or [])


def push(db: Session, a: UserAppAccess) -> bool:
    """Try to apply one access row at PracAuth. True = done. Never raises for PracAuth outages."""
    user = db.get(User, a.user_id)
    try:
        c = get_client()
        roles = _pracauth_roles(user)
        if a.state == "pending_sync":
            code, body = c.set_app_level(user.pracauth_user_id, a.app_key, a.level, roles)
            if code != 200:
                raise PracAuthUnavailable(f"grant HTTP {code}: {str(body)[:120]}")
            a.state, a.previous_level = "active", None
        elif a.state == "revoking":
            code, body = c.set_app_level(user.pracauth_user_id, a.app_key, None, roles)
            if code not in (200, 404):
                raise PracAuthUnavailable(f"revoke HTTP {code}")
            a.state, a.revoked_at = "revoked", utcnow()
        a.last_error, a.next_attempt_at = "", None
        return True
    except PracAuthUnavailable as e:
        a.attempts += 1
        a.last_error = str(e)[:300]
        a.next_attempt_at = utcnow() + timedelta(seconds=min(get_settings().grant_retry_max_backoff_s, 2 ** min(a.attempts, 10)))
        return False


def pracauth_people(tenant_id: str) -> list[dict]:
    """Every person in the tenant with their roles (PracAuth admin API, paged). Raises PracAuthUnavailable."""
    out, offset = [], 0
    c = get_client()
    while True:
        r = c._admin("GET", f"/v1/admin/tenants/{tenant_id}/users", params={"limit": 200, "offset": offset})
        if r.status_code != 200:
            raise PracAuthUnavailable(f"user list failed: HTTP {r.status_code}")
        page = (r.json() or {}).get("users") or []
        out += page
        if len(page) < 200:
            return out
        offset += 200


def sync_people(db: Session, tenant_id: str, app_keys: list[str]) -> dict[uuid.UUID, dict[str, str | None]]:
    """Mirror PracAuth people and grants (ENT-05). Returns {user_id: {app_key: PracAuth level}} for drift display."""
    seen: dict[uuid.UUID, dict[str, str | None]] = {}
    for pu in pracauth_people(tenant_id):
        u = db.scalar(select(User).where(User.pracauth_user_id == pu["id"]))
        roles = [r for r in pu.get("roles") or [] if r != PLATFORM_ADMIN]  # explicit grants only
        if u is None:
            u = User(pracauth_user_id=pu["id"], tenant_id=tenant_id, email=(pu.get("email") or "").lower(),
                     display_name=pu.get("display_name") or "", level=app_level(roles, "prachub") or "none")
            db.add(u)
            db.flush()
        levels = {k: app_level(roles, k) for k in app_keys}
        seen[u.id] = levels
        for k, lv in levels.items():
            if k == "prachub":
                continue  # PracHub's own level is applied from the token at every request
            a = current(db, u, k)
            if a is None and lv in LEVELS:
                db.add(UserAppAccess(tenant_id=tenant_id, user_id=u.id, app_key=k, level=lv, state="active",
                                     granted_by="PracAuth (existing grant)"))
    db.flush()
    return seen


def retry_pending(db: Session) -> dict[str, int]:
    rows = db.scalars(select(UserAppAccess).where(UserAppAccess.state.in_(["pending_sync", "revoking"]),
                                                  or_(UserAppAccess.next_attempt_at.is_(None),
                                                      UserAppAccess.next_attempt_at <= utcnow()))).all()
    done = sum(1 for a in rows if push(db, a))
    db.commit()
    return {"tried": len(rows), "done": done}


def expire_subscriptions(db: Session, today: date | None = None) -> int:
    """ENT-06: after valid_to + grace_days, revoke every grant for that tenant/app."""
    t = today or date.today()
    n = 0
    for s in db.scalars(select(Subscription).where(Subscription.valid_to.is_not(None))).all():
        if s.valid_to + timedelta(days=s.grace_days) >= t:
            continue
        if active_subscription(db, s.tenant_id, s.app_key, t):
            continue  # renewed by a newer subscription
        for a in db.scalars(select(UserAppAccess).where(UserAppAccess.tenant_id == s.tenant_id, UserAppAccess.app_key == s.app_key,
                                                        UserAppAccess.state.in_(["active", "pending_sync"]))).all():
            a.state = "revoking"
            push(db, a)
            n += 1
    db.commit()
    return n

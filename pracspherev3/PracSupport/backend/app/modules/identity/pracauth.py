"""PracSphere central sign-in (PracAuth, spec 09 "user governance") for PracSupport.

AUTH_MODE=local (default) keeps PracSupport's own HS256 login unchanged.
AUTH_MODE=pracauth makes PracAuth (https://auth.db2.in) the only identity
provider for firm staff:

* login / refresh / logout / MFA ticket exchange are delegated to PracAuth;
* bearer tokens are PracAuth EdDSA access tokens verified locally against
  the PracAuth JWKS (iss, aud=pracsphere, exp, tid);
* every authenticated request is gated on
  ``app_level(roles, "pracsupport")``; no grant -> 403 app_access_denied;
* the local user is linked by ``pracauth_user_id`` (else by e-mail) or
  created just in time in the default tenant, and the PracAuth level is
  mapped onto PracSupport's seeded roles (see LEVEL_* below and
  docs/PRACAUTH.md). Teams, queues, groups and extra roles stay local.

Customers (persona "client", the client portal) are not firm staff and are
out of scope of spec 09: they keep their local PracSupport password and
HS256 tokens even in pracauth mode. Such tokens are only accepted for
unlinked client-persona users.
"""

from __future__ import annotations

import asyncio
import logging
import os
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.identity import tenant_memberships, tenants, users

from app.vendor.pracauth_client import (
    AuthError,
    PracAuthClient,
    PracAuthUnavailable,
    Principal,
)
from app.vendor.pracauth_client.governance import LEVELS, app_level

logger = logging.getLogger("pracsupport.pracauth")

__all__ = [
    "AuthError",
    "PracAuthUnavailable",
    "AppAccessDenied",
    "ACCESS_DENIED_MESSAGE",
    "is_pracauth_mode",
]


ACCESS_DENIED_MESSAGE = (
    "You do not have access to PracSupport. Ask your administrator."
)

CUSTOMER_PERSONA = "client"

# ---------------------------------------------------------------- mapping
# Spec 09 level -> PracSupport seeded roles (identity/seed_roles.py).
#
#   admin   : platform_admin is always applied (the "*" superuser role);
#             the default-tenant membership becomes tenant_admin.
#   manager : no admin-tier roles; when the user holds no manager-tier
#             role, support_manager is added.
#   member  : no admin-tier or manager-tier roles; a user without any
#             role gets employee (self-service portal) and is given
#             agent/developer/operations roles locally by an admin.
#   viewer  : only the employee self-service role is kept (PracSupport
#             has no read-only seeded role; employee is the least
#             privileged internal role).
#
# Roles above the ceiling are removed on every request, so a downgrade
# in PracAuth takes effect at the next token (<= 10 minutes).

ADMIN_TIER_ROLES = frozenset({"platform_admin", "tenant_admin", "user_admin"})

MANAGER_TIER_ROLES = frozenset(
    {
        "support_manager",
        "service_desk_lead",
        "incident_manager",
        "problem_manager",
        "change_manager",
        "business_process_manager",
        "release_manager",
        "delivery_manager",
        "scrum_master",
        "knowledge_manager",
    }
)

VIEWER_ALLOWED_ROLES = frozenset({"employee"})

LEVEL_BASELINE_ROLE = {
    "admin": "platform_admin",
    "manager": "support_manager",
    "member": "employee",
    "viewer": "employee",
}

LEVEL_PERSONA = {
    "admin": "admin",
    "manager": "agent",
    "member": "employee",
    "viewer": "employee",
}


def plan_role_keys(role_keys: list[str], level: str) -> list[str]:
    """Local role keys after applying the PracAuth level (ceiling + baseline). Order is preserved."""

    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}")

    roles = list(dict.fromkeys(role_keys or []))

    if level == "admin":
        if "platform_admin" not in roles:
            roles.append("platform_admin")
        return roles

    roles = [role for role in roles if role not in ADMIN_TIER_ROLES]

    if level == "manager":
        if not any(role in MANAGER_TIER_ROLES for role in roles):
            roles.append(LEVEL_BASELINE_ROLE["manager"])
        return roles

    if level == "member":
        roles = [role for role in roles if role not in MANAGER_TIER_ROLES]
    else:  # viewer
        roles = [role for role in roles if role in VIEWER_ALLOWED_ROLES]

    if not roles:
        roles.append(LEVEL_BASELINE_ROLE[level])

    return roles


def level_for_local_roles(role_keys: list[str]) -> str:
    """Import direction: the standard level a local user's roles amount to."""

    roles = set(role_keys or [])

    if roles & ADMIN_TIER_ROLES:
        return "admin"
    if roles & MANAGER_TIER_ROLES:
        return "manager"
    if roles - VIEWER_ALLOWED_ROLES - {CUSTOMER_PERSONA}:
        return "member"
    if roles & VIEWER_ALLOWED_ROLES:
        # Employees raise and track their own requests: that is "does the
        # work on own records", i.e. member, not read-only viewer.
        return "member"
    return "viewer"


# ---------------------------------------------------------------- settings


@dataclass(frozen=True)
class PracAuthSettings:
    mode: str
    url: str
    issuer: str
    tenant: str
    tenant_id: str
    app_key: str
    admin_key: str
    email_domain: str
    return_origins: tuple[str, ...]


@lru_cache
def get_settings() -> PracAuthSettings:
    def env(name: str, default: str = "") -> str:
        return (os.getenv(name) or default).strip()

    origins = tuple(
        origin.strip().rstrip("/")
        for origin in env(
            "PRACAUTH_RETURN_ORIGINS",
            "https://support.db2.in",
        ).split(",")
        if origin.strip()
    )

    return PracAuthSettings(
        mode=env("AUTH_MODE", "local").lower(),
        url=env("PRACAUTH_URL"),
        issuer=env("PRACAUTH_ISSUER"),
        tenant=env("PRACAUTH_TENANT", "pracsphere"),
        tenant_id=env("PRACAUTH_TENANT_ID"),
        app_key=env("PRACAUTH_APP_KEY", "pracsupport"),
        admin_key=env("PRACAUTH_ADMIN_KEY"),
        email_domain=env("PRACAUTH_EMAIL_DOMAIN", "db2.in"),
        return_origins=origins,
    )


def is_pracauth_mode() -> bool:
    return get_settings().mode == "pracauth"


_client: PracAuthClient | None = None


def get_client() -> PracAuthClient:
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.url:
            raise PracAuthUnavailable("AUTH_MODE=pracauth requires PRACAUTH_URL")
        _client = PracAuthClient(
            settings.url,
            issuer=settings.issuer or None,
            tenant=settings.tenant or None,
            admin_key=settings.admin_key or None,
        )
    return _client


def set_client(client: PracAuthClient | None) -> None:
    """Tests inject a client wired to FakePracAuth."""

    global _client
    _client = client


async def call(fn, *args, **kwargs):
    """Run a blocking PracAuthClient call off the event loop."""

    return await asyncio.to_thread(fn, *args, **kwargs)


def login_email(value: str) -> str:
    text = value.strip()
    domain = get_settings().email_domain
    if "@" not in text and domain:
        text = f"{text}@{domain}"
    return text


def return_to_for(requested: str | None) -> str | None:
    allowed = get_settings().return_origins
    if requested and requested.strip().rstrip("/") in allowed:
        return requested.strip().rstrip("/")
    return allowed[0] if allowed else None


def is_pracauth_token(token: str) -> bool:
    """PracAuth access tokens are EdDSA JWTs; PracSupport's own are HS256."""

    import jwt

    try:
        return jwt.get_unverified_header(token).get("alg") == "EdDSA"
    except jwt.PyJWTError:
        return False


def is_pracauth_refresh_token(token: str) -> bool:
    return token.startswith("pa_rt_")


class AppAccessDenied(Exception):
    """Valid PracAuth session without an app:pracsupport:<level> grant."""


# ---------------------------------------------------------------- mapping to the local user


async def verify(token: str) -> Principal:
    principal = await call(get_client().verify, token)
    settings = get_settings()
    if settings.tenant_id and principal.tenant_id != settings.tenant_id:
        raise AuthError("token belongs to another tenant")
    return principal


async def _default_tenant():
    from app.modules.tenancy.service import DEFAULT_TENANT_KEY

    return await q.get(await current_pg(), tenants, tenants.c.key == DEFAULT_TENANT_KEY)


async def _apply_level(user: dict[str, Any], level: str) -> dict[str, Any]:
    """Re-apply the level's roles and tenant admin flag; writes only when something changes."""

    current = list(user.get("role_keys") or [])
    planned = plan_role_keys(current, level)

    if planned == current and user.get("pracauth_level") == level:
        return user

    now = datetime.now(UTC)
    updates: dict[str, Any] = {
        "role_keys": planned,
        "pracauth_level": level,
        "pracauth_synced_at": now,
        "updated_at": now,
    }

    pg = await current_pg()
    tm = tenant_memberships

    await q.update_one(pg, users, users.c.id == str(user["_id"]), set_=updates)

    user_id = str(user["_id"])

    if level == "admin":
        tenant = await _default_tenant()
        if tenant is not None:
            await q.update(
                pg, tm, tm.c.user_id == user_id, tm.c.tenant_id == str(tenant["_id"]),
                set_={"workspace_role": "tenant_admin", "updated_at": now},
            )
    else:
        await q.update(
            pg, tm, tm.c.user_id == user_id, tm.c.workspace_role == "tenant_admin",
            set_={"workspace_role": "member", "updated_at": now},
        )

    if planned != current:
        logger.info(
            "PracAuth level %s applied to user %s: roles %s -> %s",
            level,
            user_id,
            current,
            planned,
        )

    return {**user, **updates}


async def _profile(principal: Principal, token: str, profile: dict[str, Any] | None):
    if profile and profile.get("email") and str(profile.get("id", principal.sub)) == principal.sub:
        return profile
    code, me = await call(get_client().me, token)
    if code != 200 or not me.get("email"):
        raise AuthError("cannot resolve PracAuth profile")
    return me


async def user_for_principal(
    principal: Principal,
    token: str,
    *,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gate on the app grant, then link/create the local user and apply the level. Returns the raw user document."""

    level = app_level(principal.roles, get_settings().app_key)
    if level is None:
        raise AppAccessDenied()

    pg = await current_pg()
    user = await q.get(pg, users, users.c.pracauth_user_id == str(principal.sub))

    if user is None:
        me = await _profile(principal, token, profile)
        email = str(me["email"]).strip()
        email_normalized = email.lower()
        user = await q.get(pg, users, users.c.email_normalized == email_normalized)

        if user is not None:
            if user.get("pracauth_user_id") and user["pracauth_user_id"] != principal.sub:
                raise AuthError("local user is linked to a different PracAuth account")
            if user.get("persona") == CUSTOMER_PERSONA:
                # Customer accounts are out of scope of central sign-in; never
                # turn a client-portal login into a staff account silently.
                raise AuthError("local account is a customer account")
            await q.update_one(
                pg, users, users.c.id == str(user["_id"]),
                set_={"pracauth_user_id": principal.sub, "updated_at": datetime.now(UTC)},
            )
            user["pracauth_user_id"] = principal.sub
            logger.info("Linked PracAuth user %s to local user %s", principal.sub, user["_id"])
        else:
            user = await _create_user(principal, me, level)

    if not user.get("active", False):
        raise AuthError("local user is inactive")

    return await _apply_level(user, level)


async def _create_user(principal: Principal, me: dict[str, Any], level: str):
    from app.modules.tenancy.service import ensure_default_tenant_membership

    email = str(me["email"]).strip()
    now = datetime.now(UTC)
    role_keys = plan_role_keys([], level)
    display_name = str(me.get("display_name") or "").strip() or email.split("@")[0]

    document = {
        "email": email,
        "email_normalized": email.lower(),
        "display_name": display_name if len(display_name) >= 2 else email,
        "persona": LEVEL_PERSONA[level],
        # Unusable: passwords live only in PracAuth.
        "password_hash": "!pracauth:" + secrets.token_hex(8),
        "role_keys": role_keys,
        "group_ids": [],
        "active": True,
        "pracauth_user_id": principal.sub,
        "pracauth_level": level,
        "pracauth_synced_at": now,
        "created_by": "pracauth-jit",
        "created_at": now,
        "updated_at": now,
    }

    pg = await current_pg()

    try:
        async with pg.begin_nested():
            created = await q.insert(pg, users, document)
    except IntegrityError:
        # Concurrent first requests for the same person.
        user = await q.get(pg, users, users.c.pracauth_user_id == principal.sub)
        if user is None:
            raise AuthError("cannot map PracAuth user")
        return user

    await ensure_default_tenant_membership(
        user_id=str(created["_id"]),
        role_keys=role_keys,
    )

    logger.info("Created local user %s for PracAuth user %s (level %s)", created["_id"], principal.sub, level)

    return await q.get_by_id(pg, users, created["_id"])


async def user_from_bearer(token: str) -> dict[str, Any]:
    """pracauth mode: resolve a bearer token to the raw local user (staff via PracAuth, customers via local HS256)."""

    if is_pracauth_token(token):
        principal = await verify(token)
        return await user_for_principal(principal, token)

    return await customer_user_from_local_token(token)


async def customer_user_from_local_token(token: str) -> dict[str, Any]:
    from app.core.security import decode_token

    try:
        payload = decode_token(token, expected_type="access")
    except ValueError as exc:
        raise AuthError("invalid token") from exc

    subject = str(payload.get("sub") or "")
    user = None
    if subject:
        user = await q.get_by_id(await current_pg(), users, subject)

    if not is_local_customer(user):
        # Staff must sign in through PracAuth in this mode.
        raise AuthError("local tokens are only accepted for customer accounts")

    if payload.get("persona") and payload["persona"] != user.get("persona"):
        raise AuthError("token persona is no longer valid")

    return user


def is_local_customer(user: dict[str, Any] | None) -> bool:
    return bool(
        user
        and user.get("persona") == CUSTOMER_PERSONA
        and not user.get("pracauth_user_id")
    )

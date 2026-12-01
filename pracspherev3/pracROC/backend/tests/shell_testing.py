"""Shared helpers for the global-shell tests (auth account, notifications, search, tenants).

The router functions are called directly against an in-memory SQLite session
holding only the tables they touch, so the tests exercise the real queries
(ownership and tenant filters included) without a live database.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.security import generate_opaque_token, hash_opaque_token, hash_password
from app.core.tenancy import TenantContext
from app.models import Base
from app.models.auth_session import AuthSession
from app.models.client import Client
from app.models.entity import Entity
from app.models.password_reset import PasswordResetToken
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User

TABLES = [
    "tenants",
    "users",
    "roles",
    "tenant_memberships",
    "tenant_settings",
    "auth_sessions",
    "password_reset_tokens",
    "security_audit_events",
    "client_groups",
    "clients",
    "entities",
    "director_kmp_people",
    "director_kmp_appointments",
    "filing_register",
    "documents",
    "notifications",
]

OLD_PASSWORD = "Old-Passw0rd!"
NEW_PASSWORD = "New-Passw0rd!"

# Hashing is deliberately slow; reuse one hash for every seeded user.
_OLD_PASSWORD_HASH = hash_password(OLD_PASSWORD)


def make_session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(
        engine,
        tables=[Base.metadata.tables[name] for name in TABLES],
    )
    return Session(engine)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def make_request(host: str = "203.0.113.10"):
    return SimpleNamespace(
        client=SimpleNamespace(host=host),
        headers={"user-agent": "pytest-agent"},
    )


def make_tenant(db: Session, name: str, *, is_active: bool = True) -> Tenant:
    tenant = Tenant(name=name, slug=f"{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:6]}", is_active=is_active)
    db.add(tenant)
    db.flush()
    return tenant


def make_user(db: Session, email: str, *, full_name: str = "Test User", is_active: bool = True) -> User:
    user = User(
        email=email,
        full_name=full_name,
        password_hash=_OLD_PASSWORD_HASH,
        is_active=is_active,
    )
    db.add(user)
    db.flush()
    return user


def make_membership(
    db: Session,
    tenant: Tenant,
    user: User,
    *,
    role: str = "member",
    is_active: bool = True,
) -> TenantMembership:
    membership = TenantMembership(
        tenant_id=tenant.id,
        user_id=user.id,
        role=role,
        is_active=is_active,
    )
    db.add(membership)
    db.flush()
    return membership


def make_context(tenant: Tenant, user: User, role: str = "member") -> TenantContext:
    return TenantContext(tenant=tenant, membership_role=role, user=user)


def make_auth_session(db: Session, user: User) -> tuple[AuthSession, str]:
    """Returns the stored session and the raw refresh token only the client holds."""
    refresh_token = generate_opaque_token()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_opaque_token(refresh_token),
        user_agent="pytest-agent",
        ip_address="203.0.113.10",
        expires_at=utcnow() + timedelta(days=30),
    )
    db.add(session)
    db.flush()
    return session, refresh_token


def make_reset_token(
    db: Session,
    user: User,
    *,
    expires_in_minutes: int = 30,
    used: bool = False,
) -> tuple[PasswordResetToken, str]:
    """Stores a reset token the way POST /auth/password-reset/request does."""
    raw_token = generate_opaque_token()
    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_opaque_token(raw_token),
        expires_at=utcnow() + timedelta(minutes=expires_in_minutes),
        used_at=utcnow() if used else None,
    )
    db.add(reset)
    db.flush()
    return reset, raw_token


def make_client(db: Session, tenant: Tenant, name: str, **fields) -> Client:
    client = Client(
        tenant_id=tenant.id,
        client_code=fields.pop("client_code", f"CL-{uuid.uuid4().hex[:6]}"),
        name=name,
        **fields,
    )
    db.add(client)
    db.flush()
    return client


def make_entity(db: Session, tenant: Tenant, legal_name: str, **fields) -> Entity:
    entity = Entity(
        tenant_id=tenant.id,
        entity_code=fields.pop("entity_code", f"EN-{uuid.uuid4().hex[:6]}"),
        legal_name=legal_name,
        entity_type=fields.pop("entity_type", "PRIVATE_LIMITED"),
        **fields,
    )
    db.add(entity)
    db.flush()
    return entity

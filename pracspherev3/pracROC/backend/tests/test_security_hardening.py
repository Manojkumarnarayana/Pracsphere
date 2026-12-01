from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.api.v1 import access as access_api
from app.api.v1 import auth as auth_api
from app.api.v1 import rbac as rbac_api
from app.api.v1 import work as work_api
from app.core import rate_limit, tenancy
from app.core.config import Settings, settings
from app.core.permissions import require_permission
from app.core.rate_limit import AttemptLimiter
from app.core.security import create_access_token, decode_access_token
from app.core.tenancy import TenantContext
from app.main import app
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User
from app.schemas.access import MemberUpdate
from app.schemas.work import TaskApprovalCreate, TaskReviewCreate

STRONG_SECRET = "k" * 48
PRODUCTION_OK = {
    "app_env": "production",
    "jwt_secret": STRONG_SECRET,
    "database_url": "postgresql+psycopg://roc_app:S3curePw@db.internal:5432/pracroc",
    "storage_secret_key": "a-real-storage-secret",
    "cors_origins": ["https://roc.example.com"],
}


class FakeResult:
    def __init__(self, value=None):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class FakeDb:
    """Returns queued results from execute() and records statements and added rows."""

    def __init__(self, *results):
        self.results = list(results)
        self.statements = []
        self.added = []

    def execute(self, stmt):
        self.statements.append(stmt)
        return FakeResult(self.results.pop(0) if self.results else None)

    def add(self, row):
        self.added.append(row)

    def commit(self):
        pass

    def refresh(self, row):
        pass

    def close(self):
        pass


def make_user(*, is_superuser=False):
    return User(
        id=uuid4(),
        email="user@example.com",
        full_name="Test User",
        password_hash="x",
        is_active=True,
        is_superuser=is_superuser,
    )


def make_context(role="member", *, is_superuser=False, role_id=None):
    tenant = Tenant(id=uuid4(), name="Demo Firm", slug="demo-firm", is_active=True)
    user = make_user(is_superuser=is_superuser)
    membership = TenantMembership(
        id=uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        role=role,
        role_id=role_id,
        is_active=True,
    )
    return TenantContext(
        tenant=tenant,
        membership_role=role,
        user=user,
        membership=membership,
    )


# --- configuration -----------------------------------------------------------


def test_development_defaults_are_accepted():
    assert Settings(_env_file=None, app_env="development").is_local_environment


@pytest.mark.parametrize(
    "override",
    [
        {"jwt_secret": "change-me-dev-only-jwt-secret-min-32-bytes"},
        {"jwt_secret": "replace-with-a-long-random-secret"},
        {"jwt_secret": "too-short"},
        {"database_url": "postgresql+psycopg://pracroc:pracroc@127.0.0.1:6101/pracroc"},
        {"storage_secret_key": "minio123"},
        {"debug": True},
        {"cors_origins": ["*"]},
    ],
)
def test_production_rejects_insecure_settings(override):
    with pytest.raises(ValueError, match="Insecure configuration"):
        Settings(_env_file=None, **{**PRODUCTION_OK, **override})


def test_production_accepts_secure_settings():
    assert not Settings(_env_file=None, **PRODUCTION_OK).is_local_environment


def test_production_pracauth_requires_tenant_id():
    """E2E audit 1 J10 (D-J10-01): without PRACAUTH_TENANT_ID tokens of every PracAuth tenant were accepted and
    provisioned into this firm's PracROC tenant; outside local environments that configuration must not start."""
    pracauth = {"auth_mode": "pracauth", "pracauth_url": "http://pracauth-api:8001", "pracauth_tenant": "firm"}
    with pytest.raises(ValueError, match="PRACAUTH_TENANT_ID must be set"):
        Settings(_env_file=None, **{**PRODUCTION_OK, **pracauth, "pracauth_tenant_id": ""})
    ok = Settings(_env_file=None, **{**PRODUCTION_OK, **pracauth, "pracauth_tenant_id": "6f1c2d3e-0000-4000-8000-000000000001"})
    assert ok.auth_mode == "pracauth"


@pytest.mark.parametrize("algorithm", ["none", "RS256", "hs256"])
def test_jwt_algorithm_is_allowlisted(algorithm):
    with pytest.raises(ValueError, match="JWT_ALGORITHM"):
        Settings(_env_file=None, jwt_algorithm=algorithm)


# --- access tokens -----------------------------------------------------------


def encode(payload):
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def test_access_token_round_trip():
    user_id = uuid4()
    assert decode_access_token(create_access_token(user_id))["sub"] == str(user_id)


def test_non_access_token_type_is_rejected():
    now = datetime.now(timezone.utc)
    token = encode(
        {
            "sub": str(uuid4()),
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
            "type": "password_reset",
        }
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_token_without_expiry_is_rejected():
    now = datetime.now(timezone.utc)
    token = encode({"sub": str(uuid4()), "iat": int(now.timestamp()), "type": "access"})

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


# --- attempt limiter ---------------------------------------------------------


def test_attempt_limiter_blocks_and_expires(monkeypatch):
    clock = {"now": 1000.0}
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: clock["now"])

    limiter = AttemptLimiter(max_attempts=3, window_seconds=60)

    for _ in range(2):
        limiter.record("k")
    assert not limiter.is_blocked("k")

    limiter.record("k")
    assert limiter.is_blocked("k")
    assert limiter.retry_after("k") > 0
    assert not limiter.is_blocked("other")

    clock["now"] += 61
    assert not limiter.is_blocked("k")


def test_attempt_limiter_reset():
    limiter = AttemptLimiter(max_attempts=1, window_seconds=60)
    limiter.record("k")
    assert limiter.is_blocked("k")

    limiter.reset("k")
    assert not limiter.is_blocked("k")


# --- HTTP layer --------------------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    for limiter in (
        auth_api.login_account_limiter,
        auth_api.login_client_limiter,
        auth_api.password_reset_limiter,
    ):
        limiter.clear()

    app.dependency_overrides[get_db] = lambda: FakeDb()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_security_headers_are_set(client):
    response = client.get("/health")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_api_responses_are_not_cacheable(client):
    response = client.get(f"{settings.api_prefix}/auth/me")

    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"


def preflight(client, *, method="GET", headers="authorization,x-tenant-id"):
    return client.options(
        f"{settings.api_prefix}/clients",
        headers={
            "Origin": settings.cors_origins[0],
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": headers,
        },
    )


def test_cors_allows_application_headers(client):
    response = preflight(client)

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == settings.cors_origins[0]


def test_cors_rejects_unlisted_methods_and_headers(client):
    assert preflight(client, method="TRACE").status_code == 400
    assert preflight(client, headers="x-evil-header").status_code == 400


def test_cors_rejects_unknown_origin(client):
    response = client.options(
        f"{settings.api_prefix}/clients",
        headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers


def test_login_is_throttled_after_repeated_failures(client, monkeypatch):
    monkeypatch.setattr(auth_api, "authenticate_user", lambda db, email, password: None)
    body = {"email": "victim@example.com", "password": "wrong-password"}
    url = f"{settings.api_prefix}/auth/login"

    for _ in range(settings.login_max_attempts):
        assert client.post(url, json=body).status_code == 401

    blocked = client.post(url, json=body)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0

    # A different account from the same client is still allowed to try.
    other = {"email": "someone-else@example.com", "password": "wrong-password"}
    assert client.post(url, json=other).status_code == 401


def test_password_reset_requests_are_throttled(client):
    url = f"{settings.api_prefix}/auth/password-reset/request"
    body = {"email": "victim@example.com"}

    for _ in range(settings.password_reset_max_requests):
        assert client.post(url, json=body).status_code == 200

    assert client.post(url, json=body).status_code == 429


def test_refresh_is_refused_for_deactivated_user(client, monkeypatch):
    session = SimpleNamespace(
        revoked_at=None,
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        user=SimpleNamespace(id=uuid4(), is_active=False),
    )
    monkeypatch.setattr(auth_api, "get_session_by_refresh_token", lambda db, token: session)

    response = client.post(
        f"{settings.api_prefix}/auth/refresh",
        json={"refresh_token": "any-token"},
    )

    assert response.status_code == 401
    assert session.revoked_at is not None


# --- tenancy and permissions -------------------------------------------------


def test_tenant_context_carries_caller_and_membership(monkeypatch):
    context = make_context("admin")
    monkeypatch.setattr(tenancy, "get_tenant", lambda db, tenant_id: context.tenant)
    monkeypatch.setattr(
        tenancy,
        "get_membership",
        lambda db, tenant_id, user_id: context.membership,
    )

    resolved = tenancy.get_tenant_context(
        x_tenant_id=str(context.tenant.id),
        db=FakeDb(),
        current_user=context.user,
    )

    assert resolved.user is context.user
    assert resolved.membership is context.membership
    assert resolved.membership_role == "admin"


def test_permission_check_denies_member_without_role():
    db = FakeDb()

    with pytest.raises(HTTPException) as excinfo:
        require_permission("clients.write")(context=make_context("member"), db=db)

    assert excinfo.value.status_code == 403
    assert db.statements == []


def test_permission_check_uses_only_the_callers_role():
    role_id = uuid4()
    context = make_context("member", role_id=role_id)
    db = FakeDb("clients.write")

    assert require_permission("clients.write")(context=context, db=db) is context

    compiled = db.statements[0].compile()
    assert role_id in compiled.params.values()
    assert context.tenant.id in compiled.params.values()
    # Must filter on the caller's single role, not an IN over every member's role.
    assert " IN " not in str(compiled)
    assert "tenant_memberships" not in str(compiled)


def test_permission_check_denies_when_role_lacks_permission():
    context = make_context("member", role_id=uuid4())

    with pytest.raises(HTTPException) as excinfo:
        require_permission("clients.write")(context=context, db=FakeDb(None))

    assert excinfo.value.status_code == 403


# --- RBAC and access administration -----------------------------------------


def test_tenant_owner_cannot_write_global_permission_catalog():
    with pytest.raises(HTTPException) as excinfo:
        rbac_api.require_platform_admin(make_context("owner"))

    assert excinfo.value.status_code == 403


def test_platform_admin_can_write_global_permission_catalog():
    rbac_api.require_platform_admin(make_context("owner", is_superuser=True))


def test_admin_cannot_modify_owner_membership():
    context = make_context("admin")
    owner = TenantMembership(
        id=uuid4(),
        tenant_id=context.tenant.id,
        user_id=uuid4(),
        role="owner",
        is_active=True,
    )

    with pytest.raises(HTTPException) as excinfo:
        access_api.update_member(
            membership_id=owner.id,
            payload=MemberUpdate(is_active=False),
            db=FakeDb(owner),
            current_user=context.user,
            context=context,
        )

    assert excinfo.value.status_code == 403
    assert owner.is_active is True


# --- actor identity ----------------------------------------------------------


def test_task_review_is_recorded_against_authenticated_user():
    context = make_context("member")
    task = SimpleNamespace(review_status="PENDING")
    db = FakeDb(task)

    work_api.create_task_review(
        task_id=uuid4(),
        payload=TaskReviewCreate(reviewer_user_id=uuid4(), review_status="approved"),
        db=db,
        context=context,
    )

    assert db.added[0].reviewer_user_id == context.user.id


def test_task_approval_is_recorded_against_authenticated_user():
    context = make_context("member")
    task = SimpleNamespace(approval_status="PENDING")
    db = FakeDb(task)

    work_api.create_task_approval(
        task_id=uuid4(),
        payload=TaskApprovalCreate(approver_user_id=uuid4(), approval_status="approved"),
        db=db,
        context=context,
    )

    assert db.added[0].approver_user_id == context.user.id

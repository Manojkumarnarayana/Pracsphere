"""AUTH_MODE=pracauth (PracSphere central sign-in, PracAuth spec 09) against an in-process FakePracAuth.

Uses a throw-away SQLite file per test (aiosqlite, NullPool) so no Postgres is needed.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.pool import NullPool

from app.auth import pracauth
from app.auth.models import RefreshToken, User
from app.auth.security import create_access_token, hash_password
from app.core.config import settings
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.rbac.models import Permission, Role, role_permissions, user_roles
from app.vendor.pracauth_client import PracAuthClient
from app.vendor.pracauth_client.testing import FakePracAuth

PASSWORD = "correct-horse-battery-1"
TABLES = [User.__table__, RefreshToken.__table__, Role.__table__, Permission.__table__, user_roles, role_permissions]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    path = tmp_path / "praclead.db"
    sync_engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(sync_engine, tables=TABLES)
    async_engine = create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool)
    sessions = async_sessionmaker(async_engine, expire_on_commit=False, autoflush=False)

    async def override_db():
        async with sessions() as session:
            yield session

    fake = FakePracAuth(tenant="pracsphere")
    client = PracAuthClient(fake.issuer, tenant=fake.tenant, admin_key=fake.admin_key, transport=fake.transport())
    pracauth.set_client(client)
    for key, value in {
        "auth_mode": "pracauth",
        "pracauth_url": fake.issuer,
        "pracauth_tenant": fake.tenant,
        "pracauth_tenant_id": fake.tenant_id,
        "pracauth_admin_key": fake.admin_key,
        "pracauth_app_key": "praclead",
        "pracauth_email_domain": "db2.in",
        "pracauth_return_origins": "https://lead.db2.in",
    }.items():
        monkeypatch.setattr(settings, key, value)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as http:
        yield http, fake, sync_engine
    app.dependency_overrides.pop(get_db, None)
    pracauth.set_client(None)
    sync_engine.dispose()


def login(http, email, password=PASSWORD, **extra):
    return http.post("/api/v1/auth/login", json={"email": email, "password": password, **extra})


def local_user(engine, email) -> User | None:
    with Session(engine) as db:
        return db.execute(
            select(User).where(User.email == email).options(selectinload(User.roles))
        ).scalar_one_or_none()


def role_codes(user: User) -> set[str]:
    return {role.code for role in user.roles}


def test_member_login_jit_creates_local_user_with_sales_role(env):
    http, fake, engine = env
    sub = fake.add_user("ann@db2.in", PASSWORD, roles=["app:praclead:member"], display_name="Ann")
    r = login(http, "ann@db2.in")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["refresh_token"].startswith("pa_rt_") and body["expires_in"] == 600
    assert [role["code"] for role in body["user"]["roles"]] == ["sales"]
    me = http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "ann@db2.in"
    user = local_user(engine, "ann@db2.in")
    assert user.pracauth_user_id == sub and user.full_name == "Ann" and not user.is_superuser
    assert user.password_hash.startswith("!pracauth:")


def test_bare_username_gets_email_domain(env):
    http, fake, _ = env
    fake.add_user("bob@db2.in", PASSWORD, roles=["app:praclead:viewer"])
    r = login(http, "bob")
    assert r.status_code == 200, r.text
    assert [role["code"] for role in r.json()["user"]["roles"]] == ["viewer"]


def test_no_grant_is_app_access_denied_and_creates_nothing(env):
    http, fake, engine = env
    fake.add_user("eve@db2.in", PASSWORD, roles=["app:practax:admin", "staff"])
    r = login(http, "eve@db2.in")
    assert r.status_code == 403
    assert r.json()["error"] == "app_access_denied"
    assert local_user(engine, "eve@db2.in") is None
    assert not any(s["alive"] for s in fake.sessions.values())  # the PracAuth session was ended


def test_links_existing_local_user_by_email_and_clears_superuser(env):
    http, fake, engine = env
    with Session(engine) as db:
        db.add(User(email="carl@db2.in", full_name="Carl", password_hash=hash_password(PASSWORD), is_active=True, is_superuser=True))
        db.commit()
    sub = fake.add_user("carl@db2.in", PASSWORD, roles=["app:praclead:manager"])
    r = login(http, "carl@db2.in")
    assert r.status_code == 200, r.text
    user = local_user(engine, "carl@db2.in")
    assert user.pracauth_user_id == sub and not user.is_superuser and role_codes(user) == {"manager"}


def test_platform_admin_is_admin(env):
    http, fake, engine = env
    fake.add_user("root@db2.in", PASSWORD, roles=["platform:admin"])
    assert login(http, "root@db2.in").status_code == 200
    assert role_codes(local_user(engine, "root@db2.in")) == {"admin"}


def test_downgrade_strips_roles_above_the_level(env):
    http, fake, engine = env
    fake.add_user("dana@db2.in", PASSWORD, roles=["app:praclead:admin"])
    tokens = login(http, "dana@db2.in").json()
    assert role_codes(local_user(engine, "dana@db2.in")) == {"admin"}
    fake.users["dana@db2.in"]["roles"] = ["app:praclead:viewer"]
    r = http.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200, r.text
    assert role_codes(local_user(engine, "dana@db2.in")) == {"viewer"}
    fake.users["dana@db2.in"]["roles"] = []
    r = http.post("/api/v1/auth/refresh", json={"refresh_token": r.json()["refresh_token"]})
    assert r.status_code == 403 and r.json()["error"] == "app_access_denied"


def test_member_keeps_marketing_instead_of_sales(env):
    http, fake, engine = env
    fake.add_user("mia@db2.in", PASSWORD, roles=["app:praclead:member"])
    assert login(http, "mia@db2.in").status_code == 200
    with Session(engine) as db:
        user = db.execute(select(User).where(User.email == "mia@db2.in")).scalar_one()
        user.roles = [db.execute(select(Role).where(Role.code == "marketing")).scalar_one()]
        db.commit()
    assert login(http, "mia@db2.in").status_code == 200
    assert role_codes(local_user(engine, "mia@db2.in")) == {"marketing"}


def test_disabled_person_cannot_refresh(env):
    http, fake, _ = env
    fake.add_user("finn@db2.in", PASSWORD, roles=["app:praclead:member"])
    tokens = login(http, "finn@db2.in").json()
    uid = fake.users["finn@db2.in"]["id"]
    assert fake.transport().handle_request(
        __import__("httpx").Request("PATCH", f"{fake.issuer}/v1/admin/users/{uid}/status",
                                    headers={"X-PracAuth-Admin-Key": fake.admin_key}, json={"status": "DISABLED"})
    ).status_code == 204
    r = http.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401


def test_local_inactive_user_is_refused(env):
    http, fake, engine = env
    fake.add_user("gus@db2.in", PASSWORD, roles=["app:praclead:member"])
    tokens = login(http, "gus@db2.in").json()
    with Session(engine) as db:
        db.execute(User.__table__.update().where(User.email == "gus@db2.in").values(is_active=False))
        db.commit()
    r = http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert r.status_code == 403


def test_local_hs256_token_is_refused(env):
    http, _, engine = env
    with Session(engine) as db:
        db.add(User(email="old@db2.in", full_name="Old", password_hash=hash_password(PASSWORD), is_active=True, is_superuser=True))
        db.commit()
    token = create_access_token(subject=str(local_user(engine, "old@db2.in").id)).token
    assert http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert login(http, "old@db2.in").status_code == 401  # not a PracAuth person: no local password fallback


def test_pracauth_down_is_503(env):
    http, fake, _ = env
    fake.add_user("hal@db2.in", PASSWORD, roles=["app:praclead:member"])
    token = login(http, "hal@db2.in").json()["access_token"]
    fake.down = True
    assert login(http, "hal@db2.in").status_code == 503
    pracauth.get_client()._keys.clear()  # force a JWKS fetch so verification needs PracAuth
    assert http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 503


def test_mfa_redirect_and_ticket_exchange(env):
    http, fake, engine = env
    fake.add_user("ivy@db2.in", PASSWORD, roles=["app:praclead:member"], mfa=True)
    r = login(http, "ivy@db2.in", return_to="https://lead.db2.in")
    assert r.status_code == 202 and r.json()["mfa_url"].startswith("https://2fa.test/")
    ticket = fake.complete_mfa("ivy@db2.in")
    r = http.post("/api/v1/auth/mfa/exchange", json={"ticket": ticket})
    assert r.status_code == 200, r.text
    assert local_user(engine, "ivy@db2.in") is not None
    assert http.post("/api/v1/auth/mfa/exchange", json={"ticket": ticket}).status_code == 401  # single use


def test_logout_ends_pracauth_session(env):
    http, fake, _ = env
    fake.add_user("jo@db2.in", PASSWORD, roles=["app:praclead:member"])
    tokens = login(http, "jo@db2.in").json()
    r = http.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]},
                  headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert r.status_code == 200
    assert http.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_admin_create_user_provisions_person_and_grant_in_pracauth(env):
    http, fake, engine = env
    fake.add_user("boss@db2.in", PASSWORD, roles=["app:praclead:admin"])
    auth = {"Authorization": f"Bearer {login(http, 'boss@db2.in').json()['access_token']}"}
    r = http.post("/api/v1/admin/users", headers=auth,
                  json={"email": "new@db2.in", "full_name": "New Person", "password": "a-long-initial-pw-1", "role_codes": ["marketing"]})
    assert r.status_code == 201, r.text
    assert fake.users["new@db2.in"]["roles"] == ["app:praclead:member"]
    user = local_user(engine, "new@db2.in")
    assert user.pracauth_user_id == fake.users["new@db2.in"]["id"] and user.password_hash.startswith("!pracauth:")
    # changing roles in the app moves the PracAuth grant with it
    r = http.post(f"/api/v1/admin/users/{user.id}/roles", headers=auth, json={"role_codes": ["manager"]})
    assert r.status_code == 200, r.text
    assert fake.users["new@db2.in"]["roles"] == ["app:praclead:manager"]
    assert login(http, "new@db2.in", "a-long-initial-pw-1").status_code == 200
    assert role_codes(local_user(engine, "new@db2.in")) == {"manager"}


def test_local_mode_unchanged(env, monkeypatch):
    http, _, engine = env
    monkeypatch.setattr(settings, "auth_mode", "local")
    with Session(engine) as db:
        db.add(User(email="loc@db2.in", full_name="Local", password_hash=hash_password(PASSWORD), is_active=True))
        db.commit()
    r = login(http, "loc@db2.in")
    assert r.status_code == 200, r.text
    tokens = r.json()
    assert tokens["expires_in"] == settings.access_token_expire_minutes * 60
    assert http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}).status_code == 200
    # (local refresh is covered against Postgres by the live check; SQLite returns naive datetimes)
    assert http.post("/api/v1/auth/mfa/exchange", json={"ticket": "tk_whatever"}).status_code == 404
    assert http.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 200


def test_auth_config_announces_hosted_sign_in(env, monkeypatch):
    http, _, _ = env
    monkeypatch.setattr(settings, "pracauth_issuer", "https://auth.db2.in/")
    monkeypatch.setattr(settings, "pracauth_sign_in_origin", "")
    response = http.get("/api/v1/auth/config")
    assert response.status_code == 200
    assert response.json() == {"mode": "pracauth", "sign_in_origin": "https://auth.db2.in"}

    monkeypatch.setattr(settings, "pracauth_sign_in_origin", "https://sso.example.test")
    assert http.get("/api/v1/auth/config").json()["sign_in_origin"] == "https://sso.example.test"


def test_auth_config_local_mode_keeps_the_form(env, monkeypatch):
    http, _, _ = env
    monkeypatch.setattr(settings, "auth_mode", "local")
    assert http.get("/api/v1/auth/config").json() == {"mode": "local", "sign_in_origin": None}


# ---- Account menu: My profile and Account settings (PracAuth pass-through) ----
def test_account_profile_password_and_sessions(env):
    http, fake, _ = env
    fake.add_user("dia@db2.in", PASSWORD, roles=["app:praclead:manager"], display_name="Dia Rao")
    tok = login(http, "dia@db2.in").json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    a = http.get("/api/v1/auth/account", headers=h)
    assert a.status_code == 200, a.text
    assert a.json()["email"] == "dia@db2.in" and a.json()["display_name"] == "Dia Rao" and a.json()["level"] == "manager"
    r = http.post("/api/v1/auth/password", headers=h, json={"current_password": "nope", "new_password": "another-pass-123"})
    assert r.status_code == 400 and "current password" in r.text
    r = http.post("/api/v1/auth/password", headers=h, json={"current_password": PASSWORD, "new_password": "another-pass-123"})
    assert r.status_code == 204, r.text
    s = http.get("/api/v1/auth/sessions", headers=h).json()["sessions"]
    assert len(s) == 1 and s[0]["current"] is True
    assert http.delete("/api/v1/auth/sessions/not-mine", headers=h).status_code == 404


def test_account_needs_sign_in(env):
    http, _, _ = env
    assert http.get("/api/v1/auth/account").status_code == 401

"""Foundation tests every app inherits: sign-in gate, levels, audit + outbox, manifest, service keys, hub client."""
from __future__ import annotations

import pytest
from fastapi import Depends
from sqlalchemy import select

from app import audit, events, hub_client
from app.auth import admin, get_current_user
from app.database import SessionLocal
from app.main import app
from app.models import AuditLog, OutboxEvent, User
from app.service_auth import require_service

from .conftest import APP_KEY


def test_health_and_manifest_are_public(http):
    h = http.get("/api/health").json()
    assert h["status"] == "ok" and h["db"] == "ok" and h["auth_mode"] == "pracauth"
    m = http.get("/api/manifest").json()
    assert m["app_key"] == APP_KEY and m["levels"] == ["admin", "manager", "member", "viewer"]
    assert m["health_url"].endswith("/api/health")
    # PracHub contract 06 s3: these keys are required or registration is refused
    for k in ("manifest_version", "app_key", "name", "web_url", "api_url", "health_url", "version"):
        assert m.get(k) not in (None, ""), k


def test_no_token_is_401(http):
    assert http.get("/api/auth/me").status_code == 401


def test_garbage_token_is_401(http):
    assert http.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_no_grant_is_403_app_access_denied(http, login):
    r = http.get("/api/auth/me", headers=login(None))
    assert r.status_code == 403 and r.json()["error"] == "app_access_denied"


def test_first_request_creates_user_and_audits(http, login):
    r = http.get("/api/auth/me", headers=login("manager", "ann@acme.test", "Ann"))
    assert r.status_code == 200
    body = r.json()
    assert body["level"] == "manager" and body["email"] == "ann@acme.test" and body["display_name"] == "Ann"
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "user.jit_create")) is not None


def test_level_follows_grant(http, login, fake_auth):
    h = login("admin", "bob@acme.test")
    assert http.get("/api/auth/me", headers=h).json()["level"] == "admin"
    u = fake_auth.users["bob@acme.test"]
    u["roles"] = [f"app:{APP_KEY}:viewer"]
    h2 = {"Authorization": "Bearer " + fake_auth.sign(u["id"], roles=u["roles"], sid="s-" + u["id"])}
    assert http.get("/api/auth/me", headers=h2).json()["level"] == "viewer"


def test_audit_requires_manager(http, login):
    assert http.get("/api/audit", headers=login("member")).status_code == 403
    assert http.get("/api/audit", headers=login("manager")).status_code == 200


def test_pracauth_down_is_503(http, login, fake_auth):
    h = login("member", "carl@acme.test")
    fake_auth.down = True
    from app import auth
    auth.get_client()._keys = {}  # force a JWKS fetch
    assert http.get("/api/auth/me", headers=h).status_code == 503


def test_ticket_exchange(http, fake_auth):
    fake_auth.add_user("dee@acme.test", "pw-pw-pw-pw-12", roles=[f"app:{APP_KEY}:member"], display_name="Dee")
    t = fake_auth.complete_mfa("dee@acme.test")
    r = http.post("/api/auth/exchange", json={"ticket": t})
    assert r.status_code == 200 and r.json()["user"]["email"] == "dee@acme.test" and r.json()["refresh_token"]
    assert http.post("/api/auth/exchange", json={"ticket": t}).status_code == 401  # single use


def test_ticket_exchange_without_grant_is_403(http, fake_auth):
    fake_auth.add_user("eve@acme.test", "pw-pw-pw-pw-12", roles=[])
    r = http.post("/api/auth/exchange", json={"ticket": fake_auth.complete_mfa("eve@acme.test")})
    assert r.status_code == 403 and r.json()["error"] == "app_access_denied"


def test_record_writes_audit_and_outbox_and_sender_delivers(http, login, hub):
    http.get("/api/auth/me", headers=login("member", "fay@acme.test"))
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "fay@acme.test"))
        audit.record(db, actor=u, action="thing.create", entity_type="thing", entity_id="t1", label="Thing 1",
                     party_id="p-1", summary="made")
        db.commit()
        import httpx
        with httpx.Client(transport=hub.transport()) as c:
            res = events.send_pending(db, http=c)
    assert res["sent"] >= 2  # jit_create + thing.create
    ev = [e for e in hub.events if e["action"] == "thing.create"][0]
    assert ev["app_key"] == APP_KEY and ev["party_id"] == "p-1" and ev["actor"]["kind"] == "staff"
    with SessionLocal() as db:
        assert db.scalar(select(OutboxEvent).where(OutboxEvent.sent_at.is_(None))) is None


def test_sender_backs_off_on_failure(http, login, hub):
    http.get("/api/auth/me", headers=login("member", "gil@acme.test"))
    hub.ingest_status = 500
    import httpx
    with SessionLocal() as db, httpx.Client(transport=hub.transport()) as c:
        res = events.send_pending(db, http=c)
        assert res["failed"] >= 1
        row = db.scalars(select(OutboxEvent)).first()
        assert row.attempts == 1 and row.sent_at is None and row.next_attempt_at > row.created_at


@pytest.fixture()
def svc_route():
    @app.get("/api/_test/svc")
    def _svc(caller=Depends(require_service("portal"))):
        return {"caller": caller.name}

    @app.get("/api/_test/admin")
    def _adm(user: User = Depends(admin)):
        return {"ok": True}
    yield
    app.router.routes[:] = [r for r in app.router.routes if not getattr(r, "path", "").startswith("/api/_test/")]


def test_service_keys(http, svc_route):
    assert http.get("/api/_test/svc").status_code == 401
    assert http.get("/api/_test/svc", headers={"X-Prac-Service-Key": "wrong"}).status_code == 401
    assert http.get("/api/_test/svc", headers={"X-Prac-Service-Key": "svc-portal"}).json()["caller"] == "pracclientportal"
    assert http.get("/api/_test/svc", headers={"X-Prac-Service-Key": "svc-hub"}).json()["caller"] == "prachub"


def test_admin_dependency(http, svc_route, login):
    assert http.get("/api/_test/admin", headers=login("manager")).status_code == 403
    assert http.get("/api/_test/admin", headers=login("admin")).status_code == 200


def test_hub_client(hub):
    pid = hub.add_party("Ravi Kumar", pan="ABCDE1234F")
    assert hub_client.search_parties("ravi")[0]["id"] == pid
    snap = hub_client.snapshot(hub_client.get_party(pid))
    assert snap == {"party_id": pid, "name": "Ravi Kumar", "entity_type": "individual", "primary_identifier": "ABCDE1234F"}
    assert hub_client.get_party("00000000-0000-0000-0000-000000000000") is None
    hub.down = True
    with pytest.raises(hub_client.HubUnavailable):
        hub_client.search_parties("ravi")


def test_audit_view_shows_only_own_tenant(http, login, fake_auth):
    from app.config import get_settings

    h = login("manager", "own-mgr@acme.test")
    http.get("/api/auth/me", headers=h)  # writes user.jit_create in this firm
    assert any(r["action"] == "user.jit_create" for r in http.get("/api/audit?page_size=200", headers=h).json()["items"])
    if get_settings().pracauth_tenant_id:  # deployment pinned to one firm: other tenants cannot even sign in
        return
    uid = fake_auth.add_user("other-mgr@other.test", "pw-pw-pw-pw-12", roles=[f"app:{APP_KEY}:manager"])
    fake_auth.sessions["s-other"] = {"user": uid, "alive": True}
    other = {"Authorization": "Bearer " + fake_auth.sign(uid, roles=[f"app:{APP_KEY}:manager"], sid="s-other", extra={"tid": "tenant-other"})}
    rows = http.get("/api/audit?page_size=200", headers=other).json()["items"]
    assert all(r["entity_label"] != "own-mgr@acme.test" for r in rows)


def test_manifest_declares_mcp_levels_nav(http):
    """AC-65: the manifest declares mcp, levels and nav (contract 3 and 9)."""
    m = http.get("/api/manifest").json()
    assert m["app_key"] == "pracfrontdesk" and m["name"] == "PracFrontDesk"
    assert m["mcp"] == {"url": "/api/mcp", "transport": "streamable-http"}
    assert m["levels"] == ["admin", "manager", "member", "viewer"]
    paths = {n["path"]: n["min_level"] for n in m["nav"]}
    assert paths["/queue"] == "viewer" and paths["/approvals"] == "manager" and paths["/reports"] == "manager"
    assert m["web_url"] == "http://127.0.0.1:5951" and m["api_url"] == "http://127.0.0.1:8950"


# ---- Account menu: My profile and Account settings (PracAuth pass-through) ----
def test_account_profile_from_pracauth(http, login):
    h = login("admin", email="sai@acme.test", name="Sai Kumar")
    a = http.get("/api/auth/account", headers=h).json()
    assert a["email"] == "sai@acme.test" and a["display_name"] == "Sai Kumar" and a["level"] == "admin"
    assert "mfa_enabled" in a and "email_verified" in a


def test_change_password_wrong_current_and_success(http, login, fake_auth):
    h = login("member")
    r = http.post("/api/auth/password", headers=h, json={"current_password": "nope", "new_password": "a-new-pass-123"})
    assert r.status_code == 400 and "current password" in r.text
    r = http.post("/api/auth/password", headers=h, json={"current_password": "pw-pw-pw-pw-12", "new_password": "short"})
    assert r.status_code == 400
    r = http.post("/api/auth/password", headers=h, json={"current_password": "pw-pw-pw-pw-12", "new_password": "a-new-pass-123"})
    assert r.status_code == 204
    assert fake_auth.users["member@acme.test"]["password"] == "a-new-pass-123"
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.password_changed")) is not None


def test_sessions_list_and_end(http, login, fake_auth):
    h = login("viewer")
    s = http.get("/api/auth/sessions", headers=h).json()["sessions"]
    assert len(s) == 1 and s[0]["current"] is True
    fake_auth.sessions["s-other"] = {"user": fake_auth.users["viewer@acme.test"]["id"], "alive": True}
    s = http.get("/api/auth/sessions", headers=h).json()["sessions"]
    assert len(s) == 2
    assert http.delete("/api/auth/sessions/s-other", headers=h).status_code == 204
    assert http.delete("/api/auth/sessions/s-other", headers=h).status_code == 404
    assert len(http.get("/api/auth/sessions", headers=h).json()["sessions"]) == 1


def test_account_routes_need_sign_in(http):
    assert http.get("/api/auth/account").status_code == 401
    assert http.post("/api/auth/password", json={}).status_code == 401

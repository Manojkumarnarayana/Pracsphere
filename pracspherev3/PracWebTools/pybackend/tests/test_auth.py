"""gap1 P0-01: PracAuth sign-in, ownership of stored SBI extractions, retention and migrations.

Each acceptance criterion of `prompts/gap implementation 1/P0-01-PRACWEBTOOLS-ACCESS.md` has a test here.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import sessionmaker

import app.config as config_module
from app.config import Settings
from app.db import session as db_session
from app.db.models import SbiExtraction, SbiTransaction
from app.main import app
from app.middleware.desktop_token import DESKTOP_TOKEN_HEADER
from app.repositories import sbi_extraction_repository as repo
from app.services import pdf_ocr_jobs, retention
from conftest import FAKE, bearer
from sbi_fixture import build_sbi_pdf

SBI = "/api/tools/bankstatement-extractor/sbi-v1"
PUBLIC = {("GET", "/health"), ("GET", "/api/health"), ("GET", "/api/manifest"),
          ("POST", "/api/auth/exchange"), ("POST", "/api/auth/refresh")}


@pytest.fixture
def settings(monkeypatch, tmp_path):
    def make(**kw):
        s = Settings(_env_file=None, database_url=f"sqlite:///{(tmp_path / 't.db').as_posix()}", **kw)
        monkeypatch.setattr(config_module, "settings", s)
        db_session.init_db(s.database_url)  # migrations, on a temp file (never ./data/sbi_extractions.db)
        return s
    return make


@pytest.fixture
def client(settings):
    settings()
    return TestClient(app)


def _concrete(path: str) -> str:
    return (path.replace("{extraction_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{transaction_id}", "1").replace("{job_id}", "job"))


def _api_routes(routes):
    """Flatten app.routes (FastAPI 0.16x keeps included routers as `_IncludedRouter`; no prefix is added at include)."""
    for r in routes:
        if isinstance(r, APIRoute):
            yield r
        elif hasattr(r, "original_router"):
            yield from _api_routes(r.original_router.routes)


def _upload(client, headers, name="UAT-GAP1-P0-01.pdf"):
    r = client.post(f"{SBI}/extract", headers=headers, files={"file": (name, build_sbi_pdf(), "application/pdf")})
    assert r.status_code == 200, r.text
    return r.json()


# ---- AC1: every route except health and manifest answers 401 without a PracAuth session ----

def test_every_non_public_route_needs_a_session(client):
    checked = 0
    for route in _api_routes(app.routes):
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) in PUBLIC:
                continue
            r = client.request(method, _concrete(route.path))
            assert r.status_code == 401, (method, route.path, r.status_code)
            assert r.headers.get("www-authenticate") == "Bearer"
            checked += 1
    assert checked >= 40  # every tools route plus /api/auth/me and /api/auth/logout


def test_public_routes_stay_open(client):
    assert client.get("/health").status_code == 200
    assert client.get("/api/manifest").status_code == 200
    h = client.get("/api/health").json()
    assert h["auth_mode"] == "pracauth" and h["sign_in_origin"] == "https://auth.db2.in"


@pytest.mark.parametrize("bad", ["Bearer not-a-jwt", "Basic dXNlcjpwYXNz", "Bearer "])
def test_malformed_credentials_are_401(client, bad):
    assert client.get(f"{SBI}/extractions", headers={"Authorization": bad}).status_code == 401


def test_expired_wrong_issuer_and_wrong_audience_tokens_are_401(client):
    for kw in ({"ttl": -120}, {"iss": "https://evil.test"}, {"aud": "other"}, {"scp": "mfa_enroll"}):
        assert client.get(f"{SBI}/extractions", headers=bearer("admin", **kw)).status_code == 401, kw


def test_no_grant_is_403_app_access_denied(client):
    r = client.get(f"{SBI}/extractions", headers=bearer(None, roles=["app:pracroc:admin"]))
    assert r.status_code == 403 and r.json()["error"] == "app_access_denied"


def test_platform_admin_is_admin_here(client):
    uid = FAKE.add_user("root@acme.test", "pw-pw-pw-pw-12", roles=["platform:admin"], display_name="Root")
    h = bearer(roles=["platform:admin"], user=uid)
    assert client.get("/api/auth/me", headers=h).json()["level"] == "admin"


def test_pracauth_down_fails_closed_with_503(client):
    from app import auth
    from app.vendor.pracauth_client import PracAuthClient

    auth.set_client(PracAuthClient("http://pracauth.test", issuer="http://pracauth.test", transport=FAKE.transport()))
    FAKE.down = True  # fresh client, empty JWKS cache, PracAuth unreachable
    assert client.get(f"{SBI}/extractions", headers=bearer("admin")).status_code == 503


def test_tenant_pin_refuses_other_tenant(settings):
    settings(pracauth_tenant_id="tenant-a")
    c = TestClient(app)
    assert c.get(f"{SBI}/extractions", headers=bearer("admin", tenant="tenant-b")).status_code == 401
    assert c.get(f"{SBI}/extractions", headers=bearer("admin", tenant="tenant-a")).status_code == 200


def test_viewer_can_run_tools_but_not_store_extractions(client):
    v = bearer("viewer")
    r = client.post(f"{SBI}/extract", headers=v, files={"file": ("a.pdf", build_sbi_pdf(), "application/pdf")})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "insufficient_level"
    r = client.post("/api/tools/pdf-tools/inspect", headers=v, files={"file": ("a.pdf", build_sbi_pdf(), "application/pdf")})
    assert r.status_code == 200


# ---- AC2: user A cannot list, download or delete user B's extraction; other tenant 404 ----

def test_owner_round_trip(client):
    a = bearer("member", user="alice")
    stored = _upload(client, a)
    eid = stored["id"]
    assert [x["id"] for x in client.get(f"{SBI}/extractions", headers=a).json()] == [eid]
    assert client.get(f"{SBI}/extractions/{eid}", headers=a).status_code == 200
    pdf = client.get(f"{SBI}/extractions/{eid}/pdf", headers=a)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    tid = stored["transactions"][0]["id"]
    assert client.patch(f"{SBI}/extractions/{eid}/transactions/{tid}/remarks", headers=a,
                        json={"remarks": "checked"}).status_code == 200
    assert client.delete(f"{SBI}/extractions/{eid}", headers=a).status_code == 204
    assert client.get(f"{SBI}/extractions", headers=a).json() == []


def test_other_user_same_tenant_gets_404_everywhere(client):
    a, b = bearer("member", user="alice"), bearer("manager", user="bob")
    stored = _upload(client, a)
    eid, tid = stored["id"], stored["transactions"][0]["id"]
    assert client.get(f"{SBI}/extractions", headers=b).json() == []
    assert client.get(f"{SBI}/extractions/{eid}", headers=b).status_code == 404
    assert client.get(f"{SBI}/extractions/{eid}/pdf", headers=b).status_code == 404
    assert client.patch(f"{SBI}/extractions/{eid}/transactions/{tid}/remarks", headers=b,
                        json={"remarks": "x"}).status_code == 404
    assert client.delete(f"{SBI}/extractions/{eid}", headers=b).status_code == 404
    assert client.get(f"{SBI}/extractions/{eid}", headers=a).status_code == 200  # still there


def test_other_tenant_gets_404_even_as_admin(client):
    a = bearer("member", user="alice", tenant="tenant-a")
    eid = _upload(client, a)["id"]
    other = bearer("admin", user="alice", tenant="tenant-b")  # same user id, other firm
    assert client.get(f"{SBI}/extractions", headers=other).json() == []
    assert client.get(f"{SBI}/extractions/{eid}", headers=other).status_code == 404
    assert client.get(f"{SBI}/extractions/{eid}/pdf", headers=other).status_code == 404
    assert client.delete(f"{SBI}/extractions/{eid}", headers=other).status_code == 404


def test_tenant_admin_sees_and_deletes_members_rows(client):
    a = bearer("member", user="alice")
    eid = _upload(client, a)["id"]
    boss = bearer("admin", user="boss")
    assert [x["id"] for x in client.get(f"{SBI}/extractions", headers=boss).json()] == [eid]
    assert client.delete(f"{SBI}/extractions/{eid}", headers=boss).status_code == 204


def _legacy_row(when: datetime | None = None) -> str:
    assert db_session.SessionLocal is not None
    with db_session.SessionLocal() as s:
        row = SbiExtraction(id="legacy-0001", filename="old.pdf", pdf_content=b"%PDF legacy",
                            created_at=when or datetime.now(timezone.utc))
        row.transactions.append(SbiTransaction(sequence=0, post_date="01-01-2026", description="old"))
        s.add(row)
        s.commit()
    return "legacy-0001"


def test_legacy_rows_only_for_admin_of_pinned_tenant(settings):
    settings(pracauth_tenant_id="tenant-a")
    c = TestClient(app)
    eid = _legacy_row()
    assert c.get(f"{SBI}/extractions/{eid}", headers=bearer("manager", tenant="tenant-a")).status_code == 404
    assert c.get(f"{SBI}/extractions/{eid}", headers=bearer("admin", tenant="tenant-a")).status_code == 200


def test_legacy_rows_hidden_from_everyone_when_tenant_not_pinned(client):
    eid = _legacy_row()
    assert client.get(f"{SBI}/extractions/{eid}", headers=bearer("admin")).status_code == 404
    assert client.get(f"{SBI}/extractions", headers=bearer("admin")).json() == []


def test_ocr_job_is_private_to_its_starter(client):
    job = pdf_ocr_jobs.OcrJob(id="job-1", status="running", owner="tenant-a:alice")
    pdf_ocr_jobs._jobs["job-1"] = job
    try:
        assert client.get("/api/tools/pdf-tools/ocr-to-docx/jobs/job-1",
                          headers=bearer("member", user="alice")).status_code == 200
        assert client.get("/api/tools/pdf-tools/ocr-to-docx/jobs/job-1",
                          headers=bearer("member", user="bob")).status_code == 404
        assert client.get("/api/tools/pdf-tools/ocr-to-docx/jobs/job-1/download",
                          headers=bearer("admin", user="bob")).status_code == 404
    finally:
        pdf_ocr_jobs._jobs.pop("job-1", None)


# ---- hosted sign-in session routes ----

def test_exchange_refresh_me_logout(client):
    FAKE.add_user("uat-admin@acme.test", "pw-pw-pw-pw-12", roles=["app:pracwebtools:admin"], display_name="UAT Admin")
    ticket = FAKE.complete_mfa("uat-admin@acme.test")
    s = client.post("/api/auth/exchange", json={"ticket": ticket})
    assert s.status_code == 200, s.text
    body = s.json()
    assert body["user"]["level"] == "admin" and body["user"]["display_name"] == "UAT Admin"
    h = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/api/auth/me", headers=h).json()["email"] == "uat-admin@acme.test"
    assert client.post("/api/auth/exchange", json={"ticket": ticket}).status_code == 401  # single use
    r = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert r.status_code == 200 and r.json()["user"]["level"] == "admin"
    assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 204


def test_exchange_without_grant_is_403_and_ends_the_session(client):
    FAKE.add_user("nogrant@acme.test", "pw-pw-pw-pw-12", roles=[])
    r = client.post("/api/auth/exchange", json={"ticket": FAKE.complete_mfa("nogrant@acme.test")})
    assert r.status_code == 403 and r.json()["error"] == "app_access_denied"
    uid = FAKE.users["nogrant@acme.test"]["id"]
    assert not any(s["alive"] for s in FAKE.sessions.values() if s["user"] == uid)


def test_secret_fields_not_returned(client):
    h = bearer("member", user="alice")
    body = _upload(client, h)
    assert "pdf_content" not in body
    assert all("pdf_content" not in x for x in client.get(f"{SBI}/extractions", headers=h).json())


# ---- desktop build: local-only mode, per-run token ----

def test_desktop_mode_uses_the_desktop_token(settings):
    settings(PRACSPHERE_DESKTOP_MODE=True, PRACSPHERE_DESKTOP_TOKEN="desktop-token-value-123456")
    c = TestClient(app)
    tok = {DESKTOP_TOKEN_HEADER: "desktop-token-value-123456"}
    assert c.get(f"{SBI}/extractions").status_code == 401
    assert c.get(f"{SBI}/extractions", headers=bearer("admin")).status_code == 401  # PracAuth token is not enough
    assert c.get(f"{SBI}/extractions", headers=tok).status_code == 200
    me = c.get("/api/auth/me", headers=tok).json()
    assert me["id"] == "desktop-local" and me["level"] == "admin"
    assert c.get("/api/health").json()["auth_mode"] == "desktop-token"
    eid = _upload(c, tok)["id"]
    assert c.get(f"{SBI}/extractions/{eid}/pdf", headers=tok).status_code == 200


def test_desktop_mode_without_token_is_503(settings):
    settings(PRACSPHERE_DESKTOP_MODE=True)
    assert TestClient(app).get("/api/auth/me").status_code == 503


# ---- retention ----

def test_purge_removes_old_owned_rows_and_keeps_legacy_by_default(client):
    h = bearer("member", user="alice")
    fresh = _upload(client, h)["id"]
    old = _upload(client, h)["id"]
    _legacy_row(datetime.now(timezone.utc) - timedelta(days=400))
    with db_session.SessionLocal() as s:
        s.get(SbiExtraction, old).created_at = datetime.now(timezone.utc) - timedelta(days=31)
        s.commit()
    assert retention.purge_once() == 1
    with db_session.SessionLocal() as s:
        ids = set(s.scalars(select(SbiExtraction.id)))
        assert ids == {fresh, "legacy-0001"}
        assert s.scalar(select(SbiTransaction).where(SbiTransaction.extraction_id == old)) is None


def test_purge_legacy_only_when_enabled_and_zero_disables(settings):
    settings(sbi_purge_legacy=True)
    _legacy_row(datetime.now(timezone.utc) - timedelta(days=31))
    assert retention.purge_once() == 1
    config_module.settings.sbi_retention_days = 0
    _legacy_row(datetime.now(timezone.utc) - timedelta(days=999))
    assert retention.purge_once() == 0


def test_retention_window_is_configurable(settings):
    settings(sbi_retention_days=7)
    with db_session.SessionLocal() as s:
        n = repo.purge_expired(s, retention_days=7, now=datetime.now(timezone.utc))
    assert n == 0


# ---- migrations ----

def test_migrations_adopt_a_pre_alembic_database_and_downgrade(tmp_path: Path):
    url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
    eng = create_engine(url)
    with eng.begin() as c:  # the schema create_all produced before this batch (no remarks, no owner)
        c.execute(text("CREATE TABLE sbi_extractions (id VARCHAR(36) PRIMARY KEY, created_at DATETIME, filename VARCHAR(512),"
                       " pdf_content BLOB NOT NULL, account_holder VARCHAR(512), account_number VARCHAR(64), ifsc VARCHAR(32),"
                       " branch VARCHAR(512), statement_period VARCHAR(128), opening_balance VARCHAR(64),"
                       " closing_balance VARCHAR(64), cleared_balance VARCHAR(64), transaction_count INTEGER, warnings TEXT)"))
        c.execute(text("CREATE TABLE sbi_transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, extraction_id VARCHAR(36)"
                       " REFERENCES sbi_extractions(id) ON DELETE CASCADE, sequence INTEGER NOT NULL, post_date VARCHAR(32),"
                       " value_date VARCHAR(32), description TEXT, cheque_reference VARCHAR(128), debit VARCHAR(32),"
                       " credit VARCHAR(32), balance VARCHAR(32))"))
        c.execute(text("INSERT INTO sbi_extractions (id, pdf_content) VALUES ('keep-me', x'25504446')"))
        c.execute(text("INSERT INTO sbi_transactions (extraction_id, sequence) VALUES ('keep-me', 0)"))
    eng.dispose()

    engine = db_session.configure_engine(url)
    db_session.run_migrations(engine)
    cols = {c["name"] for c in inspect(engine).get_columns("sbi_extractions")}
    assert {"owner_user_id", "tenant_id"} <= cols
    assert "remarks" in {c["name"] for c in inspect(engine).get_columns("sbi_transactions")}

    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(db_session.alembic_dir()))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0001_baseline")
    insp = inspect(engine)
    assert "owner_user_id" not in {c["name"] for c in insp.get_columns("sbi_extractions")}
    with sessionmaker(bind=engine)() as s:  # no data lost on the way down (no cascade from a table rebuild)
        assert s.execute(text("SELECT count(*) FROM sbi_transactions")).scalar() == 1
        assert s.execute(text("SELECT count(*) FROM sbi_extractions")).scalar() == 1
    db_session.run_migrations(engine)  # and back up again
    assert "owner_user_id" in {c["name"] for c in inspect(engine).get_columns("sbi_extractions")}


# ---- Account menu: My profile and Account settings (PracAuth pass-through) ----
def test_account_profile_password_and_sessions(client):
    uid = FAKE.add_user("acct@acme.test", "pw-pw-pw-pw-12", roles=["app:pracwebtools:manager"], display_name="Asha Rao")
    h = bearer("manager", user=uid)
    a = client.get("/api/auth/account", headers=h)
    assert a.status_code == 200, a.text
    assert a.json()["email"] == "acct@acme.test" and a.json()["display_name"] == "Asha Rao" and a.json()["level"] == "manager"
    wrong = client.post("/api/auth/password", headers=h, json={"current_password": "nope", "new_password": "another-pass-1234"})
    assert wrong.status_code == 400 and "current password" in wrong.text
    ok = client.post("/api/auth/password", headers=h, json={"current_password": "pw-pw-pw-pw-12", "new_password": "another-pass-1234"})
    assert ok.status_code == 204, ok.text
    s = client.get("/api/auth/sessions", headers=h).json()["sessions"]
    assert [x["current"] for x in s] == [True]
    assert client.delete("/api/auth/sessions/not-mine", headers=h).status_code == 404

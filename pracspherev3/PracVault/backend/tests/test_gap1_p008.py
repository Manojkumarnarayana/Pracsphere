"""gap1 P0-08: agent-token grant re-check, tamper-evident audit chain, Alembic baseline and SQLite -> PostgreSQL copy."""
import dataclasses
import os
import tempfile
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, inspect, select, text

from app import audit_chain, credentials_crypto as cc, pracauth, pracauth_recheck
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models import AgentToken, AuditChainHead, AuditLog
from app.schema import alembic_config, head_revision
from app.tools import sqlite_to_postgres as mig
from app.vendor.pracauth_client import PracAuthClient
from app.vendor.pracauth_client.testing import FakePracAuth

PW = "Correct-Horse-42"
ENV = {"AUTH_MODE": "pracauth", "PRACAUTH_URL": "http://pracauth.test", "PRACAUTH_TENANT": "pracsphere",
       "PRACAUTH_APP_KEY": "pracvault", "PRACAUTH_EMAIL_DOMAIN": "db2.in", "PRACAUTH_ADMIN_KEY": "fake-admin-key",
       "PRACAUTH_RETURN_TO": "https://vault.example.test/login"}


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture()
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(pracauth_recheck, "_clock", c)
    pracauth_recheck.clear()
    yield c
    pracauth_recheck.clear()


@pytest.fixture()
def fake(http, clock):
    f = FakePracAuth(tenant="pracsphere")
    saved = {k: os.environ.get(k) for k in [*ENV, "PRACAUTH_TENANT_ID"]}
    os.environ.update(ENV, PRACAUTH_TENANT_ID=f.tenant_id)
    get_settings.cache_clear()
    pracauth.set_client(PracAuthClient("http://pracauth.test", tenant="pracsphere", admin_key=f.admin_key, transport=f.transport()))
    yield f
    pracauth.set_client(None)
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    get_settings.cache_clear()


def _pracauth_member(http, fake, email="ann@db2.in", roles=("app:pracvault:member",)):
    uid = fake.add_user(email, PW, roles=list(roles), display_name="Ann")
    r = http.post("/api/auth/login", json={"username": email.split("@")[0], "password": PW})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    t = http.post("/api/me/agent-tokens", headers=h, json={"name": "UAT-GAP1-P0-08 laptop", "days": 7})
    assert t.status_code == 201, t.text
    return uid, h, {"X-Prac-Agent-Token": t.json()["token"]}, t.json()["id"]


# ---------------------------------------------------------------- 1. grant re-check
def test_revoked_grant_makes_next_agent_call_fail(http, fake, clock):
    uid, h, agent, tid = _pracauth_member(http, fake)
    assert http.get("/api/agent/me", headers=agent).status_code == 200
    fake.users["ann@db2.in"]["roles"] = []  # Sai removes app:pracvault:member in PracAuth
    clock.t += 30
    assert http.get("/api/agent/me", headers=agent).status_code == 200  # cached answer, younger than 60 s
    clock.t += 31  # > 60 s since the last good answer
    r = http.get("/api/agent/portal-jobs", headers=agent)
    assert r.status_code == 401
    with SessionLocal() as db:  # the person's bearer session no longer passes the gate either; read the row directly
        tok = db.get(AgentToken, tid)
        assert tok.revoked_at is not None and tok.revoke_reason == "pracauth_revoked"
        assert db.scalars(select(AuditLog).where(AuditLog.action == "agent_token.revoked", AuditLog.detail.contains("no_grant"))).first()
    fake.users["ann@db2.in"]["roles"] = ["app:pracvault:member"]  # granting again does not revive the old token
    clock.t += 61
    assert http.get("/api/agent/me", headers=agent).status_code == 401


def test_disabled_and_deleted_person_refused(http, fake, clock):
    _, _, agent, _ = _pracauth_member(http, fake)
    fake.users["ann@db2.in"]["status"] = "DISABLED"
    clock.t += 61
    assert http.get("/api/agent/me", headers=agent).status_code == 401
    _, _, agent2, _ = _pracauth_member(http, fake, email="bob@db2.in")
    fake.users.pop("bob@db2.in")  # deleted: PracAuth answers 404
    clock.t += 61
    assert http.get("/api/agent/me", headers=agent2).status_code == 401


def test_pracauth_down_fails_closed(http, fake, clock):
    _, _, agent, tid = _pracauth_member(http, fake)
    assert http.get("/api/agent/me", headers=agent).status_code == 200
    fake.down = True
    clock.t += 10
    assert http.get("/api/agent/me", headers=agent).status_code == 200  # fresh cached answer
    clock.t += 61
    assert http.get("/api/agent/me", headers=agent).status_code == 503
    with SessionLocal() as db:
        assert db.get(AgentToken, tid).revoked_at is None  # an outage never revokes
    fake.down = False
    assert http.get("/api/agent/me", headers=agent).status_code == 200


def test_no_admin_key_fails_closed(http, fake, clock):
    _, _, agent, _ = _pracauth_member(http, fake)
    pracauth_recheck.clear()
    os.environ["PRACAUTH_ADMIN_KEY"] = ""
    get_settings.cache_clear()
    assert http.get("/api/agent/me", headers=agent).status_code == 503


def test_level_change_keeps_token_working(http, fake, clock):
    _, _, agent, _ = _pracauth_member(http, fake)
    fake.users["ann@db2.in"]["roles"] = ["app:pracvault:viewer"]
    clock.t += 61
    assert http.get("/api/agent/me", headers=agent).status_code == 200


def test_local_mode_unchanged_and_token_state(http, auth, staff):
    t = http.post("/api/me/agent-tokens", headers=staff, json={"name": "pc", "days": 7}).json()
    agent = {"X-Prac-Agent-Token": t["token"]}
    assert http.get("/api/agent/me", headers=agent).status_code == 200
    assert http.delete(f"/api/me/agent-tokens/{t['id']}", headers=staff).status_code == 204
    assert http.get("/api/agent/me", headers=agent).status_code == 401
    row = http.get("/api/me/agent-tokens", headers=staff).json()["items"][0]
    assert row["state"] == "revoked" and row["revoke_reason"] == "revoked_by_person" and "token" not in row


# ---------------------------------------------------------------- 2. tamper-evident audit
def _some_activity(http, auth):
    for i in range(3):
        assert http.post("/api/clients", headers=auth, json={"name": f"UAT-GAP1-P0-08 client {i}"}).status_code == 201


def _verify():
    with SessionLocal() as db:
        return audit_chain.verify(db)


def test_chain_intact_and_api(http, auth, staff):
    _some_activity(http, auth)
    assert _verify()["ok"]
    r = http.get("/api/audit/verify", headers=auth)
    assert r.status_code == 200 and r.json()["ok"] and r.json()["checked"] >= 3
    assert http.get("/api/audit/verify", headers=staff).status_code == 403
    rows = http.get("/api/audit", headers=auth).json()["items"]
    assert all(x["row_hash"] and len(x["row_hash"]) == 64 for x in rows)
    assert audit_chain.main(["verify"]) == 0


@pytest.mark.parametrize("col,val", [("detail", "'edited'"), ("username", "'mallory'"), ("action", "'client.viewed'"),
                                     ("ts", "'2020-01-01 00:00:00.000000'"), ("entity_id", "999"), ("ip", "'10.0.0.9'"),
                                     ("user_id", "NULL")])
def test_editing_any_audit_row_breaks_verify(http, auth, col, val):
    _some_activity(http, auth)
    with engine.begin() as c:
        rid = c.execute(text("SELECT id FROM audit_logs ORDER BY seq LIMIT 1 OFFSET 1")).scalar()
        c.execute(text(f"UPDATE audit_logs SET {col} = {val} WHERE id = :i"), {"i": rid})
    res = _verify()
    assert not res["ok"] and res["broken_at_id"] == rid and "edited" in res["reason"]
    assert audit_chain.main(["verify"]) == 1
    assert http.get("/api/audit/verify", headers=auth).json()["ok"] is False


def test_deleting_or_inserting_rows_breaks_verify(http, auth):
    _some_activity(http, auth)
    with engine.begin() as c:
        c.execute(text("DELETE FROM audit_logs WHERE seq = 2"))
    assert not _verify()["ok"]


def test_deleting_newest_row_detected_by_head(http, auth):
    _some_activity(http, auth)
    with engine.begin() as c:
        c.execute(text("DELETE FROM audit_logs WHERE seq = (SELECT MAX(seq) FROM audit_logs)"))
    res = _verify()
    assert not res["ok"] and "newest" in res["reason"]


def test_raw_insert_without_hash_detected(http, auth):
    _some_activity(http, auth)
    with engine.begin() as c:
        c.execute(text("INSERT INTO audit_logs (ts, username, action, entity_type, detail, ip) "
                       "VALUES ('2026-11-04 00:00:00', 'x', 'forged', '', '', '')"))
    res = _verify()
    assert not res["ok"] and "no hash" in res["reason"]


def test_rehashing_an_edited_row_still_detected(http, auth):
    """An attacker who edits a row and recomputes its hash breaks the next row's prev_hash."""
    _some_activity(http, auth)
    with SessionLocal() as db:
        r = db.scalars(select(AuditLog).order_by(AuditLog.seq).offset(1).limit(1)).one()
        r.detail = "rewritten"
        r.row_hash = audit_chain.compute(r, r.prev_hash)
        db.commit()
    res = _verify()
    assert not res["ok"] and "prev_hash" in res["reason"]


def test_seal_existing_rows_once(http, auth):
    _some_activity(http, auth)
    with engine.begin() as c:  # simulate a database from before the chain
        c.execute(text("UPDATE audit_logs SET seq = NULL, prev_hash = NULL, row_hash = NULL"))
        c.execute(text("DELETE FROM audit_chain_head"))
    with SessionLocal() as db:
        assert audit_chain.seal_existing(db) >= 3
        assert audit_chain.seal_existing(db) == 0  # only once
    assert _verify()["ok"]
    _some_activity(http, auth)
    assert _verify()["ok"]


def test_many_rows_in_one_transaction_chain_in_order(http, auth):
    from app import audit
    with SessionLocal() as db:
        for i in range(5):
            audit.log(db, None, None, "test.bulk", detail=f"n{i}", username="uat")
        db.commit()
        rows = db.scalars(select(AuditLog).where(AuditLog.action == "test.bulk").order_by(AuditLog.seq)).all()
        assert [r.detail for r in rows] == [f"n{i}" for i in range(5)]
    assert _verify()["ok"]


# ---------------------------------------------------------------- 3. Alembic + SQLite -> PostgreSQL copy
def _tmp_url(name: str) -> str:
    d = Path(tempfile.mkdtemp(prefix="pv-mig-"))
    return f"sqlite:///{(d / name).as_posix()}"


def test_alembic_head_matches_models_and_downgrades():
    from alembic import command
    url = _tmp_url("alembic.db")
    cfg = alembic_config(url)
    command.upgrade(cfg, "head")
    e = create_engine(url)
    insp = inspect(e)
    for t in Base.metadata.sorted_tables:
        assert t.name in insp.get_table_names(), t.name
        assert {c.name for c in t.columns} == {c["name"] for c in insp.get_columns(t.name)}, t.name
    assert e.connect().execute(text("SELECT version_num FROM alembic_version")).scalar() == head_revision() == "0004_dms_firm_space"
    command.downgrade(cfg, "0003_p103_document_requests")  # PracDMS revision (D-34) downgrades cleanly
    insp = inspect(e)
    assert "workflows" not in insp.get_table_names() and "meta_fields" not in insp.get_table_names()
    assert "settings" not in {c["name"] for c in insp.get_columns("folders")}
    assert "kind" not in {c["name"] for c in insp.get_columns("clients")}
    command.downgrade(cfg, "0002")  # gap1 P1-03 revision downgrades cleanly
    insp = inspect(e)
    assert "request_notices" not in insp.get_table_names()
    assert "requester_app" not in {c["name"] for c in insp.get_columns("request_lists")}
    command.downgrade(cfg, "0001")
    insp = inspect(e)
    assert "audit_chain_head" not in insp.get_table_names()
    assert "row_hash" not in {c["name"] for c in insp.get_columns("audit_logs")}
    command.downgrade(cfg, "base")
    assert inspect(e).get_table_names() == ["alembic_version"]
    e.dispose()


@pytest.fixture()
def fixture_data(http, auth, staff, client_id, doc, monkeypatch):
    """UAT-style fixture data in the test SQLite database: folders with parents, documents, tokens, portal logins."""
    s = dataclasses.replace(get_settings(), credentials_key=Fernet.generate_key().decode())
    monkeypatch.setattr(cc, "get_settings", lambda: s)
    f1 = http.post(f"/api/clients/{client_id}/folders", headers=auth, json={"name": "UAT-GAP1-P0-08 parent"})
    assert f1.status_code == 201, f1.text
    f2 = http.post(f"/api/clients/{client_id}/folders", headers=auth, json={"name": "child", "parent_id": f1.json()["id"]})
    assert f2.status_code == 201, f2.text
    http.post("/api/portal-credentials", headers=auth, json={"client_id": client_id, "portal_type": "gst", "username": "UATUSER01",
                                                            "password": "not-a-real-password"})
    http.post("/api/me/agent-tokens", headers=staff, json={"name": "UAT", "days": 1})
    engine.dispose()  # release pooled connections so the tool reads a quiet file
    return get_settings().database_url


def test_migration_dry_run_then_full_run_equal_counts(fixture_data):
    target = _tmp_url("target.db")
    dry = mig.migrate(fixture_data, target, dry_run=True)
    assert dry["ok"], dry["problems"]
    assert all(v["source"] == v["target"] for v in dry["tables"].values())
    assert dry["tables"]["folders"]["source"] >= 2 and dry["tables"]["audit_logs"]["source"] > 0
    e = create_engine(target)
    with e.connect() as c:  # dry run committed nothing
        assert c.execute(text("SELECT COUNT(*) FROM audit_logs")).scalar() == 0
    full = mig.migrate(fixture_data, target, dry_run=False)
    assert full["ok"], full["problems"] and full["target_chain"]["ok"]
    with e.connect() as c:
        for name, v in full["tables"].items():
            assert c.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar() == v["source"]
        assert c.execute(text("SELECT COUNT(*) FROM folders WHERE parent_id IS NOT NULL")).scalar() >= 1
    with __import__("sqlalchemy.orm", fromlist=["Session"]).Session(e) as s:
        assert audit_chain.verify(s)["ok"]
    again = mig.migrate(fixture_data, target, dry_run=False)
    assert not again["ok"] and "not empty" in again["problems"][0]
    e.dispose()


def test_migration_refuses_broken_source_chain(fixture_data):
    with create_engine(fixture_data).begin() as c:
        c.execute(text("UPDATE audit_logs SET detail = 'tampered' WHERE seq = 1"))
    rep = mig.migrate(fixture_data, _tmp_url("t2.db"), dry_run=True)
    assert not rep["ok"] and "broken" in rep["problems"][0]


def test_migration_refuses_old_schema_source():
    old = _tmp_url("old.db")
    e = create_engine(old)
    with e.begin() as c:
        c.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(64))"))
    e.dispose()
    rep = mig.migrate(old, _tmp_url("t3.db"), dry_run=True)
    assert not rep["ok"] and rep["problems"]


def test_cli_exit_codes(fixture_data, capsys):
    target = _tmp_url("cli.db")
    assert mig.main(["--source", fixture_data, "--target", target, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "RESULT: OK" in out and "not-a-real-password" not in out
    assert mig.main(["--source", "postgresql://x", "--target", target]) == 2


# ---------------------------------------------------------------- Account menu: My profile and Account settings
def test_account_profile_password_and_sessions(http, fake, clock):
    fake.add_user("acct@db2.in", PW, roles=["app:pracvault:manager"], display_name="Asha Rao")
    r = http.post("/api/auth/login", json={"username": "acct", "password": PW})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    a = http.get("/api/auth/account", headers=h)
    assert a.status_code == 200, a.text
    assert a.json()["email"] == "acct@db2.in" and a.json()["display_name"] == "Asha Rao"
    wrong = http.post("/api/auth/account/password", headers=h, json={"current_password": "nope", "new_password": "another-pass-1234"})
    assert wrong.status_code == 400 and "current password" in wrong.text
    ok = http.post("/api/auth/account/password", headers=h, json={"current_password": PW, "new_password": "another-pass-1234"})
    assert ok.status_code == 204, ok.text
    s = http.get("/api/auth/sessions", headers=h).json()["sessions"]
    assert [x["current"] for x in s] == [True]
    assert http.delete("/api/auth/sessions/not-mine", headers=h).status_code == 404

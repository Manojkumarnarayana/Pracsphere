"""Contract 13 (gap1 P1-09): PracLead retention summary, dry run, legal holds, execution gates, erasure by party/e-mail,
service-key and permission checks. Throw-away SQLite file per test; PracHub holds are faked."""
from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

import app.main  # noqa: F401  (registers every model)
from app.auth.models import User
from app.auth.security import create_access_token
from app.core.config import settings
from app.crm.activities.models import Activity  # noqa: F401
from app.crm.leads.models import Lead, LeadSource
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.platform import governance as G
from app.platform import hub_client
from app.platform.models import PlatformAuditEvent
from app.platform.service_auth import hash_key
from app.rbac.models import Permission, Role

GOV_KEY, OTHER_KEY = "psk_test_gov", "psk_test_portal"
GOV = {"X-Prac-Service-Key": GOV_KEY}
OLD = datetime.now(timezone.utc) - timedelta(days=800)
P_HELD = str(uuid.uuid4())
HELD: set[str] = set()  # lead ids under a record hold (filled by _seed)


@pytest.fixture(scope="module")
def schema_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("schema") / "empty.db"
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    engine.dispose()
    return path


@pytest.fixture()
def env(tmp_path, monkeypatch, schema_file):
    path = tmp_path / "praclead.db"
    shutil.copyfile(schema_file, path)
    engine = create_engine(f"sqlite:///{path}")
    sessions = async_sessionmaker(create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool),
                                  expire_on_commit=False, autoflush=False)
    with Session(engine) as db:
        src = LeadSource(code="referral", name="Referral", category="other", is_system=False, is_active=True)
        manage = Permission(code="crm.manage", name="CRM manage", category="crm", is_system=True)
        roles_manage = Permission(code="roles.manage", name="Roles", category="admin", is_system=True)
        mgr_role = Role(code="manager", name="Manager", is_system=True, permissions=[manage])
        adm_role = Role(code="admin", name="Admin", is_system=True, permissions=[manage, roles_manage])
        users = {n: User(email=f"{n}@example.test", full_name=n, password_hash="!", is_active=True, is_superuser=False,
                         roles=r) for n, r in (("member", []), ("manager", [mgr_role]), ("admin", [adm_role]))}
        db.add_all([src, *users.values()])
        db.commit()
        ids = {n: str(u.id) for n, u in users.items()}
        src_id = src.id

    async def override_db():
        async with sessions() as session:
            yield session

    for k, v in {"hub_url": "http://hub.test", "hub_service_key": "hub-key", "pracauth_tenant_id": "firm-1",
                 "service_keys": f"prachub:{hash_key(GOV_KEY)}:governance;pracclientportal:{hash_key(OTHER_KEY)}:portal",
                 "auth_mode": "local"}.items():
        monkeypatch.setattr(settings, k, v)
    monkeypatch.delenv("GOVERNANCE_PURGE_ENABLED", raising=False)

    async def no_holds():
        return G.Holds(checked=True, party_ids={P_HELD}, records=HELD)

    G.set_holds_provider(no_holds)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as http:
        yield http, engine, src_id, ids
    app.dependency_overrides.pop(get_db, None)
    G.set_holds_provider(None)
    engine.dispose()


def _seed(engine, src_id) -> dict[str, str]:  # noqa: ANN001
    def lead(name, email, when, **kw):  # noqa: ANN001, ANN202
        return Lead(first_name=name, email=email, normalized_email=email.lower(), source_id=src_id, created_at=when,
                    updated_at=when, **kw)

    with Session(engine) as db:
        rows = {
            "old": lead("UAT-old", "old@example.test", OLD),
            "old_held": lead("UAT-held", "held@example.test", OLD),
            "recent": lead("UAT-recent", "old@example.test", datetime.now(timezone.utc) - timedelta(days=30)),
            "converted": lead("UAT-conv", "conv@example.test", OLD, stage="converted",
                              converted_at=OLD, party_id=str(uuid.uuid4())),
        }
        db.add_all(rows.values())
        db.commit()
        HELD.clear()
        HELD.add(str(rows["old_held"].id))
        return {k: str(v.id) for k, v in rows.items()}


def _count(engine) -> int:  # noqa: ANN001
    with Session(engine) as db:
        return db.scalar(select(func.count()).select_from(Lead))


def _cls(body, key):  # noqa: ANN001, ANN202
    return next(c for c in body["classes"] if c["key"] == key)


def _code(r) -> str:  # noqa: ANN001
    return r.json()["detail"]["code"]


def _bearer(uid: str) -> dict[str, str]:
    return {"Authorization": "Bearer " + create_access_token(subject=uid).token}


def test_summary_counts_and_dry_run(env):
    http, engine, src, _ = env
    ids = _seed(engine, src)
    body = http.get("/api/governance/retention", headers=GOV).json()
    u = _cls(body, "leads_unconverted")
    assert (u["total"], u["due"], u["held"]) == (3, 2, 1) and u["erasable_on_request"] and "DPDP" in u["source"]
    assert u["verified"] is False and _cls(body, "leads_converted")["total"] == 1
    assert "example.test" not in str(body)
    run = http.post("/api/governance/purge", json={}, headers=GOV).json()
    assert run["dry_run"] and run["totals"]["deletable"] == 1 and _cls(run, "leads_unconverted")["sample"] == [ids["old"]]
    assert _count(engine) == 4
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(PlatformAuditEvent)
                         .where(PlatformAuditEvent.action == "governance.purge_dry_run")) == 1


def test_gates(env, monkeypatch):
    http, engine, src, _ = env
    _seed(engine, src)
    r = http.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=GOV)
    assert r.status_code == 409 and _code(r) == "purge_disabled"
    monkeypatch.setenv("GOVERNANCE_PURGE_ENABLED", "true")
    r = http.post("/api/governance/purge", json={"dry_run": False}, headers=GOV)
    assert r.status_code == 400 and _code(r) == "confirm_required"
    G.set_holds_provider(None)  # real call; PracHub down -> fail closed
    hub_client.set_transport(httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("down"))))
    try:
        r = http.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=GOV)
        assert r.status_code == 503 and _code(r) == "holds_unavailable"
    finally:
        hub_client.set_transport(None)
    assert _count(engine) == 4


def test_execute_keeps_held_converted_and_recent(env, monkeypatch):
    http, engine, src, _ = env
    ids = _seed(engine, src)
    monkeypatch.setenv("GOVERNANCE_PURGE_ENABLED", "true")
    run = http.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=GOV).json()
    assert run["totals"]["deleted"] == 1
    with Session(engine) as db:
        left = {str(x) for x in db.scalars(select(Lead.id))}
    assert ids["old"] not in left and {ids["old_held"], ids["recent"], ids["converted"]} <= left


def test_record_hold_and_freeze(env):
    http, engine, src, _ = env
    ids = _seed(engine, src)

    async def rec():
        return G.Holds(checked=True, records={ids["old"]})

    async def frozen():
        return G.Holds(checked=True, frozen=True)

    G.set_holds_provider(rec)
    assert http.post("/api/governance/purge", json={}, headers=GOV).json()["totals"]["deletable"] == 1  # old_held now free
    G.set_holds_provider(frozen)
    assert http.post("/api/governance/purge", json={}, headers=GOV).json()["totals"]["deletable"] == 0


def test_subject_mode_by_email_and_party(env, monkeypatch):
    http, engine, src, _ = env
    _seed(engine, src)
    run = http.post("/api/governance/purge", json={"subject_email": "OLD@example.test"}, headers=GOV).json()
    assert run["mode"] == "subject" and run["totals"]["deletable"] == 2  # erasable on request: old and recent
    conv = http.post("/api/governance/purge", json={"subject_email": "conv@example.test"}, headers=GOV).json()
    assert conv["totals"]["deletable"] == 0 and _cls(conv, "leads_converted")["retained"] == 1
    held = http.post("/api/governance/purge", json={"subject_email": "held@example.test"}, headers=GOV).json()
    assert held["totals"]["held"] == 1 and held["totals"]["deletable"] == 0
    party = http.post("/api/governance/purge", json={"party_id": P_HELD}, headers=GOV).json()
    assert party["totals"]["deletable"] == 0  # a party-linked lead is a converted one: kept
    monkeypatch.setenv("GOVERNANCE_PURGE_ENABLED", "true")
    http.post("/api/governance/purge", json={"subject_email": "old@example.test", "dry_run": False, "confirm": True},
              headers=GOV)
    assert _count(engine) == 2


def test_auth(env):
    http, engine, src, uids = env
    assert http.get("/api/governance/retention").status_code == 401
    assert http.get("/api/governance/retention", headers={"X-Prac-Service-Key": "nope"}).status_code == 401
    assert http.get("/api/governance/retention", headers={"X-Prac-Service-Key": OTHER_KEY}).status_code == 403
    assert http.get("/api/governance/retention", headers=_bearer(uids["member"])).status_code == 403
    assert http.get("/api/governance/retention", headers=_bearer(uids["manager"])).status_code == 200
    assert http.post("/api/governance/purge", json={}, headers=_bearer(uids["manager"])).status_code == 403
    assert http.post("/api/governance/purge", json={}, headers=_bearer(uids["admin"])).status_code == 200


def test_fetch_holds_sends_key_and_tenant(env):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(path=req.url.path, app=req.url.params.get("app_key"), tenant=req.headers.get("X-Prac-Tenant"))
        return httpx.Response(200, json={"frozen": False, "party_ids": [P_HELD],
                                         "records": [{"record_type": "lead", "record_id": "L1"}]})

    import asyncio

    hub_client.set_transport(httpx.MockTransport(handler))
    try:
        h = asyncio.run(G.fetch_holds())
        assert h.checked and h.party_ids == {P_HELD} and h.records == {"L1"}
        assert seen == {"path": "/api/governance/holds/active", "app": "praclead", "tenant": "firm-1"}
    finally:
        hub_client.set_transport(None)

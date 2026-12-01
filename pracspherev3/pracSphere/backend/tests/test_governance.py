"""Contract 13 (gap1 P1-09): retention summary, dry run, legal holds, execution gates, erasure by e-mail, key auth.

Runs on a throwaway SQLite file through aiosqlite (test-only: `pip install aiosqlite`), so it needs no PostgreSQL; the
lead table is built from the model with the PostgreSQL-only server defaults left out.
"""

import asyncio
import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest

pytest.importorskip("aiosqlite")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import JSON, MetaData, func, select  # noqa: E402
from sqlalchemy.dialects.postgresql import JSONB  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.ext.compiler import compiles  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app import crypto, governance as G  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Lead  # noqa: E402


@compiles(JSONB, "sqlite")
def _jsonb_sqlite(type_, compiler, **kw):  # noqa: ANN001, ANN202
    return compiler.visit_JSON(JSON(), **kw)


KEY = {"X-Prac-Service-Key": "svc-gov"}
NOW = datetime.now(timezone.utc)


@pytest.fixture()
def sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("GOVERNANCE_SERVICE_KEYS", "prachub:" + hashlib.sha256(b"svc-gov").hexdigest() + ":governance;"
                       "other:" + hashlib.sha256(b"svc-other").hexdigest() + ":portal")
    monkeypatch.delenv("GOVERNANCE_PURGE_ENABLED", raising=False)
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/gov.db", poolclass=NullPool)
    meta = MetaData()
    t = Lead.__table__.to_metadata(meta)
    for c in t.columns:
        c.server_default = None

    async def build():
        async with engine.begin() as conn:
            await conn.run_sync(meta.create_all)

    asyncio.run(build())
    s = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    app.dependency_overrides[G._sessions] = lambda: s
    G.set_holds_provider(lambda t: G.Holds(checked=True))
    yield s
    app.dependency_overrides.clear()
    G.set_holds_provider(None)


def _lead(email: str, days_old: int) -> Lead:
    return Lead(id=uuid.uuid4(), kind="contact", name="UAT-GAP1-P1-09", email=email, email_hash=crypto.email_hash(email),
                received_at=NOW - timedelta(days=days_old), webhook_status="sent", webhook_attempts=1)


def _seed(sessions) -> dict[str, str]:  # noqa: ANN001
    rows = {"old_a": _lead("old-a@example.test", 400), "old_b": _lead("old-b@example.test", 500),
            "new": _lead("old-a@example.test", 10)}

    async def go():
        async with sessions() as s:
            s.add_all(rows.values())
            await s.commit()

    asyncio.run(go())
    return {k: str(v.id) for k, v in rows.items()}


def _count(sessions) -> int:  # noqa: ANN001
    async def go():
        async with sessions() as s:
            return (await s.execute(select(func.count()).select_from(Lead))).scalar_one()

    return asyncio.run(go())


def _code(r) -> str:  # noqa: ANN001
    return r.json()["detail"]["code"]


def test_summary_and_dry_run(sessions):
    ids = _seed(sessions)
    G.set_holds_provider(lambda t: G.Holds(checked=True, records={ids["old_b"]}))
    with TestClient(app) as c:
        body = c.get("/api/governance/retention", headers=KEY).json()
        cls = body["classes"][0]
        assert (cls["key"], cls["total"], cls["due"], cls["held"]) == ("site_leads", 3, 2, 1)
        assert cls["verified"] is False and cls["erasable_on_request"] and "DPDP" in cls["source"]
        assert "example.test" not in str(body)
        run = c.post("/api/governance/purge", json={}, headers=KEY).json()
    assert run["dry_run"] and run["totals"] == {"due": 2, "held": 1, "deletable": 1, "deleted": 0, "retained": 0}
    assert run["classes"][0]["sample"] == [ids["old_a"]]
    assert _count(sessions) == 3


def test_gates(sessions, monkeypatch):
    _seed(sessions)
    with TestClient(app) as c:
        r = c.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=KEY)
        assert r.status_code == 409 and _code(r) == "purge_disabled"
        monkeypatch.setenv("GOVERNANCE_PURGE_ENABLED", "true")
        r = c.post("/api/governance/purge", json={"dry_run": False}, headers=KEY)
        assert r.status_code == 400 and _code(r) == "confirm_required"
        G.set_holds_provider(None)  # real fetch, HUB_URL not set -> holds unchecked -> refused
        monkeypatch.delenv("HUB_URL", raising=False)
        r = c.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=KEY)
        assert r.status_code == 503 and _code(r) == "holds_unavailable"
    assert _count(sessions) == 3


def test_execute_never_deletes_held_and_freeze(sessions, monkeypatch):
    ids = _seed(sessions)
    monkeypatch.setenv("GOVERNANCE_PURGE_ENABLED", "true")
    G.set_holds_provider(lambda t: G.Holds(checked=True, frozen=True))
    with TestClient(app) as c:
        run = c.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=KEY).json()
        assert run["totals"]["deleted"] == 0 and _count(sessions) == 3
        G.set_holds_provider(lambda t: G.Holds(checked=True, records={ids["old_b"]}))
        run = c.post("/api/governance/purge", json={"dry_run": False, "confirm": True}, headers=KEY).json()
    assert run["totals"]["deleted"] == 1 and _count(sessions) == 2  # old_a gone, held old_b and the new lead kept


def test_subject_mode_by_email(sessions, monkeypatch):
    _seed(sessions)
    with TestClient(app) as c:
        run = c.post("/api/governance/purge", json={"subject_email": "OLD-A@example.test", "party_id": "p1"},
                     headers=KEY).json()
        assert run["mode"] == "subject" and run["totals"]["deletable"] == 2  # erasable on request, whatever the age
        assert any("party id was ignored" in n for n in run["notes"])
        monkeypatch.setenv("GOVERNANCE_PURGE_ENABLED", "true")
        run = c.post("/api/governance/purge", json={"subject_email": "old-a@example.test", "dry_run": False,
                                                    "confirm": True}, headers=KEY).json()
    assert run["totals"]["deleted"] == 2 and _count(sessions) == 1


def test_auth(sessions):
    with TestClient(app) as c:
        assert c.get("/api/governance/retention").status_code == 401
        assert c.get("/api/governance/retention", headers={"X-Prac-Service-Key": "nope"}).status_code == 401
        assert c.get("/api/governance/retention", headers={"X-Prac-Service-Key": "svc-other"}).status_code == 403
        assert c.post("/api/governance/purge", json={}).status_code == 401


def test_fetch_holds_from_prachub(monkeypatch):
    monkeypatch.setenv("HUB_URL", "http://hub.test")
    monkeypatch.setenv("HUB_SERVICE_KEY", "hub-key")
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(path=req.url.path, app=req.url.params.get("app_key"), key=req.headers.get("X-Prac-Service-Key"))
        return httpx.Response(200, json={"frozen": False, "party_ids": ["p"], "records": [
            {"record_type": "lead", "record_id": "L1"}, {"record_type": "other", "record_id": "X"}]})

    G.set_transport(httpx.MockTransport(handler))
    try:
        h = G.fetch_holds("t1")
        assert h.checked and h.records == {"L1"}
        assert seen == {"path": "/api/governance/holds/active", "app": "pracsphere", "key": "hub-key"}
        G.set_transport(httpx.MockTransport(lambda r: httpx.Response(503)))
        assert G.fetch_holds("t1").checked is False
    finally:
        G.set_transport(None)

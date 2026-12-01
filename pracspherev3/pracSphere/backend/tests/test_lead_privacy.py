"""P0-09: lead PII encrypted at rest, rate limit on POST /api/leads, retention purge and erasure."""

import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from app import crypto
from app.encrypt_existing import run as encrypt_run
from app.purge_leads import purge
from app.ratelimit import SlidingWindowLimiter, client_ip
from tests.conftest import fetch_rows, raw_rows
from tests.test_leads import VALID, Env

UAT = {"kind": "contact", "name": "UAT-GAP1-P0-09 Visitor", "email": "uat-p0-09@example.test", "phone": "+91 90000 00000",
       "company": "UAT-GAP1-P0-09 Co", "message": "UAT-GAP1-P0-09 message"}


def test_lead_pii_unreadable_in_db_rows(sessions):
    e = Env(sessions)
    assert e.client.post("/api/leads", json=UAT).status_code == 200
    (raw,) = raw_rows(sessions)
    for field in ("name", "email", "phone", "company", "message"):
        assert raw[field].startswith("gAAAA"), field
        assert "UAT-GAP1" not in raw[field] and "example.test" not in raw[field]
    assert raw["email_hash"] == crypto.email_hash("UAT-P0-09@example.test")  # case-insensitive
    assert "example.test" not in json.dumps({k: str(v) for k, v in raw.items()})
    (clear,) = fetch_rows(sessions)
    assert clear["name"] == UAT["name"] and clear["email"] == UAT["email"]
    # The CRM still receives clear values.
    assert json.loads(e.calls[0].content)["email"] == UAT["email"]


def test_rate_limit_per_ip_returns_429_politely(sessions):
    e = Env(sessions)
    e.cfg.leads_rate_per_ip, e.cfg.leads_rate_global = 5, 60
    codes = [e.client.post("/api/leads", json=UAT, headers={"x-forwarded-for": "203.0.113.9"}).status_code
             for _ in range(20)]
    assert codes[:5] == [200] * 5 and set(codes[5:]) == {429}
    res = e.client.post("/api/leads", json=UAT, headers={"x-forwarded-for": "203.0.113.9"})
    assert res.status_code == 429 and int(res.headers["retry-after"]) >= 1
    assert "wait a few minutes" in res.json()["error"]
    assert len(fetch_rows(sessions)) == 5  # refused submissions are neither stored nor forwarded
    assert len(e.calls) == 5
    # Another client is still served.
    assert e.client.post("/api/leads", json=UAT, headers={"x-forwarded-for": "198.51.100.7"}).status_code == 200


def test_rate_limit_global_holds_rotating_ips(sessions):
    e = Env(sessions)
    e.cfg.leads_rate_per_ip, e.cfg.leads_rate_global = 5, 3
    codes = [e.client.post("/api/leads", json=UAT, headers={"x-forwarded-for": f"192.0.2.{i}"}).status_code
             for i in range(6)]
    assert codes == [200, 200, 200, 429, 429, 429]


def test_limiter_window_slides():
    now = [1000.0]
    lim = SlidingWindowLimiter(clock=lambda: now[0])
    assert lim.check("a", 2, 100, 60) is None and lim.check("a", 2, 100, 60) is None
    assert lim.check("a", 2, 100, 60) == 60
    now[0] += 61
    assert lim.check("a", 2, 100, 60) is None


def test_client_ip_prefers_cloudflare_header():
    class R:
        def __init__(self, headers):
            self.headers = headers
            self.client = None

    assert client_ip(R({"cf-connecting-ip": "1.1.1.1", "x-forwarded-for": "2.2.2.2"})) == "1.1.1.1"
    assert client_ip(R({"x-forwarded-for": "2.2.2.2, 10.0.0.1"})) == "2.2.2.2"
    assert client_ip(R({})) == "unknown"


def test_app_refuses_to_start_without_key(monkeypatch):
    from app import main
    from app.config import settings

    monkeypatch.setattr(settings, "leads_pii_keys", "")
    with pytest.raises(RuntimeError, match="LEADS_PII_KEYS"):
        main.create_app()


def _insert_clear(sessions, name, email, received_at):
    from sqlalchemy import text

    async def run():
        async with sessions() as s:
            await s.execute(text("INSERT INTO leads (kind, name, email, received_at) VALUES ('demo', :n, :e, :r)"),
                            {"n": name, "e": email, "r": received_at})
            await s.commit()

    asyncio.run(run())


def test_legacy_clear_rows_are_read_and_encrypted_by_the_script(sessions):
    _insert_clear(sessions, "UAT Legacy", "legacy@example.test", datetime.now(timezone.utc))
    assert fetch_rows(sessions)[0]["name"] == "UAT Legacy"  # still readable before conversion
    dry = asyncio.run(encrypt_run(sessions, apply=False))
    assert dry == {"rows": 1, "to_change": 1, "changed": 0}
    assert raw_rows(sessions)[0]["name"] == "UAT Legacy"
    assert asyncio.run(encrypt_run(sessions, apply=True))["changed"] == 1
    raw = raw_rows(sessions)[0]
    assert raw["name"].startswith("gAAAA") and raw["email_hash"] == crypto.email_hash("legacy@example.test")
    assert asyncio.run(encrypt_run(sessions, apply=True))["to_change"] == 0  # idempotent
    asyncio.run(encrypt_run(sessions, mode="decrypt", apply=True))
    assert raw_rows(sessions)[0]["name"] == "UAT Legacy"


def test_retention_purge_dry_run_then_apply(sessions):
    e = Env(sessions)
    e.client.post("/api/leads", json=UAT)
    old = datetime.now(timezone.utc) - timedelta(days=400)
    _insert_clear(sessions, "UAT Old", "old@example.test", old)
    assert asyncio.run(purge(sessions, apply=False)) == {"due": 1, "deleted": 0}
    assert len(fetch_rows(sessions)) == 2
    assert asyncio.run(purge(sessions, apply=True)) == {"due": 1, "deleted": 1}
    (left,) = fetch_rows(sessions)
    assert left["name"] == UAT["name"]
    with pytest.raises(ValueError):
        asyncio.run(purge(sessions, days=0))


def test_erasure_by_email(sessions):
    e = Env(sessions)
    e.client.post("/api/leads", json=UAT)
    e.client.post("/api/leads", json=VALID)
    assert asyncio.run(purge(sessions, email="UAT-P0-09@example.test", apply=True)) == {"due": 1, "deleted": 1}
    assert [r["email"] for r in fetch_rows(sessions)] == [VALID["email"]]

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.leads import get_http_client, get_sessionmaker, get_settings
from app.main import create_app
from tests.conftest import fetch_rows

VALID = {"kind": "demo", "name": " Jane Doe ", "email": "jane@example.com", "company": "Example & Co"}


class Env:
    """App wired to a fake webhook transport and the scratch database; records what was delivered."""

    def __init__(self, sessions, url="http://hook.test/in", token="", status=200, raises=False):
        self.calls: list[httpx.Request] = []
        self.sessions = sessions

        def handler(request: httpx.Request) -> httpx.Response:
            self.calls.append(request)
            if raises:
                raise httpx.ConnectTimeout("timeout")
            return httpx.Response(status)

        self.app = create_app()
        cfg = Settings(leads_webhook_url=url, leads_webhook_token=token)
        self.cfg = cfg
        self.app.dependency_overrides[get_settings] = lambda: cfg
        self.app.dependency_overrides[get_sessionmaker] = lambda: sessions

        async def client():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
                yield c

        self.app.dependency_overrides[get_http_client] = client
        self.client = TestClient(self.app)

    def rows(self):
        return fetch_rows(self.sessions)


@pytest.fixture
def env(sessions):
    return Env(sessions)


def test_health(env):
    assert env.client.get("/health").json() == {"status": "ok"}


def test_valid_lead_is_saved_then_forwarded(env):
    res = env.client.post("/api/leads", json=VALID, headers={"user-agent": "pytest-ua"})
    assert res.status_code == 200 and res.json() == {"ok": True}
    sent = env.calls[0]
    assert str(sent.url) == "http://hook.test/in"
    assert "authorization" not in sent.headers
    body = json.loads(sent.content)
    assert body["name"] == "Jane Doe" and body["kind"] == "demo" and body["company"] == "Example & Co"
    assert body["userAgent"] == "pytest-ua"
    assert body["receivedAt"].endswith("Z") and len(body["receivedAt"]) == 24
    assert "phone" not in body and "utm" not in body  # undefined fields are omitted

    (row,) = env.rows()
    assert row["name"] == "Jane Doe" and row["email"] == "jane@example.com" and row["company"] == "Example & Co"
    assert row["user_agent"] == "pytest-ua" and row["phone"] is None
    assert row["webhook_status"] == "sent" and row["webhook_attempts"] == 1 and row["last_error"] is None
    assert row["webhook_last_attempt_at"] is not None


def test_all_form_fields_and_utm_are_stored(env):
    payload = {
        **VALID,
        "phone": "+91 98765 43210",
        "companySize": "6-20",
        "industry": "CA",
        "currentTools": "Excel",
        "message": "hello",
        "topic": "pricing",
        "plan": "pro",
        "source": "demo_page",
        "utm_source": "google",
        "utm_campaign": "launch",
        "utm_bogus": "ignored",
    }
    assert env.client.post("/api/leads", json=payload).status_code == 200
    (row,) = env.rows()
    assert row["company_size"] == "6-20" and row["current_tools"] == "Excel" and row["plan"] == "pro"
    assert row["source"] == "demo_page" and row["topic"] == "pricing" and row["message"] == "hello"
    assert row["utm"] == {"utm_source": "google", "utm_campaign": "launch"}


def test_bearer_token_sent(sessions):
    e = Env(sessions, token="s3cret")
    assert e.client.post("/api/leads", json=VALID).status_code == 200
    assert e.calls[0].headers["authorization"] == "Bearer s3cret"


def test_fields_are_truncated(env):
    env.client.post("/api/leads", json={**VALID, "phone": "9" * 100, "message": "m" * 5000, "topic": "t" * 99})
    body = json.loads(env.calls[0].content)
    assert len(body["phone"]) == 40 and len(body["message"]) == 2000 and len(body["topic"]) == 40
    (row,) = env.rows()
    assert len(row["phone"]) == 40 and len(row["message"]) == 2000


@pytest.mark.parametrize(
    "payload",
    [
        {**VALID, "kind": "other"},
        {**VALID, "kind": None},
        {**VALID, "name": "   "},
        {**VALID, "email": "not-an-email"},
        {**VALID, "email": "a@b.c"},
        {"kind": "demo"},
    ],
)
def test_validation_errors_not_saved(env, payload):
    res = env.client.post("/api/leads", json=payload)
    assert res.status_code == 400
    assert res.json() == {"error": "Please check the form and try again."}
    assert env.calls == [] and env.rows() == []


@pytest.mark.parametrize("raw", [b"not json", b"[]", b"null", b""])
def test_invalid_body(env, raw):
    res = env.client.post("/api/leads", content=raw, headers={"content-type": "application/json"})
    assert res.status_code == 400 and res.json() == {"error": "Invalid request."}
    assert env.rows() == []


def test_honeypot_accepts_silently_without_saving_or_delivery(env):
    res = env.client.post("/api/leads", json={**VALID, "website": "http://spam.example"})
    assert res.status_code == 200 and res.json() == {"ok": True}
    assert env.calls == [] and env.rows() == []


def test_honeypot_wins_even_if_invalid(env):
    res = env.client.post("/api/leads", json={"website": "x", "kind": "bad"})
    assert res.status_code == 200 and env.calls == [] and env.rows() == []


def test_unconfigured_returns_503_but_lead_is_saved(sessions):
    e = Env(sessions, url="")
    res = e.client.post("/api/leads", json=VALID)
    assert res.status_code == 503
    assert res.json() == {
        "error": "We couldn't send your request right now. Please try again shortly.",
        "configured": False,
    }
    assert e.calls == []
    (row,) = e.rows()
    assert row["email"] == "jane@example.com"
    assert row["webhook_status"] == "not_configured" and row["webhook_attempts"] == 0


def test_webhook_error_status_returns_502_and_is_recorded(sessions):
    e = Env(sessions, status=500)
    res = e.client.post("/api/leads", json=VALID)
    assert res.status_code == 502 and res.json()["configured"] is True
    (row,) = e.rows()
    assert row["webhook_status"] == "failed" and row["webhook_attempts"] == 1
    assert "500" in row["last_error"]


def test_webhook_exception_returns_502_and_is_recorded(sessions):
    e = Env(sessions, raises=True)
    res = e.client.post("/api/leads", json=VALID)
    assert res.status_code == 502 and res.json()["configured"] is True
    (row,) = e.rows()
    assert row["webhook_status"] == "failed" and "ConnectTimeout" in row["last_error"]


def test_database_down_still_forwards_lead(sessions):
    """If the save fails the lead is not lost: it is still forwarded and the form sees success."""
    e = Env(sessions)

    class Broken:
        def __call__(self):
            raise_ = RuntimeError("db down")

            class S:
                def add(self, _):
                    pass

                async def commit(self):
                    raise raise_

                async def rollback(self):
                    pass

                async def close(self):
                    pass

            return S()

    e.app.dependency_overrides[get_sessionmaker] = lambda: Broken()
    res = e.client.post("/api/leads", json=VALID)
    assert res.status_code == 200 and len(e.calls) == 1
    assert e.rows() == []


def test_migration_matches_models(db_ready, sessions):
    """The baseline revision creates exactly the columns the model declares."""
    from app.models import Lead

    rows = fetch_rows(
        sessions, "SELECT column_name FROM information_schema.columns WHERE table_name='leads' ORDER BY column_name"
    )
    assert {r["column_name"] for r in rows} == {c.name for c in Lead.__table__.columns}

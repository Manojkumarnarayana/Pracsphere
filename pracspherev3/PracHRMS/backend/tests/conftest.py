"""Test harness: SQLite file DB, in-process fake PracAuth, fake PracHub. Env is set before `app` is imported."""
from __future__ import annotations

import hashlib
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="prac-test-")
os.environ.update({
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db"),
    "PRACAUTH_URL": "http://pracauth.test",
    "PRACAUTH_ISSUER": "http://pracauth.test",
    "PRACAUTH_TENANT": "acme",
    "APP_ENV": "test",
    "PRACAUTH_TENANT_ID": "",
    "HUB_URL": "http://hub.test",
    "HUB_SERVICE_KEY": "hub-key-for-tests",
    "SERVICE_KEYS": "prachub:" + hashlib.sha256(b"svc-hub").hexdigest() + ":events|staff;"
                    "pracfinance:" + hashlib.sha256(b"svc-finance").hexdigest() + ":finance|staff",
    "SECRET_KEY": "test-secret-key-for-hrms-0123456789abcdef",
    "FINANCE_URL": "http://finance.test",
    "FINANCE_SERVICE_KEY": "key-from-finance",
    "FOUR_EYES_RATES": "false",
})

import json  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import auth, finance_client, hub_client  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.vendor.pracauth_client import PracAuthClient  # noqa: E402
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402

from .fake_hub import FakeHub  # noqa: E402

APP_KEY = get_settings().app_key


@pytest.fixture()
def fake_auth():
    fake = FakePracAuth(issuer="http://pracauth.test", tenant="acme")
    auth.set_client(PracAuthClient("http://pracauth.test", issuer="http://pracauth.test", tenant="acme",
                                   transport=fake.transport()))
    yield fake
    auth.set_client(None)


@pytest.fixture()
def hub():
    h = FakeHub()
    hub_client.set_transport(h.transport())
    yield h
    hub_client.set_transport(None)


class FakeFinance:
    """PracFinance stand-in: asset assignments per employee, and postings deduplicated on Idempotency-Key."""

    def __init__(self) -> None:
        self.assets: dict[str, list[dict]] = {}
        self.posts: list[dict] = []
        self.fail_next = 0
        self.down = False
        self.tenants: set[str] = set()

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, req: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("finance down")
        if req.headers.get("x-prac-service-key") != "key-from-finance":
            return httpx.Response(401)
        if not req.headers.get("x-prac-tenant"):
            return httpx.Response(400, json={"detail": {"code": "tenant_required"}})
        self.tenants.add(req.headers["x-prac-tenant"])
        if req.url.path == "/api/int/assets/assignments":
            return httpx.Response(200, json={"items": self.assets.get(req.url.params.get("employee_id", ""), [])})
        if req.method == "POST":
            if self.fail_next:
                self.fail_next -= 1
                return httpx.Response(503, json={"error": "busy"})
            key = req.headers.get("idempotency-key", "")
            prior = next((p for p in self.posts if p["key"] == key), None)
            if prior is None:
                prior = {"key": key, "path": req.url.path, "body": json.loads(req.content), "ref": f"FIN-{len(self.posts) + 1}"}
                self.posts.append(prior)
            return httpx.Response(201, json={"finance_ref": prior["ref"]})
        return httpx.Response(404)


@pytest.fixture()
def finance():
    f = FakeFinance()
    finance_client.set_transport(f.transport())
    yield f
    finance_client.set_transport(None)


@pytest.fixture(autouse=True)
def _db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture()
def http(fake_auth, hub, finance):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def login(fake_auth):
    """login("member") -> Authorization headers for a fresh user with that level (None = no grant)."""
    made: dict[str, dict] = {}

    def _login(level: str | None = "member", email: str | None = None, name: str = "") -> dict[str, str]:
        email = email or f"{level or 'nogrant'}@acme.test"
        if email not in made:
            roles = [f"app:{APP_KEY}:{level}"] if level else []
            uid = fake_auth.add_user(email, "pw-pw-pw-pw-12", roles=roles, display_name=name or email.split("@")[0].title())
            fake_auth.sessions_for = getattr(fake_auth, "sessions_for", {})
            made[email] = {"uid": uid, "roles": roles}
        u = made[email]
        sid = "s-" + u["uid"]
        fake_auth.sessions[sid] = {"user": u["uid"], "alive": True}
        return {"Authorization": "Bearer " + fake_auth.sign(u["uid"], roles=u["roles"], sid=sid)}

    return _login

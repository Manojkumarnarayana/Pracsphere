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
    "SERVICE_KEYS": "prachub:" + hashlib.sha256(b"svc-hub").hexdigest() + ":events|portal;"
                    "pracclientportal:" + hashlib.sha256(b"svc-portal").hexdigest() + ":portal;"
                    "pracaudit:" + hashlib.sha256(b"svc-audit").hexdigest() + ":signals",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import auth, hub_client  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.deps import reset_seed_cache  # noqa: E402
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


@pytest.fixture(autouse=True)
def _db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    reset_seed_cache()
    yield


@pytest.fixture()
def http(fake_auth, hub):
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


@pytest.fixture()
def uid(fake_auth):
    """uid("manager@acme.test") -> the PracAuth user id behind a login() e-mail."""
    return lambda email: fake_auth.users[email]["id"]


@pytest.fixture()
def emp(uid):
    """emp(email) -> the development employee id ("user:<pracauth id>") used when PracHRMS is not configured."""
    return lambda email: "user:" + uid(email)

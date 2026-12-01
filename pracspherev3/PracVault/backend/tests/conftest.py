import os
import shutil
import tempfile

_TMP = tempfile.mkdtemp(prefix="pracvault-test-")
os.environ.update({
    "APP_ENV": "test",
    "DATABASE_URL": f"sqlite:///{_TMP.replace(os.sep, '/')}/test.db",
    "STORAGE_DIR": f"{_TMP}/storage",
    "SECRET_KEY": "test-secret-test-secret-test-secret-123456",
    "ADMIN_USERNAME": "admin",
    "ADMIN_PASSWORD": "AdminPass!123",
    "MAX_UPLOAD_MB": "1",
    "PUBLIC_RATE_LIMIT": "40",
    "SHARE_PASSWORD_MAX_FAILS": "3",
    # PracClientPortal feed (D-21): key "psk-portal-test" for caller pracclientportal; events to a fake PracHub
    "PORTAL_ENABLED": "true",
    "PORTAL_TENANT_ID": "firm-tenant",
    "SERVICE_KEYS": "pracclientportal:" + __import__("hashlib").sha256(b"psk-portal-test").hexdigest() + ":portal;"
                    + "other:" + __import__("hashlib").sha256(b"psk-other").hexdigest() + ":docs;"
                    + "prachub:" + __import__("hashlib").sha256(b"psk-hub-hook").hexdigest() + ":events;"
                    + "pracdraftdesk:" + __import__("hashlib").sha256(b"psk-draftdesk-docs").hexdigest() + ":documents;"
                    + "pracaudit:" + __import__("hashlib").sha256(b"psk-audit-docs").hexdigest() + ":documents;"
                    # gap1 P1-03: two apps that raise document requests (scope requests)
                    + "practds:" + __import__("hashlib").sha256(b"psk-tds-req").hexdigest() + ":requests;"
                    + "praclicenses:" + __import__("hashlib").sha256(b"psk-lic-req").hexdigest() + ":requests",
    "HUB_URL": "http://hub.test",
    "HUB_SERVICE_KEY": "hub-key-for-vault",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app, bootstrap  # noqa: E402
from app.ratelimit import limiter  # noqa: E402

PDF = b"%PDF-1.4\n%test\n"


def pytest_sessionfinish(session, exitstatus):
    engine.dispose()
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture()
def http():
    Base.metadata.drop_all(engine)
    shutil.rmtree(get_settings().storage_dir, ignore_errors=True)
    from app.services.storage import get_storage
    get_storage.cache_clear()
    limiter.reset()
    bootstrap()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth(http):
    r = http.post("/api/auth/login", json={"username": "admin", "password": "AdminPass!123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def staff(http, auth):
    r = http.post("/api/users", headers=auth, json={"username": "staffer", "password": "StaffPass!123", "role": "staff"})
    assert r.status_code == 201, r.text
    t = http.post("/api/auth/login", json={"username": "staffer", "password": "StaffPass!123"}).json()["access_token"]
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture()
def client_id(http, auth):
    r = http.post("/api/clients", headers=auth, json={"name": "Acme Traders", "pan": "ABCDE1234F"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(http, auth, client_id, name="a.pdf", content=PDF + b"one", **fields):
    data = {"client_id": str(client_id), **{k: str(v) for k, v in fields.items()}}
    return http.post("/api/documents", headers=auth, data=data, files={"file": (name, content, "application/pdf")})


@pytest.fixture()
def doc(http, auth, client_id):
    r = upload(http, auth, client_id, title="Return", doc_type="Income Tax Return", financial_year="2022-23", tags="itr,Final")
    assert r.status_code == 201, r.text
    return r.json()

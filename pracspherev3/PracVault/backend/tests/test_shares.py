from datetime import timedelta

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import ShareLink, utcnow

from .conftest import PDF


def make_share(http, auth, doc, **body):
    r = http.post(f"/api/documents/{doc['id']}/shares", headers=auth, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def pub(http, token, pw=None):
    return http.get(f"/api/public/shares/{token}/download", headers={"X-Share-Password": pw} if pw else {})


def test_share_roundtrip_public_no_auth(http, auth, doc):
    s = make_share(http, auth, doc, expires_in_hours=2)
    assert s["path"] == f"/s/{s['token']}" and len(s["token"]) >= 40
    info = http.get(f"/api/public/shares/{s['token']}")
    assert info.status_code == 200 and info.json()["filename"] == "a.pdf" and not info.json()["requires_password"]
    r = pub(http, s["token"])
    assert r.status_code == 200 and r.content == PDF + b"one"
    assert r.headers["content-disposition"].startswith("attachment")
    # token is never stored in clear
    with SessionLocal() as db:
        row = db.scalars(select(ShareLink)).first()
        assert s["token"] not in (row.token_hash, row.token_hint) and len(row.token_hash) == 64
    listed = http.get(f"/api/documents/{doc['id']}/shares", headers=auth).json()
    assert listed[0]["download_count"] == 1 and "token" not in listed[0]


def test_unknown_token_404(http):
    assert http.get("/api/public/shares/does-not-exist").status_code == 404
    assert pub(http, "x" * 43).status_code == 404


def test_expired_link_410(http, auth, doc):
    s = make_share(http, auth, doc)
    with SessionLocal() as db:
        row = db.scalars(select(ShareLink)).first()
        row.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    for r in (pub(http, s["token"]), http.get(f"/api/public/shares/{s['token']}")):
        assert r.status_code == 410 and r.json()["detail"]["code"] == "expired"
    assert http.get(f"/api/documents/{doc['id']}/shares", headers=auth).json()[0]["status"] == "expired"


def test_revoked_link_410(http, auth, doc):
    s = make_share(http, auth, doc)
    assert pub(http, s["token"]).status_code == 200
    assert http.post(f"/api/shares/{s['id']}/revoke", headers=auth).json()["status"] == "revoked"
    r = pub(http, s["token"])
    assert r.status_code == 410 and r.json()["detail"]["code"] == "revoked"


def test_max_downloads_enforced(http, auth, doc):
    s = make_share(http, auth, doc, max_downloads=2)
    assert pub(http, s["token"]).status_code == 200
    assert http.get(f"/api/public/shares/{s['token']}").json()["downloads_left"] == 1
    assert pub(http, s["token"]).status_code == 200
    r = pub(http, s["token"])
    assert r.status_code == 410 and r.json()["detail"]["code"] == "exhausted"
    with SessionLocal() as db:
        assert db.scalars(select(ShareLink)).first().download_count == 2


def test_password_protected_link(http, auth, doc):
    s = make_share(http, auth, doc, password="s3cret!")
    assert http.get(f"/api/public/shares/{s['token']}").json()["requires_password"] is True
    assert pub(http, s["token"]).status_code == 401
    assert pub(http, s["token"], "wrong").status_code == 401
    assert pub(http, s["token"], "s3cret!").status_code == 200
    with SessionLocal() as db:
        h = db.scalars(select(ShareLink)).first().password_hash
        assert h.startswith("scrypt$") and "s3cret" not in h


def test_password_bruteforce_lockout(http, auth, doc):
    s = make_share(http, auth, doc, password="s3cret!")
    codes = [pub(http, s["token"], f"guess{i}").status_code for i in range(3)]
    assert codes == [401, 401, 401]
    assert pub(http, s["token"], "s3cret!").status_code == 429  # even the right password is locked out


def test_public_rate_limit(http, auth, doc):
    codes = {http.get("/api/public/shares/nope").status_code for _ in range(60)}
    assert 429 in codes


def test_trashed_document_link_gone_and_restore_revives(http, auth, doc):
    s = make_share(http, auth, doc)
    http.delete(f"/api/documents/{doc['id']}", headers=auth)
    r = pub(http, s["token"])
    assert r.status_code == 410 and r.json()["detail"]["code"] == "document_removed"
    http.post(f"/api/documents/{doc['id']}/restore", headers=auth)
    assert pub(http, s["token"]).status_code == 200


def test_pinned_version_vs_current(http, auth, doc):
    pinned = make_share(http, auth, doc, version_no=1)
    live = make_share(http, auth, doc)
    http.post(f"/api/documents/{doc['id']}/versions", headers=auth, files={"file": ("a.pdf", PDF + b"two", "application/pdf")})
    assert pub(http, pinned["token"]).content == PDF + b"one"
    assert pub(http, live["token"]).content == PDF + b"two"
    assert http.post(f"/api/documents/{doc['id']}/shares", headers=auth, json={"version_no": 9}).status_code == 404


def test_share_limits_and_audit(http, auth, doc):
    assert http.post(f"/api/documents/{doc['id']}/shares", headers=auth, json={"expires_in_hours": 99999}).status_code == 422
    s = make_share(http, auth, doc)
    pub(http, s["token"])
    actions = [a["action"] for a in http.get("/api/audit?entity_type=share", headers=auth).json()["items"]]
    assert "share.create" in actions and "share.download" in actions
    row = next(a for a in http.get("/api/audit?action=share.download", headers=auth).json()["items"])
    assert row["username"] == "public" and row["ip"]


def test_share_requires_auth_to_create_and_revoke(http, doc):
    assert http.post(f"/api/documents/{doc['id']}/shares", json={}).status_code == 401
    assert http.post("/api/shares/1/revoke").status_code == 401

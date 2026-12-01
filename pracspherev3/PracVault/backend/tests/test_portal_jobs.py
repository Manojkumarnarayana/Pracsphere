"""Government-portal logins, the job queue and agent tokens (decision D-25)."""
import dataclasses
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select, text

from app import credentials_crypto as cc
from app.config import get_settings
from app.database import SessionLocal
from app.models import AgentToken, AuditLog, PortalCredential

KEY = Fernet.generate_key().decode()
SECRET = "Gst#Pass-2026!"


@pytest.fixture(autouse=True)
def crypto_key(monkeypatch):
    s = dataclasses.replace(get_settings(), credentials_key=KEY)
    monkeypatch.setattr(cc, "get_settings", lambda: s)


def cred(http, auth, client_id, portal="gst", username="27ABCDE1234F1Z5", password=SECRET):
    r = http.post("/api/portal-credentials", headers=auth, json={"client_id": client_id, "portal_type": portal,
                                                                  "username": username, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def token(http, h, name="laptop", days=30):
    r = http.post("/api/me/agent-tokens", headers=h, json={"name": name, "days": days})
    assert r.status_code == 201, r.text
    return {"X-Prac-Agent-Token": r.json()["token"]}, r.json()


def test_credentials_admin_only_masked_and_encrypted(http, auth, staff, client_id):
    assert http.post("/api/portal-credentials", headers=staff, json={"client_id": client_id, "portal_type": "gst",
                                                                    "username": "u", "password": "p"}).status_code == 403
    c = cred(http, auth, client_id)
    assert c["username_masked"] == "27A***********5" and c["has_password"] and "password" not in c
    listed = http.get("/api/portal-credentials", headers=staff, params={"client_id": client_id}).json()
    assert listed["enabled"] and listed["items"][0]["id"] == c["id"] and SECRET not in str(listed)
    with SessionLocal() as db:
        row = db.get(PortalCredential, c["id"])
        assert row.password_enc and SECRET not in row.password_enc and cc.decrypt(row.password_enc) == SECRET
        raw = db.execute(text("select password_enc from portal_credentials")).scalar()
        assert SECRET not in raw
    assert http.post(f"/api/portal-credentials/{c['id']}/reveal", headers=staff, json={"reason": "check"}).status_code == 403
    assert http.post(f"/api/portal-credentials/{c['id']}/reveal", headers=auth, json={"reason": ""}).status_code == 422
    r = http.post(f"/api/portal-credentials/{c['id']}/reveal", headers=auth, json={"reason": "client asked on phone"})
    assert r.json() == {"username": "27ABCDE1234F1Z5", "password": SECRET}
    http.patch(f"/api/portal-credentials/{c['id']}", headers=auth, json={"password": "New#Pass1"})
    assert http.post(f"/api/portal-credentials/{c['id']}/reveal", headers=auth, json={"reason": "verify"}).json()["password"] == "New#Pass1"
    with SessionLocal() as db:
        logs = db.scalars(select(AuditLog).where(AuditLog.entity_type == "portal_credential")).all()
        assert {"credential.created", "credential.revealed", "credential.updated"} <= {x.action for x in logs}
        assert all(SECRET not in (x.detail or "") and "New#Pass1" not in (x.detail or "") for x in logs)
        assert any("client asked on phone" in x.detail for x in logs if x.action == "credential.revealed")


def test_feature_off_without_key(http, auth, client_id, monkeypatch):
    s = dataclasses.replace(get_settings(), credentials_key="")
    monkeypatch.setattr(cc, "get_settings", lambda: s)
    r = http.post("/api/portal-credentials", headers=auth, json={"client_id": client_id, "portal_type": "gst", "username": "u", "password": "p"})
    assert r.status_code == 503 and "CREDENTIALS_KEY" in r.json()["detail"]
    assert http.get("/api/portal-credentials", headers=auth).json()["enabled"] is False


def test_agent_flow_claim_once_and_complete(http, auth, staff, client_id):
    c = cred(http, auth, client_id, portal="income_tax", username="ABCDE1234F")
    j = http.post("/api/portal-jobs", headers=staff, json={"credential_id": c["id"], "notes": "download 26AS"}).json()
    assert j["status"] == "pending" and j["portal_type"] == "income_tax" and j["client_name"] == "Acme Traders"
    agent_h, info = token(http, staff)
    assert info["token"].startswith("pva_") and "token" not in http.get("/api/me/agent-tokens", headers=staff).json()["items"][0]
    with SessionLocal() as db:
        assert info["token"] not in str([t.token_hash for t in db.scalars(select(AgentToken))])  # only the hash is kept
    assert http.get("/api/agent/me", headers=agent_h).json()["user"]["username"] == "staffer"
    jobs = http.get("/api/agent/portal-jobs", headers=agent_h).json()["jobs"]
    assert [x["id"] for x in jobs] == [j["id"]]

    r = http.post(f"/api/agent/portal-jobs/{j['id']}/claim", headers=agent_h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["username"] == "ABCDE1234F" and body["password"] == SECRET and body["url"].startswith("https://eportal.incometax.gov.in")
    assert body["job"]["status"] == "claimed" and body["job"]["claimed_by_name"] == "staffer"
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/claim", headers=agent_h).status_code == 409  # never twice
    assert http.get("/api/agent/portal-jobs", headers=agent_h).json()["jobs"] == []
    assert len(http.get("/api/agent/portal-jobs", headers=agent_h, params={"status": "claimed"}).json()["jobs"]) == 1

    admin_agent, _ = token(http, auth, "admin pc")
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/complete", headers=admin_agent, json={"status": "completed"}).status_code == 403
    r = http.post(f"/api/agent/portal-jobs/{j['id']}/complete", headers=agent_h, json={"status": "failed", "result_note": "OTP not received"})
    assert r.json()["status"] == "failed" and r.json()["result_note"] == "OTP not received"
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/complete", headers=agent_h, json={"status": "completed"}).status_code == 409
    with SessionLocal() as db:
        acts = [x.action for x in db.scalars(select(AuditLog).order_by(AuditLog.id))]
        assert "portal_job.claimed" in acts and "portal_job.failed" in acts
        assert any(x.action == "credential.revealed" and "agent token" in x.detail for x in db.scalars(select(AuditLog)))


def test_assignment_limits_who_can_claim(http, auth, staff, client_id):
    c = cred(http, auth, client_id)
    admin_id = http.get("/api/auth/me", headers=auth).json()["id"]
    j = http.post("/api/portal-jobs", headers=auth, json={"credential_id": c["id"], "assigned_to_id": admin_id}).json()
    staff_agent, _ = token(http, staff)
    assert http.get("/api/agent/portal-jobs", headers=staff_agent).json()["jobs"] == []
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/claim", headers=staff_agent).status_code == 403
    admin_agent, _ = token(http, auth)
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/claim", headers=admin_agent).status_code == 200


def test_bad_expired_revoked_tokens(http, auth, staff, client_id):
    assert http.get("/api/agent/me").status_code == 401
    assert http.get("/api/agent/me", headers={"X-Prac-Agent-Token": "pva_nope"}).status_code == 401
    staff_bearer = staff["Authorization"].split()[1]
    assert http.get("/api/agent/me", headers={"X-Prac-Agent-Token": staff_bearer}).status_code == 401  # a session token is not an agent token
    assert http.get("/api/agent/portal-jobs", headers=staff).status_code == 401  # nor the other way round

    h, info = token(http, staff)
    assert http.delete(f"/api/me/agent-tokens/{info['id']}", headers=staff).status_code == 204
    assert http.get("/api/agent/me", headers=h).status_code == 401

    h2, info2 = token(http, staff)
    with SessionLocal() as db:
        t = db.get(AgentToken, info2["id"])
        t.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        db.commit()
    assert http.get("/api/agent/me", headers=h2).status_code == 401

    h3, _ = token(http, staff)
    uid = http.get("/api/auth/me", headers=staff).json()["id"]
    assert http.patch(f"/api/users/{uid}", headers=auth, json={"is_active": False}).status_code == 200
    assert http.get("/api/agent/me", headers=h3).status_code == 401  # deactivating the person stops their agents


def test_token_lifetime_capped_and_others_tokens_hidden(http, auth, staff):
    _, info = token(http, staff, days=90)
    exp = datetime.fromisoformat(info["expires_at"].rstrip("Z"))
    assert exp - datetime.now(timezone.utc).replace(tzinfo=None) <= timedelta(days=30, minutes=1)
    _, admin_tok = token(http, auth)
    assert all(t["id"] != admin_tok["id"] for t in http.get("/api/me/agent-tokens", headers=staff).json()["items"])
    assert http.delete(f"/api/me/agent-tokens/{admin_tok['id']}", headers=staff).status_code == 404


def test_scheduled_job_becomes_claimable(http, auth, staff, client_id):
    c = cred(http, auth, client_id, portal="traces", username="HYDA12345B")
    soon = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    j = http.post("/api/portal-jobs", headers=staff, json={"credential_id": c["id"], "scheduled_for": soon}).json()
    assert j["status"] == "scheduled"
    h, _ = token(http, staff)
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/claim", headers=h).status_code == 409
    with SessionLocal() as db:
        db.execute(text("update portal_jobs set scheduled_for = :t"), {"t": datetime(2020, 1, 1)})
        db.commit()
    assert [x["id"] for x in http.get("/api/agent/portal-jobs", headers=h).json()["jobs"]] == [j["id"]]
    assert http.post(f"/api/agent/portal-jobs/{j['id']}/claim", headers=h).json()["url"] == "https://www.tdscpc.gov.in/app/login.xhtml"


def test_cancel_and_remove_rules(http, auth, staff, client_id):
    c = cred(http, auth, client_id)
    j = http.post("/api/portal-jobs", headers=auth, json={"credential_id": c["id"]}).json()
    assert http.post(f"/api/portal-jobs/{j['id']}/cancel", headers=staff).status_code == 403  # not the creator
    assert http.delete(f"/api/portal-credentials/{c['id']}", headers=auth).status_code == 409  # open job
    assert http.post(f"/api/portal-jobs/{j['id']}/cancel", headers=auth).json()["status"] == "cancelled"
    assert http.delete(f"/api/portal-credentials/{c['id']}", headers=auth).status_code == 204
    left = http.get("/api/portal-credentials", headers=auth).json()["items"][0]
    assert left["removed"] and not left["has_password"]  # wiped, job history kept
    with SessionLocal() as db:
        assert db.get(PortalCredential, c["id"]).password_enc == ""
    assert http.post("/api/portal-jobs", headers=auth, json={"credential_id": c["id"]}).status_code == 422
    c2 = cred(http, auth, client_id, portal="mca", username="sai@example.com")
    assert http.delete(f"/api/portal-credentials/{c2['id']}", headers=auth).status_code == 204
    assert all(x["id"] != c2["id"] for x in http.get("/api/portal-credentials", headers=auth).json()["items"])  # no history: gone

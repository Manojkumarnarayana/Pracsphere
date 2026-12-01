"""PracHub party webhook: party.merged re-points clients.party_id, keeping both clients on a conflict."""
import uuid

from sqlalchemy import select

from app.database import SessionLocal
from app.models import AuditLog, Client

HOOK = {"X-Prac-Service-Key": "psk-hub-hook"}
OLD, NEW = str(uuid.uuid4()), str(uuid.uuid4())


def _client(http, auth, name, party_id=None):
    r = http.post("/api/clients", headers=auth, json={"name": name, "party_id": party_id})
    assert r.status_code == 201, r.text
    return r.json()


def _merge(http, merged, survivor, headers=HOOK):
    return http.post("/api/events/party", headers=headers,
                     json={"action": "party.merged", "party_id": survivor, "metadata": {"survivor_id": survivor, "merged_id": merged}})


def test_merge_repoints_client(http, auth):
    c = _client(http, auth, "Old Name Traders", OLD)
    assert _merge(http, OLD, NEW).json() == {"repointed": 1}
    with SessionLocal() as db:
        assert db.get(Client, c["id"]).party_id == NEW
        assert db.scalar(select(AuditLog).where(AuditLog.action == "client.party_merged")).username == "prachub (service)"
    assert _merge(http, OLD, NEW).json() == {"repointed": 0}  # repeat delivery is harmless


def test_merge_conflict_keeps_both_clients(http, auth):
    a = _client(http, auth, "Duplicate One", OLD)
    b = _client(http, auth, "Survivor Two", NEW)
    r = _merge(http, OLD, NEW).json()
    assert r == {"repointed": 0, "conflict_client_id": a["id"]}
    with SessionLocal() as db:
        assert db.get(Client, a["id"]).party_id is None and db.get(Client, b["id"]).party_id == NEW
        assert db.scalar(select(AuditLog).where(AuditLog.action == "client.party_conflict")) is not None


def test_webhook_guards(http):
    assert _merge(http, OLD, NEW, headers={}).status_code == 401
    assert _merge(http, OLD, NEW, headers={"X-Prac-Service-Key": "psk-portal-test"}).status_code == 403  # portal key, no events scope
    assert http.post("/api/events/party", headers=HOOK, json={"action": "party.merged", "metadata": {}}).status_code == 422
    assert http.post("/api/events/party", headers=HOOK, json={"action": "party.updated"}).json() == {"ignored": "party.updated"}

"""gap1 P1-04: PracTax notices are pushed to the PracHub notice register after each commit."""
import json
import uuid

import httpx
import pytest

from app import notice_register as NR
from app.config import settings
from app.database import SessionLocal
from app.models import Client, Notice

HUB_KEY = "practax-hub-key-for-tests"


class Recorder:
    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.down = False
        self.status = 201

    def __call__(self, req: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("hub down")
        self.calls.append(req)
        if req.method == "DELETE":
            return httpx.Response(200, json={"result": "removed"})
        return httpx.Response(self.status, json={"result": "created" if self.status == 201 else "updated"})

    def body(self, i: int = -1) -> dict:
        return json.loads(self.calls[i].content)


@pytest.fixture()
def hub(monkeypatch):
    rec = Recorder()
    monkeypatch.setattr(settings, "hub_service_key", HUB_KEY)
    monkeypatch.setattr(settings, "hub_url", "http://hub.test")
    monkeypatch.setattr(settings, "pracauth_tenant_id", "tenant-1")
    NR.set_transport(httpx.MockTransport(rec))
    yield rec
    NR.set_transport(None)


def _notice(client, auth, client_id, **kw):
    body = {"client_id": client_id, "section": "143(2)", "ay": "2025-26", "din": "ITBA/AST/S/143(2)/2026-27/1000001",
            "received_date": "2026-10-01", "response_due_date": "2026-10-20", "description": "Scrutiny of a refund claim",
            "notes": "working notes stay in PracTax", **kw}
    r = client.post("/api/notices", headers=auth, json=body)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.parametrize("section,kind", [("143(2)", "scrutiny"), ("142(1)", "scrutiny"), ("143(3)", "assessment"),
                                          ("144", "assessment"), ("147", "assessment"), ("148", "assessment"),
                                          ("148A", "assessment"), ("156", "demand"), ("245", "demand"),
                                          ("139(9)", "notice"), ("other", "notice")])
def test_kind_by_section(section, kind):
    assert NR.kind_for(section) == kind


def test_payload_mapping(client, auth, person):
    n = _notice(client, auth, person["id"], status="replied", hearing_date="2026-11-12", demand_amount=12345.5)
    with SessionLocal() as db:
        b = NR.payload(db, db.get(Notice, n["id"]))
    assert b["authority"] == "income_tax" and b["act"] == "Income-tax Act, 1961"
    assert b["kind"] == "scrutiny" and b["stage"] == "reply_filed" and b["source_status"] == "replied"
    assert b["section"] == "143(2)" and b["period"] == "AY 2025-26"
    assert b["hearing_dates"] == ["2026-11-12"] and b["reply_due"] == "2026-10-20" and b["received_date"] == "2026-10-01"
    assert b["demand_amount"] == "12345.50" and b["reference_no"].startswith("ITBA/")
    assert b["subject"] == "Scrutiny of a refund claim" and b["party_label"] == person["name"]
    assert b["party_id"] is None  # this client is not linked to a PracHub party
    assert b["record_url"].endswith(f"/notices?focus={n['id']}")
    assert "working notes" not in json.dumps(b)  # notes never leave PracTax
    assert "source_updated_at" not in b


@pytest.mark.parametrize("status,stage", [("received", "received"), ("in_progress", "received"), ("replied", "reply_filed"),
                                          ("appealed", "appeal_filed"), ("closed", "closed")])
def test_stage_by_status(status, stage):
    assert NR.STAGES[status] == stage


def test_party_and_subject_fallback(client, auth, person):
    n = _notice(client, auth, person["id"], section="156", description=None, hearing_date=None)
    pid = str(uuid.uuid4())
    with SessionLocal() as db:
        db.get(Client, person["id"]).party_id = pid
        db.flush()
        b = NR.payload(db, db.get(Notice, n["id"]))
        db.rollback()
    assert b["party_id"] == pid and b["subject"] == "Notice u/s 156" and b["kind"] == "demand" and b["hearing_dates"] == []


def test_push_on_create_update_delete(client, auth, person, hub):
    n = _notice(client, auth, person["id"])
    req = hub.calls[-1]
    assert req.method == "PUT"
    assert str(req.url) == f"http://hub.test/api/notices/sources/practax/notice/{n['id']}"
    assert req.headers["x-prac-service-key"] == HUB_KEY and req.headers["x-prac-tenant"] == "tenant-1"
    assert hub.body()["stage"] == "received"
    upd = {k: v for k, v in n.items() if k not in ("id", "client_name", "overdue", "days_left")}
    r = client.put(f"/api/notices/{n['id']}", headers=auth, json={**upd, "status": "replied", "reply_date": "2026-10-15",
                                                                   "hearing_date": "2026-11-20"})
    assert r.status_code == 200, r.text
    assert r.json()["hearing_date"] == "2026-11-20"
    assert hub.calls[-1].method == "PUT" and hub.body()["stage"] == "reply_filed" and hub.body()["hearing_dates"] == ["2026-11-20"]
    assert client.delete(f"/api/notices/{n['id']}", headers=auth).status_code == 204
    assert hub.calls[-1].method == "DELETE"
    assert str(hub.calls[-1].url) == f"http://hub.test/api/notices/sources/practax/notice/{n['id']}"


def test_no_call_without_hub_key(client, auth, person, monkeypatch):
    rec = Recorder()
    NR.set_transport(httpx.MockTransport(rec))
    monkeypatch.setattr(settings, "hub_service_key", "")
    try:
        n = _notice(client, auth, person["id"])
        assert client.delete(f"/api/notices/{n['id']}", headers=auth).status_code == 204
        with SessionLocal() as db:
            assert NR.push(db, 1) == "not_configured"
            assert NR.sync_all(db) == {"not_configured": 1}
    finally:
        NR.set_transport(None)
    assert rec.calls == []


def test_hub_failure_does_not_break_api_and_sync_repairs(client, auth, person, hub, caplog):
    hub.down = True
    n = _notice(client, auth, person["id"], description="Confidential-subject-text")
    assert hub.calls == []
    assert "Confidential-subject-text" not in caplog.text  # no notice values in the log
    hub.status = 500
    hub.down = False
    with SessionLocal() as db:
        assert NR.push(db, n["id"]) == "failed"
    hub.status = 201
    hub.calls.clear()
    with SessionLocal() as db:
        res = NR.sync_all(db)
    assert res.get("created", 0) >= 1 and "failed" not in res
    assert f"/notice/{n['id']}" in " ".join(str(c.url) for c in hub.calls)


def test_unknown_party_falls_back_to_label(client, auth, person, hub, monkeypatch):
    n = _notice(client, auth, person["id"])
    sent: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        b = json.loads(req.content)
        sent.append(b)
        if b.get("party_id"):
            return httpx.Response(422, json={"detail": {"code": "unknown_party", "message": "x"}})
        return httpx.Response(200, json={"result": "updated"})

    NR.set_transport(httpx.MockTransport(handler))
    monkeypatch.setattr(NR, "payload", lambda db, x: {"authority": "income_tax", "party_id": str(uuid.uuid4()), "party_label": "A"})
    with SessionLocal() as db:
        assert NR.push(db, n["id"]) == "updated"
    assert sent[0]["party_id"] and sent[1]["party_id"] is None

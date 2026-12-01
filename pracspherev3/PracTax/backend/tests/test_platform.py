"""PracSphere platform contracts for PracTax: manifest, audit + outbox, PracHub party link, party webhooks, portal feeds.

PracHub is an in-process fake (httpx.MockTransport); nothing leaves the process.
"""
import uuid

import httpx
import pytest
from sqlalchemy import select

from app import hub_client
from app.config import settings
from app.database import SessionLocal
from app.events import send_pending
from app.models import AuditLog, OutboxEvent
from app.service_auth import hash_key

HUB_KEY, PORTAL_KEY = "psk_test_hub_to_tax", "psk_test_portal_to_tax"
P1, P2, P3 = (str(uuid.uuid4()) for _ in range(3))
PARTIES = {
    P1: {"id": P1, "display_name": "Lakshmi Narayana Rao", "entity_type": "individual", "status": "active",
         "primary_identifier": {"type": "PAN", "value": "BQRPL7311K"}},
    P2: {"id": P2, "display_name": "Padma Devi", "entity_type": "individual", "status": "active",
         "primary_identifier": {"type": "PAN", "value": "CQRPD7312M"}},
    P3: {"id": P3, "display_name": "Old duplicate", "entity_type": "individual", "status": "merged", "merged_into_id": P1},
}


def _hub(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/api/parties/lookup":
        v = request.url.params.get("value")
        hit = next((p for p in PARTIES.values() if (p.get("primary_identifier") or {}).get("value") == v), None)
        return httpx.Response(200, json=hit) if hit else httpx.Response(404, json={"code": "not_found"})
    if path.startswith("/api/parties/"):
        p = PARTIES.get(path.rsplit("/", 1)[1])
        return httpx.Response(200, json=p) if p else httpx.Response(404, json={"code": "not_found"})
    return httpx.Response(500)


@pytest.fixture(autouse=True)
def platform(monkeypatch):
    hub_client.set_transport(httpx.MockTransport(_hub))
    monkeypatch.setattr(settings, "service_keys", f"prachub:{hash_key(HUB_KEY)}:events;pracclientportal:{hash_key(PORTAL_KEY)}:portal")
    monkeypatch.setattr(settings, "portal_enabled", True)
    monkeypatch.setattr(settings, "pracauth_tenant_id", "firm-1")
    yield
    hub_client.set_transport(None)


def _new_client(client, auth, name, pan):
    r = client.post("/api/clients", headers=auth, json={"name": name, "pan": pan, "entity_type": "individual"})
    assert r.status_code == 201, r.text
    return r.json()


def _events(label, action=None):
    """Outbox payloads for one record, matched on its (unique, per-test) label: SQLite reuses deleted row ids."""
    with SessionLocal() as db:
        rows = db.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at)).all()
        return [e.payload for e in rows if (not label or e.payload["entity"]["label"] == label)
                and (action is None or e.payload["action"] == action)]


def portal_get(client, party, feed, key=PORTAL_KEY, tenant="firm-1", **params):
    return client.get(f"/api/portal/parties/{party}/{feed}", params=params,
                      headers={"X-Prac-Service-Key": key, "X-Prac-Tenant": tenant, "X-Prac-On-Behalf-Of": "client-user-1"})


# ---------------- manifest ----------------
def test_manifest(client):
    m = client.get("/api/manifest").json()
    assert m["manifest_version"] == 1 and m["app_key"] == "practax"
    assert m["health_url"].endswith("/api/health")
    assert set(m["levels"]) == {"admin", "manager", "member", "viewer"}
    assert m["portal_feeds"] == ["itr", "advance_tax", "calendar"]  # TDS moved to PracTDS


# ---------------- audit + outbox ----------------
def test_client_changes_write_audit_and_outbox(client, auth):
    c = _new_client(client, auth, "Outbox Test", "EQRPO1001A")
    ev = _events("Outbox Test", "client.created")
    assert len(ev) == 1
    p = ev[0]
    assert p["app_key"] == "practax" and p["entity"] == {"type": "client", "id": str(c["id"]), "label": "Outbox Test"}
    assert p["occurred_at"].endswith("Z") and p["actor"]["kind"] == "staff" and p["tenant_id"] == "firm-1"
    with SessionLocal() as db:
        assert db.get(AuditLog, uuid.UUID(p["event_id"])) is not None  # same id in the local audit log

    body = {"name": "Outbox Test", "pan": "EQRPO1001A", "entity_type": "individual"}
    client.put(f"/api/clients/{c['id']}", headers=auth, json=body)  # nothing changed
    assert _events("Outbox Test", "client.updated") == []
    client.put(f"/api/clients/{c['id']}", headers=auth, json={**body, "regime_preference": "new"})
    upd = _events("Outbox Test", "client.updated")
    assert len(upd) == 1 and upd[0]["metadata"]["changed_fields"] == ["regime_preference"]


def test_rejected_change_leaves_no_event(client, auth):
    before = len(_events("", None))
    r = client.post("/api/clients", headers=auth, json={"name": "Dup", "pan": "EQRPO1001A", "entity_type": "individual"})
    assert r.status_code == 409
    assert len(_events("", None)) == before


def test_sender_delivers_retries_and_waits_for_key(client, auth, monkeypatch):
    _new_client(client, auth, "Sender Test", "EQRPS1002B")
    seen = []

    def ok(request):
        seen.append(request)
        return httpx.Response(202, json={"accepted": 1})

    monkeypatch.setattr(settings, "hub_service_key", "")
    with SessionLocal() as db:
        assert send_pending(db)["pending"] >= 1  # no key configured: events wait, nothing is sent
    monkeypatch.setattr(settings, "hub_service_key", "hub-key")
    with SessionLocal() as db, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500, text="boom"))) as h:
        res = send_pending(db, http=h, limit=100000)
        assert res["failed"] >= 1
        row = db.scalars(select(OutboxEvent).where(OutboxEvent.sent_at.is_(None))).first()
        assert row.attempts == 1 and "HTTP 500" in row.last_error
        db.execute(OutboxEvent.__table__.update().values(next_attempt_at=OutboxEvent.created_at))  # make them due again
        db.commit()
    with SessionLocal() as db, httpx.Client(transport=httpx.MockTransport(ok)) as h:
        assert send_pending(db, http=h, limit=100000)["sent"] >= 1
        assert db.scalars(select(OutboxEvent).where(OutboxEvent.sent_at.is_(None))).first() is None
    assert seen[0].url.path == "/api/events/ingest" and seen[0].headers["X-Prac-Service-Key"] == "hub-key"
    assert seen[0].headers["X-Prac-Tenant"] == "firm-1"


# ---------------- party link ----------------
def test_link_suggest_unlink(client, auth):
    c = _new_client(client, auth, "Lakshmi N Rao", "BQRPL7311K")
    sug = client.get(f"/api/clients/{c['id']}/party-suggestion", headers=auth).json()
    assert sug["party"]["party_id"] == P1 and sug["party"]["party_name"] == "Lakshmi Narayana Rao"

    r = client.put(f"/api/clients/{c['id']}/party", headers=auth, json={"party_id": P1})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["party_id"] == P1 and out["party_identifier"] == "BQRPL7311K" and out["portal_visible"] is False
    assert _events("Lakshmi N Rao", "client.party_linked")[0]["party_id"] == P1

    other = _new_client(client, auth, "Someone Else", "EQRPX1003C")
    r = client.put(f"/api/clients/{other['id']}/party", headers=auth, json={"party_id": P1})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "party_already_linked"
    assert client.put(f"/api/clients/{other['id']}/party", headers=auth, json={"party_id": str(uuid.uuid4())}).status_code == 422
    r = client.put(f"/api/clients/{other['id']}/party", headers=auth, json={"party_id": P3})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "party_merged"
    assert client.get("/api/clients", headers=auth, params={"linked": True}).json()[0]["party_id"] == P1

    r = client.delete(f"/api/clients/{c['id']}/party", headers=auth)
    assert r.json()["party_id"] is None
    client.put(f"/api/clients/{c['id']}/party", headers=auth, json={"party_id": P1})  # relink for later tests


def test_hub_down_is_503(client, auth):
    c = _new_client(client, auth, "Hub Down", "EQRPH1004D")

    def down(_r):
        raise httpx.ConnectError("refused")

    hub_client.set_transport(httpx.MockTransport(down))
    assert client.put(f"/api/clients/{c['id']}/party", headers=auth, json={"party_id": P2}).status_code == 503
    assert client.get(f"/api/clients/{c['id']}/party-suggestion", headers=auth).status_code == 503


# ---------------- PracHub webhooks ----------------
def _hook(client, body, key=HUB_KEY):
    return client.post("/api/events/party", json=body, headers={"X-Prac-Service-Key": key} if key else {})


def test_webhook_needs_key_and_scope(client):
    body = {"action": "party.updated", "party_id": P1, "metadata": {"snapshot": PARTIES[P1]}}
    assert _hook(client, body, key=None).status_code == 401
    assert _hook(client, body, key="wrong").status_code == 401
    assert _hook(client, body, key=PORTAL_KEY).status_code == 403  # portal key lacks the events scope


def test_webhook_updates_and_merges(client, auth):
    snap = {**PARTIES[P1], "display_name": "Lakshmi Narayana Rao Garu"}
    assert _hook(client, {"action": "party.updated", "party_id": P1, "metadata": {"snapshot": snap}}).json() == {"updated": 1}
    linked = [x for x in client.get("/api/clients", headers=auth, params={"linked": True}).json() if x["party_id"] == P1][0]
    assert linked["party_name"] == "Lakshmi Narayana Rao Garu"

    c = _new_client(client, auth, "Padma D", "CQRPD7312M")
    client.put(f"/api/clients/{c['id']}/party", headers=auth, json={"party_id": P2})
    new_id = str(uuid.uuid4())
    r = _hook(client, {"action": "party.merged", "party_id": new_id,
                       "metadata": {"survivor_id": new_id, "merged_id": P2}})
    assert r.json() == {"repointed": 1}
    assert client.get(f"/api/clients/{c['id']}", headers=auth).json()["party_id"] == new_id

    # survivor already linked to another assessee: keep both, unlink the merged one
    r = _hook(client, {"action": "party.merged", "party_id": P1, "metadata": {"survivor_id": P1, "merged_id": new_id}})
    assert r.json()["conflict_client_id"] == c["id"]
    assert client.get(f"/api/clients/{c['id']}", headers=auth).json()["party_id"] is None
    assert _hook(client, {"action": "party.created", "party_id": P1}).json() == {"ignored": "party.created"}


# ---------------- portal feeds ----------------
def _portal_client(client, auth):
    c = [x for x in client.get("/api/clients", headers=auth, params={"linked": True}).json() if x["party_id"] == P1][0]
    return c


def test_portal_guards(client, auth, monkeypatch):
    assert portal_get(client, P1, "itr", key=HUB_KEY).status_code == 403  # events key lacks the portal scope
    assert portal_get(client, P1, "itr", tenant="other-firm").status_code == 403
    assert portal_get(client, P1, "nope").status_code == 404
    r = client.get(f"/api/portal/parties/{P1}/itr", headers={"X-Prac-Service-Key": PORTAL_KEY, "X-Prac-Tenant": "firm-1"})
    assert r.status_code == 422  # X-Prac-On-Behalf-Of missing
    monkeypatch.setattr(settings, "portal_enabled", False)
    assert portal_get(client, P1, "itr").status_code == 404


def test_portal_visibility_and_feeds(client, auth, approve_itr):
    c = _portal_client(client, auth)
    fid = client.post("/api/itr", headers=auth, json={"client_id": c["id"], "ay": "2026-27", "notes": "staff only"}).json()["id"]
    assert portal_get(client, P1, "itr").json()["items"] == []  # linked but not shown to the client yet

    r = client.put(f"/api/clients/{c['id']}/portal", headers=auth, json={"portal_visible": True})
    assert r.status_code == 200 and r.json()["portal_visible"] is True
    items = portal_get(client, P1, "itr").json()["items"]
    assert len(items) == 1 and items[0]["party_id"] == P1 and items[0]["ay"] == "2026-27" and items[0]["status"] == "not_started"
    assert "notes" not in items[0] and "staff only" not in str(items[0])

    for st in ("in_progress", "computed", "ready_for_filing"):
        client.post(f"/api/itr/{fid}/transition", headers=auth, json={"status": st})
    approve_itr(fid)  # gap1 P0-07 maker-checker
    client.post(f"/api/itr/{fid}/transition", headers=auth,
                json={"status": "filed", "filed_date": "2026-07-20", "ack_number": "987654321012345"})
    filed = _events("Lakshmi N Rao: ITR AY 2026-27", "itr.filed")
    assert len(filed) == 1 and filed[0]["party_id"] == P1
    it = portal_get(client, P1, "itr").json()["items"][0]
    assert it["status"] == "filed" and it["ack_no"] == "987654321012345" and it["dates"]["filed"] == "2026-07-20"

    for feed in ("tds_returns", "advance_tax", "calendar"):
        r = portal_get(client, P1, feed)
        assert r.status_code == 200 and isinstance(r.json()["items"], list), feed
        assert all(x["party_id"] == P1 for x in r.json()["items"])
    assert portal_get(client, P1, "advance_tax", fy="2026").status_code == 422

    assert portal_get(client, P2, "itr").json()["items"] == []  # another party sees nothing of P1
    paged = portal_get(client, P1, "itr", limit=1).json()
    assert len(paged["items"]) == 1 and paged["next_cursor"] is None

    client.delete(f"/api/clients/{c['id']}/party", headers=auth)  # unlinking hides it again
    assert portal_get(client, P1, "itr").json()["items"] == []


def test_portal_toggle_needs_party(client, auth):
    c = _new_client(client, auth, "Not Linked", "EQRPN1005E")
    assert client.put(f"/api/clients/{c['id']}/portal", headers=auth, json={"portal_visible": True}).status_code == 422


# ---------------- one-time PAN matching ----------------
def test_link_parties_by_pan(client, auth):
    from app.link_parties import run

    # P2's PAN; this client was left unlinked by the merge-conflict case in test_webhook_updates_and_merges
    a = [x for x in client.get("/api/clients", headers=auth, params={"q": "CQRPD7312M"}).json()][0]
    assert a["party_id"] is None
    _new_client(client, auth, "No Party Yet", "EQRPZ1006F")
    with SessionLocal() as db:
        dry = run(db, apply=False)
    assert any(r[0] == a["id"] and r[3] == P2 for r in dry["would_link"])
    assert any(r[2] == "EQRPZ1006F" for r in dry["no_party"])
    assert client.get(f"/api/clients/{a['id']}", headers=auth).json()["party_id"] is None  # dry run changed nothing
    with SessionLocal() as db:
        done = run(db, apply=True)
    assert any(r[0] == a["id"] for r in done["linked"])
    assert client.get(f"/api/clients/{a['id']}", headers=auth).json()["party_id"] == P2
    with SessionLocal() as db:
        again = run(db, apply=True)
    assert not again["linked"] and not any(r[0] == a["id"] for r in again["would_link"])


def test_hub_calls_without_user_send_key_and_tenant(monkeypatch):
    seen = []

    def spy(request):
        seen.append(request)
        return _hub(request)

    hub_client.set_transport(httpx.MockTransport(spy))
    monkeypatch.setattr(settings, "hub_service_key", "practax-key")
    assert hub_client.lookup_pan("BQRPL7311K")["id"] == P1
    h = seen[-1].headers
    assert h["X-Prac-Service-Key"] == "practax-key" and h["X-Prac-Tenant"] == "firm-1" and "authorization" not in h
    hub_client.get_party(P1, token="user-token")
    assert seen[-1].headers["authorization"] == "Bearer user-token" and "x-prac-service-key" not in seen[-1].headers


def test_itr_filed_event_only_for_clients_shared_with_the_client(client, auth, approve_itr):
    c = _new_client(client, auth, "Hidden Client", "EQRPQ1007G")
    pid = str(uuid.uuid4())
    PARTIES[pid] = {"id": pid, "display_name": "Hidden Client", "entity_type": "individual", "status": "active"}
    assert client.put(f"/api/clients/{c['id']}/party", headers=auth, json={"party_id": pid}).status_code == 200  # linked, not shared
    fid = client.post("/api/itr", headers=auth, json={"client_id": c["id"], "ay": "2026-27"}).json()["id"]
    for st in ("in_progress", "computed", "ready_for_filing"):
        client.post(f"/api/itr/{fid}/transition", headers=auth, json={"status": st})
    approve_itr(fid)  # gap1 P0-07 maker-checker
    client.post(f"/api/itr/{fid}/transition", headers=auth, json={"status": "filed", "filed_date": "2026-07-21", "ack_number": "111222333444555"})
    assert _events("Hidden Client: ITR AY 2026-27", "itr.filed") == []
    st = _events("Hidden Client: ITR AY 2026-27", "itr.status_changed")
    assert st[-1]["metadata"]["to"] == "filed" and st[-1]["party_id"] == pid


def test_advance_tax_due_soon_once_and_only_for_shared_clients(client, auth):
    from datetime import date

    from app.events import queue_due_soon

    shown = _new_client(client, auth, "Reminder Shown", "EQRPR1008H")
    hidden = _new_client(client, auth, "Reminder Hidden", "EQRPS1009J")
    p_shown, p_hidden = str(uuid.uuid4()), str(uuid.uuid4())
    PARTIES[p_shown] = {"id": p_shown, "display_name": "Shown", "entity_type": "individual", "status": "active"}
    PARTIES[p_hidden] = {"id": p_hidden, "display_name": "Hidden", "entity_type": "individual", "status": "active"}
    for c, p in ((shown, p_shown), (hidden, p_hidden)):
        assert client.put(f"/api/clients/{c['id']}/party", headers=auth, json={"party_id": p}).status_code == 200
        r = client.put("/api/advance-tax/plan", headers=auth, json={"client_id": c["id"], "fy": "2026-27", "manual_tax": 200000})
        assert r.status_code == 200, r.text
    client.put(f"/api/clients/{shown['id']}/portal", headers=auth, json={"portal_visible": True})
    with SessionLocal() as db:
        assert queue_due_soon(db, today=date(2026, 9, 13)) == 1  # 15 Sep instalment, 2 days out, nothing paid
        assert queue_due_soon(db, today=date(2026, 9, 13)) == 0
        assert queue_due_soon(db, today=date(2026, 8, 1)) == 0  # nothing due within 3 days
    ev = [e for e in _events("", "advance_tax.due_soon") if e["party_id"] in (p_shown, p_hidden)]
    assert len(ev) == 1 and ev[0]["party_id"] == p_shown and ev[0]["metadata"] == {"fy": "2026-27", "instalment": 2, "due": "2026-09-15"}

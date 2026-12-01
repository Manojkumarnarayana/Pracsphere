"""gap1 P1-03: central document requests, client confirmations, requester notices and engagement links.

Round trip: an app raises a request (service key, scope requests) -> the client uploads through the portal feed -> the file
is stored in PracVault ("From client") -> the requesting app finds a notice and PracHub gets an event.
"""
from __future__ import annotations

import json

import httpx
import pytest

from app import events
from app.database import SessionLocal
from app.models import Document, RequestNotice

from .conftest import PDF, upload

PARTY_A = "11111111-aaaa-4aaa-8aaa-111111111111"
PARTY_B = "22222222-bbbb-4bbb-8bbb-222222222222"
ENG = "5f0c6a52-6a0e-4d43-9a39-3c1f6d3a1b11"
PORTAL = {"X-Prac-Service-Key": "psk-portal-test", "X-Prac-Tenant": "firm-tenant", "X-Prac-On-Behalf-Of": "client-user-1"}
TDS = {"X-Prac-Service-Key": "psk-tds-req", "X-Prac-Tenant": "firm-tenant"}
LIC = {"X-Prac-Service-Key": "psk-lic-req", "X-Prac-Tenant": "firm-tenant"}


class Hub:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.links: list[dict] = []
        self.link_status = 201

    def handle(self, req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/events/ingest":
            self.events += json.loads(req.content)["events"]
            return httpx.Response(200, json={"results": []})
        if req.url.path == "/api/engagement-links":
            assert req.headers["x-prac-service-key"] == "hub-key-for-vault" and req.headers.get("x-prac-tenant")
            self.links.append(json.loads(req.content))
            return httpx.Response(self.link_status, json={"id": "l1"})
        return httpx.Response(404)


@pytest.fixture()
def hub():
    h = Hub()
    events.set_transport(httpx.MockTransport(h.handle))
    yield h
    events.set_transport(None)


@pytest.fixture()
def clients(http, auth):
    a = http.post("/api/clients", headers=auth, json={"name": "UAT-GAP1-P1-03 Client", "party_id": PARTY_A}).json()
    b = http.post("/api/clients", headers=auth, json={"name": "UAT other client", "party_id": PARTY_B}).json()
    return a["id"], b["id"]


def _raise(http, headers=TDS, party=PARTY_A, key="k1", **kw):
    body = {"title": "Documents for TDS Q2", "engagement_id": ENG, "requester_ref": "tds-return-42", "due_date": "2026-12-15",
            "items": [{"title": "Form 16A copies", "kind": "document"}, {"title": "Confirm the draft statement", "kind": "confirmation"}], **kw}
    return http.post(f"/api/service/parties/{party}/document-requests", headers={**headers, "Idempotency-Key": key}, json=body)


def _send():
    with SessionLocal() as db:
        events.send_pending(db)


def test_round_trip_request_upload_vault_notice(http, auth, clients, hub):
    r = _raise(http)
    assert r.status_code == 201, r.text
    req = r.json()
    assert req["requester_app"] == "practds" and req["engagement_id"] == ENG and (req["done"], req["total"]) == (0, 2)
    assert req["engagement_link"] == "linked" and hub.links[0]["record_type"] == "document_request" and hub.links[0]["app_key"] == "pracvault"
    assert _raise(http).json()["id"] == req["id"]  # same Idempotency-Key: same request, not a second one
    doc_item, conf_item = req["items"]

    # the client sees both items through the portal feed, with their kinds
    feed = http.get(f"/api/portal/parties/{PARTY_A}/requests", headers=PORTAL).json()["items"]
    mine = next(x for x in feed if x["id"] == str(req["id"]))
    assert mine["requester_app"] == "practds" and [i["kind"] for i in mine["items"]] == ["document", "confirmation"]
    assert mine["status"] == "open" and mine["dates"]["due"] == "2026-12-15"

    # upload to the document item -> stored in PracVault, "From client", visible to the client
    up = http.post(f"/api/portal/parties/{PARTY_A}/requests/{doc_item['id']}/upload", headers={**PORTAL, "Idempotency-Key": "u1"},
                   files=[("files", ("form16a.pdf", PDF + b"16a", "application/pdf"))])
    assert up.status_code == 201, up.text
    doc_id = int(up.json()["documents"][0])
    with SessionLocal() as db:
        d = db.get(Document, doc_id)
        assert d.client_visible and d.doc_type == "From client" and d.client.party_id == PARTY_A
    # a file cannot answer a confirmation item, and a confirmation cannot answer a file item
    bad = http.post(f"/api/portal/parties/{PARTY_A}/requests/{conf_item['id']}/upload", headers={**PORTAL, "Idempotency-Key": "u2"},
                    files=[("files", ("x.pdf", PDF + b"x", "application/pdf"))])
    assert bad.status_code == 409 and bad.json()["detail"]["code"] == "confirm_item"
    bad = http.post(f"/api/portal/parties/{PARTY_A}/requests/{doc_item['id']}/confirm", headers={**PORTAL, "Idempotency-Key": "c0"}, json={})
    assert bad.status_code == 409

    # the client confirms the other item: recorded with time and client user
    c = http.post(f"/api/portal/parties/{PARTY_A}/requests/{conf_item['id']}/confirm", headers={**PORTAL, "Idempotency-Key": "c1"},
                  json={"note": "Figures agreed"})
    assert c.status_code == 201 and c.json()["status"] == "confirmed" and c.json()["confirmed_at"].endswith("Z")
    again = http.post(f"/api/portal/parties/{PARTY_A}/requests/{conf_item['id']}/confirm", headers={**PORTAL, "Idempotency-Key": "c1"}, json={})
    assert again.json() == c.json()  # replay returns the first answer

    # the requesting app is notified: two notices in its inbox, readable and acknowledgeable only by it
    n = http.get("/api/service/document-requests/notices", headers=TDS).json()["items"]
    assert [x["kind"] for x in n] == ["item_received", "item_confirmed"]
    assert n[0]["documents"] == [str(doc_id)] and n[1]["client_user"] == "client-user-1" and (n[1]["done"], n[1]["total"]) == (2, 2)
    assert n[0]["engagement_id"] == ENG and n[0]["requester_ref"] == "tds-return-42"
    assert http.get("/api/service/document-requests/notices", headers=LIC).json()["items"] == []
    assert http.post(f"/api/service/document-requests/notices/{n[0]['id']}/ack", headers=LIC).status_code == 404
    assert http.post(f"/api/service/document-requests/notices/{n[0]['id']}/ack", headers=TDS).json()["acked_at"]
    assert len(http.get("/api/service/document-requests/notices", headers=TDS).json()["items"]) == 1

    # progress for the requester and for staff
    got = http.get(f"/api/service/document-requests/{req['id']}", headers=TDS).json()
    assert got["status"] == "completed" and (got["done"], got["total"]) == (2, 2)
    assert got["items"][1]["confirmed_by"] == "client-user-1" and got["items"][1]["confirm_note"] == "Figures agreed"
    staff = http.get("/api/requests?requester_app=practds", headers=auth).json()
    assert len(staff) == 1 and staff[0]["done_count"] == 2 and staff[0]["status"] == "completed"
    assert staff[0]["items"][1]["confirmed_at"] and staff[0]["items"][1]["kind"] == "confirmation"

    # events for PracHub (contract 2) carry the requesting app and the engagement
    _send()
    acts = {e["action"]: e for e in hub.events}
    assert {"request.created", "request.item_received", "request.item_confirmed"} <= set(acts)
    assert acts["request.item_confirmed"]["metadata"]["requester_app"] == "practds"
    assert acts["request.item_confirmed"]["metadata"]["engagement_id"] == ENG


def test_service_api_is_scoped_and_fail_closed(http, auth, clients, hub):
    req = _raise(http).json()
    url = "/api/service/document-requests"
    assert http.get(url).status_code == 401
    assert http.get(url, headers={**TDS, "X-Prac-Service-Key": "psk-portal-test"}).status_code == 403  # portal key lacks scope
    assert http.get(url, headers={"X-Prac-Service-Key": "psk-tds-req"}).status_code == 400  # tenant required
    assert http.get(url, headers={**TDS, "X-Prac-Tenant": "another-firm"}).status_code == 403
    # another app neither lists nor reads it
    assert http.get(url, headers=LIC).json()["items"] == []
    assert http.get(f"{url}/{req['id']}", headers=LIC).status_code == 404
    assert [x["id"] for x in http.get(f"{url}?status=open&engagement_id={ENG}", headers=TDS).json()["items"]] == [req["id"]]
    # no Idempotency-Key, unknown party, bad engagement id, bad kind
    r = http.post(f"/api/service/parties/{PARTY_A}/document-requests", headers=TDS, json={"title": "x", "items": [{"title": "y"}]})
    assert r.status_code == 400
    assert _raise(http, party="33333333-cccc-4ccc-8ccc-333333333333", key="k2").json()["detail"]["code"] == "no_client"
    assert _raise(http, key="k3", engagement_id="ENG-2026-0001").json()["detail"]["code"] == "invalid_engagement_id"
    assert _raise(http, key="k4", items=[{"title": "a", "kind": "signature"}]).status_code == 422
    assert _raise(http, key="k5", items=[]).status_code == 422


def test_client_b_never_sees_client_a_request(http, auth, clients, hub):
    req = _raise(http).json()
    item = req["items"][0]
    feed_b = http.get(f"/api/portal/parties/{PARTY_B}/requests", headers=PORTAL).json()["items"]
    assert feed_b == []
    assert http.get(f"/api/portal/parties/{PARTY_B}/requests/{req['id']}", headers=PORTAL).status_code == 404
    up = http.post(f"/api/portal/parties/{PARTY_B}/requests/{item['id']}/upload", headers={**PORTAL, "Idempotency-Key": "b1"},
                   files=[("files", ("x.pdf", PDF + b"b", "application/pdf"))])
    assert up.status_code == 404
    c = http.post(f"/api/portal/parties/{PARTY_B}/requests/{req['items'][1]['id']}/confirm", headers={**PORTAL, "Idempotency-Key": "b2"}, json={})
    assert c.status_code == 404
    with SessionLocal() as db:
        assert db.query(RequestNotice).count() == 0


def test_staff_request_with_reference_document_and_reopen(http, auth, clients, hub):
    a, _ = clients
    draft = upload(http, auth, a, name="draft.pdf", content=PDF + b"draft", title="Draft statement", client_visible="true").json()
    hidden = upload(http, auth, a, name="work.pdf", content=PDF + b"work", title="Working", client_visible="false").json()
    body = {"client_id": a, "title": "Please confirm", "engagement_id": ENG,
            "items": [{"title": "Approve the draft", "kind": "confirmation", "reference_document_id": hidden["id"]}]}
    r = http.post("/api/requests", headers=auth, json=body)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "reference_not_shared"
    body["items"][0]["reference_document_id"] = draft["id"]
    r = http.post("/api/requests", headers=auth, json=body)
    assert r.status_code == 201, r.text
    req = r.json()
    assert req["requester_app"] == "pracvault" and req["items"][0]["reference_document_title"] == "Draft statement"
    feed = http.get(f"/api/portal/parties/{PARTY_A}/requests", headers=PORTAL).json()["items"][0]
    assert feed["items"][0]["links"]["reference"] == f"documents/{draft['id']}/download"
    item = req["items"][0]["id"]
    ok = http.post(f"/api/portal/parties/{PARTY_A}/requests/{item}/confirm", headers={**PORTAL, "Idempotency-Key": "s1"}, json={})
    assert ok.status_code == 201
    with SessionLocal() as db:
        assert db.query(RequestNotice).count() == 0  # PracVault's own requests need no notice: staff see them here
    # staff reopen: the old confirmation is cleared (checklist: any item can be reopened)
    p = http.patch(f"/api/request-items/{item}", headers=auth, json={"status": "requested"}).json()
    assert p["status"] == "requested" and p["confirmed_at"] is None and p["confirmed_by"] == ""


def test_engagement_link_retried_until_hub_answers(http, auth, clients, hub):
    hub.link_status = 503
    req = _raise(http).json()
    assert req["engagement_link"] == "pending"
    from app.services.doc_requests import register_pending_links
    hub.link_status = 200
    with SessionLocal() as db:
        assert register_pending_links(db) == 1
    assert http.get(f"/api/service/document-requests/{req['id']}", headers=TDS).json()["engagement_link"] == "linked"

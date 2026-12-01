"""PracClientPortal feed (D-21): contract shapes (PracClientPortal spec 06 s3-4), party scope, service key and tenant,
idempotent uploads, events to PracHub."""
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import select

from app import events
from app.database import SessionLocal
from app.models import OutboxEvent

from .conftest import PDF, upload

PARTY_A = "11111111-aaaa-4aaa-8aaa-111111111111"
PARTY_B = "22222222-bbbb-4bbb-8bbb-222222222222"
H = {"X-Prac-Service-Key": "psk-portal-test", "X-Prac-Tenant": "firm-tenant", "X-Prac-On-Behalf-Of": "client-user-1"}


class Hub:
    def __init__(self) -> None:
        self.batches: list[list[dict]] = []
        self.down = False

    def handle(self, req: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("hub down")
        assert req.headers["x-prac-service-key"] == "hub-key-for-vault"
        if req.url.path == "/api/events/ingest":
            self.batches.append(__import__("json").loads(req.content)["events"])
            return httpx.Response(200, json={"results": []})
        if req.url.path == "/api/parties/search":
            return httpx.Response(200, json={"items": [{"id": PARTY_A, "display_name": "Willfine Innovations", "entity_type": "company",
                                                        "primary_identifier": {"type": "PAN", "value": "AAACW1234A"}}]})
        return httpx.Response(404)

    @property
    def sent(self) -> list[dict]:
        return [e for b in self.batches for e in b]


@pytest.fixture()
def hub():
    h = Hub()
    events.set_transport(httpx.MockTransport(h.handle))
    yield h
    events.set_transport(None)


def _send():
    with SessionLocal() as db:
        return events.send_pending(db)


@pytest.fixture()
def linked(http, auth):
    """Two linked clients with folders; returns (client_a_id, client_b_id, folders of A by name)."""
    a = http.post("/api/clients", headers=auth, json={"name": "Willfine Innovations", "party_id": PARTY_A}).json()
    b = http.post("/api/clients", headers=auth, json={"name": "Other Pvt Ltd", "party_id": PARTY_B}).json()
    fa = {f["name"]: f for f in http.get(f"/api/clients/{a['id']}/folders", headers=auth).json()}
    return a["id"], b["id"], fa


def _doc(http, auth, cid, title, folder_id=None, visible=True, content=None, **kw):
    r = upload(http, auth, cid, name=f"{title}.pdf", content=content or (PDF + title.encode()), title=title,
               folder_id=folder_id or "", client_visible=str(visible).lower(), **kw)
    assert r.status_code == 201, r.text
    return r.json()


def test_feed_is_off_without_key_tenant_or_flag(http, linked):
    url = f"/api/portal/parties/{PARTY_A}/documents"
    assert http.get(url).status_code == 401
    assert http.get(url, headers={**H, "X-Prac-Service-Key": "nope"}).json()["detail"]["code"] == "invalid_service_key"
    assert http.get(url, headers={**H, "X-Prac-Service-Key": "psk-other"}).json()["detail"]["code"] == "scope_denied"
    assert http.get(url, headers={**H, "X-Prac-Tenant": "another-firm"}).json()["detail"]["code"] == "wrong_tenant"
    assert http.get(url, headers={k: v for k, v in H.items() if k != "X-Prac-Tenant"}).status_code == 400
    assert http.get(url, headers=H).status_code == 200


def test_documents_contract_scope_and_filters(http, auth, linked):
    a, b, fa = linked
    tax = fa["Income Tax"]["id"]
    itr = fa["ITR"]["id"]
    _doc(http, auth, a, "ITR-6 acknowledgement", itr, financial_year="2025-26", doc_type="Income Tax Return")
    _doc(http, auth, a, "Tax computation", tax)
    _doc(http, auth, a, "Board minutes", fa["ROC"]["id"])
    _doc(http, auth, a, "Internal working", tax, visible=False)  # not client-visible
    _doc(http, auth, b, "Other client's PAN", None)  # another party
    r = http.get(f"/api/portal/parties/{PARTY_A}/documents", headers=H).json()
    assert set(r) >= {"items", "next_cursor", "generated_at"}
    titles = {i["title"] for i in r["items"]}
    assert titles == {"ITR-6 acknowledgement", "Tax computation", "Board minutes"}
    it = next(i for i in r["items"] if i["title"] == "ITR-6 acknowledgement")
    assert it["party_id"] == PARTY_A and it["folder"] == "Income Tax/ITR" and it["fy"] == "2025-26" and it["previewable"]
    assert it["dates"]["uploaded"].endswith("Z") and it["links"]["download"] == f"documents/{it['id']}/download"
    # ?folder= returns that folder and its sub-folders
    sub = {i["title"] for i in http.get(f"/api/portal/parties/{PARTY_A}/documents?folder=Income Tax", headers=H).json()["items"]}
    assert sub == {"ITR-6 acknowledgement", "Tax computation"}
    assert [i["title"] for i in http.get(f"/api/portal/parties/{PARTY_A}/documents?fy=2025-26", headers=H).json()["items"]] == \
        ["ITR-6 acknowledgement"]
    # folders: one per folder holding visible documents, with counts
    f = http.get(f"/api/portal/parties/{PARTY_A}/documents/folders", headers=H).json()["items"]
    assert {(x["path"], x["count"]) for x in f} == {("Income Tax", 1), ("Income Tax/ITR", 1), ("ROC", 1)}
    assert all(x["party_id"] == PARTY_A and x["id"] == x["path"] for x in f)
    # paging
    p1 = http.get(f"/api/portal/parties/{PARTY_A}/documents?limit=2", headers=H).json()
    p2 = http.get(f"/api/portal/parties/{PARTY_A}/documents?limit=2&cursor={p1['next_cursor']}", headers=H).json()
    assert len(p1["items"]) == 2 and len(p2["items"]) == 1 and p2["next_cursor"] is None
    # an unknown party is empty, not an error
    assert http.get("/api/portal/parties/33333333-cccc-4ccc-8ccc-333333333333/documents", headers=H).json()["items"] == []


def test_item_download_preview_never_cross_party(http, auth, linked):
    a, b, _ = linked
    mine = _doc(http, auth, a, "Engagement letter")
    hidden = _doc(http, auth, a, "Hidden", visible=False)
    theirs = _doc(http, auth, b, "Theirs")
    base = f"/api/portal/parties/{PARTY_A}/documents"
    assert http.get(f"{base}/{mine['id']}", headers=H).json()["title"] == "Engagement letter"
    d = http.get(f"{base}/{mine['id']}/download", headers=H)
    assert d.status_code == 200 and d.content.startswith(b"%PDF") and "attachment" in d.headers["content-disposition"]
    assert "inline" in http.get(f"{base}/{mine['id']}/preview", headers=H).headers["content-disposition"]
    for doc_id in (hidden["id"], theirs["id"], "x"):
        for suffix in ("", "/download", "/preview"):
            assert http.get(f"{base}/{doc_id}{suffix}", headers=H).status_code == 404, (doc_id, suffix)
    audit = http.get("/api/audit?action=portal.download", headers=auth).json()
    rows = audit["items"] if isinstance(audit, dict) else audit
    assert any("client-user-1" in r["detail"] for r in rows)


def test_requests_and_idempotent_upload(http, auth, linked, hub):
    a, b, _ = linked
    due = (date.today() + timedelta(days=5)).isoformat()
    r = http.post("/api/requests", headers=auth, json={"client_id": a, "title": "Year-end documents", "note": "Please upload",
                                                       "items": [{"title": "Bank statements", "due_date": due}, {"title": "Fixed asset register"}]})
    assert r.status_code == 201
    http.post("/api/requests", headers=auth, json={"client_id": b, "title": "Not yours", "items": [{"title": "x"}]})
    feed = http.get(f"/api/portal/parties/{PARTY_A}/requests", headers=H).json()["items"]
    assert len(feed) == 1 and feed[0]["party_id"] == PARTY_A and feed[0]["status"] == "open" and feed[0]["dates"]["due"] == due
    item = feed[0]["items"][0]
    assert item == {"id": item["id"], "title": "Bank statements", "status": "requested", "due": due, "note": "", "overdue": False,
                    "kind": "document", "confirmed_at": None, "links": {}}  # kind/confirmed_at/links: gap1 P1-03

    url = f"/api/portal/parties/{PARTY_A}/requests/{item['id']}/upload"
    files = [("files", ("HDFC Apr-Mar.pdf", PDF + b"statement", "application/pdf")), ("files", ("ICICI.pdf", PDF + b"icici", "application/pdf"))]
    assert http.post(url, headers=H, files=files, data={"note": "both banks"}).json()["detail"]["code"] == "idempotency_key_required"
    first = http.post(url, headers={**H, "Idempotency-Key": "k-1"}, files=files, data={"note": "both banks"})
    assert first.status_code == 201 and first.json()["item_status"] == "received" and len(first.json()["documents"]) == 2
    again = http.post(url, headers={**H, "Idempotency-Key": "k-1"}, files=files)
    assert again.json() == first.json()  # a retry stores nothing new
    docs = http.get(f"/api/portal/parties/{PARTY_A}/documents?folder=From client", headers=H).json()["items"]
    assert sorted(d["title"] for d in docs) == ["HDFC Apr-Mar.pdf", "ICICI.pdf"]
    assert http.get(f"/api/portal/parties/{PARTY_A}/requests", headers=H).json()["items"][0]["items"][0]["status"] == "received"
    # the same key for another upload, another party's item, a program disguised as a PDF
    assert http.post(f"/api/portal/parties/{PARTY_A}/uploads", headers={**H, "Idempotency-Key": "k-1"}, files=files).status_code == 409
    other_item = http.get(f"/api/portal/parties/{PARTY_B}/requests", headers=H).json()["items"][0]["items"][0]["id"]
    assert http.post(f"/api/portal/parties/{PARTY_A}/requests/{other_item}/upload", headers={**H, "Idempotency-Key": "k-2"},
                     files=files).status_code == 404
    bad = http.post(f"/api/portal/parties/{PARTY_A}/uploads", headers={**H, "Idempotency-Key": "k-3"},
                    files=[("files", ("register.pdf", b"MZ\x90\x00not a pdf", "application/pdf"))])
    assert bad.status_code == 415 and bad.json()["detail"]["code"] == "file_type_blocked"
    ok = http.post(f"/api/portal/parties/{PARTY_A}/uploads", headers={**H, "Idempotency-Key": "k-4"},
                   files=[("files", ("GST notice.pdf", PDF + b"notice", "application/pdf"))], data={"note": "received today"})
    assert ok.status_code == 201
    # request.created went to PracHub with the party
    assert _send()["sent"] >= 1
    created = [e for e in hub.sent if e["action"] == "request.created"]
    assert sorted(e["party_id"] for e in created) == sorted([PARTY_A, PARTY_B])
    created = [e for e in created if e["party_id"] == PARTY_A]
    assert len(created) == 1 and created[0]["app_key"] == "pracvault"
    assert created[0]["tenant_id"] == "firm-tenant" and created[0]["entity"]["label"] == "Year-end documents"


def test_sharing_a_document_tells_the_client_once(http, auth, linked, hub):
    a, _, _ = linked
    d = _doc(http, auth, a, "Audit report", visible=False)
    assert not http.get(f"/api/portal/parties/{PARTY_A}/documents", headers=H).json()["items"]
    r = http.patch(f"/api/documents/{d['id']}", headers=auth, json={"client_visible": True})
    assert r.json()["client_visible"] is True and r.json()["shared_at"]
    http.patch(f"/api/documents/{d['id']}", headers=auth, json={"client_visible": False})
    http.patch(f"/api/documents/{d['id']}", headers=auth, json={"client_visible": True})
    _send()
    shared = [e for e in hub.sent if e["action"] == "document.shared"]
    assert len(shared) == 1 and shared[0]["entity"] == {"type": "document", "id": str(d["id"]), "label": "Audit report"}
    assert [i["title"] for i in http.get(f"/api/portal/parties/{PARTY_A}/documents", headers=H).json()["items"]] == ["Audit report"]


def test_due_soon_reminders_and_outbox_retry(http, auth, linked, hub):
    a, _, _ = linked
    soon = (date.today() + timedelta(days=2)).isoformat()
    later = (date.today() + timedelta(days=20)).isoformat()
    http.post("/api/requests", headers=auth, json={"client_id": a, "title": "KYC", "items": [{"title": "Aadhaar (masked)", "due_date": soon},
                                                                                           {"title": "Photo", "due_date": later}]})
    with SessionLocal() as db:
        assert events.queue_due_soon(db) == 1
        assert events.queue_due_soon(db) == 0  # once per item and due date
    hub.down = True
    assert _send()["failed"] == 2
    with SessionLocal() as db:
        rows = db.scalars(select(OutboxEvent)).all()
        assert all(r.attempts == 1 and r.sent_at is None and "hub down" in r.last_error for r in rows)
        for r in rows:
            r.next_attempt_at = r.created_at
        db.commit()
    hub.down = False
    assert _send()["sent"] == 2
    due = next(e for e in hub.sent if e["action"] == "request.item_due")
    assert due["metadata"]["due"] == soon and due["entity"]["label"] == "Aadhaar (masked)"


def test_unlinked_clients_send_nothing_and_party_is_unique(http, auth, hub):
    c = http.post("/api/clients", headers=auth, json={"name": "Standalone client"}).json()
    assert c["party_id"] is None
    _doc(http, auth, c["id"], "Shared but no party")
    http.post("/api/requests", headers=auth, json={"client_id": c["id"], "title": "Docs", "items": [{"title": "x"}]})
    with SessionLocal() as db:
        assert db.scalars(select(OutboxEvent)).all() == []
    http.post("/api/clients", headers=auth, json={"name": "A", "party_id": PARTY_A})
    r = http.patch(f"/api/clients/{c['id']}", headers=auth, json={"party_id": PARTY_A})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "party_linked"
    assert http.patch(f"/api/clients/{c['id']}", headers=auth, json={"party_id": PARTY_B}).json()["party_id"] == PARTY_B
    assert http.patch(f"/api/clients/{c['id']}", headers=auth, json={"party_id": ""}).json()["party_id"] is None
    assert http.post("/api/clients", headers=auth, json={"name": "Bad", "party_id": "../etc"}).status_code == 422
    found = http.get("/api/hub/parties?q=willfine", headers=auth).json()
    assert found["configured"] and found["items"][0]["id"] == PARTY_A


def test_manifest_lists_portal_feeds(http):
    m = http.get("/api/manifest").json()
    assert m["manifest_version"] == 1 and m["app_key"] == "pracvault" and "documents.folders" in m["portal_feeds"]


def test_additive_migration_on_an_old_database(tmp_path):
    from sqlalchemy import create_engine, inspect, text

    from app.migrations import ensure_portal_columns

    eng = create_engine(f"sqlite:///{tmp_path}/old.db")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE clients (id INTEGER PRIMARY KEY, name VARCHAR(200), pan VARCHAR(10), created_at DATETIME)"))
        c.execute(text("CREATE TABLE documents (id INTEGER PRIMARY KEY, client_id INTEGER, title VARCHAR(255))"))
        c.execute(text("INSERT INTO documents (id, client_id, title) VALUES (1, 1, 'old')"))
    ensure_portal_columns(eng)
    ensure_portal_columns(eng)  # idempotent
    cols = {t: {x["name"] for x in inspect(eng).get_columns(t)} for t in ("clients", "documents")}
    assert "party_id" in cols["clients"] and {"client_visible", "shared_at"} <= cols["documents"]
    with eng.begin() as c:
        assert c.execute(text("SELECT client_visible FROM documents WHERE id = 1")).scalar() in (0, False)  # old files stay private
    eng.dispose()

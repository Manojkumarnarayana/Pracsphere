"""PracSphere platform contracts (PLATFORM-CONTRACTS.md 1, 2, 3, 5): manifest, PracHub party link, party webhooks,
platform audit + PracHub outbox with the client-facing gate, due-soon reminders, PracClientPortal feeds.

Real app on in-memory SQLite (like test_integration_platform.py). PracHub is an in-process fake; nothing leaves
the process. The PracAuth firm "pa-firm-1" maps to the PracROC tenant "firm" (PRACAUTH_DEFAULT_ORG).
"""

import uuid
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.models.base import Base
from app.models.compliance_item import ComplianceItem
from app.models.entity import Entity
from app.models.filing_record import FilingRecord
from app.models.platform_event import PlatformAuditEvent, PlatformOutboxEvent
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User
from app.platform import hub_client
from app.platform.service_keys import hash_key

API = "/api/v1"
FIRM = "pa-firm-1"
HUB_KEY, PORTAL_KEY = "psk_test_hub_to_roc", "psk_test_portal_to_roc"
CIN_A, PAN_A = "U72900TG2020PTC123456", "AABCW1234A"
LLPIN_B, PAN_B = "AAB-1234", "AAEFS4567P"
P1, P2, P3 = (str(uuid.uuid4()) for _ in range(3))
PARTIES = {
    P1: {"id": P1, "display_name": "Willfine Innovations", "entity_type": "company_private", "status": "active",
         "primary_identifier": {"type": "CIN", "value": CIN_A}, "cin": CIN_A, "pan": PAN_A},
    P2: {"id": P2, "display_name": "Fitvera LLP", "entity_type": "llp", "status": "active",
         "primary_identifier": {"type": "LLPIN", "value": LLPIN_B}, "llpin": LLPIN_B, "pan": PAN_B},
    P3: {"id": P3, "display_name": "Old duplicate", "entity_type": "company_private", "status": "merged", "merged_into_id": P1},
}
SEEN = []


def _hub(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    path = request.url.path
    if path == "/api/parties/lookup":
        t, v = request.url.params.get("id_type"), request.url.params.get("value")
        for p in PARTIES.values():
            if v and v == p.get(t.lower()):
                return httpx.Response(200, json=p)
        return httpx.Response(404, json={"code": "not_found"})
    if path == "/api/parties/search":  # name or any identifier, like PracHub; {"items": [...]}
        q, et = request.url.params.get("q", "").lower(), request.url.params.get("entity_type")
        found = [p for p in PARTIES.values() if (not et or p["entity_type"] == et)
                 and any(q in str(p.get(k, "")).lower() for k in ("display_name", "cin", "llpin", "pan"))]
        return httpx.Response(200, json={"items": found[: int(request.url.params.get("limit", "20"))]})
    if path.startswith("/api/parties/"):
        p = PARTIES.get(path.rsplit("/", 1)[1])
        return httpx.Response(200, json=p) if p else httpx.Response(404, json={"code": "not_found"})
    return httpx.Response(500)


@pytest.fixture
def world(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    ids = {}
    with sessions() as db:
        firm, other = Tenant(name="Firm", slug="firm"), Tenant(name="Other", slug="other")
        db.add_all([firm, other])
        db.flush()
        for name, home, role in (("anita", firm, "admin"), ("ravi", firm, "member"), ("outsider", other, "admin")):
            user = User(email=f"{name}@firm.example", full_name=name.title(), password_hash="x")
            db.add(user)
            db.flush()
            db.add(TenantMembership(tenant_id=home.id, user_id=user.id, role=role, is_active=True))
            ids[name] = user.id
        for key, home, kw in (
            ("company", firm, {"legal_name": "Willfine Innovations Private Limited", "entity_type": "COMPANY", "cin": CIN_A, "pan": PAN_A}),
            ("llp", firm, {"legal_name": "Fitvera LLP", "entity_type": "LLP", "llpin": LLPIN_B}),
            ("nobody", firm, {"legal_name": "Nobody Private Limited", "entity_type": "COMPANY", "cin": "U00000TG2020PTC000001"}),
            ("foreign", other, {"legal_name": "Other Firm Client Ltd", "entity_type": "COMPANY", "cin": CIN_A}),
        ):
            e = Entity(tenant_id=home.id, entity_code=key.upper(), **kw)
            db.add(e)
            db.flush()
            ids[key] = e.id
        ids.update(tenant=firm.id, other_tenant=other.id)
        db.commit()

    def override_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    for k, v in {"hub_url": "http://hub.test", "hub_service_key": "hub-key-for-roc", "pracauth_tenant_id": FIRM,
                 "pracauth_tenant": "", "pracauth_default_org": "firm", "portal_enabled": True,
                 "service_keys": f"prachub:{hash_key(HUB_KEY)}:events;pracclientportal:{hash_key(PORTAL_KEY)}:portal"}.items():
        monkeypatch.setattr(settings, k, v)
    SEEN.clear()
    hub_client.set_transport(httpx.MockTransport(_hub))
    http = TestClient(app, raise_server_exceptions=True)

    def call(method, path, who="anita", **kw):
        tenant = ids["other_tenant"] if who == "outsider" else ids["tenant"]
        h = {"Authorization": f"Bearer {create_access_token(ids[who])}", "X-Tenant-ID": str(tenant)}
        return http.request(method, API + path, headers=h, **kw)

    class W:
        pass

    w = W()
    w.ids, w.sessions, w.call, w.http = ids, sessions, call, http
    try:
        yield w
    finally:
        hub_client.set_transport(None)
        app.dependency_overrides.pop(get_db, None)


def events(world, action=None):
    with world.sessions() as db:
        rows = db.scalars(select(PlatformOutboxEvent).order_by(PlatformOutboxEvent.created_at)).all()
        return [r.payload for r in rows if action is None or r.payload["action"] == action]


def entity(world, key):
    with world.sessions() as db:
        return db.get(Entity, world.ids[key])


def link(world, key, party, who="anita"):
    return world.call("PUT", f"/entities/{world.ids[key]}/party", who=who, json={"party_id": party})


def share(world, key, on=True):
    return world.call("PUT", f"/entities/{world.ids[key]}/portal", json={"portal_visible": on})


def portal(world, party, feed, key=PORTAL_KEY, tenant=FIRM, behalf="client-user-1", **params):
    h = {"X-Prac-Service-Key": key, "X-Prac-Tenant": tenant}
    if behalf:
        h["X-Prac-On-Behalf-Of"] = behalf
    return world.http.get(f"/api/portal/parties/{party}/{feed}", params=params, headers=h)


def hook(world, body, key=HUB_KEY):
    return world.http.post("/api/events/party", json=body, headers={"X-Prac-Service-Key": key} if key else {})


def new_filing(world, key="company", form="AOC-4"):
    r = world.call("POST", "/filings", json={"entity_id": str(world.ids[key]), "filing_category": "ANNUAL", "form_code": form})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def new_item(world, key="company", due=None, **extra):
    r = world.call("POST", "/compliance/items", json={
        "entity_id": str(world.ids[key]), "title": "AOC-4 for FY 2025-26", "form_code": "AOC-4",
        "compliance_type": "ANNUAL_FILING", "due_date": (due or date.today() + timedelta(days=5)).isoformat(), **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


# --- contract 3 -----------------------------------------------------------------------------------------------


def test_manifest_and_health(world, monkeypatch):
    m = world.http.get("/api/manifest").json()
    assert m["manifest_version"] == 1 and m["app_key"] == "pracroc" and m["name"] == "PracROC"
    assert m["health_url"].endswith("/api/health") and m["levels"] == ["admin", "manager", "member", "viewer"]
    assert m["portal_feeds"] == ["filings", "calendar"] and any(n["path"] == "/#filings" for n in m["nav"])
    assert world.http.get("/api/health").json()["status"] == "ok"
    monkeypatch.setattr(settings, "portal_enabled", False)
    assert world.http.get("/api/manifest").json()["portal_feeds"] == []


# --- contract 1: link -----------------------------------------------------------------------------------------


def test_suggestion_and_link_by_cin_llpin(world):
    s = world.call("GET", f"/entities/{world.ids['company']}/party-suggestion").json()
    assert s["matched_on"] == "CIN" and s["party"]["party_id"] == P1
    assert world.call("GET", f"/entities/{world.ids['llp']}/party-suggestion").json()["matched_on"] == "LLPIN"
    assert world.call("GET", f"/entities/{world.ids['nobody']}/party-suggestion").json()["party"] is None
    assert all(r.headers["X-Prac-Tenant"] == FIRM and r.headers["X-Prac-Service-Key"] == "hub-key-for-roc" for r in SEEN)

    assert link(world, "company", P1, who="ravi").status_code == 403  # member: no entity administration
    r = link(world, "company", P1)
    assert r.status_code == 200 and r.json()["party_name"] == "Willfine Innovations" and r.json()["party_identifier"] == CIN_A
    assert link(world, "llp", P1).json()["detail"]["code"] == "party_already_linked"  # unique per tenant
    assert link(world, "llp", P3).json()["detail"]["code"] == "party_merged"
    assert link(world, "llp", str(uuid.uuid4())).status_code == 422
    ev = events(world, "entity.party_linked")
    assert len(ev) == 1 and ev[0]["party_id"] == P1 and ev[0]["tenant_id"] == FIRM and ev[0]["app_key"] == "pracroc"
    assert ev[0]["actor"] == {"user_id": str(world.ids["anita"]), "name": "Anita", "kind": "staff"}
    assert ev[0]["occurred_at"].endswith("Z") and ev[0]["entity"] == {
        "type": "entity", "id": str(world.ids["company"]), "label": f"Willfine Innovations Private Limited ({CIN_A})"}
    with world.sessions() as db:
        assert db.get(PlatformAuditEvent, uuid.UUID(ev[0]["event_id"])) is not None

    assert share(world, "llp").status_code == 422  # sharing needs a party
    assert share(world, "company").json()["portal_visible"] is True
    r = world.call("DELETE", f"/entities/{world.ids['company']}/party").json()
    assert r["party_id"] is None and r["portal_visible"] is False  # unlinking also hides it
    assert [e["action"] for e in events(world)][-2:] == ["entity.portal_visibility_changed", "entity.party_unlinked"]


def test_party_search_for_staff(world):
    r = world.call("GET", "/parties/search", who="ravi", params={"q": "willfine"})  # members may search (read)
    assert r.status_code == 200
    assert r.json()["items"] == [{"party_id": P1, "display_name": "Willfine Innovations", "entity_type": "company_private",
                                  "primary_identifier": CIN_A, "status": "active", "merged_into_id": None}]
    sent = SEEN[-1]
    assert sent.url.path == "/api/parties/search" and sent.headers["X-Prac-Tenant"] == FIRM
    assert sent.headers["X-Prac-Service-Key"] == "hub-key-for-roc"
    assert world.call("GET", "/parties/search", params={"q": LLPIN_B}).json()["items"][0]["party_id"] == P2
    merged = world.call("GET", "/parties/search", params={"q": "duplicate"}).json()["items"]
    assert merged[0]["status"] == "merged" and merged[0]["merged_into_id"] == P1  # screen offers the survivor
    r = world.call("GET", "/parties/search", params={"q": "i", "entity_type": "llp", "limit": 25})
    assert r.status_code == 422  # too short
    world.call("GET", "/parties/search", params={"q": "in", "entity_type": "llp", "limit": 25})
    assert SEEN[-1].url.params["entity_type"] == "llp" and SEEN[-1].url.params["limit"] == "25"
    assert world.call("GET", "/parties/search", params={"q": "willfine", "limit": 26}).status_code == 422
    assert world.call("GET", "/parties/search", params={"q": "willfine"}, who="outsider").json()["detail"]["code"] == "tenant_not_mapped"
    hub_client.set_transport(httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused"))))
    r = world.call("GET", "/parties/search", params={"q": "willfine"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "hub_unavailable"


def test_party_search_hub_not_configured(world, monkeypatch):
    monkeypatch.setattr(settings, "hub_url", "")
    r = world.call("GET", "/parties/search", params={"q": "willfine"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "hub_unavailable"


def test_can_edit_and_list_indicators(world):
    assert world.call("GET", f"/entities/{world.ids['company']}/party").json()["can_edit"] is True
    assert world.call("GET", f"/entities/{world.ids['company']}/party", who="ravi").json()["can_edit"] is False
    link(world, "company", P1)
    share(world, "company")
    rows = {r["id"]: r for r in world.call("GET", "/entities", who="ravi").json()}
    assert rows[str(world.ids["company"])]["party_id"] == P1 and rows[str(world.ids["company"])]["portal_visible"] is True
    assert rows[str(world.ids["llp"])]["party_id"] is None and rows[str(world.ids["llp"])]["portal_visible"] is False


def test_link_unlink_share_name_the_staff_member(world, monkeypatch):
    from app.platform import audit as platform_audit

    # Even without the session fallback, the signed-in user is passed explicitly.
    monkeypatch.setattr(platform_audit, "actor_from_session", lambda db: platform_audit.system())
    link(world, "company", P1)
    share(world, "company")
    world.call("DELETE", f"/entities/{world.ids['company']}/party")
    ev = events(world)
    assert [e["action"] for e in ev] == ["entity.party_linked", "entity.portal_visibility_changed", "entity.party_unlinked"]
    assert all(e["actor"] == {"user_id": str(world.ids["anita"]), "name": "Anita", "kind": "staff"} for e in ev)
    with world.sessions() as db:
        rows = db.scalars(select(PlatformAuditEvent)).all()
        assert len(rows) == 3 and all(r.actor_user_id == str(world.ids["anita"]) and r.actor_kind == "staff" for r in rows)


def test_other_tenant_cannot_link(world):
    r = world.call("PUT", f"/entities/{world.ids['foreign']}/party", who="outsider", json={"party_id": P1})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "tenant_not_mapped"


def test_hub_down_is_503(world):
    hub_client.set_transport(httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused"))))
    assert world.call("GET", f"/entities/{world.ids['company']}/party-suggestion").status_code == 503
    assert link(world, "company", P1).status_code == 503


def test_link_parties_script(world):
    from app.platform.link_parties import run

    with world.sessions() as db:
        dry = run(db, apply=False)
    assert {(r[0], r[4]) for r in dry["would_link"]} == {(world.ids["company"], "CIN"), (world.ids["llp"], "LLPIN")}
    assert [r[0] for r in dry["no_party"]] == [world.ids["nobody"]]
    assert entity(world, "company").party_id is None  # dry run changed nothing
    with world.sessions() as db:
        assert len(run(db, apply=True)["linked"]) == 2
    assert entity(world, "company").party_id == P1 and entity(world, "llp").party_id == P2
    assert entity(world, "foreign").party_id is None  # other PracROC tenant untouched
    with world.sessions() as db:
        assert run(db, apply=True)["linked"] == []


# --- contract 1: webhooks -------------------------------------------------------------------------------------


def test_webhook_auth_refresh_and_merge(world):
    link(world, "company", P1)
    link(world, "llp", P2)
    assert hook(world, {"action": "party.updated", "party_id": P1}, key=None).status_code == 401
    assert hook(world, {"action": "party.updated", "party_id": P1}, key=PORTAL_KEY).status_code == 403
    snap = {**PARTIES[P1], "display_name": "Willfine Innovations (renamed)"}
    assert hook(world, {"action": "party.updated", "party_id": P1, "metadata": {"snapshot": snap}}).json() == {"updated": 1}
    assert entity(world, "company").party_name == "Willfine Innovations (renamed)"
    assert hook(world, {"action": "party.updated", "party_id": P1, "tenant_id": "other-firm",
                        "metadata": {"snapshot": snap}}).json() == {"ignored": "other_tenant"}

    # P2 merged into P3 (not linked here): re-pointed, idempotent
    body = {"action": "party.merged", "party_id": P3, "metadata": {"survivor_id": P3, "merged_id": P2}}
    assert hook(world, body).json() == {"repointed": 1, "conflicts": 0}
    assert entity(world, "llp").party_id == P3
    assert hook(world, body).json() == {"repointed": 0, "conflicts": 0}
    assert hook(world, {"action": "party.merged", "metadata": {}}).status_code == 422
    assert hook(world, {"action": "party.created", "party_id": P1}).json() == {"ignored": "party.created"}


def test_merge_into_already_linked_party_keeps_both_and_audits(world):
    link(world, "company", P1)
    link(world, "llp", P2)
    share(world, "llp")
    r = hook(world, {"action": "party.merged", "party_id": P1, "metadata": {"survivor_id": P1, "merged_id": P2}})
    assert r.json() == {"repointed": 0, "conflicts": 1}
    llp, company = entity(world, "llp"), entity(world, "company")
    assert llp is not None and llp.party_id is None and llp.portal_visible is False
    assert company.party_id == P1
    with world.sessions() as db:
        [a] = db.scalars(select(PlatformAuditEvent).where(PlatformAuditEvent.action == "entity.party_merge_conflict")).all()
    assert a.metadata_json["survivor_entity_id"] == str(world.ids["company"]) and a.entity_id == str(world.ids["llp"])


# --- contract 2: events ---------------------------------------------------------------------------------------


def test_filing_events_and_client_facing_gate(world):
    link(world, "company", P1)
    hidden = new_filing(world)
    assert world.call("PATCH", f"/filings/{hidden}", json={"filing_status": "SUBMITTED"}).status_code == 200
    assert world.call("PATCH", f"/filings/{hidden}", json={"filing_status": "APPROVED"}).status_code == 200
    assert events(world, "filing.completed") == []  # linked but not shared: no client notification
    sc = events(world, "filing.status_changed")
    assert [(e["metadata"]["from"], e["metadata"]["to"]) for e in sc] == [("DRAFT", "SUBMITTED"), ("SUBMITTED", "APPROVED")]
    assert all(e["party_id"] == P1 for e in sc)

    share(world, "company")
    shown = new_filing(world, form="MGT-7")
    assert world.call("PATCH", f"/filings/{shown}", json={"filing_status": "APPROVED"}).status_code == 200
    [done] = events(world, "filing.completed")
    assert done["party_id"] == P1 and done["entity"]["id"] == shown and done["entity"]["type"] == "filing"
    assert done["entity"]["label"] == "MGT-7 - Willfine Innovations Private Limited"
    assert len(events(world, "filing.created")) == 2


def test_unlinked_entity_never_sends_filing_completed(world):
    f = new_filing(world, key="nobody")
    world.call("PATCH", f"/filings/{f}", json={"filing_status": "APPROVED"})
    assert events(world, "filing.completed") == [] and events(world, "filing.status_changed")[0]["party_id"] is None


def test_compliance_events(world):
    item = new_item(world)
    assert world.call("PATCH", f"/compliance/items/{item}", json={"status": "COMPLETED"}).status_code == 200
    assert [e["action"] for e in events(world)] == ["compliance_item.created", "compliance_item.completed"]


def test_default_off_without_hub_url(world, monkeypatch):
    monkeypatch.setattr(settings, "hub_url", "")
    f = new_filing(world)
    world.call("PATCH", f"/filings/{f}", json={"filing_status": "APPROVED"})
    new_item(world)
    with world.sessions() as db:
        assert db.scalars(select(PlatformOutboxEvent)).all() == []
        assert db.scalars(select(PlatformAuditEvent)).all() == []
    assert link(world, "company", P1).status_code == 503


def test_no_outbox_rows_once_hub_url_is_removed(world, monkeypatch):
    link(world, "company", P1)
    before = len(events(world))
    monkeypatch.setattr(settings, "hub_url", "")
    assert world.call("DELETE", f"/entities/{world.ids['company']}/party").json()["party_id"] is None
    assert len(events(world)) == before  # audited locally, nothing queued for PracHub
    with world.sessions() as db:
        assert db.scalars(select(PlatformAuditEvent).where(PlatformAuditEvent.action == "entity.party_unlinked")).one()


def test_other_tenant_records_are_not_sent(world):
    with world.sessions() as db:
        db.add(FilingRecord(tenant_id=world.ids["other_tenant"], entity_id=world.ids["foreign"], filing_category="ANNUAL",
                            form_code="AOC-4"))
        db.commit()
        row = db.scalars(select(FilingRecord)).one()
        from app.services.integration_events import emit_record_changed

        emit_record_changed(db, world.ids["other_tenant"], row, "created")
        db.commit()
        assert db.scalars(select(PlatformAuditEvent)).all() == []  # not even audited as a platform event
    assert events(world) == []


def test_sender_waits_for_key_then_delivers_with_tenant(world, monkeypatch):
    from app.platform.sender import send_pending

    new_item(world)
    monkeypatch.setattr(settings, "hub_service_key", "")
    with world.sessions() as db:
        assert send_pending(db)["pending"] == 1
    monkeypatch.setattr(settings, "hub_service_key", "hub-key-for-roc")
    with world.sessions() as db, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))) as h:
        assert send_pending(db, http=h)["failed"] == 1
        row = db.scalars(select(PlatformOutboxEvent)).one()
        assert row.attempts == 1 and row.sent_at is None and "503" in row.last_error
        row.next_attempt_at = row.created_at  # due again now
        db.commit()
    seen = []
    with world.sessions() as db, httpx.Client(transport=httpx.MockTransport(lambda r: seen.append(r) or httpx.Response(202))) as h:
        assert send_pending(db, http=h)["sent"] == 1
        assert send_pending(db, http=h)["sent"] == 0
    assert seen[0].url.path == "/api/events/ingest" and seen[0].headers["X-Prac-Tenant"] == FIRM
    assert seen[0].headers["X-Prac-Service-Key"] == "hub-key-for-roc"
    import json

    [ev] = json.loads(seen[0].content)["events"]
    assert set(ev) == {"event_id", "occurred_at", "app_key", "tenant_id", "actor", "action", "entity", "party_id",
                       "summary", "ip", "metadata"}


def test_due_soon_once_and_only_for_shared_entities(world):
    from app.platform.events import queue_due_soon

    today = date(2026, 10, 20)
    link(world, "company", P1)
    link(world, "llp", P2)
    share(world, "company")
    with world.sessions() as db:
        for key, due, status in (("company", 3, "UPCOMING"), ("company", 30, "UPCOMING"), ("company", 2, "COMPLETED"),
                                 ("llp", 3, "UPCOMING")):
            db.add(ComplianceItem(tenant_id=world.ids["tenant"], entity_id=world.ids[key], title=f"Item {key} {due}",
                                  form_code="AOC-4", compliance_type="ANNUAL_FILING", status=status,
                                  due_date=today + timedelta(days=due)))
        db.commit()
        assert queue_due_soon(db, today=today) == 1
        assert queue_due_soon(db, today=today) == 0  # never twice for the same item and due date
    [ev] = events(world, "filing.due_soon")
    assert ev["party_id"] == P1 and ev["actor"]["kind"] == "system" and ev["metadata"]["due"] == "2026-10-23"


# --- contract 5: portal feeds -----------------------------------------------------------------------------------


def test_portal_guards(world, monkeypatch):
    assert portal(world, P1, "filings", key=HUB_KEY).status_code == 403
    assert portal(world, P1, "filings", key="nope").status_code == 401
    assert portal(world, P1, "filings", tenant="other-firm").status_code == 403
    assert portal(world, P1, "filings", tenant="").status_code == 403
    assert portal(world, P1, "nope").status_code == 404
    assert portal(world, P1, "filings", behalf=None).status_code == 422
    monkeypatch.setattr(settings, "portal_enabled", False)
    assert portal(world, P1, "filings").status_code == 404


def test_portal_feeds_only_shared_entities(world):
    link(world, "company", P1)
    link(world, "llp", P2)
    f = new_filing(world)
    world.call("PATCH", f"/filings/{f}", json={"filing_status": "SUBMITTED", "notes": "STAFF ONLY"})
    new_filing(world, key="llp", form="Form 11")
    new_item(world, notes="STAFF ONLY")
    new_item(world, due=date.today() + timedelta(days=200))
    done = new_item(world)
    world.call("PATCH", f"/compliance/items/{done}", json={"status": "COMPLETED"})

    assert portal(world, P1, "filings").json()["items"] == []  # linked, but not shared yet
    share(world, "company")
    body = portal(world, P1, "filings").json()
    assert body["generated_at"].endswith("Z") and body["next_cursor"] is None
    [item] = body["items"]
    assert item["id"] == f"roc-filing-{f}" and item["party_id"] == P1 and item["form_code"] == "AOC-4"
    assert item["status"] == "in_progress" and set(item["dates"]) >= {"filed", "event"} and item["links"] == {}
    assert "STAFF ONLY" not in str(body)
    cal = portal(world, P1, "calendar", days=30).json()["items"]
    assert len(cal) == 1 and cal[0]["dates"]["due"] == (date.today() + timedelta(days=5)).isoformat()
    assert "STAFF ONLY" not in str(cal)
    assert portal(world, P2, "filings").json()["items"] == []  # LLP linked but not shared
    with world.sessions() as db:
        reads = db.scalars(select(PlatformAuditEvent).where(PlatformAuditEvent.action == "portal.feed_read")).all()
    assert reads and all(r.actor_user_id == "client-user-1" and r.actor_kind == "client" for r in reads)
    world.call("DELETE", f"/entities/{world.ids['company']}/party")
    assert portal(world, P1, "filings").json()["items"] == []


def test_portal_paging(world):
    link(world, "company", P1)
    share(world, "company")
    for form in ("AOC-4", "MGT-7", "ADT-1"):
        new_filing(world, form=form)
    first = portal(world, P1, "filings", limit=2).json()
    assert len(first["items"]) == 2 and first["next_cursor"] == "2"
    assert len(portal(world, P1, "filings", limit=2, cursor="2").json()["items"]) == 1

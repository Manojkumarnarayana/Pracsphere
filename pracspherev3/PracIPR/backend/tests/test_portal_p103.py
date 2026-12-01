"""Client-portal feeds (contract 5, gap1 P1-03): fail closed, tenant and party scoped, staff-only fields never sent."""
from __future__ import annotations

from app.config import get_settings
from app.database import SessionLocal
from app.models import AuditLog

from .helpers import code_of, company, ok
from .portal_helpers import SVC_PORTAL, portal_on

FEED = "trademarks"


def _setup(http, hub, login):  # noqa: ANN001, ANN202
    m = login("member", "prep@acme.test", "Pia Preparer")
    a = company(hub)
    b = company(hub, name="Other Client Private Limited")
    for party, no in ((a, "7000001"), (b, "7000002")):
        ok(http.post("/api/ip/trademarks", headers=m, json={"owner_party_id": party, "application_no": no, "class_no": 9, "wordmark": "UATMARK",
                                                             "filing_date": "2016-12-15", "status": "registered", "registration_no": "R" + no,
                                                             "goods_services": "STAFF-ONLY-GOODS", "agent_name": "UAT AGENT"}), 201)
    ok(http.post("/api/ip/trademarks", headers=m, json={"owner_party_id": a, "application_no": "7000003", "class_no": 35,
                                                         "wordmark": "HIDDENMARK", "client_visible": False}), 201)
    ok(http.post("/api/ip/matters", headers=m, json={"ip_type": "design", "owner_party_id": a, "title": "UAT bottle design",
                                                      "application_no": "D-1", "filing_date": "2025-01-10", "agent_name": "UAT AGENT"}), 201)
    return m, a, b


def test_feed_is_fail_closed(http, hub, login, fake_auth, monkeypatch):
    m, a, _ = _setup(http, hub, login)
    url = f"/api/portal/parties/{a}/{FEED}"
    full = {"X-Prac-Service-Key": SVC_PORTAL, "X-Prac-Tenant": fake_auth.tenant_id, "X-Prac-On-Behalf-Of": "client-user-1"}
    monkeypatch.delenv("PORTAL_ENABLED", raising=False)
    assert http.get(url, headers=full).status_code == 404  # off unless PORTAL_ENABLED
    assert http.get("/api/manifest").json()["portal_feeds"] == []
    monkeypatch.setenv("PORTAL_ENABLED", "true")
    assert "calendar" in http.get("/api/manifest").json()["portal_feeds"]
    assert http.get(url, headers={**full, "X-Prac-Service-Key": "wrong"}).status_code == 401
    assert http.get(url, headers={**full, "X-Prac-Service-Key": "svc-audit"}).status_code == 403  # key without scope portal
    no_tenant = {k: v for k, v in full.items() if k != "X-Prac-Tenant"}
    r = http.get(url, headers=no_tenant)
    assert r.status_code == 400 and code_of(r) == "tenant_required"
    no_who = {k: v for k, v in full.items() if k != "X-Prac-On-Behalf-Of"}
    assert http.get(url, headers=no_who).status_code == 422
    assert ok(http.get(url, headers=full))["items"] == []  # not shared yet: nothing, not even an error
    monkeypatch.setattr(get_settings(), "pracauth_tenant_id", "some-other-firm")
    r = http.get(url, headers=full)
    assert r.status_code == 403 and code_of(r) == "wrong_tenant"


def test_shared_party_sees_only_its_own_rows(http, hub, login, fake_auth, monkeypatch):
    m, a, b = _setup(http, hub, login)
    h = portal_on(http, m, a, fake_auth.tenant_id, monkeypatch)
    items = ok(http.get(f"/api/portal/parties/{a}/{FEED}", headers=h))["items"]
    assert items and {i["party_id"] for i in items} == {a}
    blob = str(items)
    assert "HIDDENMARK" not in blob and "UAT AGENT" not in blob and "STAFF-ONLY-GOODS" not in blob  # per-mark client_visible still applies
    assert items[0]["registration_no"] == "R7000001" and items[0]["dates"]["due"] == "2026-12-15"
    matters = ok(http.get(f"/api/portal/parties/{a}/ip-matters", headers=h))["items"]
    assert [x["title"] for x in matters] == ["Design: UAT bottle design"] and "UAT AGENT" not in str(matters)
    assert ok(http.get(f"/api/portal/parties/{b}/ip-matters", headers=h))["items"] == []
    assert all({"id", "party_id", "title", "status", "dates", "links"} <= set(i) for i in items)
    # client B is not shared: client A's key never opens B, and A's items never carry B's id
    assert ok(http.get(f"/api/portal/parties/{b}/{FEED}", headers=h))["items"] == []
    portal_on(http, m, b, fake_auth.tenant_id, monkeypatch)
    items_b = ok(http.get(f"/api/portal/parties/{b}/{FEED}", headers=h))["items"]
    assert items_b and not {i["id"] for i in items_b} & {i["id"] for i in items}
    # another tenant id sees nothing of this firm's data
    other = {**h, "X-Prac-Tenant": "another-tenant"}
    assert ok(http.get(f"/api/portal/parties/{a}/{FEED}", headers=other))["items"] == []
    # switching sharing off closes the feed again
    portal_on(http, m, a, fake_auth.tenant_id, monkeypatch, shared=False)
    assert ok(http.get(f"/api/portal/parties/{a}/{FEED}", headers=h))["items"] == []


def test_calendar_lists_open_dates(http, hub, login, fake_auth, monkeypatch):
    m, a, _ = _setup(http, hub, login)
    h = portal_on(http, m, a, fake_auth.tenant_id, monkeypatch)
    cal = ok(http.get(f"/api/portal/parties/{a}/calendar?days=366", headers=h))["items"]
    assert cal and all(i["party_id"] == a and i["dates"]["due"] for i in cal)
    assert "HIDDENMARK" not in str(cal) and any("UATMARK" in i["title"] for i in cal)


def test_share_switch_needs_member_and_is_audited(http, hub, login, fake_auth):
    m, a, _ = _setup(http, hub, login)
    v = login("viewer", "v@acme.test")
    assert ok(http.get(f"/api/parties/{a}/portal-share", headers=v))["shared"] is False
    assert http.put(f"/api/parties/{a}/portal-share", headers=v, json={"shared": True}).status_code == 403
    assert http.put(f"/api/parties/{a}/portal-share", headers=login(None), json={"shared": True}).status_code == 403
    assert http.put(f"/api/parties/{a}/portal-share", json={"shared": True}).status_code == 401
    out = ok(http.put(f"/api/parties/{a}/portal-share", headers=m, json={"shared": True}))
    assert out["shared"] is True and out["changed_by"] == "Pia Preparer" and FEED in out["feeds"]
    with SessionLocal() as db:
        assert db.query(AuditLog).filter(AuditLog.action == "portal_share.on", AuditLog.entity_id == a).count() == 1

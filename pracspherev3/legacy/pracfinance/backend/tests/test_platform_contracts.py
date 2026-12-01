"""PracSphere platform contracts (../PLATFORM-CONTRACTS.md): party link + webhook (1), activity events + client-facing gate (2), manifest (3),
PracClientPortal feeds `invoices` and `receipts` (5). Against PostgreSQL like test_billing_api_integration; PracHub is an httpx.MockTransport fake.
Skipped automatically when the database is unreachable."""
from __future__ import annotations

import json
import uuid
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import select, text

from app.core.config import get_settings
from app.db.session import SessionLocal, engine
from app.main import app
from app.modules.billing.models import Customer, Invoice
from app.modules.security.models import RolePermission, SecurityPermission, SecurityRole, SecurityUser, UserRoleAssignment
from app.modules.security.models import AuditEvent
from app.platform.hub import client as hub_client
from app.platform.hub.events import HubOutboxEvent, queue_overdue
from app.platform.hub.sender import send_pending
from app.platform.hub.service_auth import hash_key
from scripts.seed_billing_demo import bootstrap_entity

TODAY = date.today()
TENANT = "tenant-firm-1"
EVENTS_KEY, PORTAL_KEY, HUB_KEY = "psk_test_events", "psk_test_portal", "psk_test_hub_out"
PARTY = {"id": str(uuid.uuid4()), "display_name": "ABC Private Limited", "entity_type": "company_private",
         "primary_identifier": {"type": "PAN", "value": "AABCA1234F"}, "status": "active"}
INSTALL = {"item_name": "Installation", "hsn_sac": "9987", "unit": "LS", "quantity": "1", "unit_price": "35000", "tax_rate": "18"}


async def _db_available() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("select 1 from platform_hub_outbox limit 1"))
        return True
    except Exception:
        return False


class FakeHub:
    """PracHub: GET /api/parties/{id}, GET /api/parties/lookup, POST /api/events/ingest. Records every request."""

    def __init__(self, parties: list[dict] | None = None, ingest_status: int = 202):
        self.parties = {p["id"]: p for p in (parties or [PARTY])}
        self.by_id_value = {("PAN", "AABCA1234F"): PARTY["id"]}
        self.requests: list[httpx.Request] = []
        self.ingest_status = ingest_status

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("X-Prac-Service-Key") != HUB_KEY:
            return httpx.Response(401)
        if not request.headers.get("X-Prac-Tenant"):
            return httpx.Response(400, json={"code": "tenant_required"})
        path = request.url.path
        if path == "/api/events/ingest":
            return httpx.Response(self.ingest_status, json={"accepted": len(json.loads(request.content)["events"])})
        if path == "/api/parties/search":
            q = request.url.params["q"].lower()
            hits = [p for p in self.parties.values() if q in p["display_name"].lower() or q in p["primary_identifier"]["value"].lower()]
            return httpx.Response(200, json={"items": hits[: int(request.url.params.get("limit", 20))], "total": len(hits)})
        if path == "/api/parties/lookup":
            pid = self.by_id_value.get((request.url.params["id_type"], request.url.params["value"]))
            return httpx.Response(200, json=self.parties[pid]) if pid else httpx.Response(404)
        if path.startswith("/api/parties/"):
            p = self.parties.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=p) if p else httpx.Response(404)
        return httpx.Response(404)


@pytest.fixture(autouse=True)
async def _env(monkeypatch):
    await engine.dispose()
    if not await _db_available():
        pytest.skip("PostgreSQL with migration 186 is not available")
    s = get_settings()
    monkeypatch.setattr(s, "hub_service_key", HUB_KEY)
    monkeypatch.setattr(s, "hub_url", "http://hub.test")
    monkeypatch.setattr(s, "pracauth_tenant_id", TENANT)
    monkeypatch.setattr(s, "service_keys", f"prachub:{hash_key(EVENTS_KEY)}:events;pracclientportal:{hash_key(PORTAL_KEY)}:portal")
    monkeypatch.setattr(s, "portal_enabled", True)
    monkeypatch.setattr(s, "platform_legal_entity_ids", "")
    yield
    hub_client.set_transport(None)
    await engine.dispose()


@pytest.fixture
def hub():
    global PARTY
    PARTY = {**PARTY, "id": str(uuid.uuid4())}  # a party of its own per test: feeds and webhooks see only this test's customers
    fake = FakeHub()
    hub_client.set_transport(httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
async def ctx():
    subject = f"pc-{uuid.uuid4().hex[:10]}"
    async with SessionLocal() as s:
        return await bootstrap_entity(s, org_name=f"Platform Org {subject}", subject=subject, display_name="Platform Tester")


def staff(ctx) -> httpx.AsyncClient:
    headers = {"X-User-Subject": ctx["subject"], "X-Organisation-Id": ctx["organisation_id"], "X-Legal-Entity-Id": ctx["legal_entity_id"]}
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/billing", headers=headers)


def platform(**headers) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api", headers=headers)


def portal_headers(**over) -> dict:
    h = {"X-Prac-Service-Key": PORTAL_KEY, "X-Prac-Tenant": TENANT, "X-Prac-On-Behalf-Of": "client-user-1"}
    h.update(over)
    return {k: v for k, v in h.items() if v is not None}


def scoped(ctx, **kw):
    return {"organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"], **kw}


async def ok(resp: httpx.Response, status: int = 200):
    assert resp.status_code == status, f"{resp.request.method} {resp.request.url} -> {resp.status_code}: {resp.text}"
    return resp.json()


async def make_customer(c, ctx, name="ABC Pvt Ltd", gstin="36AABCA1234F1Z5"):
    return await ok(await c.post("/customers", json=scoped(ctx, name=name, gstin=gstin, billing_address="Madhapur", city="Hyderabad",
                                                          pincode="500081", email="a@abc.example.com", credit_terms_days=30)), 201)


async def issue_and_pay(c, ctx, cust) -> tuple[dict, dict]:
    inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
    await ok(await c.post(f"/invoices/{inv['id']}/issue"))
    r = await ok(await c.post("/receipts", json=scoped(ctx, customer_id=cust["id"], receipt_date=str(TODAY), amount="41300", payment_mode="cash",
                                                       settlement_account_id=ctx["cash_ledger"], allocations=[{"invoice_id": inv["id"], "amount": "41300"}])), 201)
    await ok(await c.post(f"/receipts/{r['id']}/post"))
    return inv, r


async def outbox(org_id: str) -> list[HubOutboxEvent]:
    async with SessionLocal() as s:
        return list((await s.scalars(select(HubOutboxEvent).where(HubOutboxEvent.organisation_id == org_id).order_by(HubOutboxEvent.created_at))).all())


async def link_and_share(c, cust) -> None:
    await ok(await c.post(f"/customers/{cust['id']}/party-link", json={"party_id": PARTY["id"]}))
    await ok(await c.put(f"/customers/{cust['id']}/portal-visibility", json={"portal_visible": True}))


# ================================================================ contract 3: manifest
async def test_manifest_is_public_and_lists_feeds_only_when_enabled(monkeypatch):
    async with platform() as p:
        m = await ok(await p.get("/manifest"))
        assert m["manifest_version"] == 1 and m["app_key"] == "pracfinance" and m["health_url"].endswith("/api/health")
        assert set(m) >= {"name", "description", "icon", "web_url", "api_url", "version", "levels", "nav", "portal_feeds"}
        assert m["portal_feeds"] == ["invoices", "receipts"]
        monkeypatch.setattr(get_settings(), "portal_enabled", False)
        assert (await ok(await p.get("/manifest")))["portal_feeds"] == []
        assert (await p.get("/health")).status_code == 200


# ================================================================ default off / client-facing gate
async def test_unlinked_or_unshared_customer_emits_nothing(ctx, hub):
    async with staff(ctx) as c:
        plain = await make_customer(c, ctx, name="Plain", gstin="36AABCP1234F1Z5")
        await issue_and_pay(c, ctx, plain)
        assert await outbox(ctx["organisation_id"]) == []
        linked = await make_customer(c, ctx)
        await ok(await c.post(f"/customers/{linked['id']}/party-link", json={"party_id": PARTY["id"]}))
        await issue_and_pay(c, ctx, linked)  # linked but not portal_visible: no client-facing event
        assert [e.action for e in await outbox(ctx["organisation_id"])] == ["customer.party_linked"]


async def test_linked_and_shared_customer_emits_contract_events(ctx, hub):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        await link_and_share(c, cust)
        inv, r = await issue_and_pay(c, ctx, cust)
    rows = await outbox(ctx["organisation_id"])
    assert [e.action for e in rows] == ["customer.party_linked", "invoice.issued", "payment.received"]
    for e in rows:
        p = e.payload
        assert set(p) == {"event_id", "occurred_at", "app_key", "tenant_id", "actor", "action", "entity", "party_id", "summary", "ip", "metadata"}
        assert p["tenant_id"] == TENANT and p["app_key"] == "pracfinance" and p["party_id"] == PARTY["id"] and p["occurred_at"].endswith("Z")
        assert set(p["actor"]) == {"user_id", "name", "kind"} and set(p["entity"]) == {"type", "id", "label"}
    assert rows[1].payload["entity"]["id"] == inv["id"] and rows[1].payload["metadata"]["total"] == "41300.00"
    assert rows[2].payload["entity"] == {"type": "receipt", "id": r["id"], "label": f"Receipt {r['number']}"}
    assert rows[2].payload["metadata"]["invoices"] == [inv["number"]]
    async with SessionLocal() as s:  # the local audit row of each event, same event id
        audits = (await s.scalars(select(AuditEvent).where(AuditEvent.organisation_id == ctx["organisation_id"], AuditEvent.action.in_(
            ["invoice.issued", "payment.received"])))).all()
    assert {a.metadata_json["platform_event_id"] for a in audits} == {rows[1].event_id, rows[2].event_id}


async def test_legal_entity_scope_limits_events(ctx, hub, monkeypatch):
    monkeypatch.setattr(get_settings(), "platform_legal_entity_ids", "some-other-entity")
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        await link_and_share(c, cust)
        await issue_and_pay(c, ctx, cust)
    assert await outbox(ctx["organisation_id"]) == []


# ================================================================ contract 1: link
async def test_party_link_endpoints(ctx, hub, monkeypatch):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        sug = await ok(await c.get(f"/customers/{cust['id']}/party-suggestion"))
        assert sug["matched_on"] == "PAN" and sug["party"]["party_id"] == PARTY["id"]  # no GSTIN match, PAN from the GSTIN
        assert all(r.headers["X-Prac-Tenant"] == TENANT for r in hub.requests)
        bad = await c.post(f"/customers/{cust['id']}/party-link", json={"party_id": str(uuid.uuid4())})
        assert bad.status_code == 422
        share = await c.put(f"/customers/{cust['id']}/portal-visibility", json={"portal_visible": True})
        assert share.status_code == 409  # a party is needed first
        linked = await ok(await c.post(f"/customers/{cust['id']}/party-link", json={"party_id": PARTY["id"]}))
        assert linked["party_name"] == "ABC Private Limited" and linked["party_identifier"] == "AABCA1234F"
        await ok(await c.put(f"/customers/{cust['id']}/portal-visibility", json={"portal_visible": True}))
        gone = await ok(await c.delete(f"/customers/{cust['id']}/party-link"))
        assert gone["party_id"] is None and gone["portal_visible"] is False
        monkeypatch.setattr(get_settings(), "hub_service_key", "")
        assert (await c.post(f"/customers/{cust['id']}/party-link", json={"party_id": PARTY["id"]})).status_code == 409


async def test_party_search_proxies_hub_and_caps_limit(ctx, hub, monkeypatch):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        found = await ok(await c.get(f"/customers/{cust['id']}/party-search", params={"q": "abc private", "limit": 25}))
        assert found["items"] == [{"party_id": PARTY["id"], "display_name": "ABC Private Limited", "entity_type": "company_private",
                                   "primary_identifier": "AABCA1234F", "primary_identifier_type": "PAN", "status": "active", "merged_into_id": None}]
        req = hub.requests[-1]
        assert req.url.path == "/api/parties/search" and req.headers["X-Prac-Tenant"] == TENANT and req.headers["X-Prac-Service-Key"] == HUB_KEY
        assert req.url.params["limit"] == "25"
        assert (await ok(await c.get(f"/customers/{cust['id']}/party-search", params={"q": "AABCA1234F"})))["items"][0]["party_id"] == PARTY["id"]
        assert (await ok(await c.get(f"/customers/{cust['id']}/party-search", params={"q": "nobody"})))["items"] == []
        assert (await c.get(f"/customers/{cust['id']}/party-search", params={"q": "abc", "limit": 26})).status_code == 422
        assert (await c.get(f"/customers/{cust['id']}/party-search")).status_code == 422
        assert (await c.get(f"/customers/{uuid.uuid4()}/party-search", params={"q": "abc"})).status_code == 404

        def down(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused", request=request)
        hub_client.set_transport(httpx.MockTransport(down))
        r = await c.get(f"/customers/{cust['id']}/party-search", params={"q": "abc"})
        assert r.status_code == 503 and "hub_unavailable" in r.text
        hub_client.set_transport(httpx.MockTransport(hub.handler))
        monkeypatch.setattr(get_settings(), "hub_service_key", "")
        r = await c.get(f"/customers/{cust['id']}/party-search", params={"q": "abc"})
        assert r.status_code == 503 and "hub_unavailable" in r.text


async def test_party_link_state_permissions_and_actor(ctx, hub):
    async with SessionLocal() as s:
        viewer = SecurityUser(organisation_id=ctx["organisation_id"], external_subject=f"pv-{uuid.uuid4().hex[:8]}", display_name="Read Only", active=True)
        role = SecurityRole(organisation_id=ctx["organisation_id"], code=f"billing-read-{uuid.uuid4().hex[:6]}", name="Billing Read", active=True)
        s.add_all([viewer, role])
        await s.flush()
        perm = await s.scalar(select(SecurityPermission).where(SecurityPermission.code == "billing.view"))
        s.add(RolePermission(role_id=role.id, permission_id=perm.id))
        s.add(UserRoleAssignment(user_id=viewer.id, role_id=role.id, legal_entity_id=None, active=True))
        await s.commit()
        viewer_subject = viewer.external_subject
        admin_id = await s.scalar(select(SecurityUser.id).where(SecurityUser.external_subject == ctx["subject"]))
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        state = await ok(await c.get(f"/customers/{cust['id']}/party-link"))
        assert state["party_id"] is None and state["portal_visible"] is False and state["can_manage"] is True
        await ok(await c.post(f"/customers/{cust['id']}/party-link", json={"party_id": PARTY["id"]}))
        await ok(await c.put(f"/customers/{cust['id']}/portal-visibility", json={"portal_visible": True}))
        await ok(await c.delete(f"/customers/{cust['id']}/party-link"))
        listed = {x["id"]: x for x in await ok(await c.get("/customers", params={"legal_entity_id": ctx["legal_entity_id"]}))}
        assert "party_id" in listed[cust["id"]] and "portal_visible" in listed[cust["id"]]  # the list's Linked / Shared column
    ro = staff(ctx)
    ro.headers["X-User-Subject"] = viewer_subject
    async with ro:
        state = await ok(await ro.get(f"/customers/{cust['id']}/party-link"))
        assert state["can_manage"] is False
        assert (await ro.post(f"/customers/{cust['id']}/party-link", json={"party_id": PARTY["id"]})).status_code == 403
        await ok(await ro.get(f"/customers/{cust['id']}/party-search", params={"q": "abc"}))  # search = viewing the customer
    async with SessionLocal() as s:
        audits = (await s.scalars(select(AuditEvent).where(AuditEvent.resource_id == cust["id"], AuditEvent.action.in_(
            ["customer.party_linked", "customer.portal_visibility_changed", "customer.party_unlinked"])))).all()
        assert {a.action for a in audits} == {"customer.party_linked", "customer.portal_visibility_changed", "customer.party_unlinked"}
        assert all(a.actor_user_id == admin_id for a in audits), [(a.action, a.actor_user_id) for a in audits]
    ev = [e for e in await outbox(ctx["organisation_id"]) if e.action == "customer.party_linked"]
    assert ev and ev[0].payload["actor"] == {"user_id": None, "name": "Platform Tester", "kind": "staff"}


async def test_link_parties_script_matches_gstin_then_pan(ctx, hub):
    from scripts.link_parties import run

    other = {"id": str(uuid.uuid4()), "display_name": "XYZ LLP", "entity_type": "llp", "primary_identifier": "36AAAFX9999K1Z1", "status": "active"}
    hub.parties[other["id"]] = other
    hub.by_id_value[("GSTIN", "36AAAFX9999K1Z1")] = other["id"]
    async with staff(ctx) as c:
        a = await make_customer(c, ctx)
        b = await make_customer(c, ctx, name="XYZ", gstin="36AAAFX9999K1Z1")
        n = await make_customer(c, ctx, name="Nobody", gstin="36AAAPN0000Q1Z9")
    async with SessionLocal() as s:
        dry = await run(s, apply=False, legal_entity_id=ctx["legal_entity_id"])
        assert {r[0] for r in dry["would_link"]} == {a["id"], b["id"]} and [r[0] for r in dry["no_party"]] == [n["id"]]
        done = await run(s, apply=True, legal_entity_id=ctx["legal_entity_id"])
        assert {(r[0], r[4]) for r in done["linked"]} == {(a["id"], "PAN"), (b["id"], "GSTIN")}
    async with SessionLocal() as s:
        assert (await s.get(Customer, b["id"])).party_id == other["id"]
        assert (await s.get(Customer, a["id"])).portal_visible is False  # matching never shares


# ================================================================ contract 1: webhook
async def test_party_webhook_auth_update_and_merge(ctx, hub):
    async with staff(ctx) as c:
        a = await make_customer(c, ctx)
        b = await make_customer(c, ctx, name="ABC branch", gstin="29AABCA1234F1Z5")
        await ok(await c.post(f"/customers/{a['id']}/party-link", json={"party_id": PARTY["id"]}))
        await ok(await c.post(f"/customers/{b['id']}/party-link", json={"party_id": PARTY["id"]}))  # one party, two GSTINs
    body = {"action": "party.updated", "party_id": PARTY["id"], "metadata": {"snapshot": {"display_name": "ABC Pvt Ltd (renamed)", "entity_type": "company_private",
                                                                                        "primary_identifier": {"type": "PAN", "value": "AABCA1234F"}}}}
    async with platform() as p:
        assert (await p.post("/events/party", json=body)).status_code == 401
        assert (await p.post("/events/party", json=body, headers={"X-Prac-Service-Key": PORTAL_KEY})).status_code == 403
        h = {"X-Prac-Service-Key": EVENTS_KEY}
        assert (await ok(await p.post("/events/party", json=body, headers=h)))["updated"] == 2
        async with SessionLocal() as s:
            assert (await s.get(Customer, a["id"])).party_name == "ABC Pvt Ltd (renamed)"
        survivor = str(uuid.uuid4())
        merge = {"action": "party.merged", "party_id": survivor, "metadata": {"merged_id": PARTY["id"], "survivor_id": survivor}}
        assert (await ok(await p.post("/events/party", json=merge, headers=h)))["repointed"] == 2
        assert (await ok(await p.post("/events/party", json=merge, headers=h)))["repointed"] == 0  # repeat delivery is harmless
        assert (await ok(await p.post("/events/party", json={"action": "party.created"}, headers=h)))["ignored"] == "party.created"
    async with SessionLocal() as s:
        for cid in (a["id"], b["id"]):
            row = await s.get(Customer, cid)
            assert row.party_id == survivor and row.party_name == "ABC Pvt Ltd (renamed)"  # no snapshot in the event: the name is kept


# ================================================================ contract 2: sender and overdue
async def test_sender_posts_batch_with_headers_and_backs_off(ctx, hub):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        await link_and_share(c, cust)
        await issue_and_pay(c, ctx, cust)
    async with SessionLocal() as s:  # park rows other tests left unsent, so this pass sees this company's rows
        await s.execute(text("update platform_hub_outbox set next_attempt_at = now() + interval '1 day' where sent_at is null and organisation_id <> :o"),
                        {"o": ctx["organisation_id"]})
        await s.commit()
    failing = FakeHub(ingest_status=500)
    async with SessionLocal() as s, httpx.AsyncClient(transport=httpx.MockTransport(failing.handler)) as http:
        assert (await send_pending(s, http))["failed"] == 3
    rows = await outbox(ctx["organisation_id"])
    assert all(r.sent_at is None and r.attempts == 1 and r.last_error.startswith("HTTP 500") for r in rows)
    async with SessionLocal() as s:  # due again now
        await s.execute(text("update platform_hub_outbox set next_attempt_at = now() where organisation_id = :o"), {"o": ctx["organisation_id"]})
        await s.commit()
    good = FakeHub()
    async with SessionLocal() as s, httpx.AsyncClient(transport=httpx.MockTransport(good.handler)) as http:
        assert (await send_pending(s, http))["sent"] == 3
    assert all(r.sent_at is not None for r in await outbox(ctx["organisation_id"]))
    req = good.requests[0]
    assert req.url.path == "/api/events/ingest" and req.headers["X-Prac-Tenant"] == TENANT and req.headers["X-Prac-Service-Key"] == HUB_KEY
    assert isinstance(json.loads(req.content)["events"], list)


async def test_sender_without_key_keeps_rows(ctx, hub, monkeypatch):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        await link_and_share(c, cust)
    monkeypatch.setattr(get_settings(), "hub_service_key", "")
    async with SessionLocal() as s:
        res = await send_pending(s, httpx.AsyncClient(transport=httpx.MockTransport(FakeHub().handler)))
    assert res["sent"] == 0 and res["pending"] >= 1
    assert all(r.sent_at is None and r.attempts == 0 for r in await outbox(ctx["organisation_id"]))


async def test_overdue_queued_once_and_only_when_shared(ctx, hub):
    async with staff(ctx) as c:
        shared = await make_customer(c, ctx)
        await link_and_share(c, shared)
        hidden = await make_customer(c, ctx, name="Hidden", gstin="36AABCH1234F1Z5")
        await ok(await c.post(f"/customers/{hidden['id']}/party-link", json={"party_id": PARTY["id"]}))
        ids = []
        for cust in (shared, hidden):
            inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
            await ok(await c.post(f"/invoices/{inv['id']}/issue"))
            ids.append(inv["id"])
    async with SessionLocal() as s:
        for iid in ids:
            row = await s.get(Invoice, iid)  # test shortcut: make the issued invoice fall due two days ago
            row.invoice_date, row.due_date = TODAY - timedelta(days=32), TODAY - timedelta(days=2)
        await s.commit()
        await queue_overdue(s)
        await queue_overdue(s)
    over = [e for e in await outbox(ctx["organisation_id"]) if e.action == "invoice.overdue"]
    assert [e.payload["entity"]["id"] for e in over] == [ids[0]]


# ================================================================ contract 5: portal feeds
async def test_portal_feeds_guard_and_visibility(ctx, hub, monkeypatch):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        await link_and_share(c, cust)
        inv, r = await issue_and_pay(c, ctx, cust)
        draft = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
        hidden = await make_customer(c, ctx, name="Hidden", gstin="36AABCH1234F1Z5")
        await ok(await c.post(f"/customers/{hidden['id']}/party-link", json={"party_id": PARTY["id"]}))
        hid_inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=hidden["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
        await ok(await c.post(f"/invoices/{hid_inv['id']}/issue"))
    path = f"/portal/parties/{PARTY['id']}"
    async with platform() as p:
        assert (await p.get(f"{path}/invoices")).status_code == 401
        assert (await p.get(f"{path}/invoices", headers=portal_headers(**{"X-Prac-Service-Key": EVENTS_KEY}))).status_code == 403
        assert (await p.get(f"{path}/invoices", headers=portal_headers(**{"X-Prac-Tenant": "other-firm"}))).status_code == 403
        assert (await p.get(f"{path}/invoices", headers=portal_headers(**{"X-Prac-Tenant": None}))).status_code == 403
        assert (await p.get(f"{path}/invoices", headers=portal_headers(**{"X-Prac-On-Behalf-Of": None}))).status_code == 422
        assert (await p.get(f"{path}/statements", headers=portal_headers())).status_code == 404
        body = await ok(await p.get(f"{path}/invoices", headers=portal_headers()))
        assert set(body) == {"items", "next_cursor", "generated_at"}
        assert [i["id"] for i in body["items"]] == [inv["id"]]  # not the draft, not the unshared customer's invoice
        item = body["items"][0]
        assert {"id", "party_id", "title", "status", "dates", "links"} <= set(item) and item["status"] == "paid"
        assert item["total"] == "41300.00" and item["gst"] == "6300.00" and item["dates"]["due"]
        assert draft["id"] not in json.dumps(body) and "notes" not in item
        rec = await ok(await p.get(f"{path}/receipts", headers=portal_headers()))
        assert [i["id"] for i in rec["items"]] == [r["id"]] and rec["items"][0]["invoices"] == [inv["number"]]
        page = await ok(await p.get(f"{path}/invoices?limit=1", headers=portal_headers()))
        assert page["next_cursor"] is None
        assert (await ok(await p.get(f"/portal/parties/{uuid.uuid4()}/invoices", headers=portal_headers())))["items"] == []
        monkeypatch.setattr(get_settings(), "portal_enabled", False)
        assert (await p.get(f"{path}/invoices", headers=portal_headers())).status_code == 404
    async with SessionLocal() as s:
        audits = (await s.scalars(select(AuditEvent).where(AuditEvent.action == "portal.feed_read", AuditEvent.resource_id == PARTY["id"],
                                                           AuditEvent.organisation_id == ctx["organisation_id"]))).all()
    assert audits and all(a.metadata_json["on_behalf_of"] == "client-user-1" for a in audits)


async def test_portal_pagination(ctx, hub):
    async with staff(ctx) as c:
        cust = await make_customer(c, ctx)
        await link_and_share(c, cust)
        for _ in range(3):
            inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
            await ok(await c.post(f"/invoices/{inv['id']}/issue"))
    async with platform() as p:
        seen, cursor = [], None
        while True:
            q = f"/portal/parties/{PARTY['id']}/invoices?limit=2" + (f"&cursor={cursor}" if cursor else "")
            body = await ok(await p.get(q, headers=portal_headers()))
            seen += [i["id"] for i in body["items"]]
            cursor = body["next_cursor"]
            if not cursor:
                break
    assert len(seen) == len(set(seen)) == 3

"""Contract 23 / Sai 2026-11-06: invoice release by PracFrontDesk's Team Lead approval (``release`` on POST /api/int/billing-requests;
integrations/engagements/release.py; docs/operations/PLATFORM-INTEGRATION.md section 10.6).

A released request's draft invoice is approved (hash-chained approval event, "Approved in PracFrontDesk by <name>") and issued without a second
approval here; a caller not in PRACFINANCE_BILLING_RELEASE_CALLERS gets 403 release_not_allowed; a release sent while the request is needs_fee is kept
and applied when the request is processed again; GET /api/int/billing-requests shows who released it. PracHub is an httpx.MockTransport fake.

Runs against PostgreSQL (migrations 189-193) and is skipped when it is unreachable. Use a THROWAWAY database.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
import uuid

import httpx
import pytest
from sqlalchemy import func, select, text

from app.core.config import get_settings
from app.db.session import SessionLocal, engine
from app.integrations.engagements.models import EngagementBillingRequest
from app.main import app
from app.modules.billing.models import BillingActivity, Customer, Invoice
from app.modules.security.models import ApprovalAuditEvent, RolePermission, SecurityPermission, SecurityRole, UserRoleAssignment
from app.platform.hub import client as hub_client
from app.platform.hub.service_auth import hash_key
from scripts.seed_billing_demo import bootstrap_entity

TENANT = "tenant-firm-p23r"
FD_KEY, WORKOS_KEY, HUB_KEY = "psk_test_p23r_frontdesk", "psk_test_p23r_workos", "psk_test_p23r_hub_out"
SERVICE = "GST-REG"


async def _db_available() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("select release_status from engagement_billing_requests limit 1"))
        return True
    except Exception:
        return False


class FakeHub:
    """PracHub: GET /api/engagements/{id}, GET /api/services/{id}, POST /api/engagement-links."""

    def __init__(self):
        self.engagements: dict[str, dict] = {}
        self.links: dict[tuple, dict] = {}

    def add_engagement(self, party_id: str, *, service_fee: str | None = "5000.00") -> dict:
        sid = str(uuid.uuid4())
        eid = str(uuid.uuid4())
        self.engagements[eid] = {"id": eid, "reference": f"ENG-2026-{uuid.uuid4().int % 10000:04d}", "party_id": party_id, "status": "active",
                                 "fee_amount": None, "services": [{"id": sid, "code": SERVICE, "name": "GST registration", "sac_code": "998231",
                                                                   "default_fee": None, "fee_amount": service_fee},
                                                                  {"id": str(uuid.uuid4()), "code": "OTHER", "name": "Other", "fee_amount": None}]}
        return self.engagements[eid]

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("X-Prac-Service-Key") != HUB_KEY:
            return httpx.Response(401)
        path = request.url.path
        if request.method == "POST" and path == "/api/engagement-links":
            body = json.loads(request.content)
            self.links[(body["app_key"], body["record_type"], body["record_id"])] = body
            return httpx.Response(201, json={**body, "id": str(uuid.uuid4())})
        if path.startswith("/api/engagements/"):
            e = self.engagements.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=e) if e else httpx.Response(404, json={"code": "not_found"})
        return httpx.Response(404)


@pytest.fixture(autouse=True)
async def _env(monkeypatch):
    await engine.dispose()
    if not await _db_available():
        pytest.skip("PostgreSQL with migration 193 is not available")
    s = get_settings()
    monkeypatch.setattr(s, "pracauth_tenant_id", TENANT)
    monkeypatch.setattr(s, "hub_service_key", HUB_KEY)
    monkeypatch.setattr(s, "hub_url", "http://hub.test")
    monkeypatch.setattr(s, "service_keys", f"pracfrontdesk:{hash_key(FD_KEY)}:billing|counter;pracworkos:{hash_key(WORKOS_KEY)}:billing")
    monkeypatch.setattr(s, "billing_release_callers", "pracfrontdesk")
    monkeypatch.setattr(s, "engagement_gst_rate", "18")
    yield
    hub_client.set_transport(None)
    await engine.dispose()


@pytest.fixture
def hub():
    fake = FakeHub()
    hub_client.set_transport(httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
async def ctx(monkeypatch):
    subject = f"p23r-{uuid.uuid4().hex[:8]}"
    async with SessionLocal() as s:
        data = await bootstrap_entity(s, org_name=f"P23R Org {subject}", subject=subject, display_name="P23R Accountant")
    async with SessionLocal() as s:
        role = SecurityRole(organisation_id=data["organisation_id"], code=f"p23r-{uuid.uuid4().hex[:6]}", name="Approver", active=True)
        s.add(role)
        await s.flush()
        perm = await s.scalar(select(SecurityPermission).where(SecurityPermission.code == "billing.approve"))
        if perm is None:
            perm = SecurityPermission(code="billing.approve", name="billing.approve")
            s.add(perm)
            await s.flush()
        s.add(RolePermission(role_id=role.id, permission_id=perm.id))
        s.add(UserRoleAssignment(user_id=data["user_id"], role_id=role.id, legal_entity_id=None, active=True))
        party_id = str(uuid.uuid4())
        s.add(Customer(organisation_id=data["organisation_id"], legal_entity_id=data["legal_entity_id"], code=f"C-{subject[-8:]}", name=f"Counter Client {subject}",
                       billing_address="Synthetic address", city="Hyderabad", state_code="36", pincode="500001", credit_terms_days=30,
                       gst_registration_type="unregistered", party_id=party_id, party_name="Counter Client", active=True))
        await s.commit()
    data["party_id"] = party_id
    monkeypatch.setattr(get_settings(), "platform_legal_entity_ids", data["legal_entity_id"])
    return data


RELEASE = {"approved_by": {"user_id": "pa-lead", "name": "Asha (Team Lead)"}, "approved_at": "2026-11-06T06:30:00Z", "source_app": "pracfrontdesk",
           "maker": {"user_id": "pa-maker", "name": "Front Desk Maker"}}


def body(e: dict, *, source_app: str = "pracfrontdesk", release: dict | None = RELEASE) -> dict:
    b = {"engagement_id": e["id"], "service_code": SERVICE, "party_id": e["party_id"], "source_app": source_app, "source_type": "counter_entry",
         "source_id": str(uuid.uuid4()), "source_label": "FD/2026-27/00031"}
    if release is not None:
        b["release"] = release
    return b


async def send(b: dict, key: str = FD_KEY) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api/int",
                                 headers={"X-Prac-Service-Key": key, "X-Prac-Tenant": TENANT}) as c:
        return await c.post("/billing-requests", json=b, headers={"Idempotency-Key": f"{b['engagement_id']}:{b['service_code']}"})


async def listed(engagement_id: str) -> list[dict]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api/int",
                                 headers={"X-Prac-Service-Key": FD_KEY, "X-Prac-Tenant": TENANT}) as c:
        r = await c.get("/billing-requests", params={"engagement_id": engagement_id})
        assert r.status_code == 200, r.text
        return r.json()["items"]


async def ok(resp: httpx.Response, status: int):
    assert resp.status_code == status, f"{resp.status_code}: {resp.text}"
    return resp.json()


async def test_released_invoice_is_approved_and_issued_with_the_external_approver_recorded(ctx, hub):
    e = hub.add_engagement(ctx["party_id"])
    r = await ok(await send(body(e)), 202)
    assert r["status"] == "invoice_drafted" and r["released"] is True and r["invoice_status"] == "posted"
    assert r["release"]["status"] == "issued" and r["release"]["approved_by"]["name"] == "Asha (Team Lead)"
    async with SessionLocal() as s:
        inv = await s.get(Invoice, r["invoice_id"])
        assert inv.status.value == "posted" and inv.journal_id and inv.created_by_user_id is None
        ev = await s.scalar(select(ApprovalAuditEvent).where(ApprovalAuditEvent.entity_id == inv.id, ApprovalAuditEvent.action == "approval.approved"))
        assert ev is not None and ev.actor_user_id is None and ev.reason == "Approved in PracFrontDesk by Asha (Team Lead)"
        assert ev.metadata_json["external_approval"] is True and ev.metadata_json["approved_by"]["user_id"] == "pa-lead"
        assert ev.metadata_json["maker"]["user_id"] == "pa-maker" and ev.metadata_json["source_app"] == "pracfrontdesk"
        acts = (await s.scalars(select(BillingActivity).where(BillingActivity.document_id == inv.id))).all()
        assert any(a.title == "Approved for issue" and "Approved in PracFrontDesk by Asha (Team Lead)" in (a.detail or "") for a in acts)
        assert any(a.title == "Invoice issued and posted to ledger" for a in acts)
    [item] = await listed(e["id"])
    assert item["released"] is True and item["approval_status"] == "approved" and item["invoice_status"] == "posted"
    assert item["release"]["approved_by"] == {"user_id": "pa-lead", "name": "Asha (Team Lead)"} and item["release"]["source_app"] == "pracfrontdesk"
    again = await ok(await send(body(e)), 200)  # a replay never issues twice
    assert again["invoice_id"] == r["invoice_id"] and again["release"]["status"] == "issued"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 50000)), base_url="http://test/api/v1/billing",
                                 headers={"X-User-Subject": ctx["subject"], "X-Organisation-Id": ctx["organisation_id"],
                                          "X-Legal-Entity-Id": ctx["legal_entity_id"]}) as c:
        detail = (await c.get(f"/invoices/{r['invoice_id']}")).json()
        assert detail["approval"]["decided_by"] == "Asha (Team Lead) (in PracFrontDesk)" and detail["approval"]["released"]["status"] == "issued"


async def test_release_from_a_caller_not_allowed_is_refused(ctx, hub, monkeypatch):
    e = hub.add_engagement(ctx["party_id"])
    refused = await send(body(e, source_app="pracworkos", release={**RELEASE, "source_app": "pracworkos"}), key=WORKOS_KEY)
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "release_not_allowed"
    wrong_source = await send(body(e, release={**RELEASE, "source_app": "pracworkos"}))
    assert wrong_source.status_code == 403 and wrong_source.json()["error"]["code"] == "release_not_allowed"
    selfish = await send(body(e, release={**RELEASE, "maker": RELEASE["approved_by"]}))
    assert selfish.status_code == 403 and selfish.json()["error"]["code"] == "self_approval_forbidden"
    monkeypatch.setattr(get_settings(), "billing_release_callers", "")
    off = await send(body(e))
    assert off.status_code == 403 and off.json()["error"]["code"] == "release_not_allowed"
    async with SessionLocal() as s:
        assert await s.scalar(select(func.count()).select_from(EngagementBillingRequest).where(EngagementBillingRequest.engagement_id == e["id"])) == 0
    plain = await ok(await send(body(e, source_app="pracworkos", release=None), key=WORKOS_KEY), 202)  # without release: a draft, as before
    assert plain["status"] == "invoice_drafted" and plain["released"] is False and plain["invoice_status"] == "draft" and plain["release"] is None


async def test_release_kept_through_needs_fee_then_applied(ctx, hub):
    e = hub.add_engagement(ctx["party_id"], service_fee=None)  # two services, no fee: needs_fee
    first = await ok(await send(body(e)), 202)
    assert first["status"] == "needs_fee" and first["invoice_id"] is None
    assert first["release"]["status"] == "waiting" and "needs fee" in first["release"]["message"]
    [item] = await listed(e["id"])
    assert item["released"] is False and item["release"]["status"] == "waiting"
    e["services"][0]["fee_amount"] = "7500.00"  # the fee is set in PracHub; the request is sent again (without the release this time)
    again = await ok(await send(body(e, release=None)), 200)
    assert again["status"] == "invoice_drafted" and again["released"] is True and again["invoice_status"] == "posted"
    async with SessionLocal() as s:
        inv = await s.get(Invoice, again["invoice_id"])
        assert inv.status.value == "posted" and inv.taxable_total == Decimal("7500.00")


async def test_release_supersedes_a_pending_in_app_approval_and_issue_refusal_is_kept(ctx, hub):
    e = hub.add_engagement(ctx["party_id"])
    drafted = await ok(await send(body(e, release=None)), 202)
    headers = {"X-User-Subject": ctx["subject"], "X-Organisation-Id": ctx["organisation_id"], "X-Legal-Entity-Id": ctx["legal_entity_id"]}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 50000)), base_url="http://test/api/v1/billing",
                                 headers=headers) as c:
        assert (await c.post(f"/invoices/{drafted['invoice_id']}/submit", json={"note": "check"})).status_code == 200
    from app.modules.billing import invoicing_service  # GSTR-1 of the invoice month counts as filed: issuing is refused, the approval stays

    real = invoicing_service.filed_periods

    async def filed(session, legal_entity_id):
        inv = await session.get(Invoice, drafted["invoice_id"])
        return {inv.invoice_date.strftime("%Y-%m")}

    invoicing_service.filed_periods = filed
    try:
        r = await ok(await send(body(e)), 200)
    finally:
        invoicing_service.filed_periods = real
    assert r["invoice_status"] == "approved" and r["released"] is False and r["release"]["status"] == "approved"
    assert "not issued yet" in r["release"]["message"] and "GSTR-1" in r["release"]["message"]
    async with SessionLocal() as s:
        cancelled = await s.scalar(select(ApprovalAuditEvent).where(ApprovalAuditEvent.entity_id == drafted["invoice_id"],
                                                                    ApprovalAuditEvent.action == "approval.cancelled"))
        assert cancelled is not None and "Superseded: approved in PracFrontDesk" in cancelled.reason
    retried = await ok(await send(body(e, release=None)), 200)  # processed again: issued now
    assert retried["released"] is True and retried["invoice_status"] == "posted"


# ================================================================ review fixes (2026-11-06)
async def _second_approver(ctx) -> str:
    from app.modules.security.models import SecurityUser

    async with SessionLocal() as s:
        u = SecurityUser(organisation_id=ctx["organisation_id"], external_subject=f"rv-{uuid.uuid4().hex[:8]}", display_name="Reviewer Rao", email=None, active=True)
        s.add(u)
        await s.flush()
        role = SecurityRole(organisation_id=ctx["organisation_id"], code=f"rv-{uuid.uuid4().hex[:6]}", name="Reviewer", active=True)
        s.add(role)
        await s.flush()
        for code in ("billing.approve", "billing.view", "billing.post", "billing.manage"):
            perm = await s.scalar(select(SecurityPermission).where(SecurityPermission.code == code))
            if perm is None:
                perm = SecurityPermission(code=code, name=code)
                s.add(perm)
                await s.flush()
            s.add(RolePermission(role_id=role.id, permission_id=perm.id))
        s.add(UserRoleAssignment(user_id=u.id, role_id=role.id, legal_entity_id=None, active=True))
        await s.commit()
        return u.external_subject


def billing_staff(ctx, subject: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 50000)), base_url="http://test/api/v1/billing",
                             headers={"X-User-Subject": subject, "X-Organisation-Id": ctx["organisation_id"], "X-Legal-Entity-Id": ctx["legal_entity_id"]})


async def test_an_accountants_rejection_wins_over_a_later_release(ctx, hub):
    e = hub.add_engagement(ctx["party_id"])
    drafted = await ok(await send(body(e, release=None)), 202)
    reviewer = await _second_approver(ctx)
    async with billing_staff(ctx, ctx["subject"]) as c:
        assert (await c.post(f"/invoices/{drafted['invoice_id']}/submit", json={"note": "check"})).status_code == 200
    async with billing_staff(ctx, reviewer) as c:
        assert (await c.post(f"/invoices/{drafted['invoice_id']}/reject", json={"note": "GST rate wrong, do not issue"})).status_code == 200
    r = await ok(await send(body(e)), 200)
    assert r["invoice_status"] == "draft" and r["released"] is False
    assert r["release"]["status"] == "skipped" and r["release"]["skip_reason"] == "rejected"
    assert r["release"]["message"] == "Rejected in pracfinance by Reviewer Rao: GST rate wrong, do not issue"
    [item] = await listed(e["id"])
    assert item["release"]["skip_reason"] == "rejected" and item["approval_status"] == "rejected"
    async with SessionLocal() as s:
        assert (await s.get(Invoice, drafted["invoice_id"])).status.value == "draft"


async def test_release_binds_to_the_callers_own_request_and_party(ctx, hub):
    e = hub.add_engagement(ctx["party_id"])
    await ok(await send(body(e, source_app="pracworkos", release=None), key=WORKOS_KEY), 202)  # drafted from pracworkos's request
    wrong_party = body(e)
    wrong_party["party_id"] = str(uuid.uuid4())
    mismatch = await send(wrong_party)
    assert mismatch.status_code == 409 and mismatch.json()["error"]["code"] == "release_mismatch"
    [item] = await listed(e["id"])
    assert item["release"]["status"] == "skipped" and item["release"]["skip_reason"] == "release_mismatch" and item["invoice_status"] == "draft"
    e2 = hub.add_engagement(ctx["party_id"])
    await ok(await send(body(e2, source_app="pracworkos", release=None), key=WORKOS_KEY), 202)
    r = await ok(await send(body(e2)), 200)  # right party, but the invoice is pracworkos's
    assert r["release"]["status"] == "skipped" and r["release"]["skip_reason"] == "other_source" and r["invoice_status"] == "draft"


async def test_quoted_amount_difference_is_noted_and_maker_is_required(ctx, hub):
    e = hub.add_engagement(ctx["party_id"])  # fee 5000 + 18% GST = 5900
    r = await ok(await send(body(e, release={**RELEASE, "quoted_amount": "5000.00"})), 202)
    assert r["released"] is True and "Quoted at the counter 5000.00, invoice total 5900.00" in r["release"]["amount_note"]
    async with SessionLocal() as s:
        acts = (await s.scalars(select(BillingActivity).where(BillingActivity.document_id == r["invoice_id"]))).all()
        assert any("Quoted at the counter 5000.00" in (a.detail or "") for a in acts)
        ev = await s.scalar(select(ApprovalAuditEvent).where(ApprovalAuditEvent.entity_id == r["invoice_id"], ApprovalAuditEvent.action == "approval.approved"))
        assert ev.metadata_json["quoted_amount"] == "5000.00" and ev.metadata_json["amount_note"]
    e2 = hub.add_engagement(ctx["party_id"])
    exact = await ok(await send(body(e2, release={**RELEASE, "quoted_amount": "5900.00"})), 202)
    assert exact["released"] is True and exact["release"]["amount_note"] is None
    e3 = hub.add_engagement(ctx["party_id"])
    assert (await send(body(e3, release={k: v for k, v in RELEASE.items() if k != "maker"}))).status_code == 422
    same = await send(body(e3, release={**RELEASE, "maker": {"user_id": " PA-LEAD ", "name": "Lead again"}}))
    assert same.status_code == 403 and same.json()["error"]["code"] == "self_approval_forbidden"


async def test_release_left_approved_is_retried_by_the_worker(ctx, hub):
    from app.integrations.engagements.release import retry_releases
    from app.modules.billing import invoicing_service

    e = hub.add_engagement(ctx["party_id"])
    real = invoicing_service.filed_periods

    async def filed(session, legal_entity_id):
        return {date.today().strftime("%Y-%m")}

    invoicing_service.filed_periods = filed
    try:
        r = await ok(await send(body(e)), 202)
    finally:
        invoicing_service.filed_periods = real
    assert r["release"]["status"] == "approved" and r["invoice_status"] == "approved"
    async with SessionLocal() as s:
        res = await retry_releases(s)
    assert res["issued"] >= 1
    [item] = await listed(e["id"])
    assert item["released"] is True and item["invoice_status"] == "posted"
    async with billing_staff(ctx, ctx["subject"]) as c:
        approval = (await c.get(f"/invoices/{r['invoice_id']}")).json()["approval"]
        assert approval["state"] == "approved" and approval["decided_by"] == "Asha (Team Lead) (in PracFrontDesk)"

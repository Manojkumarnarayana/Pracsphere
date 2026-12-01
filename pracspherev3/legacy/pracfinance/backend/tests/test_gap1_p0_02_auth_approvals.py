"""gap1 P0-02: header auth is development-only, approver ids come from the session, maker-checker answers 403, approval events are hash-chained and append-only.

Unit tests need no database. The API tests run the real app (authorization middleware included) against PostgreSQL and are skipped when it is unreachable;
point ``PRACFINANCE_DATABASE_URL`` at a throwaway database (docs/gap-implementation-1/P0-02/uat/docker-compose.uat.yml), never at the dev or live one.
"""
from __future__ import annotations

import uuid
from datetime import date

import httpx
import pytest
from sqlalchemy import select, text

from app.core.config import Settings, get_settings
from app.core.startup_checks import StartupRefused, header_mode_problem, verify_startup
from app.db.session import SessionLocal, engine
from app.main import app
from app.modules.security.models import (
    ApprovalAuditEvent, ApprovalRequest, RolePermission, SecurityPermission, SecurityRole, SecurityUser, UserRoleAssignment,
)
from app.platform.audit import approval_chain
from scripts.seed_billing_demo import bootstrap_entity

TODAY = date.today()
LINE = {"item_name": "Consulting", "hsn_sac": "998311", "unit": "LS", "quantity": "1", "unit_price": "10000", "tax_rate": "18"}


def settings(**kw) -> Settings:
    base = {"environment": "development", "auth_mode": "header", "auth_provider": "local", "bind_host": "127.0.0.1"}
    return Settings(**{**base, **kw})


# ------------------------------------------------------------------------------------------------ 1. header auth is development-only (unit)
def test_code_default_is_token(monkeypatch):
    monkeypatch.delenv("PRACFINANCE_AUTH_MODE", raising=False)
    assert Settings(_env_file=None).auth_mode == "token"


@pytest.mark.parametrize("overrides, refused", [
    ({}, False),                                          # development + loopback bind: allowed
    ({"bind_host": "::1"}, False),
    ({"environment": "production"}, True),
    ({"environment": "staging"}, True),
    ({"environment": "test"}, True),
    ({"bind_host": ""}, True),                            # bind address unknown = refused
    ({"bind_host": "0.0.0.0"}, True),
    ({"bind_host": "10.0.0.5"}, True),
    ({"auth_mode": "token", "environment": "production", "bind_host": "0.0.0.0"}, False),
    ({"auth_provider": "pracauth", "environment": "staging", "bind_host": "0.0.0.0"}, False),  # pracauth refuses the header anyway
])
def test_header_mode_needs_development_and_loopback(overrides, refused):
    assert (header_mode_problem(settings(**overrides)) is not None) is refused


async def test_startup_refuses_header_mode_on_a_public_bind():
    with pytest.raises(StartupRefused) as raised:
        await verify_startup(settings(bind_host="0.0.0.0"))
    assert "127.0.0.1" in str(raised.value)
    with pytest.raises(StartupRefused):
        await verify_startup(settings(environment="staging"))


# ------------------------------------------------------------------------------------------------ API helpers
async def _db_available() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("select 1 from approval_audit_events limit 1"))
        return True
    except Exception:
        return False


@pytest.fixture
async def db():
    await engine.dispose()  # asyncpg connections belong to the loop that made them
    if not await _db_available():
        pytest.skip("PostgreSQL with migration 188 is not available")
    yield
    await engine.dispose()


async def _grant(session, user_id: str, organisation_id: str, codes: list[str]) -> None:
    role = SecurityRole(organisation_id=organisation_id, code=f"p002-{uuid.uuid4().hex[:8]}", name="P0-02 test role", active=True)
    session.add(role)
    await session.flush()
    for code in codes:
        perm = await session.scalar(select(SecurityPermission).where(SecurityPermission.code == code))
        if perm is None:
            perm = SecurityPermission(code=code, name=code)
            session.add(perm)
            await session.flush()
        session.add(RolePermission(role_id=role.id, permission_id=perm.id))
    session.add(UserRoleAssignment(user_id=user_id, role_id=role.id, legal_entity_id=None, active=True))


@pytest.fixture
async def ctx(db):
    """An organisation with a preparer (maker) and an approver (checker); both may approve invoices and administer security."""
    subject = f"p002-maker-{uuid.uuid4().hex[:8]}"
    async with SessionLocal() as s:
        data = await bootstrap_entity(s, org_name=f"UAT-GAP1-P0-02 Org {subject}", subject=subject, display_name="UAT Preparer")
    async with SessionLocal() as s:
        checker = SecurityUser(organisation_id=data["organisation_id"], external_subject=subject.replace("maker", "checker"), display_name="UAT Approver",
                               email=None, active=True)
        s.add(checker)
        await s.flush()
        codes = ["billing.view", "billing.manage", "billing.post", "billing.approve", "security.admin", "payables.view", "payables.manage", "payables.approve"]
        await _grant(s, data["user_id"], data["organisation_id"], codes)
        await _grant(s, checker.id, data["organisation_id"], codes)
        await s.commit()
        data["checker_subject"], data["checker_id"] = checker.external_subject, checker.id
    return data


def client(ctx, subject: str, *, peer: str = "127.0.0.1", base: str = "billing", entity: bool = True) -> httpx.AsyncClient:
    headers = {"X-User-Subject": subject, "X-Organisation-Id": ctx["organisation_id"]}
    if entity:
        headers["X-Legal-Entity-Id"] = ctx["legal_entity_id"]
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(peer, 50000)), base_url=f"http://test/api/v1/{base}", headers=headers)


async def ok(resp: httpx.Response, status: int = 200):
    assert resp.status_code == status, f"{resp.request.method} {resp.request.url} -> {resp.status_code}: {resp.text}"
    return resp.json()


def code(resp: httpx.Response) -> str:
    return resp.json()["error"]["code"]


async def _draft_invoice(ctx, number_hint: str = "") -> dict:
    async with client(ctx, ctx["subject"]) as c:
        cust = await ok(await c.post("/customers", json={"organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"],
                                                          "name": f"UAT-GAP1-P0-02 Customer {uuid.uuid4().hex[:6]}{number_hint}", "billing_address": "Synthetic address",
                                                          "city": "Hyderabad", "state_code": "36", "pincode": "500001", "credit_terms_days": 30,
                                                          "gst_registration_type": "unregistered"}), 201)
        return await ok(await c.post("/invoices", json={"organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"], "customer_id": cust["id"],
                                                         "invoice_date": str(TODAY), "lines": [LINE]}), 201)


async def _events(entity_id: str) -> list[ApprovalAuditEvent]:
    async with SessionLocal() as s:
        return list((await s.scalars(select(ApprovalAuditEvent).where(ApprovalAuditEvent.entity_id == entity_id).order_by(ApprovalAuditEvent.chain_seq))).all())


# ------------------------------------------------------------------------------------------------ 2. header identities refused outside a developer's machine
async def test_production_rejects_a_request_with_only_x_user_headers(ctx, monkeypatch):
    monkeypatch.setenv("PRACFINANCE_ENVIRONMENT", "production")
    monkeypatch.setenv("PRACFINANCE_AUTH_MODE", "token")
    get_settings.cache_clear()
    try:
        async with client(ctx, ctx["subject"]) as c:
            resp = await c.get("/invoices", params={"legal_entity_id": ctx["legal_entity_id"]})
        assert resp.status_code == 401 and code(resp) == "header_auth_disabled"
        # even a process that somehow runs header mode in production refuses the header (defence in depth)
        monkeypatch.setenv("PRACFINANCE_AUTH_MODE", "header")
        get_settings.cache_clear()
        async with client(ctx, ctx["subject"]) as c:
            resp = await c.get("/invoices", params={"legal_entity_id": ctx["legal_entity_id"]})
        assert resp.status_code == 401 and code(resp) == "header_auth_disabled"
    finally:
        get_settings.cache_clear()


async def test_header_identity_from_a_remote_peer_is_refused(ctx):
    async with client(ctx, ctx["subject"], peer="10.20.30.40") as c:
        resp = await c.get("/invoices", params={"legal_entity_id": ctx["legal_entity_id"]})
    assert resp.status_code == 401 and code(resp) == "header_auth_remote"
    async with client(ctx, ctx["subject"]) as c:  # the same request from this machine
        await ok(await c.get("/invoices", params={"legal_entity_id": ctx["legal_entity_id"]}))


# ------------------------------------------------------------------------------------------------ 3. invoice maker-checker + audit chain
async def test_invoice_preparer_cannot_approve_second_user_can_and_both_are_audited(ctx):
    inv = await _draft_invoice(ctx)
    async with client(ctx, ctx["subject"]) as maker, client(ctx, ctx["checker_subject"]) as checker:
        submitted = await ok(await maker.post(f"/invoices/{inv['id']}/submit", json={"note": "Please check"}))
        assert submitted["display_status"] == "submitted" and submitted["approval"]["state"] == "pending"
        assert submitted["approval"]["can_decide"] is False and "maker-checker" in submitted["approval"]["decide_block_reason"]

        locked = await maker.post(f"/invoices/{inv['id']}/issue", json={})
        assert locked.status_code == 409 and "waiting for approval" in locked.text, "issue is locked while a reviewer has not decided"

        # the preparer tries to approve, naming the checker in the body: refused, 403 with the reason
        selfish = await maker.post(f"/invoices/{inv['id']}/approve", json={"decided_by_user_id": ctx["checker_id"], "approved_by": "UAT Approver"})
        assert selfish.status_code == 403 and code(selfish) == "self_approval_forbidden"
        assert "reviewer other than the preparer" in selfish.json()["error"]["details"]["message"]

        seen_by_checker = await ok(await checker.get(f"/invoices/{inv['id']}"))
        assert seen_by_checker["approval"]["can_decide"] is True

        # the checker approves, naming the preparer in the body: recorded as the checker
        approved = await ok(await checker.post(f"/invoices/{inv['id']}/approve", json={"approved_by": "UAT Preparer", "decided_by_user_id": ctx["user_id"]}))
        assert approved["status"] == "approved" and approved["display_status"] == "approved"
        assert approved["approval"]["decided_by"] == "UAT Approver" and approved["approval"]["prepared_by"] == "UAT Preparer"

        issued = await ok(await maker.post(f"/invoices/{inv['id']}/issue", json={}))
        assert issued["status"] == "posted" and issued["journal_id"]

    async with SessionLocal() as s:
        request = await s.scalar(select(ApprovalRequest).where(ApprovalRequest.resource_id == inv["id"]))
        assert request.requested_by_user_id == ctx["user_id"] and request.decided_by_user_id == ctx["checker_id"]
    events = await _events(inv["id"])
    summary = [(e.action, e.outcome, e.actor_user_id) for e in events]
    assert ("approval.requested", "success", ctx["user_id"]) in summary
    assert ("approval.decide", "denied", ctx["user_id"]) in summary, "the preparer's attempt is kept although the request rolled back"
    assert ("approval.approved", "success", ctx["checker_id"]) in summary
    approved_event = next(e for e in events if e.action == "approval.approved")
    assert approved_event.before_hash and approved_event.after_hash and approved_event.before_hash != approved_event.after_hash
    async with SessionLocal() as s:
        assert (await approval_chain.verify_chain(s, ctx["organisation_id"]))["ok"] is True
    assert [e["actor"] for e in approved["approval"]["events"]][:2] == ["UAT Preparer", "UAT Preparer"]


async def test_invoice_reject_needs_reason_and_returns_an_editable_draft(ctx):
    inv = await _draft_invoice(ctx, "-r")
    async with client(ctx, ctx["subject"]) as maker, client(ctx, ctx["checker_subject"]) as checker:
        await ok(await maker.post(f"/invoices/{inv['id']}/submit", json={}))
        edit = await maker.put(f"/invoices/{inv['id']}", json={"organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"],
                                                               "customer_id": inv["customer_id"], "invoice_date": str(TODAY), "lines": [LINE]})
        assert edit.status_code == 409 and "waiting for approval" in edit.text
        assert (await checker.post(f"/invoices/{inv['id']}/reject", json={})).status_code == 409, "a rejection needs a reason"
        rejected = await ok(await checker.post(f"/invoices/{inv['id']}/reject", json={"note": "Wrong rate"}))
        assert rejected["status"] == "draft" and rejected["approval"]["state"] == "rejected" and rejected["approval"]["can_submit"] is True


async def test_approve_needs_billing_approve(ctx):
    inv = await _draft_invoice(ctx, "-p")
    async with SessionLocal() as s:
        member = SecurityUser(organisation_id=ctx["organisation_id"], external_subject=f"p002-member-{uuid.uuid4().hex[:6]}", display_name="UAT Member", active=True)
        s.add(member)
        await s.flush()
        await _grant(s, member.id, ctx["organisation_id"], ["billing.view", "billing.manage"])
        await s.commit()
    async with client(ctx, ctx["subject"]) as maker, client(ctx, member.external_subject) as other:
        await ok(await maker.post(f"/invoices/{inv['id']}/submit", json={}))
        denied = await other.post(f"/invoices/{inv['id']}/approve", json={})
        assert denied.status_code == 403 and code(denied) == "permission_denied"


# ------------------------------------------------------------------------------------------------ 4. security approval routes: actor from the session
async def test_security_approval_routes_ignore_body_actor_ids(ctx):
    org = ctx["organisation_id"]
    async with client(ctx, ctx["subject"], base="security", entity=False) as maker, client(ctx, ctx["checker_subject"], base="security", entity=False) as checker:
        policy = await ok(await maker.post("/approval-policies", json={"organisation_id": org, "code": f"p002-{uuid.uuid4().hex[:6]}", "name": "P0-02 test",
                                                                         "resource_type": "p002.thing", "action": "approve", "required_permission_code": "billing.approve"}), 201)
        # the body names the checker as requester; the request is the maker's
        req = await ok(await maker.post("/approval-requests", json={"organisation_id": org, "policy_id": policy["id"], "resource_type": "p002.thing",
                                                                      "resource_id": "UAT-GAP1-P0-02-THING", "requested_by_user_id": ctx["checker_id"]}), 201)
        assert req["requested_by_user_id"] == ctx["user_id"]
        # the maker decides, naming the checker as decider: still the maker, so refused
        selfish = await maker.post(f"/approval-requests/{req['id']}/decision", json={"decided_by_user_id": ctx["checker_id"], "approve": True})
        assert selfish.status_code == 403 and code(selfish) == "self_approval_forbidden"
        # the checker decides, naming the maker: recorded as the checker
        decided = await ok(await checker.post(f"/approval-requests/{req['id']}/decision", json={"decided_by_user_id": ctx["user_id"], "approve": True}))
        assert decided["decided_by_user_id"] == ctx["checker_id"] and decided["status"] == "approved"
        audit = await ok(await checker.get("/approval-audit", params={"organisation_id": org, "entity_id": "UAT-GAP1-P0-02-THING"}))
        assert {(a["action"], a["outcome"]) for a in audit} == {("approval.requested", "success"), ("approval.decide", "denied"), ("approval.approved", "success")}
        assert (await ok(await checker.get("/approval-audit/verify", params={"organisation_id": org})))["ok"] is True


# ------------------------------------------------------------------------------------------------ 5. the audit table is append-only and the chain detects tampering
async def test_approval_audit_is_append_only(ctx):
    async with SessionLocal() as s:
        row = await approval_chain.record(s, organisation_id=ctx["organisation_id"], legal_entity_id=None, actor_user_id=ctx["user_id"], action="approval.requested",
                                          entity_type="p002.thing", entity_id="UAT-GAP1-P0-02-APPEND", after={"status": "pending"})
        await s.commit()
        row_id = row.id
    for statement in ("UPDATE approval_audit_events SET reason = 'x' WHERE id = :id", "DELETE FROM approval_audit_events WHERE id = :id"):
        async with SessionLocal() as s:
            with pytest.raises(Exception) as raised:
                await s.execute(text(statement), {"id": row_id})
            assert "append-only" in str(raised.value)
            await s.rollback()


def test_chain_hash_detects_a_changed_field():
    row = ApprovalAuditEvent(organisation_id="o", legal_entity_id=None, chain_seq=1, actor_user_id="u1", action="approval.approved", outcome="success", entity_type="t",
                             entity_id="e", approval_request_id=None, reason=None, before_hash=None, after_hash=None, metadata_json={},
                             occurred_at=__import__("datetime").datetime(2026, 11, 4, tzinfo=__import__("datetime").timezone.utc))
    original = approval_chain.compute_row_hash(approval_chain.GENESIS, row)
    row.actor_user_id = "u2"
    assert approval_chain.compute_row_hash(approval_chain.GENESIS, row) != original


# ------------------------------------------------------------------------------------------------ 6. body approver fields are optional and ignored
def test_body_approver_fields_are_optional():
    from app.modules.expenses.schemas import ExpenseApproval
    from app.modules.payables.schemas import BillApproval
    from app.modules.plan.schemas import PlanApproval
    from app.modules.security.schemas import ApprovalDecision

    assert BillApproval().approved_by is None and PlanApproval().approved_by is None and ExpenseApproval().approved_by is None
    assert ApprovalDecision(approve=True).decided_by_user_id is None

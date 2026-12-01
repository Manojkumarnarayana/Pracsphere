"""gap1 P2-08: GET /api/party-360/{party_id} for PracHub's client 360 (contract "Party 360 feed (gap1 P2-08)").

Same harness as test_mcp_tools.py: in-memory SQLite with the real app and its real identity and permission checks
(header mode identity); only the database session is overridden."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

pytest.importorskip("aiosqlite")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.accounting.models import LegalEntity, Organisation  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.billing.models import Customer, DocumentStatus, Invoice  # noqa: E402
from app.modules.security.models import (  # noqa: E402
    RolePermission, SecurityPermission, SecurityRole, SecurityUser, UserRoleAssignment)

TODAY = date.today()
PARTY = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def fin(monkeypatch):
    import asyncio

    monkeypatch.setattr(get_settings(), "auth_mode", "header")
    engine = create_async_engine("sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def seed():
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.create_all)
        async with sessions() as db:
            o1, o2 = Organisation(name="UAT Firm"), Organisation(name="Other firm")
            db.add_all([o1, o2]); await db.flush()
            le1 = LegalEntity(organisation_id=o1.id, code="UF1", name="UAT Firm LLP", functional_currency="INR")
            le2 = LegalEntity(organisation_id=o1.id, code="UF2", name="UAT Consulting", functional_currency="INR")
            lex = LegalEntity(organisation_id=o2.id, code="OTH", name="Other Co", functional_currency="INR")
            db.add_all([le1, le2, lex]); await db.flush()
            perm = SecurityPermission(code="billing.view", name="Billing view")
            role = SecurityRole(organisation_id=o1.id, code="viewer", name="Viewer")
            db.add_all([perm, role]); await db.flush()
            db.add(RolePermission(role_id=role.id, permission_id=perm.id))
            users = {}
            for key, org in (("sai", o1), ("ravi", o1), ("nobody", o1), ("outsider", o2)):
                u = SecurityUser(organisation_id=org.id, external_subject=key, display_name=key.title())
                db.add(u); await db.flush(); users[key] = u
            db.add(UserRoleAssignment(user_id=users["sai"].id, role_id=role.id, legal_entity_id=None))     # whole organisation
            db.add(UserRoleAssignment(user_id=users["ravi"].id, role_id=role.id, legal_entity_id=le2.id))  # UAT Consulting only
            c1 = Customer(organisation_id=o1.id, legal_entity_id=le1.id, code="C1", name="UAT-GAP1-P2-08 Omega", party_id=PARTY,
                          pan="AABCO1234F")
            c2 = Customer(organisation_id=o1.id, legal_entity_id=le2.id, code="C2", name="UAT-GAP1-P2-08 Omega", party_id=PARTY)
            other = Customer(organisation_id=o1.id, legal_entity_id=le1.id, code="C3", name="Someone else")
            alien = Customer(organisation_id=o2.id, legal_entity_id=lex.id, code="X", name="Alien", party_id=PARTY)
            db.add_all([c1, c2, other, alien]); await db.flush()

            def inv(cust, num, due_in, total, bal, status):
                return Invoice(organisation_id=cust.organisation_id, legal_entity_id=cust.legal_entity_id, customer_id=cust.id,
                               number=num, invoice_date=TODAY - timedelta(days=30), due_date=TODAY + timedelta(days=due_in),
                               currency="INR", receivable_account_id="acc-ar", revenue_account_id="acc-rev",
                               subtotal=Decimal(total), tax_total=Decimal(0), total=Decimal(total), balance_due=Decimal(bal),
                               status=status)
            db.add_all([inv(c1, "INV-1", -10, "40000", "40000", DocumentStatus.POSTED),          # overdue
                        inv(c1, "INV-2", 20, "10000", "2500", DocumentStatus.PARTIALLY_PAID),   # open, not due
                        inv(c1, "INV-3", 5, "9000", "0", DocumentStatus.PAID),
                        inv(c1, "INV-4", 5, "100", "100", DocumentStatus.VOID),                  # never shown
                        inv(c2, "INV-9", -1, "700", "700", DocumentStatus.POSTED),               # other company
                        inv(other, "INV-X", -1, "999", "999", DocumentStatus.POSTED),            # other party
                        inv(alien, "INV-A", -1, "555", "555", DocumentStatus.POSTED)])           # other firm
            await db.commit()

    asyncio.run(seed())

    async def override():
        async with sessions() as s:
            yield s

    app.dependency_overrides[get_session] = override
    http = TestClient(app)

    def get(who="sai", party=PARTY, **params):
        return http.get(f"/api/party-360/{party}", headers={"X-User-Subject": who} if who else {}, params=params)

    yield get, http
    app.dependency_overrides.pop(get_session, None)
    asyncio.run(engine.dispose())


def test_manifest_declares_feed(fin):
    _, http = fin
    assert http.get("/api/manifest").json()["party_360"] == {"url": "/api/party-360/{party_id}", "sections": ["invoices"]}


def test_invoices_and_outstanding_for_the_party(fin):
    get, _ = fin
    r = get()
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["app_key"] == "pracfinance" and body["party_id"] == PARTY
    sec = body["sections"][0]
    assert sec["key"] == "invoices"
    nums = [i["title"] for i in sec["items"]]
    assert nums[:3] == ["INV-1", "INV-9", "INV-2"]  # open first, oldest due first
    assert set(nums) == {"INV-1", "INV-2", "INV-3", "INV-9"}  # never void, other parties or the other firm
    assert sec["totals"]["outstanding"] == "43200.00" and sec["totals"]["overdue"] == "40700.00"
    assert sec["totals"]["open_invoices"] == 3 and sec["totals"]["hidden_companies"] == 0
    first = sec["items"][0]
    assert first["status"] == "overdue" and first["amount"] == "40000.00" and first["url"].startswith("/billing/#/invoices/")
    assert "AABCO1234F" not in r.text and "acc-" not in r.text


def test_company_permission_filters_and_counts_hidden(fin):
    get, _ = fin
    sec = get("ravi").json()["sections"][0]
    assert [i["title"] for i in sec["items"]] == ["INV-9"] and sec["totals"]["hidden_companies"] == 1
    assert sec["totals"]["outstanding"] == "700.00"
    none = get("nobody").json()["sections"][0]
    assert none["items"] == [] and none["totals"]["hidden_companies"] == 2
    alien = get("outsider").json()["sections"][0]  # the other firm: its own company only, and no billing.view there
    assert alien["items"] == [] and alien["totals"]["hidden_companies"] == 1


def test_auth_and_limit(fin, monkeypatch):
    get, _ = fin
    assert get(who=None).status_code == 401
    assert get(who="ghost").status_code == 401
    assert get(limit=1).json()["sections"][0]["truncated"] is True
    assert get(limit=51).status_code == 422
    assert get(party="no-such-party").json()["sections"][0]["items"] == []
    monkeypatch.setattr(get_settings(), "auth_mode", "token")
    assert get().status_code == 401  # header identity is refused outside header mode

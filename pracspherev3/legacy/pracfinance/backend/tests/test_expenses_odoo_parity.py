"""PracExpenses: the Odoo Expenses feature set (2026-11-16, studied on Odoo 20 Expenses with test data).

Same harness as test_party_360_p208.py: in-memory SQLite with the real app and its real identity and permission checks (header mode identity);
the request session and the middleware's own sessions use that database. Covers categories (defaults, mileage, GST included, limits), employees with approvers, settings,
claim create / edit / submit / approve / refuse / reset / split, posting with input GST, company-card expenses and the people list."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

pytest.importorskip("aiosqlite")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.accounting.models import Account, AccountType, LegalEntity, Organisation, Period  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.expenses.service import included_tax  # noqa: E402
from app.modules.security.models import (  # noqa: E402
    RolePermission, SecurityPermission, SecurityRole, SecurityUser, UserRoleAssignment)

TODAY = date.today().isoformat()
PERMS = ("expenses.view", "expenses.manage", "expenses.approve", "expenses.post")


@pytest.fixture
def fx(monkeypatch):
    import asyncio

    monkeypatch.setattr(get_settings(), "auth_mode", "header")
    engine = create_async_engine("sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    ids: dict[str, str] = {}
    # The permission middleware, request history and the approval audit open their own sessions: point them at this database as well.
    for target in ("app.core.authorization_enforcement.SessionLocal", "app.core.request_history.SessionLocal",
                   "app.db.session.SessionLocal"):
        monkeypatch.setattr(target, sessions)

    async def seed():
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.create_all)
            await c.exec_driver_sql("ALTER TABLE legal_entities ADD COLUMN books_system varchar(20)")  # migration 192 column read with raw SQL by the ledger
        async with sessions() as db:
            org = Organisation(name="SV and Associates")
            db.add(org); await db.flush()
            le = LegalEntity(organisation_id=org.id, code="SVA", name="SV and Associates", functional_currency="INR")
            db.add(le); await db.flush()
            today = date.today()
            db.add(Period(legal_entity_id=le.id, name="This month", start_date=today.replace(day=1), end_date=today.replace(day=28) if today.month == 2 else today.replace(day=30) if today.day <= 30 else today))
            perms = [SecurityPermission(code=p, name=p) for p in PERMS]
            role = SecurityRole(organisation_id=org.id, code="exp", name="Expenses")
            db.add_all([*perms, role]); await db.flush()
            db.add_all([RolePermission(role_id=role.id, permission_id=p.id) for p in perms])
            for key in ("sai", "lakshmi", "ravi"):
                u = SecurityUser(organisation_id=org.id, external_subject=key, display_name=key.title())
                db.add(u); await db.flush(); ids[key] = u.id
                db.add(UserRoleAssignment(user_id=u.id, role_id=role.id, legal_entity_id=None))
            normal = {AccountType.ASSET: "debit", AccountType.EXPENSE: "debit", AccountType.LIABILITY: "credit"}
            for key, code, name, kind in (("meals", "5100", "Staff welfare", AccountType.EXPENSE), ("travel", "5200", "Travelling", AccountType.EXPENSE),
                                          ("payable", "2100", "Employee payable", AccountType.LIABILITY), ("card", "2150", "Company card", AccountType.LIABILITY),
                                          ("itc", "1300", "Input GST", AccountType.ASSET), ("bank", "1100", "HDFC", AccountType.ASSET)):
                a = Account(legal_entity_id=le.id, code=code, name=name, account_type=kind, normal_balance=normal[kind])
                db.add(a); await db.flush(); ids[key] = a.id
            ids["org"], ids["le"] = org.id, le.id
            await db.commit()

    asyncio.run(seed())

    async def override():
        async with sessions() as s:
            yield s

    app.dependency_overrides[get_session] = override
    http = TestClient(app)

    def call(method, path, who="sai", **kw):
        headers = {"X-User-Subject": who, "X-Organisation-Id": ids["org"], "X-Legal-Entity-Id": ids["le"]}
        return http.request(method, "/api/v1/expenses" + path, headers=headers, **kw)

    def run(coro):
        return asyncio.run(coro)

    yield call, ids, sessions, run
    app.dependency_overrides.pop(get_session, None)
    asyncio.run(engine.dispose())


def _setup(call, ids, itc=True):
    r = call("PUT", "/settings", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "payable_account_id": ids["payable"],
                                       "company_card_account_id": ids["card"]})
    assert r.status_code == 200, r.text
    r = call("POST", "/categories/defaults", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "expense_account_id": ids["meals"],
                                                   "input_tax_account_id": ids["itc"] if itc else None, "mileage_rate": "10"})
    assert r.status_code == 200, r.text
    cats = {c["code"]: c for c in r.json()}
    r = call("POST", "/employees", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "name": "Lakshmi Prasanna",
                                         "user_id": ids["lakshmi"], "approver_user_id": ids["sai"]})
    assert r.status_code == 201, r.text
    return cats, r.json()


def _claim(call, ids, employee, category, who="lakshmi", **line):
    body = {"organisation_id": ids["org"], "legal_entity_id": ids["le"], "currency": "inr", "claim_date": TODAY, "employee_id": employee["id"],
            "payment_mode": line.pop("payment_mode", "own_account"),
            "lines": [{"expense_date": TODAY, "description": line.pop("description", "Client lunch - Paradise"), "category_id": category["id"],
                       "receipt_reference": "bill-1", **line}]}
    return call("POST", "/claims", who=who, json=body)


def test_included_tax():
    assert included_tax(Decimal("2360"), Decimal("18")) == Decimal("360.00")
    assert included_tax(Decimal("1050"), Decimal("5")) == Decimal("50.00")
    assert included_tax(Decimal("100"), Decimal("0")) == Decimal("0")


def test_defaults_settings_and_people(fx):
    call, ids, *_ = fx
    cats, emp = _setup(call, ids)
    assert set(cats) == {"COMM", "EXP_GEN", "FOOD", "GIFT", "MIL", "TRANS_ACC"}
    assert cats["MIL"]["unit"] == "km" and Decimal(cats["MIL"]["default_unit_cost"]) == 10
    again = call("POST", "/categories/defaults", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "expense_account_id": ids["meals"]})
    assert len(again.json()) == 6  # re-running adds nothing
    dup = call("POST", "/categories", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "code": "food", "name": "Food",
                                            "expense_account_id": ids["meals"]})
    assert dup.status_code == 409 and "already used" in dup.text
    bad = call("POST", "/categories", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "code": "X", "name": "X",
                                            "expense_account_id": ids["payable"]})
    assert bad.status_code == 409 and "expense account" in bad.text
    assert call("GET", "/settings", params={"legal_entity_id": ids["le"]}).json()["company_card_account_id"] == ids["card"]
    people = call("GET", "/people", params={"legal_entity_id": ids["le"]}).json()
    assert people["me"]["id"] == ids["sai"] and {u["display_name"] for u in people["users"]} == {"Sai", "Lakshmi", "Ravi"}
    assert emp["approver_user_id"] == ids["sai"]


def test_gst_mileage_and_limit(fx):
    call, ids, *_ = fx
    cats, emp = _setup(call, ids)
    r = _claim(call, ids, emp, cats["FOOD"], amount="2360", tax_rate="18")
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["claimant_id"] == "Lakshmi Prasanna" and c["approver_user_id"] == ids["sai"] and c["title"] == "Client lunch - Paradise"
    line = c["lines"][0]
    assert Decimal(line["tax_amount"]) == 360 and line["expense_account_id"] == ids["meals"] and line["category"] == "Meals"
    assert c["payable_account_id"] == ids["payable"] and not c["policy_flagged"]
    km = _claim(call, ids, emp, cats["MIL"], description="Site visit Shamshabad", quantity="64", unit_cost="10").json()
    assert Decimal(km["total"]) == 640 and Decimal(km["lines"][0]["quantity"]) == 64
    gift = cats["GIFT"]
    upd = call("PUT", f"/categories/{gift['id']}", json={**{k: gift[k] for k in ("code", "name", "unit", "expense_account_id")}, "limit_amount": "2000"})
    assert upd.status_code == 200, upd.text
    over = _claim(call, ids, emp, gift, description="Diwali hampers", amount="5000").json()
    assert over["policy_flagged"] and over["lines"][0]["policy_flag"] == "over_limit"


def test_submit_approve_post_with_input_gst_and_company_card(fx, monkeypatch):
    """The ledger engine itself runs on PostgreSQL only (ANY(), raw SQL), so here the journal the claim hands to it is captured;
    the real posting is covered on PostgreSQL by the UAT run noted in docs/architecture/EXPENSES-ODOO-PARITY.md."""
    call, ids, *_ = fx
    sent = []

    async def fake_post_journal(session, payload, key, lineage=None):
        sent.append(payload)

        class J:
            id = f"journal-{len(sent)}"
        return J()

    monkeypatch.setattr("app.modules.expenses.service.post_journal", fake_post_journal)
    cats, emp = _setup(call, ids)
    c = _claim(call, ids, emp, cats["FOOD"], amount="2360", tax_rate="18").json()
    s = call("POST", f"/claims/{c['id']}/submit", who="lakshmi").json()
    assert s["status"] == "submitted" and s["submitted_at"]
    assert call("POST", f"/claims/{c['id']}/approve", who="lakshmi", json={}).status_code == 403  # maker-checker
    a = call("POST", f"/claims/{c['id']}/approve", json={})
    assert a.status_code == 200 and a.json()["status"] == "approved", a.text
    p = call("POST", f"/claims/{c['id']}/post")
    assert p.status_code == 200, p.text
    assert p.json()["status"] == "posted" and p.json()["journal_id"] == "journal-1"
    got = {(line.account_id, line.debit, line.credit) for line in sent[0].lines}
    assert got == {(ids["meals"], Decimal("2000.00"), Decimal("0")), (ids["itc"], Decimal("360.00"), Decimal("0")),
                   (ids["payable"], Decimal("0"), Decimal("2360"))}

    card = _claim(call, ids, emp, cats["COMM"], description="Airtel postpaid", amount="1180", tax_rate="18", payment_mode="company_account").json()
    assert card["payable_account_id"] == ids["card"]
    call("POST", f"/claims/{card['id']}/submit", who="lakshmi")
    call("POST", f"/claims/{card['id']}/approve", json={})
    posted = call("POST", f"/claims/{card['id']}/post").json()
    assert posted["status"] == "reimbursed" and posted["reimbursed_source_type"] == "company_card"
    assert (ids["card"], Decimal("0"), Decimal("1180")) in {(line.account_id, line.debit, line.credit) for line in sent[1].lines}
    r = call("POST", f"/claims/{card['id']}/reimburse", json={"source_type": "bank.transaction", "source_id": "x", "settlement_account_id": ids["bank"],
                                                               "reimbursement_date": TODAY})
    assert r.status_code == 200 and r.json()["status"] == "reimbursed"  # already paid: nothing more happens


def test_refuse_reset_edit(fx):
    call, ids, *_ = fx
    cats, emp = _setup(call, ids)
    c = _claim(call, ids, emp, cats["GIFT"], description="Gift hampers", amount="5000").json()
    call("POST", f"/claims/{c['id']}/submit", who="lakshmi")
    assert call("POST", f"/claims/{c['id']}/refuse", who="lakshmi", json={"reason": "withdrawn"}).status_code == 403
    r = call("POST", f"/claims/{c['id']}/refuse", json={"reason": "Gifts above policy - needs MD approval"})
    assert r.status_code == 200 and r.json()["status"] == "rejected" and r.json()["refused_by"] == "Sai"
    assert call("PUT", f"/claims/{c['id']}", who="lakshmi", json={"claim_date": TODAY, "employee_id": emp["id"], "lines": c["lines"]}).status_code == 409
    back = call("POST", f"/claims/{c['id']}/reset", who="lakshmi").json()
    assert back["status"] == "draft" and back["refused_reason"] is None
    edit = call("PUT", f"/claims/{c['id']}", who="lakshmi", json={"claim_date": TODAY, "employee_id": emp["id"], "title": "Gift hampers (2)",
                                                                  "lines": [{"expense_date": TODAY, "description": "Hampers", "category_id": cats["GIFT"]["id"],
                                                                             "amount": "1500", "receipt_reference": "inv-9"}]})
    assert edit.status_code == 200, edit.text
    assert Decimal(edit.json()["total"]) == 1500 and edit.json()["title"] == "Gift hampers (2)"


def test_split(fx):
    call, ids, *_ = fx
    cats, emp = _setup(call, ids)
    c = _claim(call, ids, emp, cats["FOOD"], description="Team dinner + cab", amount="3000").json()
    call("POST", f"/claims/{c['id']}/submit", who="lakshmi")
    wrong = call("POST", f"/claims/{c['id']}/split", json={"parts": [{"amount": "1000"}, {"amount": "1000"}]})
    assert wrong.status_code == 409 and "add up" in wrong.text
    r = call("POST", f"/claims/{c['id']}/split", json={"parts": [{"amount": "2000", "tax_rate": "5"},
                                                                 {"amount": "1000", "category_id": cats["TRANS_ACC"]["id"], "description": "Cab"}]})
    assert r.status_code == 200, r.text
    first, second = r.json()
    assert first["id"] == c["id"] and Decimal(first["total"]) == 2000 and Decimal(first["lines"][0]["tax_amount"]) == Decimal("95.24")
    assert second["split_from_claim_id"] == c["id"] and second["status"] == "submitted" and second["lines"][0]["category"] == "Travel & Accommodation"
    assert second["title"] == "Cab" and Decimal(second["total"]) == 1000
    listed = call("GET", "/claims", params={"legal_entity_id": ids["le"]}).json()
    assert len(listed) == 2


def test_company_card_needs_setting(fx):
    call, ids, *_ = fx
    r = call("POST", "/categories/defaults", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "expense_account_id": ids["meals"]})
    cats = {c["code"]: c for c in r.json()}
    emp = call("POST", "/employees", json={"organisation_id": ids["org"], "legal_entity_id": ids["le"], "name": "Ravi Teja"}).json()
    r = _claim(call, ids, emp, cats["COMM"], amount="500", payment_mode="company_account")
    assert r.status_code == 409 and "company card account" in r.text
    r = _claim(call, ids, emp, cats["COMM"], amount="500")
    assert r.status_code == 409 and "payable" in r.text

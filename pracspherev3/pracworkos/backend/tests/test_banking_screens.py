"""Banking mock-screen module: route table, schemas, pure rules, stubbed services."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.banking_screens import router as banking_router
from app.modules.banking_screens import service
from app.modules.banking_screens.schemas import (
    ContactCreate,
    KycCreate,
    LoanCreate,
    NomineeCreate,
    PaymentCreate,
)
from app.shared.crud import ScopeRef
from app.shared.testing import TEST_USER_ID, TEST_WORKSPACE_ID, build_test_client


def _paths(router) -> set[tuple[str, str]]:
    return {
        (method, route.path)
        for route in router.routes
        for method in getattr(route, "methods", ())
    }


def test_route_table_has_every_new_screen_resource() -> None:
    paths: set[tuple[str, str]] = set()
    for router in banking_router.routers:
        paths |= _paths(router)
    base = "/banking/workspaces/{workspace_id}"
    for resource in (
        "loans",
        "payments",
        "upi-mandates",
        "kyc-records",
        "bank-requests",
        "nominees",
        "bank-alerts",
        "bank-contacts",
        "banking-settings",
        "bank-reports",
    ):
        assert ("GET", f"{base}/{resource}") in paths
        assert ("POST", f"{base}/{resource}") in paths
        assert ("GET", f"{base}/{resource}/{{record_id}}") in paths
        assert ("PATCH", f"{base}/{resource}/{{record_id}}") in paths
        assert ("DELETE", f"{base}/{resource}/{{record_id}}") in paths
    for extra in (
        ("GET", f"{base}/banking-overview/summary"),
        ("GET", f"{base}/loans/summary"),
        ("POST", f"{base}/loans/{{loan_id}}/pay-emi"),
        ("GET", f"{base}/payments/summary"),
        ("POST", f"{base}/payments/{{payment_id}}/complete"),
        ("GET", f"{base}/bank-alerts/summary"),
        ("POST", f"{base}/bank-alerts/{{alert_id}}/snooze"),
        ("POST", f"{base}/bank-alerts/{{alert_id}}/mark-done"),
        ("GET", f"{base}/bank-reports/insights"),
        ("POST", f"{base}/bank-reports/generate"),
    ):
        assert extra in paths


def test_no_collision_with_legacy_banking_paths() -> None:
    from app.modules.banking_workspace.router import router as legacy

    mine: set[tuple[str, str]] = set()
    for router in banking_router.routers:
        mine |= _paths(router)
    assert not (mine & _paths(legacy))


def test_permission_keys_follow_namespace_resource_action() -> None:
    for config in banking_router.CONFIGS:
        assert config.read_key == f"banking.{config.resource}.read"
        assert config.write_key == f"banking.{config.resource}.manage"
        assert config.workspace_types == ("BANKING",)


def test_summary_routes_win_over_record_id_routes() -> None:
    first = banking_router.routers[0]
    assert ("GET", "/banking/workspaces/{workspace_id}/loans/summary") in _paths(first)


def test_loan_create_validation() -> None:
    loan = LoanCreate(loan_name="Home", lender_name="HDFC", principal_amount=Decimal("5000000"))
    assert loan.outstanding_balance == loan.principal_amount
    with pytest.raises(ValidationError):
        LoanCreate(loan_name="x", lender_name="y", principal_amount=0)
    with pytest.raises(ValidationError):
        LoanCreate(
            loan_name="x",
            lender_name="y",
            principal_amount=100,
            outstanding_balance=200,
        )
    with pytest.raises(ValidationError):
        LoanCreate(loan_name="x", lender_name="y", principal_amount=1, loan_type="NOPE")


def test_payment_and_nominee_validation() -> None:
    with pytest.raises(ValidationError):
        PaymentCreate(payee_name="A", amount=-1, schedule_date=date.today())
    with pytest.raises(ValidationError):
        PaymentCreate(payee_name="A", amount=1, schedule_date=date.today(), currency="inr")
    with pytest.raises(ValidationError):
        NomineeCreate(nominee_name="A", linked_to="Acct", share_percent=150)
    with pytest.raises(ValidationError):
        ContactCreate(name="A", email="not-an-email")


def test_kyc_rejects_full_aadhaar_numbers() -> None:
    assert KycCreate(bank_name="HDFC", aadhaar_reference="XXXX-4587").aadhaar_reference
    with pytest.raises(ValidationError):
        KycCreate(bank_name="HDFC", aadhaar_reference="123456789012")


def test_add_period_clamps_month_end() -> None:
    assert service.add_period(date(2026, 1, 31), "MONTHLY") == date(2026, 2, 28)
    assert service.add_period(date(2026, 11, 30), "QUARTERLY") == date(2027, 2, 28)
    assert service.add_period(date(2026, 3, 1), "WEEKLY") == date(2026, 3, 8)
    assert service.add_period(date(2026, 3, 1), "ONCE") == date(2026, 3, 1)


def test_split_emi_interest_and_principal() -> None:
    interest, principal, outstanding = service.split_emi(
        Decimal("1200000"), Decimal("12"), Decimal("20000")
    )
    assert interest == Decimal("12000.00")
    assert principal == Decimal("8000.00")
    assert outstanding == Decimal("1192000.00")
    # final payment never drives the balance negative
    _i, _p, closed = service.split_emi(Decimal("100"), Decimal("0"), Decimal("500"))
    assert closed == Decimal("0.00")


def test_percent_change_and_helpers() -> None:
    assert service.percent_change(Decimal("120"), Decimal("100")) == 20.0
    assert service.percent_change(Decimal("1"), Decimal("0")) is None
    assert service.previous_months(date(2026, 2, 10), 3) == ["2025-12", "2026-01", "2026-02"]
    assert service.share_percent({"a": Decimal("1"), "b": Decimal("3")}) == {"a": 25.0, "b": 75.0}


def test_insights_are_derived_from_numbers() -> None:
    text = service.derive_insights(
        money_out=Decimal("118"),
        previous_money_out=Decimal("100"),
        upcoming_payments=[("Rent", Decimal("30000"), date(2026, 10, 12))],
        today=date(2026, 10, 8),
    )
    assert "18.0% higher" in text[0]
    assert "Rent" in text[1]
    assert service.derive_insights(
        money_out=Decimal("0"),
        previous_money_out=Decimal("0"),
        upcoming_payments=[],
        today=date(2026, 10, 8),
    )


# -- stubbed service tests ----------------------------------------------------
class _Result:
    def __init__(self, row) -> None:
        self._row = row

    def scalar_one_or_none(self):
        return self._row


class _Session:
    def __init__(self, row) -> None:
        self.row = row
        self.flushed = False

    @asynccontextmanager
    async def begin(self):
        yield

    async def execute(self, _statement):
        return _Result(self.row)

    async def flush(self):
        self.flushed = True

    def add(self, row):
        self.row = row


@pytest.fixture
def stub_authorize(monkeypatch):
    scope = SimpleNamespace(user_id=TEST_USER_ID, workspace_id=TEST_WORKSPACE_ID, organization_id=uuid4())

    async def fake_authorize(_session, _ref, _permission, **_kw):
        return scope

    async def fake_audit(*_a, **_kw):
        return None

    monkeypatch.setattr(service, "authorize", fake_authorize)
    monkeypatch.setattr(service, "record_audit_event", fake_audit)
    return scope


def _ref() -> ScopeRef:
    return ScopeRef(user_id=TEST_USER_ID, workspace_id=TEST_WORKSPACE_ID)


def _loan(**kw):
    base = dict(
        id=uuid4(),
        status="ACTIVE",
        outstanding_balance=Decimal("1200000"),
        interest_rate=Decimal("12"),
        emi_amount=Decimal("20000"),
        emi_frequency="MONTHLY",
        next_due_date=date(2026, 10, 5),
        version=1,
        updated_by_user_id=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_pay_emi_reduces_balance_and_rolls_due_date(stub_authorize) -> None:
    loan = _loan()
    session = _Session(loan)
    result = asyncio.run(service.pay_emi(session, _ref(), loan.id, None, None))
    assert result.outstanding_balance == Decimal("1192000.00")
    assert result.next_due_date == date(2026, 11, 5)
    assert result.version == 2 and session.flushed


def test_pay_emi_closes_loan_when_cleared(stub_authorize) -> None:
    loan = _loan(outstanding_balance=Decimal("5000"), interest_rate=Decimal("0"))
    result = asyncio.run(service.pay_emi(_Session(loan), _ref(), loan.id, Decimal("5000"), None))
    assert result.status == "CLOSED" and result.next_due_date is None


def test_pay_emi_rejects_closed_loan_and_missing_loan(stub_authorize) -> None:
    from app.core.problem_details import AppError

    closed = _loan(status="CLOSED")
    with pytest.raises(AppError) as exc:
        asyncio.run(service.pay_emi(_Session(closed), _ref(), closed.id, None, None))
    assert exc.value.status_code == 409
    with pytest.raises(AppError) as exc:
        asyncio.run(service.pay_emi(_Session(None), _ref(), uuid4(), None, None))
    assert exc.value.status_code == 404


def test_complete_payment_rolls_recurring_and_closes_once(stub_authorize) -> None:
    from app.core.problem_details import AppError

    recurring = SimpleNamespace(
        id=uuid4(), status="SCHEDULED", frequency="MONTHLY",
        schedule_date=date(2026, 10, 1), paid_on=None, version=1, updated_by_user_id=None,
    )
    out = asyncio.run(service.complete_payment(_Session(recurring), _ref(), recurring.id))
    assert out.schedule_date == date(2026, 11, 1) and out.status == "SCHEDULED" and out.paid_on

    once = SimpleNamespace(
        id=uuid4(), status="SCHEDULED", frequency="ONCE",
        schedule_date=date(2026, 10, 1), paid_on=None, version=1, updated_by_user_id=None,
    )
    assert asyncio.run(service.complete_payment(_Session(once), _ref(), once.id)).status == "COMPLETED"

    done = SimpleNamespace(
        id=uuid4(), status="COMPLETED", frequency="ONCE",
        schedule_date=date(2026, 10, 1), paid_on=None, version=1, updated_by_user_id=None,
    )
    with pytest.raises(AppError) as exc:
        asyncio.run(service.complete_payment(_Session(done), _ref(), done.id))
    assert exc.value.status_code == 409


def test_snooze_and_done_alert(stub_authorize) -> None:
    from app.core.problem_details import AppError

    alert = SimpleNamespace(
        id=uuid4(), status="UPCOMING", snoozed_until=None, version=1, updated_by_user_id=None
    )
    snoozed = asyncio.run(service.snooze_alert(_Session(alert), _ref(), alert.id, 3))
    assert snoozed.status == "SNOOZED" and snoozed.snoozed_until is not None
    done = asyncio.run(service.mark_alert_done(_Session(alert), _ref(), alert.id))
    assert done.status == "DONE" and done.snoozed_until is None
    with pytest.raises(AppError):
        asyncio.run(service.snooze_alert(_Session(alert), _ref(), alert.id, 1))


def test_pay_emi_route_validation_and_stubbed_dependency(monkeypatch) -> None:
    client = build_test_client(*banking_router.routers)
    url = f"/api/v1/banking/workspaces/{TEST_WORKSPACE_ID}/loans/{uuid4()}/pay-emi"
    assert client.post(url, json={"amount": -5}).status_code == 422
    resp = client.post(
        f"/api/v1/banking/workspaces/{TEST_WORKSPACE_ID}/bank-alerts/not-a-uuid/snooze",
        json={"days": 1},
    )
    assert resp.status_code == 422
    resp = client.post(
        f"/api/v1/banking/workspaces/{TEST_WORKSPACE_ID}/bank-alerts/{uuid4()}/snooze",
        json={"days": 0},
    )
    assert resp.status_code == 422
    resp = client.post(
        f"/api/v1/banking/workspaces/{TEST_WORKSPACE_ID}/loans",
        json={"loan_name": "", "lender_name": "x", "principal_amount": 1},
    )
    assert resp.status_code == 422


def test_overview_summary_carries_categories_and_transaction_category() -> None:
    from app.modules.banking_screens.schemas import OverviewSummary

    base = {
        "currency": "INR",
        "total_balance": "100.00",
        "money_in": "10.00",
        "money_out": "5.00",
        "money_in_change_percent": None,
        "money_out_change_percent": None,
        "upcoming_payments_total": "0",
        "upcoming_payments_count": 0,
        "accounts": [
            {
                "id": str(uuid4()),
                "institution_name": "HDFC Bank",
                "account_name": "Savings",
                "account_type": "SAVINGS",
                "masked_account_number": "XX4587",
                "currency": "INR",
                "current_balance": "100.00",
                "is_primary": True,
                "branch": "Koramangala",
            }
        ],
        "recent_transactions": [
            {
                "id": str(uuid4()),
                "occurred_at": "2026-10-20T06:10:00Z",
                "direction": "DEBIT",
                "amount": "5.00",
                "currency": "INR",
                "description": "Amazon",
                "counterparty": "Amazon",
                "category": "Shopping",
                "is_transfer": False,
            }
        ],
        "scheduled_payments": [],
        "income_vs_expenses": [],
        "expense_breakdown": [{"label": "Amazon", "amount": "5.00", "percent": 100.0}],
        "expense_categories": [{"label": "Shopping", "amount": "5.00", "percent": 100.0}],
        "insights": [],
    }
    parsed = OverviewSummary.model_validate(base)
    assert parsed.recent_transactions[0].category == "Shopping"
    assert parsed.expense_categories[0].label == "Shopping"
    assert parsed.accounts[0].branch == "Koramangala"

    # Older payloads without the new fields still validate (defaults).
    for key in ("expense_categories",):
        base.pop(key)
    base["recent_transactions"][0].pop("category")
    base["recent_transactions"][0].pop("is_transfer")
    legacy = OverviewSummary.model_validate(base)
    assert legacy.expense_categories == []
    assert legacy.recent_transactions[0].category is None

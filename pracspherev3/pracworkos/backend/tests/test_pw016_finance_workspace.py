from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.finance_workspace.constants import (
    RecurrenceFrequency,
    TransactionDirection,
)
from app.modules.finance_workspace.recurrence import next_due_date
from app.modules.finance_workspace.schemas import (
    BillCreate,
    BudgetCreate,
    CashFlowCurrency,
    GoalCreate,
    TransactionCreate,
)


def test_currency_normalizes() -> None:
    bill = BillCreate(
        title="Internet",
        amount="999",
        currency="inr",
        due_date=date(2026, 10, 1),
    )
    assert bill.currency == "INR"


def test_transfer_requires_group_id() -> None:
    with pytest.raises(ValidationError):
        TransactionCreate(
            occurred_at=datetime.now(UTC),
            direction=TransactionDirection.TRANSFER_OUT,
            amount="1000",
            currency="INR",
        )


def test_transfer_accepts_group_id() -> None:
    item = TransactionCreate(
        occurred_at=datetime.now(UTC),
        direction=TransactionDirection.TRANSFER_OUT,
        amount="1000",
        currency="INR",
        transfer_group_id=uuid4(),
    )
    assert item.direction is TransactionDirection.TRANSFER_OUT


def test_budget_rejects_reverse_dates() -> None:
    with pytest.raises(ValidationError):
        BudgetCreate(
            name="Monthly",
            period_start=date(2026, 10, 2),
            period_end=date(2026, 10, 1),
            limit_amount="50000",
            currency="INR",
        )


def test_goal_requires_positive_target() -> None:
    with pytest.raises(ValidationError):
        GoalCreate(
            name="Emergency Fund",
            target_amount="0",
            currency="INR",
        )


def test_monthly_recurrence_clamps_month_end() -> None:
    result = next_due_date(
        date(2026, 1, 31),
        RecurrenceFrequency.MONTHLY,
        1,
    )
    assert result == date(2026, 2, 28)


def test_cash_flow_schema_is_currency_specific() -> None:
    row = CashFlowCurrency(
        currency="INR",
        income=Decimal("100"),
        expenses=Decimal("40"),
        net_cash_flow=Decimal("60"),
    )
    assert row.net_cash_flow == Decimal("60")

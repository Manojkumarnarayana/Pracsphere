from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.modules.personal_planning.constants import WellnessCategory
from app.modules.personal_planning.schemas import (
    ExpenseCreate,
    PersonalProjectCreate,
    ReminderCreate,
    WellnessEntryCreate,
)


def test_expense_currency_is_uppercase() -> None:
    expense = ExpenseCreate(
        amount="250.50",
        currency="inr",
        incurred_on=date(2026, 9, 26),
    )
    assert expense.currency == "INR"


def test_expense_rejects_non_alpha_currency() -> None:
    with pytest.raises(ValidationError):
        ExpenseCreate(
            amount="10",
            currency="1NR",
            incurred_on=date(2026, 9, 26),
        )


def test_reminder_accepts_timezone_aware_schedule() -> None:
    reminder = ReminderCreate(
        title="Pay bill",
        scheduled_at=datetime(
            2026,
            9,
            27,
            9,
            0,
            tzinfo=UTC,
        ),
    )
    assert reminder.scheduled_at.tzinfo is UTC


def test_personal_project_can_start_without_dates() -> None:
    project = PersonalProjectCreate(
        title="Home improvements"
    )
    assert project.start_date is None
    assert project.due_date is None


def test_wellness_requires_value_or_note() -> None:
    with pytest.raises(ValidationError):
        WellnessEntryCreate(
            logged_on=date(2026, 9, 26),
            category=WellnessCategory.GENERAL,
        )


def test_wellness_is_lightweight_nonclinical_data() -> None:
    entry = WellnessEntryCreate(
        logged_on=date(2026, 9, 26),
        category=WellnessCategory.SLEEP,
        value_numeric="7.5",
        unit="hours",
    )
    assert entry.unit == "hours"

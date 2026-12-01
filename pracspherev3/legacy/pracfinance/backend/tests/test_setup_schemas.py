from datetime import date

import pytest
from pydantic import ValidationError

from app.accounting.models import AccountType, PeriodStatus
from app.accounting.schemas import AccountCreate, FinancialYearCreate, PeriodCreate


def test_account_type_is_explicit():
    account = AccountCreate(
        legal_entity_id="entity-1",
        code="1000",
        name="Cash",
        account_type=AccountType.ASSET,
    )
    assert account.account_type == AccountType.ASSET


def test_financial_year_invalid_dates_rejected():
    with pytest.raises(ValidationError):
        FinancialYearCreate(
            legal_entity_id="entity-1",
            name="FY",
            start_date=date(2027, 4, 1),
            end_date=date(2027, 3, 31),
        )


def test_period_invalid_dates_rejected():
    with pytest.raises(ValidationError):
        PeriodCreate(
            legal_entity_id="entity-1",
            financial_year_id="fy-1",
            name="April",
            start_date=date(2026, 4, 30),
            end_date=date(2026, 4, 1),
        )


def test_period_status_values_are_stable():
    assert {item.value for item in PeriodStatus} == {"open", "soft_locked", "hard_closed"}

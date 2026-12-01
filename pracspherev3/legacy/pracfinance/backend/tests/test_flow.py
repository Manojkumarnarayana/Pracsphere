from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.flow.schemas import ForecastItemCreate, ForecastScenarioCreate, RecurringRuleCreate


def test_scenario_date_validation():
    with pytest.raises(ValidationError):
        ForecastScenarioCreate(
            organisation_id="org",
            legal_entity_id="entity",
            name="Base",
            start_date=date(2026, 10, 1),
            end_date=date(2026, 9, 30),
        )


def test_minimum_cash_buffer_cannot_be_negative():
    with pytest.raises(ValidationError):
        ForecastScenarioCreate(
            organisation_id="org",
            legal_entity_id="entity",
            name="Base",
            start_date=date(2026, 9, 1),
            end_date=date(2026, 9, 30),
            minimum_cash_buffer=Decimal("-1"),
        )


def test_forecast_item_requires_positive_amount():
    with pytest.raises(ValidationError):
        ForecastItemCreate(
            forecast_date=date(2026, 9, 27),
            direction="inflow",
            amount=Decimal("0"),
        )


def test_forecast_item_confidence_bounds():
    with pytest.raises(ValidationError):
        ForecastItemCreate(
            forecast_date=date(2026, 9, 27),
            direction="outflow",
            amount=Decimal("100"),
            confidence_pct=Decimal("101"),
        )


def test_recurring_rule_dates():
    with pytest.raises(ValidationError):
        RecurringRuleCreate(
            name="Rent",
            direction="outflow",
            amount=Decimal("1000"),
            interval_days=30,
            first_date=date(2026, 10, 1),
            last_date=date(2026, 9, 30),
        )

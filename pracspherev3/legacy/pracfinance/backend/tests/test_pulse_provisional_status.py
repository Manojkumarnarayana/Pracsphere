from datetime import date
from types import SimpleNamespace

import pytest

from app.accounting.models import PeriodStatus
from app.modules.pulse.service import PulseError, report_is_provisional


def period(start: str, end: str, status: PeriodStatus):
    return SimpleNamespace(
        start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(end),
        status=status,
    )


def test_fully_hard_closed_range_is_final():
    periods = [
        period("2026-04-01", "2026-04-30", PeriodStatus.HARD_CLOSED),
        period("2026-05-01", "2026-05-31", PeriodStatus.HARD_CLOSED),
    ]

    assert report_is_provisional(
        periods,
        date(2026, 4, 1),
        date(2026, 5, 31),
    ) is False


@pytest.mark.parametrize("status", [PeriodStatus.OPEN, PeriodStatus.SOFT_LOCKED])
def test_non_hard_closed_period_makes_report_provisional(status):
    periods = [period("2026-04-01", "2026-04-30", status)]

    assert report_is_provisional(
        periods,
        date(2026, 4, 1),
        date(2026, 4, 30),
    ) is True


def test_gap_in_period_coverage_is_provisional():
    periods = [
        period("2026-04-01", "2026-04-30", PeriodStatus.HARD_CLOSED),
        period("2026-06-01", "2026-06-30", PeriodStatus.HARD_CLOSED),
    ]

    assert report_is_provisional(
        periods,
        date(2026, 4, 1),
        date(2026, 6, 30),
    ) is True


def test_unconfigured_period_range_is_provisional():
    assert report_is_provisional([], date(2026, 4, 1), date(2026, 4, 30)) is True


def test_invalid_range_is_rejected():
    with pytest.raises(PulseError, match="from_date"):
        report_is_provisional([], date(2026, 5, 1), date(2026, 4, 30))

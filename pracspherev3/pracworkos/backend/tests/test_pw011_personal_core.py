from datetime import UTC, date, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.modules.personal_core.constants import (
    HabitFrequency,
    PersonalPriority,
)
from app.modules.personal_core.habit_metrics import (
    current_daily_streak,
    current_scheduled_streak,
)
from app.modules.personal_core.schemas import (
    CalendarEventCreate,
    FileReferenceCreate,
    HabitCreate,
    PersonalTaskCreate,
)


def test_daily_streak_includes_today() -> None:
    completed = {
        date(2026, 9, 24),
        date(2026, 9, 25),
        date(2026, 9, 26),
    }

    assert current_daily_streak(
        completed,
        as_of=date(2026, 9, 26),
    ) == 3


def test_daily_streak_can_end_yesterday() -> None:
    completed = {
        date(2026, 9, 24),
        date(2026, 9, 25),
    }

    assert current_daily_streak(
        completed,
        as_of=date(2026, 9, 26),
    ) == 2


def test_weekly_streak_follows_selected_weekdays() -> None:
    completed = {
        date(2026, 9, 21),
        date(2026, 9, 23),
        date(2026, 9, 25),
    }

    assert current_scheduled_streak(
        completed,
        as_of=date(2026, 9, 26),
        weekdays={0, 2, 4},
    ) == 3


def test_task_defaults_to_normal_priority() -> None:
    task = PersonalTaskCreate(title="Pay electricity bill")
    assert task.priority is PersonalPriority.NORMAL


def test_weekday_validation_rejects_invalid_day() -> None:
    with pytest.raises(ValidationError):
        HabitCreate(
            name="Walk",
            frequency=HabitFrequency.WEEKLY,
            weekdays=[7],
        )


def test_calendar_event_accepts_timezone_aware_datetimes() -> None:
    start = datetime(2026, 9, 26, 18, 0, tzinfo=UTC)
    event = CalendarEventCreate(
        title="Dinner",
        starts_at=start,
        ends_at=start + timedelta(hours=1),
    )

    assert event.ends_at > event.starts_at


def test_file_reference_can_point_to_external_url() -> None:
    payload = FileReferenceCreate(
        title="Insurance policy",
        external_url="https://example.com/policy.pdf",
    )

    assert payload.external_url is not None

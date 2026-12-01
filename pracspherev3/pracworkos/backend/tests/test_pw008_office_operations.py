from datetime import UTC, date, datetime

from app.modules.office_operations.calendar_math import (
    add_working_minutes,
    working_minutes_between,
)
from app.modules.office_operations.constants import (
    ApprovalStageMode,
    RecurringFrequency,
    RecurringTargetType,
)
from app.modules.office_operations.recurrence import (
    next_occurrence,
)
from app.modules.office_operations.schemas import (
    ApprovalStageInput,
    RecurringCreate,
)


SCHEDULE = {
    "0": [["09:00", "17:00"]],
    "1": [["09:00", "17:00"]],
    "2": [["09:00", "17:00"]],
    "3": [["09:00", "17:00"]],
    "4": [["09:00", "17:00"]],
    "5": [],
    "6": [],
}


def test_working_minutes_skip_weekend() -> None:
    start = datetime(
        2026,
        9,
        25,
        16,
        0,
        tzinfo=UTC,
    )

    due = add_working_minutes(
        start,
        120,
        timezone_name="UTC",
        weekly_schedule=SCHEDULE,
        holidays=set(),
    )

    assert due == datetime(
        2026,
        9,
        28,
        10,
        0,
        tzinfo=UTC,
    )


def test_working_minutes_respect_holiday() -> None:
    start = datetime(
        2026,
        9,
        25,
        16,
        0,
        tzinfo=UTC,
    )

    due = add_working_minutes(
        start,
        120,
        timezone_name="UTC",
        weekly_schedule=SCHEDULE,
        holidays={date(2026, 9, 28)},
    )

    assert due == datetime(
        2026,
        9,
        29,
        10,
        0,
        tzinfo=UTC,
    )


def test_working_minutes_between() -> None:
    start = datetime(
        2026,
        9,
        25,
        16,
        0,
        tzinfo=UTC,
    )
    end = datetime(
        2026,
        9,
        28,
        10,
        0,
        tzinfo=UTC,
    )

    assert working_minutes_between(
        start,
        end,
        timezone_name="UTC",
        weekly_schedule=SCHEDULE,
        holidays=set(),
    ) == 120


def test_daily_recurrence() -> None:
    current = datetime(
        2026,
        9,
        26,
        10,
        0,
        tzinfo=UTC,
    )

    assert next_occurrence(
        current,
        frequency=RecurringFrequency.DAILY,
        interval=2,
        timezone_name="UTC",
    ) == datetime(
        2026,
        9,
        28,
        10,
        0,
        tzinfo=UTC,
    )


def test_schema_defaults() -> None:
    from uuid import uuid4

    recurring = RecurringCreate(
        name="Weekly review",
        target_type=RecurringTargetType.TASK,
        title_template="Prepare weekly review",
        frequency=RecurringFrequency.WEEKLY,
        weekdays=[5],
        start_at=datetime(
            2026,
            9,
            26,
            10,
            0,
            tzinfo=UTC,
        ),
    )

    stage = ApprovalStageInput(
        name="Manager",
        approver_user_ids=[uuid4()],
    )

    assert recurring.interval == 1
    assert stage.mode is ApprovalStageMode.ANY

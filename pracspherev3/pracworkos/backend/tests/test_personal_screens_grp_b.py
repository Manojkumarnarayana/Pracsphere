"""Personal screens group b (Files, Goals, Habits, Important Dates)."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.core.problem_details import AppError
from app.modules.personal_screens.grp_b import service
from app.modules.personal_screens.grp_b.router import DATES, FILES, GOALS, HABITS, routers
from app.modules.personal_screens.grp_b.schemas import (
    CheckinCreate,
    FileItemCreate,
    GoalItemCreate,
    GoalItemUpdate,
    HabitItemCreate,
    ImportantDateCreate,
    MilestoneCreate,
    RecordNoteCreate,
)
from app.shared.testing import TEST_WORKSPACE_ID, build_test_client, requires_database

BASE = f"/api/v1/personal/workspaces/{TEST_WORKSPACE_ID}"
TEMPLATE = "/api/v1/personal/workspaces/{workspace_id}"
TODAY = date(2026, 10, 8)  # a Thursday


# ------------------------------------------------------------------- routes
def test_route_table_and_permission_keys() -> None:
    client = build_test_client(*routers)
    paths = client.get("/openapi.json").json()["paths"]
    for suffix in (
        "file-items",
        "file-items/stats",
        "file-items-view",
        "file-items-overview",
        "file-items/{item_id}/move",
        "goal-items",
        "goal-items-view",
        "goal-items-overview",
        "goal-items/{goal_id}/complete",
        "goal-items/{goal_id}/milestones",
        "goal-milestones/{milestone_id}",
        "habit-items",
        "habit-items-view",
        "habit-items-overview",
        "habit-items/{habit_id}/check-in",
        "habit-items/{habit_id}/snooze",
        "date-items",
        "date-items-view",
        "date-items-overview",
        "date-items/{date_id}/view",
        "date-items/{date_id}/complete",
        "date-items/{date_id}/snooze",
        "record-notes",
        "record-notes/{note_id}",
    ):
        assert f"{TEMPLATE}/{suffix}" in paths, suffix
    assert FILES.read_key == "personal.file.read" and FILES.write_key == "personal.file.manage"
    assert GOALS.write_key == "personal.goal.manage"
    assert HABITS.read_key == "personal.habit.read"
    assert DATES.write_key == "personal.important_date.manage"


def test_validation_returns_422_before_authorization() -> None:
    client = build_test_client(*routers)
    assert client.post(f"{BASE}/file-items", json={"name": ""}).status_code == 422
    assert (
        client.post(f"{BASE}/file-items", json={"name": "Docs", "item_kind": "FOLDER", "size_bytes": 5}).status_code
        == 422
    )
    assert client.post(f"{BASE}/goal-items", json={"title": "x", "progress_percent": 101}).status_code == 422
    assert (
        client.post(
            f"{BASE}/goal-items",
            json={"title": "x", "start_date": "2026-10-02", "target_date": "2026-10-01"},
        ).status_code
        == 422
    )
    assert client.post(f"{BASE}/habit-items", json={"name": "Run", "frequency": "HOURLY"}).status_code == 422
    assert client.post(f"{BASE}/date-items", json={"title": "Mom"}).status_code == 422
    assert client.get(f"{BASE}/goal-items-view?status=BOGUS").status_code == 422
    assert client.get(f"{BASE}/file-items-view?tab=bogus").status_code == 422
    assert client.post(f"{BASE}/record-notes", json={"parent_type": "TASK", "parent_id": str(uuid4()), "body": "x"}).status_code == 422


# ------------------------------------------------------------------ schemas
def test_file_schema_rules() -> None:
    folder = FileItemCreate(name="Insurance", item_kind="FOLDER", tags=["Finance", " finance ", ""])
    assert folder.tags == ["Finance"]
    with pytest.raises(ValidationError):
        FileItemCreate(name="Sub", item_kind="FOLDER", parent_id=uuid4())
    with pytest.raises(ValidationError):
        FileItemCreate(name="a.pdf", url="ftp://x")
    assert FileItemCreate(name="a.pdf", size_bytes=10, url=" https://x.test/a.pdf ").url == "https://x.test/a.pdf"


def test_goal_update_ignores_null_on_not_null_columns() -> None:
    update = GoalItemUpdate.model_validate({"title": None, "category": None, "version": 2})
    dumped = update.model_dump(exclude_unset=True)
    assert "title" not in dumped and dumped["category"] is None
    assert GoalItemCreate(title="Run", progress_percent=40).status == "NOT_STARTED"
    assert MilestoneCreate(title="5K").due_date is None


def test_habit_schema_target_fits_period() -> None:
    assert HabitItemCreate(name="Water", reminder_time="09:00").reminder_time == time(9, 0)
    assert HabitItemCreate(name="Gym", frequency="WEEKLY", target_per_period=3).target_per_period == 3
    with pytest.raises(ValidationError):
        HabitItemCreate(name="Water", frequency="DAILY", target_per_period=2)
    with pytest.raises(ValidationError):
        HabitItemCreate(name="Gym", frequency="WEEKLY", target_per_period=8)
    assert CheckinCreate().status == "DONE"


def test_date_and_note_schemas() -> None:
    item = ImportantDateCreate(title="Mom Birthday", event_date="1970-05-03", date_type="BIRTHDAY")
    assert item.reminder_days_before == 7 and item.repeat_frequency == "NONE"
    with pytest.raises(ValidationError):
        ImportantDateCreate(title="x", event_date="2026-01-01", reminder_days_before=-1)
    assert RecordNoteCreate(parent_type="GOAL", parent_id=uuid4(), body="n").parent_type == "GOAL"


# ---------------------------------------------------------- pure helpers
def test_resolve_today_accepts_only_nearby_client_dates() -> None:
    now = datetime(2026, 10, 8, 23, 0, tzinfo=UTC)
    assert service.resolve_today(date(2026, 10, 9), now) == date(2026, 10, 9)
    assert service.resolve_today(date(2026, 10, 20), now) == date(2026, 10, 8)
    assert service.resolve_today(None, now) == date(2026, 10, 8)


def test_next_occurrence_for_recurring_and_one_off_dates() -> None:
    assert service.next_occurrence(date(1990, 5, 3), "YEARLY", 1, TODAY) == date(2027, 5, 3)
    assert service.next_occurrence(date(1990, 10, 8), "YEARLY", 1, TODAY) == TODAY
    assert service.next_occurrence(date(2020, 2, 29), "YEARLY", 1, TODAY) == date(2027, 2, 28)
    assert service.next_occurrence(date(2024, 8, 21), "YEARLY", 5, TODAY) == date(2029, 8, 21)
    assert service.next_occurrence(date(2026, 1, 31), "MONTHLY", 1, TODAY) == date(2026, 10, 31)
    assert service.next_occurrence(date(2026, 3, 1), "NONE", 1, TODAY) == date(2026, 3, 1)
    assert service.advance_date(date(2026, 1, 31), "MONTHLY", 1) == date(2026, 2, 28)
    with pytest.raises(ValueError):
        service.advance_date(TODAY, "NONE", 1)


def test_date_display_status() -> None:
    row = SimpleNamespace(status="UPCOMING", repeat_frequency="NONE", snoozed_until=None)
    assert service.date_display_status(row, TODAY - timedelta(days=1), TODAY) == "OVERDUE"
    assert service.date_display_status(row, TODAY, TODAY) == "UPCOMING"
    row.repeat_frequency = "YEARLY"
    assert service.date_display_status(row, TODAY - timedelta(days=1), TODAY) == "UPCOMING"
    row.status, row.snoozed_until = "SNOOZED", TODAY + timedelta(days=2)
    assert service.date_display_status(row, TODAY, TODAY) == "SNOOZED"
    row.snoozed_until = TODAY - timedelta(days=1)  # snooze elapsed
    assert service.date_display_status(row, TODAY, TODAY) == "UPCOMING"
    row.status = "COMPLETED"
    assert service.date_display_status(row, TODAY, TODAY) == "COMPLETED"


def test_habit_streaks_per_frequency() -> None:
    days = {TODAY - timedelta(days=n) for n in (0, 1, 2, 4)}
    assert service.compute_streak("DAILY", 1, days, TODAY) == 3
    assert service.compute_streak("DAILY", 1, {TODAY - timedelta(days=1), TODAY - timedelta(days=2)}, TODAY) == 2
    assert service.compute_streak("DAILY", 1, {TODAY - timedelta(days=3)}, TODAY) == 0
    assert service.compute_streak("DAILY", 1, set(), TODAY) == 0
    # weekly, 2x per week: this week (Mon Oct 5) has 1 so far -> open week, previous 2 weeks met
    weekly = {date(2026, 10, 5), date(2026, 9, 29), date(2026, 9, 30), date(2026, 9, 22), date(2026, 9, 23)}
    assert service.compute_streak("WEEKLY", 2, weekly, TODAY) == 2
    assert service.compute_streak("WEEKLY", 2, weekly | {date(2026, 10, 6)}, TODAY) == 3
    monthly = {date(2026, 9, 1), date(2026, 8, 3)}
    assert service.compute_streak("MONTHLY", 1, monthly, TODAY) == 2


def test_completion_rate_and_scheduling() -> None:
    done = {TODAY - timedelta(days=n) for n in range(14)}  # 14 of the last 28 days
    assert service.completion_rate("DAILY", 1, done, TODAY) == 50
    # a habit started 4 days ago is judged over those 4 days only
    assert service.completion_rate("DAILY", 1, {TODAY, TODAY - timedelta(days=1)}, TODAY, TODAY - timedelta(days=3)) == 50
    assert service.completion_rate("DAILY", 1, set(), TODAY) == 0
    assert service.completion_rate("WEEKLY", 2, {date(2026, 10, 5), date(2026, 10, 6)}, TODAY) == 25
    assert service.is_scheduled_today("DAILY", 1, set(), TODAY)
    assert service.is_scheduled_today("WEEKLY", 2, {date(2026, 10, 5)}, TODAY)
    assert not service.is_scheduled_today("WEEKLY", 1, {date(2026, 10, 5)}, TODAY)
    assert service.is_scheduled_today("WEEKLY", 1, {TODAY}, TODAY)  # ticked today -> still listed


def test_week_stats_counts_completed_missed_upcoming() -> None:
    habit = SimpleNamespace(id=uuid4(), frequency="DAILY", target_per_period=1, start_date=date(2026, 1, 1), created_at=None)
    weekly = SimpleNamespace(id=uuid4(), frequency="WEEKLY", target_per_period=3, start_date=date(2026, 1, 1), created_at=None)
    monday = service.week_start(TODAY)
    assert monday == date(2026, 10, 5)
    checkins = {
        habit.id: {monday: "DONE", monday + timedelta(days=2): "DONE", monday + timedelta(days=1): "SKIPPED"},
        weekly.id: {monday: "DONE"},
    }
    completed, missed, upcoming = service.week_stats([habit, weekly], checkins, monday, TODAY)
    # daily: Mon+Wed done, Tue skipped (missed), Thu(today)..Sun upcoming = 4; weekly: 1 done, 2 upcoming
    assert (completed, missed, upcoming) == (3, 1, 6)
    last = service.week_stats([habit, weekly], {}, monday - timedelta(days=7), TODAY)
    assert last == (0, 10, 0)  # fully past week: everything unmet is missed


def test_goal_status_and_windows() -> None:
    assert service.goal_display_status("ON_TRACK", TODAY - timedelta(days=1), TODAY) == "OVERDUE"
    assert service.goal_display_status("COMPLETED", TODAY - timedelta(days=1), TODAY) == "COMPLETED"
    assert service.goal_display_status("AT_RISK", None, TODAY) == "AT_RISK"
    assert service.window_bounds("this_quarter", TODAY) == (date(2026, 10, 1), date(2026, 12, 31))
    assert service.window_bounds("this_month", TODAY) == (date(2026, 10, 1), date(2026, 10, 31))
    assert service.window_bounds("next_year", TODAY) == (date(2027, 1, 1), date(2027, 12, 31))
    assert service.window_bounds("no_deadline", TODAY) is None


# ------------------------------------------------- service (stubbed session)
class _Result:
    def __init__(self, row):
        self.row = row

    def scalar_one_or_none(self):
        return self.row


class _Session:
    def __init__(self, row=None):
        self.row = row
        self.flushed = 0

    async def execute(self, _statement):
        return _Result(self.row)

    async def flush(self):
        self.flushed += 1

    async def refresh(self, _row):
        return None


def _goal(**overrides):
    values = dict(
        id=uuid4(), status="ON_TRACK", progress_percent=40, target_value=None, current_value=None,
        completed_at=None, version=1, updated_by_user_id=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_complete_goal_sets_progress_and_blocks_repeat() -> None:
    row = _goal(target_value=70, current_value=75)
    now = datetime(2026, 10, 8, tzinfo=UTC)
    asyncio.run(service.complete_goal(_Session(row), uuid4(), uuid4(), row.id, now=now))
    assert row.status == "COMPLETED" and row.progress_percent == 100 and row.completed_at == now
    assert row.current_value == 70 and row.version == 2
    with pytest.raises(AppError) as again:
        asyncio.run(service.complete_goal(_Session(row), uuid4(), uuid4(), row.id))
    assert again.value.status_code == 409
    with pytest.raises(AppError) as missing:
        asyncio.run(service.complete_goal(_Session(None), uuid4(), uuid4(), uuid4()))
    assert missing.value.status_code == 404


def _date_row(**overrides):
    values = dict(
        id=uuid4(), title="Passport", person_name=None, date_type="EXPIRY", category=None,
        event_date=date(2026, 10, 20), repeat_frequency="NONE", repeat_interval=1,
        reminder_days_before=14, priority="HIGH", status="UPCOMING", snoozed_until=None,
        related_document=None, tags=[], notes=None, starred=False, last_completed_at=None,
        completed_count=0, version=1, updated_by_user_id=None, workspace_id=uuid4(),
        created_at=datetime(2026, 1, 1, tzinfo=UTC), updated_at=datetime(2026, 1, 1, tzinfo=UTC),
        created_by_user_id=None, deleted_at=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


class _DateSession(_Session):
    """execute() returns the row first, then an empty note-count result."""

    def __init__(self, row):
        super().__init__(row)
        self.calls = 0

    async def execute(self, _statement):
        self.calls += 1
        if self.calls == 1:
            return _Result(self.row)
        return SimpleNamespace(all=lambda: [])


def test_complete_date_one_off_and_recurring() -> None:
    now = datetime(2026, 10, 8, 9, tzinfo=UTC)
    one_off = _date_row()
    view = asyncio.run(service.complete_date(_DateSession(one_off), uuid4(), uuid4(), one_off.id, TODAY, now=now))
    assert one_off.status == "COMPLETED" and one_off.completed_count == 1 and view.display_status == "COMPLETED"
    with pytest.raises(AppError) as again:
        asyncio.run(service.complete_date(_DateSession(one_off), uuid4(), uuid4(), one_off.id, TODAY))
    assert again.value.status_code == 409

    yearly = _date_row(date_type="BIRTHDAY", event_date=date(1990, 10, 12), repeat_frequency="YEARLY")
    view = asyncio.run(service.complete_date(_DateSession(yearly), uuid4(), uuid4(), yearly.id, TODAY, now=now))
    assert yearly.status == "UPCOMING" and yearly.event_date == date(2027, 10, 12)
    assert view.next_date == date(2027, 10, 12) and yearly.last_completed_at == now


def test_snooze_date_sets_window_and_rejects_completed() -> None:
    row = _date_row()
    view = asyncio.run(service.snooze_date(_DateSession(row), uuid4(), uuid4(), row.id, 7, TODAY))
    assert row.status == "SNOOZED" and row.snoozed_until == TODAY + timedelta(days=7)
    assert view.display_status == "SNOOZED"
    done = _date_row(status="COMPLETED")
    with pytest.raises(AppError) as error:
        asyncio.run(service.snooze_date(_DateSession(done), uuid4(), uuid4(), done.id, 7, TODAY))
    assert error.value.status_code == 409


def test_check_in_rejects_future_old_and_archived() -> None:
    habit = SimpleNamespace(id=uuid4(), status="ACTIVE")
    with pytest.raises(AppError) as future:
        asyncio.run(
            service.check_in(_Session(habit), uuid4(), uuid4(), habit.id, CheckinCreate(check_date=TODAY + timedelta(days=1)), TODAY)
        )
    assert future.value.status_code == 422 and future.value.code == "CHECKIN_IN_FUTURE"
    with pytest.raises(AppError) as old:
        asyncio.run(
            service.check_in(_Session(habit), uuid4(), uuid4(), habit.id, CheckinCreate(check_date=TODAY - timedelta(days=61)), TODAY)
        )
    assert old.value.code == "CHECKIN_TOO_OLD"
    archived = SimpleNamespace(id=uuid4(), status="ARCHIVED")
    with pytest.raises(AppError) as inactive:
        asyncio.run(service.check_in(_Session(archived), uuid4(), uuid4(), archived.id, CheckinCreate(), TODAY))
    assert inactive.value.status_code == 409


def test_snooze_habit_requires_active() -> None:
    paused = SimpleNamespace(id=uuid4(), status="PAUSED")
    with pytest.raises(AppError) as error:
        asyncio.run(service.snooze_habit(_Session(paused), uuid4(), uuid4(), paused.id, 30, TODAY))
    assert error.value.status_code == 409


def test_file_parent_hook_and_move_rules(monkeypatch) -> None:
    scope = SimpleNamespace(workspace_id=uuid4())
    values = {"item_kind": "FILE", "visibility": "PRIVATE", "status": "ACTIVE", "parent_id": None}
    assert asyncio.run(service.ensure_file_parent(None, scope, values))["item_kind"] == "FILE"
    with pytest.raises(AppError) as missing:
        asyncio.run(service.ensure_file_parent(_Session(None), scope, {**values, "parent_id": uuid4()}))
    assert missing.value.status_code == 404
    not_folder = SimpleNamespace(item_kind="FILE")
    with pytest.raises(AppError):
        asyncio.run(service.ensure_file_parent(_Session(not_folder), scope, {**values, "parent_id": uuid4()}))
    ok = SimpleNamespace(item_kind="FOLDER")
    assert asyncio.run(service.ensure_file_parent(_Session(ok), scope, {**values, "parent_id": uuid4()}))
    folder = SimpleNamespace(id=uuid4(), item_kind="FOLDER")
    with pytest.raises(AppError) as folder_move:
        asyncio.run(service.move_file(_Session(folder), uuid4(), uuid4(), folder.id, uuid4()))
    assert folder_move.value.status_code == 409


def test_file_action_labels() -> None:
    assert service.file_action(SimpleNamespace(status="ACTIVE", item_kind="FOLDER", version=1)) == "Added folder"
    assert service.file_action(SimpleNamespace(status="ACTIVE", item_kind="FILE", version=3)) == "Updated file"
    assert service.file_action(SimpleNamespace(status="ARCHIVED", item_kind="FILE", version=3)) == "Archived"


def test_note_parent_must_exist(monkeypatch) -> None:
    async def none_found(*_args, **_kwargs):
        return 0

    monkeypatch.setattr(service, "_count", none_found)
    with pytest.raises(AppError) as error:
        asyncio.run(service.ensure_note_parent(None, uuid4(), "GOAL", uuid4()))
    assert error.value.status_code == 404

    async def one_found(*_args, **_kwargs):
        return 1

    monkeypatch.setattr(service, "_count", one_found)
    asyncio.run(service.ensure_note_parent(None, uuid4(), "IMPORTANT_DATE", uuid4()))


# ------------------------------------------------------------ database round trip
async def _db_roundtrip() -> None:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.modules.personal_screens.grp_b.models import (
        PersonalDateItem,
        PersonalFileItem,
        PersonalGoalItem,
        PersonalHabitItem,
    )

    engine = create_async_engine(os.environ["PRACWORKOS_TEST_DATABASE_URL"])
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            async with session.begin() as tx:
                found = (
                    await session.execute(
                        text("select id, organization_id from workspaces where workspace_type = 'PERSONAL' limit 1")
                    )
                ).first()
                if found is None:
                    pytest.skip("no PERSONAL workspace in the test database")
                ws, org_id = found
                user = (await session.execute(text("select id from users limit 1"))).scalar_one()
                await session.execute(text("select set_config('app.organization_id', :o, true)"), {"o": str(org_id)})
                today = datetime.now(UTC).date()
                now = datetime.now(UTC)

                # ---- files
                folder = PersonalFileItem(workspace_id=ws, created_by_user_id=user, name="Insurance", item_kind="FOLDER", category="Finance")
                session.add(folder)
                await session.flush()
                session.add_all(
                    [
                        PersonalFileItem(workspace_id=ws, created_by_user_id=user, name="a.pdf", parent_id=folder.id, size_bytes=1000, starred=True, category="Finance"),
                        PersonalFileItem(workspace_id=ws, created_by_user_id=user, name="b.pdf", parent_id=folder.id, size_bytes=500, visibility="SHARED"),
                        PersonalFileItem(workspace_id=ws, created_by_user_id=user, name="loose.png", size_bytes=10),
                    ]
                )
                await session.flush()
                page = await service.list_files(session, ws, tab="all", limit=200)
                names = {item.name for item in page.items}
                assert "Insurance" in names and "loose.png" in names and "a.pdf" not in names
                inside = [item for item in page.items if item.name == "Insurance"][0]
                assert inside.child_count == 2 and inside.child_size_bytes == 1500
                assert page.counts["favourites"] >= 1 and page.counts["shared"] >= 1
                children = await service.list_files(session, ws, parent_id=folder.id, limit=200)
                assert children.total == 2
                overview = await service.file_overview(session, ws)
                assert overview.total_files >= 3 and overview.storage_bytes >= 1510
                moved = await service.move_file(session, ws, user, children.items[0].id, None)
                assert moved.parent_id is None

                # ---- goals + milestones
                goal = PersonalGoalItem(workspace_id=ws, created_by_user_id=user, title="Get healthier", category="Health", status="ON_TRACK", target_date=today + timedelta(days=30))
                late = PersonalGoalItem(workspace_id=ws, created_by_user_id=user, title="Late one", category="Travel", target_date=today - timedelta(days=2))
                session.add_all([goal, late])
                await session.flush()
                m1 = await service.create_milestone(session, ws, user, goal.id, MilestoneCreate(title="5K run", due_date=today + timedelta(days=5)))
                await service.create_milestone(session, ws, user, goal.id, MilestoneCreate(title="Diet"))
                await session.refresh(goal)
                assert goal.progress_percent == 0
                from app.modules.personal_screens.grp_b.schemas import MilestoneUpdate

                await service.update_milestone(session, ws, user, m1.id, MilestoneUpdate(completed=True), now=now)
                await session.refresh(goal)
                assert goal.progress_percent == 50
                gp = await service.list_goals(session, ws, status="OVERDUE", today=today, limit=200)
                late_rows = [item for item in gp.items if item.title == "Late one"]
                assert late_rows and late_rows[0].display_status == "OVERDUE"
                gp = await service.list_goals(session, ws, category="Health", today=today, limit=200)
                mine = [item for item in gp.items if item.id == goal.id][0]
                assert mine.milestones_total == 2 and mine.milestones_done == 1
                gov = await service.goal_overview(session, ws, today)
                assert gov.overdue >= 1 and gov.upcoming_milestones and any(m.count >= 1 for m in gov.milestones_by_month)
                await service.complete_goal(session, ws, user, goal.id, now=now)
                assert (await service.goal_overview(session, ws, today)).completed >= 1

                # ---- habits
                habit = PersonalHabitItem(workspace_id=ws, created_by_user_id=user, name="Drink Water", category="Health", reminder_time=time(9, 0))
                session.add(habit)
                await session.flush()
                for back in (2, 1, 0):
                    await service.check_in(session, ws, user, habit.id, CheckinCreate(check_date=today - timedelta(days=back)), today)
                view = await service.check_in(session, ws, user, habit.id, CheckinCreate(note="again"), today)  # idempotent upsert
                assert view.streak == 3 and view.done_today and len(view.week) == 7
                hp = await service.list_habits(session, ws, today=today, limit=200)
                assert hp.counts["ALL"] >= 1 and any(item.name == "Drink Water" for item in hp.items)
                hov = await service.habit_overview(session, ws, today)
                assert hov.best_streak >= 3 and hov.completed_today >= 1 and hov.reminders
                undone = await service.undo_check_in(session, ws, habit.id, today, today)
                assert not undone.done_today and undone.streak == 2
                snoozed = await service.snooze_habit(session, ws, user, habit.id, 30, today)
                assert snoozed.snoozed_until is not None

                # ---- important dates
                birthday = PersonalDateItem(workspace_id=ws, created_by_user_id=user, title="Mom Birthday", date_type="BIRTHDAY", category="Family", event_date=date(1970, today.month, 1) if today.day > 1 else date(1970, today.month, 28), repeat_frequency="YEARLY")
                expiry = PersonalDateItem(workspace_id=ws, created_by_user_id=user, title="Passport Expiry", date_type="EXPIRY", category="Travel", event_date=today + timedelta(days=20))
                session.add_all([birthday, expiry])
                await session.flush()
                dp = await service.list_dates(session, ws, date_type="EXPIRY", today=today, limit=200)
                assert any(item.id == expiry.id and item.days_until == 20 for item in dp.items)
                dov = await service.date_overview(session, ws, today)
                assert dov.expiry_within_30 >= 1 and dov.upcoming
                completed = await service.complete_date(session, ws, user, birthday.id, today, now=now)
                assert completed.next_date > today and completed.completed_count == 1

                # ---- notes
                note = await service.create_note(
                    session, ws, user, RecordNoteCreate(parent_type="GOAL", parent_id=goal.id, body="Focus on diet")
                )
                assert len(await service.list_notes(session, ws, "GOAL", goal.id)) == 1
                await service.delete_note(session, ws, user, note.id, "GOAL")
                assert await service.list_notes(session, ws, "GOAL", goal.id) == []
                await tx.rollback()
    finally:
        await engine.dispose()


@requires_database
def test_database_roundtrip() -> None:
    asyncio.run(_db_roundtrip())

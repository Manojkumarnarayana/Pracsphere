"""Tasks / Todos round-2 screens (app.modules.tasks).

No database: pure helpers (status/views/summaries/cycles/projections), schema
validation, route registration + collision check against round 1's
``work_screens`` routes, route contracts with stubbed authorization, and every
loader query compiled against the PostgreSQL dialect on a recording session.
"""

from __future__ import annotations

import asyncio
import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import APIRouter
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers

from app.api.domain_routers import _route_signatures
from app.core.problem_details import AppError
from app.modules.office_core.models import Task
from app.modules.tasks import router as tasks_router
from app.modules.tasks import service, views, views_extra
from app.modules.tasks.constants import CONFIG_DEFAULTS, RESOURCES
from app.modules.tasks.events import normalize, task_events
from app.modules.tasks.models import TaskChecklistItem, TaskComment, TaskDetail, TaskSubtask, TaskTimeEntry
from app.modules.tasks.permissions import access_level
from app.modules.tasks.router import RESOURCES as CRUD_RESOURCES
from app.modules.tasks.router import routers
from app.modules.tasks.schemas import (
    AttachmentCreate,
    BulkIn,
    ConfigBody,
    DependencyCreate,
    ImportRow,
    TeamCreate,
    TermCreate,
)
from app.shared.crud import ResolvedScope
from app.shared.testing import TEST_ORG_ID, TEST_USER_ID, build_test_client

NOW = datetime(2026, 9, 24, 10, 0, tzinfo=UTC)
ME = TEST_USER_ID
OTHER = UUID("00000000-0000-4000-8000-000000000002")
WS = uuid4()


def make_task(**kw: Any) -> Task:
    defaults = dict(
        id=uuid4(),
        workspace_id=WS,
        reference_code="TSK-0001",
        title="Prepare GST return",
        description=None,
        status="TODO",
        priority="NORMAL",
        assigned_to_user_id=None,
        created_by_user_id=ME,
        due_at=None,
        start_at=None,
        completed_at=None,
        version=1,
        project_id=None,
        job_id=None,
        ticket_id=None,
    )
    created_at = kw.pop("created_at", NOW - timedelta(days=3))
    updated_at = kw.pop("updated_at", NOW - timedelta(days=1))
    defaults.update(kw)
    task = Task(**defaults)
    task.created_at = created_at
    task.updated_at = updated_at
    return task


def make_detail(**kw: Any) -> TaskDetail:
    defaults = dict(
        progress_percent=0,
        stage=None,
        task_type="TASK",
        category_id=None,
        team_id=None,
        estimated_minutes=None,
        escalation_status="NONE",
        blocker_type=None,
        blocker_reason=None,
        blocked_since=None,
        delegated_by_user_id=None,
        reopened_count=0,
        custom_values={},
        archived_at=None,
        archived_by_user_id=None,
        archive_reason=None,
    )
    defaults.update(kw)
    return TaskDetail(**defaults)


def row(task: Task | None = None, detail: TaskDetail | None = None, **kw: Any) -> dict[str, Any]:
    return views.build_row(task or make_task(), detail, now=NOW, workspace_name=kw.pop("workspace_name", "Finance"), **kw)


# ------------------------------------------------------------------- routes
def _signatures(rs: list[APIRouter]) -> set[tuple[str, str]]:
    holder = APIRouter()
    for r in rs:
        holder.include_router(r)
    return _route_signatures(holder)


def test_routes_registered_and_no_collision_with_round_one() -> None:
    from app.modules.work_screens.router import routers as round_one

    mine = _signatures(routers)
    for signature in (
        ("GET", "/tasks/screens/list"),
        ("GET", "/tasks/screens/board"),
        ("GET", "/tasks/screens/reports"),
        ("GET", "/tasks/screens/subtasks"),
        ("GET", "/tasks/screens/checklists"),
        ("GET", "/tasks/screens/dependencies"),
        ("GET", "/tasks/screens/links"),
        ("GET", "/tasks/screens/link-targets"),
        ("GET", "/tasks/screens/assignments"),
        ("GET", "/tasks/screens/taxonomy"),
        ("GET", "/tasks/screens/reminders"),
        ("GET", "/tasks/screens/comments"),
        ("GET", "/tasks/screens/attachments"),
        ("GET", "/tasks/screens/time"),
        ("GET", "/tasks/screens/time/entries"),
        ("GET", "/tasks/screens/activity"),
        ("GET", "/tasks/screens/recurring"),
        ("GET", "/tasks/screens/meetings"),
        ("GET", "/tasks/screens/template-usage"),
        ("PUT", "/tasks/actions/{task_id}/custom-values"),
        ("POST", "/tasks/actions/{task_id}/apply-template"),
        ("POST", "/tasks/actions/{task_id}/move-workspace"),
        ("POST", "/tasks/actions/{task_id}/follow-up"),
        ("POST", "/tasks/actions/{task_id}/meeting"),
        ("POST", "/tasks/actions/reminders/{reminder_id}/snooze"),
        ("GET", "/tasks/config/channels"),
        ("PUT", "/tasks/config/permissions/{role_id}"),
        ("POST", "/tasks/config/permissions/roles"),
        ("GET", "/tasks/saved-views"),
        ("POST", "/tasks/saved-views"),
        ("DELETE", "/tasks/saved-views/{view_id}"),
        ("GET", "/tasks/report-schedules"),
        ("POST", "/tasks/report-schedules"),
        ("PATCH", "/tasks/report-schedules/{schedule_id}"),
        ("DELETE", "/tasks/report-schedules/{schedule_id}"),
        ("POST", "/tasks/report-schedules/{schedule_id}/run"),
        ("POST", "/tasks/actions/{task_id}/status"),
        ("POST", "/tasks/actions/{task_id}/move"),
        ("POST", "/tasks/actions/{task_id}/assign"),
        ("POST", "/tasks/actions/{task_id}/archive"),
        ("POST", "/tasks/actions/{task_id}/restore"),
        ("POST", "/tasks/actions/{task_id}/timer/start"),
        ("POST", "/tasks/actions/{task_id}/timer/stop"),
        ("POST", "/tasks/actions/{task_id}/duplicate"),
        ("PATCH", "/tasks/actions/{task_id}/details"),
        ("PUT", "/tasks/actions/{task_id}/terms"),
        ("POST", "/tasks/actions/bulk"),
        ("POST", "/tasks/actions/import"),
        ("POST", "/tasks/actions/comments/{comment_id}/like"),
        ("POST", "/tasks/actions/checklist/{item_id}/move"),
        ("GET", "/tasks/config"),
        ("PUT", "/tasks/config"),
        ("GET", "/tasks/config/permissions"),
        ("POST", "/tasks/subtasks"),
        ("PATCH", "/tasks/reminders/{record_id}"),
        ("DELETE", "/tasks/terms/{record_id}"),
    ):
        assert signature in mine, signature
    assert not (mine & _signatures(round_one))
    # Nothing directly under /tasks/{param}: round 1 owns /tasks/items/{id} etc.
    assert not [p for _m, p in mine if p.split("/")[2].startswith("{")]


def test_permission_keys_follow_round_one_convention() -> None:
    keys = {cfg.read_key for cfg in CRUD_RESOURCES} | {cfg.write_key for cfg in CRUD_RESOURCES}
    allowed = {f"office.{r}.{a}" for r in RESOURCES for a in ("read", "manage")}
    assert keys <= allowed, keys - allowed
    by_path = {cfg.path: cfg for cfg in CRUD_RESOURCES}
    assert by_path["teams"].write_key == "office.task_assignment.manage"
    assert by_path["terms"].read_key == "office.task_taxonomy.read"
    assert by_path["notification-rules"].write_key == "office.task_config.manage"
    assert by_path["subtasks"].before_create is service.subtask_hook


def test_migration_metadata_and_tables() -> None:
    configure_mappers()
    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "20261016_tasks_screens.py"
    spec = importlib.util.spec_from_file_location("tasks_migration", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    assert module.revision == "tasks_0001"
    assert module.down_revision == "personal_banking_merge_0001"
    from app.core.database import Base

    for table in module.TABLES:
        assert table in Base.metadata.tables, table
    assert {k for k, _r, _a in module.NEW_KEYS} >= {"office.task_config.manage", "office.task_subtask.read"}


def test_query_validation_returns_422() -> None:
    client = build_test_client(*routers)
    assert client.get("/api/v1/tasks/screens/list?view=bogus").status_code == 422
    assert client.get("/api/v1/tasks/screens/link-targets?type=NOPE").status_code == 422
    assert client.get("/api/v1/tasks/screens/dependencies?dependency_type=XX").status_code == 422
    assert client.get("/api/v1/tasks/screens/attachments?sort=evil").status_code == 422
    assert client.post(f"/api/v1/tasks/actions/{uuid4()}/move", json={"column": "limbo"}).status_code == 422
    assert client.post(f"/api/v1/tasks/actions/{uuid4()}/status", json={"status": "x"}).status_code == 422
    assert client.post("/api/v1/tasks/saved-views", json={"screen": "NOPE", "name": "x"}).status_code == 422
    assert client.post("/api/v1/tasks/report-schedules", json={"name": "x", "frequency": "HOURLY"}).status_code == 422
    assert client.put(f"/api/v1/tasks/config/permissions/{uuid4()}", json={"level": "GOD"}).status_code == 422
    assert client.post(f"/api/v1/tasks/actions/{uuid4()}/meeting", json={"starts_at": "2026-01-01T10:00:00Z"}).status_code == 422
    assert client.post("/api/v1/tasks/actions/bulk", json={"task_ids": [], "action": "status"}).status_code == 422
    assert client.put("/api/v1/tasks/config", json={"statuses": []}).status_code == 422
    assert client.post("/api/v1/tasks/subtasks", json={"title": "x"}).status_code == 422


def test_list_screen_route_uses_task_read_and_database_query(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    async def fake_authorize(session, ref, permission, **_kw):
        seen["permission"] = permission
        return ResolvedScope(TEST_USER_ID, TEST_ORG_ID, None)

    async def fake_page(session, org_id, user_id, now, **kw):
        seen.update(org=org_id, user=user_id, **{k: kw[k] for k in ("view", "limit", "offset", "default_sort")})
        seen["filters"] = kw["filters"]
        return {"items": [], "total": 0, "limit": kw["limit"], "offset": kw["offset"]}

    monkeypatch.setattr(tasks_router, "authorize", fake_authorize)
    monkeypatch.setattr(tasks_router.Q, "list_page", fake_page)
    client = build_test_client(*routers)
    tid = uuid4()
    response = client.get(f"/api/v1/tasks/screens/list?view=overdue&limit=5&offset=10&status=C_WAITING&task_id={tid}")
    assert response.status_code == 200, response.text
    assert seen["permission"] == "office.task.read" and seen["org"] == TEST_ORG_ID
    assert seen["view"] == "overdue" and seen["default_sort"] == "-days_overdue" and seen["offset"] == 10
    assert seen["filters"]["status"] == "C_WAITING" and seen["filters"]["task_id"] == tid


# ------------------------------------------------------------ status/views
def test_display_status_and_board_column() -> None:
    past, future = NOW - timedelta(hours=1), NOW + timedelta(days=1)
    assert views.display_status("DONE", None, past, NOW) == "COMPLETED"
    assert views.display_status("TODO", None, past, NOW) == "OVERDUE"
    assert views.display_status("BLOCKED", None, future, NOW) == "BLOCKED"
    assert views.display_status("IN_PROGRESS", "IN_REVIEW", future, NOW) == "IN_REVIEW"
    assert views.display_status("TODO", None, None, NOW) == "OPEN"
    assert views.board_column("IN_PROGRESS", "IN_REVIEW") == "IN_REVIEW"
    assert views.board_column("CANCELLED", None) == "TODO"


def test_build_row_progress_and_derived_fields() -> None:
    done = row(make_task(status="DONE", completed_at=NOW - timedelta(days=1), due_at=NOW), make_detail(progress_percent=30))
    assert done["progress_percent"] == 100 and done["completed_on_time"] is True and done["turnaround_days"] == 2
    sub = row(make_task(), None, counts={"subtasks_total": 4, "subtasks_done": 1})
    assert sub["progress_percent"] == 25
    late = row(make_task(due_at=NOW - timedelta(days=9)))
    assert late["display_status"] == "OVERDUE" and late["days_overdue"] == 9
    blocked = row(make_task(status="BLOCKED"), make_detail(blocked_since=NOW - timedelta(days=4), blocker_type="APPROVAL"))
    assert blocked["days_blocked"] == 4 and blocked["blocker_type"] == "APPROVAL"


def test_filter_view_rules() -> None:
    rows = [
        row(make_task(assigned_to_user_id=ME, created_by_user_id=OTHER, due_at=NOW + timedelta(hours=2))),
        row(make_task(assigned_to_user_id=ME, created_by_user_id=ME, due_at=NOW - timedelta(days=2))),
        row(make_task(assigned_to_user_id=None, due_at=NOW + timedelta(days=20))),
        row(make_task(status="DONE", completed_at=NOW)),
        row(make_task(status="BLOCKED")),
        row(make_task(), make_detail(archived_at=NOW)),
        row(make_task(), make_detail(team_id=uuid4()), team={"id": uuid4(), "name": "Finance Team", "color": "#000000"}),
    ]
    count = lambda view, **kw: len(views.filter_view(rows, view, ME, NOW, **kw))  # noqa: E731
    assert count("archive") == 1
    assert count("all") == 6
    assert count("mine") == 2
    assert count("assigned") == 1  # assigned to me by someone else
    assert count("created") == 5
    assert count("unassigned") == 4
    assert count("today") == 2  # due today + overdue carry-forward
    assert count("upcoming", range_days=30) == 2
    assert count("upcoming", range_days=7) == 1
    assert count("overdue") == 1
    assert count("completed") == 1
    assert count("blocked") == 1
    assert count("team") == 1


def test_apply_filters_and_sorting() -> None:
    tag = uuid4()
    a = row(make_task(title="Alpha", priority="LOW", due_at=NOW + timedelta(days=3)), tags=[{"id": tag, "name": "GST", "color": "#000000"}])
    b = row(make_task(title="Beta", priority="URGENT", due_at=NOW + timedelta(days=1)))
    c = row(make_task(title="Gamma", priority="HIGH"))
    rows = [a, b, c]
    assert views.apply_filters(rows, q="gst") == [a]
    assert views.apply_filters(rows, tag_id=tag) == [a]
    assert views.apply_filters(rows, priority="URGENT,HIGH") == [b, c]
    assert [r["title"] for r in views.sort_rows(rows, "due_at")] == ["Beta", "Alpha", "Gamma"]
    assert [r["title"] for r in views.sort_rows(rows, "-due_at")] == ["Alpha", "Beta", "Gamma"]
    assert [r["title"] for r in views.sort_rows(rows, "priority")] == ["Beta", "Gamma", "Alpha"]
    page = views.paginate(rows, 2, 2)
    assert page["total"] == 3 and len(page["items"]) == 1


def test_summarize_breakdowns() -> None:
    rows = [
        row(make_task(status="DONE", completed_at=NOW - timedelta(days=1), due_at=NOW)),
        row(make_task(due_at=NOW - timedelta(days=10))),
        row(make_task(status="BLOCKED"), make_detail(blocked_since=NOW - timedelta(days=8), blocker_type="DOCUMENT", blocker_reason="Missing client document")),
        row(make_task(status="IN_PROGRESS", due_at=NOW + timedelta(days=3)), workspace_name="Projects"),
    ]
    s = views.summarize(rows, NOW)
    assert s["total"] == 4 and s["completed"] == 1 and s["overdue"] == 1 and s["blocked"] == 1
    assert s["overdue_gt_7"] == 1 and s["blocked_gt_7"] == 1 and s["completed_on_time"] == 1
    assert {"key": "DOCUMENT", "count": 1} in s["by_blocker_type"]
    assert s["by_blocker_reason"][0]["key"] == "Missing client document"
    assert s["ageing_overdue"][2] == {"key": "8-14 days", "count": 1}
    assert s["due_in_7"] == 1 and s["upcoming"][0]["workspace_name"] == "Projects"
    assert len(s["completion_trend"]) == 8


def test_group_count_others_and_buckets() -> None:
    assert views.group_count(["a", "a", "b", "c"], top=1) == [{"key": "a", "count": 2}, {"key": "Others", "count": 2}]
    assert views.bucket(0, views.AGEING_BLOCKED) == "< 1 day"
    assert views.bucket(9, views.AGEING_OVERDUE) == "8-14 days"
    assert views.change_percent(12, 10) == 20 and views.change_percent(5, 0) is None


def test_board_columns_and_report() -> None:
    rows = [
        row(make_task(status="IN_PROGRESS"), make_detail(stage="IN_REVIEW")),
        row(make_task(status="CANCELLED")),
        row(make_task(status="DONE", completed_at=NOW - timedelta(days=2), created_at=NOW - timedelta(days=4))),
        row(make_task(due_at=NOW - timedelta(days=1), created_at=NOW - timedelta(days=6))),
    ]
    columns = {c["key"]: c["count"] for c in views.board(rows)}
    assert columns == {"TODO": 1, "IN_PROGRESS": 0, "IN_REVIEW": 1, "BLOCKED": 0, "DONE": 1}
    rep = views.report(rows, NOW, date_from=NOW.date() - timedelta(days=6), date_to=NOW.date())
    assert rep["current"]["completed"] == 1 and rep["current"]["avg_completion_days"] == 2
    assert len(rep["trend"]) == 7 and rep["trend"][-1]["overdue"] >= 1


# ------------------------------------------------------- per-record helpers
def test_dependency_cycles_and_status() -> None:
    a, b, c = uuid4(), uuid4(), uuid4()
    edges = [(a, b), (b, c)]
    assert views_extra.creates_cycle(edges, c, a) is True
    assert views_extra.creates_cycle(edges, a, c) is False
    assert views_extra.creates_cycle([], a, a) is True
    assert len(views_extra.find_cycles([(a, b), (b, a)])) == 1
    task = {"status": "TODO", "due_at": NOW + timedelta(days=2)}
    late_pred = {"status": "IN_PROGRESS", "due_at": NOW - timedelta(days=1)}
    slow_pred = {"status": "TODO", "due_at": NOW + timedelta(days=5)}
    assert views_extra.dependency_status(task, [(late_pred, "FS")], NOW) == "BLOCKED"
    assert views_extra.dependency_status(task, [(slow_pred, "FS")], NOW) == "AT_RISK"
    assert views_extra.dependency_status(task, [(slow_pred, "SS")], NOW) == "ON_TRACK"
    assert views_extra.dependency_status({**task, "status": "DONE"}, [(late_pred, "FS")], NOW) == "COMPLETED"


def test_reminder_attachment_assignment_helpers() -> None:
    assert views_extra.reminder_display_status("SCHEDULED", NOW + timedelta(hours=1), None, NOW) == "DUE_TODAY"
    assert views_extra.reminder_display_status("SCHEDULED", NOW + timedelta(days=2), None, NOW) == "UPCOMING"
    assert views_extra.reminder_display_status("SNOOZED", NOW, NOW + timedelta(hours=1), NOW) == "SNOOZED"
    assert views_extra.timing_label(60) == "1 hour before" and views_extra.timing_label(45) == "Custom timing"
    assert views_extra.file_type("GST_Return.PDF") == "PDF" and views_extra.file_group("XLSX") == "Spreadsheets"
    assert views_extra.file_type("anything", "LINK") == "LINK"
    base = row(make_task(assigned_to_user_id=ME))
    assert views_extra.assignment_type(base) == "SINGLE"
    assert views_extra.assignment_type({**base, "collaborators": [{"role": "CO_ASSIGNEE"}]}) == "CO_ASSIGNEES"
    assert views_extra.assignment_type({**base, "delegated_by_user_id": OTHER}) == "DELEGATED"
    assert views_extra.assignment_type(row(make_task())) is None
    assert views_extra.variance_minutes(60, 90) == 30 and views_extra.variance_minutes(None, 90) is None


def test_recurring_projection() -> None:
    start = datetime(2026, 9, 25, 9, 0, tzinfo=UTC)
    daily = views_extra.project_runs("DAILY", 1, [], start, start + timedelta(days=6))
    assert len(daily) == 7
    weekly = views_extra.project_runs("WEEKLY", 1, [0, 2], start, start + timedelta(days=13))
    assert all(run.weekday() in (0, 2) for run in weekly) and len(weekly) == 4
    monthly = views_extra.project_runs("MONTHLY", 1, [], datetime(2026, 1, 31, tzinfo=UTC), datetime(2026, 4, 30, tzinfo=UTC))
    assert [m.day for m in monthly] == [31, 28, 31, 30]
    assert views_extra.project_runs("DAILY", 1, [], start, start + timedelta(days=10), end_at=start + timedelta(days=1)) == [start, start + timedelta(days=1)]


# ----------------------------------------------------------- events/service
def test_normalize_child_rows() -> None:
    sub = TaskSubtask(status="COMPLETED", progress_percent=10, completed_at=None)
    normalize(sub, NOW)
    assert sub.progress_percent == 100 and sub.completed_at == NOW
    item = TaskChecklistItem(status="PENDING", completed_at=NOW)
    normalize(item, NOW)
    assert item.completed_at is None
    entry = TaskTimeEntry(started_at=NOW, ended_at=NOW + timedelta(minutes=95), minutes=0)
    normalize(entry, NOW)
    assert entry.minutes == 95
    comment = TaskComment(mentions=[ME], liked_by=[])
    normalize(comment, NOW)
    assert comment.mentions == [str(ME)]


def test_task_events_for_new_and_changed_tasks() -> None:
    created = task_events(make_task(), is_new=True, actor=ME)
    assert created[0]["activity_type"] == "TASK_CREATED"
    task = make_task()
    from sqlalchemy.orm import Session

    with Session() as session:
        session.add(task)
        session.flush = lambda *a, **k: None  # never touch a database
        from sqlalchemy.orm.attributes import set_committed_value

        set_committed_value(task, "status", "TODO")
        set_committed_value(task, "priority", "LOW")
        task.status = "DONE"
        task.priority = "HIGH"
        types = [e["activity_type"] for e in task_events(task, is_new=False, actor=ME)]
        session.expunge(task)
    assert "STATUS_CHANGED" in types and "TASK_UPDATED" in types


def test_status_side_effects() -> None:
    detail = make_detail(stage="IN_REVIEW")
    service.apply_status_side_effects(detail, "TODO", "BLOCKED", blocker_type="JOB", blocker_reason="Upstream job", now=NOW)
    assert detail.blocked_since == NOW and detail.blocker_type == "JOB" and detail.stage is None
    service.apply_status_side_effects(detail, "BLOCKED", "DONE", blocker_type=None, blocker_reason=None, now=NOW)
    assert detail.blocked_since is None and detail.progress_percent == 100
    service.apply_status_side_effects(detail, "DONE", "IN_PROGRESS", blocker_type=None, blocker_reason=None, now=NOW)
    assert detail.reopened_count == 1


def test_config_merge_and_access_levels() -> None:
    merged = service.merge_config({"reminders": {"snooze_minutes": 30}, "bogus": 1})
    assert merged["reminders"]["snooze_minutes"] == 30
    assert merged["reminders"]["enabled"] is True and "bogus" not in merged
    assert service.merge_config(None)["priorities"] == CONFIG_DEFAULTS["priorities"]
    assert access_level("organization_owner", set()) == "FULL_ACCESS"
    assert access_level("x", {"office.task.manage", "office.task.read"}) == "MANAGE"
    assert access_level("x", {"office.task.read"}) == "VIEW_ONLY"
    assert access_level("x", set()) == "NONE"


def test_write_config_rejects_duplicates_and_bad_custom_status() -> None:
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    data = ConfigBody(**CONFIG_DEFAULTS).model_dump()
    data["statuses"].append(dict(data["statuses"][0]))
    with pytest.raises(AppError) as exc:
        asyncio.run(service.write_config(SimpleNamespace(), scope, data))
    assert exc.value.code == "TASK_CONFIG_DUPLICATE_STATUS"
    data = ConfigBody(**CONFIG_DEFAULTS).model_dump()
    data["statuses"].append({"key": "WAITING_CLIENT", "label": "Waiting for client", "color": "#000000", "type": "ACTIVE", "base": None})
    with pytest.raises(AppError) as exc:
        asyncio.run(service.write_config(SimpleNamespace(), scope, data))
    assert exc.value.code == "TASK_CONFIG_STATUS_BASE"


def test_schema_validation() -> None:
    ConfigBody(**CONFIG_DEFAULTS)
    with pytest.raises(ValidationError):
        ConfigBody(**{**CONFIG_DEFAULTS, "priorities": []})
    assert ImportRow(title="x", priority="medium").priority == "NORMAL"
    assert ImportRow(title="x").priority is None  # filled from Settings > default priority
    assert ImportRow(title="x", priority="Critical").priority == "URGENT"
    with pytest.raises(ValidationError):
        AttachmentCreate(task_id=uuid4(), file_name="x", url="javascript:alert(1)")
    assert AttachmentCreate(task_id=uuid4(), file_name="x", tags=["a", " a ", "b"]).tags == ["a", "b"]
    with pytest.raises(ValidationError):
        TermCreate(kind="FOLDER", name="x")
    with pytest.raises(ValidationError):
        TeamCreate(name="t", color="red")
    with pytest.raises(ValidationError):
        DependencyCreate(predecessor_task_id=uuid4(), successor_task_id=uuid4(), dependency_type="XX")
    with pytest.raises(ValidationError):
        BulkIn(task_ids=[uuid4()], action="delete")


# ------------------------------------------------------------- SQL compile
class _Scalars(list):
    def all(self) -> list[Any]:
        return list(self)


class _Result:
    def __init__(self, rows: list[Any], width: int = 1, rowcount: int = 0) -> None:
        self.rows = rows
        self.width = width
        self.rowcount = rowcount

    def all(self) -> list[Any]:
        return self.rows

    def scalars(self):
        return _Scalars(r[0] if isinstance(r, tuple) else r for r in self.rows)

    def scalar_one(self):
        return self.rows[0][0] if self.rows else 0

    def scalar_one_or_none(self):
        if not self.rows:
            return None
        first = self.rows[0]
        return first[0] if isinstance(first, tuple) else first

    def first(self):
        return self.rows[0] if self.rows else None

    def one(self):
        return self.rows[0] if self.rows else tuple(0 for _ in range(self.width))


class RecordingSession:
    """Async-session stand-in: compiles every statement for PostgreSQL and answers from a
    script (a list consumed in order) or a responder ``(sql) -> rows | None``."""

    def __init__(self, scripted: list[list[Any]] | None = None, responder=None, objects: dict | None = None) -> None:
        self.scripted = list(scripted or [])
        self.responder = responder
        self.objects = objects or {}
        self.sql: list[str] = []
        self.added: list[Any] = []
        self.info: dict[str, Any] = {}

    async def execute(self, stmt, params=None):
        compiled = str(stmt.compile(dialect=postgresql.dialect()))
        self.sql.append(compiled)
        width = len(getattr(stmt, "selected_columns", []) or []) or 1
        if self.responder is not None:
            rows = self.responder(compiled)
            if rows is not None:
                return _Result(rows, width, rowcount=len(rows))
        return _Result(self.scripted.pop(0) if self.scripted else [], width)

    async def get(self, model, key):
        return self.objects.get((model.__name__, key))

    def add(self, row: Any) -> None:
        self.added.append(row)

    def add_all(self, rows: list[Any]) -> None:
        self.added.extend(rows)

    async def flush(self) -> None:
        return None

    async def refresh(self, row: Any) -> None:
        return None

    async def delete(self, row: Any) -> None:
        return None


def group_by_has_no_binds(sql: str) -> bool:
    """The "GROUP BY with repeated bind literals" gotcha: GROUP BY must not carry bind params."""
    if "GROUP BY" not in sql:
        return True
    clause = sql.split("GROUP BY", 1)[1]
    for stop in ("ORDER BY", "LIMIT", "HAVING", ") AS anon"):
        clause = clause.split(stop, 1)[0]
    return "%(" not in clause


def test_loader_and_screen_queries_compile_for_postgres() -> None:
    task = make_task(due_at=NOW - timedelta(days=1))
    session = RecordingSession([[(task, "Finance", "OFFICE", None, "Sai", None)]])
    rows = asyncio.run(views.load_task_rows(session, TEST_ORG_ID, NOW, task_ids=[task.id], config=dict(CONFIG_DEFAULTS)))
    assert len(rows) == 1 and rows[0]["display_status"] == "OVERDUE" and rows[0]["status_label"] is None
    assert any("office_tasks.id IN" in sql for sql in session.sql)
    assert any("office_tasks" in sql and "workspaces.organization_id" in sql for sql in session.sql)
    assert all("task_" not in sql or "organization_id" in sql for sql in session.sql)

    other = RecordingSession()

    async def run_all() -> None:
        await views_extra.subtasks_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.checklists_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.dependencies_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.links_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.reminders_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.comments_screen(other, TEST_ORG_ID, ME, now=NOW)
        await views_extra.attachments_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.recurring_screen(other, TEST_ORG_ID, now=NOW)
        await views_extra.resolve_targets(other, TEST_ORG_ID, [(k, uuid4()) for k in views_extra.TARGET_PREFIX])
        for kind in views_extra.TARGET_PREFIX:
            await views_extra.link_targets(other, TEST_ORG_ID, kind, "abc")

    asyncio.run(run_all())
    assert len(other.sql) > 20


# =================================================== round-2 fixes (2026-10-16)
from app.modules.tasks import automation, permissions as task_permissions, query as Q, saved, workflows  # noqa: E402
from app.modules.tasks.models import (  # noqa: E402
    TaskActivity,
    TaskAttachment,
    TaskCustomField,
    TaskLink,
    TaskNotificationRule,
    TaskReminder,
    TaskReportSchedule,
)


def is_get_task(sql: str) -> bool:
    """service.get_task: SELECT office_tasks.* FROM office_tasks JOIN workspaces ... WHERE office_tasks.id = ..."""
    return sql.startswith("SELECT office_tasks.workspace_id, office_tasks.reference_code") and "JOIN workspaces" in sql


def _compile(clause: Any) -> str:
    return str(clause.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": False}))


def test_fix_migration_metadata() -> None:
    configure_mappers()
    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "20261016_tasks_fixes.py"
    spec = importlib.util.spec_from_file_location("tasks_fix_migration", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    assert module.revision == "tasks_fix_0001" and module.down_revision == "work_automation_0001"
    from app.core.database import Base

    for table in module.NEW_TABLES:
        assert table in Base.metadata.tables, table
    for table, column in (
        ("task_reminders", "channels"),
        ("task_reminders", "sent_at"),
        ("task_reminders", "escalated_at"),
        ("task_details", "custom_status"),
        ("task_details", "template_id"),
        ("task_details", "overdue_notified_for"),
        ("task_custom_fields", "required"),
        ("task_attachments", "document_workspace_id"),
        ("task_activity", "is_system"),
        ("task_activity", "notified_at"),
    ):
        assert column in Base.metadata.tables[table].c, (table, column)


def test_periodic_handlers_registered() -> None:
    from app.modules.work_automation.runner import registered_handlers

    names = registered_handlers()
    assert {"tasks.reminders", "tasks.notification_rules", "tasks.report_schedules"} <= set(names)


# ------------------------------------------------- database-side read models
def test_view_and_filter_conditions_compile() -> None:
    for view in ("all", "mine", "assigned", "created", "team", "unassigned", "today", "upcoming", "overdue", "completed", "blocked", "archive"):
        sql = " AND ".join(_compile(c) for c in Q.view_conditions(view, ME, NOW, tz_offset=330, range_days=14))
        assert sql, view
        if view == "archive":
            assert "task_details.archived_at IS NOT NULL" in sql
        else:
            assert "task_details.archived_at IS NULL" in sql
    conds = Q.filter_conditions(
        now=NOW, org_id=TEST_ORG_ID, q="gst", status="OVERDUE,IN_REVIEW,DONE,WAITING_CLIENT", priority="HIGH,URGENT",
        workspace_id=WS, assignee_id=ME, team_id=uuid4(), category_id=uuid4(), tag_id=uuid4(), label_id=uuid4(),
        blocker_type="OTHER", escalation="NONE", ageing="4-7 days", due_within_days=7, date_from=NOW.date(),
        date_to=NOW.date(), date_field="archived_at", task_id=uuid4(),
    )
    sql = " AND ".join(_compile(c) for c in conds)
    for fragment in ("office_tasks.title ILIKE", "task_details.custom_status IN", "task_details.custom_status_base = office_tasks.status",
                     "office_tasks.priority IN", ".term_id = ", "task_details.blocker_type IS NULL",
                     "task_details.archived_at >="):
        assert fragment in sql, fragment
    assert _compile(Q.ageing_condition("nonsense", NOW)) in ("false", "0 = 1")
    for key in ("priority", "title", "workspace_name", "assignee_name", "status", "days_overdue", "age_days", "days_blocked",
                "progress_percent", "turnaround_days", "due_at", "completed_at", "archived_at", "-updated_at", "bogus"):
        clauses = Q.sort_clauses(key, "due_at", NOW)
        assert "NULLS LAST" in _compile(clauses[0]) or key == "bogus"


def test_list_page_and_summary_run_in_sql() -> None:
    task = make_task(due_at=NOW - timedelta(days=2))
    tid = task.id

    def responder(sql: str):
        if sql.startswith("SELECT count(office_tasks.id) AS count_1"):
            return [(1,)]
        if sql.startswith("SELECT office_tasks.id \nFROM") and "LIMIT" in sql:
            return [(tid,)]
        if is_get_task(sql) or "FROM office_tasks JOIN workspaces" in sql and "task_details.id AS id_1" in sql:
            return [(task, "Finance", "OFFICE", None, "Sai", None)]
        return None

    session = RecordingSession(responder=responder)
    page = asyncio.run(
        Q.list_page(session, TEST_ORG_ID, ME, NOW, view="overdue", filters={"q": "gst"}, sort="-days_overdue",
                    default_sort="due_at", limit=1000, offset=0)
    )
    assert page["total"] == 1 and page["limit"] == 500  # capped page size, total from COUNT(*)
    summary = page["summary"]
    for key in ("total", "by_status", "by_workspace", "by_priority", "ageing_overdue", "completion_trend", "upcoming", "schedule",
                "by_team", "upcoming_reminders", "archive_by_status"):
        assert key in summary, key
    assert len(summary["completion_trend"]) == 8 and len(summary["ageing_blocked"]) == 5
    assert all(group_by_has_no_binds(sql) for sql in session.sql), [s for s in session.sql if not group_by_has_no_binds(s)]
    assert any("FILTER (WHERE" in sql for sql in session.sql)
    assert not any("LIMIT 5000" in sql for sql in session.sql)


def test_board_report_and_other_screens_compile() -> None:
    session = RecordingSession()
    custom = [{"key": "WAITING_CLIENT", "label": "Waiting for client", "color": "#123456", "base": "BLOCKED"}]
    columns = asyncio.run(Q.board(session, TEST_ORG_ID, NOW, conds=[Q.LIVE], custom_statuses=custom))
    assert [c["key"] for c in columns] == ["TODO", "IN_PROGRESS", "IN_REVIEW", "BLOCKED", "WAITING_CLIENT", "DONE"]
    assert columns[4]["custom"] is True and columns[4]["label"] == "Waiting for client"
    rep = asyncio.run(Q.report(session, TEST_ORG_ID, NOW, filters=[], date_from=NOW.date() - timedelta(days=6), date_to=NOW.date()))
    assert len(rep["trend"]) == 7 and rep["current"]["created"] == 0 and len(rep["ageing"]) == 5
    asyncio.run(Q.assignments(session, TEST_ORG_ID, NOW, filters=[], assignment_type="TEAM", sort=None, limit=10, offset=0))
    asyncio.run(Q.taxonomy(session, TEST_ORG_ID, NOW, filters=[], tagged_only=True, sort=None, limit=10, offset=0))
    time_page = asyncio.run(Q.time_screen(session, TEST_ORG_ID, NOW, filters=[], sort=None, limit=10, offset=0))
    assert len(time_page["summary"]["weekly"]) == 5
    act = asyncio.run(
        Q.activity(session, TEST_ORG_ID, NOW, task_id=None, q="x", activity_type="STATUS_CHANGED", actor_id=None, workspace_id=None,
                   date_from=NOW.date() - timedelta(days=29), date_to=NOW.date(), limit=10, offset=0)
    )
    assert len(act["summary"]["trend"]) == 30
    bad = [sql for sql in session.sql if not group_by_has_no_binds(sql)]
    assert not bad, bad
    assert any("timezone('UTC'" in sql for sql in session.sql)


def test_cumulative_trend_helper() -> None:
    d0 = NOW.date()
    days = [d0, d0 + timedelta(days=1), d0 + timedelta(days=2)]
    pairs = [(d0 - timedelta(days=10), 3), (d0, 1), (d0 + timedelta(days=2), 2)]
    assert Q._cumulative(pairs, days) == {days[0]: 4, days[1]: 4, days[2]: 6}
    assert Q.top_items([("a", 2), (None, 9), ("b", 1), ("a", 1)], top=1) == [{"key": "a", "count": 3}, {"key": "Others", "count": 1}]


# ----------------------------------------------------- archived (item 8)
def test_round_one_task_views_exclude_archived() -> None:
    from app.modules.work_screens import service as round_one

    sql = " AND ".join(_compile(c) for c in round_one._task_conditions(TEST_ORG_ID, ME, NOW))
    assert "NOT (EXISTS" in sql and "task_details.archived_at IS NOT NULL" in sql
    session = RecordingSession()
    asyncio.run(round_one.task_summary(session, TEST_ORG_ID, ME))
    assert all("task_details.archived_at IS NOT NULL" in s for s in session.sql)


# ------------------------------------------------------ custom statuses
def test_custom_status_config_resolution_and_rows() -> None:
    statuses = [
        *[dict(s) for s in CONFIG_DEFAULTS["statuses"]],
        {"key": "WAITING_CLIENT", "label": "Waiting for client", "color": "#123456", "type": "ACTIVE", "base": "BLOCKED"},
    ]
    clean = workflows.validate_status_config(statuses)
    assert clean[-1]["base"] == "BLOCKED" and clean[0]["base"] is None
    config = {**CONFIG_DEFAULTS, "statuses": clean}
    assert workflows.resolve_status(config, "WAITING_CLIENT") == ("BLOCKED", "WAITING_CLIENT")
    assert workflows.resolve_status(config, "DONE") == ("DONE", None)
    assert workflows.resolve_column(config, "IN_REVIEW") == ("IN_PROGRESS", None, True)
    with pytest.raises(AppError) as exc:
        workflows.resolve_status(config, "NOPE")
    assert exc.value.code == "TASK_STATUS_UNKNOWN"
    detail = make_detail()
    workflows.apply_custom_status(detail, "BLOCKED", "WAITING_CLIENT")
    assert detail.custom_status == "WAITING_CLIENT" and detail.custom_status_base == "BLOCKED"
    r = row(make_task(status="BLOCKED"), detail, config=config)
    assert r["custom_status"] == "WAITING_CLIENT" and r["status_label"] == "Waiting for client" and r["board_column"] == "WAITING_CLIENT"
    # engine moved elsewhere (e.g. round-1 PATCH): custom status no longer applies
    stale = row(make_task(status="DONE", completed_at=NOW), detail, config=config)
    assert stale["custom_status"] is None and stale["status_label"] == "Completed"
    assert row(make_task(), None, config=config)["priority_label"] == "Medium"
    with pytest.raises(AppError):
        workflows.validate_status_config([{"key": "X1", "label": "x", "color": "#000000", "type": "ACTIVE", "base": None}])


def test_write_config_blocks_removing_custom_status_in_use() -> None:
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    stored = SimpleNamespace(
        data={"statuses": [{"key": "WAITING_CLIENT", "label": "W", "color": "#000000", "type": "ACTIVE", "base": "BLOCKED"}]},
        version=1,
    )

    def responder(sql: str):
        if "FROM task_config" in sql:
            return [(stored,)]
        if "task_details.custom_status IN" in sql:
            return [("WAITING_CLIENT", 3)]
        return None

    data = ConfigBody(**CONFIG_DEFAULTS).model_dump()
    with pytest.raises(AppError) as exc:
        asyncio.run(service.write_config(RecordingSession(responder=responder), scope, data))
    assert exc.value.code == "TASK_STATUS_IN_USE" and exc.value.status_code == 409


# ----------------------------------------------------- custom field values
def test_custom_field_value_validation() -> None:
    assert workflows.validate_custom_value("DROPDOWN", ["North", "South"], "North") == "North"
    with pytest.raises(AppError):
        workflows.validate_custom_value("DROPDOWN", ["North"], "East")
    assert workflows.validate_custom_value("NUMBER", [], "12") == 12
    assert workflows.validate_custom_value("NUMBER", [], 2.5) == 2.5
    for bad in ("abc", True, "nan"):
        with pytest.raises(AppError):
            workflows.validate_custom_value("NUMBER", [], bad)
    assert workflows.validate_custom_value("DATE", [], "2026-10-16T10:00:00Z") == "2026-10-16"
    with pytest.raises(AppError):
        workflows.validate_custom_value("DATE", [], "16/10/2026")
    assert workflows.validate_custom_value("TEXT", [], "  ") is None
    with pytest.raises(AppError):
        workflows.validate_custom_value("TEXT", [], "x" * 501)
    region = TaskCustomField(id=uuid4(), name="Region", field_type="DROPDOWN", options=["North"], status="ACTIVE", required=True)
    cost = TaskCustomField(id=uuid4(), name="Cost", field_type="NUMBER", options=[], status="ACTIVE", required=False)
    merged = workflows.merge_custom_values([region, cost], {}, {str(region.id): "North", str(cost.id): "5"})
    assert merged == {str(region.id): "North", str(cost.id): 5}
    with pytest.raises(AppError) as exc:
        workflows.merge_custom_values([region, cost], merged, {str(region.id): None})
    assert exc.value.code == "TASK_CUSTOM_FIELD_REQUIRED"
    with pytest.raises(AppError) as exc:
        workflows.merge_custom_values([region], {}, {str(uuid4()): "x"})
    assert exc.value.code == "TASK_CUSTOM_FIELD_UNKNOWN"


# ------------------------------------------------------------ permissions
def test_role_levels_map_to_task_permission_keys() -> None:
    universe = task_permission_universe = task_permissions.task_permission_universe()
    assert task_permissions.level_keys("NONE") == set()
    view, limited = task_permissions.level_keys("VIEW_ONLY"), task_permissions.level_keys("LIMITED")
    manage, full = task_permissions.level_keys("MANAGE"), task_permissions.level_keys("FULL_ACCESS")
    assert view < limited < manage < full <= task_permission_universe
    assert "office.task.manage" in manage and "office.task.manage" not in limited
    assert "office.task_config.manage" in full and "office.task_config.manage" not in manage
    for level, keys in (("VIEW_ONLY", view), ("LIMITED", limited), ("MANAGE", manage), ("FULL_ACCESS", full)):
        assert access_level("custom", keys) == level
    org_ws = {uuid4()}
    system = SimpleNamespace(is_system=True, organization_id=None, workspace_id=None, status="ACTIVE",
                             grants_all_workspace_permissions=False, grants_all_organization_permissions=False)
    custom = SimpleNamespace(is_system=False, organization_id=TEST_ORG_ID, workspace_id=None, status="ACTIVE",
                             grants_all_workspace_permissions=False, grants_all_organization_permissions=False)
    assert task_permissions.editable_reason(system, TEST_ORG_ID, org_ws) is not None
    assert task_permissions.editable_reason(custom, TEST_ORG_ID, org_ws) is None
    assert len(universe) > 50


def test_set_role_level_refuses_system_roles_and_checks_assigner(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.identity_access.models import Role

    system = Role(id=uuid4(), key="organization_member", name="Member", is_system=True, organization_id=None, workspace_id=None,
                  grants_all_workspace_permissions=False, grants_all_organization_permissions=False, status="ACTIVE")
    session = RecordingSession(objects={("Role", system.id): system})
    with pytest.raises(AppError) as exc:
        asyncio.run(task_permissions.set_role_level(session, TEST_ORG_ID, ME, system.id, "MANAGE"))
    assert exc.value.code == "SYSTEM_ROLE_IMMUTABLE"

    custom = Role(id=uuid4(), key="tasks-x", name="Task leads", is_system=False, organization_id=TEST_ORG_ID, workspace_id=None,
                  grants_all_workspace_permissions=False, grants_all_organization_permissions=False, status="ACTIVE",
                  max_scope_condition="ORGANIZATION", version=1)
    perms = [SimpleNamespace(id=uuid4(), key=k, deprecated_at=None) for k in sorted(task_permissions.task_permission_universe())]

    def responder(sql: str):
        if sql.startswith("SELECT permissions.key, permissions.resource"):
            return [(p,) for p in perms]
        return None

    class Deny:
        def __init__(self, session):
            pass

        async def decide(self, **kw):
            return SimpleNamespace(allowed=kw["permission_key"] != "office.task_config.manage")

    import app.modules.identity_access.rbac_engine as rbac

    monkeypatch.setattr(rbac, "EnterpriseAuthorizationService", Deny)
    session = RecordingSession(responder=responder, objects={("Role", custom.id): custom})
    result = asyncio.run(task_permissions.set_role_level(session, TEST_ORG_ID, ME, custom.id, "MANAGE"))
    assert "office.task.manage" in result["added"] and custom.version == 2
    assert all(getattr(r, "scope_condition", None) == "ORGANIZATION" for r in session.added)
    with pytest.raises(AppError) as exc:
        asyncio.run(task_permissions.set_role_level(RecordingSession(responder=responder, objects={("Role", custom.id): custom}),
                                                    TEST_ORG_ID, ME, custom.id, "FULL_ACCESS"))
    assert exc.value.code == "ROLE_EXCEEDS_ASSIGNER"


# --------------------------------------------------------- saved / schedules
def test_saved_view_and_schedule_schemas() -> None:
    from app.modules.tasks.schemas import ReportScheduleIn, SavedViewIn

    view = SavedViewIn(screen="LIST_VIEW", name="My urgent", filters={"priority": "URGENT", "workspace": "", "dueWithin": 7})
    assert view.filters == {"priority": "URGENT", "dueWithin": 7}
    with pytest.raises(ValidationError):
        SavedViewIn(screen="LIST_VIEW", name="x", filters={"a": {"nested": 1}})
    sched = ReportScheduleIn(name="Weekly", channels=["EMAIL", "EMAIL", "IN_APP"])
    assert sched.channels == ["EMAIL", "IN_APP"] and sched.frequency == "WEEKLY"
    with pytest.raises(ValidationError):
        ReportScheduleIn(name="x", day_of_month=31)


def test_next_run_and_report_window() -> None:
    at = datetime(2026, 10, 16, 9, 30, tzinfo=UTC)  # Friday
    assert saved.next_run_at(frequency="DAILY", weekday=0, day_of_month=1, hour=8, tz_offset_minutes=0, after=at) == datetime(2026, 10, 17, 8, tzinfo=UTC)
    assert saved.next_run_at(frequency="DAILY", weekday=0, day_of_month=1, hour=10, tz_offset_minutes=0, after=at) == datetime(2026, 10, 16, 10, tzinfo=UTC)
    assert saved.next_run_at(frequency="WEEKLY", weekday=0, day_of_month=1, hour=8, tz_offset_minutes=0, after=at) == datetime(2026, 10, 19, 8, tzinfo=UTC)
    assert saved.next_run_at(frequency="MONTHLY", weekday=0, day_of_month=1, hour=8, tz_offset_minutes=0, after=at) == datetime(2026, 11, 1, 8, tzinfo=UTC)
    # 08:00 IST (+330) = 02:30 UTC
    assert saved.next_run_at(frequency="DAILY", weekday=0, day_of_month=1, hour=8, tz_offset_minutes=330, after=at) == datetime(2026, 10, 17, 2, 30, tzinfo=UTC)
    start, end = saved.report_window(7, at, 0)
    assert (end - start).days == 6 and end == at.date()
    route = saved.report_route(start, end, {"workspace_id": "w1", "priority": "HIGH"})
    assert route.startswith("/tasks/reports?from=") and "workspace=w1" in route and "priority=HIGH" in route


def test_report_schedule_handler_advances_next_run(monkeypatch: pytest.MonkeyPatch) -> None:
    row_ = TaskReportSchedule(id=uuid4(), name="Weekly", frequency="WEEKLY", weekday=0, day_of_month=1, hour=8, tz_offset_minutes=0,
                              range_days=7, filters={}, recipient_user_ids=[str(ME)], channels=["IN_APP"], status="ACTIVE",
                              next_run_at=NOW - timedelta(minutes=5), version=1, created_by_user_id=ME)
    calls: list[str] = []

    async def fake_deliver(session, org_id, schedule, now, *, occurrence):
        calls.append(occurrence)
        return "in-app 1"

    monkeypatch.setattr(saved, "deliver_schedule", fake_deliver)
    session = RecordingSession(responder=lambda sql: [(row_,)] if "FROM task_report_schedules" in sql else None)
    assert asyncio.run(automation.deliver_report_schedules(session, TEST_ORG_ID, NOW)) == 1
    assert calls == [(NOW - timedelta(minutes=5)).isoformat()]
    assert row_.last_run_at == NOW and row_.next_run_at > NOW and row_.last_outcome == "in-app 1"


# --------------------------------------------------------------- reminders
def _reminder(**kw: Any) -> TaskReminder:
    base = dict(id=uuid4(), task_id=uuid4(), remind_at=NOW + timedelta(minutes=30), notify_before_minutes=60, status="SCHEDULED",
                snoozed_until=None, sent_at=None, additional_sent_at=None, escalated_at=None, send_count=0, channels=None,
                recipient_user_id=None, reminder_type="TASK", note=None, version=1, organization_id=TEST_ORG_ID)
    base.update(kw)
    return TaskReminder(**base)


def test_reminder_due_kind_rules() -> None:
    assert automation.reminder_due_kind(_reminder(), NOW, 0) == "main"  # 30 min away, notify 60 before
    assert automation.reminder_due_kind(_reminder(notify_before_minutes=0), NOW, 0) is None
    assert automation.reminder_due_kind(_reminder(notify_before_minutes=0), NOW, 45) == "additional"
    assert automation.reminder_due_kind(_reminder(sent_at=NOW), NOW, 0) is None
    assert automation.reminder_due_kind(_reminder(status="SNOOZED", snoozed_until=NOW - timedelta(minutes=1)), NOW, 0) == "snooze"
    assert automation.reminder_due_kind(_reminder(status="SNOOZED", snoozed_until=NOW + timedelta(minutes=1)), NOW, 0) is None


def test_reminder_handler_delivers_marks_sent_and_logs_system_activity() -> None:
    from app.modules.event_workflows.models import NotificationDelivery
    from app.modules.global_productivity.models import Notification

    task = make_task(assigned_to_user_id=OTHER, due_at=NOW + timedelta(hours=1))
    reminder = _reminder(task_id=task.id, channels=["IN_APP", "EMAIL"])

    def responder(sql: str):
        if "FROM task_reminders JOIN office_tasks" in sql and "task_reminders.escalated_at IS NULL" not in sql:
            return [(reminder, task)]
        return None

    session = RecordingSession(responder=responder)
    processed = asyncio.run(automation.send_due_reminders(session, TEST_ORG_ID, NOW))
    assert processed == 1
    assert reminder.sent_at == NOW and reminder.send_count == 1 and "in-app 1" in reminder.last_outcome
    notes = [r for r in session.added if isinstance(r, Notification)]
    deliveries = [r for r in session.added if isinstance(r, NotificationDelivery)]
    assert notes and notes[0].user_id == OTHER and notes[0].notification_type == "tasks.reminder"
    assert deliveries and deliveries[0].channel == "EMAIL"
    activity = [r for r in session.added if isinstance(r, TaskActivity)]
    assert activity and activity[0].is_system is True and activity[0].actor_user_id is None
    assert activity[0].activity_type == "REMINDER_SENT" and activity[0].created_by_user_id == task.created_by_user_id


def test_reminder_handler_skips_closed_tasks_and_honours_disabled_setting() -> None:
    task = make_task(status="DONE", completed_at=NOW)
    reminder = _reminder(task_id=task.id)
    session = RecordingSession(responder=lambda sql: [(reminder, task)] if "FROM task_reminders JOIN office_tasks" in sql and "escalated_at IS NULL" not in sql else None)
    asyncio.run(automation.send_due_reminders(session, TEST_ORG_ID, NOW))
    assert reminder.status == "DONE" and reminder.sent_at is None
    disabled = SimpleNamespace(data={"reminders": {"enabled": False}}, updated_at=None)
    session = RecordingSession(responder=lambda sql: [(disabled,)] if "FROM task_config" in sql else None)
    assert asyncio.run(automation.send_due_reminders(session, TEST_ORG_ID, NOW)) == 0
    assert len(session.sql) == 1


def test_reminder_escalation_sets_task_escalated() -> None:
    task = make_task(assigned_to_user_id=OTHER, due_at=NOW - timedelta(days=2))
    reminder = _reminder(task_id=task.id, sent_at=NOW - timedelta(days=2))
    detail = make_detail()

    def responder(sql: str):
        if "task_reminders.escalated_at IS NULL" in sql:
            return [(reminder, task)]
        if "FROM task_reminders JOIN office_tasks" in sql:
            return []
        if sql.startswith("SELECT task_details.id, task_details.created_at") or ("FROM task_details" in sql and "archived_at IS NOT NULL" not in sql):
            return [(detail,)]
        return None

    session = RecordingSession(responder=responder)
    asyncio.run(automation.send_due_reminders(session, TEST_ORG_ID, NOW))
    assert reminder.status == "ESCALATED" and reminder.escalated_at == NOW
    assert detail.escalation_status == "ESCALATED"
    assert any(isinstance(r, TaskActivity) and r.activity_type == "ESCALATED" and r.is_system for r in session.added)


def test_notification_rules_fire_from_activity_and_due_dates() -> None:
    from app.modules.global_productivity.models import Notification

    rules = [
        TaskNotificationRule(event="STATUS_CHANGED", channels=["IN_APP"], status="ACTIVE"),
        TaskNotificationRule(event="TASK_ASSIGNED", channels=["IN_APP"], status="ACTIVE"),
        TaskNotificationRule(event="TASK_OVERDUE", channels=["IN_APP", "EMAIL"], status="ACTIVE"),
        TaskNotificationRule(event="COMMENT_ADDED", channels=["EMAIL"], status="INACTIVE"),
    ]
    assert automation.rule_channels(rules) == {"STATUS_CHANGED": ["IN_APP"], "TASK_ASSIGNED": ["IN_APP"], "TASK_OVERDUE": ["IN_APP", "EMAIL"]}
    task = make_task(assigned_to_user_id=OTHER, created_by_user_id=ME, due_at=NOW - timedelta(days=1))
    status_event = TaskActivity(id=uuid4(), task_id=task.id, activity_type="STATUS_CHANGED", actor_user_id=ME, new_value="DONE", notified_at=None)
    assign_event = TaskActivity(id=uuid4(), task_id=task.id, activity_type="ASSIGNED", actor_user_id=ME, new_value=str(OTHER), notified_at=None)
    detail = make_detail()

    def responder(sql: str):
        if sql.startswith("SELECT task_notification_rules"):
            return [(r,) for r in rules]
        if "FROM task_activity JOIN office_tasks" in sql:
            return [(status_event, task), (assign_event, task)]
        if "task_details.overdue_notified_for IS DISTINCT FROM" in sql:
            return [(task,)]
        if "FROM task_details" in sql and "task_details.task_id =" in sql:
            return [(detail,)]
        return None

    session = RecordingSession(responder=responder)
    processed = asyncio.run(automation.fire_notification_rules(session, TEST_ORG_ID, NOW))
    assert processed == 2  # status change + overdue (assignment rule is in-app only: the engine already notified)
    assert status_event.notified_at == NOW and assign_event.notified_at == NOW
    notes = [r for r in session.added if isinstance(r, Notification)]
    # status change: assignee notified, the actor (creator ME) skipped; overdue: assignee + creator
    assert sorted(str(n.user_id) for n in notes if n.notification_type == "tasks.rule.status_changed") == [str(OTHER)]
    assert {n.user_id for n in notes if n.notification_type == "tasks.rule.task_overdue"} == {OTHER, ME}
    assert detail.overdue_notified_for == task.due_at


# ------------------------------------------------------- activity marker
def test_worker_task_changes_are_logged_with_system_marker() -> None:
    from sqlalchemy.orm import Session

    from app.core.request_context import organization_id_var, principal_id_var
    from app.modules.tasks import events

    token_org = organization_id_var.set(TEST_ORG_ID)
    token_pr = principal_id_var.set(None)
    try:
        with Session() as session:
            task = make_task()
            session.add(task)
            events._before_flush(session, None, None)
            pending = session.info.get(events.PENDING_KEY)
            session.expunge(task)
    finally:
        organization_id_var.reset(token_org)
        principal_id_var.reset(token_pr)
    assert pending and pending[0].is_system is True and pending[0].actor_user_id is None
    assert pending[0].created_by_user_id == task.created_by_user_id and pending[0].activity_type == "TASK_CREATED"


# --------------------------------------------------------------- workflows
def _move_session(task: Task, source: Any, target: Any, assignee_member: bool):
    def responder(sql: str):
        if is_get_task(sql):
            return [(task,)]
        if sql.startswith("SELECT memberships.id"):
            return [(uuid4(),)] if assignee_member else []
        if sql.startswith("SELECT office_tasks.id \nFROM office_tasks"):
            return []
        if sql.startswith("UPDATE"):
            return [] if "assignee_user_id" not in sql else [(1,)]
        return None

    return RecordingSession(responder=responder, objects={("Workspace", source.id): source, ("Workspace", target.id): target})


def test_move_workspace_checks_both_workspaces_and_moves_children(monkeypatch: pytest.MonkeyPatch) -> None:
    source = SimpleNamespace(id=WS, organization_id=TEST_ORG_ID, workspace_type="OFFICE", status="ACTIVE", name="Finance")
    target = SimpleNamespace(id=uuid4(), organization_id=TEST_ORG_ID, workspace_type="OFFICE", status="ACTIVE", name="Projects")
    checked: list[tuple[UUID, str]] = []

    class FakeAuthz:
        def __init__(self, session):
            pass

        async def require(self, user_id, workspace_id, permission):
            checked.append((workspace_id, permission))

    monkeypatch.setattr(workflows, "AuthorizationService", FakeAuthz)
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    task = make_task(assigned_to_user_id=OTHER, project_id=uuid4())
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.move_workspace(_move_session(task, source, target, False), scope, task.id, target.id))
    assert exc.value.code == "TASK_ASSIGNEE_NOT_IN_TARGET"
    session = _move_session(task, source, target, False)
    result = asyncio.run(workflows.move_workspace(session, scope, task.id, target.id, unassign_if_not_member=True, reason="Re-org"))
    assert checked[-2:] == [(WS, "office.task.manage"), (target.id, "office.task.manage")]
    assert task.workspace_id == target.id and task.assigned_to_user_id is None and task.project_id is None
    updates = [sql for sql in session.sql if sql.startswith("UPDATE")]
    for table in ("task_details", "task_subtasks", "task_checklist_items", "task_links", "task_comments", "task_attachments",
                  "task_time_entries", "task_activity", "task_dependencies", "task_reminders", "task_collaborators"):
        assert any(sql.startswith(f"UPDATE {table} ") for sql in updates), table
    assert any("document_workspace_id" in sql for sql in updates)
    moved = [r for r in session.added if isinstance(r, TaskActivity)]
    assert moved and moved[0].activity_type == "MOVED_WORKSPACE" and moved[0].previous_value == "Finance" and moved[0].new_value == "Projects"
    assert "Re-org" in (moved[0].summary or "") and result["workspace_id"] == target.id
    other_org = SimpleNamespace(id=uuid4(), organization_id=uuid4(), workspace_type="OFFICE", status="ACTIVE", name="X")
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.move_workspace(_move_session(make_task(), source, other_org, True), scope, uuid4(), other_org.id))
    assert exc.value.code == "WORKSPACE_NOT_FOUND"
    personal = SimpleNamespace(id=uuid4(), organization_id=TEST_ORG_ID, workspace_type="PERSONAL", status="ACTIVE", name="Me")
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.move_workspace(_move_session(make_task(), source, personal, True), scope, uuid4(), personal.id))
    assert exc.value.code == "OFFICE_WORKSPACE_REQUIRED"
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.move_workspace(_move_session(make_task(), source, source, True), scope, uuid4(), WS))
    assert exc.value.code == "TASK_ALREADY_IN_WORKSPACE"


def test_follow_up_link_and_activity() -> None:
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    original = make_task(reference_code="TSK-OLD", due_at=NOW - timedelta(days=3))
    follow = make_task(reference_code="TSK-NEW")
    title, due = workflows.follow_up_defaults(original, NOW, None, None)
    assert title == "Follow-up: Prepare GST return" and due == NOW + timedelta(days=1)
    tasks = iter([original, follow])

    def responder(sql: str):
        if is_get_task(sql):
            return [(next(tasks),)]
        return None

    session = RecordingSession(responder=responder)
    asyncio.run(workflows.link_follow_up(session, scope, original.id, follow.id, "Chase client"))
    links = [r for r in session.added if isinstance(r, TaskLink)]
    assert links and links[0].target_type == "TASK" and links[0].relationship == "FOLLOW_UP" and links[0].target_id == original.id
    assert links[0].task_id == follow.id
    acts = [r for r in session.added if isinstance(r, TaskActivity)]
    assert {a.task_id for a in acts} == {original.id, follow.id} and all(a.activity_type == "FOLLOW_UP_CREATED" for a in acts)


def test_apply_template_tracks_usage_and_seeds_checklist() -> None:
    from app.modules.tasks.models import TaskChecklistItem as Item
    from app.modules.work_screens.models import WorkTaskTemplate

    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    task = make_task()
    template = WorkTaskTemplate(id=uuid4(), organization_id=TEST_ORG_ID, name="GST filing", title_template="GST", status="ACTIVE",
                                estimated_minutes=90, checklist="Collect invoices\n- Reconcile\n\nFile return", deleted_at=None)
    detail = make_detail()
    detail.template_id = None

    def responder(sql: str):
        if is_get_task(sql):
            return [(task,)]
        if "FROM task_details" in sql and "WHERE task_details.task_id =" in sql:
            return [(detail,)]
        if sql.startswith("SELECT count(task_checklist_items.id)"):
            return [(0,)]
        return None

    session = RecordingSession(responder=responder, objects={("WorkTaskTemplate", template.id): template})
    asyncio.run(workflows.apply_template(session, scope, task.id, template.id))
    assert detail.template_id == template.id and detail.estimated_minutes == 90
    items = [r for r in session.added if isinstance(r, Item)]
    assert [i.title for i in items] == ["Collect invoices", "Reconcile", "File return"]
    session2 = RecordingSession()
    asyncio.run(workflows.template_usage(session2, TEST_ORG_ID))
    assert "GROUP BY task_details.template_id" in session2.sql[0]


def test_snooze_uses_settings_and_respects_switch() -> None:
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    reminder = _reminder()
    config = {"reminders": {**CONFIG_DEFAULTS["reminders"], "snooze_minutes": 30}}
    session = RecordingSession(objects={("TaskReminder", reminder.id): reminder})
    asyncio.run(workflows.snooze_reminder(session, scope, reminder.id, None, config))
    assert reminder.status == "SNOOZED" and reminder.snoozed_until is not None
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.snooze_reminder(session, scope, reminder.id, None, {"reminders": {"snooze_enabled": False}}))
    assert exc.value.code == "TASK_SNOOZE_DISABLED"


def test_reminder_hook_applies_defaults() -> None:
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    task = make_task(assigned_to_user_id=OTHER)
    stored = SimpleNamespace(data={"reminders": {"default_before_minutes": 60, "email": False, "in_app": True}}, updated_at=None)

    def responder(sql: str):
        if is_get_task(sql):
            return [(task,)]
        if "FROM task_config" in sql:
            return [(stored,)]
        return None

    payload = asyncio.run(service.reminder_hook(RecordingSession(responder=responder), scope, {"task_id": task.id, "remind_at": NOW}))
    assert payload["notify_before_minutes"] == 60 and payload["channels"] == ["IN_APP"] and payload["recipient_user_id"] == OTHER


def test_attachment_read_exposes_document_workspace() -> None:
    from app.modules.tasks.schemas import AttachmentRead

    assert "document_workspace_id" in AttachmentRead.model_fields
    assert "document_workspace_id" in TaskAttachment.__table__.c


# ======================================= owner-decision follow-ups (2026-10-16)
def test_move_workspace_copies_attachment_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.files_documents.service as fd

    source = SimpleNamespace(id=WS, organization_id=TEST_ORG_ID, workspace_type="OFFICE", status="ACTIVE", name="Finance")
    target = SimpleNamespace(id=uuid4(), organization_id=TEST_ORG_ID, workspace_type="OFFICE", status="ACTIVE", name="Projects")

    class FakeAuthz:
        def __init__(self, session):
            pass

        async def require(self, *a, **k):
            return None

    copies: list[tuple] = []
    mode = {"error": None}

    class FakeDocs:
        def __init__(self, session):
            pass

        async def copy_to_workspace(self, actor, origin, document_id, target_id, *, organization_id, reason=None):
            if mode["error"]:
                raise mode["error"]
            copies.append((origin, document_id, target_id))
            return SimpleNamespace(id=uuid4())

    monkeypatch.setattr(workflows, "AuthorizationService", FakeAuthz)
    monkeypatch.setattr(fd, "DocumentService", FakeDocs)
    scope = ResolvedScope(ME, TEST_ORG_ID, None)

    def run(error=None):
        task = make_task()
        doc_id = uuid4()
        attachment = TaskAttachment(id=uuid4(), task_id=task.id, document_id=doc_id, document_workspace_id=WS, workspace_id=WS, version=1,
                                    file_name="gst.pdf", organization_id=TEST_ORG_ID)
        mode["error"] = error
        base = _move_session(task, source, target, True)
        inner = base.responder

        def responder(sql: str):
            if sql.startswith("SELECT task_attachments."):
                return [(attachment,)]
            return inner(sql)

        base.responder = responder

        class Nested:
            async def __aenter__(self):
                return None

            async def __aexit__(self, *exc):
                return False

        base.begin_nested = lambda: Nested()
        result = asyncio.run(workflows.move_workspace(base, scope, task.id, target.id))
        return attachment, doc_id, result

    attachment, doc_id, result = run()
    assert copies[-1] == (WS, doc_id, target.id)
    assert attachment.document_id != doc_id and attachment.document_workspace_id == target.id
    assert any("copied" in n for n in result["notes"])
    attachment, doc_id, result = run(AppError(code="DOCUMENT_CONTENT_UNAVAILABLE", title="x", detail="x", status_code=409))
    assert attachment.document_id == doc_id and any("kept in the old workspace" in n for n in result["notes"])
    with pytest.raises(AppError) as exc:
        run(AppError(code="PERMISSION_DENIED", title="x", detail="x", status_code=403))
    assert exc.value.code == "TASK_ATTACHMENT_COPY_FORBIDDEN"


def test_document_service_has_server_side_copy() -> None:
    import inspect

    from app.modules.files_documents.service import DocumentService

    sig = inspect.signature(DocumentService.copy_to_workspace)
    assert {"source_workspace_id", "document_id", "target_workspace_id", "organization_id"} <= set(sig.parameters)


def _fields():
    region = TaskCustomField(id=uuid4(), name="Region", field_type="DROPDOWN", options=["North"], status="ACTIVE", required=True)
    dept = TaskCustomField(id=uuid4(), name="Department", field_type="TEXT", options=[], status="ACTIVE", required=True)
    note = TaskCustomField(id=uuid4(), name="Note", field_type="TEXT", options=[], status="ACTIVE", required=False)
    return region, dept, note


def test_required_fields_on_new_tasks_accept_names_and_list_missing() -> None:
    region, dept, note = _fields()
    fields = [region, dept, note]
    assert workflows.resolve_field_keys(fields, {"region": "North", str(note.id): "x"}) == {str(region.id): "North", str(note.id): "x"}
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.validate_new_task_values(RecordingSession(), TEST_ORG_ID, {"Region": "North"}, fields=fields))
    assert exc.value.code == "TASK_CUSTOM_FIELD_REQUIRED" and exc.value.status_code == 422 and "Department" in exc.value.detail
    ok = asyncio.run(workflows.validate_new_task_values(RecordingSession(), TEST_ORG_ID, {"Region": "North", "Department": "Tax"}, fields=fields))
    assert ok == {str(region.id): "North", str(dept.id): "Tax"}
    assert asyncio.run(workflows.validate_new_task_values(RecordingSession(), TEST_ORG_ID, None, fields=[])) == {}


def test_apply_template_requires_custom_fields() -> None:
    from app.modules.work_screens.models import WorkTaskTemplate

    region, _dept, _note = _fields()
    scope = ResolvedScope(ME, TEST_ORG_ID, None)
    task = make_task()
    template = WorkTaskTemplate(id=uuid4(), organization_id=TEST_ORG_ID, name="GST", title_template="GST", status="ACTIVE", deleted_at=None)
    detail = make_detail()

    def responder(sql: str):
        if is_get_task(sql):
            return [(task,)]
        if "FROM task_details" in sql and "WHERE task_details.task_id =" in sql:
            return [(detail,)]
        if "FROM task_custom_fields" in sql:
            return [(region,)]
        return None

    session = RecordingSession(responder=responder, objects={("WorkTaskTemplate", template.id): template})
    with pytest.raises(AppError) as exc:
        asyncio.run(workflows.apply_template(session, scope, task.id, template.id))
    assert exc.value.code == "TASK_CUSTOM_FIELD_REQUIRED"


class _TxnSession(RecordingSession):
    def begin(self):
        class Txn:
            async def __aenter__(self_inner):
                return None

            async def __aexit__(self_inner, *exc):
                return False

        return Txn()


def test_round_one_create_enforces_required_custom_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.dependencies import get_db_session
    from app.modules.work_screens import router as round_one

    region, _dept, _note = _fields()

    async def fake_authorize(session, ref, permission, **_kw):
        return ResolvedScope(TEST_USER_ID, TEST_ORG_ID, None)

    async def fake_ensure(session, org_id, workspace_id):
        return None

    async def fake_fields(session, org_id):
        return [region]

    created: list[Any] = []

    class FakeOffice:
        def __init__(self, session):
            pass

        async def create_task(self, actor, workspace_id, payload):
            created.append(payload)
            raise AssertionError("must not be reached")

    monkeypatch.setattr(round_one, "authorize", fake_authorize)
    monkeypatch.setattr(round_one, "ensure_workspace_in_organization", fake_ensure)
    monkeypatch.setattr(workflows, "active_custom_fields", fake_fields)
    monkeypatch.setattr(round_one, "OfficeCoreService", FakeOffice)

    async def session_dep():
        yield _TxnSession()

    from app.core.exception_handlers import install_exception_handlers

    client = build_test_client(*round_one.routers, overrides={get_db_session: session_dep})
    install_exception_handlers(client.app)
    response = client.post("/api/v1/tasks/items", json={"workspace_id": str(WS), "title": "x"})
    assert response.status_code == 422, response.text
    assert "Region" in response.text and not created
    response = client.post("/api/v1/tasks/items", json={"workspace_id": str(WS), "title": "x", "custom_values": {"Region": "South"}})
    assert response.status_code == 422 and not created  # not one of the dropdown options


def test_import_row_carries_custom_values() -> None:
    assert ImportRow(title="x", custom_values={"Region": "North"}).custom_values == {"Region": "North"}
    from app.modules.tasks.schemas import FollowUpIn

    assert FollowUpIn().custom_values is None

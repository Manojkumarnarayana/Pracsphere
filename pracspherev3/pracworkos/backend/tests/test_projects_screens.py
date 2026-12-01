"""Projects section (19.00 - 19.28): route table, schemas, aggregation rules, hooks and operations."""

from __future__ import annotations

import asyncio
import importlib.util
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from app.core.problem_details import AppError
from app.modules.projects import actions, activity_hooks, analytics as an, hooks
from app.modules.projects import models as m
from app.modules.projects import schemas as s
from app.modules.projects.catalog import BY_PATH, RESOURCES
from app.modules.projects.router import CONFIGS, routers
from app.modules.projects.schemas_extra import ArchiveBody, DecisionBody, GenerateReportBody
from app.shared.crud import ScopeRef
from app.shared.testing import TEST_ORG_ID, TEST_USER_ID, build_test_client

PID = "00000000-0000-4000-8000-0000000000c1"
TODAY = date(2026, 10, 8)


def run(coro):
    return asyncio.run(coro)


def _signatures() -> set[tuple[str, str]]:
    from app.api.domain_routers import _route_signatures

    found: set[tuple[str, str]] = set()
    for router in routers:
        found |= set(_route_signatures(router))
    return found


# ------------------------------------------------------------------ routes and permissions
def test_route_table_covers_every_resource_and_extras() -> None:
    sigs = _signatures()
    for spec in RESOURCES:
        path = f"/projects/{spec['path']}"
        for method, suffix in (
            ("GET", ""), ("POST", ""), ("GET", "/stats"), ("GET", "/{record_id}"),
            ("PATCH", "/{record_id}"), ("DELETE", "/{record_id}"), ("POST", "/{record_id}/restore"),
        ):
            assert (method, path + suffix) in sigs, (method, path + suffix)
    for method, path in (
        ("GET", "/projects/portfolio"), ("GET", "/projects/completed-summary"), ("GET", "/projects/my-projects"),
        ("GET", "/projects/project-list"), ("GET", "/projects/health"), ("GET", "/projects/gantt"),
        ("GET", "/projects/calendar"), ("GET", "/projects/dependency-graph"), ("GET", "/projects/budget-overview"),
        ("GET", "/projects/time-overview"), ("GET", "/projects/team-overview"), ("GET", "/projects/ticket-overview"),
        ("GET", "/projects/risk-overview"), ("GET", "/projects/report-overview"), ("GET", "/projects/activity-feed"),
        ("GET", "/projects/templates-overview"), ("GET", "/projects/settings-overview"),
        ("GET", "/projects/insights/{path}"), ("GET", "/projects/projects/{project_id}/summary"),
        ("POST", "/projects/projects/{project_id}/complete"), ("POST", "/projects/projects/{project_id}/archive"),
        ("POST", "/projects/projects/{project_id}/unarchive"), ("POST", "/projects/approvals/{approval_id}/decision"),
        ("POST", "/projects/templates/{template_id}/instantiate"), ("POST", "/projects/reports/generate"),
        ("POST", "/projects/settings/seed-defaults"),
    ):
        assert (method, path) in sigs, (method, path)


def test_no_duplicate_routes() -> None:
    from app.api.domain_routers import _route_signatures

    mine: list[tuple[str, str]] = []
    for router in routers:
        mine += list(_route_signatures(router))
    assert len(mine) == len(set(mine))


def test_permission_keys_are_namespaced_per_resource_and_organization_scoped() -> None:
    for config in CONFIGS.values():
        assert config.scope == "organization"
        assert config.read_key == f"projects.{config.resource}.read"
        assert config.write_key == f"projects.{config.resource}.manage"
        assert config.before_create is not None


def test_migration_registers_every_permission_key_and_revision_chain() -> None:
    path = Path(__file__).resolve().parents[1] / "migrations/versions/20261008_projects_screens.py"
    spec = importlib.util.spec_from_file_location("projects_screens_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    keys = {k for k, _r, _a in module.ALL_KEYS}
    for config in CONFIGS.values():
        assert config.read_key in keys and config.write_key in keys
    assert "projects.approval.decide" in keys and "projects.report.generate" in keys
    assert module.revision == "projects_0001" and len(module.revision) <= 32
    assert module.down_revision == "20260927_0030"


def test_models_have_one_table_per_resource_with_org_scope() -> None:
    tables = {spec["table"] for spec in RESOURCES}
    assert len(tables) == len(RESOURCES) == 24
    for spec in RESOURCES:
        model = getattr(m, f"Prj{spec['cls']}")
        assert model.__tablename__ == spec["table"]
        assert hasattr(model, "organization_id") and hasattr(model, "workspace_id")
        assert hasattr(model, "deleted_at") and hasattr(model, "version")


# ------------------------------------------------------------------ schemas
def test_create_schema_requires_project_and_validates_enums() -> None:
    ok = s.TaskCreate(project_id=PID, title="Implement 2FA")
    assert ok.status == "TODO" and ok.priority == "MEDIUM" and ok.completion_pct == 0
    with pytest.raises(ValidationError):
        s.TaskCreate(title="no project")
    with pytest.raises(ValidationError):
        s.TaskCreate(project_id=PID, title="")
    with pytest.raises(ValidationError):
        s.TaskCreate(project_id=PID, title="x", status="NOPE")
    with pytest.raises(ValidationError):
        s.TaskCreate(project_id=PID, title="x", completion_pct=101)
    with pytest.raises(ValidationError):
        s.TaskCreate(project_id=PID, title="x", surprise=1)


def test_project_create_schema_hides_internal_fields() -> None:
    body = s.ProjectCreate(name="Prac2FA", budget_planned=120000)
    dumped = body.model_dump()
    for internal in ("owner_user_id", "completed_on", "archive_state", "archived_on", "archive_reason"):
        assert internal not in dumped
    with pytest.raises(ValidationError):
        s.ProjectCreate(name="x", archive_state="ARCHIVED")
    with pytest.raises(ValidationError):
        s.ProjectCreate(name="x", progress=-1)
    with pytest.raises(ValidationError):
        s.ProjectCreate(name="x", rating=6)


def test_update_schema_is_partial_forbids_immutables_and_rejects_null_for_required() -> None:
    body = s.TaskUpdate(status="DONE", version=3)
    assert body.model_dump(exclude_unset=True) == {"status": "DONE", "version": 3}
    with pytest.raises(ValidationError):
        s.TaskUpdate(project_id=PID)  # project is create-only
    with pytest.raises(ValidationError):
        s.TaskUpdate(status=None)
    with pytest.raises(ValidationError):
        s.ProjectUpdate(code="PRJ-999")  # codes are immutable
    assert s.TaskUpdate(description=None).model_dump(exclude_unset=True) == {"description": None}


def test_url_fields_only_accept_http_links() -> None:
    assert s.DocumentCreate(project_id=PID, name="a", file_url="https://x.test/a.pdf").file_url
    with pytest.raises(ValidationError):
        s.DocumentCreate(project_id=PID, name="a", file_url="javascript:alert(1)")


def test_signed_numbers_allow_negative_budget_impact_but_not_amounts() -> None:
    assert s.ChangeRequestCreate(project_id=PID, title="t", budget_impact=-50000).budget_impact == -50000
    with pytest.raises(ValidationError):
        s.BudgetEntryCreate(project_id=PID, description="d", amount=-1, entry_date=TODAY)


def test_extra_bodies() -> None:
    assert DecisionBody(decision="APPROVED").note is None
    with pytest.raises(ValidationError):
        DecisionBody(decision="MAYBE")
    with pytest.raises(ValidationError):
        ArchiveBody(status="PLANNED")
    assert GenerateReportBody().report_type == "PROGRESS"


def test_route_contract_validation_returns_422() -> None:
    client = build_test_client(*routers)
    assert client.post("/api/v1/projects/tasks", json={"title": "no project"}).status_code == 422
    assert client.post("/api/v1/projects/projects", json={"name": ""}).status_code == 422
    assert client.get("/api/v1/projects/project-list?view=bogus").status_code == 422
    assert client.get("/api/v1/projects/gantt").status_code == 422  # project_id is required
    assert client.post("/api/v1/projects/approvals/not-a-uuid/decision", json={"decision": "APPROVED"}).status_code == 422


# ------------------------------------------------------------------ analytics
def _project(**kw):
    base = dict(id=uuid4(), name="P", subtitle=None, status="IN_PROGRESS", health="ON_TRACK", priority="MEDIUM", progress=50,
                start_date=date(2026, 9, 1), due_date=date(2026, 12, 1), owner_name="Sai", workspace_id=None,
                archive_state="ACTIVE", created_at=datetime(2026, 9, 5, tzinfo=UTC), budget_planned=None,
                estimated_hours=None, completed_on=None, rating=None, outcome=None)
    base.update(kw)
    return base


def test_effective_state_rules() -> None:
    assert an.effective_state(_project(status="COMPLETED"), TODAY) == "COMPLETED"
    assert an.effective_state(_project(status="ON_HOLD"), TODAY) == "ON_HOLD"
    assert an.effective_state(_project(due_date=date(2026, 10, 1)), TODAY) == "DELAYED"
    assert an.effective_state(_project(health="AT_RISK"), TODAY) == "AT_RISK"
    assert an.effective_state(_project(due_date=None), TODAY) == "ON_TRACK"
    assert an.active_distribution_state(_project(status="PLANNED"), TODAY) == "PLANNED"
    assert an.active_distribution_state(_project(health="DELAYED"), TODAY) == "DELAYED"


def test_build_insights_due_windows_and_done_exclusion() -> None:
    spec = BY_PATH["tasks"]
    rows = [
        dict(id=1, title="late", status="IN_PROGRESS", task_type="BUG", due_date=date(2026, 10, 1), assignee_name="A", completion_pct=20),
        dict(id=2, title="soon", status="TODO", task_type="TASK", due_date=date(2026, 10, 12), assignee_name="A", completion_pct=0),
        dict(id=3, title="later", status="TODO", task_type="TASK", due_date=date(2026, 11, 2), assignee_name="B", completion_pct=0),
        dict(id=4, title="done", status="DONE", task_type="TASK", due_date=date(2026, 10, 3), assignee_name="B", completion_pct=100),
        dict(id=5, title="nodate", status="TODO", task_type="TASK", due_date=None, assignee_name=None, completion_pct=0),
    ]
    out = an.build_insights(spec, rows, TODAY)
    assert out["total"] == 5 and out["overdue"] == 1 and out["due_7_days"] == 1 and out["due_30_days"] == 2
    assert out["completed_this_month"] == 1
    assert out["by_status"] == {"IN_PROGRESS": 1, "TODO": 3, "DONE": 1}
    assert out["by_group"] == {"A": 2, "B": 2}
    assert [u["label"] for u in out["upcoming"]] == ["soon", "later"]
    assert out["avg_progress"] == 24
    assert an.build_insights(spec, [], TODAY)["total"] == 0


def test_build_insights_handles_missing_status_and_amounts() -> None:
    out = an.build_insights(BY_PATH["budget-entries"], [
        dict(id=1, description="a", category="DEVELOPMENT", status="PAID", amount=100, entry_date=date(2026, 10, 2)),
        dict(id=2, description="b", category="DESIGN", status="PENDING", amount=50, entry_date=date(2026, 10, 20)),
    ], TODAY)
    assert out["amount_total"] == 150 and out["amount_by_type"]["DEVELOPMENT"] == 100
    notes = an.build_insights(BY_PATH["note-comments"], [dict(id=1, body="x", author_name="a", is_decision=False)], TODAY)
    assert notes["total"] == 1 and notes["by_status"] == {}


def test_portfolio_summary_counts_and_distributions() -> None:
    p1 = _project(name="A", status="IN_PROGRESS", priority="HIGH", owner_name="Sai")
    p2 = _project(name="B", status="PLANNED", health="AT_RISK", owner_name="Sai")
    p3 = _project(name="C", status="IN_PROGRESS", due_date=date(2026, 9, 30), owner_name="Naga")
    p4 = _project(name="D", status="COMPLETED")
    p5 = _project(name="E", archive_state="ARCHIVED")
    ms = [dict(id=1, project_id=p1["id"], name="Beta", status="ON_TRACK", target_date=date(2026, 10, 20)),
          dict(id=2, project_id=p1["id"], name="Done", status="COMPLETED", target_date=date(2026, 10, 10)),
          dict(id=3, project_id=p5["id"], name="Archived", status="ON_TRACK", target_date=date(2026, 10, 12))]
    tasks = [dict(id=1, project_id=p1["id"], status="TODO", due_date=date(2026, 10, 1)),
             dict(id=2, project_id=p1["id"], status="DONE", due_date=date(2026, 10, 1)),
             dict(id=3, project_id=p5["id"], status="TODO", due_date=None)]
    out = an.portfolio_summary([p1, p2, p3, p4, p5], ms, tasks, TODAY)
    k = out["kpis"]
    assert k["total"] == 4 and k["on_track"] == 1 and k["at_risk"] == 1 and k["delayed"] == 1 and k["completed"] == 1
    assert k["active"] == 3 and k["planned"] == 1 and k["in_progress"] == 2 and k["high_priority"] == 1
    assert out["active_distribution"] == {"PLANNED": 0, "IN_PROGRESS": 1, "AT_RISK": 1, "DELAYED": 1}
    assert [x["name"] for x in out["upcoming_milestones"]] == ["Beta"]
    assert out["tasks"] == {"total": 2, "by_status": {"TODO": 1, "DONE": 1}, "overdue": 1}
    assert {w["owner"] for w in out["workload"]} == {"Sai", "Naga"}


def test_completed_summary_success_rate_and_duration() -> None:
    done = [
        _project(status="COMPLETED", start_date=date(2026, 1, 1), due_date=date(2026, 3, 1), completed_on=date(2026, 2, 20), rating=4.8, outcome="Launched"),
        _project(status="COMPLETED", start_date=date(2026, 1, 1), due_date=date(2026, 2, 1), completed_on=date(2026, 3, 1), rating=4.0, outcome="Launched"),
        _project(status="IN_PROGRESS"),
    ]
    out = an.completed_summary(done, 7, TODAY)
    assert out["total"] == 2 and out["on_time"] == 1 and out["success_rate"] == 50
    assert out["avg_duration_days"] == round((50 + 59) / 2)
    assert out["avg_rating"] == 4.4 and out["archived_documents"] == 7
    assert out["completion_trend"] == {"2026-02": 1, "2026-03": 1} and out["outcomes"] == {"Launched": 2}


def test_build_health_indicator_scoring() -> None:
    healthy = _project(name="H", budget_planned=1000)
    critical = _project(name="C", status="IN_PROGRESS", due_date=date(2026, 10, 1), budget_planned=1000)
    risky = _project(name="R", health="AT_RISK")
    ms = [dict(id=1, project_id=healthy["id"], status="COMPLETED", target_date=date(2026, 9, 1)),
          dict(id=2, project_id=critical["id"], status="ON_TRACK", target_date=date(2026, 9, 20))]
    risks = [dict(id=1, project_id=risky["id"], status="OPEN"), dict(id=2, project_id=risky["id"], status="RESOLVED")]
    out = an.build_health([healthy, critical, risky], ms, risks,
                          {str(critical["id"]): 1500.0, str(healthy["id"]): 100.0}, {str(critical["id"]): 90.0}, TODAY)
    rows = {r["name"]: r for r in out["rows"]}
    assert rows["H"]["health"] == "HEALTHY" and rows["H"]["milestones_done"] == 1
    assert rows["C"]["health"] == "CRITICAL" and rows["C"]["budget_health"] == "OVER_BUDGET" and rows["C"]["workload"] == "OVERLOADED"
    assert rows["R"]["health"] == "AT_RISK" and rows["R"]["active_risks"] == 1
    assert out["distribution"] == {"HEALTHY": 1, "AT_RISK": 1, "CRITICAL": 1}
    assert out["milestone_status"] == {"COMPLETED": 1, "IN_PROGRESS": 0, "DELAYED": 1}


def test_budget_overview_variance_matches_mock_formula() -> None:
    p = _project(budget_planned=200000)
    entries = [
        dict(id=1, project_id=p["id"], entry_type="ACTUAL", category="DEVELOPMENT", amount=150000, entry_date=date(2026, 9, 1), status="PAID", description="a"),
        dict(id=2, project_id=p["id"], entry_type="COMMITTED", category="DESIGN", amount=40000, entry_date=date(2026, 10, 1), status="SCHEDULED", description="b"),
        dict(id=3, project_id=p["id"], entry_type="EXPENSE", category="TOOLS_LICENSES", amount=25000, entry_date=date(2026, 10, 15), status="DUE_SOON", description="c"),
    ]
    out = an.budget_overview([p], entries, TODAY)
    row = out["rows"][0]
    assert row["variance"] == 200000 - 215000 and row["budget_status"] == "OVER_BUDGET"
    assert out["totals"]["spend"] == 215000 and out["totals"]["actual_pct"] == 75
    assert out["trend"][-1]["cumulative"] == 215000
    assert [u["description"] for u in out["upcoming_payments"]] == ["b", "c"]
    assert an.budget_overview([], [], TODAY)["totals"]["planned"] == 0


def test_time_overview_billable_and_variance() -> None:
    p = _project(estimated_hours=100)
    entries = [
        dict(id=1, project_id=p["id"], hours=60, billable=True, member_name="Sai", entry_date=date(2026, 10, 2), task_name="API"),
        dict(id=2, project_id=p["id"], hours=40, billable=False, member_name="Naga", entry_date=date(2026, 9, 2), task_name="API"),
    ]
    out = an.time_overview([p], entries, TODAY)
    row = out["rows"][0]
    assert row["logged_hours"] == 100 and row["variance_hours"] == 0 and row["billable_pct"] == 60
    assert out["totals"]["this_month"] == 60 and out["totals"]["active_members"] == 2
    assert out["by_task"][0]["logged"] == 100


def test_team_and_risk_overviews() -> None:
    team = an.team_overview([
        dict(id=1, name="A", role="PROJECT_OWNER", availability="AVAILABLE", workload_pct=70, status="ACTIVE", responsibilities="own"),
        dict(id=2, name="B", role="DEVELOPER", availability="BUSY", workload_pct=90, status="ACTIVE", responsibilities=None),
        dict(id=3, name="C", role="DEVELOPER", availability="AWAY", workload_pct=10, status="INACTIVE", responsibilities=None),
    ])
    assert team["total"] == 3 and team["active"] == 2 and team["owners"] == 1 and team["avg_workload"] == 80
    assert team["workload"][0]["name"] == "B"
    # A person on two projects is one workload row with the average workload across them.
    shared = an.team_overview([
        dict(id=1, name="Ravi", email="ravi@x.in", role="ANALYST", availability="AVAILABLE", workload_pct=40, status="ACTIVE"),
        dict(id=2, name="Ravi", email="RAVI@x.in", role="ANALYST", availability="AVAILABLE", workload_pct=30, status="ACTIVE"),
        dict(id=3, name="Mohan", email=None, role="ANALYST", availability="AVAILABLE", workload_pct=50, status="ACTIVE"),
    ])
    assert shared["people"] == 2 and shared["active"] == 3
    assert shared["workload"][0] == {"id": "3", "name": "Mohan", "workload_pct": 50, "projects": 1}
    assert shared["workload"][1] == {"id": "1", "name": "Ravi", "workload_pct": 35, "projects": 2}
    matrix = an.risk_matrix([
        dict(item_type="RISK", status="OPEN", severity="HIGH", probability="HIGH", impact="HIGH"),
        dict(item_type="ISSUE", status="ESCALATED", severity="MEDIUM", probability="LOW", impact="HIGH"),
        dict(item_type="RISK", status="RESOLVED", severity="LOW", probability="LOW", impact="LOW"),
    ])
    assert matrix["open_risks"] == 1 and matrix["open_issues"] == 1 and matrix["high_severity"] == 1
    assert matrix["matrix"]["HIGH"]["HIGH"] == 1 and matrix["matrix"]["LOW"]["HIGH"] == 1 and matrix["matrix"]["LOW"]["LOW"] == 0
    assert matrix["at_risk_escalated"] == 1


def test_ticket_sla_state_and_overview() -> None:
    now = datetime(2026, 10, 8, 12, tzinfo=UTC)
    assert an.ticket_sla_state(dict(status="OPEN", sla_due_at=now - timedelta(hours=1)), now) == "BREACHED"
    assert an.ticket_sla_state(dict(status="OPEN", sla_due_at=now + timedelta(hours=5)), now) == "AT_RISK"
    assert an.ticket_sla_state(dict(status="OPEN", sla_due_at=now + timedelta(days=3)), now) == "ON_TIME"
    assert an.ticket_sla_state(dict(status="RESOLVED", sla_due_at=now, resolved_at=now - timedelta(hours=2)), now) == "ON_TIME"
    assert an.ticket_sla_state(dict(status="RESOLVED", sla_due_at=now - timedelta(hours=3), resolved_at=now), now) == "BREACHED"
    assert an.ticket_sla_state(dict(status="OPEN", sla_due_at=None), now) == "ON_TIME"
    rows = [dict(id=1, title="a", ticket_no="TKT-1001", priority="CRITICAL", status="OPEN", sla_due_at=now - timedelta(hours=1), resolved_at=None),
            dict(id=2, title="b", ticket_no="TKT-1002", priority="LOW", status="RESOLVED", sla_due_at=None, resolved_at=None)]
    out = an.ticket_overview(rows, now)
    assert out["total"] == 2 and out["open"] == 1 and out["resolved"] == 1 and out["high_priority"] == 1
    assert out["sla_performance"] == {"ON_TIME": 1, "BREACHED": 1, "AT_RISK": 0}


def test_gantt_groups_tasks_by_phase_and_plots_milestones() -> None:
    p = _project(start_date=date(2026, 9, 1), due_date=date(2026, 11, 30))
    tasks = [
        dict(id=1, phase="Planning", title="Req", assignee_name="A", status="DONE", start_date=date(2026, 9, 1), due_date=date(2026, 9, 5), completion_pct=100),
        dict(id=2, phase="Planning", title="Scope", assignee_name="B", status="DONE", start_date=date(2026, 9, 9), due_date=date(2026, 9, 14), completion_pct=100),
        dict(id=3, phase=None, title="Misc", assignee_name=None, status="TODO", start_date=None, due_date=date(2026, 11, 1), completion_pct=0),
    ]
    out = an.build_gantt(p, tasks, [dict(id=9, name="Go", target_date=date(2026, 11, 20), status="ON_TRACK")], [], TODAY)
    assert [ph["name"] for ph in out["phases"]] == ["Planning", "Tasks"]
    planning = out["phases"][0]
    assert planning["status"] == "DONE" and planning["progress"] == 100 and planning["duration_days"] == 14
    assert planning["tasks"][0]["wbs"] == "1.1" and planning["tasks"][0]["duration_days"] == 5
    assert out["phases"][1]["tasks"][0]["start"] == "2026-11-01"  # falls back to the due date
    assert out["totals"] == {"tasks": 3, "tasks_done": 2, "milestones": 1, "milestones_done": 0}
    assert out["range"] == {"start": "2026-09-01", "end": "2026-11-30"}


def test_calendar_window_and_counts() -> None:
    events = [dict(id=1, project_id=None, title="Kickoff", event_type="MEETING", start_at=datetime(2026, 10, 1, 10, tzinfo=UTC), end_at=None, all_day=False, status="SCHEDULED"),
              dict(id=2, project_id=None, title="Outside", event_type="OTHER", start_at=datetime(2026, 12, 1, tzinfo=UTC), end_at=None, all_day=False, status="SCHEDULED")]
    ms = [dict(id=3, project_id=uuid4(), name="Beta", target_date=date(2026, 10, 15), status="ON_TRACK")]
    tasks = [dict(id=4, project_id=uuid4(), title="T1", due_date=date(2026, 10, 9), status="TODO"),
             dict(id=5, project_id=uuid4(), title="T2", due_date=date(2026, 10, 9), status="DONE")]
    meetings = [dict(id=6, project_id=uuid4(), title="Design Review", meeting_type="DESIGN_REVIEW", start_at=datetime(2026, 10, 6, 15, tzinfo=UTC), end_at=None, status="SCHEDULED")]
    out = an.build_calendar(events, ms, tasks, meetings, date(2026, 9, 27), date(2026, 11, 7))
    assert out["counts"]["total"] == 4
    assert out["counts"]["milestones"] == 1 and out["counts"]["tasks"] == 1 and out["counts"]["meetings"] == 1 and out["counts"]["reviews"] == 1
    assert [i["title"] for i in out["items"]][0] == "Kickoff"


def test_would_create_cycle() -> None:
    edges = [("a", "b"), ("b", "c")]
    assert an.would_create_cycle(edges, "c", "a")
    assert an.would_create_cycle(edges, "a", "a")
    assert not an.would_create_cycle(edges, "a", "c")
    assert not an.would_create_cycle([], "x", "y")


def test_dependency_graph_critical_path_blocked_and_cycles() -> None:
    ids = {k: uuid4() for k in "abcd"}
    tasks = [
        dict(id=ids["a"], title="Req", status="DONE", start_date=date(2026, 10, 1), due_date=date(2026, 10, 5), priority="HIGH", blocked_reason=None, assignee_name="A"),
        dict(id=ids["b"], title="Frontend", status="IN_PROGRESS", start_date=date(2026, 10, 6), due_date=date(2026, 10, 25), priority="HIGH", blocked_reason=None, assignee_name="A"),
        dict(id=ids["c"], title="Backend", status="BLOCKED", start_date=date(2026, 10, 6), due_date=date(2026, 10, 10), priority="MEDIUM", blocked_reason="API creds", assignee_name="B"),
    ]
    ms = [dict(id=ids["d"], name="Launch", status="ON_TRACK", target_date=date(2026, 11, 1), priority="HIGH")]
    edges = [
        dict(id=1, predecessor_id=ids["a"], successor_id=ids["b"], dependency_type="FINISH_TO_START", scope="INTERNAL", lag_days=0),
        dict(id=2, predecessor_id=ids["a"], successor_id=ids["c"], dependency_type="FINISH_TO_START", scope="EXTERNAL", lag_days=0),
        dict(id=3, predecessor_id=ids["b"], successor_id=ids["d"], dependency_type="FINISH_TO_START", scope="INTERNAL", lag_days=0),
        dict(id=4, predecessor_id=uuid4(), successor_id=ids["d"], dependency_type="FINISH_TO_START", scope="INTERNAL", lag_days=0),  # dangling, ignored
    ]
    out = an.build_dependency_graph(tasks, ms, edges, TODAY)
    assert [step["label"] for step in out["critical_path"]] == ["Req", "Frontend", "Launch"]
    assert out["kpis"]["total_tasks"] == 3 and out["kpis"]["with_dependencies"] == 3
    assert out["kpis"]["blocked"] == 1 and out["kpis"]["external"] == 1 and len(out["edges"]) == 3
    assert out["blocked"][0]["reason"] == "API creds"
    first = out["nodes"][0]
    assert first["label"] == "Req" and first["level"] == 0 and first["successors"]
    assert not out["has_cycle"]
    cyc = an.build_dependency_graph(tasks[:2], [], [
        dict(id=1, predecessor_id=ids["a"], successor_id=ids["b"], dependency_type="FINISH_TO_START", scope="INTERNAL", lag_days=0),
        dict(id=2, predecessor_id=ids["b"], successor_id=ids["a"], dependency_type="FINISH_TO_START", scope="INTERNAL", lag_days=0),
    ], TODAY)
    assert cyc["has_cycle"]


def test_report_snapshot_sections() -> None:
    p = _project(progress=40)
    snap = an.report_snapshot(
        "TASKS", [p], [dict(status="DONE", due_date=date(2026, 10, 1)), dict(status="TODO", due_date=date(2026, 10, 1))],
        [], [], 0, 0, 0, 0, TODAY,
    )
    assert snap["overall_progress"] == 40 and snap["metrics"]["overdue"] == 1 and snap["metrics"]["done"] == 1
    assert an.report_snapshot("BUDGET", [p], [], [], [], 30, 100, 0, 0, TODAY)["metrics"]["variance"] == 70


# ------------------------------------------------------------------ hooks (stubbed session)
class _Result:
    def __init__(self, value):
        self.value = value

    def scalar_one(self):
        return self.value

    def scalar_one_or_none(self):
        return self.value

    def first(self):
        return self.value

    def all(self):
        return self.value


class StubSession:
    """AsyncSession stand-in returning queued results from ``execute`` and recording writes."""

    def __init__(self, results=()):
        self.results = list(results)
        self.executed = []
        self.added = []
        self.flushed = 0

    async def execute(self, statement, params=None):
        self.executed.append(statement)
        return _Result(self.results.pop(0) if self.results else None)

    def add(self, row):
        self.added.append(row)

    async def flush(self):
        self.flushed += 1

    @asynccontextmanager
    async def begin(self):
        yield self


SCOPE = SimpleNamespace(user_id=TEST_USER_ID, organization_id=TEST_ORG_ID, workspace_id=None)


def test_format_code() -> None:
    assert hooks.format_code("PRJ", 7, 1) == "PRJ-007"
    assert hooks.format_code("TKT", 1042, 1001) == "TKT-1042"


def test_next_code_skips_taken_codes() -> None:
    # advisory lock, count (=2), then taken(PRJ-003), then free
    session = StubSession([None, 2, (uuid4(),), None])
    code = run(hooks.next_code(session, m.PrjProject, TEST_ORG_ID, "code", "PRJ", 1))
    assert code == "PRJ-004"


def test_before_create_assigns_code_owner_and_caller_name(monkeypatch) -> None:
    async def fake_name(_session, _user_id):
        return "Sai Kumar"

    monkeypatch.setattr(hooks.service, "display_name", fake_name)
    hook = hooks.make_before_create(BY_PATH["projects"])
    session = StubSession([None, 0, None])  # lock, count, free code
    out = run(hook(session, SCOPE, {"name": "P", "owner_name": None}))
    assert out["code"] == "PRJ-001" and out["owner_name"] == "Sai Kumar" and out["owner_user_id"] == TEST_USER_ID


def test_before_create_rejects_duplicate_code_and_missing_reference() -> None:
    hook = hooks.make_before_create(BY_PATH["projects"])
    with pytest.raises(AppError) as exc:
        run(hook(StubSession([(uuid4(),)]), SCOPE, {"name": "P", "code": "PRJ-001", "owner_name": "x"}))
    assert exc.value.status_code == 409
    task_hook = hooks.make_before_create(BY_PATH["tasks"])
    with pytest.raises(AppError) as missing:
        run(task_hook(StubSession([None]), SCOPE, {"project_id": uuid4(), "title": "t"}))
    assert missing.value.status_code == 404


def test_before_create_rejects_reference_from_another_project() -> None:
    project_id, other = uuid4(), uuid4()
    hook = hooks.make_before_create(BY_PATH["tasks"])
    session = StubSession([(project_id,), (other, other)])  # project exists, milestone belongs to a different project
    with pytest.raises(AppError) as exc:
        run(hook(session, SCOPE, {"project_id": project_id, "milestone_id": uuid4(), "title": "t"}))
    assert exc.value.code == "REFERENCE_PROJECT_MISMATCH"


def test_before_create_normalizes_done_tasks_and_checklist() -> None:
    project_id = uuid4()
    hook = hooks.make_before_create(BY_PATH["tasks"])
    out = run(hook(StubSession([(project_id,)]), SCOPE, {"project_id": project_id, "title": "t", "status": "DONE", "checklist_total": 2, "checklist_done": 5}))
    assert out["completion_pct"] == 100 and out["checklist_done"] == 2


def test_dependency_validation_rejects_cycles_and_duplicates() -> None:
    project_id, a, b = uuid4(), uuid4(), uuid4()
    values = {"project_id": project_id, "predecessor_kind": "TASK", "predecessor_id": b, "successor_kind": "TASK", "successor_id": a}

    async def go(existing):
        session = StubSession([(project_id,), (project_id,)])
        original = hooks.service.fetch

        async def fake_fetch(*_a, **_k):
            return existing

        hooks.service.fetch = fake_fetch
        try:
            await hooks.validate_dependency(session, SCOPE, values)
        finally:
            hooks.service.fetch = original

    with pytest.raises(AppError) as cycle:
        run(go([{"predecessor_id": a, "successor_id": b}]))
    assert cycle.value.code == "DEPENDENCY_CYCLE"
    with pytest.raises(AppError) as dup:
        run(go([{"predecessor_id": b, "successor_id": a}]))
    assert dup.value.code == "DEPENDENCY_EXISTS"
    run(go([]))  # a fresh edge is accepted


def test_dependency_validation_rejects_other_project_endpoints() -> None:
    values = {"project_id": uuid4(), "predecessor_kind": "TASK", "predecessor_id": uuid4(), "successor_kind": "MILESTONE", "successor_id": uuid4()}
    with pytest.raises(AppError) as exc:
        run(hooks.validate_dependency(StubSession([(uuid4(),)]), SCOPE, values))
    assert exc.value.code == "DEPENDENCY_ENDPOINT_INVALID"


# ------------------------------------------------------------------ operations
@pytest.fixture()
def authorized(monkeypatch):
    async def fake_authorize(_session, _ref, permission, **_kw):
        fake_authorize.permissions.append(permission)
        return SCOPE

    fake_authorize.permissions = []

    async def fake_audit(*_a, **_k):
        return None

    monkeypatch.setattr(actions, "authorize", fake_authorize)
    monkeypatch.setattr(actions, "record_audit_event", fake_audit)
    return fake_authorize


REF = ScopeRef(user_id=TEST_USER_ID, organization_id=TEST_ORG_ID)


def _model(cls, **kw):
    obj = cls(organization_id=TEST_ORG_ID, created_by_user_id=TEST_USER_ID)
    for key, value in kw.items():
        setattr(obj, key, value)
    obj.version = 1
    return obj


def test_complete_project_sets_progress_and_date(authorized) -> None:
    project = _model(m.PrjProject, id=uuid4(), name="P", status="IN_PROGRESS", progress=40, health="AT_RISK", completed_on=None)
    out = run(actions.complete_project(StubSession([project]), REF, project.id, TODAY))
    assert out.status == "COMPLETED" and out.progress == 100 and out.completed_on == TODAY and out.health == "ON_TRACK"
    assert out.version == 2 and authorized.permissions == ["projects.project.manage"]
    cancelled = _model(m.PrjProject, id=uuid4(), name="P", status="CANCELLED")
    with pytest.raises(AppError) as exc:
        run(actions.complete_project(StubSession([cancelled]), REF, cancelled.id))
    assert exc.value.status_code == 409
    with pytest.raises(AppError) as missing:
        run(actions.complete_project(StubSession([None]), REF, uuid4()))
    assert missing.value.status_code == 404


def test_archive_and_unarchive_state_machine(authorized) -> None:
    project = _model(m.PrjProject, id=uuid4(), name="P", status="IN_PROGRESS", archive_state="ACTIVE", completed_on=None)
    out = run(actions.archive_project(StubSession([project]), REF, project.id, ArchiveBody(status="COMPLETED", reason="done"), TODAY))
    assert out.archive_state == "ARCHIVED" and out.archived_on == TODAY and out.status == "COMPLETED" and out.completed_on == TODAY
    with pytest.raises(AppError) as twice:
        run(actions.archive_project(StubSession([project]), REF, project.id, ArchiveBody()))
    assert twice.value.code == "ALREADY_ARCHIVED"
    restored = run(actions.unarchive_project(StubSession([project]), REF, project.id))
    assert restored.archive_state == "ACTIVE" and restored.archived_on is None and restored.archive_reason is None
    with pytest.raises(AppError) as never:
        run(actions.unarchive_project(StubSession([project]), REF, project.id))
    assert never.value.code == "NOT_ARCHIVED"


def test_approval_decision_rules(authorized) -> None:
    approval = _model(m.PrjApproval, id=uuid4(), title="Plan", status="PENDING", decision_note=None, decided_at=None)
    out = run(actions.decide_approval(StubSession([approval]), REF, approval.id, DecisionBody(decision="APPROVED", note="ok")))
    assert out.status == "APPROVED" and out.decision_note == "ok" and out.decided_at is not None
    assert authorized.permissions == ["projects.approval.decide"]
    with pytest.raises(AppError) as exc:
        run(actions.decide_approval(StubSession([approval]), REF, approval.id, DecisionBody(decision="REJECTED")))
    assert exc.value.code == "APPROVAL_ALREADY_DECIDED"
    again = _model(m.PrjApproval, id=uuid4(), title="Plan", status="CHANGES_REQUESTED")
    assert run(actions.decide_approval(StubSession([again]), REF, again.id, DecisionBody(decision="APPROVED"))).status == "APPROVED"


def test_seed_default_settings_is_idempotent(authorized) -> None:
    created = run(actions.seed_default_settings(StubSession([0]), REF))
    assert created["created"] > 15 and created["existing"] == 0
    session = StubSession([3])
    assert run(actions.seed_default_settings(session, REF)) == {"created": 0, "existing": 3}
    assert session.added == []


def test_instantiate_template_creates_project_milestones_tasks_and_roles(authorized, monkeypatch) -> None:
    template = _model(m.PrjTemplate, id=uuid4(), name="Website", status="PUBLISHED", duration_weeks=8, category="IT_DIGITAL",
                      subtitle="Build", description="d", workspace_id=None)
    items = [
        _model(m.PrjTemplateItem, kind="PHASE", name="Design", offset_days=0, duration_days=10, sort_order=1, parent_name=None, role=None, description=None),
        _model(m.PrjTemplateItem, kind="TASK", name="Wireframes", offset_days=2, duration_days=3, sort_order=2, parent_name="Design", role=None, description=None),
        _model(m.PrjTemplateItem, kind="ROLE", name="QA Engineer", offset_days=0, duration_days=1, sort_order=3, parent_name=None, role="QA Engineer", description="Tests"),
    ]

    class Scalars:
        def __init__(self, rows):
            self.rows = rows

        def scalars(self):
            return iter(self.rows)

    class Session(StubSession):
        async def execute(self, statement, params=None):
            self.executed.append(statement)
            result = self.results.pop(0)
            return Scalars(result) if isinstance(result, list) else _Result(result)

    async def fake_code(*_a, **_k):
        return "PRJ-001"

    async def fake_name(*_a, **_k):
        return "Sai"

    monkeypatch.setattr(actions, "next_code", fake_code)
    monkeypatch.setattr(actions.service, "display_name", fake_name)
    session = Session([template, items])
    body = actions.InstantiateBody(name="Client site", start_date=date(2026, 10, 1))
    result = run(actions.instantiate_template(session, REF, template.id, body))
    assert result["code"] == "PRJ-001" and (result["milestones"], result["tasks"], result["members"]) == (1, 1, 1)
    project = session.added[0]
    assert project.due_date == date(2026, 10, 1) + timedelta(weeks=8) and project.template_id == template.id
    milestone, task, member = session.added[1:]
    assert milestone.target_date == date(2026, 10, 10)
    assert (task.start_date, task.due_date, task.phase) == (date(2026, 10, 3), date(2026, 10, 5), "Design")
    assert member.role == "QA_ENGINEER"
    archived = _model(m.PrjTemplate, id=uuid4(), name="Old", status="ARCHIVED", duration_weeks=1, category="OTHER", workspace_id=None)
    with pytest.raises(AppError) as exc:
        run(actions.instantiate_template(Session([archived]), REF, archived.id, body))
    assert exc.value.code == "TEMPLATE_ARCHIVED"


# ------------------------------------------------------------------ automatic activity
def _tracked(cls, **kw):
    return _model(cls, id=uuid4(), **kw)


def test_creation_activity_kinds() -> None:
    assert activity_hooks.describe_creation(_tracked(m.PrjDocument, name="d", status="DRAFT"))[0] == "UPLOAD"
    assert activity_hooks.describe_creation(_tracked(m.PrjNoteComment, body="hi"))[0] == "COMMENT"
    assert activity_hooks.describe_creation(_tracked(m.PrjApproval, title="a", status="PENDING"))[0] == "APPROVAL"
    assert activity_hooks.describe_creation(_tracked(m.PrjTask, title="t", status="TODO")) == ("CREATION", "Task created", "TODO")
    assert activity_hooks.describe_creation(object()) is None


def test_change_activity_kinds() -> None:
    from sqlalchemy.orm.attributes import set_committed_value

    task = _tracked(m.PrjTask, title="t")
    set_committed_value(task, "status", "IN_PROGRESS")
    set_committed_value(task, "assignee_name", "A")
    task.status = "DONE"
    assert activity_hooks.describe_change(task)[0] == "TASK_COMPLETION"
    other = _tracked(m.PrjTask, title="t")
    set_committed_value(other, "status", "TODO")
    set_committed_value(other, "assignee_name", "A")
    other.assignee_name = "B"
    assert activity_hooks.describe_change(other) == ("ASSIGNMENT", "Task assigned to B", None)
    project = _tracked(m.PrjProject, name="p")
    set_committed_value(project, "progress", 10)
    project.progress = 75
    assert activity_hooks.describe_change(project)[1] == "Project progress updated to 75%"
    quiet = _tracked(m.PrjTask, title="t")
    set_committed_value(quiet, "status", "TODO")
    assert activity_hooks.describe_change(quiet) is None


def test_before_flush_adds_activity_for_new_tracked_rows() -> None:
    project = _tracked(m.PrjProject, name="Prac2FA", status="PLANNED")
    project.id = None
    task = _tracked(m.PrjTask, title="t", status="TODO", project_id=uuid4())

    class FakeSession:
        new = [project, task, object()]
        dirty: list = []
        added: list = []

        def is_modified(self, _obj):
            return False

        def add(self, row):
            self.added.append(row)

    session = FakeSession()
    activity_hooks._before_flush(session, None, None)
    assert len(session.added) == 2
    created_project = next(a for a in session.added if a.item_type == "Project")
    assert created_project.project_id == project.id and project.id is not None
    assert created_project.created_by_user_id == TEST_USER_ID and created_project.organization_id == TEST_ORG_ID
    assert {a.activity_type for a in session.added} == {"CREATION"}
    assert isinstance(UUID(str(created_project.project_id)), UUID)


def test_activity_listener_installs_once() -> None:
    activity_hooks.install()
    activity_hooks.install()
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    assert event.contains(Session, "before_flush", activity_hooks._before_flush)


# ------------------------------------------------------------------ service queries
class _EmptyResult:
    def __iter__(self):
        return iter([])

    def scalar_one(self):
        return 0

    def scalar_one_or_none(self):
        return None

    def first(self):
        return None

    def all(self):
        return []

    def scalars(self):
        return iter([])


class _RecordingSession:
    def __init__(self):
        self.statements = []

    async def execute(self, statement, params=None):
        self.statements.append(statement)
        return _EmptyResult()

    async def get(self, *_a, **_k):
        return None


def test_every_service_query_builds_and_compiles_for_postgresql() -> None:
    from sqlalchemy.dialects import postgresql

    from app.modules.projects import service as sv

    org, user, pid = uuid4(), uuid4(), uuid4()
    session = _RecordingSession()

    async def go():
        await sv.portfolio(session, org)
        await sv.completed(session, org)
        await sv.my_projects(session, org, user)
        await sv.health(session, org, None, pid)
        await sv.budget(session, org, pid)
        await sv.time_tracking(session, org, None)
        await sv.team(session, org, pid)
        await sv.tickets(session, org, None)
        await sv.risks(session, org, pid)
        await sv.calendar(session, org, date(2026, 10, 1), date(2026, 11, 1), pid)
        await sv.activity_feed(session, org, project_id=pid, activity_type="UPDATE", q="x", limit=5, offset=0)
        await sv.reports_overview(session, org, pid)
        await sv.templates_overview(session, org)
        await sv.settings_overview(session, org)
        await sv.build_snapshot(session, org, "BUDGET", pid)
        await sv.list_projects_view(session, org, user, view="mine", q="a", filters={"status": "PLANNED"},
                                    archived_from=date(2026, 1, 1), sort="-due_date")
        for path, spec in BY_PATH.items():
            has_project = any(f["name"] == "project_id" for f in spec["fields"])
            await sv.resource_insights(session, org, path, pid if has_project else None)

    run(go())
    assert len(session.statements) > 60
    for statement in session.statements:
        assert str(statement.compile(dialect=postgresql.dialect()))
    with pytest.raises(AppError) as exc:
        run(sv.require_project(session, org, pid))
    assert exc.value.status_code == 404

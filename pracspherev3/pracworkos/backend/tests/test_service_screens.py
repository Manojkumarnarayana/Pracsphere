"""Service Tickets screens (mocks 20.xx, 26): routes, schemas, SLA rules, analytics, workflow logic."""

from __future__ import annotations

import ast
import asyncio
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api.domain_routers import _route_signatures
from app.core.problem_details import AppError
from app.modules.service_tickets import analytics, catalog
from app.modules.service_tickets import models as m
from app.modules.service_tickets import schemas as s
from app.modules.service_tickets import schemas_ext as ext
from app.modules.service_tickets import service as svc
from app.modules.service_tickets import service_core as core
from app.modules.service_tickets import service_extra as extra
from app.modules.service_tickets import sla
from app.modules.service_tickets.router import CONFIGS, routers
from app.modules.service_tickets.service_lists import ENRICHERS, HANDLERS, MODELS, READ_SCHEMAS
from app.shared.crud import ResolvedScope
from app.shared.testing import build_test_client

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "backend/migrations/versions/20261008_service_screens.py"
TS_CATALOG = ROOT / "frontend/web/src/domains/service/catalog.generated.ts"
NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)


def _signatures() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for router in routers:
        found |= set(_route_signatures(router))
    return found


# ---------------------------------------------------------------- routes
def test_every_crud_resource_has_the_full_route_set() -> None:
    sigs = _signatures()
    for spec in catalog.RESOURCES:
        path = f"/service/{spec['path']}"
        if not spec["crud"]:
            if spec["path"] != "tickets":  # tickets are served by the hand-written router
                assert ("GET", path) not in sigs
            continue
        for method, suffix in (
            ("GET", ""),
            ("POST", ""),
            ("GET", "/stats"),
            ("GET", "/{record_id}"),
            ("PATCH", "/{record_id}"),
            ("DELETE", "/{record_id}"),
            ("POST", "/{record_id}/restore"),
        ):
            assert (method, path + suffix) in sigs, (method, path + suffix)


def test_bespoke_routes_exist_and_are_unique() -> None:
    sigs = _signatures()
    expected = {
        ("GET", "/service/tickets"),
        ("GET", "/service/tickets/board"),
        ("GET", "/service/tickets/export"),
        ("GET", "/service/tickets/stats"),
        ("GET", "/service/tickets/{ticket_id}"),
        ("POST", "/service/tickets"),
        ("PATCH", "/service/tickets/{ticket_id}"),
        ("DELETE", "/service/tickets/{ticket_id}"),
        ("POST", "/service/tickets/bulk"),
        ("POST", "/service/tickets/merge"),
        ("POST", "/service/tickets/auto-assign"),
        ("POST", "/service/tickets/import-office"),
        ("POST", "/service/tickets/{ticket_id}/assign"),
        ("POST", "/service/tickets/{ticket_id}/resolve"),
        ("POST", "/service/tickets/{ticket_id}/close"),
        ("POST", "/service/tickets/{ticket_id}/reopen"),
        ("POST", "/service/tickets/{ticket_id}/confirm-closure"),
        ("POST", "/service/tickets/{ticket_id}/escalate"),
        ("POST", "/service/tickets/{ticket_id}/sla"),
        ("POST", "/service/tickets/{ticket_id}/archive"),
        ("POST", "/service/tickets/{ticket_id}/unarchive"),
        ("GET", "/service/overview"),
        ("GET", "/service/reports/summary"),
        ("GET", "/service/calendar"),
        ("GET", "/service/lookups"),
        ("GET", "/service/insights/{path}"),
        ("POST", "/service/settings/seed-defaults"),
        ("POST", "/service/recurring-tickets/run-due"),
        ("POST", "/service/recurring-tickets/{schedule_id}/generate"),
        ("POST", "/service/approvals/{approval_id}/decide"),
        ("POST", "/service/kb-articles/{article_id}/view"),
        ("POST", "/service/kb-articles/{article_id}/feedback"),
        ("POST", "/service/knowledge/search-log"),
        ("GET", "/service/knowledge/overview"),
        ("GET", "/catalog/overview"),
        ("GET", "/catalog/owners"),
    }
    assert expected <= _signatures()
    total = 0
    for router in routers:
        total += len(list(_route_signatures(router)))
    assert total == len(sigs), "duplicate (method, path) between routers"


def test_no_collision_with_legacy_office_routes() -> None:
    from app.modules.office_core.router import router as legacy

    assert not (_signatures() & set(_route_signatures(legacy)))
    assert all(path.startswith(("/service", "/catalog")) for _, path in _signatures())


def test_static_ticket_paths_are_registered_before_the_id_route() -> None:
    from app.modules.service_tickets.router import router

    paths = [route.path for route in router.routes if "GET" in getattr(route, "methods", ())]
    assert paths.index("/service/tickets/board") < paths.index("/service/tickets/{ticket_id}")
    assert paths.index("/service/tickets/stats") < paths.index("/service/tickets/{ticket_id}")
    assert paths.index("/service/tickets/export") < paths.index("/service/tickets/{ticket_id}")


def test_permission_keys_follow_the_namespace_resource_action_pattern() -> None:
    for path, config in CONFIGS.items():
        resource = catalog.BY_PATH[path]["resource"]
        assert config.read_key == f"service.{resource}.read"
        expected = f"service.{resource}.update" if catalog.BY_PATH[path]["kind"] == "work" else f"service.{resource}.manage"
        assert config.write_key == expected
        assert config.scope == "organization"


def test_custom_list_replaced_the_factory_list_route() -> None:
    for router in routers:
        gets = [r for r in router.routes if getattr(r, "path", "") == "/service/comments" and "GET" in r.methods]
        if gets:
            assert len(gets) == 1
            assert gets[0].name == "list_comments"


# ---------------------------------------------------------------- schemas
def test_ticket_create_requires_subject_and_validates_enums() -> None:
    assert s.TicketCreate(subject="Printer").priority == "MEDIUM"
    with pytest.raises(ValidationError):
        s.TicketCreate()
    with pytest.raises(ValidationError):
        s.TicketCreate(subject="x", priority="URGENT")
    with pytest.raises(ValidationError):
        s.TicketCreate(subject="x", status="NOPE")
    with pytest.raises(ValidationError):
        s.TicketCreate(subject="x", number=5)  # system field, extra=forbid
    with pytest.raises(ValidationError):
        s.TicketCreate(subject="   ")


def test_ticket_update_cannot_touch_system_fields() -> None:
    assert s.TicketUpdate(status="RESOLVED", version=3).version == 3
    for forbidden in ("resolved_at", "reopen_count", "escalation_level", "archived_at", "number"):
        with pytest.raises(ValidationError):
            s.TicketUpdate(**{forbidden: 1})


def test_child_resources_require_a_ticket_and_valid_values() -> None:
    with pytest.raises(ValidationError):
        s.CommentCreate(body="hi")  # ticket_id missing
    with pytest.raises(ValidationError):
        s.FeedbackCreate(ticket_id=uuid4(), rating=6)
    with pytest.raises(ValidationError):
        s.FeedbackCreate(ticket_id=uuid4(), rating=0)
    assert s.FeedbackCreate(ticket_id=uuid4()).rating == 5
    with pytest.raises(ValidationError):
        s.JobCreate(ticket_id=uuid4(), title="x", progress=101)
    with pytest.raises(ValidationError):
        s.TeamCreate(name="")
    assert s.SlaPolicyCreate(name="SLA-IT").resolution_minutes == 2880


def test_action_bodies() -> None:
    with pytest.raises(ValidationError):
        ext.BulkBody(ids=[], action="assign")
    with pytest.raises(ValidationError):
        ext.BulkBody(ids=[uuid4()], action="delete")
    with pytest.raises(ValidationError):
        ext.EscalateBody(reason="")
    with pytest.raises(ValidationError):
        ext.ApprovalDecisionBody(decision="MAYBE")
    with pytest.raises(ValidationError):
        ext.SearchLogBody(term="a")
    assert ext.ReopenBody().reason == "OTHER"


def test_routes_reject_invalid_requests_before_touching_the_database() -> None:
    client = build_test_client(*routers)
    assert client.post("/api/v1/service/tickets", json={}).status_code == 422
    assert client.get("/api/v1/service/tickets", params={"sla": "bogus"}).status_code == 422
    assert client.get("/api/v1/service/tickets", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/service/tickets/not-a-uuid").status_code == 422
    assert client.post("/api/v1/service/tickets/bulk", json={"ids": [], "action": "assign"}).status_code == 422
    assert client.post("/api/v1/service/comments", json={"body": "x"}).status_code == 422
    assert client.get("/api/v1/service/calendar").status_code == 422
    assert client.post("/api/v1/service/knowledge/search-log", json={"term": "a"}).status_code == 422


# ----------------------------------------------------------- catalogue sync
def test_models_and_schemas_cover_every_catalogue_field() -> None:
    for spec in catalog.RESOURCES:
        model, read = MODELS[spec["path"]], READ_SCHEMAS[spec["path"]]
        assert model.__tablename__ == spec["table"]
        columns = {c.name for c in model.__table__.columns}
        for field in spec["fields"]:
            assert field["name"] in columns, (spec["path"], field["name"])
            assert field["name"] in read.model_fields, (spec["path"], field["name"])
        assert {"organization_id", "workspace_id", "deleted_at", "version"} <= columns
        create = getattr(s, f"{spec['cls']}Create").model_fields
        for field in spec["fields"]:
            assert (field["name"] in create) == (not field["system"]), (spec["path"], field["name"])


def test_every_ticket_child_has_a_ticket_foreign_key() -> None:
    for spec in catalog.RESOURCES:
        if spec["ticket_child"]:
            col = MODELS[spec["path"]].__table__.c.ticket_id
            assert not col.nullable
            assert {fk.target_fullname for fk in col.foreign_keys} == {"svc_tickets.id"}


def test_migration_matches_the_catalogue() -> None:
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    values: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name):
                try:
                    values[target.id] = ast.literal_eval(node.value)  # type: ignore[arg-type]
                except (ValueError, SyntaxError):
                    pass
    assert values["revision"] == "service_0001" and len(values["revision"]) <= 32  # type: ignore[arg-type]
    assert values["down_revision"] == "20260927_0030"
    assert values["RESOURCES"] == [spec["resource"] for spec in catalog.RESOURCES]
    source = MIGRATION.read_text(encoding="utf-8")
    for spec in catalog.RESOURCES:
        assert f'"{spec["table"]}"' in source
        for field in spec["fields"]:
            assert f'sa.Column("{field["name"]}"' in source, (spec["path"], field["name"])
    assert len(re.findall(r"^    screen_table\(", source, re.M)) == len(catalog.RESOURCES)
    assert len(re.findall(r"^    drop_screen_table\(", source, re.M)) == len(catalog.RESOURCES)
    assert 'scope="organization"' in source


def test_frontend_catalogue_is_in_sync() -> None:
    text = TS_CATALOG.read_text(encoding="utf-8")
    payload = json.loads(text[text.index("= [") + 2 : text.rindex("];") + 1])
    expected = [spec["path"] for spec in catalog.RESOURCES if spec["crud"] or spec["path"] == "tickets"]
    assert [item["path"] for item in payload] == expected
    for item in payload:
        spec = catalog.BY_PATH[item["path"]]
        assert [f["name"] for f in item["fields"]] == [f["name"] for f in spec["fields"]]


def test_hooks_and_enrichers_reference_real_resources() -> None:
    for path in (*HANDLERS, *ENRICHERS):
        assert path in catalog.BY_PATH and catalog.BY_PATH[path]["crud"]
    assert set(re.findall(r"[A-Z]+-", "DOC- EVT-")) == {"DOC-", "EVT-"}
    for spec in catalog.RESOURCES:
        if spec["code"]:
            prefix, width, start = spec["code"]
            assert width >= 1 and start >= 0 and prefix


# ------------------------------------------------------------------- SLA
def _state(status="OPEN", due=None, resolved=None, closed=None, paused=False, created=None):
    return sla.sla_state(
        status=status, due_at=due, resolved_at=resolved, closed_at=closed, paused=paused, now=NOW, created_at=created
    )


def test_sla_state_for_open_tickets() -> None:
    created = NOW - timedelta(hours=1)
    assert _state(due=NOW + timedelta(days=2), created=created) == "WITHIN_SLA"
    assert _state(due=NOW + timedelta(minutes=30), created=NOW - timedelta(hours=8)) == "AT_RISK"
    assert _state(due=NOW - timedelta(minutes=1), created=created) == "BREACHED"
    assert _state(due=NOW - timedelta(hours=9), paused=True) == "PAUSED"
    assert _state(due=None) == "WITHIN_SLA"


def test_at_risk_threshold_scales_with_the_window_and_is_capped() -> None:
    created = NOW - timedelta(hours=1)
    # 4h window: threshold is 1h, so a ticket created now with a 4h SLA is not at risk
    assert _state(due=created + timedelta(hours=4), created=created) == "WITHIN_SLA"
    # 2-day window: capped at 4h
    long_created = NOW - timedelta(days=1)
    assert sla.at_risk_threshold(long_created, long_created + timedelta(days=2)) == timedelta(hours=4)
    assert sla.at_risk_threshold(None, NOW) == timedelta(hours=4)


def test_sla_state_for_finished_tickets_uses_the_resolution_time() -> None:
    due = NOW - timedelta(days=1)
    assert _state("RESOLVED", due=due, resolved=due - timedelta(hours=1)) == "MET"
    assert _state("RESOLVED", due=due, resolved=due + timedelta(hours=1)) == "BREACHED"
    assert _state("CLOSED", due=due, closed=due + timedelta(minutes=1)) == "BREACHED"
    assert _state("CLOSED", due=None) == "MET"
    assert not sla.is_overdue(status="CLOSED", due_at=due, paused=False, now=NOW)
    assert sla.is_overdue(status="OPEN", due_at=due, paused=False, now=NOW)
    assert not sla.is_overdue(status="OPEN", due_at=due, paused=True, now=NOW)


def test_default_deadlines_follow_priority() -> None:
    response, resolution = sla.default_deadlines("CRITICAL", NOW)
    assert (response - NOW, resolution - NOW) == (timedelta(minutes=15), timedelta(minutes=60))
    _, low = sla.default_deadlines("LOW", NOW)
    assert low - NOW == timedelta(hours=24)
    _, custom = sla.default_deadlines("LOW", NOW, resolution_minutes=90)
    assert custom - NOW == timedelta(minutes=90)


def test_format_minutes_and_compliance() -> None:
    assert sla.format_minutes(None) == "-"
    assert sla.format_minutes(252) == "4h 12m"
    assert sla.format_minutes(1920) == "1d 8h"
    assert sla.format_minutes(45) == "45m"
    assert sla.compliance_pct(0, 0) == 100
    assert sla.compliance_pct(27, 28) == 96


# -------------------------------------------------------------- analytics
def _fact(i: int, status="OPEN", priority="MEDIUM", category="IT Support", created_days_ago=1, due_in_hours=48, **kw):
    created = NOW - timedelta(days=created_days_ago)
    base = dict(
        id=uuid4(), number=1000 + i, subject=f"T{i}", status=status, priority=priority, category=category,
        team="IT", assignee=None, workspace_id=None, created_at=created,
        due_at=NOW + timedelta(hours=due_in_hours), response_due_at=None, first_response_at=None,
        resolved_at=None, closed_at=None, paused=False, escalation_level=0, reopen_count=0,
    )
    base.update(kw)
    return analytics.TicketFacts(**base)


def test_status_buckets() -> None:
    assert [analytics.bucket(x) for x in ("OPEN", "WAITING", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED")] == [
        "OPEN", "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", "CLOSED",
    ]


def test_overview_totals_sla_and_trend() -> None:
    facts = [
        _fact(1, "OPEN"),
        _fact(2, "IN_PROGRESS", category="Hardware"),
        _fact(3, "RESOLVED", resolved_at=NOW - timedelta(days=1), created_days_ago=3),
        _fact(4, "OPEN", due_in_hours=-5),  # overdue + breached
        _fact(5, "CLOSED", closed_at=NOW - timedelta(days=20), created_days_ago=22),
        _fact(6, "MERGED"),
    ]
    data = analytics.overview(facts, NOW)
    totals = data["totals"]
    assert totals["total"] == 5  # merged tickets are excluded
    assert (totals["open"], totals["in_progress"], totals["resolved"], totals["closed"]) == (2, 1, 1, 1)
    assert totals["overdue"] == 1 and totals["resolved_this_week"] == 1
    assert totals["open_pct"] == 40
    assert data["sla"]["breached"] == 1 and data["sla"]["compliance_pct"] == 80
    assert len(data["trend"]) == 30 and data["trend"][-1]["date"] == NOW.date().isoformat()
    assert sum(point["created"] for point in data["trend"]) == 5
    assert data["top_categories"][0] == {"category": "IT Support", "count": 4}


def test_report_kpis_team_performance_and_csat() -> None:
    facts = [
        _fact(1, "RESOLVED", created_days_ago=2, first_response_at=NOW - timedelta(days=2) + timedelta(hours=2),
              resolved_at=NOW - timedelta(days=1), due_in_hours=-10),
        _fact(2, "OPEN", due_in_hours=-3, team="Finance"),
        _fact(3, "OPEN", created_days_ago=40),  # outside the range
    ]
    report = analytics.report(
        facts, [(5, NOW), (4, NOW), (2, NOW - timedelta(days=1))],
        start=(NOW - timedelta(days=29)).date(), end=NOW.date(), now=NOW,
    )
    assert report["kpis"]["total_tickets"] == 2 and report["kpis"]["overdue"] == 1
    assert report["kpis"]["avg_response_minutes"] == 120
    assert report["response_resolution"]["resolution_median"] == 1440
    teams = {row["team"]: row for row in report["team_performance"]}
    assert teams["Finance"]["sla_pct"] == 0 and teams["IT"]["resolved"] == 1
    assert report["breaches"][0]["number"] == 1002
    assert report["csat"]["responses"] == 3 and report["csat"]["avg"] == pytest.approx(3.67, abs=0.01)
    assert report["csat"]["distribution"]["5"] == 1
    assert len(report["compliance_trend"]) == 30


def test_percentile_and_day_buckets() -> None:
    assert analytics.percentile([], 95) is None
    assert analytics.percentile([1, 2, 3, 4, 100], 95) == 100
    buckets = analytics.bucket_by_day([NOW, NOW, NOW - timedelta(days=2)], NOW, 5)
    assert [b["count"] for b in buckets] == [0, 0, 1, 0, 2]


# ------------------------------------------------------------- recurring
def test_recurring_next_run_arithmetic() -> None:
    jan31 = datetime(2026, 1, 31, 9, 0, tzinfo=UTC)
    assert extra.add_months(jan31, 1) == datetime(2026, 2, 28, 9, 0, tzinfo=UTC)
    assert extra.next_run(jan31, "MONTHLY").month == 2
    assert extra.next_run(jan31, "QUARTERLY").month == 4
    assert extra.next_run(jan31, "YEARLY").year == 2027
    assert extra.next_run(jan31, "WEEKLY") == jan31 + timedelta(days=7)
    assert extra.next_run(jan31, "ONE_TIME") is None
    assert extra.add_months(datetime(2026, 11, 15, tzinfo=UTC), 3) == datetime(2027, 2, 15, tzinfo=UTC)


# -------------------------------------------------- workflow (stubbed session)
class _Result:
    def scalar(self):
        return None

    def scalars(self):
        return self

    def all(self):
        return []

    def scalar_one_or_none(self):
        return None


class StubSession:
    def __init__(self) -> None:
        self.added: list = []
        self.info: dict = {}

    async def execute(self, *_a, **_k):
        return _Result()

    async def get(self, _model, _id):
        return SimpleNamespace(display_name="Sai Kumar", email="sai@example.test")

    def add(self, row) -> None:
        self.added.append(row)

    async def flush(self) -> None:
        return None


def _ticket(**kw) -> m.SvcTicket:
    values = dict(
        id=uuid4(), organization_id=uuid4(), number=1001, subject="Email", status="OPEN", priority="MEDIUM",
        created_at=NOW - timedelta(hours=2), due_at=NOW + timedelta(hours=6), response_due_at=NOW + timedelta(hours=1),
        sla_paused=False, paused_minutes=0, reopen_count=0, escalation_level=0, version=1,
    )
    values.update(kw)
    return m.SvcTicket(**values)


def _scope() -> ResolvedScope:
    return ResolvedScope(uuid4(), uuid4(), None)


def _run(coro):
    return asyncio.run(coro)


def _events(session: StubSession) -> list[str]:
    return [row.event_type for row in session.added if isinstance(row, m.SvcActivity)]


def test_resolve_sets_timestamps_and_logs_activity() -> None:
    session, ticket = StubSession(), _ticket()
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"status": "RESOLVED"}, now=NOW))
    assert ticket.status == "RESOLVED" and ticket.resolved_at == NOW
    assert _events(session) == ["STATUS_CHANGED", "RESOLUTION_ADDED"] or set(_events(session)) == {
        "RESOLUTION_ADDED", "STATUS_CHANGED"
    }


def test_close_records_actor_and_pending_confirmation() -> None:
    session, ticket = StubSession(), _ticket()
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"status": "CLOSED"}, now=NOW))
    assert ticket.closed_at == NOW and ticket.closed_by_name == "Sai Kumar"
    assert ticket.resolved_at == NOW and ticket.closure_confirmation == "PENDING"


def test_leaving_a_closed_state_reopens_and_records_the_reopen() -> None:
    session = StubSession()
    ticket = _ticket(status="RESOLVED", resolved_at=NOW - timedelta(hours=1), resolution_summary="Fixed it")
    _run(
        core.apply_ticket_changes(
            session, _scope(), ticket, {"status": "IN_PROGRESS"}, now=NOW, reopen_reason="INCOMPLETE_FIX"
        )
    )
    assert ticket.status == "IN_PROGRESS" and ticket.reopen_count == 1
    assert ticket.resolved_at is None and ticket.closed_at is None
    reopen = next(row for row in session.added if isinstance(row, m.SvcReopen))
    assert reopen.reason == "INCOMPLETE_FIX" and reopen.previous_resolution == "Fixed it"
    assert "REOPENED" in _events(session)


def test_unchanged_values_produce_no_activity() -> None:
    session, ticket = StubSession(), _ticket()
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"status": "OPEN", "priority": "MEDIUM"}, now=NOW))
    assert session.added == []


def test_assignment_logs_a_single_event_and_system_fields_are_ignored() -> None:
    session, ticket = StubSession(), _ticket()
    _run(
        core.apply_ticket_changes(
            session, _scope(), ticket,
            {"assignee_name": "Ramesh", "assignee_user_id": uuid4(), "reopen_count": 9, "number": 1},
            now=NOW,
        )
    )
    assert ticket.assignee_name == "Ramesh" and ticket.reopen_count == 0 and ticket.number == 1001
    assert _events(session) == ["ASSIGNED"]


def test_priority_change_rederives_deadlines() -> None:
    session, ticket = StubSession(), _ticket()
    old_due = ticket.due_at
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"priority": "CRITICAL"}, now=NOW))
    assert ticket.due_at != old_due
    assert ticket.due_at == ticket.created_at + timedelta(minutes=60)
    assert set(_events(session)) == {"PRIORITY_CHANGED", "SLA_UPDATED"}


def test_explicit_due_date_wins_over_priority_rederivation() -> None:
    session, ticket = StubSession(), _ticket()
    due = NOW + timedelta(days=3)
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"priority": "HIGH", "due_at": due}, now=NOW))
    assert ticket.due_at == due


def test_pausing_and_resuming_the_sla_clock_extends_deadlines() -> None:
    session, ticket = StubSession(), _ticket()
    due = ticket.due_at
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"sla_paused": True}, now=NOW))
    assert ticket.sla_paused and ticket.sla_paused_at == NOW
    _run(core.apply_ticket_changes(session, _scope(), ticket, {"sla_paused": False}, now=NOW + timedelta(minutes=90)))
    assert not ticket.sla_paused and ticket.paused_minutes == 90 and ticket.sla_paused_at is None
    assert ticket.due_at == due + timedelta(minutes=90)


def test_build_ticket_out_derives_sla_fields() -> None:
    ticket = _ticket(
        workspace_id=uuid4(), version=1, id=uuid4(), updated_at=NOW, created_by_user_id=uuid4(), ticket_type="INCIDENT",
        record_kind="TICKET", channel="WEB", due_at=NOW - timedelta(hours=1), tags=["a"],
    )
    ticket.deleted_at = None
    out = core.build_ticket_out(ticket, NOW, "Office")
    assert out.display_ref == "#1001" and out.workspace_name == "Office"
    assert out.sla_state == "BREACHED" and out.is_overdue and out.remaining_minutes == -60
    assert out.elapsed_minutes == 120 and out.age_hours == 2.0


# ----------------------------------------------------------------- queries
def test_ticket_query_filters_compile_to_organization_scoped_sql() -> None:
    rs = _scope()
    query = svc.TicketQuery(q="#1002", status="OPEN", scope="unassigned", sla="at_risk", tag="vip", created_from=date(2026, 9, 1))
    conditions = svc.ticket_conditions(rs, query, me_name="Sai Kumar", now=NOW)
    sql = " ".join(str(c.compile(compile_kwargs={"literal_binds": False})) for c in conditions)
    assert "organization_id" in sql and "deleted_at IS NULL" in sql and "archived_at IS NULL" in sql
    assert "least(" in sql  # at-risk SQL twin of at_risk_threshold
    assert str(rs.organization_id) not in sql  # parameters are bound, never interpolated


def test_mine_scope_matches_assignee_or_requester() -> None:
    conditions = svc.ticket_conditions(_scope(), svc.TicketQuery(scope="mine"), me_name="Sai Kumar", now=NOW)
    sql = " ".join(str(c) for c in conditions)
    assert "assignee_user_id" in sql and "requester_user_id" in sql and "created_by_user_id" in sql


def test_csv_export_neutralises_formulas() -> None:
    assert svc._csv_cell("=SUM(A1)") == "'=SUM(A1)"
    assert svc._csv_cell("@cmd") == "'@cmd"
    assert svc._csv_cell(None) == "" and svc._csv_cell(1001) == "1001"
    assert svc._csv_cell(NOW).startswith("2026-09-22T12:00")
    ticket = core.build_ticket_out(
        _ticket(workspace_id=None, updated_at=NOW, created_by_user_id=uuid4(), ticket_type="INCIDENT",
                record_kind="TICKET", channel="WEB", subject="=HYPERLINK()", tags=None),
        NOW,
    )
    lines = svc.tickets_to_csv([ticket]).splitlines()
    assert lines[0].split(",")[:2] == ["Ticket #", "Subject"] and "'=HYPERLINK()" in lines[1]


def test_unknown_stats_group_is_rejected() -> None:
    with pytest.raises(AppError) as excinfo:
        _run(svc.ticket_stats(StubSession(), _scope(), svc.TicketQuery(), me_name=None, group_by="password"))
    assert excinfo.value.status_code == 422


def test_board_rejects_unknown_grouping() -> None:
    with pytest.raises(AppError) as excinfo:
        _run(svc.build_board(StubSession(), _scope(), svc.TicketQuery(), group_by="nope", me_name=None))
    assert excinfo.value.code == "BOARD_GROUP_INVALID"

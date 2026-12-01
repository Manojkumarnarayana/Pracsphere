"""scripts/seed_demo_data.py: the seed plan is deterministic, so a re-run skips and --purge finds every row.

No database: these tests build the plan in memory.  The end-to-end run (seed twice, purge) was verified
against a throwaway Postgres; ``scripts/demo_stack.py up`` repeats it.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "seed_demo_data.py"


@pytest.fixture(scope="module")
def seed():
    spec = importlib.util.spec_from_file_location("seed_demo_data", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve string annotations through sys.modules
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(spec.name, None)


ORG = UUID("11111111-1111-4111-8111-111111111111")
ME = UUID("22222222-2222-4222-8222-222222222222")
OTHER = UUID("33333333-3333-4333-8333-333333333333")


def make_ctx(seed, *, focus: bool, now: datetime, pool_extra: list[UUID] | None = None):
    tz = ZoneInfo("Asia/Kolkata")
    ctx = seed.Ctx(org_id=ORG, org_name="Demo", actor_id=ME, me_id=ME, focus=focus, tz=tz, today=now.astimezone(tz).date(), now=now)
    ctx.names = {ME: "Sai Kumar", OTHER: "Someone Else"}
    ctx.people = {"sai": ME}
    for key, name in seed.DEMO_PEOPLE[1:]:
        uid = seed.did(ORG, "user", key)
        ctx.people[key] = uid
        ctx.names[uid] = name
    ctx.pool = [ME, *ctx.people.values(), *(pool_extra or [])]
    ctx.ws = {wtype: seed.did(ORG, "workspace", wtype) for wtype, *_rest in seed.WORKSPACES}
    return ctx


def test_plan_ids_do_not_depend_on_date_or_assignees(seed):
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    focused = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None)
    # same people, other day, no focus user (= how --purge builds it): the ids must match
    spread = seed.build_plan(make_ctx(seed, focus=False, now=now + timedelta(days=3, hours=5)), office_ws=None)
    assert focused.ids() == spread.ids()
    assert [m.__tablename__ for m, _rows in focused.groups] == [m.__tablename__ for m, _rows in spread.groups]


def test_plan_has_unique_ids_and_internal_references(seed):
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    plan = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None)
    all_ids = [rid for _m, rows in plan.groups for rid, _v in rows]
    assert len(all_ids) == len(set(all_ids))
    ids = set(all_ids)
    by_table = {m.__tablename__: rows for m, rows in plan.groups}
    for table, fk in (("office_tasks", "job_id"), ("office_jobs", "ticket_id"), ("office_jobs", "client_id"),
                      ("office_approval_stages", "request_id"), ("office_meeting_attendees", "meeting_id")):
        refs = {v[fk] for _rid, v in by_table[table] if v.get(fk)}
        assert refs and refs <= ids, (table, fk)


def test_plan_puts_work_for_the_focus_user_today(seed):
    now = datetime(2026, 10, 22, 3, 0, tzinfo=UTC)  # 08:30 in Asia/Kolkata
    ctx = make_ctx(seed, focus=True, now=now)
    plan = seed.build_plan(ctx, office_ws=None)
    tasks = dict(next(rows for m, rows in plan.groups if m.__tablename__ == "office_tasks"))
    start, end = ctx.at(0, "00:00"), ctx.at(1, "00:00")
    mine_today = [v for v in tasks.values() if v["assigned_to_user_id"] == ME and start <= v["due_at"] < end]
    assert len(mine_today) >= 5
    overdue_open = [v for v in tasks.values() if v["due_at"] < now and v["status"] in ("TODO", "IN_PROGRESS", "BLOCKED")]
    assert 0 < len(overdue_open) < 40
    for table in ("office_clients", "office_projects", "office_service_tickets", "office_jobs", "office_recurring_definitions",
                  "office_approval_requests", "office_meetings", "global_notifications", "global_inbox_items"):
        assert any(m.__tablename__ == table and rows for m, rows in plan.groups), table


def test_cli_requires_exactly_one_organization_selector(seed):
    with pytest.raises(SystemExit):
        seed.parse_args([])
    with pytest.raises(SystemExit):
        seed.parse_args(["--org-id", str(ORG), "--org-slug", "x"])
    args = seed.parse_args(["--org-slug", "acme", "--user-email", "a@b.c", "--purge"])
    assert args.org_slug == "acme" and args.purge and not args.dry_run


def _rows(plan, table):
    return [v for m, rows in plan.groups if m.__tablename__ == table for _rid, v in rows]


def test_plan_fills_the_section_screens(seed):
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    ctx = make_ctx(seed, focus=True, now=now)
    plan = seed.build_plan(ctx, office_ws=None)
    ids = plan.ids() | {seed.did(ORG, "svc-ticket", t[0]) for t in seed.TICKETS}  # mirrored after the plan
    for table, fk in (("prj_milestones", "project_id"), ("prj_tasks", "project_id"), ("prj_budget_entries", "project_id"),
                      ("svc_comments", "ticket_id"), ("svc_escalations", "ticket_id"), ("task_subtasks", "task_id"),
                      ("jobs_subtasks", "job_id"), ("recurring_series_meta", "definition_id"),
                      ("report_schedules_v2", "saved_report_id")):
        refs = {v[fk] for v in _rows(plan, table) if v.get(fk)}
        assert refs and refs <= ids, (table, fk)
    # project statuses are the Projects section's own values
    assert {v["status"] for v in _rows(plan, "prj_projects")} <= set(seed.VALID_PRJ_STATUSES)
    # only the current month's personal expenses are recurring
    recurring = [v for v in _rows(plan, "personal_expense_entries") if v["expense_type"] == "RECURRING"]
    assert 0 < len(recurring) <= 6
    # notification dedupe keys are per user, so they carry the organization
    assert all(ORG.hex[:8] in v["dedupe_key"] for v in _rows(plan, "global_notifications"))
    # service-ticket children go in after the mirror
    assert any(m.__tablename__ == "svc_comments" for m in plan.late)


def test_area_subset_keeps_the_dependency_order(seed):
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    a = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None, areas=("work_items", "office_library"))
    b = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None, areas=("office_library", "work_items"))
    order = [m.__tablename__ for m, _rows in a.groups]
    assert order == [m.__tablename__ for m, _rows in b.groups]
    assert order.index("jobs_job_card_services") < order.index("jobs_job_cards")


def test_plan_fills_the_catalog_and_workspace_screens(seed):
    """Service Catalog registers, catalogue approvals, Learning / Family / Assets / Legal / Personal extras (2026-10-25)."""
    from app.modules.service_catalog_screens.catalog_settings import validate

    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    plan = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None)
    ids = plan.ids() | {seed.did(ORG, "svc-ticket", t[0]) for t in seed.TICKETS}
    for table in ("scs_request_templates", "scs_custom_requests", "scs_forms", "scs_service_templates", "scs_sla_targets",
                  "scs_approval_steps", "scs_fulfilment_steps", "scs_fulfilment_tasks", "scs_eligibility", "scs_pricing", "scs_documents",
                  "scs_knowledge", "scs_related", "scs_dependencies", "scs_assignment_rules", "scs_escalation_rules",
                  "scs_notification_rules", "scs_archive", "scs_settings", "learning_topics", "learning_decks", "learning_flashcards",
                  "learning_labs", "learning_projects", "learning_assignments", "learning_media", "learning_evidence",
                  "learning_library_items", "learning_categories", "learning_mentor_sessions", "fam_recipes", "fam_dietary_prefs",
                  "fam_settings", "fam_elder_care", "assetws_settings_items", "assetws_reports", "assetws_ownership_titles",
                  "assetws_inventory_items", "assetws_acquisitions", "assetws_disposals", "assetws_due_diligence", "prj_reports",
                  "personal_learning_tracker", "personal_trip_plans", "personal_fin_plan_items", "personal_fin_spends",
                  "bank_activity_events", "health_hub_settings"):
        assert _rows(plan, table), table
    for table, fk in (("scs_approval_assignees", "approval_id"), ("svc_approvals", "ticket_id"), ("scs_fulfilment_tasks", "request_id"),
                      ("learning_flashcards", "deck_id"), ("learning_mentor_sessions", "mentor_id"), ("personal_trip_bookings", "trip_id"),
                      ("personal_trip_tasks", "trip_id"), ("personal_learning_sessions", "learning_id"),
                      ("personal_tracker_checklist", "parent_id"), ("jobs_card_links", "job_card_id")):
        refs = {v[fk] for v in _rows(plan, table) if v.get(fk)}
        assert refs and refs <= ids, (table, fk)
    # catalogue approvals: pending ones exist and every assignee row points at a planned approval (late models)
    late = {m.__tablename__ for m in plan.late}
    assert {"svc_tickets", "svc_approvals", "scs_approval_assignees"} <= late
    assert any(v["status"] == "PENDING" for v in _rows(plan, "svc_approvals"))
    assert {"APPROVED", "REJECTED"} <= {v["status"] for v in _rows(plan, "svc_approvals")}
    # settings rows carry only keys / values the app accepts
    for v in _rows(plan, "scs_settings"):
        validate(v["key"], v["value"])
    # no user-visible "demo-seed" tags; shared workspaces have real types
    assert all(v["tags"] != seed.SEED_TAG for v in _rows(plan, "prj_projects"))
    extra_ws = [v for v in _rows(plan, "workspaces") if v["slug"].endswith(seed.WORKSPACE_SLUG_SUFFIX)]
    assert extra_ws and all(v["workspace_type"] != "GENERAL" for v in extra_ws)
    # shared-workspace tasks are inserted by a fixup: their ids are reserved for --purge
    assert any(m.__tablename__ == "office_tasks" for m in plan.reserved)
    # global extras (formerly seed_demo_global_extras.py): same ids as the old script, uploads after the commit
    assert seed.did(ORG, "gx-cal-label", str(ME), "GST") in plan.ids()
    assert seed.did(ORG, "gx-inbox-comment", "c1") in plan.ids()
    assert seed.did(ORG, "gx-inbox-attachment", "a1") in plan.ids()  # reserved: inserted by the after-commit hook
    assert plan.after and plan.before_purge
    assert _rows(plan, "health_hub_goal_logs") and any(v["category"] == "WEIGHT" for v in _rows(plan, "health_hub_goal_logs"))
    assert all(v["notes"] for v in _rows(plan, "bank_deposits"))


def test_new_area_ids_are_stable(seed):
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    areas = ("office_library", "service_desk", "catalog_config", "learning", "family", "assets", "legal", "personal", "banking",
             "health", "projects_section", "workspaces_reports")
    a = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None, areas=areas)
    b = seed.build_plan(make_ctx(seed, focus=False, now=now + timedelta(days=9)), office_ws=None, areas=areas)
    assert a.ids() == b.ids()

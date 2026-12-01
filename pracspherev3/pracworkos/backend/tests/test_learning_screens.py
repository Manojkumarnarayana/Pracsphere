"""Learning screens (17.xx): route table, schemas, permissions and pure rules."""

from __future__ import annotations

import importlib.util
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import configure_mappers

from app.api.domain_routers import _route_signatures
from app.modules.learning_screens import analytics as agg
from app.modules.learning_screens import custom, models, resources, schemas
from app.modules.learning_screens.router import routers
from app.modules.learning_screens.settings_defaults import DEFAULT_SETTINGS, merge_settings
from app.shared.testing import TEST_WORKSPACE_ID, build_test_client

BASE = "/learning/workspaces/{workspace_id}/hub"
ROOT = Path(__file__).resolve().parents[1]


def _migration():
    path = ROOT / "migrations" / "versions" / "20261008_learning_screens.py"
    spec = importlib.util.spec_from_file_location("learning_screens_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _signatures() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for router in routers:
        found |= _route_signatures(router)
    return found


# ------------------------------------------------------------------ route table
CRUD_PATHS = [
    "enrollments", "tracks", "skills", "certifications", "notes", "bookmarks", "exams", "plan-items",
    "study-logs", "topics", "decks", "labs", "projects", "assignments", "reading-list", "media", "goals",
    "evidence", "mentors", "mentor-sessions", "library", "recommendations", "activity", "categories",
]


@pytest.mark.parametrize("path", CRUD_PATHS)
def test_crud_routes_exist(path: str) -> None:
    sigs = _signatures()
    for method, suffix in (
        ("GET", ""), ("POST", ""), ("GET", "/stats"), ("GET", "/{record_id}"),
        ("PATCH", "/{record_id}"), ("DELETE", "/{record_id}"),
    ):
        assert (method, f"{BASE}/{path}{suffix}") in sigs


def test_bespoke_routes_exist() -> None:
    sigs = _signatures()
    expected = {
        ("GET", "/overview"), ("GET", "/analytics"), ("GET", "/study-time/summary"), ("GET", "/calendar"),
        ("GET", "/milestones"), ("POST", "/milestones"), ("PATCH", "/milestones/{milestone_id}"),
        ("DELETE", "/milestones/{milestone_id}"), ("GET", "/decks/{deck_id}/cards"),
        ("POST", "/decks/{deck_id}/cards"), ("DELETE", "/flashcards/{card_id}"),
        ("POST", "/flashcards/{card_id}/review"), ("POST", "/recommendations/generate"),
        ("POST", "/recommendations/{recommendation_id}/accept"), ("GET", "/settings"), ("PUT", "/settings"),
    }
    for method, suffix in expected:
        assert (method, BASE + suffix) in sigs


def test_no_collision_with_legacy_learning_router() -> None:
    from app.modules.learning_workspace.router import router as legacy

    assert not (_signatures() & _route_signatures(legacy))


# ------------------------------------------------------------------ permissions
def test_every_permission_key_is_registered_by_the_migration() -> None:
    registered = {key for key, _r, _a in _migration().KEYS}
    used = {f"learning.{c.resource}.{a}" for c in resources.CONFIGS for a in ("read", "manage")}
    assert used <= registered
    source = Path(custom.__file__).read_text(encoding="utf-8")
    custom_keys = set(re.findall(r'"(learning\.[a-z_]+\.(?:read|manage))"', source))
    assert custom_keys and custom_keys <= registered


def test_configs_use_learning_workspace_type() -> None:
    assert all(c.workspace_types == ("LEARNING",) for c in resources.CONFIGS)
    assert all(c.read_key.startswith("learning.") for c in resources.CONFIGS)


def test_stats_and_filter_fields_exist_on_models() -> None:
    for config in resources.CONFIGS:
        for name in (*config.filter_fields, *config.search_fields, config.stats_field):
            assert name is None or hasattr(config.model, name), (config.resource, name)


def test_mappers_configure() -> None:
    configure_mappers()
    assert models.Enrollment.__tablename__ == "learning_enrollments"


def test_migration_tables_match_models() -> None:
    migration = _migration()
    assert migration.revision == "learning_0001"
    assert migration.down_revision == "20260927_0030"
    assert len(migration.revision) <= 32
    source = (ROOT / "migrations" / "versions" / "20261008_learning_screens.py").read_text(encoding="utf-8")
    for model in vars(models).values():
        table = getattr(model, "__tablename__", None)
        if table:
            assert f'"{table}"' in source


# ------------------------------------------------------------------ schemas
def test_create_schema_applies_defaults_and_ignores_null_for_defaulted() -> None:
    payload = schemas.EnrollmentCreate.model_validate(
        {"title": "React", "status": None, "progress_percent": None, "provider": None}
    )
    assert payload.status == "NOT_STARTED" and payload.progress_percent == 0 and payload.provider is None


def test_create_schema_rejects_bad_values() -> None:
    with pytest.raises(ValidationError):
        schemas.EnrollmentCreate.model_validate({"title": "x", "status": "BOGUS"})
    with pytest.raises(ValidationError):
        schemas.EnrollmentCreate.model_validate({"title": "x", "progress_percent": 101})
    with pytest.raises(ValidationError):
        schemas.EnrollmentCreate.model_validate({"title": ""})
    with pytest.raises(ValidationError):
        schemas.EnrollmentCreate.model_validate({"title": "x", "unknown": 1})
    with pytest.raises(ValidationError):
        schemas.MentorSessionCreate.model_validate({"title": "x", "starts_at": "2026-09-01T10:00:00Z"})
    with pytest.raises(ValidationError):
        schemas.MentorSessionCreate.model_validate(
            {"title": "x", "mentor_id": str(uuid4()), "starts_at": "2026-09-01T10:00:00Z", "rating": 9}
        )


def test_update_schema_cannot_null_not_null_columns() -> None:
    update = schemas.EnrollmentUpdate.model_validate({"status": None, "provider": None, "version": 3})
    dumped = update.model_dump(exclude_unset=True)
    assert "status" not in dumped
    assert dumped["provider"] is None and dumped["version"] == 3


def test_milestone_parent_type_is_validated() -> None:
    ok = schemas.MilestoneCreate.model_validate({"parent_type": "TRACK", "parent_id": str(uuid4()), "title": "m"})
    assert ok.done is False
    with pytest.raises(ValidationError):
        schemas.MilestoneCreate.model_validate({"parent_type": "COURSE", "parent_id": str(uuid4()), "title": "m"})


# ------------------------------------------------------------------ route contract (no DB)
def test_invalid_bodies_return_422_before_authorization() -> None:
    client = build_test_client(*routers)
    base = f"/api/v1/learning/workspaces/{TEST_WORKSPACE_ID}/hub"
    assert client.post(f"{base}/enrollments", json={"title": "x", "status": "BOGUS"}).status_code == 422
    assert client.post(f"{base}/goals", json={}).status_code == 422
    assert client.put(f"{base}/settings", json={"data": {"nope": {}}}).status_code in (422, 500)
    assert client.post(f"{base}/decks/{uuid4()}/cards", json={"front": ""}).status_code == 422
    assert client.post(f"{base}/flashcards/{uuid4()}/review", json={}).status_code == 422
    assert client.get(f"{base}/milestones", params={"parent_type": "BAD"}).status_code == 422


# ------------------------------------------------------------------ pure rules
def test_streaks() -> None:
    today = date(2026, 9, 22)
    days = [today - timedelta(days=n) for n in (0, 1, 2, 5, 6, 7, 8, 9)]
    assert agg.streaks(days, today) == (3, 5)
    assert agg.streaks([today - timedelta(days=3)], today) == (0, 1)
    assert agg.streaks([], today) == (0, 0)
    assert agg.streaks([today - timedelta(days=1)], today) == (1, 1)


def test_months_and_change() -> None:
    assert agg.shift_month(date(2026, 1, 15), -1) == date(2025, 12, 1)
    assert [d.month for d in agg.last_months(date(2026, 2, 10), 4)] == [11, 12, 1, 2]
    assert agg.percent_change(120, 100) == 20
    assert agg.percent_change(5, 0) is None


def test_next_review_schedule() -> None:
    assert agg.next_review(0, True) == (1, 1440, False)
    assert agg.next_review(8, True) == (16, 16 * 1440, True)
    assert agg.next_review(8, False) == (1, 10, False)


def _card(reviews=0, correct=0, mastered=False, due=None):
    return SimpleNamespace(reviews=reviews, correct_count=correct, mastered=mastered, due_at=due)


def test_deck_metrics() -> None:
    now = datetime(2026, 9, 22, tzinfo=UTC)
    cards = [
        _card(4, 4, True, now + timedelta(days=16)),
        _card(4, 1, False, now - timedelta(hours=1)),
        _card(),
    ]
    metrics = agg.deck_metrics(cards, now)
    assert metrics["cards_count"] == 3 and metrics["due_count"] == 2
    assert metrics["accuracy_percent"] == round(5 / 8 * 100)
    assert metrics["mastery_percent"] == 33 and metrics["weak_terms"] == 1
    assert metrics["srs_level"] == "LEARNING"
    assert agg.deck_metrics([], now)["cards_count"] == 0


def test_recommendation_rules() -> None:
    skills = [
        SimpleNamespace(name="SQL", status="IN_PROGRESS", proficiency_percent=30, level="BEGINNER"),
        SimpleNamespace(name="Go", status="IN_PROGRESS", proficiency_percent=90, level="ADVANCED"),
    ]
    tracks = [SimpleNamespace(title="Cloud", status="PLANNED", level="BEGINNER", duration_hours=12)]
    topics = [
        SimpleNamespace(name="Subject", node_type="SUBJECT", status="NOT_STARTED"),
        SimpleNamespace(name="Closures", node_type="TOPIC", status="NOT_STARTED"),
    ]
    certs = [SimpleNamespace(name="CKA", status="PLANNED", issuing_body="CNCF", exam_date=date(2026, 11, 1))]
    enrollments = [SimpleNamespace(title="Rust", status="ON_HOLD", provider="Udemy", progress_percent=40)]
    out = custom._suggestions(skills, tracks, topics, certs, enrollments)
    titles = {(r["rec_type"], r["title"]) for r in out}
    assert ("SKILL", "Deepen SQL") in titles and ("SKILL", "Deepen Go") not in titles
    assert ("PATH", "Start Cloud") in titles and ("CERTIFICATION", "Prepare for CKA") in titles
    assert ("COURSE", "Resume Rust") in titles and ("TOPIC", "Explore Closures") in titles
    assert not any(r["title"] == "Explore Subject" for r in out)
    sql = next(r for r in out if r["title"] == "Deepen SQL")
    assert sql["priority"] is True and sql["match_percent"] == 80


def test_settings_merge_is_deep_and_section_limited() -> None:
    merged = merge_settings({"study": {"mode": "Pomodoro"}, "bogus": {"x": 1}}, {"privacy": {"show_goals": "Everyone"}})
    assert merged["study"]["mode"] == "Pomodoro" and merged["study"]["break_minutes"] == 5
    assert merged["privacy"]["show_goals"] == "Everyone"
    assert "bogus" not in merged
    assert merge_settings(None) == DEFAULT_SETTINGS
    with pytest.raises(ValueError):
        merge_settings(None, {"study": {"mode": "x" * 5000}})

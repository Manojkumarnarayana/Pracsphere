"""Assets & Property workspace screens (mockscreens 16.xx)."""

from __future__ import annotations

import asyncio
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.assets_screens import aggregates
from app.modules.assets_screens.models import MODELS
from app.modules.assets_screens.router import CONFIGS, routers
from app.modules.assets_screens.schemas import SCHEMAS, not_null_fields
from app.modules.assets_screens.spec import BY_PATH, READ_KEY, RESOURCES, WRITE_KEY
from app.shared.testing import build_test_client

WS = uuid4()
BASE = f"/api/v1/assets/workspaces/{WS}"


def test_spec_is_consistent():
    assert len({r.key for r in RESOURCES}) == len(RESOURCES)
    assert len({r.path for r in RESOURCES}) == len(RESOURCES)
    for resource in RESOURCES:
        names = {f.name for f in resource.fields}
        assert set(resource.search) <= names, resource.key
        assert resource.stats_field in names, resource.key
        assert set(resource.filter_fields) <= names, resource.key
        if resource.due_field:
            assert resource.due_field in names, resource.key
        assert len(resource.table) <= 40
        for field in resource.enum_fields:
            assert field.default in field.enum


def test_models_have_columns_and_tables():
    for resource in RESOURCES:
        model = MODELS[resource.key]
        assert model.__tablename__ == resource.table
        for field in resource.fields:
            assert hasattr(model, field.name)
        assert hasattr(model, "workspace_id") and hasattr(model, "deleted_at")


def test_route_table_covers_every_resource():
    paths = {(m, r.path) for router in routers for r in router.routes for m in r.methods}
    for resource in RESOURCES:
        base = f"/assets/workspaces/{{workspace_id}}/{resource.path}"
        assert ("GET", base) in paths
        assert ("POST", base) in paths
        assert ("GET", f"{base}/stats") in paths
        assert ("PATCH", f"{base}/{{record_id}}") in paths
        assert ("DELETE", f"{base}/{{record_id}}") in paths
    for extra in ("overview-data", "report-insights", "value-trend", "summary/{path}"):
        assert ("GET", f"/assets/workspaces/{{workspace_id}}/{extra}") in paths


def test_permission_keys_are_screen_scoped():
    for config in CONFIGS.values():
        assert config.read_key == READ_KEY == "asset.screen.read"
        assert config.write_key == WRITE_KEY == "asset.screen.manage"


def test_create_schema_validation():
    create, update, _read = SCHEMAS["properties"]
    ok = create(name="Sunrise", monthly_rent=3500, property_type="RESIDENTIAL")
    assert ok.status == "ACTIVE" and ok.ownership_type == "SELF"
    with pytest.raises(ValidationError):
        create(name="")
    with pytest.raises(ValidationError):
        create(name="x", property_type="CASTLE")
    with pytest.raises(ValidationError):
        create(name="x", monthly_rent=-1)
    with pytest.raises(ValidationError):
        create(name="x", unknown_field=1)
    # explicit nulls for NOT NULL columns fall back to defaults / are dropped on update
    assert create(name="x", status=None).status == "ACTIVE"
    assert "status" not in update(status=None).model_dump(exclude_unset=True)
    assert update(version=3, current_value=10).model_dump(exclude_unset=True) == {
        "version": 3,
        "current_value": 10.0,
    }


def test_required_fields_per_spec():
    create, _u, _r = SCHEMAS["rent_payments"]
    with pytest.raises(ValidationError):
        create(property_name="A")
    create(tenant_name="Rahul", due_amount=25000, due_date=date(2026, 10, 1))
    assert "status" in not_null_fields(BY_PATH["rent-payments"])


def test_http_validation_returns_422():
    client = build_test_client(*routers)
    response = client.post(f"{BASE}/tenants", json={"name": ""})
    assert response.status_code == 422
    response = client.post(f"{BASE}/maintenance", json={"title": "AC", "priority": "URGENT"})
    assert response.status_code == 422
    response = client.get(f"{BASE}/properties", params={"limit": 0})
    assert response.status_code == 422


def test_last_months_wraps_year():
    assert aggregates.last_months(3, date(2026, 1, 15)) == ["2025-11", "2025-12", "2026-01"]
    assert len(aggregates.last_months(12)) == 12


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _StubSession:
    def __init__(self, rows):
        self._rows = rows

    async def execute(self, _stmt):
        return _Rows(self._rows)


def test_value_trend_carries_latest_valuation_forward():
    today = date.today()
    keys = aggregates.last_months(4)
    first = date(int(keys[0][:4]), int(keys[0][5:]), 10)
    rows = [
        ("Home", first, Decimal("100")),
        ("Land", first, Decimal("50")),
        ("Home", date(int(keys[2][:4]), int(keys[2][5:]), 5), Decimal("120")),
    ]
    result = asyncio.run(aggregates.value_trend(_StubSession(rows), uuid4(), "PROPERTY", 4))
    assert [p["value"] for p in result["points"]] == [150.0, 150.0, 170.0, 170.0]
    assert result["current"] == 170.0
    assert result["change_pct"] == round((170 - 150) / 150 * 100, 1)
    assert today  # silence unused


def test_value_trend_empty():
    result = asyncio.run(aggregates.value_trend(_StubSession([]), uuid4(), "ASSET", 3))
    assert result["current"] == 0.0 and result["change_pct"] is None


def test_invalid_aggregate_field_rejected():
    from app.core.problem_details import AppError

    with pytest.raises(AppError):
        aggregates._column(BY_PATH["tenants"], "name", {"money"})
    with pytest.raises(AppError):
        aggregates._column(BY_PATH["tenants"], "nope", {"str"})


class _SummaryStub:
    """Every GROUP BY returns the same rows; scalars return 3; sums return zeros."""

    def __init__(self, rows):
        self._rows = rows

    async def scalar(self, _stmt):
        return 3

    async def execute(self, _stmt):
        rows = self._rows

        class _Result:
            def one(self):
                return [Decimal("0")] * 20

            def all(self):
                return rows

        return _Result()


def test_summary_counts_boolean_fields():
    rows = [(True, 2), (False, 1), (None, 4)]
    result = asyncio.run(aggregates.summary(_SummaryStub(rows), uuid4(), BY_PATH["documents"]))
    assert result["counts"]["verified"] == {"true": 2, "false": 5}
    assert result["total"] == 3

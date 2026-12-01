"""Foundation tests: domain router auto-registration + CRUD kit contract."""

from __future__ import annotations

import sys
import types

import pytest
from fastapi import APIRouter

from app.api import domain_routers
from app.api.domain_routers import (
    discover_domain_routers,
    domain_package_names,
    include_domain_routers,
)
from app.shared.crud import (
    ResourceConfig,
    ScreenCreateBase,
    ScreenReadBase,
    ScreenUpdateBase,
    build_crud_router,
)
from app.shared.migration_helpers import deterministic_uuid, permission_keys


def _install_fake_package(monkeypatch, name: str, router: APIRouter | None, broken=False):
    pkg = types.ModuleType(f"app.modules.{name}")
    pkg.__path__ = []  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, f"app.modules.{name}", pkg)
    if broken:
        # importing router raises
        monkeypatch.delitem(sys.modules, f"app.modules.{name}.router", raising=False)

        import importlib

        real_import = importlib.import_module

        def fake_import(module_name, *a, **k):
            if module_name == f"app.modules.{name}.router":
                raise RuntimeError("boom")
            return real_import(module_name, *a, **k)

        monkeypatch.setattr(domain_routers.importlib, "import_module", fake_import)
        return
    if router is not None:
        mod = types.ModuleType(f"app.modules.{name}.router")
        mod.router = router  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, f"app.modules.{name}.router", mod)


def test_naming_convention_is_discovered() -> None:
    names = domain_package_names()
    for stub in ("projects", "service_tickets", "jobs"):
        assert stub in names
    assert all(n.endswith("_screens") or n in domain_routers.TOP_LEVEL_STUB_PACKAGES for n in names)


def test_empty_stubs_are_skipped_not_fatal() -> None:
    routers, report = discover_domain_routers()
    assert not report.failed
    assert "projects" in report.skipped_empty or "projects" in {n for n, _ in routers}


def test_screen_router_is_included_and_errors_tolerated(monkeypatch) -> None:
    good = APIRouter(prefix="/zz-good")

    @good.get("/ping")
    async def ping() -> dict[str, str]:
        return {"ok": "1"}

    _install_fake_package(monkeypatch, "zz_good_screens", good)
    monkeypatch.setattr(
        domain_routers, "domain_package_names", lambda: ["zz_good_screens"]
    )
    monkeypatch.delenv("PRACWORKOS_STRICT_DOMAIN_ROUTERS", raising=False)
    target = APIRouter()
    report = include_domain_routers(target)
    assert report.included == ["zz_good_screens"]
    assert ("GET", "/zz-good/ping") in domain_routers._route_signatures(target)


def test_broken_router_is_logged_not_raised(monkeypatch) -> None:
    _install_fake_package(monkeypatch, "zz_bad_screens", None, broken=True)
    monkeypatch.setattr(domain_routers, "domain_package_names", lambda: ["zz_bad_screens"])
    monkeypatch.delenv("PRACWORKOS_STRICT_DOMAIN_ROUTERS", raising=False)
    report = include_domain_routers(APIRouter())
    assert "zz_bad_screens" in report.failed


def test_strict_mode_raises(monkeypatch) -> None:
    _install_fake_package(monkeypatch, "zz_bad_screens", None, broken=True)
    monkeypatch.setattr(domain_routers, "domain_package_names", lambda: ["zz_bad_screens"])
    monkeypatch.setenv("PRACWORKOS_STRICT_DOMAIN_ROUTERS", "1")
    with pytest.raises(RuntimeError):
        include_domain_routers(APIRouter())


def test_main_app_still_imports() -> None:
    from app.main import app

    assert app.routes


class _Model:  # placeholder, never touches the DB in this test
    id = None


class _Read(ScreenReadBase):
    title: str


class _Create(ScreenCreateBase):
    title: str


class _Update(ScreenUpdateBase):
    title: str | None = None


def test_crud_factory_route_table_workspace_scope() -> None:
    config = ResourceConfig(
        model=_Model,
        namespace="zz",
        resource="thing",
        path="things",
        prefix="/zz/workspaces/{workspace_id}",
        read_schema=_Read,
        create_schema=_Create,
        update_schema=_Update,
    )
    router = build_crud_router(config)
    table = domain_routers._route_signatures(router)
    base = "/zz/workspaces/{workspace_id}/things"
    assert ("GET", base) in table
    assert ("POST", base) in table
    assert ("GET", base + "/stats") in table
    assert ("GET", base + "/{record_id}") in table
    assert ("PATCH", base + "/{record_id}") in table
    assert ("DELETE", base + "/{record_id}") in table
    assert ("POST", base + "/{record_id}/restore") in table
    assert config.read_key == "zz.thing.read"
    assert config.write_key == "zz.thing.manage"


def test_crud_factory_openapi_builds() -> None:
    from app.shared.testing import build_test_client

    config = ResourceConfig(
        model=_Model,
        namespace="zz",
        resource="thing",
        path="things",
        prefix="/zz",
        scope="organization",
        read_schema=_Read,
        create_schema=_Create,
        update_schema=_Update,
    )
    client = build_test_client(build_crud_router(config))
    schema = client.get("/openapi.json").json()
    assert "/api/v1/zz/things" in schema["paths"]


def test_permission_keys_and_deterministic_ids() -> None:
    keys = permission_keys("zz", ["thing"])
    assert ("zz.thing.read", "zz.thing", "read") in keys
    assert ("zz.thing.manage", "zz.thing", "manage") in keys
    assert deterministic_uuid("permission:zz.thing.read") == deterministic_uuid(
        "permission:zz.thing.read"
    )

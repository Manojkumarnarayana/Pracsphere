"""gap1 P1-08: GET /api/search (contract 15) never returns what the person cannot open, nor private or
legal-confidential work (decision PW-P108-1).

Same throwaway-database harness as test_p003_confidentiality_db.py (``PRACWORKOS_TEST_DATABASE_URL`` on a database
migrated to head, runtime role so RLS applies; system grants replayed). People and workspaces come from its
``world`` fixture: admin (org admin), alice and carol (OPEN + PRIVATE workspaces), bob (OPEN only).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import asyncpg
import httpx
import pytest
from fastapi import FastAPI, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.dependencies import get_db_session
from app.core.exception_handlers import install_exception_handlers
from app.modules.identity_access.permissions import Principal, _bind_principal_tenant, get_current_principal
from app.modules.identity_access.repository import IdentityAccessRepository
from app.modules.jobs.router import router as jobs_router
from app.core.config import get_platform_settings
from app.modules.identity_access import pracauth
from app.modules.prachub import search_router as search_module
from app.modules.prachub.search_router import router as search_router, search_principal
from app.vendor.pracauth_client import PracAuthClient
from app.vendor.pracauth_client.testing import FakePracAuth
from app.shared.testing import requires_database
from test_p003_confidentiality_db import ADMIN_URL, TenantSession, World, _plain, engine, ok, world  # noqa: F401

pytestmark = [requires_database, pytest.mark.asyncio]


def client(engine, user: UUID | None) -> httpx.AsyncClient:  # noqa: F811
    """user=None: the real sign-in path (search_principal) with whatever token the request carries."""
    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(search_router)
    app.include_router(jobs_router, prefix="/api/v1")
    maker = async_sessionmaker(engine, class_=TenantSession, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with maker() as db:
            yield db

    async def principal(request: Request) -> Principal:
        async with maker() as auth_session:
            await _bind_principal_tenant(
                request=request, session=auth_session, repository=IdentityAccessRepository(auth_session), user_id=user,
            )
        return Principal(user_id=user, email=f"{user}@example.test", display_name="UAT")

    app.dependency_overrides[get_db_session] = session
    if user is None:
        from app.modules.identity_access.permissions import _authentication_db_session

        app.dependency_overrides[_authentication_db_session] = session
    else:
        app.dependency_overrides[get_current_principal] = principal
        app.dependency_overrides[search_principal] = principal
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def hits(api: httpx.AsyncClient, q: str, **params) -> dict[str, dict]:
    body = ok(await api.get("/api/search", params={"q": q, **params}))
    assert body["app_key"] and body["types"] == ["job", "task"]
    for item in body["items"]:
        assert set(item) == {"type", "id", "title", "snippet", "url", "updated_at"}
        assert item["url"].startswith("/") and not item["url"].startswith("//")
        assert len(item["snippet"]) <= 200
    return {i["id"]: i for i in body["items"]}


async def _add(w: World, *, task_on: UUID | None = None, tag: str = "") -> UUID:
    """A task in the OPEN workspace, optionally linked to a job."""
    tid = uuid4()
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        await conn.execute(
            "INSERT INTO office_tasks (id, organization_id, workspace_id, reference_code, title, status, priority,"
            " created_by_user_id, job_id, version) VALUES ($1,$2,$3,$4,$5,'TODO','NORMAL',$6,$7,1)",
            tid, w.org, w.ws_open, f"TSK-{tid.hex[:8].upper()}", f"UAT-GAP1-P1-08 task {tag} {w.tag}", w.alice, task_on,
        )
    finally:
        await conn.close()
    return tid


async def test_own_workspace_job_is_found_and_links_to_the_job_workspace(world: World, engine) -> None:  # noqa: F811
    w = world
    found = await hits(client(engine, w.bob), f"UAT open job {w.tag}")
    job = found[str(w.job_open)]
    assert job["type"] == "job" and job["url"] == f"/jobs/job-details/{w.job_open}"
    assert job["updated_at"] and job["updated_at"].endswith("Z")
    assert f"JOB-{w.job_open.hex[:8].upper()}" in job["snippet"]


async def test_job_in_a_workspace_the_person_is_not_in_is_not_found(world: World, engine) -> None:  # noqa: F811
    w = world
    assert str(w.job_private) not in await hits(client(engine, w.bob), w.private_title)
    assert str(w.task_private) not in await hits(client(engine, w.bob), f"UAT private task {w.tag}")
    # Alice is in the PRIVATE workspace and the job is NORMAL: she finds it, and the task in it.
    assert str(w.job_private) in await hits(client(engine, w.alice), w.private_title)
    assert str(w.task_private) in await hits(client(engine, w.alice), f"UAT private task {w.tag}")


@pytest.mark.parametrize("level", ["PRIVATE", "LEGAL_CONFIDENTIAL"])
async def test_private_and_legal_confidential_jobs_never_appear(world: World, engine, level: str) -> None:  # noqa: F811
    w = world
    alice, admin = client(engine, w.alice), client(engine, w.admin)
    task_on_job = await _add(w, task_on=w.job_private, tag="on-confidential")
    plain_task = await _add(w, tag="plain")
    ok(await alice.put(f"/api/v1/jobs/{w.job_private}/confidentiality", json={"confidentiality": level}))

    # Alice may open the job in PracWorkOS (she is named / in the workspace), but search never returns it.
    assert str(w.job_private) in {i["id"] for i in ok(await alice.get("/api/v1/jobs", params={"limit": 200}))["items"]}
    for api in (alice, admin):
        assert str(w.job_private) not in await hits(api, w.private_title)
        found = await hits(api, "UAT-GAP1-P1-08 task")
        assert str(task_on_job) not in found  # task on a confidential job
        assert str(plain_task) in found  # a task without a job still shows
        assert found[str(plain_task)]["url"] == f"/tasks/list-view?task={plain_task}"


async def test_types_and_limit(world: World, engine) -> None:  # noqa: F811
    w = world
    for n in range(3):
        await _add(w, tag=f"many{n}")
    alice = client(engine, w.alice)
    body = ok(await alice.get("/api/search", params={"q": "UAT-GAP1-P1-08 task", "limit": 2}))
    assert len(body["items"]) == 2 and body["truncated"] is True
    only_jobs = ok(await alice.get("/api/search", params={"q": "UAT", "types": "job"}))
    assert {i["type"] for i in only_jobs["items"]} == {"job"}
    ok(await alice.get("/api/search", params={"q": "UAT", "types": "invoice"}), 422)
    ok(await alice.get("/api/search", params={"q": "U"}), 422)
    ok(await alice.get("/api/search", params={"q": "UAT", "limit": 21}), 422)


async def test_pracauth_token_from_prachub_is_accepted_and_checked(world: World, engine, monkeypatch) -> None:  # noqa: F811
    """PracHub forwards the person's PracAuth token: grant required, linked local user required, level re-applied."""
    w = world
    fake = FakePracAuth(issuer="http://pracauth.test", tenant="uat")
    pracauth.set_client(PracAuthClient("http://pracauth.test", issuer="http://pracauth.test", tenant="uat",
                                       transport=fake.transport()))
    settings = get_platform_settings().model_copy(update={
        "pracworkos_auth_provider": "pracauth", "pracauth_url": "http://pracauth.test",
        "pracauth_issuer": "http://pracauth.test", "pracauth_tenant": "uat", "pracauth_tenant_id": fake.tenant_id,
        "pracauth_default_org": str(w.org), "pracauth_default_workspace": str(w.ws_open)})
    monkeypatch.setattr(search_module, "get_platform_settings", lambda: settings)
    bob_sub, stranger_sub = str(uuid4()), str(uuid4())
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        await conn.execute("UPDATE users SET pracauth_user_id=$1 WHERE id=$2", bob_sub, w.bob)
    finally:
        await conn.close()
    api = client(engine, None)
    try:
        def bearer(sub: str, roles: list[str]) -> dict:
            return {"Authorization": "Bearer " + fake.sign(sub, roles=roles)}

        r = await api.get("/api/search", params={"q": f"UAT open job {w.tag}"}, headers=bearer(bob_sub, ["app:pracworkos:member"]))
        found = {i["id"] for i in ok(r)["items"]}
        assert str(w.job_open) in found and str(w.job_private) not in found
        # Same person, but not the PRIVATE workspace: still not found with a direct title search.
        r = await api.get("/api/search", params={"q": w.private_title}, headers=bearer(bob_sub, ["app:pracworkos:member"]))
        assert ok(r)["items"] == []
        # No PracWorkOS grant -> 403; never signed in to PracWorkOS -> 403; bad token -> 401; no token -> 401.
        ok(await api.get("/api/search", params={"q": "UAT"}, headers=bearer(bob_sub, ["app:pracgst:admin"])), 403)
        ok(await api.get("/api/search", params={"q": "UAT"}, headers=bearer(stranger_sub, ["app:pracworkos:admin"])), 403)
        other = FakePracAuth(issuer="http://pracauth.test", tenant="uat")  # keys PracAuth does not publish
        ok(await api.get("/api/search", params={"q": "UAT"},
                         headers={"Authorization": "Bearer " + other.sign(bob_sub, roles=["app:pracworkos:admin"])}), 401)
        ok(await api.get("/api/search", params={"q": "UAT"}), 401)
    finally:
        pracauth.set_client(None)

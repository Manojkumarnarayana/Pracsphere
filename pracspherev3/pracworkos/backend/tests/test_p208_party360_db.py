"""gap1 P2-08: GET /api/party-360/{party_id} never returns what the person cannot open, nor private or legal-confidential
work (decision PW-P108-1), nor closed jobs.

Same throwaway-database harness as test_p108_search_db.py (``PRACWORKOS_TEST_DATABASE_URL`` on a database migrated to head,
runtime role so RLS applies). People and workspaces come from the P0-03 ``world`` fixture: admin (org admin), alice and
carol (OPEN + PRIVATE workspaces), bob (OPEN only)."""

from __future__ import annotations

from uuid import UUID, uuid4

import asyncpg
import httpx
import pytest

from app.modules.prachub.party360_router import router as party360_router
from app.modules.prachub.search_router import search_principal
from app.shared.testing import requires_database
from test_p003_confidentiality_db import ADMIN_URL, World, _plain, engine, ok, world  # noqa: F401
from test_p108_search_db import client as search_client

pytestmark = [requires_database, pytest.mark.asyncio]


def client(engine, user: UUID) -> httpx.AsyncClient:  # noqa: F811
    api = search_client(engine, user)
    app = api._transport.app  # type: ignore[attr-defined]
    app.include_router(party360_router)
    assert search_principal in app.dependency_overrides
    return api


async def _link(w: World, party: str, *jobs: UUID) -> None:
    """One office client per workspace of the given jobs, linked to the PracHub party, and the jobs pointed at it."""
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        for job in jobs:
            ws = await conn.fetchval("SELECT workspace_id FROM office_jobs WHERE id=$1", job)
            cid = await conn.fetchval("SELECT id FROM office_clients WHERE workspace_id=$1 AND party_id=$2", ws, party)
            if cid is None:
                cid = uuid4()
                await conn.execute(
                    "INSERT INTO office_clients (id, organization_id, workspace_id, reference_code, name, status,"
                    " created_by_user_id, party_id, version) VALUES ($1,$2,$3,$4,'UAT-GAP1-P2-08 client','ACTIVE',$5,$6,1)",
                    cid, w.org, ws, f"CLI-{cid.hex[:8].upper()}", w.alice, party)
            await conn.execute("UPDATE office_jobs SET client_id=$1 WHERE id=$2", cid, job)
    finally:
        await conn.close()


async def jobs(api: httpx.AsyncClient, party: str) -> dict[str, dict]:
    body = ok(await api.get(f"/api/party-360/{party}"))
    assert body["party_id"] == party and body["sections"][0]["key"] == "jobs"
    for item in body["sections"][0]["items"]:
        assert set(item) == {"type", "id", "title", "status", "date", "snippet", "url"}
        assert item["url"] == f"/jobs/job-details/{item['id']}"
    return {i["id"]: i for i in body["sections"][0]["items"]}


async def test_open_jobs_follow_workspace_visibility(world: World, engine) -> None:  # noqa: F811
    w = world
    party = str(uuid4())
    await _link(w, party, w.job_open, w.job_private)
    assert set(await jobs(client(engine, w.bob), party)) == {str(w.job_open)}  # not in the PRIVATE workspace
    assert set(await jobs(client(engine, w.alice), party)) == {str(w.job_open), str(w.job_private)}
    assert await jobs(client(engine, w.alice), str(uuid4())) == {}  # another party


@pytest.mark.parametrize("level", ["PRIVATE", "LEGAL_CONFIDENTIAL"])
async def test_confidential_and_closed_jobs_never_appear(world: World, engine, level: str) -> None:  # noqa: F811
    w = world
    party = str(uuid4())
    await _link(w, party, w.job_open, w.job_private)
    alice, admin = client(engine, w.alice), client(engine, w.admin)
    ok(await alice.put(f"/api/v1/jobs/{w.job_private}/confidentiality", json={"confidentiality": level}))
    for api in (alice, admin):
        assert str(w.job_private) not in await jobs(api, party)
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        await conn.execute("UPDATE office_jobs SET status='COMPLETED' WHERE id=$1", w.job_open)
    finally:
        await conn.close()
    assert await jobs(alice, party) == {}

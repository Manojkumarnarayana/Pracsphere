"""gap1 P2-05 UAT fixture for pracworkos (throwaway database only; fictional data, no real identifiers).

Creates (or refreshes; re-running is safe):
* organization `uat-p205-firm` (run the API with PRACWORKOS_HUB_ORGANIZATION=uat-p205-firm and
  PRACAUTH_DEFAULT_ORG=uat-p205-firm) and its office workspace `uat-p205-office`, owned by the fictional user
  "UAT Office Owner" (the run-as user engagement jobs are created as);
* office client `UAT-GAP1-P2-05 Client Pvt Ltd` linked to the PracHub party in UAT_PARTY_ID;
* the UAT people linked to the fake PracAuth user ids in UAT_IDS (ids.json written by mkenv): UAT Admin and UAT Approver
  (organization admin + workspace admin) and UAT Preparer (organization member + workspace member).

Run after `alembic upgrade head`, `scripts/provision_runtime_role.py` and `scripts/replay_role_grants.py`, from
pracworkos/backend with the backend venv; refuses anything but 127.0.0.1:49332/p205_pracworkos*:
    MIGRATION_DATABASE_URL=... UAT_PARTY_ID=<party id> UAT_IDS=<ids.json> .venv/Scripts/python ../../docs/gap-implementation-1/P2-05/uat/seed_pracworkos.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import asyncpg

ORG_SLUG = "uat-p205-firm"
WS_SLUG = "uat-p205-office"
CLIENT_NAME = "UAT-GAP1-P2-05 Client Pvt Ltd"
OWNER_EMAIL = "uat-office-owner@uat.example.com"
PEOPLE = (("uat-admin@uat.example.com", "UAT Admin", "admin"), ("uat-approver@uat.example.com", "UAT Approver", "admin"),
          ("uat-preparer@uat.example.com", "UAT Preparer", "member"))


def _id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"gap1-p2-05-uat-pracworkos/{name}")


def _dsn() -> str:
    url = os.environ.get("MIGRATION_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    for prefix in ("postgresql+psycopg://", "postgresql+asyncpg://"):
        url = url.replace(prefix, "postgresql://")
    return url


async def _role(conn, key: str) -> UUID | None:
    return await conn.fetchval("SELECT id FROM roles WHERE key=$1 AND organization_id IS NULL", key)


async def _assign(conn, org: UUID, user: UUID, key: str, scope_type: str, scope_id: UUID) -> bool:
    role = await _role(conn, key)
    if role is None:
        return False
    exists = await conn.fetchval(
        "SELECT 1 FROM role_assignments WHERE principal_id=$1 AND role_id=$2 AND scope_type=$3 AND scope_id=$4"
        " AND revoked_at IS NULL", user, role, scope_type, scope_id)
    if not exists:
        await conn.execute(
            "INSERT INTO role_assignments (id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id,"
            " source, version) VALUES ($1,$2,'USER',$3,$4,$5,$6,'MANUAL',1)", uuid4(), org, user, role, scope_type, scope_id)
    return True


async def _user(conn, uid: UUID, email: str, name: str, org: UUID | None, pracauth_id: str | None = None) -> UUID:
    found = await conn.fetchval("SELECT id FROM users WHERE email_normalized=$1", email.lower())
    if found is None:
        await conn.execute(
            "INSERT INTO users (id,email,email_normalized,display_name,status,version) VALUES ($1,$2,$3,$4,'ACTIVE',1)",
            uid, email, email.lower(), name)
        found = uid
    if org is not None:
        await conn.execute("UPDATE users SET primary_organization_id=COALESCE(primary_organization_id,$1) WHERE id=$2",
                           org, found)
    if pracauth_id:
        await conn.execute("UPDATE users SET pracauth_user_id=$1 WHERE id=$2", pracauth_id, found)
    return found


async def _memberships(conn, org: UUID, ws: UUID, user: UUID) -> None:
    if not await conn.fetchval("SELECT 1 FROM organization_memberships WHERE organization_id=$1 AND user_id=$2", org, user):
        await conn.execute(
            "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version)"
            " VALUES ($1,$2,$3,'ACTIVE',false,1)", uuid4(), org, user)
    if not await conn.fetchval("SELECT 1 FROM memberships WHERE workspace_id=$1 AND user_id=$2", ws, user):
        await conn.execute(
            "INSERT INTO memberships (id, workspace_id, organization_id, user_id, status, version)"
            " VALUES ($1,$2,$3,$4,'ACTIVE',1)", uuid4(), ws, org, user)


async def main() -> int:
    dsn = _dsn()
    if "@127.0.0.1:49332/p205_pracworkos" not in dsn:
        print("Refusing: MIGRATION_DATABASE_URL must be postgresql on 127.0.0.1:49332/p205_pracworkos*")
        return 2
    party_id = os.environ.get("UAT_PARTY_ID", "").strip()
    ids = json.loads(Path(os.environ["UAT_IDS"]).read_text(encoding="utf-8"))
    if not party_id:
        print("Set UAT_PARTY_ID to the PracHub party id of the UAT client")
        return 2
    conn = await asyncpg.connect(dsn)
    roles_ok = True
    try:
        async with conn.transaction():
            owner = await _user(conn, _id("owner"), OWNER_EMAIL, "UAT Office Owner", None)
            org = await conn.fetchval("SELECT id FROM organizations WHERE slug=$1", ORG_SLUG)
            if org is None:
                org = _id("org")
                await conn.execute(
                    "INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version)"
                    " VALUES ($1,$2,'UAT Firm (gap1 P2-05)','TEAM','ACTIVE',$3,1)", org, ORG_SLUG, owner)
            await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", org, owner)
            ws = await conn.fetchval("SELECT id FROM workspaces WHERE organization_id=$1 AND slug=$2", org, WS_SLUG)
            if ws is None:
                ws = _id("workspace")
                await conn.execute(
                    "INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version)"
                    " VALUES ($1,$2,'UAT Office',$3,'OFFICE','ACTIVE',$4,1)", ws, org, WS_SLUG, owner)
            await _memberships(conn, org, ws, owner)
            roles_ok &= await _assign(conn, org, owner, "organization_admin", "ORGANIZATION", org)
            roles_ok &= await _assign(conn, org, owner, "workspace_admin", "WORKSPACE", ws)
            for email, name, level in PEOPLE:
                person = await _user(conn, _id(email), email, name, org, ids[email])
                await _memberships(conn, org, ws, person)
                if level == "admin":
                    roles_ok &= await _assign(conn, org, person, "organization_admin", "ORGANIZATION", org)
                    roles_ok &= await _assign(conn, org, person, "workspace_admin", "WORKSPACE", ws)
                else:
                    roles_ok &= await _assign(conn, org, person, "organization_member", "ORGANIZATION", org)
                    roles_ok &= await _assign(conn, org, person, "workspace_member", "WORKSPACE", ws)
            client = await conn.fetchval("SELECT id FROM office_clients WHERE workspace_id=$1 AND reference_code='UAT-P205'", ws)
            if client is None:
                client = _id("client")
                await conn.execute(
                    "INSERT INTO office_clients (id, organization_id, workspace_id, reference_code, name, company_name, status,"
                    " created_by_user_id, version) VALUES ($1,$2,$3,'UAT-P205',$4,$4,'ACTIVE',$5,1)",
                    client, org, ws, CLIENT_NAME, owner)
            await conn.execute(
                "UPDATE office_clients SET party_id=$1, party_name=$2, party_entity_type='company_private', "
                "party_synced_at=now(), version=version+1 WHERE id=$3", party_id, CLIENT_NAME, client)
    finally:
        await conn.close()
    print(f"organization {ORG_SLUG} = {org}; workspace {WS_SLUG} = {ws}; client = {client}")
    if not roles_ok:
        print("WARNING: system roles missing; run scripts/replay_role_grants.py, then this script again")
        return 1
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    sys.exit(asyncio.run(main()))

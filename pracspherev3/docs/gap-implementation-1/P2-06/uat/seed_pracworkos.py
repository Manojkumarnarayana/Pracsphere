"""gap1 P2-06 UAT fixtures for pracworkos (throwaway database only; fictional data). SQL as the database owner.

Creates organization `uat-p206-firm` (run the API with PRACWORKOS_HUB_ORGANIZATION=uat-p206-firm), its workspace, the UAT people
with the fake PracAuth ids (from `GET 127.0.0.1:49990/__uat/users`), one job `UAT-GAP1-P2-06 monthly books` assigned to the UAT
employee and due this Friday, two budgeted checklist items (4 h and 3 h) and this week's time for the employee: Monday 5 h and
Tuesday 1 h approved, Wednesday 2 h submitted. Refuses anything but 127.0.0.1:49932/p206_*.

    MIGRATION_DATABASE_URL=postgresql://uat:...@127.0.0.1:49932/p206_pw_uat  .venv/Scripts/python seed_pracworkos.py
"""
from __future__ import annotations

import asyncio
import os
from datetime import date, datetime, time, timedelta, timezone
from uuid import NAMESPACE_URL, UUID, uuid5

import asyncpg
import httpx

MON = date.today() - timedelta(days=date.today().weekday())


def _id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"gap1-p2-06-uat-pracworkos/{name}")


async def main() -> None:
    dsn = os.environ["MIGRATION_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://").replace("postgresql+asyncpg://", "postgresql://")
    assert "127.0.0.1:49932/p206_" in dsn, "UAT database only"
    users = httpx.get("http://127.0.0.1:49990/__uat/users").json()
    people = {"admin": ("uat-hr-admin@uat.example.com", "organization_admin"), "manager": ("uat-manager@uat.example.com", "organization_admin"),
              "employee": ("uat-employee@uat.example.com", "organization_member")}
    org, ws, owner = _id("org"), _id("ws"), _id("admin")
    c = await asyncpg.connect(dsn)
    try:
        async with c.transaction():
            for key, (email, _) in people.items():
                await c.execute("INSERT INTO users (id,email,email_normalized,display_name,status,version,pracauth_user_id) VALUES ($1,$2,$2,$3,'ACTIVE',1,$4)"
                                " ON CONFLICT (id) DO NOTHING", _id(key), email, users[email]["name"], users[email]["id"])
            await c.execute("INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version) VALUES ($1,'uat-p206-firm',"
                            "'UAT-GAP1-P2-06 firm','TEAM','ACTIVE',$2,1) ON CONFLICT (id) DO NOTHING", org, owner)
            await c.execute("INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version) VALUES "
                            "($1,$2,'UAT office','uat-p206-office','OFFICE','ACTIVE',$3,1) ON CONFLICT (id) DO NOTHING", ws, org, owner)
            for key, (_, role) in people.items():
                await c.execute("INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) VALUES ($1,$2,$3,'ACTIVE',false,1)"
                                " ON CONFLICT (id) DO NOTHING", _id("om-" + key), org, _id(key))
                await c.execute("INSERT INTO memberships (id,workspace_id,organization_id,user_id,status,version) VALUES ($1,$2,$3,$4,'ACTIVE',1)"
                                " ON CONFLICT (id) DO NOTHING", _id("m-" + key), ws, org, _id(key))
            job, emp = _id("job"), _id("employee")
            await c.execute("INSERT INTO office_jobs (id,organization_id,workspace_id,reference_code,title,created_by_user_id,assigned_to_user_id,"
                            "status,due_at) VALUES ($1,$2,$3,'UAT-P206-1','UAT-GAP1-P2-06 monthly books',$4,$5,'IN_PROGRESS',$6)"
                            " ON CONFLICT (id) DO NOTHING", job, org, ws, owner, emp,
                            datetime.combine(MON + timedelta(days=4), time(12, tzinfo=timezone.utc)))
            for n, (title, budget) in enumerate((("Prepare ledger", 240), ("Reconcile bank", 180))):
                item = _id(f"item-{n}")
                await c.execute("INSERT INTO jobs_checklist_items (id,organization_id,job_id,title,created_by_user_id,position) VALUES ($1,$2,$3,$4,$5,$6)"
                                " ON CONFLICT (id) DO NOTHING", item, org, job, title, owner, n + 1)
                await c.execute("INSERT INTO pw_job_items (id,organization_id,job_id,checklist_item_id,created_by_user_id,budget_minutes,billing_basis)"
                                " VALUES ($1,$2,$3,$4,$5,$6,'time') ON CONFLICT (id) DO NOTHING", _id(f"pw-{n}"), org, job, item, owner, budget)
            for n, (day, minutes, status) in enumerate(((0, 300, "APPROVED"), (1, 60, "APPROVED"), (2, 120, "PENDING"))):
                await c.execute("INSERT INTO jobs_time_entries (id,organization_id,job_id,entry_code,user_id,entry_date,duration_minutes,billable,"
                                "status,created_by_user_id) VALUES ($1,$2,$3,$4,$5,$6,$7,true,$8,$5) ON CONFLICT (id) DO NOTHING",
                                _id(f"te-{n}"), org, job, f"TE-P206-{n}", emp, MON + timedelta(days=day), minutes, status)
    finally:
        await c.close()
    print("pracworkos UAT fixtures ready for week", MON)


if __name__ == "__main__":
    asyncio.run(main())

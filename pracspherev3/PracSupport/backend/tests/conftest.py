"""Shared fixtures for endpoint tests.

The test database is forced via environment BEFORE anything imports
app.* — load_dotenv() never overrides variables that are already set,
and real environment variables outrank the .env file for
pydantic-settings, so the app lands on the throwaway database.

The suite needs only PostgreSQL: TEST_POSTGRES_URL, a disposable database (default
postgresql+asyncpg://postgres@127.0.0.1:5434/pracsupport_test, max_locks_per_transaction=1024). Every table is dropped
and created once per session.

The session fixture `pgdb` is a PostgreSQL test database handle (the name is historical: tests seed and read rows with
`pgdb.<table>.insert_one / find_one / find / update_one / delete_many ...`, a small synchronous dict-filter shim over
the tables). Only PostgreSQL is involved.
"""

import asyncio
import os
from contextlib import asynccontextmanager

os.environ["PRACSUPPORT_SLA_WORKER"] = "0"
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-not-for-production-0123456789")
TEST_POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "postgresql+asyncpg://postgres@127.0.0.1:5434/pracsupport_test")
os.environ["POSTGRES_URL"] = TEST_POSTGRES_URL

from datetime import UTC, datetime

import pytest

DEFAULT_PASSWORD = "CorrectHorse9!"


def unscoped_tables(names) -> set:
    """The names (former collections) that have a table but whose table is NOT tenant-scoped. Names with no table at
    all (collections of removed features) are ignored: there is nothing left to scope."""
    import app.db.tables  # noqa: F401  registers every table
    from app.db.base import metadata

    return {n for n in names if n in metadata.tables and not metadata.tables[n].info.get("tenant_scoped")}


def _pg_reset() -> None:
    """Drop and create every PostgreSQL table in the test database."""
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    import app.db.tables  # noqa: F401  registers every table
    from app.db.base import metadata

    async def go():
        engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool)
        async with engine.begin() as conn:
            # PRACSUPPORT_TEST_REUSE_SCHEMA=1: when the schema already matches (same table count), empty every table
            # instead of dropping and creating ~1,600 tables (minutes on a busy machine). Default: full recreate.
            if os.getenv("PRACSUPPORT_TEST_REUSE_SCHEMA") == "1":
                from sqlalchemy import text

                have = set((await conn.execute(text(
                    "select tablename from pg_tables where schemaname = 'public'"))).scalars())
                if set(metadata.tables) <= have:
                    names = ", ".join(f'"{n}"' for n in metadata.tables)
                    await conn.execute(text(f"truncate {names}"))
                    await engine.dispose()
                    return
            await conn.run_sync(metadata.drop_all)
            await conn.run_sync(metadata.create_all)
        await engine.dispose()

    asyncio.run(go())
    _requests_tables_state["fresh"] = True


# ---------------------------------------------------------------------------------------------------------------
# Identity cluster on PostgreSQL (users, roles, groups, tenants, tenant_memberships, auth_login_attempts,
# auth_sessions; app/db/tables/identity.py). Tests keep writing `pgdb.users.find_one(...)`: the `pgdb` fixture
# routes these collection names to a small synchronous dict-filter shim over the PostgreSQL tables (simple
# filters only: equality, _id, $in, $ne, $or; updates $set/$inc/$push/$addToSet/$pull/$pullAll/$unset/$setOnInsert).
# Async tests use `identity_pg_unit()` (a unit of work on a NullPool engine).
# ---------------------------------------------------------------------------------------------------------------

IDENTITY_PG_COLLECTIONS = (
    "users",
    "roles",
    "groups",
    "tenants",
    "tenant_memberships",
    "auth_login_attempts",
    "auth_sessions",
)


def _identity_engine():
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.base import json_dumps

    return create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)


def identity_pg_run(fn):
    """Run `await fn(conn)` in one committed transaction on the test PostgreSQL (sync callers only)."""

    async def go():
        engine = _identity_engine()
        try:
            async with engine.begin() as conn:
                return await fn(conn)
        finally:
            await engine.dispose()

    return asyncio.run(go())


def identity_pg_unit():
    """`async with identity_pg_unit():` gives async test code a PostgreSQL unit of work (current_pg())."""

    from contextlib import asynccontextmanager

    from app.db.engine import pg_session

    @asynccontextmanager
    async def unit():
        from app.db.engine import _unit

        if _unit.get() is not None:  # already inside a unit (e.g. requests_pg_unit): join it
            yield
            return
        engine = _identity_engine()
        try:
            async with pg_session(engine):
                yield
        finally:
            await engine.dispose()

    return unit()


def identity_pg_ensure_tenant(key, slug, name, active=True):
    """Get-or-create a tenant by key in PostgreSQL (creating the identity tables if missing); returns its id.

    For test modules that run their own small app instead of the session `client`."""

    from app.db import query as q
    from app.db.base import metadata
    from app.db.tables import identity

    async def go(pg):
        await pg.run_sync(lambda c: metadata.create_all(c, tables=[
            getattr(identity, n) for n in IDENTITY_PG_COLLECTIONS
        ]))
        row = await q.upsert(
            pg,
            identity.tenants,
            match={"key": key},
            set_on_insert={"slug": slug, "name": name, "active": active, "created_at": datetime.now(UTC)},
        )
        return row["_id"]

    return identity_pg_run(go)


def _identity_table(name):
    from app.db.tables import identity

    return getattr(identity, name)


def _identity_conds(table, filters):
    from sqlalchemy import and_, or_

    conds = []
    arrays = {c.name for c in table.columns if c.type.__class__.__name__ == "JSONB" and c.name != "data"}

    for key, value in (filters or {}).items():
        if key == "$or":
            conds.append(or_(*[and_(*_identity_conds(table, sub)) for sub in value]))
            continue
        if key == "_id":
            col = table.c.id
            if isinstance(value, dict) and "$in" in value:
                conds.append(col.in_([str(v) for v in value["$in"]]))
            else:
                conds.append(col == str(value))
            continue
        if key in table.c and key != "data":
            col = table.c[key]
            if isinstance(value, dict) and "$in" in value:
                if key in arrays:
                    conds.append(or_(*[col.contains([v]) for v in value["$in"]]))
                else:
                    conds.append(col.in_(value["$in"]))
            elif isinstance(value, dict) and "$ne" in value:
                conds.append(col.is_not(None) if value["$ne"] is None else col.is_distinct_from(value["$ne"]))
            elif isinstance(value, dict) and "$exists" in value:
                conds.append(col.is_not(None) if value["$exists"] else col.is_(None))
            elif value is None:
                conds.append(col.is_(None))
            elif key in arrays and not isinstance(value, list):
                conds.append(col.contains([value]))
            else:
                conds.append(col == value)
            continue
        conds.append(table.c.data.contains({key: value}))

    return conds


class _IdentityResult:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class IdentityPgCollection:
    """dict-filter (sync) access to one identity table, for tests."""

    def __init__(self, name):
        self.name = name
        self.table = _identity_table(name)

    def find_one(self, filters=None, projection=None, sort=None):
        from app.db import query as q

        return identity_pg_run(lambda pg: q.get(pg, self.table, *_identity_conds(self.table, filters)))

    def find(self, filters=None, projection=None):
        from app.db import query as q

        return identity_pg_run(lambda pg: q.find(pg, self.table, *_identity_conds(self.table, filters)))

    def count_documents(self, filters=None):
        from app.db import query as q

        return identity_pg_run(lambda pg: q.count(pg, self.table, *_identity_conds(self.table, filters)))

    def insert_one(self, document):
        from app.db import query as q

        row = identity_pg_run(lambda pg: q.insert(pg, self.table, document))
        document.setdefault("_id", row["_id"])
        return _IdentityResult(inserted_id=row["_id"])

    @staticmethod
    def _changes(update):
        pull = dict(update.get("$pull") or {})
        for key, values in (update.get("$pullAll") or {}).items():
            pull[key] = {"$in": list(values)}
        return {
            "set_": update.get("$set"),
            "inc": update.get("$inc"),
            "push": update.get("$push"),
            "add_to_set": update.get("$addToSet"),
            "pull": pull or None,
            "unset": list(update.get("$unset") or []) or None,
        }

    def _update(self, filters, update, *, many, upsert=False):
        from app.db import query as q

        changes = self._changes(update)

        async def go(pg):
            conds = _identity_conds(self.table, filters)
            rows = await q.update(pg, self.table, *conds, limit_one=not many, **changes)
            if rows or not upsert:
                return len(rows), None
            doc = {k: v for k, v in (filters or {}).items() if not k.startswith("$")}
            doc.update(update.get("$setOnInsert") or {})
            doc.update(update.get("$set") or {})
            for k, v in (update.get("$inc") or {}).items():
                doc[k] = doc.get(k, 0) + v
            for k, v in (update.get("$addToSet") or {}).items():
                doc[k] = list(v["$each"]) if isinstance(v, dict) and "$each" in v else [v]
            row = await q.insert(pg, self.table, doc)
            return 0, row["_id"]

        matched, upserted = identity_pg_run(go)
        return _IdentityResult(matched_count=matched, modified_count=matched, upserted_id=upserted)

    def update_one(self, filters, update, upsert=False):
        return self._update(filters, update, many=False, upsert=upsert)

    def update_many(self, filters, update, upsert=False):
        return self._update(filters, update, many=True, upsert=upsert)

    def delete_one(self, filters):
        return self.delete_many(filters)

    def delete_many(self, filters):
        from app.db import query as q

        n = identity_pg_run(lambda pg: q.delete(pg, self.table, *_identity_conds(self.table, filters)))
        return _IdentityResult(deleted_count=n)


# Knowledge / implementation briefs / support operations (app/db/tables/knowledge.py, support_ops.py): the same
# dict-filter shim, for tests that seed or inspect these collections. Reads and deletes ignore tenants (like
# `records_pg_get`); inserts need an explicit `tenant_id` on tenant-scoped tables, as the seeds do.
SUPPORT_OPS_PG_COLLECTIONS = (
    "knowledge_articles",
    "knowledge_article_votes",
    "implementation_briefs",
    "implementation_brief_versions",
    "implementation_brief_events",
    "portal_attachments",
    "record_watchers",
    "support_team_members",
    "request_escalations",
    "oncall_schedules",
    "oncall_rotations",
    "slo_definitions",
    "slo_measurements",
    "prometheus_targets",
    "log_sources",
)


class SupportOpsPgCollection(IdentityPgCollection):
    """dict-filter (sync) access to one knowledge / support-operations table, for tests."""

    def __init__(self, name):
        import app.db.tables  # noqa: F401
        from app.db.base import metadata

        self.name = name
        self.table = metadata.tables[name]

    def _out(self, doc):
        if self.name == "portal_attachments":  # the file bytes are the `file_data` column
            blob = doc.pop("file_data", None)
            doc["data"] = bytes(blob) if blob is not None else None
        return doc

    def _rows(self, filters, sort=None, limit=None):
        from sqlalchemy import select

        from app.db import query as q
        from app.db.base import to_docs

        async def fn(pg):
            stmt = select(self.table).where(*_identity_conds(self.table, filters))
            for key, direction in sort or []:
                col = q.field(self.table, key)
                stmt = stmt.order_by(col.desc() if direction < 0 else col.asc())
            if limit:
                stmt = stmt.limit(limit)
            return to_docs((await pg.execute(stmt)).all())

        return [self._out(d) for d in identity_pg_run(fn)]

    def find_one(self, filters=None, projection=None, sort=None):
        rows = self._rows(filters, sort, limit=1)
        return rows[0] if rows else None

    def find(self, filters=None, projection=None):
        return self._rows(filters)

    def count_documents(self, filters=None):
        return len(self._rows(filters))

    def insert_one(self, document):
        from app.db import query as q

        doc = dict(document)
        if self.name == "portal_attachments" and "data" in doc:
            doc["file_data"] = doc.pop("data")
        if self.table.info.get("tenant_scoped") and not doc.get("tenant_id"):
            # tables made tenant-scoped by gap1 P0-04 (watchers, team members, ...): seed rows belong to the
            # session's TEST tenant (the tenant `make_user` puts every user in) unless a test names another
            doc["tenant_id"] = _default_test_tenant_id()
        row = identity_pg_run(lambda pg: q.insert(pg, self.table, doc))
        document.setdefault("_id", row["_id"])
        return _IdentityResult(inserted_id=row["_id"])

    def delete_many(self, filters):
        from sqlalchemy import delete

        async def fn(pg):
            return (await pg.execute(delete(self.table).where(*_identity_conds(self.table, filters)))).rowcount

        return _IdentityResult(deleted_count=identity_pg_run(fn))

    def _update(self, filters, update, *, many, upsert=False):
        raise NotImplementedError("tests update these tables through the API, not the shim")


# ---------------------------------------------------------------------------------------------------------------
# DevOps cluster on PostgreSQL (app/db/tables/devops.py): repositories, branches, commits, pull requests,
# pipelines, deployments, DevOps change records, credentials. Tests seed and read them through the same dict-filter
# shim as the support-operations tables (insert_one with an explicit tenant_id, find_one, find, count_documents,
# delete_many), plus `index_information()` read from the PostgreSQL catalog.
# ---------------------------------------------------------------------------------------------------------------

DEVOPS_PG_COLLECTIONS = (
    "branch_policies",
    "branches",
    "change_activity",
    "change_approvals",
    "change_records",
    "commits",
    "deployment_approvals",
    "deployment_environments",
    "deployments",
    "devops_counters",
    "devops_secrets",
    "devops_variables",
    "devops_trace_edges",
    "git_ssh_keys",
    "personal_access_tokens",
    "pipeline_artifacts",
    "pipeline_jobs",
    "pipeline_logs",
    "pipeline_runs",
    "pipelines",
    "pull_request_reviews",
    "pull_requests",
    "repositories",
    "runner_heartbeats",
    "audit_logs",  # converted in the pilot; the devops tests read their audit rows
)


class DevopsPgCollection(SupportOpsPgCollection):
    def index_information(self):
        """{index name: {"unique": bool, "key": [(column, 1), ...]}} from the PostgreSQL catalog."""
        from sqlalchemy import text

        async def fn(pg):
            rows = (await pg.execute(text(
                "select i.relname, x.indisunique, "
                "array(select a.attname from unnest(x.indkey) with ordinality k(attnum, ord) "
                "join pg_attribute a on a.attrelid = t.oid and a.attnum = k.attnum order by k.ord) "
                "from pg_index x join pg_class t on t.oid = x.indrelid join pg_class i on i.oid = x.indexrelid "
                "where t.relname = :name"), {"name": self.name})).all()
            return {name: {"unique": unique, "key": [(c, 1) for c in cols]} for name, unique, cols in rows}

        return identity_pg_run(fn)


# Delivery cluster (app/db/tables/delivery.py): the same shim, plus updates (counters) and index_information().
DELIVERY_PG_COLLECTIONS = (
    "projects",
    "project_counters",
    "project_members",
    "delivery_items",
    "delivery_comments",
    "delivery_activity",
    "delivery_attachments",
    "item_links",
    "boards",
    "sprints",
    "sprint_counters",
    "releases",
    "work_item_dependencies",
)


class DeliveryPgCollection(SupportOpsPgCollection):
    """dict-filter (sync) access to one delivery table, for tests (tenant-agnostic, like the other shims)."""

    def _out(self, doc):
        if self.name == "delivery_attachments":
            blob = doc.pop("file_data", None)
            doc["data"] = bytes(blob) if blob is not None else None
        return doc

    def insert_one(self, document):
        doc = dict(document)
        if self.name == "delivery_attachments" and "data" in doc:
            doc["file_data"] = doc.pop("data")
        from app.db import query as q

        row = identity_pg_run(lambda pg: q.insert(pg, self.table, doc))
        document.setdefault("_id", row["_id"])
        return _IdentityResult(inserted_id=row["_id"])

    def _update(self, filters, update, *, many, upsert=False):
        from sqlalchemy import update as sa_update

        from app.db import query as q

        changes = self._changes(update)
        values = q.update_values(self.table, changes["set_"], changes["inc"], changes["push"], changes["add_to_set"],
                           changes["pull"], changes["unset"])

        async def go(pg):
            stmt = sa_update(self.table).where(*_identity_conds(self.table, filters)).values(values)
            return (await pg.execute(stmt)).rowcount

        n = identity_pg_run(go)
        return _IdentityResult(matched_count=n, modified_count=n, upserted_id=None)

    def index_information(self):
        return {ix.name: {"unique": bool(ix.unique), "key": [c.name for c in ix.columns]} for ix in self.table.indexes}


class PgTestDatabase:
    """The sync test database handle: `db.<table>` / `db["<table>"]` is a shim over that PostgreSQL table."""

    @staticmethod
    def _collection(name):
        import app.db.tables  # noqa: F401  registers every table
        from app.db.base import metadata

        if name in IDENTITY_PG_COLLECTIONS:
            return IdentityPgCollection(name)
        if name in DEVOPS_PG_COLLECTIONS:
            return DevopsPgCollection(name)
        if name in DELIVERY_PG_COLLECTIONS:
            return DeliveryPgCollection(name)
        if name in SUPPORT_OPS_PG_COLLECTIONS or name in metadata.tables:
            return SupportOpsPgCollection(name)
        raise AttributeError(f"no PostgreSQL table named {name!r}")

    def __getitem__(self, name):
        return self._collection(name)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._collection(name)


def _default_test_tenant_id() -> str:
    """Id of the TEST tenant (created by `make_user`)."""
    from sqlalchemy import select

    from app.db.tables.identity import tenants

    async def fn(pg):
        return (await pg.execute(select(tenants.c.id).where(tenants.c.key == "TEST"))).scalar_one()

    return identity_pg_run(fn)


def notifications_pg_find(filt: dict | None = None) -> list[dict]:
    """Rows of the global `notifications` table (PostgreSQL) matching an equality filter, as documents.

    Area: notifications. Stands in for `pgdb.notifications.find(filt)` in endpoint tests."""
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db import query as q
    from app.db.base import json_dumps
    from app.db.tables.notifications import notifications

    async def go():
        engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)
        try:
            async with engine.connect() as conn:
                conds = [q.field(notifications, k) == v if k in notifications.c else q.field(notifications, k).astext == str(v)
                         for k, v in (filt or {}).items()]
                # every tenant's rows: tests observe what the app queued, whichever tenant it ran in
                from app.db.compat import raw_find

                return await raw_find(conn, notifications, *conds, order_by=notifications.c.created_at.asc())
        finally:
            await engine.dispose()

    return asyncio.run(go())


async def notifications_pg_unit_clear() -> None:
    """Empty the global `notifications` table inside the current unit of work (async unit tests on a fake
    the old store); the table is global with a unique dedupe_key, so tests that count rows start from empty."""
    from sqlalchemy import delete

    from app.db.engine import current_pg
    from app.db.tables.notifications import notifications

    await (await current_pg()).execute(delete(notifications))


async def notifications_pg_unit_find() -> list[dict]:
    """All `notifications` rows (oldest first) read inside the current unit of work (async unit tests)."""
    from app.db import query as q
    from app.db.engine import current_pg
    from app.db.tables.notifications import notifications

    from app.db.compat import raw_find

    return await raw_find(await current_pg(), notifications, order_by=notifications.c.created_at.asc())


@pytest.fixture(scope="session")
def pgdb():
    _pg_reset()
    yield PgTestDatabase()


@pytest.fixture(scope="session")
def client(pgdb):
    # Imported lazily so the environment overrides above are in place
    # before app.main builds settings and the middleware.
    from fastapi.testclient import TestClient

    from app.main import app

    # The context manager runs the real lifespan: index creation and
    # the role seeder execute against the test database.
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def make_user(pgdb, client):
    """Create an active user with a tenant membership; returns email."""

    from app.core.security import hash_password

    password_hash = hash_password(DEFAULT_PASSWORD)

    tenant = pgdb.tenants.find_one({"key": "TEST"})
    if tenant is None:
        now = datetime.now(UTC)
        result = pgdb.tenants.insert_one(
            {
                "key": "TEST",
                "slug": "test",
                "name": "Test Tenant",
                "active": True,
                "created_at": now,
            }
        )
        tenant = pgdb.tenants.find_one({"_id": result.inserted_id})

    def _make(
        email: str,
        role_keys: list[str],
        persona: str = "employee",
        group_ids: list[str] | None = None,
    ) -> str:
        now = datetime.now(UTC)
        result = pgdb.users.insert_one(
            {
                "email": email,
                "email_normalized": email.strip().lower(),
                "display_name": email.split("@")[0].title(),
                "persona": persona,
                "password_hash": password_hash,
                "role_keys": role_keys,
                "group_ids": group_ids or [],
                "active": True,
                "created_at": now,
                "updated_at": now,
            }
        )
        pgdb.tenant_memberships.insert_one(
            {
                "tenant_id": str(tenant["_id"]),
                "tenant_key": "TEST",
                "user_id": str(result.inserted_id),
                "workspace_role": "member",
                "default_workspace": True,
                "active": True,
                "created_at": now,
            }
        )
        return email

    return _make


@pytest.fixture(scope="session")
def login(client):
    def _login(email: str) -> dict[str, str]:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": DEFAULT_PASSWORD},
        )
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _login


# ----------------------------------------------------------------------------------------------------------------
async def identity_pg_seed_users(*docs):
    """Seed users into PostgreSQL inside the current unit of work (async unit tests).

    `users` is a global table with unique email/username, so rows with the same `_id` or email are replaced; the
    `_id` may be an ObjectId. Returns the stored documents."""
    from sqlalchemy import delete, or_

    from app.db import query as qh
    from app.db.engine import current_pg
    from app.db.tables.identity import users

    pg = await current_pg()
    prepared = [{**d, "_id": str(d["_id"])} if "_id" in d else dict(d) for d in docs]
    ids = [d["_id"] for d in prepared if "_id" in d]
    emails = [d["email"] for d in prepared if d.get("email")]
    await pg.execute(delete(users).where(or_(users.c.id.in_(ids), users.c.email.in_(emails))))
    return await qh.insert_many(pg, users, prepared)


async def requests_pg_seed_organizations(*docs):
    """Seed customer organisations into PostgreSQL inside the current unit of work (tenant of the unit)."""
    from app.db import query as qh
    from app.db.engine import current_pg
    from app.db.tables.requests import customer_organizations

    prepared = [{**d, "_id": str(d["_id"])} if "_id" in d else dict(d) for d in docs]
    return await qh.insert_many(await current_pg(), customer_organizations, prepared)


# PostgreSQL helpers for the requests / catalogue / queues / customers tables (app/db/tables/requests.py)
# ----------------------------------------------------------------------------------------------------------------

def _requests_pg_engine():
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.base import json_dumps

    return create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)


def _requests_tables():
    from app.db.tables import requests as t

    from app.db.tables.support_ops import support_team_members

    return [t.service_requests, t.request_items, t.fulfilment_tasks, t.catalog_items, t.support_queues,
            t.assignment_rules, t.customer_organizations, t.customer_contacts, support_team_members]


_requests_tables_state = {"fresh": False}


async def _requests_tables_ready(engine) -> None:
    """Unit tests that run without the session `pgdb` fixture still get current table definitions (once)."""
    if _requests_tables_state["fresh"]:
        return
    tables = _requests_tables()
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: tables[0].metadata.drop_all(c, tables=tables))
        await conn.run_sync(lambda c: tables[0].metadata.create_all(c, tables=tables))
    _requests_tables_state["fresh"] = True


def requests_pg_run(fn, tenant_id: str):
    """Run `await fn(pg)` in one committed unit of work, as tenant `tenant_id` (sync tests, `pgdb` fixture style).
    Returns fn's result."""
    from app.db.engine import current_pg, pg_session
    from app.modules.tenancy.scope import tenant_scope

    async def go():
        engine = _requests_pg_engine()
        try:
            await _requests_tables_ready(engine)
            with tenant_scope(str(tenant_id), "TEST", user_id="test"):
                async with pg_session(engine):
                    return await fn(await current_pg())
        finally:
            await engine.dispose()

    return asyncio.run(go())


def requests_pg_insert(table, docs, tenant_id: str):
    """Seed rows into one of the tables (a dict or a list of dicts); returns the stored documents."""
    from app.db import query as qh

    many = docs if isinstance(docs, list) else [docs]
    rows = requests_pg_run(lambda pg: qh.insert_many(pg, table, many), tenant_id)
    return rows if isinstance(docs, list) else rows[0]


@asynccontextmanager
async def requests_pg_unit(seed=None, tenant_id: str | None = None):
    """For async unit tests that call services directly without a database handle: a unit of work on the test
    PostgreSQL in a fresh tenant (so tests never see each other's rows), optionally seeded with
    `{table: [docs]}`. Yields the tenant id."""
    import uuid

    from app.db import query as qh
    from app.db.engine import current_pg, pg_session
    from app.modules.tenancy.scope import tenant_scope

    engine = _requests_pg_engine()
    tid = tenant_id or uuid.uuid4().hex
    try:
        await _requests_tables_ready(engine)
        with tenant_scope(tid, "TEST", user_id="test"):
            async with pg_session(engine):
                for table, docs in (seed or {}).items():
                    await qh.insert_many(await current_pg(), table, docs)
                yield tid
    finally:
        await engine.dispose()

# ----------------------------------------------------------------------------------------------------------------
# records (incident family) on PostgreSQL: seed / read / change rows from sync tests (app/db/tables/records.py).
# Rows carry an explicit tenant_id (as the seeds do); reads ignore tenants unless one is given.
# ----------------------------------------------------------------------------------------------------------------

def _records_pg(fn):
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.base import json_dumps

    async def go():
        engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)
        try:
            async with engine.begin() as conn:
                return await fn(conn)
        finally:
            await engine.dispose()

    return asyncio.run(go())


def records_pg_insert(*docs):
    """Insert record documents (each with its tenant_id) into PostgreSQL `records`."""
    from sqlalchemy import insert

    from app.db.base import new_id, split
    from app.db.tables.records import records

    rows = []
    for doc in docs:
        row = split(records, doc)
        row.setdefault("id", new_id())
        rows.append(row)

    async def fn(conn):
        for row in rows:  # one statement per row: documents may carry different fields
            await conn.execute(insert(records).values(**row))

    if rows:
        _records_pg(fn)


def _records_cond(number=None, tenant_id=None, number_prefix=None):
    from sqlalchemy import and_, true

    from app.db.tables.records import records

    conds = [true()]
    if number is not None:
        conds.append(records.c.number == number)
    if number_prefix is not None:
        conds.append(records.c.number.startswith(number_prefix))
    if tenant_id is not None:
        conds.append(records.c.tenant_id == tenant_id)
    return and_(*conds)


def records_pg_get(number, tenant_id=None):
    """The record document with this number (`_id` and every field), or None."""
    from sqlalchemy import select

    from app.db.base import to_doc
    from app.db.tables.records import records

    async def fn(conn):
        return to_doc((await conn.execute(select(records).where(_records_cond(number, tenant_id)).limit(1))).first())

    return _records_pg(fn)


def records_pg_update(number, set_, tenant_id=None):
    """`update_one({"number": n}, {"$set": set_})` on PostgreSQL; returns the number of rows changed."""
    from sqlalchemy import update

    from app.db.base import column_names, jsonable
    from app.db.tables.records import records

    cols = column_names(records)
    values = {k: v for k, v in set_.items() if k in cols}
    extra = {k: v for k, v in set_.items() if k not in cols}
    if extra:
        values["data"] = records.c.data.op("||")(jsonable(extra))

    async def fn(conn):
        return (await conn.execute(update(records).where(_records_cond(number, tenant_id)).values(values))).rowcount

    return _records_pg(fn)


def records_pg_delete(number=None, number_prefix=None):
    from sqlalchemy import delete

    from app.db.tables.records import records

    async def fn(conn):
        return (await conn.execute(delete(records).where(_records_cond(number, None, number_prefix)))).rowcount

    return _records_pg(fn)


async def _records_pg_prepare():
    """Create (if missing) and empty `records`, `counters`, `approvals`, `audit_logs`; returns a NullPool engine."""
    from sqlalchemy import delete
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.base import json_dumps, metadata
    from app.db.tables.audit import audit_logs
    from app.db.tables.records import approvals, counters, records

    tables = [records, counters, approvals, audit_logs]
    engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: metadata.create_all(c, tables=tables))
        for table in tables:
            await conn.execute(delete(table))
    return engine


@pytest.fixture()
async def records_pg_tables():
    """Only the table preparation of `records_pg_unit`, for tests that open their unit of work themselves
    (e.g. `requests_pg_unit`)."""
    engine = await _records_pg_prepare()
    await engine.dispose()
    yield


@pytest.fixture()
async def records_pg_unit(monkeypatch):
    """For unit tests on a fake (in-memory) database: a PostgreSQL unit of work inside a test tenant, with
    `records`, `counters`, `approvals` and `audit_logs` emptied. Seed rows with `insert_doc(db, doc)`.
    Joins a unit of work that is already open."""
    from app.db import engine as pgeng
    from app.modules.tenancy.scope import tenant_scope

    engine = await _records_pg_prepare()
    monkeypatch.setattr(pgeng, "_engine", engine)
    if pgeng._unit.get() is not None:  # already inside a unit (another cluster's fixture): join it
        yield
    else:
        async with pgeng.pg_session(engine):
            with tenant_scope("records-unit-tenant", "TEST", user_id="test"):
                yield
    await engine.dispose()


# ----------------------------------------------------------------------------------------------------------------
# problem / major incident / status page / CMDB on PostgreSQL (app/db/tables/problem_mi.py)
# ----------------------------------------------------------------------------------------------------------------

def _problem_mi_tables():
    from app.db.tables import problem_mi as t

    return [
        t.problem_counters, t.problems, t.known_errors, t.known_issue_followers, t.major_incident_counters,
        t.major_incidents, t.major_incident_updates, t.major_incident_timeline, t.major_incident_communications,
        t.post_incident_reviews, t.post_incident_actions, t.status_page_counters, t.status_components,
        t.status_incidents, t.status_updates, t.configuration_items, t.service_portfolio_items,
    ]


async def problem_mi_pg_prepare() -> None:
    """Create (if missing) and empty every table of problem_mi.py, so numbering starts at 1 in each test.
    Uses its own connection (committed), so call it before the unit of work touches these tables."""
    from sqlalchemy import delete
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.base import json_dumps, metadata

    tables = _problem_mi_tables()
    engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(lambda c: metadata.create_all(c, tables=tables))
            for table in tables:
                await conn.execute(delete(table))
    finally:
        await engine.dispose()


# ----------------------------------------------------------------------------------------------------------------
# phase 4: generated governance modules (install_record_crud) on PostgreSQL
# ----------------------------------------------------------------------------------------------------------------

def phase4_pg_find(table_name: str, key: str):
    """The row of a phase-4 profile table with this `key` (any tenant) as a document, or None."""
    from sqlalchemy import select

    import app.db.tables  # noqa: F401
    from app.db.base import metadata, to_doc

    table = metadata.tables[table_name]

    async def fn(conn):
        return to_doc((await conn.execute(select(table).where(table.c.key == key).limit(1))).first())

    return _records_pg(fn)


@asynccontextmanager
async def phase4_pg_unit():
    """`async with phase4_pg_unit():` a PostgreSQL unit of work inside a fresh test tenant, for service-level tests
    of phase-4 modules (a new tenant each time, so rows never collide)."""
    import uuid

    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    import app.db.tables  # noqa: F401
    from app.db import engine as pgeng
    from app.db.base import json_dumps, metadata
    from app.modules.tenancy.scope import tenant_scope

    engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(metadata.create_all)
        async with pgeng.pg_session(engine):
            with tenant_scope(uuid.uuid4().hex, "TEST", user_id="test"):
                yield
    finally:
        await engine.dispose()

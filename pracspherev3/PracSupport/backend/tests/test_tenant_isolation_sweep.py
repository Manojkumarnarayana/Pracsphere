"""Two-tenant isolation (gap1 P0-04): every API route, called as tenant B, against tenant A's records.

Setup
- Tenants GAPA and GAPB. `a_admin` is a platform admin (`*`) of A only, `b_admin` a platform admin of B only (the
  strongest grant, so no route answers 403 before it reaches the data).
- Tenant A gets one marker row in EVERY tenant-scoped table: id = MARK_ID, key-like text columns (key, number, slug,
  code, *_key, *_number, *_id) = MARK, every other text column and `data` = PROBE, state/status = "open".
- Real rows for the tables the batch names (watchers, escalations, team members, notifications, status incidents) on
  a real tenant-A request.

The sweep (parametrised over the OpenAPI route table, all ~3,500 operations): every path parameter gets A's identifier
(MARK_ID for *id parameters, MARK otherwise), required query parameters and a minimal valid JSON body are generated
from the schema, and the operation is called as B. It asserts:
1. no response to B carries A's data (PROBE anywhere; MARK / MARK_ID in a GET that did not ask for it);
2. no tenant-A row was changed, deleted or moved to B by any of B's calls (table snapshots before/after);
3. the statement guard (app/db/tenancy.py) saw no SELECT/UPDATE/DELETE on a tenant table without a tenant condition;
4. control: the same GETs as A do return A's markers on many routes (the sweep reaches real data).
Routes that error for other reasons are listed in the report file, not failed here (they are not isolation defects).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.conftest import DEFAULT_PASSWORD, TEST_POSTGRES_URL

MARK = "GAP1MARKA"
PROBE = "GAP1PROBEA"
MARK_ID = "a1a1a1a1a1a1a1a1a1a1a1a1"
KEYLIKE = re.compile(r"^(key|number|slug|code|name_normalized|email_normalized)$|_(key|number|id|code)$")
REPORT = Path(__file__).resolve().parents[3] / "docs" / "gap-implementation-1" / "P0-04" / "route-sweep-report.json"

# Routes whose job is to work before/without a tenant or outside the bearer/tenant model; they are covered by their
# own tests (pre-tenant token flows) and are not called with A's ids here.
SKIP_PREFIXES = (
    "/api/v1/auth/",            # sign-in/out, refresh, password: identity (global), not tenant data
    "/api/v1/devops/git/",      # Git Smart HTTP: PAT basic auth, own tenant binding (tests/test_security*.py)
    "/api/v1/scim/",            # SCIM bearer tokens (tenant from the token)
    "/api/v1/federation-login/",
)


def _engine():
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.base import json_dumps

    return create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool, json_serializer=json_dumps)


def _run(fn):
    async def go():
        eng = _engine()
        try:
            async with eng.begin() as conn:
                return await fn(conn)
        finally:
            await eng.dispose()

    return asyncio.run(go())


def _filler(col, tenant: str, now: datetime):
    from sqlalchemy import ARRAY, BigInteger, Boolean, Date, DateTime, Double, Float, Integer, LargeBinary, Numeric
    from sqlalchemy.dialects.postgresql import JSONB

    name, t = col.name, col.type
    if name == "id":
        return MARK_ID
    if name == "tenant_id":
        return tenant
    if name == "data":
        return {"gap1_probe": PROBE}
    if isinstance(t, JSONB):
        return [MARK]
    if isinstance(t, ARRAY):
        return [MARK]
    if isinstance(t, Boolean):
        return True
    if isinstance(t, (BigInteger, Integer)):
        return 1
    if isinstance(t, (Double, Float, Numeric)):
        return 1.0
    if isinstance(t, LargeBinary):
        return PROBE.encode()
    if isinstance(t, Date) and not isinstance(t, DateTime):
        return now.date()
    if isinstance(t, DateTime) or type(t).__name__ == "UTCDateTime":
        return now
    if name in ("state", "status"):
        return "open"
    if KEYLIKE.search(name):
        return MARK
    return PROBE


def _seed_markers(tenant_a: str) -> list[str]:
    """One marker row for tenant A in every tenant table; returns the table names seeded."""
    import app.db.tables  # noqa: F401
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from app.db.base import metadata

    now = datetime.now(UTC).replace(tzinfo=None)

    async def go(conn):
        done = []
        for t in metadata.sorted_tables:
            if not t.info.get("tenant_scoped"):
                continue
            row = {c.name: _filler(c, tenant_a, now) for c in t.columns}
            async with conn.begin_nested():
                await conn.execute(pg_insert(t).values(**row).on_conflict_do_nothing())
            done.append(t.name)
        return done

    return _run(go)


def _snapshot(tenant: str) -> dict[str, list[str]]:
    """md5 of every row of `tenant` in every tenant table."""
    import app.db.tables  # noqa: F401
    from sqlalchemy import text

    from app.db.base import metadata

    names = sorted(n for n, t in metadata.tables.items() if t.info.get("tenant_scoped"))

    async def go(conn):
        out = {}
        for n in names:
            rows = (await conn.execute(text(f'select md5(t::text) from "{n}" t where tenant_id = :t order by 1'),
                                       {"t": tenant})).scalars().all()
            out[n] = rows
        return out

    return _run(go)


# ------------------------------------------------------------------------------------------------ fixtures

@pytest.fixture(scope="module")
def two_tenants(pgdb, client):
    from app.core.security import hash_password

    now = datetime.now(UTC)
    ids = {}
    for key in ("GAPA", "GAPB"):
        found = pgdb.tenants.find_one({"key": key})
        ids[key] = str(found["_id"]) if found else str(pgdb.tenants.insert_one(
            {"key": key, "slug": key.lower(), "name": f"Tenant {key}", "active": True, "created_at": now}).inserted_id)
    pw = hash_password(DEFAULT_PASSWORD)
    users = {}
    for who, key in (("gap1-a-admin@example.test", "GAPA"), ("gap1-b-admin@example.test", "GAPB")):
        u = pgdb.users.find_one({"email": who})
        uid = str(u["_id"]) if u else str(pgdb.users.insert_one({
            "email": who, "email_normalized": who, "display_name": who.split("@")[0], "persona": "admin",
            "password_hash": pw, "role_keys": ["platform_admin"], "group_ids": [], "active": True,
            "created_at": now, "updated_at": now}).inserted_id)
        if not pgdb.tenant_memberships.find_one({"user_id": uid}):
            pgdb.tenant_memberships.insert_one({
                "tenant_id": ids[key], "tenant_key": key, "user_id": uid, "workspace_role": "owner",
                "default_workspace": True, "active": True, "created_at": now})
        users[key] = uid

    def headers(email):
        r = client.post("/api/v1/auth/login", json={"email": email, "password": DEFAULT_PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return {
        "A": ids["GAPA"], "B": ids["GAPB"], "user_a": users["GAPA"], "user_b": users["GAPB"],
        "ha": headers("gap1-a-admin@example.test"), "hb": headers("gap1-b-admin@example.test"),
    }


@pytest.fixture(scope="module")
def tenant_a_rows(two_tenants):
    """Real tenant-A rows for the five tables the batch names (plus the request they hang on)."""
    from sqlalchemy import insert

    from app.db.base import new_id
    from app.db.tables.notifications import notifications
    from app.db.tables.problem_mi import status_incidents
    from app.db.tables.records import records
    from app.db.tables.requests import support_queues
    from app.db.tables.support_ops import record_watchers, request_escalations, support_team_members

    a, now = two_tenants["A"], datetime.now(UTC).replace(tzinfo=None)
    rows = {"number": "INC9900001", "escalation_id": new_id(), "notification_id": new_id(), "team": "GAP1TEAMA",
            "incident": "SPI9900001"}

    async def go(conn):
        await conn.execute(insert(records).values(id=new_id(), tenant_id=a, number=rows["number"], record_type="incident",
                                                  request_type="incident", active=True, state="new", short_description=PROBE, created_at=now, updated_at=now,
                                                  data={}))
        await conn.execute(insert(record_watchers).values(id=new_id(), tenant_id=a, record_number=rows["number"],
                                                          user_id=two_tenants["user_a"], added_at=now, data={}))
        await conn.execute(insert(request_escalations).values(
            id=rows["escalation_id"], tenant_id=a, record_number=rows["number"], record_type="incident", type="user",
            status="open", level=1, source="user", escalated_by=two_tenants["user_a"], urgency="medium",
            escalated_to_team=rows["team"], created_at=now, updated_at=now,
            data={"reason": PROBE}))
        await conn.execute(insert(support_queues).values(id=new_id(), tenant_id=a, key=rows["team"], name=PROBE,
                                                         active=True, created_at=now, data={}))
        await conn.execute(insert(support_team_members).values(
            id=new_id(), tenant_id=a, team_key=rows["team"], user_id=two_tenants["user_a"], role="agent",
            active=True, created_at=now, data={}))
        # a notification in tenant A addressed to B's user: must not reach B in tenant B
        await conn.execute(insert(notifications).values(
            id=rows["notification_id"], tenant_id=a, event_type="gap1.test", channel="in_app", state="pending",
            resolved_user_id=two_tenants["user_b"], title=PROBE, message=PROBE, created_at=now, data={}))
        await conn.execute(insert(status_incidents).values(
            id=new_id(), tenant_id=a, number=rows["incident"], title=PROBE, state="investigating", impact="minor",
            started_at=now, created_at=now, data={}))

    _run(go)
    return rows


# ------------------------------------------------------------------------------------------------ named tables

def test_named_tables_are_tenant_scoped():
    from tests.conftest import unscoped_tables

    assert not unscoped_tables({"notifications", "record_watchers", "request_escalations", "support_team_members",
                                "status_incidents", "comments", "sla_events", "vault_secrets"})


def test_named_tables_tenant_b_sees_nothing_of_a(client, two_tenants, tenant_a_rows):
    ha, hb, n = two_tenants["ha"], two_tenants["hb"], tenant_a_rows["number"]
    base = "/api/v1/support/agent"

    # control: tenant A sees its own rows
    assert client.get(f"{base}/requests/{n}/watchers", headers=ha).status_code == 200
    assert tenant_a_rows["escalation_id"] in client.get(f"{base}/escalations", headers=ha).text
    assert tenant_a_rows["team"] in client.get(f"{base}/teams", headers=ha).text

    # tenant B: lists do not contain A's rows, A's ids answer 404
    assert client.get(f"{base}/requests/{n}/watchers", headers=hb).status_code == 404
    assert client.post(f"{base}/requests/{n}/watchers", headers=hb,
                       json={"user_id": two_tenants["user_b"]}).status_code == 404
    esc = client.get(f"{base}/escalations", headers=hb)
    assert esc.status_code == 200 and tenant_a_rows["escalation_id"] not in esc.text and PROBE not in esc.text
    for action, body in (("acknowledge", {"note": "gap1 test"}), ("resolve", {"resolution": "gap1 test"})):
        r = client.post(f"{base}/escalations/{tenant_a_rows['escalation_id']}/{action}", headers=hb, json=body)
        assert r.status_code == 404, (action, r.status_code, r.text)
    teams = client.get(f"{base}/teams", headers=hb)
    assert teams.status_code == 200 and tenant_a_rows["team"] not in teams.text
    # delete is idempotent (204), but must not touch A's membership
    client.delete(f"{base}/teams/{tenant_a_rows['team']}/members/{two_tenants['user_a']}", headers=hb)
    assert tenant_a_rows["team"] in client.get(f"{base}/teams", headers=ha).text
    notes = client.get("/api/v1/operations/notifications", headers=hb)
    assert notes.status_code == 200 and PROBE not in notes.text and tenant_a_rows["notification_id"] not in notes.text
    r = client.post(f"/api/v1/operations/notifications/{tenant_a_rows['notification_id']}/read", headers=hb)
    assert r.status_code == 404, r.text
    r = client.post(f"/api/v1/status/incidents/{tenant_a_rows['incident']}/updates", headers=hb,
                    json={"message": "gap1 test", "state": "monitoring"})
    assert r.status_code in (404, 422), r.text
    assert r.status_code != 200


def test_client_supplied_tenant_id_is_ignored_or_refused(client, two_tenants):
    """A tenant_id in a body never decides where a row goes."""
    from app.db.tables.knowledge import knowledge_articles  # noqa: F401  (table import keeps metadata loaded)

    r = client.post("/api/v1/delivery/automation/escalation-rules", headers=two_tenants["hb"], json={
        "key": "GAP1-TENANT-PROBE", "name": "probe", "tenant_id": two_tenants["A"],
        "metadata": {"tenant_id": two_tenants["A"]}})
    assert r.status_code in (200, 201), r.text

    async def where_is(conn):
        from sqlalchemy import select

        from app.db.tables.escalation_rules import delivery_escalation_rules_records as t
        return (await conn.execute(select(t.c.tenant_id).where(t.c.key == "GAP1-TENANT-PROBE"))).scalars().all()

    assert _run(where_is) == [two_tenants["B"]]


# ------------------------------------------------------------------------------------------------ the sweep

def _resolve(schema, comps, depth=0):
    if depth > 8 or not isinstance(schema, dict):
        return {}
    if "$ref" in schema:
        return _resolve(comps.get(schema["$ref"].split("/")[-1], {}), comps, depth + 1)
    return schema


def _example(schema, comps, depth=0):
    s = _resolve(schema, comps, depth)
    if not s or depth > 6:
        return MARK
    for k in ("anyOf", "oneOf", "allOf"):
        if k in s:
            opts = [o for o in s[k] if _resolve(o, comps).get("type") != "null"] or s[k]
            return _example(opts[0], comps, depth + 1)
    if "enum" in s:
        return s["enum"][0]
    if "const" in s:
        return s["const"]
    if "default" in s and s["default"] is not None:
        return s["default"]
    t = s.get("type")
    if t == "object" or "properties" in s:
        props = s.get("properties", {})
        return {k: _example(v, comps, depth + 1) for k, v in props.items() if k in s.get("required", [])}
    if t == "array":
        n = s.get("minItems", 0)
        return [_example(s.get("items", {}), comps, depth + 1) for _ in range(n)]
    if t == "integer":
        return max(int(s.get("minimum", 1)), 1) if "maximum" not in s else int(s.get("minimum", 1))
    if t == "number":
        return float(s.get("minimum", 1.0))
    if t == "boolean":
        return False
    fmt = s.get("format")
    if fmt == "date-time":
        return "2026-11-04T00:00:00"
    if fmt == "date":
        return "2026-11-04"
    if fmt == "email":
        return "gap1@example.test"
    if fmt in ("uri", "url"):
        return "https://example.test/gap1"
    lo = int(s.get("minLength", 0) or 0)
    v = MARK if lo <= len(MARK) else (MARK * (lo // len(MARK) + 1))[:max(lo, len(MARK))]
    if "maxLength" in s:
        v = v[: int(s["maxLength"])]
    return v


def _operations(app):
    spec = app.openapi()
    comps = spec.get("components", {}).get("schemas", {})
    ops = []
    for path, item in sorted(spec["paths"].items()):
        if not path.startswith("/api/v1") or path.startswith(SKIP_PREFIXES):
            continue
        for method in ("get", "post", "put", "patch", "delete"):
            op = item.get(method)
            if op is None:
                continue
            url = path
            for p in re.findall(r"{(\w+)}", path):
                url = url.replace("{" + p + "}", MARK_ID if p == "id" or p.endswith("id") else MARK)
            params = {}
            for prm in op.get("parameters", []):
                if prm.get("in") == "query" and prm.get("required"):
                    params[prm["name"]] = _example(prm.get("schema", {}), comps)
            body = None
            content = (op.get("requestBody") or {}).get("content", {})
            if "application/json" in content:
                body = _example(content["application/json"].get("schema", {}), comps)
            elif content:
                body = "form"  # multipart/form uploads: sent with no body (422) - nothing to read
            ops.append((method.upper(), url, params, body))
    return ops


def _leak(text_: str, method: str, url: str, params: dict) -> str | None:
    if PROBE in text_:
        return "probe"
    if method == "GET":
        asked = url + json.dumps(params)
        if MARK_ID in text_ and MARK_ID not in asked:
            return "mark_id"
        if MARK in text_ and MARK not in asked:
            return "mark"
    return None


def _call(client, method, url, params, body, headers):
    kw = {"headers": headers, "params": params}
    if body is not None and body != "form":
        kw["json"] = body
    try:
        r = client.request(method, url, **kw)
        return r.status_code, r.text
    except Exception as exc:  # a route bug unrelated to tenancy (raised through the TestClient)
        return "error:" + type(exc).__name__, ""


def test_every_route_as_tenant_b_against_tenant_a(client, two_tenants, tenant_a_rows):
    from app.db import tenancy
    from app.main import app

    seeded = _seed_markers(two_tenants["A"])
    assert len(seeded) > 1000
    ops = _operations(app)
    assert len(ops) > 3000, len(ops)
    tenancy.VIOLATIONS.clear()

    # control: the GETs as tenant A (expected to reveal A's markers on many routes)
    a_reveals = set()
    for method, url, params, body in ops:
        if method != "GET":
            continue
        status, text_ = _call(client, method, url, params, body, two_tenants["ha"])
        if isinstance(status, int) and status < 300 and _leak(text_, method, url, params):
            a_reveals.add(url)

    before = _snapshot(two_tenants["A"])
    leaks, statuses, errors = [], {}, []
    # B: GETs first, then mutations (DELETE last so it cannot hide a leak of an earlier call)
    order = {"GET": 0, "POST": 1, "PUT": 2, "PATCH": 3, "DELETE": 4}
    for method, url, params, body in sorted(ops, key=lambda o: order[o[0]]):
        status, text_ = _call(client, method, url, params, body, two_tenants["hb"])
        key = f"{method} {url}"
        statuses[str(status)] = statuses.get(str(status), 0) + 1
        if not isinstance(status, int):
            errors.append({"op": key, "error": status})
            continue
        kind = _leak(text_, method, url, params) if status < 500 else None
        if kind:
            leaks.append({"op": key, "status": status, "kind": kind, "body": text_[:300]})
    after = _snapshot(two_tenants["A"])
    changed = sorted(n for n in before if before[n] != after[n])
    violations = list(tenancy.VIOLATIONS)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "operations": len(ops), "tenant_tables_seeded": len(seeded),
        "routes_revealing_a_data_to_a": len(a_reveals), "tenant_b_status_counts": statuses,
        "tenant_b_leaks": leaks, "tenant_a_tables_changed_by_b": changed, "guard_violations": violations,
        "route_errors_unrelated_to_tenancy": errors,
    }, indent=1, default=str), encoding="utf-8")

    assert not violations, violations[:20]
    assert not leaks, leaks[:20]
    assert not changed, changed
    assert len(a_reveals) >= 200, len(a_reveals)  # the sweep reaches real tenant data

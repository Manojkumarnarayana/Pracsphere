"""PracSync MCP tools for PracMCP (PracSphere contract 9): POST /api/mcp, read only, company scope enforced.

SQLite in memory; the signed-in person is injected by overriding require_finance_user (auth itself is covered in
test_pracauth_mode.py, including the viewer case below)."""
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.auth import AuthenticatedUser, FinanceMembership, require_finance_user
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.tally_data import TallySyncedRecord, TallySyncError, TallySyncRun, TallySyncState

SCHEMA_MAP = {"tally": None}
T = datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)
WHO = {"user": None}


def person(level="member", companies=("Alpha Pvt Ltd",), perms=("finance.foundation.view",)):
    perms = list(perms)
    return AuthenticatedUser(id="u1", username="sai", access_level=None if level == "local" else level,
                             finance_memberships=[FinanceMembership(organisation_id="o1", organisation_name="Firm",
                                                                    role="member", permissions=perms,
                                                                    companies=list(companies))])


@pytest_asyncio.fixture()
async def http():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    tables = [TallySyncState.__table__, TallySyncRun.__table__, TallySyncError.__table__, TallySyncedRecord.__table__]
    async with engine.begin() as c:
        await c.run_sync(lambda conn: Base.metadata.create_all(conn, tables=tables))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        for co in ("Alpha Pvt Ltd", "Beta LLP"):
            s.add(TallySyncState(company=co, updated_at=T, from_date="2026-04-01", to_date="2027-03-31"))
            s.add(TallySyncRun(company=co, status="success", started_at=T, payload={"changed_records": 4, "records": [1, 2]}))
        s.add(TallySyncError(company="Alpha Pvt Ltd", status="failed", started_at=T,
                             payload={"error": "Tally not reachable", "xml": {"big": "x"}}))
        ledgers = [("Ravi Traders", "Sundry Debtors", "-1,500.00"), ("Kumar & Co", "Sundry Debtors", "-250.50"),
                   ("Paper Mart", "Sundry Creditors", "800.00"), ("HDFC Bank", "Bank Accounts", "-12000.00"),
                   ("Sales", "Sales Accounts", "45000.00")]
        for i, (name, parent, bal) in enumerate(ledgers):
            s.add(TallySyncedRecord(company="Alpha Pvt Ltd", dataset="ledgers", record_key=f"k{i}", synced_at=T,
                                    payload={"name": name, "parent": parent, "closing_balance": bal}))
        s.add(TallySyncedRecord(company="Beta LLP", dataset="ledgers", record_key="b", synced_at=T,
                                payload={"name": "Beta Secret", "parent": "Sundry Debtors", "closing_balance": "-9.00"}))
        await s.commit()

    async def test_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[require_finance_user] = lambda: WHO["user"]
    WHO["user"] = person()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(require_finance_user, None)
    await engine.dispose()


async def rpc(http, method, params=None):
    r = await http.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


async def tool(http, name, args=None):
    return (await rpc(http, "tools/call", {"name": name, "arguments": args or {}}))["result"]


@pytest.mark.asyncio
async def test_manifest_and_tool_meta(http):
    assert (await http.get("/api/manifest")).json()["mcp"]["url"] == "/api/mcp"
    tools = {t["name"]: t for t in (await rpc(http, "tools/list"))["result"]["tools"]}
    assert set(tools) == {"list_companies", "sync_runs", "sync_errors", "ledger_balances", "outstanding_summary"}
    assert all(t["annotations"]["readOnlyHint"] is True for t in tools.values())
    assert tools["list_companies"]["_meta"]["pracsphere/data_class"] == "internal"
    assert tools["ledger_balances"]["_meta"]["pracsphere/data_class"] == "client_confidential"


@pytest.mark.asyncio
async def test_companies_only_in_scope(http):
    out = (await tool(http, "list_companies"))["structuredContent"]
    assert [c["company"] for c in out["companies"]] == ["Alpha Pvt Ltd"]
    assert out["companies"][0]["last_run"]["status"] == "success"
    WHO["user"] = person(companies=("*",))
    assert (await tool(http, "list_companies"))["structuredContent"]["count"] == 2


@pytest.mark.asyncio
async def test_other_company_is_refused(http):
    for name in ("sync_runs", "sync_errors", "ledger_balances", "outstanding_summary"):
        r = await tool(http, name, {"company": "Beta LLP"})
        assert r["isError"] and "company_denied" in r["content"][0]["text"], name
    WHO["user"] = person(companies=("*",), perms=())
    r = await tool(http, "sync_runs", {"company": "Alpha Pvt Ltd"})
    assert r["isError"] and "company_denied" in r["content"][0]["text"]


@pytest.mark.asyncio
async def test_runs_and_errors_are_summaries(http):
    runs = (await tool(http, "sync_runs", {"company": "Alpha Pvt Ltd"}))["structuredContent"]["runs"]
    assert runs[0]["summary"] == {"changed_records": 4}
    errs = (await tool(http, "sync_errors", {"company": "Alpha Pvt Ltd"}))["structuredContent"]["errors"]
    assert errs[0]["detail"] == {"error": "Tally not reachable"}


@pytest.mark.asyncio
async def test_ledgers_and_outstanding(http):
    led = (await tool(http, "ledger_balances", {"company": "Alpha Pvt Ltd", "limit": 2}))["structuredContent"]
    assert [x["ledger"] for x in led["ledgers"]] == ["Sales", "HDFC Bank"] and led["total"] == 5
    bank = (await tool(http, "ledger_balances", {"company": "Alpha Pvt Ltd", "group": "bank accounts"}))["structuredContent"]
    assert bank["ledgers"][0]["closing_balance"] == -12000.0
    out = (await tool(http, "outstanding_summary", {"company": "Alpha Pvt Ltd"}))["structuredContent"]
    assert out["receivable"]["total"] == -1750.5 and out["receivable"]["largest"][0]["ledger"] == "Ravi Traders"
    assert out["payable"] == {"ledgers": 1, "total": 800.0, "largest": [{"ledger": "Paper Mart", "balance": 800.0}]}
    assert "Beta Secret" not in str(out)


@pytest.mark.asyncio
async def test_bad_input_and_viewer_reads(http):
    r = await tool(http, "sync_runs", {})
    assert r["isError"] and "company is required" in r["content"][0]["text"]
    r = await tool(http, "ledger_balances", {"company": "Alpha Pvt Ltd", "limit": 500})
    assert r["isError"] and "invalid_input" in r["content"][0]["text"]
    WHO["user"] = person(level="viewer")
    assert (await tool(http, "list_companies"))["isError"] is False

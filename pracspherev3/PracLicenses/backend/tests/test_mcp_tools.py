"""MCP tools for PracMCP (PLATFORM-CONTRACTS contract 9): POST /api/mcp."""
from __future__ import annotations

from app.database import SessionLocal
from app.models import WorkItem
from app.routers.mcp_tools import mask
from app.templates import TEMPLATES

from .helpers import company, ok

DOMAIN = {"deadlines": {"days": 90}, "find_licences": {"expiring_days": 60}}  # tool name -> arguments


def rpc(http, h, method, params=None):  # noqa: ANN001, ANN201
    r = http.post("/api/mcp", headers=h, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


def tool(http, h, name, args=None):  # noqa: ANN001, ANN201
    return rpc(http, h, "tools/call", {"name": name, "arguments": args or {}})["result"]


def _kind() -> str:
    for k, t in TEMPLATES.items():
        if t.get("party_required", True) and (not t.get("party_types") or "company" in t["party_types"]):
            return k
    raise AssertionError("no company work type")


def _job(http, hub, h, **kw):  # noqa: ANN001, ANN201
    return ok(http.post("/api/work", headers=h, json={"kind": _kind(), "party_id": company(hub), "due_date": "2030-01-31", **kw}), 201)


def test_manifest_and_tools_list(http, login):
    assert http.get("/api/manifest").json()["mcp"]["url"] == "/api/mcp"
    h = login("member")
    init = rpc(http, h, "initialize", {"protocolVersion": "2025-06-18"})["result"]
    assert init["serverInfo"]["name"] == "praclicenses"
    tools = {t["name"]: t for t in rpc(http, h, "tools/list")["result"]["tools"]}
    assert set(tools) == {"list_jobs", "get_job", *DOMAIN}
    for t in tools.values():
        assert t["annotations"]["readOnlyHint"] is True
        assert t["_meta"]["pracsphere/data_class"] in ("internal", "client_confidential")
    assert tools["get_job"]["_meta"]["pracsphere/data_class"] == "client_confidential"


def test_list_and_get_job(http, hub, login):
    h = login("member")
    w = _job(http, hub, h, title="MCP test job")
    jobs = tool(http, h, "list_jobs", {"q": "MCP test"})["structuredContent"]["jobs"]
    assert [j["job_id"] for j in jobs] == [w["id"]]
    assert jobs[0]["checklist"] == f"0 / {len(w['steps'])} done" and jobs[0]["client"]
    d = tool(http, h, "get_job", {"job_id": w["id"]})["structuredContent"]
    assert len(d["steps"]) == len(w["steps"]) and d["job_id"] == w["id"]
    assert all("locked_reason" in s and "guidance" in s for s in d["steps"])
    if any(s["after_review"] for s in w["steps"]):
        assert any(s["locked_reason"] for s in d["steps"] if s["after_review"])
    assert tool(http, h, "list_jobs", {"due": "30d"})["isError"] is False


def test_tenant_isolation(http, hub, login):
    h = login("member")
    with SessionLocal() as db:
        x = WorkItem(tenant_id="other-firm", kind=_kind(), title="Someone else's job")
        db.add(x)
        db.commit()
        xid = str(x.id)
    names = [j["title"] for j in tool(http, h, "list_jobs")["structuredContent"]["jobs"]]
    assert "Someone else's job" not in names
    r = tool(http, h, "get_job", {"job_id": xid})
    assert r["isError"] and "not_found" in r["content"][0]["text"]


def test_viewer_reads_and_no_grant_is_refused(http, hub, login):
    _job(http, hub, login("member"))
    assert tool(http, login("viewer"), "list_jobs")["isError"] is False
    r = http.post("/api/mcp", headers=login(None), json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 403


def test_bad_input(http, login):
    h = login("member")
    assert "invalid_input" in tool(http, h, "list_jobs", {"due": "soon"})["content"][0]["text"]
    assert "unknown argument" in tool(http, h, "list_jobs", {"bogus": 1})["content"][0]["text"]
    assert "job_id is required" in tool(http, h, "get_job")["content"][0]["text"]


def test_domain_tools(http, hub, login):
    h = login("member")
    for name, args in DOMAIN.items():
        out = tool(http, h, name, args)
        assert out["isError"] is False, (name, out)


def test_identifiers_are_masked():
    assert mask({"pan": "AAACW1234A", "a": ["1234 5678 9012"]}) == {"pan": "XXXXXX234A", "a": ["XXXXXXXX9012"]}

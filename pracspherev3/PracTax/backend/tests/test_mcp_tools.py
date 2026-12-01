"""PracTax MCP tools for PracMCP (PLATFORM-CONTRACTS contract 9): POST /api/mcp. Shares the session database."""
from __future__ import annotations


def rpc(client, headers, method, params=None):
    r = client.post("/api/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


def tool(client, headers, name, args=None):
    return rpc(client, headers, "tools/call", {"name": name, "arguments": args or {}})["result"]


def test_manifest_and_tools_list(client, auth):
    assert client.get("/api/manifest").json()["mcp"]["url"] == "/api/mcp"
    tools = {t["name"]: t for t in rpc(client, auth, "tools/list")["result"]["tools"]}
    assert set(tools) == {"find_clients", "compliance_calendar", "list_itr_filings", "list_tds_returns", "list_notices"}
    assert all(t["annotations"]["readOnlyHint"] for t in tools.values())
    assert tools["list_notices"]["_meta"]["pracsphere/data_class"] == "client_confidential"
    assert tools["find_clients"]["_meta"]["pracsphere/data_class"] == "internal"


def test_find_clients_masks_pan(client, auth, person):
    out = tool(client, auth, "find_clients", {"q": "Ravi"})["structuredContent"]["clients"]
    row = next(c for c in out if c["client_id"] == person["id"])
    assert row["pan_masked"] == "XXXXXX234D" and "ABCPK1234D" not in str(out)
    assert tool(client, auth, "find_clients", {"q": "ABCPK1234D"})["structuredContent"]["count"] >= 1


def test_calendar_itr_tds_notices(client, auth, person, firm):
    cal = tool(client, auth, "compliance_calendar", {"client_id": firm["id"], "days": 366, "include_done": True})
    assert cal["isError"] is False and cal["structuredContent"]["count"] > 0
    r = client.post("/api/itr", headers=auth, json={"client_id": person["id"], "ay": "2026-27"})
    assert r.status_code in (201, 409), r.text
    itr = tool(client, auth, "list_itr_filings", {"client_id": person["id"]})["structuredContent"]["filings"]
    assert any(f["ay"] == "2026-27" for f in itr)
    client.put("/api/tds/returns", headers=auth, json={"client_id": firm["id"], "fy": "2025-26", "quarter": "Q1",
                                                       "form": "26Q", "status": "filed", "filed_date": "2025-07-30",
                                                       "token_number": "TKN1"})
    tds = tool(client, auth, "list_tds_returns", {"client_id": firm["id"], "fy": "2025-26"})["structuredContent"]
    assert any(t["token_number"] == "TKN1" for t in tds["returns"])
    r = client.post("/api/notices", headers=auth, json={"client_id": person["id"], "section": "143(1)",
                                                        "received_date": "2026-10-01", "response_due_date": "2026-10-31",
                                                        "demand_amount": 5000})
    assert r.status_code == 201, r.text
    n = tool(client, auth, "list_notices", {"client_id": person["id"]})["structuredContent"]["notices"]
    assert any(x["section"] == "143(1)" and x["demand_amount"] == 5000 for x in n)


def test_viewer_reads(client, auth):
    client.post("/api/users", headers=auth, json={"username": "mcpviewer", "password": "viewpass1", "access_level": "viewer"})
    t = client.post("/api/auth/login", json={"username": "mcpviewer", "password": "viewpass1"}).json()["access_token"]
    vh = {"Authorization": f"Bearer {t}"}
    assert tool(client, vh, "find_clients")["isError"] is False


def test_bad_input_and_no_token(client, auth):
    r = tool(client, auth, "list_notices", {"client_id": 999999})
    assert r["isError"] and "not_found" in r["content"][0]["text"]
    r = tool(client, auth, "find_clients", {"entity_type": "trust"})
    assert r["isError"] and "invalid_input" in r["content"][0]["text"]
    assert client.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401

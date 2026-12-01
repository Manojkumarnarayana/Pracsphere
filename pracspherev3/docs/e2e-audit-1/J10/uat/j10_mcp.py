#!/usr/bin/env python3
r"""E2E audit 1, J10: pracMCP gateway permission checks (Pass A `local`).

Needs e2e1-pracmcp running with UPSTREAMS = prachub (and optionally pracgst) on the throwaway network.
    python j10_mcp.py <pracmcp_web_port>

Checks (direct PracAuth-token callers; DIRECT_* limits = internal, read-only):
 - no app:pracmcp grant -> refused; client tenant -> refused.
 - tools/list shows only tools within the ceiling; get_party (cc) and get_party_full (ps) hidden and refused on call.
 - firm-B: find_parties returns no firm-A party.
 - connection limits: personal_sensitive with an external model refused; personal_sensitive by a member refused.
 - app re-checks the level: PracHub's own /api/mcp refuses no-grant.
 - tool call log keeps argument names/digest, never values (read from the pracmcp database).
Writes evidence/mcp.json.
"""
from __future__ import annotations

import json
import subprocess
import sys

import j10lib as L

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 15720
MCP = f"http://127.0.0.1:{PORT}/api/mcp"
HUB = "http://127.0.0.1:15930"
out = {"pass": "local", "checks": []}
MARK = "E2E1J10SECRETARG"


def rpc(tok, method, params=None, url=MCP, i=[0]):
    i[0] += 1
    return L.http("POST", url, tok, body={"jsonrpc": "2.0", "id": i[0], "method": method, "params": params or {}},
                  headers={"Accept": "application/json, text/event-stream"})


def rec(name, ok, note=""):
    out["checks"].append({"check": name, "ok": ok, "note": note})
    print(("PASS " if ok else "FAIL ") + f"{name:45} {note}")


def init(tok):
    return rpc(tok, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                   "clientInfo": {"name": "e2e1-j10", "version": "1"}})


def main():
    v, ng, cl, fb, mem, adm = (L.token(r) for r in ("member", "no-grant", "client-owner", "firmb-admin", "member", "admin"))
    for role, tok in (("anon", None), ("no-grant", ng), ("client-owner", cl)):
        c, b, _ = rpc(tok, "tools/list")
        rec(f"tools/list refused for {role}", c in (401, 403) or (isinstance(b, dict) and "error" in b and not b.get("result")),
            f"{c} {str(b)[:120]}")
    c, b, _ = init(v)
    rec("initialize member (PracMCP needs member)", c == 200, f"{c}")
    c, b, _ = rpc(v, "tools/list")
    names = [t["name"] for t in ((b or {}).get("result") or {}).get("tools", [])]
    out["member_tools"] = names
    rec("member tools/list", c == 200 and bool(names), f"{len(names)} tools: {names[:12]}")
    hidden = [n for n in names if n.endswith(("__get_party", "__get_party_full", "__get_engagement", "__party_activity"))]
    rec("cc/ps tools hidden for direct caller", not hidden, f"visible={hidden}")
    for tool in ("prachub__get_party", "prachub__get_party_full"):
        c, b, _ = rpc(v, "tools/call", {"name": tool, "arguments": {"party_id": MARK}})
        res = (b or {}).get("result") or {}
        err = (b or {}).get("error") or (res.get("isError") and res)
        rec(f"call {tool} refused (data class)", bool(err), str(b)[:160])
    c, b, _ = rpc(v, "tools/call", {"name": "prachub__find_parties", "arguments": {"q": "E2E1"}})
    txt = json.dumps(b)
    rec("member find_parties works", c == 200 and "Alpha" in txt, txt[:160])
    c, b, _ = rpc(fb, "tools/call", {"name": "prachub__find_parties", "arguments": {"q": "Alpha"}})
    txt = json.dumps(b)
    rec("firm-B find_parties has no firm-A party", "E2E1-Alpha" not in txt and "93a908de" not in txt, txt[:160])
    c, b, _ = rpc(fb, "tools/call", {"name": "prachub__find_parties", "arguments": {"q": "E2E1"}})
    txt = json.dumps(b)
    rec("firm-B find_parties sees only firm-B", "Alpha" not in txt, txt[:200])
    # call with a marker value so the log check can look for it
    rpc(v, "tools/call", {"name": "prachub__find_parties", "arguments": {"q": MARK}})
    # direct app call: app re-checks access
    c, b, _ = rpc(ng, "tools/list", url=HUB + "/api/mcp")
    rec("PracHub /api/mcp refuses no-grant (app re-check)", c in (401, 403) or "error" in (b or {}), f"{c} {str(b)[:100]}")
    c, b, _ = rpc(cl, "tools/call", {"name": "find_parties", "arguments": {"q": "E2E1"}}, url=HUB + "/api/mcp")
    rec("PracHub /api/mcp refuses client tenant", c in (401, 403) or "Alpha" not in json.dumps(b), f"{c} {str(b)[:100]}")
    # connection limits
    base = MCP.replace("/api/mcp", "/api")
    c, b, _ = L.http("POST", base + "/connections", mem, body={"name": "e2e1-j10 ext ps", "max_data_class": "personal_sensitive",
                                                                "model_location": "external", "allow_write": False})
    rec("connection ps + external model refused", c == 422, f"{c} {str(b)[:120]}")
    c, b, _ = L.http("POST", base + "/connections", mem, body={"name": "e2e1-j10 local ps", "max_data_class": "personal_sensitive",
                                                                "model_location": "local", "allow_write": False})
    rec("connection ps by member refused", c == 403, f"{c} {str(b)[:120]}")
    c, b, _ = L.http("POST", base + "/connections", v, body={"name": "e2e1-j10 viewer", "max_data_class": "internal",
                                                              "model_location": "external", "allow_write": True})
    rec("connection by viewer (info)", True, f"{c} {str(b)[:120] if c >= 300 else 'created; key returned once'}")
    c, b, _ = L.http("POST", base + "/connections", fb, body={"name": "e2e1-j10 fb", "max_data_class": "internal",
                                                               "model_location": "external", "allow_write": False})
    cid_b = (b or {}).get("id")
    if cid_b:
        c2, b2, _ = L.http("POST", f"{base}/connections/{cid_b}/revoke", adm)
        rec("firm-A admin cannot revoke firm-B connection", c2 == 404, f"{c2}")
    # bogus pmcp key
    c, b, _ = rpc("pmcp_" + "x" * 43, "tools/list")
    rec("unknown pmcp_ key refused", c in (401, 403), f"{c}")
    # argument values in the call log
    r = subprocess.run(["docker", "exec", "e2e1-pracmcp-db-1", "sh", "-c",
                        "psql -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -At -c \"select row_to_json(t)::text from tool_calls t order by created_at desc limit 20\""],
                       capture_output=True, text=True)
    logtxt = r.stdout
    out["tool_calls_sample_cols"] = sorted(json.loads(logtxt.splitlines()[0]).keys()) if logtxt.strip().startswith("{") else r.stderr[:200]
    rec("tool_calls never store argument values", MARK not in logtxt and bool(logtxt.strip()), f"rows={len(logtxt.splitlines())}")
    r = subprocess.run(["docker", "logs", "--tail", "400", "e2e1-pracmcp-api-1"], capture_output=True, text=True)
    rec("api log never has argument values", MARK not in (r.stdout + r.stderr), "")
    r = subprocess.run(["docker", "logs", "--tail", "400", "e2e1-prachub-api-1"], capture_output=True, text=True)
    rec("upstream (PracHub) log never has argument values", MARK not in (r.stdout + r.stderr), "")
    L.save("mcp.json", out)


if __name__ == "__main__":
    main()

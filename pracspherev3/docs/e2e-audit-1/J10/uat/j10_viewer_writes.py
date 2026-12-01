#!/usr/bin/env python3
r"""E2E audit 1, J10: viewer-write re-check for apps where the main sweep's viewer calls came back 401 (a viewer that
had just been provisioned; the app refused, so nothing leaked, but the level check was not reached).

    python j10_viewer_writes.py <key> [<key> ...]

Starts the app lean, waits until the viewer is signed in (GET answers 200), then sends every write operation of the
app as the viewer with an empty body and made-up ids. Expect 403 (or 401/405); anything else is listed.
Writes evidence/viewer-writes-<key>.json.
"""
from __future__ import annotations

import json
import sys
import time

import j10_route_sweep as S
import j10lib as L


def run(key: str) -> dict:
    project = f"e2e1-{key}"
    L._tok.clear()  # fresh tokens per app
    L.dc(project, "up", "-d", "--no-build", *S.services(project))
    svc = S.api_service(project)
    doc, cport = S.openapi(project, svc)
    base = f"http://{S.ALIAS.get(key, key)}-api:{cport}"
    ops = []
    for path, item in sorted(doc.get("paths", {}).items()):
        for m, op in item.items():
            if m in ("post", "put", "patch", "delete") and "logout" not in path:  # logout would end the session under test
                ops.append((m.upper(), path, S.fill(path, (op.get("parameters") or []) + (item.get("parameters") or []))))
    gets = [p for p, item in doc["paths"].items() if "get" in item and "{" not in p and not S.PUBLIC.search(p)]
    ready = None
    for _ in range(30):
        a = L.inner([{"i": 0, "m": "GET", "url": base + gets[0], "token": L.token("viewer")}])[0]
        if a["code"] == 200:
            ready = True
            break
        time.sleep(3)
    res = {"app": key, "pass": "local", "viewer_ready": ready, "rows": [], "not_refused": []}
    reqs = [{"i": i, "m": m, "url": base + u, "token": L.token("viewer"), "body": None if m == "DELETE" else {}}
            for i, (m, p, u) in enumerate(ops)]
    for k in range(0, len(reqs), 200):
        for r in reqs[k:k + 200]:
            r["token"] = L.token("viewer")
        for a in L.inner(reqs[k:k + 200]):
            m, p, _ = ops[a["i"]]
            res["rows"].append({"m": m, "path": p, "code": a["code"]})
            if a["code"] not in (401, 403, 405) and not S.PUBLIC.search(p):
                res["not_refused"].append({"m": m, "path": p, "code": a["code"], "body": a["body"][:160]})
    L.save(f"viewer-writes-{key}.json", res)
    L.dc(project, "stop")
    codes = {}
    for r in res["rows"]:
        codes[r["code"]] = codes.get(r["code"], 0) + 1
    print(f"{key:18} ready={ready} writes={len(ops)} codes={codes} not_refused={[(x['m'], x['path'], x['code']) for x in res['not_refused']]}", flush=True)
    return res


if __name__ == "__main__":
    for k in sys.argv[1:]:
        try:
            run(k)
        except Exception as e:  # noqa: BLE001
            print(k, "ERROR", type(e).__name__, str(e)[:200], flush=True)
            L.dc(f"e2e1-{k}", "stop")

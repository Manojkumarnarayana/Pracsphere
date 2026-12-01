#!/usr/bin/env python3
r"""E2E audit 1, J10: permission sweep of every API route of one throwaway app (Pass A, `local`).

    cd D:\pracspherev3\.claude\worktrees\wf_618ae489-ce9-2\docs\e2e-audit-1\J10\uat; python j10_route_sweep.py <key> [--keep]

1. Starts e2e1-<key> lean (database, api; no workers, no web), waits for health. (prachub: shared core, left running.)
2. Reads the app's OpenAPI document inside the api container and calls EVERY operation DIRECTLY on the API
   (http://<key>-api:<port>, from the probe container on the throwaway network, so routes the web proxy does not forward
   are still tested) as: anon, no-grant, client-owner (client tenant, no grant), viewer (writes only), firm-a admin and
   firm-b admin (GETs without path parameters).
   Path parameters get an id that does not exist (uuid zero / 999999), so a write that passes the auth check answers 404
   or 422 instead of changing anything real.
3. Flags: anon/no-grant/client 2xx on a non-public route (auth bypass candidate), other non-401/403 answers (auth check
   after validation or lookup: ordering/enumeration candidate), viewer write not refused, any 5xx.
4. Writes evidence/routes-<key>.json and prints a summary. Stops the stack unless --keep.
"""
from __future__ import annotations

import json
import re
import sys
import time

import j10lib as L

PUBLIC = re.compile(r"(/health|/healthz|/readyz|/livez|/live$|/ready$|/manifest|/openapi\.json|/docs|/redoc|/version|/meta(/|$)|"
                    r"/branding$|/auth/(mfa/)?(callback|login|logout|config|session|sso|exchange|start|refresh|"
                    r"invitations/(accept|lookup)|password-reset/\w+)|/api/auth/?$|/metrics$|/public/|/webhooks?/|"
                    r"/oauth/token|/\.well-known/)")
SKIP_SERVICES = re.compile(r"worker|scheduler|relay|connector|events|clamav|sender|beat|cron|ocr|mailhog|web|frontend|migrate")
ZERO_UUID = "00000000-0000-4000-8000-000000000000"
ROLES_ALL = ("anon", "no-grant", "client-owner")
ALIAS = {"pracagentchromeex": "pracagent"}  # network alias differs from the folder key
LOGIN_PATHS = {"pracworkos": "/api/v1/auth/login"}  # apps that keep their own session around PracAuth


def services(project: str) -> list[str]:
    out = L.dc(project, "config", "--services").stdout.split()
    return [s for s in out if not SKIP_SERVICES.search(s)]


def api_service(project: str) -> str:
    out = L.dc(project, "config", "--services").stdout.split()
    for s in ("api", "backend", "app"):
        if s in out:
            return s
    raise RuntimeError(f"no api service in {out}")


def openapi(project: str, svc: str) -> tuple[dict, int] | tuple[None, None]:
    end = time.time() + 240
    while time.time() < end:
        for cport in (8000, 8001, 8080, 8010):
            for path in ("/openapi.json", "/api/openapi.json", "/api/v1/openapi.json"):
                r = L.dc(project, "exec", "-T", svc, "python", "-c",
                         f"import urllib.request,sys;sys.stdout.write(urllib.request.urlopen('http://127.0.0.1:{cport}{path}',timeout=10).read().decode())",
                         timeout=60)
                if r.returncode == 0 and r.stdout.startswith("{") and '"paths"' in r.stdout:
                    return json.loads(r.stdout), cport
        # docs disabled: build the document from the app object inside the container, find the port from outside
        r = L.dc(project, "exec", "-T", svc, "python", "-c",
                 "import json,sys\nfrom app.main import app\nsys.stdout.write(json.dumps(app.openapi()))", timeout=120)
        if r.returncode != 0:
            r = L.dc(project, "exec", "-T", "-w", "/app/backend", svc, "python", "-c",
                     "import json,sys\nfrom app.main import app\nsys.stdout.write(json.dumps(app.openapi()))", timeout=120)
        if r.returncode == 0 and r.stdout.lstrip().startswith("{"):
            doc = json.loads(r.stdout[r.stdout.index("{"):])
            key = ALIAS.get(project.removeprefix("e2e1-"), project.removeprefix("e2e1-"))
            for cport in (8000, 8200, 8050, 8001, 8080, 8010):
                a = L.inner([{"i": 0, "m": "GET", "url": f"http://{key}-api:{cport}/openapi.json"}])[0]
                if a["code"]:
                    return doc, cport
        time.sleep(6)
    return None, None


def fill(path: str, params: list[dict]) -> str:
    types = {p.get("name"): (p.get("schema") or {}) for p in params if p.get("in") == "path"}

    def rep(m):
        s = types.get(m.group(1), {})
        if s.get("type") == "integer":
            return "999999"
        if s.get("format") == "uuid" or "id" in m.group(1).lower():
            return ZERO_UUID
        return "e2e1-none"
    return re.sub(r"\{([^}/:]+)(:[^}]*)?\}", rep, path)


def _err(body: str) -> str:
    try:
        b = json.loads(body)
        if isinstance(b, dict):
            return str(b.get("detail") or b.get("error") or b.get("code") or b.get("message") or "")[:90]
        return str(b)[:90]
    except ValueError:
        return body[:60]


def sweep(key: str, keep: bool = False) -> dict:
    project = f"e2e1-{key}"
    res: dict = {"app": key, "pass": "local", "date": time.strftime("%Y-%m-%d %H:%M"), "anomalies": [], "mode": "direct API"}
    if key != "prachub":
        svcs = services(project)
        r = L.dc(project, "up", "-d", "--no-build", *svcs)
        res["started"], res["start_rc"] = svcs, r.returncode
        if r.returncode:
            res["start_err"] = r.stderr[-800:]
    svc = api_service(project)
    doc, cport = openapi(project, svc)
    if not doc:
        res["result"] = "BLOCKED: API did not serve an OpenAPI document"
        res["logs"] = L.dc(project, "logs", "--tail", "30", svc).stdout[-1500:]
        L.save(f"routes-{key}.json", res)
        if not keep and key != "prachub":
            L.dc(project, "stop")
        return res
    base = f"http://{ALIAS.get(key, key)}-api:{cport}"
    res["api"] = base
    login_path = LOGIN_PATHS.get(key)
    if login_path:  # app wraps PracAuth in its own session: sign in through the app (delegated to PracAuth)
        res["auth"] = f"app login {login_path} (delegated to PracAuth)"

        def tok(role):
            tenant, email = L.ROLES[role]
            a = L.inner([{"i": 0, "m": "POST", "url": base + login_path, "body": {"email": email, "password": L.PASSWORD}}])[0]
            res.setdefault("logins", {})[role] = a["code"]
            try:
                b = json.loads(a["body"])
                return b.get("access_token") or (b.get("tokens") or {}).get("access_token")
            except ValueError:
                return None
    else:
        tok = L.token
    toks = {r: tok(r) for r in ("no-grant", "client-owner", "viewer", "firmb-admin", "admin")}
    ops = []
    for path, item in sorted(doc.get("paths", {}).items()):
        for method, op in item.items():
            if method in ("get", "post", "put", "patch", "delete"):
                params = (op.get("parameters") or []) + (item.get("parameters") or [])
                ops.append((method.upper(), path, fill(path, params)))
    # warm-up: one request per role, one after the other, so the just-in-time user row exists before the parallel
    # sweep (6 parallel first requests made several apps answer 401 while each asked PracAuth /v1/me at once)
    warm = next((u for (m, p, u) in ops if m == "GET" and "{" not in p and not PUBLIC.search(p)), None)
    if warm:
        time.sleep(8)
        for _ in range(2):
            for role in ("viewer", "admin", "firmb-admin", "no-grant", "client-owner"):
                L.inner([{"i": 0, "m": "GET", "url": base + warm, "token": toks.get(role)}])
            time.sleep(3)
    reqs, idx = [], {}
    for n, (m, path, upath) in enumerate(ops):
        body = None if m in ("GET", "DELETE") else {}
        roles = list(ROLES_ALL) + (["viewer"] if m != "GET" else (["admin", "firmb-admin"] if "{" not in path else []))
        for role in roles:
            i = len(reqs)
            idx[i] = (n, role)
            reqs.append({"i": i, "m": m, "url": base + upath, "token": toks.get(role), "body": body})
    answers = []
    for k in range(0, len(reqs), 400):
        L.token("viewer")  # keep tokens fresh between chunks
        chunk = reqs[k:k + 400]
        for r in chunk:  # refresh tokens (10 minute lifetime)
            pass
        answers += L.inner(chunk)
        toks = {r: tok(r) for r in toks}
        for r in reqs[k + 400:]:
            n, role = idx[r["i"]]
            if role != "anon":
                r["token"] = toks[role]
    rows = [{"m": m, "path": p, "public": bool(PUBLIC.search(p))} for (m, p, _) in ops]
    for a in answers:
        n, role = idx[a["i"]]
        rows[n][role] = a["code"]
        if a["code"] not in (200, 201, 204):
            rows[n][role + "_err"] = _err(a["body"])
        else:
            rows[n][role + "_body"] = a["body"][:300]
    for row in rows:
        if not row["public"]:
            for role in ROLES_ALL:
                c = row.get(role, 0)
                if 200 <= c < 300:
                    res["anomalies"].append({"kind": f"{role} 2xx", "m": row["m"], "path": row["path"], "code": c,
                                             "body": row.get(role + "_body", "")[:200]})
                elif c not in (401, 403, 405, 0):
                    res["anomalies"].append({"kind": f"{role} not refused", "m": row["m"], "path": row["path"], "code": c,
                                             "err": row.get(role + "_err")})
            if "viewer" in row and row["viewer"] not in (401, 403, 405):
                res["anomalies"].append({"kind": "viewer write not refused", "m": row["m"], "path": row["path"],
                                         "code": row["viewer"], "err": row.get("viewer_err")})
        for role in ("anon", "no-grant", "client-owner", "viewer", "admin", "firmb-admin"):
            if row.get(role, 0) >= 500:
                res["anomalies"].append({"kind": f"5xx as {role}", "m": row["m"], "path": row["path"], "code": row[role],
                                         "err": row.get(role + "_err")})
    res["routes"], res["route_count"], res["result"] = rows, len(rows), "swept"
    L.save(f"routes-{key}.json", res)
    if not keep and key != "prachub":
        L.dc(project, "stop")
    return res


def summary(res: dict) -> str:
    kinds: dict[str, int] = {}
    for a in res.get("anomalies", []):
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    return f"{res['app']:18} {res.get('result')} routes={res.get('route_count')} api={res.get('api')} {kinds}"


if __name__ == "__main__":
    keep = "--keep" in sys.argv
    for k in [a for a in sys.argv[1:] if not a.startswith("--")]:
        try:
            print(summary(sweep(k.lower(), keep)), flush=True)
        except Exception as e:  # noqa: BLE001 record and continue
            print(f"{k:18} ERROR {type(e).__name__}: {str(e)[:300]}", flush=True)
            if k != "prachub":
                L.dc(f"e2e1-{k.lower()}", "stop")

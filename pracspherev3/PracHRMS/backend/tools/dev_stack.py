"""LOCAL DEVELOPMENT ONLY: a fake PracAuth (hosted sign-in + admin API) on 127.0.0.1:8996 and a fake PracFinance on
127.0.0.1:8997 (asset assignments, payroll-journal and reimbursement postings), for running PracHRMS alone.

    python tools/dev_stack.py

Then start PracHRMS with APP_ENV_FILE=.env.dev and run `python tools/dev_seed.py` once. State is in memory; never expose
these ports. Demo users: Sai Kumar (admin), Hema Jasti (admin, HR), Lucky (member, a manager), Manoj (member), No Access.
"""
from __future__ import annotations

import html
import json
import sys
import threading
from pathlib import Path
from urllib.parse import quote

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402

PORT, FINANCE_PORT = 8996, 8997
auth = FakePracAuth(issuer=f"http://127.0.0.1:{PORT}", tenant="acme", tenant_id="dev-tenant")
auth.admin_key = "fake-admin-key"
DEMO = [
    ("sai@demo.test", "Sai Kumar", ["app:prachrms:admin"]),
    ("hema@demo.test", "Hema Jasti", ["app:prachrms:admin"]),
    ("lucky@demo.test", "Lucky", ["app:prachrms:member"]),
    ("manoj@demo.test", "Manoj", ["app:prachrms:member"]),
    ("gate@demo.test", "Gate Desk", ["app:prachrms:member"]),
    ("none@demo.test", "No Access", []),
]
for email, name, roles in DEMO:
    auth.add_user(email, "demo-password-1", roles=roles, display_name=name)


async def login_page(request: Request) -> Response:
    rt = request.query_params.get("return_to", "")
    who = request.query_params.get("as")
    if who in auth.users:
        sep = "&" if "#" in rt else "#"
        return RedirectResponse(f"{rt}{sep}ticket={quote(auth.complete_mfa(who))}", status_code=302)
    rows = "".join(
        f'<p><a class="b" href="/login?return_to={quote(rt)}&as={quote(e)}">{html.escape(u["display_name"] or e)}'
        f' <small>{html.escape(e)} · {html.escape(", ".join(u["roles"]) or "no grant")}</small></a></p>' for e, u in auth.users.items())
    return HTMLResponse(f"""<!doctype html><title>Dev sign-in</title><style>body{{font-family:system-ui;max-width:520px;margin:60px auto;padding:0 16px}}
.b{{display:block;padding:12px 16px;border:1px solid #ccc;border-radius:8px;text-decoration:none;color:#111}}.b:hover{{background:#f3f6fb}}
small{{color:#666;display:block}}</style><h2>PracSphere sign-in (DEV FAKE)</h2><p>Pick a demo user.</p>{rows}""")


async def logout_page(request: Request) -> Response:
    return RedirectResponse(request.query_params.get("return_to") or "/login", status_code=302)


async def forward(request: Request) -> Response:
    body = await request.body()
    req = httpx.Request(request.method, str(request.url), headers=request.headers.raw, content=body)
    r = auth._handle(req)
    return Response(r.content, status_code=r.status_code, headers={k: v for k, v in r.headers.items() if k.lower() == "content-type"})


# ---------------- fake PracFinance ----------------
ASSETS: dict[str, list[dict]] = {}  # employee id -> assignments; POST /api/dev/assets to add one
POSTS: dict[str, dict] = {}


async def finance(request: Request) -> Response:
    if request.headers.get("x-prac-service-key") != "dev-finance-key":
        return JSONResponse({"error": "invalid_service_key"}, status_code=401)
    path = request.url.path
    if path == "/api/int/assets/assignments":
        return JSONResponse({"items": ASSETS.get(request.query_params.get("employee_id", ""), [])})
    if path == "/api/dev/assets" and request.method == "POST":
        b = json.loads(await request.body())
        ASSETS.setdefault(b["employee_id"], []).append({"id": b.get("id", "A-1"), "name": b.get("name", "Laptop"), "kind": "asset",
                                                        "returned": bool(b.get("returned"))})
        return JSONResponse({"ok": True})
    if request.method == "POST":
        key = request.headers.get("idempotency-key", "")
        POSTS.setdefault(key, {"finance_ref": f"FIN-{len(POSTS) + 1:04d}", "path": path, "body": json.loads(await request.body())})
        return JSONResponse({"finance_ref": POSTS[key]["finance_ref"]}, status_code=201)
    return JSONResponse({"error": "not_found"}, status_code=404)


app = Starlette(routes=[Route("/login", login_page), Route("/logout", logout_page),
                        Route("/{path:path}", forward, methods=["GET", "POST", "PATCH", "PUT", "DELETE"])])
finance_app = Starlette(routes=[Route("/{path:path}", finance, methods=["GET", "POST"])])

if __name__ == "__main__":
    threading.Thread(target=uvicorn.run, args=(finance_app,), kwargs={"host": "127.0.0.1", "port": FINANCE_PORT, "log_level": "warning"},
                     daemon=True).start()
    print(f"fake PracAuth http://127.0.0.1:{PORT} (tenant dev-tenant), fake PracFinance http://127.0.0.1:{FINANCE_PORT}  (DEV ONLY)")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")

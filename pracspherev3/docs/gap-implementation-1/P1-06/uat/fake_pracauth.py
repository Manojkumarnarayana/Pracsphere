"""gap1 P1-06 Pass A only: fake PracAuth (hosted sign-in + API) for the PracHub UAT stack, on 127.0.0.1.

Same as PracHub/backend/tools/dev_stack.py but with the port from UAT_AUTH_PORT (default 48390) and UAT users only
(fictional names, no passwords typed anywhere: the sign-in page lets you pick a user). Never expose this port.

    set PYTHONPATH=<worktree>\\PracHub\\backend
    python fake_pracauth.py
"""
from __future__ import annotations

import html
import os
from urllib.parse import quote

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

from app.vendor.pracauth_client.testing import FakePracAuth

PORT = int(os.environ.get("UAT_AUTH_PORT", "48390"))
auth = FakePracAuth(issuer=f"http://127.0.0.1:{PORT}", tenant="acme", tenant_id="uat-tenant")
USERS = [
    ("uat-admin@uat.test", "UAT Admin", ["platform:admin", "app:prachub:admin"]),
    ("uat-manager@uat.test", "UAT Reviewer", ["app:prachub:manager"]),
    ("uat-member@uat.test", "UAT Preparer", ["app:prachub:member"]),
    ("uat-viewer@uat.test", "UAT Viewer", ["app:prachub:viewer"]),
    ("uat-otherapp@uat.test", "UAT Other App", ["app:pracdraftdesk:member"]),
]
for email, name, roles in USERS:
    auth.add_user(email, "unused-" + os.urandom(8).hex(), roles=roles, display_name=name)


async def login_page(request: Request) -> Response:
    rt = request.query_params.get("return_to", "")
    who = request.query_params.get("as")
    if who in auth.users:
        sep = "&" if "#" in rt else "#"
        return RedirectResponse(f"{rt}{sep}ticket={quote(auth.complete_mfa(who))}", status_code=302)
    rows = "".join(
        f'<p><a class="b" href="/login?return_to={quote(rt)}&as={quote(e)}">{html.escape(u["display_name"])}'
        f' <small>{html.escape(", ".join(u["roles"]) or "no grant")}</small></a></p>' for e, u in auth.users.items())
    return HTMLResponse(f"""<!doctype html><title>UAT sign-in</title><style>body{{font-family:system-ui;max-width:520px;margin:60px auto;padding:0 16px}}
.b{{display:block;padding:12px 16px;border:1px solid #ccc;border-radius:8px;text-decoration:none;color:#111}}
small{{color:#666;display:block}}</style><h2>PracSphere sign-in (UAT FAKE)</h2><p>Pick a UAT user.</p>{rows}""")


async def logout_page(request: Request) -> Response:
    return RedirectResponse(request.query_params.get("return_to") or "/login", status_code=302)


async def forward(request: Request) -> Response:
    body = await request.body()
    req = httpx.Request(request.method, str(request.url), headers=request.headers.raw, content=body)
    r = auth._handle(req)  # noqa: SLF001
    return Response(r.content, status_code=r.status_code, headers={k: v for k, v in r.headers.items() if k.lower() == "content-type"})


app = Starlette(routes=[Route("/login", login_page), Route("/logout", logout_page),
                        Route("/{path:path}", forward, methods=["GET", "POST", "PATCH", "DELETE"])])

if __name__ == "__main__":
    print(f"fake PracAuth http://127.0.0.1:{PORT} tenant uat-tenant (UAT ONLY)")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")

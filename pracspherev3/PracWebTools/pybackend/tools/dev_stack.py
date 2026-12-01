"""LOCAL DEVELOPMENT / UAT ONLY: a fake PracAuth with the hosted sign-in page, so PracWebTools runs without PracAuth.

    python tools/dev_stack.py                       # http://127.0.0.1:8990
    DEV_AUTH_PORT=47122 DEV_AUTH_BIND=0.0.0.0 DEV_AUTH_ISSUER=http://127.0.0.1:47122 python tools/dev_stack.py

Then run the API with:
    PRACAUTH_URL=<where the API reaches it>  PRACAUTH_ISSUER=<DEV_AUTH_ISSUER>  SIGN_IN_ORIGIN=<DEV_AUTH_ISSUER>
    PRACAUTH_TENANT=acme  PRACAUTH_TENANT_ID=uat-tenant

The sign-in page offers one made-up UAT user per level, two members (to check that one cannot see the other's
statements) and one person without a grant. Never expose it or use it in production.
"""
from __future__ import annotations

import html
import os
import sys
from pathlib import Path
from urllib.parse import quote

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402

PORT = int(os.environ.get("DEV_AUTH_PORT", "8990"))
BIND = os.environ.get("DEV_AUTH_BIND", "127.0.0.1")
ISSUER = os.environ.get("DEV_AUTH_ISSUER", f"http://127.0.0.1:{PORT}").rstrip("/")
APP_KEY = "pracwebtools"

auth = FakePracAuth(issuer=ISSUER, tenant="acme", tenant_id="uat-tenant")
USERS: dict[str, str] = {}
for email, level, name in [
    ("uat-admin@uat.test", "admin", "UAT Admin"),
    ("uat-member-a@uat.test", "member", "UAT Member A"),
    ("uat-member-b@uat.test", "member", "UAT Member B"),
    ("uat-viewer@uat.test", "viewer", "UAT Viewer"),
    ("uat-nogrant@uat.test", None, "UAT No Access"),
]:
    USERS[email] = auth.add_user(email, "uat-password-1", roles=[f"app:{APP_KEY}:{level}"] if level else [],
                                 display_name=name)


def _forward(handler):  # noqa: ANN001, ANN202
    async def endpoint(request: Request) -> Response:
        body = await request.body()
        req = httpx.Request(request.method, str(request.url), headers=request.headers.raw, content=body)
        try:
            r = handler(req)
        except (httpx.ConnectError, StopIteration):
            return Response(status_code=503)
        return Response(r.content, status_code=r.status_code,
                        headers={k: v for k, v in r.headers.items() if k.lower() == "content-type"})
    return endpoint


async def login_page(request: Request) -> Response:
    rt = request.query_params.get("return_to", "")
    who = request.query_params.get("as")
    if who in USERS:
        sep = "&" if "#" in rt else "#"
        return RedirectResponse(f"{rt}{sep}ticket={quote(auth.complete_mfa(who))}", status_code=302)
    buttons = "".join(
        f'<p><a class="b" data-email="{html.escape(e)}" href="/login?return_to={quote(rt)}&as={quote(e)}">'
        f'{html.escape(auth.users[e]["display_name"])}<small>{html.escape(", ".join(auth.users[e]["roles"]) or "no grant")}'
        f'</small></a></p>' for e in USERS)
    return HTMLResponse(
        "<!doctype html><title>PracSphere sign-in (DEV FAKE)</title><style>body{font-family:system-ui;max-width:460px;"
        "margin:60px auto;padding:0 16px}.b{display:block;padding:12px 16px;border:1px solid #ccc;border-radius:8px;"
        "text-decoration:none;color:#111}small{color:#666;display:block}</style>"
        f"<h2>PracSphere sign-in (DEV FAKE)</h2><p>Pick a UAT user.</p>{buttons}")


async def logout_page(request: Request) -> Response:
    return RedirectResponse(request.query_params.get("return_to") or "/login", status_code=302)


app = Starlette(routes=[Route("/login", login_page), Route("/logout", logout_page),
                        Route("/{path:path}", _forward(auth._handle), methods=["GET", "POST", "PATCH", "DELETE"])])


if __name__ == "__main__":
    print(f"fake PracAuth {ISSUER} on {BIND}:{PORT} (DEV/UAT ONLY)")
    uvicorn.run(app, host=BIND, port=PORT, log_level="warning")

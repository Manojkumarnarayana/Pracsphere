"""LOCAL DEVELOPMENT ONLY: everything PracNGO talks to, faked on one port, so the app runs on its own.

    python tools/dev_stack.py               # 127.0.0.1:8784
    python tools/dev_stack.py --port 49502  # or DEV_STACK_PORT=49502

On that one port:
* /login, /logout, /.well-known/jwks.json, /api/...  fake PracAuth (hosted sign-in with demo users, tenant id dev-tenant)
* /hub/api/...                                       fake PracHub: party search/get/create and events ingest (in memory,
                                                     with synthetic UAT trusts, a society and a Section 8 company)

Start the API with APP_ENV_FILE=.env.dev (see .env.dev.example). Synthetic data only.
State is in memory; restarting this resets the demo parties, so reset the dev database too. Never expose this port.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402
from tests.fake_hub import FakeHub  # noqa: E402

DEMO_USERS = [  # synthetic accounts, public password, dev only
    ("admin@uat.test", "UAT Admin (partner)", ["platform:admin", "app:pracngo:admin"]),
    ("manager@uat.test", "UAT Manager (reviewer)", ["app:pracngo:manager"]),
    ("member@uat.test", "UAT Member (preparer)", ["app:pracngo:member"]),
    ("reviewer@uat.test", "UAT Reviewer (second member)", ["app:pracngo:member"]),
    ("viewer@uat.test", "UAT Viewer", ["app:pracngo:viewer"]),
    ("none@uat.test", "UAT No Access", []),
]
DEMO_PARTIES = [  # synthetic parties only (gap1 P3-01 UAT)
    ("UAT-GAP1-P3-01 Trust", "trust", {"sub_type": "public_charitable"}),
    ("UAT-GAP1-P3-01 Society", "society", {}),
    ("UAT-GAP1-P3-01 Foundation", "company", {"sub_type": "section_8"}),
    ("UAT-GAP1-P3-01 CSR Company", "company", {"sub_type": "private_limited"}),
]


class DevHub(FakeHub):
    """FakeHub that accepts any service key for event ingest (the dev .env carries a dev key)."""

    def _handle(self, req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/events/ingest" and req.method == "POST":
            if not req.headers.get("x-prac-service-key"):
                return httpx.Response(401, json={"detail": "service key required"})
            evs = json.loads(req.content).get("events", [])
            seen = {e["event_id"] for e in self.events}
            self.events.extend(e for e in evs if e["event_id"] not in seen)
            return httpx.Response(202, json={"accepted": len(evs)})
        return super()._handle(req)


def build(port: int) -> Starlette:
    auth = FakePracAuth(issuer=f"http://127.0.0.1:{port}", tenant="acme", tenant_id="dev-tenant")
    for email, name, roles in DEMO_USERS:
        auth.add_user(email, "demo-password-1", roles=roles, display_name=name)
    hub = DevHub()
    for name, et, attrs in DEMO_PARTIES:
        hub.add_party(name, et, **dict(attrs))

    async def login_page(request: Request) -> Response:
        rt = request.query_params.get("return_to", "")
        who = request.query_params.get("as")
        if who in auth.users:
            sep = "&" if "#" in rt else "#"
            return RedirectResponse(f"{rt}{sep}ticket={quote(auth.complete_mfa(who))}", status_code=302)
        rows = "".join(
            f'<p><a class="b" href="/login?return_to={quote(rt)}&as={quote(e)}">{html.escape(u["display_name"])}'
            f' <small>{html.escape(", ".join(u["roles"]) or "no grant")}</small></a></p>' for e, u in auth.users.items())
        return HTMLResponse(f"""<!doctype html><title>Dev sign-in</title><style>body{{font-family:system-ui;max-width:520px;margin:60px auto;padding:0 16px}}
.b{{display:block;padding:12px 16px;border:1px solid #ccc;border-radius:8px;text-decoration:none;color:#111}}.b:hover{{background:#f3f6fb}}
small{{color:#666;display:block}}</style><h2>PracSphere sign-in (DEV FAKE)</h2><p>Pick a demo user.</p>{rows}""")

    async def logout_page(request: Request) -> Response:
        return RedirectResponse(request.query_params.get("return_to") or "/login", status_code=302)

    async def via(handler, request: Request, path: str) -> Response:  # noqa: ANN001
        body = await request.body()
        url = httpx.URL(str(request.url)).copy_with(path=path)
        r = handler(httpx.Request(request.method, url, headers=request.headers.raw, content=body))
        return Response(r.content, status_code=r.status_code, headers={k: v for k, v in r.headers.items() if k.lower() == "content-type"})

    async def hub_route(request: Request) -> Response:
        return await via(hub._handle, request, "/" + request.path_params["path"])

    async def auth_route(request: Request) -> Response:
        return await via(auth._handle, request, request.url.path)

    return Starlette(routes=[
        Route("/login", login_page), Route("/logout", logout_page),
        Route("/hub/{path:path}", hub_route, methods=["GET", "POST", "PATCH", "DELETE"]),
        Route("/{path:path}", auth_route, methods=["GET", "POST", "PATCH", "DELETE"]),
    ])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("DEV_STACK_PORT", "8784")))
    a = ap.parse_args()
    print(f"PracNGO dev stack (fake PracAuth + PracHub) on http://127.0.0.1:{a.port} (DEV ONLY)")
    uvicorn.run(build(a.port), host="127.0.0.1", port=a.port, log_level="warning")

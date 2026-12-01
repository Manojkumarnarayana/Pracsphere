"""LOCAL DEVELOPMENT AND UAT ONLY: everything PracSEBI talks to, faked on one port on 127.0.0.1, so the app runs alone.

    python tools/dev_stack.py               # 127.0.0.1:8894
    python tools/dev_stack.py --port 50391  # or DEV_STACK_PORT

On that one port:
* /login, /logout, /.well-known/jwks.json, /v1/...   fake PracAuth (hosted sign-in: pick a user; no password is typed)
* /hub/api/...                                      fake PracHub: parties, events ingest, engagement and obligation links, and the
                                                    compliance engine answering the SEBI-* rules (unverified, same formulas as the seed)

Run the API with PRACAUTH_URL / PRACAUTH_ISSUER / SIGN_IN_ORIGIN = http://127.0.0.1:<port>, HUB_URL = .../hub,
HUB_SERVICE_KEY=dev-hub-key. State is in memory. Every name here is made up (UAT-GAP1-P3-05 ...). Never expose this port.
"""
from __future__ import annotations

import argparse
import html
import os
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.sebirules import RULES, local_due  # noqa: E402
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402
from tests.fake_hub import FakeHub  # noqa: E402

USERS = [
    ("uat-admin@uat.test", "UAT Admin", ["app:pracsebi:admin"]),
    ("uat-reviewer@uat.test", "UAT Reviewer", ["app:pracsebi:manager"]),
    ("uat-preparer@uat.test", "UAT Preparer", ["app:pracsebi:member"]),
    ("uat-viewer@uat.test", "UAT Viewer", ["app:pracsebi:viewer"]),
    ("uat-otherapp@uat.test", "UAT Other App", ["app:pracfema:member"]),
]
PARTIES = [
    ("UAT-GAP1-P3-05 Ltd", "company", {"cin": "L29299TG2020PLC305305", "pan": "AAZCU0305F", "sub_type": "public_listed"}),
    ("UAT-GAP1-P3-05 Advisers", "company", {"pan": "AAZCU0305G", "sub_type": "private_limited"}),
]
WARNING = "Due date from a rule not yet verified by a professional. Check the cited source before relying on it."


class DevHub(FakeHub):
    """FakeHub that accepts the dev key and answers the compliance engine for the SEBI-* rules."""

    def _item(self, code: str, period: str, due: date) -> dict:
        r = RULES[code]
        return {"rule_code": code, "rule_version": 1, "title": r["title"], "period": period, "statutory_due_date": due.isoformat(),
                "due_date": due.isoformat(), "extension": None, "verified": False, "warning": WARNING, "citation": r["citation"] + " (dev stack)"}

    def _handle(self, req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if req.headers.get("x-prac-service-key") == "dev-hub-key":
            req.headers["x-prac-service-key"] = "hub-key-for-tests"  # FakeHub's own key
        if p == "/api/compliance/due-dates":
            fy, codes = req.url.params.get("fy") or "", (req.url.params.get("rule_codes") or "").split(",")
            items = []
            if len(fy) == 7:
                for code in codes:
                    freq = RULES.get(code, {}).get("frequency")
                    for period in ([f"{fy}-Q{n}" for n in (1, 2, 3, 4)] if freq == "quarterly" else [fy] if freq == "annual" else []):
                        items.append(self._item(code, period, local_due(code, period)))
            return httpx.Response(200, json={"fy": fy, "items": items, "unknown_rule_codes": []})
        if p == "/api/compliance/resolve":
            code, ev = req.url.params.get("rule_code") or "", req.url.params.get("event_date")
            if code not in RULES or RULES[code].get("frequency") != "event":
                return httpx.Response(404, json={"detail": {"code": "unknown_rule", "message": "No published rule"}})
            if not ev:
                return httpx.Response(422, json={"detail": {"code": "event_required", "message": "event_date needed"}})
            period = req.url.params.get("period") or ""
            return httpx.Response(200, json=self._item(code, period, local_due(code, period, date.fromisoformat(ev))))
        return super()._handle(req)


def build(port: int) -> Starlette:
    auth = FakePracAuth(issuer=f"http://127.0.0.1:{port}", tenant="acme", tenant_id="uat-tenant")
    for email, name, roles in USERS:
        auth.add_user(email, "unused-" + os.urandom(8).hex(), roles=roles, display_name=name)
    hub = DevHub()
    for name, et, attrs in PARTIES:
        hub.add_party(name, et, **dict(attrs))

    async def login_page(request: Request) -> Response:
        rt = request.query_params.get("return_to", "")
        who = request.query_params.get("as")
        if who in auth.users:
            sep = "&" if "#" in rt else "#"
            return RedirectResponse(f"{rt}{sep}ticket={quote(auth.complete_mfa(who))}", status_code=302)
        rows = "".join(
            f'<p><a class="b" data-user="{html.escape(e)}" href="/login?return_to={quote(rt)}&as={quote(e)}">{html.escape(u["display_name"])}'
            f' <small>{html.escape(", ".join(u["roles"]) or "no grant")}</small></a></p>' for e, u in auth.users.items())
        return HTMLResponse(f"""<!doctype html><title>Dev sign-in</title><style>body{{font-family:system-ui;max-width:520px;margin:60px auto;padding:0 16px}}
.b{{display:block;padding:12px 16px;border:1px solid #ccc;border-radius:8px;text-decoration:none;color:#111}}
small{{color:#666;display:block}}</style><h2>PracSphere sign-in (DEV FAKE)</h2><p>Pick a UAT user.</p>{rows}""")

    async def logout_page(request: Request) -> Response:
        rt = request.query_params.get("return_to") or ""
        return RedirectResponse(f"/login?return_to={quote(rt)}", status_code=302)

    async def via(handler, request: Request, path: str) -> Response:  # noqa: ANN001
        body = await request.body()
        url = httpx.URL(str(request.url)).copy_with(path=path)
        headers = httpx.Headers(request.headers.raw)
        r = handler(httpx.Request(request.method, url, headers=headers, content=body))
        return Response(r.content, status_code=r.status_code, headers={k: v for k, v in r.headers.items() if k.lower() == "content-type"})

    async def hub_route(request: Request) -> Response:
        return await via(hub._handle, request, "/" + request.path_params["path"])

    async def auth_route(request: Request) -> Response:
        return await via(auth._handle, request, request.url.path)

    return Starlette(routes=[
        Route("/login", login_page), Route("/logout", logout_page),
        Route("/hub/{path:path}", hub_route, methods=["GET", "POST", "PATCH", "PUT", "DELETE"]),
        Route("/{path:path}", auth_route, methods=["GET", "POST", "PATCH", "DELETE"]),
    ])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("DEV_STACK_PORT", "8894")))
    a = ap.parse_args()
    print(f"PracSEBI dev stack (fake PracAuth + PracHub) on http://127.0.0.1:{a.port} (DEV ONLY)")
    uvicorn.run(build(a.port), host="127.0.0.1", port=a.port, log_level="warning")

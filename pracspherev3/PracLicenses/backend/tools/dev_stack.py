"""LOCAL DEVELOPMENT ONLY: everything PracLicenses talks to, faked on one port, so the app runs on its own.

    python tools/dev_stack.py               # 127.0.0.1:8774
    python tools/dev_stack.py --port 8995   # or DEV_STACK_PORT=8995

On that one port:
* /login, /logout, /.well-known/jwks.json, /api/...  fake PracAuth (hosted sign-in with demo users, tenant id dev-tenant)
* /hub/api/...                                       fake PracHub: party search/get/create and events ingest (in memory,
                                                     with a few demo companies, people and a listed company)
* /src/<source>/api/risk-signals                     fake risk-signal sources (finance, roc, gst, tax, vault, support,
                                                     workos) answering made-up numbers derived from the party id

Start the API with APP_ENV_FILE=.env.dev (see .env.dev.example), then `python tools/dev_seed.py` once.
State is in memory; restarting this resets the demo parties, so reset the dev database too. Never expose this port.
"""
from __future__ import annotations

import argparse
import hashlib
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

DEMO_USERS = [
    ("sai@demo.test", "Sai Kumar (partner, admin)", ["platform:admin", "app:praclicenses:admin"]),
    ("hema@demo.test", "Hema Jasti (audit manager)", ["app:praclicenses:manager"]),
    ("lucky@demo.test", "Lucky Reddy (article)", ["app:praclicenses:member"]),
    ("manoj@demo.test", "Manoj (viewer)", ["app:praclicenses:viewer"]),
    ("none@demo.test", "No Access", []),
]
DEMO_PARTIES = [
    ("Willfine Innovations Private Limited", "company", {"cin": "U72900TG2020PTC123456", "pan": "AAACW1234A", "sub_type": "private_limited",
                                                        "date_of_birth_or_incorporation": "2020-06-15"}),
    ("Deccan Agro Foods Limited", "company", {"cin": "L15400TG1998PLC029876", "pan": "AABCD4321K", "sub_type": "public_listed",
                                             "date_of_birth_or_incorporation": "1998-02-11"}),
    ("Godavari Logistics LLP", "llp", {"llpin": "AAB-1234", "pan": "AAKFG5678L"}),
    ("Ravi Kumar Varma", "individual", {"pan": "ABCPV1234F"}),
    ("Sri Lakshmi Textiles", "partnership_firm", {"pan": "AAQFS9876M"}),
    ("Kakatiya Health Trust", "trust", {"pan": "AAATK3456P"}),
    # UAT data for firm registration (Form No. 1): a firm with two partners linked as "partner_in"
    ("ABC Associates", "partnership_firm", {"legal_name": "ABC ASSOCIATES", "pan": "AAAFA1234B", "sub_type": "unregistered",
                                            "registered_office": "Shop 4, Lal Bungalow Road, Ameerpet, Hyderabad"}),
]
DEMO_PARTNERS = {"ABC Associates": [("Ramesh Gupta", {"pan": "AKZPG1111R", "residential": "H.No. 8-3-9, Kukatpally, Hyderabad"}),
                                    ("Padma Reddy", {"pan": "BQRPR2222P", "residential": "Flat 12, Begumpet, Hyderabad"})]}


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
        pid = hub.add_party(name, et, **dict(attrs))
        for partner, pattrs in DEMO_PARTNERS.get(name, []):
            hub.relate(hub.add_party(partner, "individual", **dict(pattrs)), "partner_in", pid)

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

    async def signals(request: Request) -> Response:
        src = request.path_params["source"]
        if request.headers.get("x-prac-service-key") != f"dev-{src}-key":
            return JSONResponse({"detail": "bad key"}, status_code=401)
        items = []
        for pid in [p for p in request.query_params.get("party_ids", "").split(",") if p]:
            h = int(hashlib.sha256(f"{src}:{pid}".encode()).hexdigest()[:8], 16)
            n = h % 4
            row = {"party_id": pid}
            if src == "finance":
                row |= {"overdue_invoice_count": n, "overdue_outstanding": n * 30000, "fy_revenue": 50000 + (h % 7) * 40000}
            elif src in ("roc", "gst", "tax"):
                row |= {"overdue_filings": n % 3, "expired_registrations": 1 if h % 9 == 0 else 0}
            elif src == "vault":
                row |= {"pending_doc_requests": n, "pending_required_checklist": h % 3, "overdue_doc_requests": n % 2, "credential_issues": h % 2}
            elif src == "support":
                row |= {"sla_breaches_30d": h % 3}
            elif src == "workos":
                row |= {"open_tasks": h % 15}
            items.append(row)
        return JSONResponse({"items": items})

    async def auth_route(request: Request) -> Response:
        return await via(auth._handle, request, request.url.path)

    return Starlette(routes=[
        Route("/login", login_page), Route("/logout", logout_page),
        Route("/hub/{path:path}", hub_route, methods=["GET", "POST", "PATCH", "DELETE"]),
        Route("/src/{source}/api/risk-signals", signals),
        Route("/{path:path}", auth_route, methods=["GET", "POST", "PATCH", "DELETE"]),
    ])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("DEV_STACK_PORT", "8774")))
    a = ap.parse_args()
    print(f"PracLicenses dev stack (fake PracAuth + PracHub + risk sources) on http://127.0.0.1:{a.port} (DEV ONLY)")
    uvicorn.run(build(a.port), host="127.0.0.1", port=a.port, log_level="warning")

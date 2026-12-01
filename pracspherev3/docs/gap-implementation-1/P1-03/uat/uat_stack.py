"""gap1 P1-03 Pass A UAT stack. LOCAL ONLY, throwaway data, 127.0.0.1 ports 48101-48125.

    python docs/gap-implementation-1/P1-03/uat/uat_stack.py <worktree> <python exe> <scratch dir>

Starts (all from the worktree, on new SQLite files under <scratch>):
  48101 fake PracAuth: JWKS, ticket exchange, admin API and the STAFF hosted sign-in page (tenant dev-tenant)
  48102 the CLIENT hosted sign-in page (tenant dev-clients)
  48103 fake PracHub: parties, events ingest, engagement links
  48110-48115 real APIs: PracVault, PracTDS, PracFEMA, PracIPR, PracLicenses, PracClientPortal
  48120-48125 their web builds (dist in <scratch>/dist-<App>) with /api proxied to the API
Keys below are public UAT values for this stack only. Ctrl+C stops everything.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

WT, PY, SCR = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(WT / "PracClientPortal" / "backend"))
from tests.fakes import TwoTenantAuth  # noqa: E402

AUTH, CLIENT_SIGNIN, HUB = 48101, 48102, 48103
FIRM, CLIENTS = "dev-tenant", "dev-clients"
APPS = {  # app: (api port, web port, app key)
    "PracVault": (48110, 48120, "pracvault"), "PracTDS": (48111, 48121, "practds"), "PracFEMA": (48112, 48122, "pracfema"),
    "PracIPR": (48113, 48123, "pracipr"), "PracLicenses": (48114, 48124, "praclicenses"),
    "PracClientPortal": (48115, 48125, "pracclientportal"),
}
SRC_OF = {"PracVault": "vault", "PracTDS": "tds", "PracFEMA": "fema", "PracIPR": "ipr", "PracLicenses": "licenses"}
sha = lambda k: hashlib.sha256(k.encode()).hexdigest()  # noqa: E731
HUB_KEY = "hub-key-for-tests"

auth = TwoTenantAuth(issuer=f"http://127.0.0.1:{AUTH}", firm=FIRM, clients=CLIENTS)
auth.admin_key = "uat-admin-key"
ALL = [f"app:{k}:admin" for _, _, k in APPS.values()] + ["app:prachub:admin"]
auth.add_user("uat-admin@uat.test", "uat-password-1", roles=["platform:admin", *ALL], display_name="UAT Admin")
auth.add_user("uat-manager@uat.test", "uat-password-1", roles=[f"app:{k}:manager" for _, _, k in APPS.values()], display_name="UAT Manager")
auth.add_user("uat-member@uat.test", "uat-password-1", roles=[f"app:{k}:member" for _, _, k in APPS.values()], display_name="UAT Member")
auth.add_user("uat-viewer@uat.test", "uat-password-1", roles=[f"app:{k}:viewer" for _, _, k in APPS.values()], display_name="UAT Viewer")
auth.add_user("uat-nogrant@uat.test", "uat-password-1", roles=[], display_name="UAT No Grant")


# ---------------- fake PracHub ----------------
from importlib import util as _u  # noqa: E402

_spec = _u.spec_from_file_location("tds_fake_hub", WT / "PracTDS" / "backend" / "tests" / "fake_hub.py")
_mod = _u.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
hub = _mod.FakeHub()
PARTY_A = hub.add_party("UAT-GAP1-P1-03 Client Private Limited", "company", roles=[{"role": "client"}])
PARTY_B = hub.add_party("UAT-GAP1-P1-03 Other Client LLP", "llp", roles=[{"role": "client"}])
links: list[dict] = []


def hub_handle(req: httpx.Request) -> httpx.Response:
    if req.url.path == "/api/engagement-links" and req.method == "POST":
        links.append(json.loads(req.content))
        return httpx.Response(201, json={"id": str(len(links))})
    if req.url.path == "/api/_uat/state":
        return httpx.Response(200, json={"party_a": PARTY_A, "party_b": PARTY_B, "links": links,
                                         "events": [{"action": e.get("action"), "app_key": e.get("app_key")} for e in hub.events]})
    if req.url.path.startswith("/api/parties/") and req.url.path.endswith("/engagements"):
        return httpx.Response(200, json={"items": []})
    return hub._handle(req)


def forward(handler):  # noqa: ANN001, ANN202
    async def endpoint(request: Request) -> Response:
        body = await request.body()
        req = httpx.Request(request.method, str(request.url), headers=request.headers.raw, content=body)
        r = handler(req)
        return Response(r.content, status_code=r.status_code,
                        headers={k: v for k, v in r.headers.items() if k.lower() in ("content-type", "content-disposition")})
    return endpoint


def login_page(tenant: str):  # noqa: ANN201
    async def endpoint(request: Request) -> Response:
        rt = request.query_params.get("return_to", "")
        who = request.query_params.get("as")
        if who in auth.users and auth.tenant_of.get(auth.users[who]["id"]) == tenant:
            auth.users[who]["status"] = "ACTIVE"
            sep = "&" if "#" in rt else "#"
            return RedirectResponse(f"{rt}{sep}ticket={quote(auth.complete_mfa(who))}", status_code=302)
        rows = "".join(f'<p><a class="b" href="/login?return_to={quote(rt)}&as={quote(e)}">{html.escape(u["display_name"] or e)}</a></p>'
                       for e, u in auth.users.items() if auth.tenant_of.get(u["id"]) == tenant)
        return HTMLResponse(f"<!doctype html><title>UAT sign-in</title><h2>UAT sign-in ({tenant})</h2>{rows or '<p>Nobody yet.</p>'}")
    return endpoint


async def logout_page(request: Request) -> Response:
    return RedirectResponse(request.query_params.get("return_to") or "/login", status_code=302)


M = ["GET", "POST", "PUT", "PATCH", "DELETE"]
staff_app = Starlette(routes=[Route("/login", login_page(FIRM)), Route("/logout", logout_page), Route("/{p:path}", forward(auth._handle), methods=M)])
client_app = Starlette(routes=[Route("/login", login_page(CLIENTS)), Route("/logout", logout_page), Route("/{p:path}", forward(auth._handle), methods=M)])
hub_app = Starlette(routes=[Route("/{p:path}", forward(hub_handle), methods=M)])


# ---------------- web: dist + /api proxy ----------------
def web_app(dist: Path, api_port: int) -> Starlette:
    client = httpx.AsyncClient(base_url=f"http://127.0.0.1:{api_port}", timeout=60)

    async def endpoint(request: Request) -> Response:
        path = request.url.path
        if path.startswith("/api"):
            body = await request.body()
            hdrs = [(k, v) for k, v in request.headers.raw if k.lower() not in (b"host",)]
            r = await client.request(request.method, path + (f"?{request.url.query}" if request.url.query else ""), headers=hdrs, content=body)
            return Response(r.content, status_code=r.status_code, headers={k: v for k, v in r.headers.items()
                                                                           if k.lower() not in ("content-length", "transfer-encoding", "content-encoding", "connection")})
        f = dist / path.lstrip("/")
        if path != "/" and f.is_file():
            return FileResponse(f)
        return FileResponse(dist / "index.html")
    return Starlette(routes=[Route("/{p:path}", endpoint, methods=M)])


# ---------------- APIs ----------------
def env_for(app: str) -> dict[str, str]:
    api, web, key = APPS[app]
    data = SCR / "uat-data" / app
    data.mkdir(parents=True, exist_ok=True)
    e = {k: v for k, v in os.environ.items() if not k.startswith(("PRAC", "HUB_", "SERVICE_KEYS", "DATABASE_URL", "PORTAL_"))}
    common = {"PRACAUTH_URL": f"http://127.0.0.1:{AUTH}", "PRACAUTH_ISSUER": f"http://127.0.0.1:{AUTH}", "PRACAUTH_TENANT": "acme",
              "PRACAUTH_TENANT_ID": FIRM, "PRACAUTH_ADMIN_KEY": "uat-admin-key", "SIGN_IN_ORIGIN": f"http://127.0.0.1:{AUTH}",
              "HUB_URL": f"http://127.0.0.1:{HUB}", "HUB_SERVICE_KEY": HUB_KEY, "WEB_URL": f"http://127.0.0.1:{web}",
              "API_URL": f"http://127.0.0.1:{api}", "APP_ENV_FILE": str(data / "none.env"), "PORTAL_ENABLED": "true"}
    db = f"sqlite:///{(data / 'uat.db').as_posix()}"
    if app == "PracVault":
        keys = f"pracclientportal:{sha('uat-portal-vault')}:portal;practds:{sha('uat-tds-requests')}:requests"
        return {**e, **common, "AUTH_MODE": "pracauth", "DATABASE_URL": db, "STORAGE_DIR": str(data / "storage"),
                "SECRET_KEY": "uat-secret-uat-secret-uat-secret-uat-123", "PORTAL_TENANT_ID": FIRM, "SERVICE_KEYS": keys,
                "PRACAUTH_RETURN_TO": f"http://127.0.0.1:{web}/login", "CORS_ORIGINS": f"http://127.0.0.1:{web}"}
    if app == "PracClientPortal":
        src = ";".join(f"{SRC_OF[a]}|http://127.0.0.1:{APPS[a][0]}|uat-portal-{SRC_OF[a]}" for a in SRC_OF)
        return {**e, **common, "DATABASE_URL": db, "CLIENT_TENANT": "pracsphere-clients", "CLIENT_TENANT_ID": CLIENTS,
                "CLIENT_SIGN_IN_ORIGIN": f"http://127.0.0.1:{CLIENT_SIGNIN}", "FEED_SOURCES": src, "SCAN_MODE": "off",
                "WORKER_IN_API": "false", "EMAIL_MODE": "file", "EMAIL_FILE_DIR": str(data / "mail"), "FIRM_SLUG": "uat",
                "SERVICE_KEYS": f"prachub:{sha('uat-hub-events')}:events"}
    return {**e, **common, "DATABASE_URL": db, "SERVICE_KEYS": f"pracclientportal:{sha('uat-portal-' + SRC_OF[app])}:portal",
            "WORKER_IN_API": "false"}


procs: list[subprocess.Popen] = []


def start_api(app: str) -> None:
    api = APPS[app][0]
    cwd = WT / app / "backend"
    env = env_for(app)
    log = open(SCR / f"uat-{app}.log", "w", encoding="utf-8")
    if app != "PracVault":  # Alembic owns these schemas; PracVault's SQLite path builds its own at start-up
        subprocess.run([PY, "-m", "alembic", "upgrade", "head"], cwd=cwd, env=env, check=True, stdout=log, stderr=log)
    procs.append(subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(api)], cwd=cwd, env=env,
                                  stdout=log, stderr=log))


def main() -> None:
    for a in APPS:
        start_api(a)
    servers = [(staff_app, AUTH), (client_app, CLIENT_SIGNIN), (hub_app, HUB)]
    servers += [(web_app(SCR / f"dist-{a}", api), web) for a, (api, web, _) in APPS.items()]
    for app, port in servers:
        threading.Thread(target=uvicorn.run, args=(app,), kwargs={"host": "127.0.0.1", "port": port, "log_level": "warning"},
                         daemon=True).start()
    print(f"UAT stack up. party A {PARTY_A}  party B {PARTY_B}", flush=True)
    try:
        while True:
            time.sleep(2)
            for p in procs:
                if p.poll() is not None:
                    print("an API exited:", p.args, flush=True)
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()

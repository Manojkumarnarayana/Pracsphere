"""gap1 P2-12 Pass A: the client-portal steps of journeys J2 and J3 (document request, upload, confirmation). LOCAL ONLY.

Starts, from this worktree, on 127.0.0.1 only (and stops at the end): PracVault API 49860 (local sign-in, fresh SQLite and
storage in .scratch, PORTAL_ENABLED with a per-run portal key) and its built web on 49861 (served with an /api proxy by
this script). The fresher raises the requests on the PracVault Requests screen. The client's side is the PracVault portal
API that PracClientPortal calls for an upload and a confirmation (the same calls P1-03's browser run made through the
portal); no e-mail is sent. Writes results-PORTAL.json (rows T4, T5, T16, G16, read by j2_gst.py and j3_itr.py).

    cd D:\\pracspherev3-gap1\\p2-12\\PracVault\\frontend; npm run build
    cd D:\\pracspherev3-gap1\\p2-12\\docs\\gap-implementation-1\\P2-12\\uat; ..\\..\\..\\..\\.scratch\\uatvenv\\Scripts\\python portal_check.py
"""
from __future__ import annotations

import hashlib
import re
import secrets
import shutil
import sys
import threading
import uuid
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import sync_playwright
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import Route

from p212_common import ROOT, SCRATCH, Journey, body_text, require_free, start, stop_all, venv_py, wait_http

VAULT = ROOT / "PracVault"
PW = "Uat!" + secrets.token_urlsafe(12)
PORTAL_KEY = "psk_uat_" + secrets.token_urlsafe(18)
API_P, WEB_P = 49860, 49861
API, WEB = f"http://127.0.0.1:{API_P}", f"http://127.0.0.1:{WEB_P}"
WORK = SCRATCH / "portal"
PORTAL = Journey("PORTAL", expected_denials=[r"^401 /api/auth/"])
PARTY_ITR, PARTY_GST = str(uuid.uuid4()), str(uuid.uuid4())  # stand-ins for the PracHub party ids
CLIENT_USER = str(uuid.uuid4())  # the client's PracAuth user id the portal forwards


def web_app(dist: Path) -> Starlette:
    client = httpx.AsyncClient(base_url=API, timeout=60)

    async def endpoint(request: Request) -> Response:
        path = request.url.path
        if path.startswith("/api"):
            hdrs = [(k, v) for k, v in request.headers.raw if k.lower() != b"host"]
            r = await client.request(request.method, path + (f"?{request.url.query}" if request.url.query else ""), headers=hdrs,
                                     content=await request.body())
            return Response(r.content, status_code=r.status_code, headers={k: v for k, v in r.headers.items() if k.lower() not in
                                                                           ("content-length", "transfer-encoding", "content-encoding", "connection")})
        f = dist / path.lstrip("/")
        return FileResponse(f) if path != "/" and f.is_file() else FileResponse(dist / "index.html")
    return Starlette(routes=[Route("/{p:path}", endpoint, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])])


def start_stack() -> None:
    require_free(API_P, WEB_P)
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    env = {"DATABASE_URL": f"sqlite:///{(WORK / 'pracvault_p212.db').as_posix()}", "STORAGE_DIR": str(WORK / "storage"),
           "AUTH_MODE": "local", "ADMIN_USERNAME": "uatadmin", "ADMIN_PASSWORD": PW, "SECRET_KEY": secrets.token_hex(32),
           "PORTAL_ENABLED": "true", "PORTAL_TENANT_ID": "uat-tenant", "HUB_URL": "", "HUB_SERVICE_KEY": "",
           "SERVICE_KEYS": f"pracclientportal:{hashlib.sha256(PORTAL_KEY.encode()).hexdigest()}:portal", "CORS_ORIGINS": WEB,
           "APP_ENV_FILE": str(WORK / "none.env")}
    start([venv_py("PracVault"), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(API_P)], VAULT / "backend",
          env, WORK / "api.log")
    srv = uvicorn.Server(uvicorn.Config(web_app(VAULT / "frontend" / "dist"), host="127.0.0.1", port=WEB_P, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    wait_http(API + "/api/health")
    wait_http(WEB + "/")


def tok() -> dict:
    r = httpx.post(f"{API}/api/auth/login", json={"username": "uatadmin", "password": PW}, timeout=10)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def portal(method: str, path: str, **kw) -> httpx.Response:
    """What PracClientPortal sends for a signed-in client (contract 6)."""
    h = {"X-Prac-Service-Key": PORTAL_KEY, "X-Prac-Tenant": "uat-tenant", "X-Prac-On-Behalf-Of": CLIENT_USER,
         "Idempotency-Key": str(uuid.uuid4())}
    return httpx.request(method, f"{API}/api/portal/parties{path}", headers=h, timeout=30, **kw)


def main() -> int:  # noqa: C901, PLR0915
    st: dict = {}
    try:
        start_stack()
        h = tok()
        for name, party in (("UAT-GAP1-P2-12 Individual", PARTY_ITR), ("UAT-GAP1-P2-12 GST Client", PARTY_GST)):
            r = httpx.post(f"{API}/api/clients", headers=h, json={"name": name, "party_id": party})
            r.raise_for_status()
            st[party] = r.json()["id"]
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = PORTAL.page(browser, "vault-staff")
            page.goto(WEB + "/login")
            page.fill('input[autocomplete="username"]', "uatadmin")
            page.fill('input[type="password"]', PW)
            page.click('button:has-text("Sign in")')
            page.wait_for_timeout(2500)

            def raise_request(client_name: str, title: str, lines: str, key: str):  # noqa: ANN202
                page.goto(WEB + "/requests")
                page.wait_for_timeout(1500)
                page.get_by_role("button", name="New request").click()
                form = page.locator("form:has(textarea)")
                form.locator("select").first.select_option(label=client_name)
                form.get_by_label("Title", exact=True).fill(title)
                form.locator("textarea").fill(lines)
                st[f"{key}_form"] = form.inner_text()
                shot = PORTAL.shot(page, f"{key}-new-request-form")
                form.get_by_role("button", name=re.compile("Create|Save|Send", re.I)).first.click()
                page.wait_for_timeout(2000)
                st[f"{key}_list"] = body_text(page)
                return shot

            def itr_request():
                shot = raise_request("UAT-GAP1-P2-12 Individual", "UAT-GAP1-P2-12 ITR AY 2026-27 documents",
                                     "Form 16 from the employer\nCapital gains statement FY 2025-26\nAIS download (PDF)\n"
                                     "Confirm the computation of income | | confirm", "itr")
                form = st["itr_form"]
                linkable = re.search(r"engagement", form, re.I)
                tied = re.search(r"PracTax|return|ITR record", form, re.I)
                PORTAL.req("T4", "partly",
                           "The fresher must leave PracTax and raise the request on PracVault > Requests by hand (PracTax has no "
                           "'request documents' action); the form takes a pasted PracHub engagement id "
                           f"({'offered' if linkable else 'not offered'}) and free-text items, and "
                           f"{'can' if tied else 'cannot'} name the return it is for", shot, defect="D-J3-2")
                return "request raised in PracVault"
            PORTAL.step("PracVault: raise the ITR document request (3 files + 1 confirmation)", itr_request)

            def client_side():
                reqs = httpx.get(f"{API}/api/requests", headers=h, params={"client_id": st[PARTY_ITR]}).json()
                items = reqs[0]["items"]
                up = next(i for i in items if i["kind"] != "confirmation")
                conf = next(i for i in items if i["kind"] == "confirmation")
                r1 = portal("POST", f"/{PARTY_ITR}/requests/{up['id']}/upload",
                            files={"files": ("form16.pdf", b"%PDF-1.4 UAT Form 16 (synthetic)", "application/pdf")})
                r2 = portal("POST", f"/{PARTY_ITR}/requests/{conf['id']}/confirm", json={"note": "UAT: computation seen and approved"})
                page.goto(WEB + "/requests")
                page.wait_for_timeout(2000)
                txt = body_text(page)
                shot = PORTAL.shot(page, "itr-request-after-client")
                ok = r1.status_code == 201 and r2.status_code == 201 and "Confirmed" in txt
                PORTAL.req("T5", "met" if ok else "partly",
                           f"Client upload {r1.status_code} and confirmation {r2.status_code} (the calls the portal makes; the "
                           "portal screens themselves were run in P1-03 UAT steps 12-14); staff see the file received and "
                           "'Confirmed' with the time and client user on PracVault > Requests", shot)
                attach = re.search(r"attach|draft|computation file", st["itr_form"], re.I)
                PORTAL.req("T16", "partly",
                           "A 'confirm' item lets the client approve a line of text ('Confirm the computation of income'); the "
                           f"computation itself {'can' if attach else 'cannot'} be attached to the item, PracTax shows nothing of "
                           "the confirmation, and nothing stops filing without it", shot, defect="D-J3-3")
                return f"upload {r1.status_code}, confirm {r2.status_code}"
            PORTAL.step("Client uploads Form 16 and confirms the computation (portal calls); staff view", client_side)

            def gst_confirm():
                shot = raise_request("UAT-GAP1-P2-12 GST Client", "UAT-GAP1-P2-12 GST May 2025 mismatch list",
                                     "Confirm the GSTR-2B mismatch list for May 2025 | | confirm", "gst")
                PORTAL.req("G16", "partly",
                           "PracGST has no 'send to client' for a reconciliation; the fresher can only raise a generic "
                           "confirmation item on PracVault > Requests and must send the mismatch list some other way: the "
                           "client confirms a title, not the reconciliation", shot, defect="D-J2-4")
                return "gst confirmation request raised"
            PORTAL.step("PracVault: ask the GST client to confirm the mismatch list", gst_confirm)
            browser.close()
    finally:
        stop_all()
    PORTAL.write()
    return 0


if __name__ == "__main__":
    sys.exit(main())

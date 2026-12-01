"""gap1 P2-01 UAT, Pass A (local throwaway stack): PracGST compliance depth, run the way a fresher would.

Starts its OWN processes from this worktree on 127.0.0.1 and stops them at the end:
  PracGST API :49120 (fresh SQLite in a temp folder, AUTH_MODE=local, random per-run password held in memory),
  vite preview :49121 (the built frontend, /api proxied to :49120), and a fake PracDraftDesk :49122 inside this script
  (records requests and answers like POST /api/service/drafts). No PracHub (register push "not configured"), no PracVault,
  no Docker. Every browser request to a host other than 127.0.0.1 is aborted. Nothing is sent to the GST portal.
All data is fictional and named UAT-GAP1-P2-01-*; GSTINs are synthetic. Writes results.json and screenshots/ next to this
file; exit 0 only when every step passes.

    cd D:\\pracspherev3-gap1\\p2-01\\docs\\gap-implementation-1\\P2-01\\uat; ..\\..\\..\\..\\PracGST\\backend\\.venv\\Scripts\\python uat_p201.py
(build the frontend first: cd D:\\pracspherev3-gap1\\p2-01\\PracGST\\frontend; npm run build)
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Page, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GST = ROOT / "PracGST"
PY = str(GST / "backend" / ".venv" / "Scripts" / "python.exe")
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
P = {"api": 49120, "web": 49121, "dd": 49122}
API, WEB = f"http://127.0.0.1:{P['api']}", f"http://127.0.0.1:{P['web']}"
PW = "Uat!" + secrets.token_urlsafe(12)  # per run, in memory only
DD_KEY = "uat-dd-" + secrets.token_hex(8)
TAG = "UAT-GAP1-P2-01"
TODAY = date.today()
PROCS: list[subprocess.Popen] = []
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
state: dict = {}
dd_requests: list[dict] = []


# ---------------------------------------------------------------- fake PracDraftDesk
class DD(BaseHTTPRequestHandler):
    def log_message(self, *a):  # noqa: ANN002
        pass

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        dd_requests.append({"path": self.path, "key": self.headers.get("X-Prac-Service-Key"),
                            "tenant": self.headers.get("X-Prac-Tenant"), "idem": self.headers.get("Idempotency-Key"),
                            "body": body})
        ok = self.path == "/api/service/drafts" and self.headers.get("X-Prac-Service-Key") == DD_KEY
        out = ({"id": f"dd-{len(dd_requests)}", "draft_no": f"DD/2026-27/{len(dd_requests):04d}", "status": "draft",
                "url": f"/drafts/dd-{len(dd_requests)}", "created": True, "missing": []} if ok
               else {"detail": {"code": "unauthorised", "message": "bad key"}})
        data = json.dumps(out).encode()
        self.send_response(201 if ok else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# ---------------------------------------------------------------- harness
def step(name: str, action: str, expected: str):
    def wrap(fn):
        shot = SHOTS / f"{len(results) + 1:02d}-{name}.png"
        entry = {"step": len(results) + 1, "name": name, "action": action, "expected": expected}
        try:
            actual = fn(shot)
            entry.update(actual=actual or "as expected", result="pass")
        except Exception as exc:  # noqa: BLE001
            entry.update(actual=f"{type(exc).__name__}: {str(exc)[:400]}", result="fail")
            traceback.print_exc()
            pg = state.get("last_page")
            if pg is not None:
                try:
                    pg.screenshot(path=str(shot), full_page=True)
                except Exception:  # noqa: BLE001
                    pass
        entry["screenshot"] = f"uat/screenshots/{shot.name}" if shot.exists() else None
        results.append(entry)
        print(f"[{entry['result']}] {entry['step']:02d} {name}: {entry['actual']}", flush=True)
        return fn
    return wrap


def free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def wait_http(url: str, timeout: float = 120) -> None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"not up: {url}")


def start(cmd: list[str], cwd: Path, env: dict, log: Path) -> None:
    f = open(log, "w", encoding="utf-8")  # noqa: SIM115
    PROCS.append(subprocess.Popen(cmd, cwd=cwd, env={**os.environ, **env}, stdout=f, stderr=subprocess.STDOUT,
                                  creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)))


def stop_all() -> None:
    for p in PROCS:
        if p.poll() is None:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)


def gstin_for(pan: str, st: str = "27") -> str:
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    body = f"{st}{pan}1Z"
    total = 0
    for i, ch in enumerate(body):
        prod = chars.index(ch) * (1 if i % 2 == 0 else 2)
        total += prod // 36 + prod % 36
    return body + chars[(36 - total % 36) % 36]


def start_stack(tmp: Path) -> None:
    for k, p in P.items():
        if not free(p):
            raise SystemExit(f"port {p} ({k}) is busy; refusing to touch someone else's process")
    srv = ThreadingHTTPServer(("127.0.0.1", P["dd"]), DD)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    state["dd_server"] = srv
    env = {"DATABASE_URL": f"sqlite:///{(tmp / 'pracgst_uat.db').as_posix()}", "AUTH_MODE": "local",
           "SECRET_KEY": secrets.token_hex(32), "ADMIN_USERNAME": "uatadmin", "ADMIN_PASSWORD": PW, "HUB_URL": "",
           "HUB_SERVICE_KEY": "", "VAULT_URL": "", "COMPLIANCE_ENGINE": "off", "DRAFTDESK_URL": f"http://127.0.0.1:{P['dd']}",
           "DRAFTDESK_SERVICE_KEY": DD_KEY, "DRAFTDESK_WEB_URL": f"http://127.0.0.1:{P['dd']}", "PRACAUTH_TENANT_ID": "uat-tenant",
           "MAKER_CHECKER": "on", "CORS_ORIGINS": WEB}
    state["env"] = env
    start([PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(P["api"])], GST / "backend", env,
          tmp / "api.log")
    npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    start([npx, "vite", "preview", "--host", "127.0.0.1", "--port", str(P["web"]), "--strictPort"], GST / "frontend",
          {"VITE_API_TARGET": API}, tmp / "web.log")
    wait_http(API + "/api/health")
    wait_http(WEB + "/")
    seed = ("import sys; from app.db import SessionLocal; from app.models import User; from app.security import hash_password\n"
            "pw = sys.argv[1]\n"
            "with SessionLocal() as s:\n"
            "    for n, l in (('uatchecker', 'member'), ('uatviewer', 'viewer')):\n"
            "        s.add(User(username=n, password_hash=hash_password(pw), access_level=l))\n"
            "    s.commit()\n")
    subprocess.run([PY, "-c", seed, PW], cwd=GST / "backend", env={**os.environ, **env}, check=True)


def h(user: str = "uatadmin") -> dict:
    r = httpx.post(f"{API}/api/auth/login", json={"username": user, "password": PW}, timeout=10)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def api(method: str, path: str, user: str = "uatadmin", **kw) -> httpx.Response:
    r = httpx.request(method, API + path, headers=h(user), timeout=30, **kw)
    return r


def ok(r: httpx.Response) -> dict:
    if r.status_code >= 400:
        raise RuntimeError(f"{r.request.method} {r.request.url.path} -> {r.status_code} {r.text[:300]}")
    return r.json() if r.content else {}


def seed_fixtures() -> None:
    pan = "AAACU" + f"{secrets.randbelow(9000) + 1000}" + "Q"
    tp = ok(api("POST", "/api/taxpayers", json={"legal_name": f"{TAG} CLIENT PRIVATE LIMITED", "trade_name": f"{TAG} Client",
                                               "gstin": gstin_for(pan), "pan": pan, "state_code": "27",
                                               "aggregate_turnover": 90000000}))
    state["tp"] = tp
    users = ok(api("GET", "/api/access/users"))
    ids = {u["username"]: u["id"] for u in users}
    ok(api("PUT", f"/api/access/taxpayers/{tp['id']}/assignees", json={"user_ids": [ids["uatchecker"], ids["uatviewer"]]}))
    # tracker returns of the current FY (some due before the cancellation order date stay unfiled)
    fy_start = TODAY.year if TODAY.month >= 4 else TODAY.year - 1
    ok(api("POST", "/api/returns/generate", json={"taxpayer_id": tp["id"], "fy": f"{fy_start}-{str(fy_start + 1)[2:]}"}))
    # REG-17 show cause notice and a DRC-07 order through the API (the REG-19 is recorded in the browser)
    state["reg17"] = ok(api("POST", "/api/gst-notices", json={
        "taxpayer_id": tp["id"], "form": "REG-17", "reference_no": f"{TAG}-REG17", "subject": "Returns not filed for six months",
        "issue_date": (TODAY - timedelta(days=40)).isoformat(), "received_date": (TODAY - timedelta(days=38)).isoformat()}))
    state["drc07"] = ok(api("POST", "/api/gst-notices", json={
        "taxpayer_id": tp["id"], "form": "DRC-07", "reference_no": f"{TAG}-DRC07", "subject": "Demand of tax FY 2024-25",
        "order_date": (TODAY - timedelta(days=15)).isoformat(), "order_communicated_date": (TODAY - timedelta(days=12)).isoformat(),
        "demand_amount": "200000", "status": "order"}))
    # FY 2025-26: a sale and a purchase every month, 2B for every month (May has a mismatch and an extra supplier row)
    supplier = gstin_for("AAAPS" + "3333" + "E")
    buyer = gstin_for("AAACB" + "1111" + "C")
    months = [f"{m:02d}2025" for m in range(4, 13)] + [f"{m:02d}2026" for m in range(1, 4)]
    for i, p in enumerate(months):
        d = f"{p[2:]}-{p[:2]}-10"
        ok(api("POST", "/api/invoices", json={"taxpayer_id": tp["id"], "direction": "outward", "supply_type": "b2b",
                                              "invoice_no": f"S-{i + 1:02d}", "invoice_date": d, "party_name": "UAT Buyer",
                                              "party_gstin": buyer, "lines": [{"hsn": "8483", "taxable_value": 100000, "rate": 18}]}))
        ok(api("POST", "/api/invoices", json={"taxpayer_id": tp["id"], "direction": "inward", "supply_type": "b2b",
                                              "invoice_no": f"P-{i + 1:02d}", "invoice_date": d, "party_name": "UAT Supplier",
                                              "party_gstin": supplier, "lines": [{"hsn": "848310", "taxable_value": 50000, "rate": 18}]}))
        rows = [f"{supplier},UAT Supplier,invoice,P-{i + 1:02d},{d},59000,50000,0,4500,4500,0,Y"]
        if p == "052025":
            rows = [f"{supplier},UAT Supplier,invoice,P-{i + 1:02d},{d},53100,45000,0,4050,4050,0,Y",
                    f"{supplier},UAT Supplier,invoice,X-77,{d},11800,10000,0,900,900,0,Y"]
        if p != "052025":  # May's 2B is imported in the browser (step 9)
            csv_text = "supplier_gstin,supplier_name,doc_type,invoice_no,invoice_date,invoice_value,taxable_value,igst,cgst,sgst,cess,itc_available\n" + "\n".join(rows) + "\n"
            ok(api("POST", "/api/recon/import", data={"taxpayer_id": tp["id"], "period": p},
                   files={"file": ("2b.csv", csv_text, "text/csv")}))
        else:
            state["may_2b"] = "supplier_gstin,supplier_name,doc_type,invoice_no,invoice_date,invoice_value,taxable_value,igst,cgst,sgst,cess,itc_available\n" + "\n".join(rows) + "\n"
        if p == "032026":
            continue  # March not entered as filed
        b = ok(api("GET", "/api/filed-summaries/books", params={"taxpayer_id": tp["id"], "period": p}))
        g3 = b["gstr3b"]
        if p == "082025":
            g3 = {**g3, "tax": {**g3["tax"], "cgst": 5000, "sgst": 5000}}  # August 3B under-reported
        ok(api("PUT", "/api/filed-summaries", json={"taxpayer_id": tp["id"], "return_type": "GSTR-1", "period": p, "figures": b["gstr1"]}))
        ok(api("PUT", "/api/filed-summaries", json={"taxpayer_id": tp["id"], "return_type": "GSTR-3B", "period": p, "figures": g3}))


# ---------------------------------------------------------------- browser
def new_page(browser, label: str) -> Page:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost")
              else route.abort())
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: console_errors.append(f"{label} pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and console_errors.append(f"{label} console: {m.text}"))
    page.on("response", lambda r: r.status >= 400 and "/api/" in r.url and bad_responses.append(f"{label} {r.status} {r.request.method} {r.url}"))
    state["last_page"] = page
    return page


def sign_in(browser, user: str, label: str) -> Page:
    page = new_page(browser, label)
    page.goto(WEB + "/")
    page.fill('input[autocomplete="username"]', user)
    page.fill('input[type="password"]', PW)
    page.click('button:has-text("Sign in")')
    page.wait_for_selector(".sidebar")
    page.select_option("header.topbar select", value=state["tp"]["id"])
    return page


def tick(page: Page, box, expect_done: bool = True) -> None:
    """Click a server-controlled checkbox and wait until the API answer has re-rendered it."""
    box.click()
    end = time.time() + 10
    while time.time() < end:
        if box.is_checked() == expect_done:
            page.wait_for_timeout(300)
            return
        page.wait_for_timeout(200)
    raise AssertionError("checkbox did not change after the API answer")


def wait_text(loc, text: str, timeout: float = 10) -> str:
    end = time.time() + timeout
    t = ""
    while time.time() < end:
        t = loc.inner_text()
        if text in t:
            return t
        time.sleep(0.3)
    raise AssertionError(f"'{text}' not found in: {t[:400]}")


def nav(page: Page, label: str) -> None:
    page.locator(".sidebar nav").get_by_role("link", name=label, exact=True).click()
    page.wait_for_timeout(500)


def set_period(page: Page, yyyymm: str) -> None:
    page.fill("header.topbar input[type=month]", yyyymm)
    page.wait_for_timeout(600)


def main() -> int:  # noqa: C901, PLR0915
    tmp = Path(tempfile.mkdtemp(prefix="gap1p201_uat_"))
    try:
        start_stack(tmp)
        seed_fixtures()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            admin = sign_in(browser, "uatadmin", "admin")

            @step("record-reg19", f"Notices > Record notice REG-19 {TAG}-REG19 (served 20 days ago)",
                  "Row listed with the form; unverified-rates banner on screen")
            def _(shot):
                nav(admin, "Notices")
                admin.click("button:has-text('Record notice')")
                m = admin.locator(".modal")
                m.locator("select").first.select_option("REG-19")
                m.get_by_label("Reference number").fill(f"{TAG}-REG19")
                m.get_by_label("Received on").fill((TODAY - timedelta(days=20)).isoformat())
                m.get_by_label("Issue date").fill((TODAY - timedelta(days=22)).isoformat())
                m.locator("button:has-text('Save')").click()
                admin.wait_for_selector(f"text={TAG}-REG19")
                assert admin.get_by_test_id("rates-banner").is_visible()
                admin.screenshot(path=str(shot), full_page=True)

            @step("start-revocation", "Open the REG-19 notice > Start revocation (REG-21) > Start job",
                  "Job with guidance, documents, due date 90 days from service (+180 extension) tagged Unverified / Local table, pending returns warning, checklist 0 / 7 done")
            def _(shot):
                admin.locator("tr", has_text=f"{TAG}-REG19").locator("button:has-text('Edit')").click()
                admin.get_by_test_id("notice-work").locator("a:has-text('Start revocation')").click()
                admin.wait_for_selector("text=Start a registration or appeal job")
                admin.locator(".modal button:has-text('Start job')").click()
                panel = admin.get_by_test_id("job-panel")
                panel.wait_for()
                due = (TODAY - timedelta(days=20) + timedelta(days=90)).strftime("%d-%m-%Y")
                ext = (TODAY - timedelta(days=20) + timedelta(days=270)).strftime("%d-%m-%Y")
                dl = admin.get_by_test_id("job-deadline").inner_text()
                assert due in dl and "Unverified" in dl and "Local table" in dl, dl
                assert ext in panel.inner_text()
                assert "not filed in the tracker" in panel.inner_text()
                assert "0 / 7 done" in panel.inner_text()
                state["rev_url"] = admin.url
                admin.screenshot(path=str(shot), full_page=True)
                return f"due {due}, extension to {ext}, pending returns listed"

            @step("checklist-any-order", "Tick 'Pending returns filed' first, then two documents",
                  "Ticked step green, progress 1 / 7; 'All documents collected' locked with its reason")
            def _(shot):
                cl = admin.get_by_test_id("job-checklist")
                tick(admin, cl.get_by_label("Pending returns filed and tax, interest and late fee paid"))
                assert "1 / 7 done" in admin.get_by_test_id("job-panel").inner_text()
                assert "done" in cl.locator("li").first.get_attribute("class")
                docs = admin.locator(".checklist").first.locator("input[type=checkbox]")
                tick(admin, docs.nth(0))
                tick(admin, docs.nth(1))
                lock = cl.locator("li", has_text="All documents collected")
                assert lock.locator("input").is_disabled()
                assert "Mark every document received first (2 of 4 still missing)" in lock.inner_text(), lock.inner_text()
                admin.screenshot(path=str(shot), full_page=True)

            @step("draft-and-maker-checker", "Fill reasons, Save inputs, Generate draft, tick drafted; approve as the same user",
                  "Draft text is a REG-21 application quoting the order; approval locked for the preparer (maker-checker reason)")
            def _(shot):
                panel = admin.get_by_test_id("job-panel")
                panel.get_by_label("Reason given in the order").fill("Returns not filed for a continuous period")
                panel.get_by_label("Reasons for revocation").fill("All pending returns filed and dues paid; business continues")
                panel.locator("button:has-text('Save inputs')").click()
                admin.wait_for_selector("text=Saved.")
                panel.locator("button:has-text('Generate draft')").click()
                admin.wait_for_selector("text=Draft generated from the inputs.")
                txt = admin.get_by_label("Draft text").input_value()
                assert "REG-21" in txt and f"{TAG}-REG19" in txt and "All pending returns filed" in txt
                tick(admin, admin.get_by_test_id("job-checklist").get_by_label("Application / reply drafted"))
                rev = admin.get_by_test_id("job-checklist").locator("li", has_text="Reviewed and approved")
                assert rev.locator("input").is_disabled() and "maker-checker" in rev.inner_text()
                admin.screenshot(path=str(shot), full_page=True)

            @step("checker-approves", "Sign in as the second person (member) and tick 'Reviewed and approved'",
                  "Approved; status 'Approved, ready to file'; 3 / 7 done")
            def _(shot):
                chk = sign_in(browser, "uatchecker", "checker")
                nav(chk, "Registrations & appeals")
                chk.locator("tr", has_text="Revocation of cancellation").locator("button:has-text('Open')").click()
                tick(chk, chk.get_by_test_id("job-checklist").get_by_label("Reviewed and approved by a second person"))
                t = chk.get_by_test_id("job-panel").inner_text()
                assert "Approved, ready to file" in t and "3 / 7 done" in t, t[:300]
                chk.screenshot(path=str(shot), full_page=True)
                state["checker"] = chk

            @step("send-to-draftdesk", "Admin: Send to PracDraftDesk", "Draft number shown; PracDraftDesk got tenant, key, idempotency key and the text")
            def _(shot):
                admin.reload()
                admin.wait_for_timeout(800)
                admin.locator("tr", has_text="Revocation of cancellation").locator("button:has-text('Open')").click()
                admin.get_by_test_id("job-panel").locator("button:has-text('Send to PracDraftDesk')").click()
                ref = admin.get_by_test_id("draftdesk-ref")
                ref.wait_for()
                assert "DD/2026-27/" in ref.inner_text()
                last = dd_requests[-1]
                assert last["tenant"] == "uat-tenant" and last["key"] == DD_KEY and last["idem"].startswith("pracgst:job:")
                assert "REG-21" in last["body"]["values"]["body"] and state["tp"]["gstin"] not in json.dumps(last["body"]["values"]["subject"])
                admin.screenshot(path=str(shot), full_page=True)
                return f"{ref.inner_text()[:60]}; request {last['path']}"

            @step("reg17-hearing-and-reply", "Notices > REG-17: add a hearing in 5 days; generate a reply draft",
                  "Hearing listed; notice shows the hearing date; reply draft quotes the REG-17 reference; reply-due hint shows 7 working days")
            def _(shot):
                nav(admin, "Notices")
                admin.locator("tr", has_text=f"{TAG}-REG17").locator("button:has-text('Edit')").click()
                w = admin.get_by_test_id("notice-work")
                assert "7 working days" in admin.locator(".modal").inner_text()
                w.get_by_label("Hearing date").fill((TODAY + timedelta(days=5)).isoformat())
                w.get_by_label("Attended by").fill("UAT Preparer")
                w.locator("button:has-text('Add hearing')").click()
                admin.wait_for_timeout(1000)
                w = admin.get_by_test_id("notice-work")
                assert "Hearings (1)" in w.inner_text()
                w.get_by_label("Reply grounds").fill("All returns filed since the notice\nBusiness continues at the registered address")
                w.locator("button:has-text('Generate reply draft')").click()
                admin.wait_for_timeout(1000)
                txt = admin.get_by_test_id("notice-work").get_by_label("Reply draft text").input_value()
                assert f"{TAG}-REG17" in txt and "(a) All returns filed" in txt
                admin.screenshot(path=str(shot), full_page=True)
                admin.locator(".modal button[aria-label=Close]").click()

            @step("appeal-pre-deposit", "Notices > DRC-07 > Start appeal; disputed CGST and SGST Rs 1,00,000 each, admitted Rs 25,000",
                  "Pre-deposit Rs 45,000 (admitted + 10% of disputed tax), due 3 months from communication, Unverified; approval locked by the unverified rate set")
            def _(shot):
                admin.locator("tr", has_text=f"{TAG}-DRC07").locator("button:has-text('Edit')").click()
                admin.get_by_test_id("notice-work").locator("a:has-text('Start appeal')").click()
                admin.locator(".modal button:has-text('Start job')").click()
                panel = admin.get_by_test_id("job-panel")
                panel.wait_for()
                panel.get_by_label("Disputed CGST (Rs)").fill("100000")
                panel.get_by_label("Disputed SGST (Rs)").fill("100000")
                panel.get_by_label("Amount admitted (Rs)").fill("25000")
                panel.get_by_label("Grounds of appeal", exact=True).fill("Demand ignores tax paid through DRC-03")
                panel.locator("button:has-text('Save inputs')").click()
                admin.wait_for_selector("text=Saved.")
                assert admin.get_by_test_id("pre-deposit-total").inner_text().strip() == "45,000.00"
                assert "Unverified" in admin.get_by_test_id("job-deadline").inner_text()
                panel.locator("button:has-text('Generate draft')").click()
                admin.wait_for_selector("text=Draft generated from the inputs.")
                tick(admin, admin.get_by_test_id("job-checklist").get_by_label("Application / reply drafted"))
                chk = state["checker"]
                nav(chk, "Notices")
                nav(chk, "Registrations & appeals")
                chk.locator("tr", has_text="Appeal against an order").locator("button:has-text('Open')").click()
                rev = chk.get_by_test_id("job-checklist").locator("li", has_text="Reviewed and approved")
                assert rev.locator("input").is_disabled() and "not been verified by a professional" in rev.inner_text(), rev.inner_text()
                admin.screenshot(path=str(shot), full_page=True)
                chk.screenshot(path=str(SHOTS / f"{shot.stem}-checker.png"), full_page=True)
                return "pre-deposit 45,000.00; checker sees the unverified-rate-set lock on approval"

            @step("gstr9-differences", "GSTR-9 annual, FY 2025-26 (12 months of synthetic data; August 3B under-reported, March not entered)",
                  "Tables 4/6/8/9 with differences; explanations name the missing month and the August short payment (DRC-03, interest)")
            def _(shot):
                nav(admin, "GSTR-9 annual")
                admin.get_by_label("Financial year").select_option("2025-26")
                ex = admin.get_by_test_id("gstr9-explanations")
                ex.wait_for()
                t = wait_text(ex, "not entered for 1 month")
                assert "not entered for 1 month" in t and "Aug 2025" in t and "DRC-03" in t, t[:500]
                body = admin.locator("main").inner_text()
                assert "8D Difference" in body and "Table 9" in body and "Aug 2025" in admin.locator("table").last.inner_text()
                admin.screenshot(path=str(shot), full_page=True)

            @step("recon-2b-resolve", "2B reconciliation, May 2025: import the synthetic 2B, run, follow up the mismatch, resolve the extra row",
                  "Categories with 'What this means / What to do'; Following up keeps ITC at risk; Resolved clears")
            def _(shot):
                set_period(admin, "2025-05")
                nav(admin, "2B reconciliation")
                f = tmp / "may_2b.csv"
                f.write_text(state["may_2b"], encoding="utf-8")
                admin.set_input_files("input[type=file]", str(f))
                admin.locator("button:has-text('Import 2B')").click()
                admin.wait_for_timeout(800)
                admin.locator("button:has-text('Run reconciliation')").click()
                admin.wait_for_timeout(1200)
                admin.locator(".tab", has_text="Mismatch").click()
                help_ = admin.get_by_test_id("recon-help")
                help_.wait_for()
                assert "differs" in help_.inner_text()
                admin.once("dialog", lambda d: d.accept("Asked supplier to amend P-02 taxable value"))
                admin.locator("button:has-text('Follow up with supplier')").first.click()
                admin.wait_for_timeout(900)
                assert "Following up" in admin.locator("main").inner_text()
                admin.locator(".tab", has_text="Missing in books").click()
                admin.wait_for_timeout(600)
                admin.once("dialog", lambda d: d.accept("Purchase bill X-77 found and entered later"))
                admin.locator("button:has-text('Resolved')").first.click()
                admin.wait_for_timeout(900)
                assert "Resolved" in admin.locator("main").inner_text()
                admin.screenshot(path=str(shot), full_page=True)

            @step("books-vs-returns", "Books vs returns, August 2025", "Books vs GSTR-3B 'Books higher' (under-reported) with the DRC-03 / interest action; GSTR-1 vs 3B flagged with DRC-01B")
            def _(shot):
                set_period(admin, "2025-08")
                nav(admin, "Books vs returns")
                row = admin.locator("tr[data-check=books_vs_gstr3b]")
                row.wait_for()
                assert row.get_attribute("data-category") == "under_reported" and "DRC-03" in row.inner_text()
                assert "DRC-01B" in admin.locator("tr[data-check=gstr1_vs_gstr3b]").inner_text()
                admin.screenshot(path=str(shot), full_page=True)

            @step("data-checks", "Data checks: GSTIN with a wrong check character, state 99, HSN 8483, rate 17; month scan",
                  "Each failure explained with a fix; the month's 4-digit HSN invoices flagged (turnover Rs 9 crore needs 6 digits)")
            def _(shot):
                nav(admin, "Data checks")
                g = state["tp"]["gstin"]
                bad = g[:14] + ("A" if g[14] != "A" else "B")
                admin.get_by_label("GSTIN to check").fill(bad)
                admin.get_by_label("State code to check").fill("99")
                admin.get_by_label("HSN to check").fill("8483")
                admin.get_by_label("Rate to check").fill("17")
                admin.locator("button:has-text('Check')").click()
                res = admin.get_by_test_id("check-results").first
                res.wait_for()
                t = res.inner_text()
                assert "should be" in t and "not a GST state code" in t and "at least 6" in t and "not a GST rate" in t, t[:600]
                assert "S-05" in admin.locator("main").inner_text()
                admin.screenshot(path=str(shot), full_page=True)

            @step("viewer-read-only", "Sign in as the viewer; open Registrations & appeals; API POST a job",
                  "Jobs visible, no New job / Delete / Generate buttons, checkboxes disabled; API 403 read_only")
            def _(shot):
                v = sign_in(browser, "uatviewer", "viewer")
                nav(v, "Registrations & appeals")
                v.locator("tr", has_text="Revocation of cancellation").wait_for()
                assert not v.locator("button:has-text('New job')").is_visible()
                v.locator("tr", has_text="Revocation of cancellation").locator("button:has-text('Open')").click()
                assert not v.locator("button:has-text('Generate draft')").is_visible()
                assert v.get_by_test_id("job-checklist").locator("input").first.is_disabled()
                r = api("POST", "/api/gst-jobs", user="uatviewer", json={"taxpayer_id": state["tp"]["id"], "kind": "lut"})
                assert r.status_code == 403 and r.json()["detail"]["error"] == "read_only"
                v.screenshot(path=str(shot), full_page=True)
                v.locator(".sidebar button:has-text('Sign out')").click()
                v.wait_for_selector('input[autocomplete="username"]')

            @step("console-and-network", "Whole run: console and network log", "No console errors; no 4xx/5xx from the API in the browser")
            def _(shot):
                assert not console_errors, console_errors[:5]
                assert not bad_responses, bad_responses[:5]
                return f"console errors {len(console_errors)}, unexpected 4xx/5xx {len(bad_responses)}, PracDraftDesk calls {len(dd_requests)}"

            browser.close()
    finally:
        stop_all()
        srv = state.get("dd_server")
        if srv:
            srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    (HERE / "results.json").write_text(json.dumps({"run_at": TODAY.isoformat(), "results": results,
                                                   "console_errors": console_errors, "bad_responses": bad_responses},
                                                  indent=2), encoding="utf-8")
    failed = [r for r in results if r["result"] != "pass"]
    print(f"{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

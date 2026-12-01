"""gap1 P2-12 Pass A, journey J2 (GST reconciliation) in PracGST. LOCAL ONLY, synthetic data.

Starts, from this worktree, on 127.0.0.1 only (and stops at the end): PracGST API 49840 (fresh SQLite in .scratch,
AUTH_MODE=local, random per-run password in memory, MAKER_CHECKER=on, PracHub / PracVault / PracDraftDesk not configured,
compliance engine off) and `vite preview` 49841. Every browser request to another host is aborted; nothing goes to the GST
portal. The engagement steps (G1-G3) come from results-HUB.json (j1_capital.py); the client-portal step (G16) from
results-PORTAL.json (portal_check.py). Writes results-J2.json.

    cd D:\\pracspherev3-gap1\\p2-12\\PracGST\\frontend; npm run build
    cd D:\\pracspherev3-gap1\\p2-12\\docs\\gap-implementation-1\\P2-12\\uat; ..\\..\\..\\..\\.scratch\\uatvenv\\Scripts\\python j2_gst.py
"""
from __future__ import annotations

import re
import secrets
import shutil
import subprocess
import sys

import httpx
from playwright.sync_api import sync_playwright

from p212_common import NPX, ROOT, SCRATCH, Journey, body_text, require_free, start, stop_all, venv_py, wait_http

GST = ROOT / "PracGST"
PW = "Uat!" + secrets.token_urlsafe(12)
API_P, WEB_P = 49840, 49841
API, WEB = f"http://127.0.0.1:{API_P}", f"http://127.0.0.1:{WEB_P}"
TAG = "UAT-GAP1-P2-12"
WORK = SCRATCH / "j2"
J2 = Journey("J2", expected_denials=[r"^401 /api/auth/", r"^422 /api/returns/.+/steps/reviewed$"])


def gstin_for(pan: str, st: str = "36") -> str:
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    body = f"{st}{pan}1Z"
    total = 0
    for i, ch in enumerate(body):
        prod = chars.index(ch) * (1 if i % 2 == 0 else 2)
        total += prod // 36 + prod % 36
    return body + chars[(36 - total % 36) % 36]


def start_stack() -> None:
    require_free(API_P, WEB_P)
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    env = {"DATABASE_URL": f"sqlite:///{(WORK / 'pracgst_p212.db').as_posix()}", "AUTH_MODE": "local",
           "SECRET_KEY": secrets.token_hex(32), "ADMIN_USERNAME": "uatadmin", "ADMIN_PASSWORD": PW, "HUB_URL": "",
           "HUB_SERVICE_KEY": "", "VAULT_URL": "", "COMPLIANCE_ENGINE": "off", "DRAFTDESK_URL": "", "DRAFTDESK_SERVICE_KEY": "",
           "PRACAUTH_TENANT_ID": "uat-tenant", "MAKER_CHECKER": "on", "CORS_ORIGINS": WEB}
    start([venv_py("PracGST"), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(API_P)], GST / "backend", env,
          WORK / "api.log")
    start([NPX, "vite", "preview", "--host", "127.0.0.1", "--port", str(WEB_P), "--strictPort"], GST / "frontend",
          {"VITE_API_TARGET": API}, WORK / "web.log")
    wait_http(API + "/api/health")
    wait_http(WEB + "/")
    seed = ("import sys; from app.db import SessionLocal; from app.models import User; from app.security import hash_password\n"
            "pw = sys.argv[1]\n"
            "with SessionLocal() as s:\n"
            "    for n, l in (('uatprep', 'member'), ('uatcheck', 'member')):\n"
            "        s.add(User(username=n, password_hash=hash_password(pw), access_level=l))\n"
            "    s.commit()\n")
    import os
    subprocess.run([venv_py("PracGST"), "-c", seed, PW], cwd=GST / "backend", env={**os.environ, **env}, check=True)


def h(user: str) -> dict:
    r = httpx.post(f"{API}/api/auth/login", json={"username": user, "password": PW}, timeout=10)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def ok(r: httpx.Response) -> dict:
    if r.status_code >= 400:
        raise RuntimeError(f"{r.request.method} {r.request.url.path} -> {r.status_code} {r.text[:300]}")
    return r.json() if r.content else {}


def api(method: str, path: str, user: str = "uatprep", **kw) -> httpx.Response:
    return httpx.request(method, API + path, headers=h(user), timeout=30, **kw)


SUPPLIER = gstin_for("AAAPS3333E")
BUYER = gstin_for("AAACB1111C")
MAY_2B = ("supplier_gstin,supplier_name,doc_type,invoice_no,invoice_date,invoice_value,taxable_value,igst,cgst,sgst,cess,itc_available\n"
          f"{SUPPLIER},UAT Supplier,invoice,P-01,2025-05-10,59000,50000,0,4500,4500,0,Y\n"
          f"{SUPPLIER},UAT Supplier,invoice,P-02,2025-05-12,26550,22500,0,2025,2025,0,Y\n"
          f"{SUPPLIER},UAT Supplier,invoice,X-77,2025-05-20,11800,10000,0,900,900,0,Y\n")


def seed_fixtures(st: dict) -> None:
    """The client and its May 2025 books (an admin's or the client's data entry, not the fresher's reconciliation work)."""
    pan = "AAACU" + f"{secrets.randbelow(9000) + 1000}" + "Q"
    tp = ok(api("POST", "/api/taxpayers", user="uatadmin", json={
        "legal_name": f"{TAG} GST CLIENT PRIVATE LIMITED", "trade_name": f"{TAG} GST Client", "gstin": gstin_for(pan), "pan": pan,
        "state_code": "36", "aggregate_turnover": 30000000}))
    st["tp"] = tp
    ids = {u["username"]: u["id"] for u in ok(api("GET", "/api/access/users", user="uatadmin"))}
    ok(api("PUT", f"/api/access/taxpayers/{tp['id']}/assignees", user="uatadmin", json={"user_ids": [ids["uatprep"], ids["uatcheck"]]}))
    ok(api("POST", "/api/returns/generate", user="uatadmin", json={"taxpayer_id": tp["id"], "fy": "2025-26"}))
    for no, d, val in (("S-01", "2025-05-08", 200000), ("S-02", "2025-05-25", 100000)):
        ok(api("POST", "/api/invoices", json={"taxpayer_id": tp["id"], "direction": "outward", "supply_type": "b2b", "invoice_no": no,
                                              "invoice_date": d, "party_name": "UAT Buyer", "party_gstin": BUYER,
                                              "lines": [{"hsn": "848310", "taxable_value": val, "rate": 18}]}))
    for no, d, val, extra in (("P-01", "2025-05-10", 50000, {}), ("P-02", "2025-05-12", 25000, {}),  # P-02: 2B says 22,500
                              ("P-03", "2025-05-15", 20000, {"itc_eligible": False, "itc_ineligible_reason": "Staff food - s.17(5)"})):
        ok(api("POST", "/api/invoices", json={"taxpayer_id": tp["id"], "direction": "inward", "supply_type": "b2b", "invoice_no": no,
                                              "invoice_date": d, "party_name": "UAT Supplier", "party_gstin": SUPPLIER,
                                              "lines": [{"hsn": "848310", "taxable_value": val, "rate": 18}], **extra}))
    # filed figures for May, typed as the screen asks: GSTR-1 as per books; GSTR-3B short on tax and claiming more ITC than 2B
    b = ok(api("GET", "/api/filed-summaries/books", params={"taxpayer_id": tp["id"], "period": "052025"}))
    g3 = b["gstr3b"]
    tax = {**g3.get("tax", {}), "cgst": float(g3["tax"].get("cgst", 0)) - 4500, "sgst": float(g3["tax"].get("sgst", 0)) - 4500}
    itc = {**(g3.get("itc") or {}), "cgst": 12000, "sgst": 12000}
    ok(api("PUT", "/api/filed-summaries", json={"taxpayer_id": tp["id"], "return_type": "GSTR-1", "period": "052025", "figures": b["gstr1"]}))
    ok(api("PUT", "/api/filed-summaries", json={"taxpayer_id": tp["id"], "return_type": "GSTR-3B", "period": "052025",
                                               "figures": {**g3, "tax": tax, "itc": itc}}))


def sign_in(browser, user: str, st: dict):  # noqa: ANN001, ANN201
    page = J2.page(browser, user)
    page.goto(WEB + "/")
    page.fill('input[autocomplete="username"]', user)
    page.fill('input[type="password"]', PW)
    page.click('button:has-text("Sign in")')
    page.wait_for_selector(".sidebar")
    page.select_option("header.topbar select", value=st["tp"]["id"])
    page.fill("header.topbar input[type=month]", "2025-05")
    page.wait_for_timeout(800)
    return page


def nav(page, label: str) -> None:  # noqa: ANN001
    page.locator(".sidebar nav").get_by_role("link", name=label, exact=True).click()
    page.wait_for_timeout(1200)


def main() -> int:  # noqa: C901, PLR0915
    st: dict = {}
    try:
        start_stack()
        seed_fixtures(st)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = sign_in(browser, "uatprep", st)

            def purchases():
                nav(page, "Purchases")
                page.wait_for_timeout(1000)
                txt = body_text(page)
                shot = J2.shot(page, "01-purchases")
                seen = all(x in txt for x in ("P-01", "P-02", "P-03"))
                st["banner"] = page.get_by_test_id("rates-banner").count() > 0
                J2.req("G4", "met" if seen else "missed", f"Purchase register for May 2025 lists P-01, P-02, P-03 (s.17(5) item "
                       f"marked ineligible): {seen}", shot)
                st["purch_text"] = txt
                return f"purchases listed: {seen}"
            J2.step("Purchases: the books for May 2025", purchases)

            def recon():
                nav(page, "2B reconciliation")
                f = WORK / "may_2b.csv"
                f.write_text(MAY_2B, encoding="utf-8")
                page.set_input_files("input[type=file]", str(f))
                page.locator("button:has-text('Import 2B')").click()
                page.wait_for_timeout(1200)
                page.locator("button:has-text('Run reconciliation')").click()
                page.wait_for_timeout(1800)
                st["recon_text"] = body_text(page)
                shot = J2.shot(page, "02-recon-run")
                J2.req("G5", "met", "GSTR-2B for May 2025 imported on the 2B reconciliation screen (CSV, synthetic)", shot)
                page.locator(".tab", has_text="Mismatch").click()
                page.wait_for_timeout(700)
                help_ = page.get_by_test_id("recon-help")
                help_.wait_for()
                st["help_mismatch"] = help_.inner_text()
                page.once("dialog", lambda d: d.accept("UAT: asked supplier to amend P-02 taxable value to 25,000"))
                page.locator("button:has-text('Follow up with supplier')").first.click()
                page.wait_for_timeout(1000)
                st["followed"] = "Following up" in body_text(page)
                page.locator(".tab", has_text="Missing in books").click()
                page.wait_for_timeout(700)
                st["help_missing"] = page.get_by_test_id("recon-help").inner_text()
                page.once("dialog", lambda d: d.accept("UAT: bill X-77 received late, entered in June"))
                page.locator("button:has-text('Resolved')").first.click()
                page.wait_for_timeout(1000)
                st["recon_after"] = body_text(page)
                shot2 = J2.shot(page, "03-recon-actions")
                page.locator(".tab", has_text="Matched").click()
                page.wait_for_timeout(700)
                st["help_matched"] = page.get_by_test_id("recon-help").inner_text()
                st["shot_matched"] = J2.shot(page, "03b-recon-matched-help")
                explained = "What" in st["help_mismatch"] or "differs" in st["help_mismatch"]
                J2.req("G6", "met" if explained else "partly", "Matched / Mismatch / Missing in books tabs, each with 'what this means "
                       f"/ what to do' (mismatch help: '{re.sub(chr(10), ' ', st['help_mismatch'])[:120]}')", shot2)
                acted = st.get("followed", False) and "Resolved" in st["recon_after"]
                J2.req("G7", "met" if acted else "partly", f"Follow up with supplier and Resolved recorded with a note: {acted}", shot2)
                return "recon run, actions recorded"
            J2.step("2B reconciliation May 2025: import, run, follow up, resolve", recon)

            def books_vs_returns():
                nav(page, "Books vs returns")
                page.wait_for_timeout(1500)
                rows = {k: (page.locator(f"tr[data-check={k}]").inner_text() if page.locator(f"tr[data-check={k}]").count() else "")
                        for k in ("books_vs_gstr1", "books_vs_gstr3b", "gstr1_vs_gstr3b", "itc_3b_vs_2b", "itc_books_vs_3b")}
                st["bvr"] = rows
                st["bvr_text"] = body_text(page)
                shot = J2.shot(page, "04-books-vs-returns")
                J2.req("G10", "met" if rows["books_vs_gstr1"] else "missed",
                       f"Books vs GSTR-1: {re.sub(r'\s+', ' ', rows['books_vs_gstr1'])[:120]}", shot)
                g11 = "DRC-03" in rows["books_vs_gstr3b"] and "DRC-01B" in rows["gstr1_vs_gstr3b"]
                J2.req("G11", "met" if g11 else "partly", "Books vs GSTR-3B (tax short by Rs 9,000) and GSTR-1 vs 3B with the "
                       f"DRC-01B / Rule 88C note: {g11}", shot)
                g12 = "DRC-01C" in rows["itc_3b_vs_2b"]
                J2.req("G12", "met" if g12 else "partly", f"ITC 3B vs 2B over-claimed with the DRC-01C / Rule 88D note: {g12}", shot)
                g13 = "s.50" in rows["books_vs_gstr3b"] and "DRC-03" in rows["books_vs_gstr3b"]
                J2.req("G13", "met" if g13 else "partly", f"Short payment: pay with DRC-03 with interest under s.50(1): {g13}; no "
                       "interest amount is worked out on this screen (the returns tracker has a calculator)", shot)
                return "checks read"
            J2.step("Books vs returns, May 2025", books_vs_returns)

            def time_limits():
                txt = st.get("recon_text", "") + st.get("recon_after", "") + st.get("bvr_text", "") + st.get("help_mismatch", "") \
                    + st.get("help_missing", "") + st.get("help_matched", "")
                g8 = re.search(r"16\(4\)|30 November", txt)
                J2.req("G8", "met" if g8 else "partly", "ITC time limit (30 November of the next year, s.16(4)) "
                       f"{'shown' if g8 else 'not shown'} on the reconciliation screens", J2.rows.get("G12", {}).get("screenshot", ""))
                blocked = re.search(r"17\(5\)", st.get("purch_text", "") + txt)
                r37 = re.search(r"180 days|rule 37|Rule 37", txt + st.get("purch_text", ""))
                J2.req("G9", "met" if (blocked and r37) else "partly",
                       f"Blocked credit s.17(5) {'visible on the purchase' if blocked else 'not visible'}; the 180-day payment "
                       f"reversal (s.16(2) second proviso, Rule 37) {'prompted' if r37 else 'is not prompted anywhere on the recon screens'}",
                       J2.rows.get("G4", {}).get("screenshot", ""), defect="" if (blocked and r37) else "D-J2-2")
                J2.req("G14", "met" if st.get("banner") else "missed", "Unverified-rates banner on every screen; approval locked "
                       "while the rate set is unverified", J2.rows.get("G4", {}).get("screenshot", ""))
                return "scored"
            J2.step("Look for the ITC time limit, blocked credits, 180-day reversal, unverified banner", time_limits)

            def sign_off():
                # Is there a reviewer sign-off of the reconciliation? Look on the recon screens, then the returns tracker.
                nav(page, "2B reconciliation")
                recon_btn = page.get_by_role("button", name=re.compile(r"sign.?off|approve|review", re.I)).count()
                nav(page, "Returns tracker")
                page.wait_for_timeout(1500)
                st["tracker_text"] = body_text(page)
                rets = ok(api("GET", "/api/returns", params={"taxpayer_id": st["tp"]["id"], "fy": "2025-26"}))
                r3b = next(r for r in rets if r.get("return_type") == "GSTR-3B" and r.get("period") == "052025")
                for k in ("data_ready", "recon_done", "figures_prepared"):
                    ok(api("PUT", f"/api/returns/{r3b['id']}/steps/{k}", json={"done": True}))
                shot = J2.shot(page, "05-tracker-preparer")
                chk = api("PUT", f"/api/returns/{r3b['id']}/steps/reviewed", user="uatcheck", json={"done": True})
                st["checker"] = (chk.status_code, chk.text[:300])
                page2 = sign_in(browser, "uatcheck", st)
                nav(page2, "Returns tracker")
                page2.wait_for_timeout(1500)
                shot2 = J2.shot(page2, "06-tracker-checker-locked")
                locked_by_rates = chk.status_code == 422 and re.search(r"rate", chk.text, re.I)
                J2.req("G15", "partly",
                       f"No sign-off on the reconciliation screens ({recon_btn} review button); the returns tracker has 'GSTR-2B "
                       "reconciled' (ticked by the preparer alone) and 'Reviewed and approved by a second person' on the GSTR-3B; "
                       f"the checker's approval answered {chk.status_code}"
                       + (" (locked until a professional verifies the rate set)" if locked_by_rates else "")
                       + ": the reconciliation and its mismatch decisions are never signed off by a reviewer", shot2,
                       defect="D-J2-3")
                return f"checker approval {chk.status_code}"
            J2.step("Reviewer sign-off: recon screens, then the returns tracker", sign_off)

            def client_and_billing():
                nav(page, "Taxpayers")
                page.wait_for_timeout(1200)
                txt = body_text(page)
                st["tp_text"] = txt
                shot = J2.shot(page, "07-taxpayers-message-client")
                msg = re.search(r"Message client", txt)
                portal = re.search(r"portal|confirm", st.get("recon_after", "") + st.get("bvr_text", ""), re.I)
                st["g16"] = (bool(msg), bool(portal), shot)
                eng = re.search(r"engagement|invoice|bill", st.get("recon_after", "") + st.get("bvr_text", "") + txt, re.I)
                J2.req("G17", "missed", f"No engagement, job or billing link anywhere in PracGST ({'some' if eng else 'no'} mention); "
                       "PracHub Start work creates nothing in PracGST, so nothing reports the work done or raises the bill",
                       shot, defect="D-J2-1")
                return f"message client button: {bool(msg)}; portal/confirm on recon screens: {bool(portal)}"
            J2.step("Client confirmation and billing: what PracGST offers", client_and_billing)
            browser.close()
    finally:
        stop_all()
    import json
    from p212_common import HERE
    hub = HERE / "results-HUB.json"
    if hub.exists():
        for r in json.loads(hub.read_text(encoding="utf-8"))["requirements"]:
            if r["id"].startswith("G"):
                J2.rows[r["id"]] = r
    portal = HERE / "results-PORTAL.json"
    msg, on_screen, shot = st.get("g16", (False, False, ""))
    if portal.exists():
        for r in json.loads(portal.read_text(encoding="utf-8"))["requirements"]:
            if r["id"] == "G16":
                J2.rows["G16"] = r
    if "G16" not in J2.rows:
        J2.req("G16", "missed", f"PracGST offers {'Message client (one-way message)' if msg else 'no client message'} and no "
               "portal confirmation of the reconciliation", shot, defect="D-J2-4")
    J2.rows = dict(sorted(J2.rows.items(), key=lambda kv: int(kv[0][1:])))
    J2.write()
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""gap1 P2-08 UAT (Playwright, Chromium 1440x900): PracHub bulk imports, client 360 and the practice dashboard.

Pass A runs against the local throwaway stack started from the worktree (see ../UAT.md): uat_pracauth.py on 49400, PracHub
API 49410 + Vite 49411, PracVault 49420, feed stand-ins 49430 (pracworkos, answers) and 49431 (pracfinance, too slow).
Only synthetic UAT-GAP1-P2-08 records are created. Every request to a host other than 127.0.0.1 is aborted.

Environment: UAT_WEB (default http://127.0.0.1:49411), UAT_AUTH (http://127.0.0.1:49400), UAT_API (http://127.0.0.1:49410),
UAT_VAULT (http://127.0.0.1:49420). Writes results.json and screenshots/ next to this file. Exit 0 only when every step passed.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
import traceback
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Page, sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
WEB = os.environ.get("UAT_WEB", "http://127.0.0.1:49411").rstrip("/")
AUTH = os.environ.get("UAT_AUTH", "http://127.0.0.1:49400").rstrip("/")
API = os.environ.get("UAT_API", "http://127.0.0.1:49410").rstrip("/") + "/api"
VAULT = os.environ.get("UAT_VAULT", "http://127.0.0.1:49420").rstrip("/") + "/api"
Q = "UAT-GAP1-P2-08"
FILE = HERE / f"{Q}-parties.csv"
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
expected_denials: list[str] = []
state: dict = {}

HEADER = ["Constitution", "Sub type", "Party Name", "PAN No.", "GSTIN", "E-mail", "Mobile", "State", "Category", "Remarks"]
ROWS = [  # spreadsheet rows 2..21; planted problems on rows 12-20
    ["company", "private_limited", f"{Q} Alpha Traders Private Limited", "AABCA2081F", "36AABCA2081F1Z3", "alpha@uat.test", "9876500001", "36", "client", ""],
    ["individual", "", f"{Q} Bhavana Rao", "ABCPR2082F", "", "", "", "", "client", ""],
    ["partnership_firm", "registered", f"{Q} Chandra and Co", "AAEFC2083F", "", "", "", "", "client", ""],
    ["llp", "indian", f"{Q} Delta Advisors LLP", "AAKFD2084F", "", "", "", "", "client", ""],
    ["company", "private_limited", f"{Q} Echo Foods Private Limited", "AABCE2085F", "", "", "", "", "client", ""],
    ["huf", "", f"{Q} Farooq HUF", "AAHHF2086F", "", "", "", "", "client", ""],
    ["trust", "public_charitable", f"{Q} Ganga Trust", "AAATG2087F", "", "", "", "", "client", ""],
    ["individual", "", f"{Q} Hari Iyer", "ABCPI2088F", "", "", "", "", "vendor", ""],
    ["company", "private_limited", f"{Q} India Kitchens Private Limited", "AABCI2089F", "", "", "", "", "client", ""],
    ["individual", "", f"{Q} Jaya Menon", "ABCPM2090F", "", "", "", "", "client", ""],
    ["company", "private_limited", f"{Q} Kappa Private Limited", "AABC12345F", "", "", "", "", "client", "bad PAN"],          # 12
    ["company", "private_limited", "", "AABCL2092F", "", "", "", "", "client", "no name"],                                    # 13
    ["spaceship", "", f"{Q} Lambda", "", "", "", "", "", "", "unknown type"],                                                 # 14
    ["individual", "", f"{Q} Mohan Das", "ABCPD2094F", "", "mohan-at-uat", "", "", "client", "bad e-mail"],                   # 15
    ["company", "private_limited", f"{Q} Nova Private Limited", "AABCN2095F", "36AABCN2095F1Z0", "", "", "", "client", "bad GSTIN"],  # 16
    ["company", "private_limited", f"{Q} Alpha Traders Pvt Ltd copy", "AABCA2081F", "", "", "", "", "client", "same PAN as row 2"],  # 17
    ["company", "private_limited", f"{Q} Zeta Private Limited", "AABCZ2097F", "", "", "", "", "client", "PAN already in PracHub"],    # 18
    ["company", "private_limited", f"{Q} Existing Holdings Pvt Ltd", "", "", "", "", "", "client", "near-duplicate name"],           # 19
    ["company", "", f"{Q} Omega Private Limited", "AABCO2099F", "", "", "", "", "client", "company without sub type"],              # 20
    ["individual", "", f"{Q} Priya Shah", "ABCPS2100F", "", "", "", "", "client", ""],
]
PLANTED = {12: "invalid_identifier", 13: "missing_required_field", 14: "invalid_entity_type", 15: "invalid_contact",
           16: "invalid_identifier", 17: "duplicate_in_file", 18: "duplicate_identifier", 19: "possible_duplicate",
           20: "missing_required_field"}


def write_file() -> None:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(ROWS)
    FILE.write_text(buf.getvalue(), encoding="utf-8")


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
                    pg.screenshot(path=str(shot))
                except Exception:  # noqa: BLE001
                    pass
        entry["screenshot"] = f"uat/screenshots/{shot.name}" if shot.exists() else None
        results.append(entry)
        print(f"[{entry['result']}] {entry['step']:02d} {name}: {entry['actual']}", flush=True)
        return fn
    return wrap


def token(who: str) -> dict:
    return {"Authorization": "Bearer " + httpx.get(f"{AUTH}/uat/token", params={"who": who}).json()["access_token"]}


def new_page(browser, label: str) -> Page:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    ctx.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost")
              else route.abort())
    page = ctx.new_page()
    page.on("pageerror", lambda e: console_errors.append(f"{label} pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and not re.search(r"status of (401|403)", m.text)
            and console_errors.append(f"{label} console: {m.text}"))

    def resp(r):  # noqa: ANN001
        if r.status >= 400 and "/api/" in r.url:
            if r.status == 401 and "/api/auth/" in r.url:
                return
            (expected_denials if label == "low" and r.status == 403 else bad_responses).append(f"{label} {r.status} {r.request.method} {r.url}")
    page.on("response", resp)
    return page


def sign_in(browser, label: str, who: str) -> Page:
    page = new_page(browser, label)
    page.goto(WEB + "/")
    page.get_by_test_id(f"as-{who}").wait_for(timeout=20000)  # PracHub sent us to the hosted sign-in stand-in
    page.get_by_test_id(f"as-{who}").click()
    page.wait_for_url(re.compile(re.escape(WEB)), timeout=20000)
    page.locator(".pr-sider").wait_for(timeout=20000)
    state["last_page"] = page
    return page


def row_status(page: Page) -> dict[int, str]:
    out = {}
    for tr in page.locator(".ant-table-tbody tr.ant-table-row").all():
        cells = tr.locator("td").all()
        if len(cells) >= 2 and cells[0].inner_text().strip().isdigit():
            out[int(cells[0].inner_text().strip())] = cells[1].inner_text().strip()
    return out


def run() -> int:
    write_file()
    admin_h = token("admin")
    # fixtures already in PracHub: one party whose PAN row 18 repeats, one whose name row 19 resembles
    for body in ({"entity_type": "company", "sub_type": "private_limited", "legal_name": f"{Q} Zeta Old Name Private Limited",
                  "identifiers": [{"type": "PAN", "value": "AABCZ2097F"}]},
                 {"entity_type": "company", "sub_type": "private_limited", "legal_name": f"{Q} Existing Holdings Private Limited"}):
        found = httpx.get(f"{API}/parties", params={"q": body["legal_name"]}, headers=admin_h).json().get("items") or []
        if not any(p.get("legal_name") == body["legal_name"] for p in found):
            r = httpx.post(f"{API}/parties", headers=admin_h, json=body)
            assert r.status_code == 201, r.text

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = sign_in(browser, "admin", "admin")

        @step("sign-in", "Open PracHub; sign in on the hosted sign-in page as UAT admin", "Back in PracHub with the navy sidebar")
        def _(shot):
            page.screenshot(path=str(shot))
            nav = page.locator(".pr-sider").inner_text()
            assert "Imports" in nav and "Practice dashboard" in nav, nav
            return "signed in; sidebar shows Practice dashboard and Imports"

        @step("template", "Imports > choose Parties > CSV template", "A CSV with the parties header row downloads")
        def _(shot):
            page.goto(WEB + "/imports")
            page.get_by_role("heading", name="Imports").wait_for()
            with page.expect_download() as d:
                page.get_by_test_id("template-csv").click()
            text = Path(d.value.path()).read_text(encoding="utf-8-sig")
            page.screenshot(path=str(shot))
            assert text.startswith("entity_type,sub_type,legal_name"), text[:80]
            return f"downloaded {d.value.suggested_filename}: {text.splitlines()[0][:60]}..."

        @step("upload-map-dry-run", f"Upload {FILE.name} (20 rows), map 'Category' to Roles, run the dry run",
              "Report: 11 ready, 6 errors, 2 duplicates, 1 possible duplicate; nothing created yet")
        def _(shot):
            with page.expect_file_chooser() as fc:
                page.get_by_test_id("upload-button").click()
            fc.value.set_files(str(FILE))
            page.wait_for_url(re.compile(r"/imports/[0-9a-f-]{36}$"), timeout=20000)
            state["import_url"] = page.url
            state["import_id"] = page.url.rsplit("/", 1)[-1]
            page.get_by_test_id("map-Category").click()
            page.keyboard.type("Roles")
            page.locator(".ant-select-dropdown:visible .ant-select-item-option").filter(has_text=re.compile(r"^Roles$")).first.click()
            assert page.get_by_test_id("map-Category").inner_text().strip() == "Roles"
            page.get_by_role("button", name="Save mapping").click()
            page.get_by_text("Column mapping saved").wait_for(timeout=15000)
            page.get_by_test_id("dry-run").click()
            page.get_by_text("Dry run finished").wait_for(timeout=20000)
            page.get_by_test_id("step-3").and_(page.locator("[data-done='yes']")).wait_for(timeout=10000)
            b = httpx.get(f"{API}/imports/{state['import_id']}", headers=admin_h).json()
            page.screenshot(path=str(shot), full_page=True)
            assert b["counts"] == {"ok": 11, "error": 6, "duplicate": 2, "possible_duplicate": 1}, b["counts"]
            assert b["mapping"]["Category"] == "roles" and b["mapping"]["Party Name"] == "legal_name"
            assert not [p for p in httpx.get(f"{API}/parties", params={"q": f"{Q} Alpha"}, headers=admin_h).json()["items"]
                        if "Alpha" in p["legal_name"]]
            return f"counts {b['counts']}"

        @step("report-explains", "Read each planted row's message in the report (screen and CSV export)",
              "Each planted problem is explained on its row; identifiers masked; CSV formula-safe")
        def _(shot):
            b = httpx.get(f"{API}/imports/{state['import_id']}", headers=admin_h).json()
            rows = {r["row_no"]: r for r in b["rows"]}
            found = {}
            for n, code in PLANTED.items():
                codes = {m["code"] for m in rows[n]["messages"]} | ({"possible_duplicate"} if rows[n]["status"] == "possible_duplicate" else set())
                assert code in codes, (n, rows[n])
                found[n] = rows[n]["messages"][0]["message"][:60]
            page.get_by_test_id("row-filter").get_by_text("Problems").click()
            page.get_by_test_id("row-16-messages").wait_for()
            assert "check digit" in page.get_by_test_id("row-16-messages").inner_text()
            page.screenshot(path=str(shot), full_page=True)
            with page.expect_download() as d:
                page.get_by_test_id("report-csv").click()
            text = Path(d.value.path()).read_text(encoding="utf-8-sig")
            for line in csv.reader(io.StringIO(text)):
                for c in line:
                    assert not c.startswith(("=", "+", "@")) or c.startswith("'"), c
            assert "AABCZ2097F" not in text and "AABCA2081F" not in text
            return "; ".join(f"row {n}: {m}" for n, m in found.items())

        @step("commit", "Commit the import", "11 parties created; errors and duplicates left out")
        def _(shot):
            page.get_by_test_id("commit").click()
            page.locator(".ant-modal-confirm .ant-modal-confirm-btns .ant-btn-primary").click()
            page.get_by_text("Import committed").wait_for(timeout=30000)
            b = httpx.get(f"{API}/imports/{state['import_id']}", headers=admin_h).json()
            page.screenshot(path=str(shot), full_page=True)
            assert b["status"] == "committed" and b["counts"].get("created") == 11, b["counts"]
            assert len(httpx.get(f"{API}/parties", params={"q": Q, "page_size": 100}, headers=admin_h).json()["items"]) == 13
            return f"created {b['counts']['created']}; counts {b['counts']}"

        @step("undo", "Undo the whole import (manager action)", "Every imported party is removed; the two older parties stay")
        def _(shot):
            page.get_by_test_id("undo").click()
            page.locator(".ant-popconfirm").get_by_role("button", name="Undo").click()
            page.get_by_text("Import undone").wait_for(timeout=30000)
            b = httpx.get(f"{API}/imports/{state['import_id']}", headers=admin_h).json()
            page.screenshot(path=str(shot), full_page=True)
            assert b["status"] == "undone" and b["counts"].get("undone") == 11, b["counts"]
            left = httpx.get(f"{API}/parties", params={"q": Q, "page_size": 100}, headers=admin_h).json()["items"]
            assert len(left) == 2, [p["display_name"] for p in left]
            return f"undone {b['counts']['undone']}, kept {b['counts'].get('kept', 0)}"

        @step("re-commit", "Run the dry run again and commit again; upload the same file again",
              "11 created again; the same file opens the same import (no second batch)")
        def _(shot):
            page.get_by_test_id("dry-run").click()
            page.get_by_text("Dry run finished").wait_for(timeout=20000)
            page.get_by_test_id("commit").click()
            page.locator(".ant-modal-confirm .ant-modal-confirm-btns .ant-btn-primary").click()
            page.get_by_text("Import committed").wait_for(timeout=30000)
            b = httpx.get(f"{API}/imports/{state['import_id']}", headers=admin_h).json()
            again = httpx.post(f"{API}/imports", headers=admin_h, data={"kind": "parties"},
                               files={"file": (FILE.name, FILE.read_bytes(), "text/csv")})
            page.screenshot(path=str(shot), full_page=True)
            assert b["counts"].get("created") == 11 and b["commits"] == 2, b
            assert again.status_code == 200 and again.json()["id"] == state["import_id"] and again.json()["existing"] is True
            alpha = next(p for p in httpx.get(f"{API}/parties", params={"q": f"{Q} Alpha"}, headers=admin_h).json()["items"]
                         if p["legal_name"] == f"{Q} Alpha Traders Private Limited")
            state["alpha"] = alpha["id"]
            return f"commits {b['commits']}, created {b['counts']['created']}; re-upload -> same import (200)"

        @step("client-360", "Link a PracVault client to the Alpha party; open the party, click Client 360",
              "Profile and masked identifiers; PracVault documents and PracWorkOS jobs live; PracFinance 'Not answered'")
        def _(shot):
            pid = state["alpha"]
            c = httpx.post(f"{VAULT}/clients", headers=admin_h, json={"name": f"{Q}-VAULT-ALPHA", "party_id": pid})
            assert c.status_code == 201, c.text
            up = httpx.post(f"{VAULT}/documents", headers=admin_h, data={"client_id": str(c.json()["id"]), "title": f"{Q} engagement letter",
                                                                          "doc_type": "Engagement letter", "financial_year": "2026-27"},
                            files={"file": ("uat-letter.txt", b"uat fixture", "text/plain")})
            assert up.status_code == 201, up.text
            e = httpx.post(f"{API}/engagements", headers=admin_h, json={
                "party_id": pid, "title": f"{Q} annual compliance", "status": "active",
                "owner_user_id": "11111111-1111-4111-8111-111111111208", "end_date": (date.today() - timedelta(days=5)).isoformat()})
            assert e.status_code == 201, e.text
            page.goto(f"{WEB}/parties/{pid}")
            page.get_by_test_id("open-360").click()
            page.wait_for_url(re.compile(r"/360$"))
            page.get_by_test_id("app-status-pracfinance").wait_for(timeout=20000)
            page.get_by_test_id("app-pracvault").wait_for()
            text = page.locator("main, .ant-layout-content").first.inner_text()
            page.screenshot(path=str(shot), full_page=True)
            assert page.get_by_test_id("app-status-pracvault").inner_text() == "Live"
            assert page.get_by_test_id("app-status-pracworkos").inner_text() == "Live"
            assert page.get_by_test_id("app-status-pracfinance").inner_text() == "Not answered"
            assert f"{Q} engagement letter" in text and f"{Q} GST return" in text and f"{Q} annual compliance" in text
            assert "AABCA2081F" not in text and "XXXXXX081F" in text
            assert page.get_by_test_id("not-answered").is_visible()
            return "PracVault Live (1 document), PracWorkOS Live (2 jobs), PracFinance Not answered; PAN shown as XXXXXX081F"

        @step("dashboard", "Open Practice dashboard; switch to Mine; export CSV",
              "Counts by status, the overdue engagement, by-owner table; CSV downloads")
        def _(shot):
            page.goto(WEB + "/dashboard")
            page.get_by_role("heading", name="Practice dashboard").wait_for()
            page.get_by_text("Overdue engagements").first.wait_for()
            page.screenshot(path=str(shot), full_page=True)
            d = httpx.get(f"{API}/practice-dashboard", headers=admin_h).json()
            assert d["totals"]["engagements_overdue"] == 1 and d["engagements_by_status"]["active"] == 1, d["totals"]
            page.get_by_test_id("owner-filter").get_by_text("Mine").click()
            page.wait_for_url(re.compile(r"owner=me"))
            with page.expect_download() as dl:
                page.get_by_test_id("dashboard-export").click()
            text = Path(dl.value.path()).read_text(encoding="utf-8-sig")
            assert "overdue engagement" in text
            return f"totals {d['totals']}"

        @step("sign-out", "Sign out from the user menu", "Back on the hosted sign-in page")
        def _(shot):
            page.locator(".ant-layout-header").get_by_text("UAT admin").hover()
            page.get_by_text("Sign out").click()
            page.get_by_test_id("as-admin").wait_for(timeout=20000)
            page.screenshot(path=str(shot))
            return f"redirected to {urlparse(page.url).netloc}{urlparse(page.url).path}"

        low = sign_in(browser, "low", "low")

        @step("low-grant-refused", "Sign in as UAT low-grant (PracHub viewer); open /imports and call the API",
              "No Imports in the sidebar; the page says more access is needed; API 403")
        def _(shot):
            assert "Imports" not in low.locator(".pr-sider").inner_text()
            low.goto(WEB + "/imports")
            low.get_by_text("You need more PracHub access").wait_for(timeout=15000)
            low.screenshot(path=str(shot))
            r = httpx.get(f"{API}/imports", headers=token("low"))
            assert r.status_code == 403, r.status_code
            return f"screen refused; GET /api/imports -> {r.status_code} {r.json()['detail']['code']}"

        @step("low-grant-360", "As low-grant open the Alpha party's client 360",
              "PracVault live; PracWorkOS and PracFinance 'No access' and never asked")
        def _(shot):
            low.goto(f"{WEB}/parties/{state['alpha']}/360")
            low.get_by_test_id("app-status-pracworkos").wait_for(timeout=20000)
            low.screenshot(path=str(shot), full_page=True)
            assert low.get_by_test_id("app-status-pracworkos").inner_text() == "No access"
            assert low.get_by_test_id("app-status-pracfinance").inner_text() == "No access"
            assert low.get_by_test_id("app-status-pracvault").inner_text() == "Live"
            return "PracVault Live; PracWorkOS and PracFinance No access (not asked)"

        @step("console-and-network", "Check the browser console and API responses of the whole run",
              "No console errors; no 4xx/5xx except the expected 403s for low-grant")
        def _(shot):
            assert not console_errors, console_errors[:5]
            assert not bad_responses, bad_responses[:5]
            return f"0 console errors; 0 unexpected 4xx/5xx; expected denials: {len(expected_denials)}"

        browser.close()
    (HERE / "results.json").write_text(json.dumps({"results": results, "console_errors": console_errors,
                                                   "bad_responses": bad_responses, "expected_denials": expected_denials},
                                                  indent=2), encoding="utf-8")
    return 0 if all(r["result"] == "pass" for r in results) else 1


if __name__ == "__main__":
    sys.exit(run())

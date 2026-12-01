"""gap1 P1-08 UAT (Playwright, Chromium 1440x900): permission-aware federated search from PracHub (contract 15).

Pass A runs against the local throwaway stack started from the worktree (see ../UAT.md): uat_pracauth.py on 48600, PracHub API
48610 + Vite 48611, source apps pracROC 48620, PracGST 48630, PracTax 48640, PracVault 48650, pracworkos 48660,
PracAudit 48670, praclegal 48680, seeded by the seed_*.py files here (UAT-GAP1-P1-08-* fixtures only).
Pass B can run the browser steps against hub.db2.in once deployed: Sai signs in himself; nothing is created by the script.

Environment: UAT_WEB (default http://127.0.0.1:48611), UAT_AUTH (default http://127.0.0.1:48600),
UAT_STOP_PORT (default 48640: the app stopped in the "not answered" step; Pass A only).
Every request to a host other than 127.0.0.1 is aborted. Writes results.json and screenshots/ next to this file.
Exit code 0 only when every step passed.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Page, expect, sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
WEB = os.environ.get("UAT_WEB", "http://127.0.0.1:48611").rstrip("/")
AUTH = os.environ.get("UAT_AUTH", "http://127.0.0.1:48600").rstrip("/")
STOP_PORT = int(os.environ.get("UAT_STOP_PORT", "48640"))
Q = "UAT-GAP1-P1-08"
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
state: dict = {}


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
        print(f"[{entry['result']}] {entry['step']:02d} {name}: {entry['actual']}")
        return fn
    return wrap


def token(who: str) -> str:
    return httpx.get(f"{AUTH}/uat/token", params={"who": who}).json()["access_token"]


def new_page(browser, label: str) -> Page:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost")
              else route.abort())
    page = ctx.new_page()
    page.on("pageerror", lambda e: console_errors.append(f"{label} pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and not re.search(r"status of 401", m.text)
            and console_errors.append(f"{label} console: {m.text}"))

    def resp(r):  # noqa: ANN001
        if r.status >= 400 and "/api/" in r.url:
            if r.status == 401 and "/api/auth/" in r.url:
                return
            bad_responses.append(f"{label} {r.status} {r.request.method} {r.url}")
    page.on("response", resp)
    return page


def sign_in(browser, label: str, who: str) -> Page:
    page = new_page(browser, label)
    page.goto(WEB + "/")
    page.get_by_test_id(f"as-{who}").wait_for()  # the hosted sign-in stand-in (redirected there by PracHub)
    page.get_by_test_id(f"as-{who}").click()
    page.get_by_role("heading", name=re.compile("Welcome")).wait_for()
    state["last_page"] = page
    return page


def search(page: Page, q: str) -> None:
    box = page.get_by_test_id("global-search").locator("input") if page.get_by_test_id("global-search").locator("input").count() \
        else page.get_by_placeholder("Search all apps").first
    box.fill(q)
    box.press("Enter")
    page.wait_for_url(re.compile(r"/search\?q="))
    page.get_by_role("heading", name="Search").wait_for()
    page.locator("[data-testid^='status-']").first.wait_for(timeout=15000)


def section(page: Page, app_key: str):
    return page.get_by_test_id(f"app-{app_key}")


def hits(page: Page, app_key: str) -> list[tuple[str, str]]:
    out = []
    for a in section(page, app_key).locator("[data-testid='search-hit'] a").all():
        out.append((a.inner_text().strip(), a.get_attribute("href") or ""))
    return out


def run() -> int:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        @step("admin-signin", "Open PracHub, sign in as UAT admin through the hosted sign-in page",
              "Redirected to sign-in, back with a ticket, Home shows and the top bar has 'Search all apps'")
        def _(shot):
            page = sign_in(browser, "admin", "admin")
            expect(page.get_by_placeholder("Search all apps").first).to_be_visible()
            state["admin"] = page
            page.screenshot(path=str(shot))

        @step("admin-search", f"Type '{Q}' in the top-bar box and press Enter",
              "/search lists one card per app with a green 'n results' tag: PracHub, pracROC, PracGST, PracTax, PracVault, "
              "PracWorkOS, PracAudit, PracLegal")
        def _(shot):
            page = state["admin"]
            search(page, Q)
            page.wait_for_timeout(500)
            page.screenshot(path=str(shot), full_page=True)
            counts = {}
            for k in ("prachub", "pracroc", "pracgst", "practax", "pracvault", "pracworkos", "pracaudit", "praclegal"):
                tag = page.get_by_test_id(f"status-{k}")
                expect(tag).to_contain_text("result")
                counts[k] = len(hits(page, k))
                assert counts[k] >= 1, f"{k} has no hits"
            return f"hits per app {counts}"

        @step("admin-links", "Check where each hit points and open the PracHub party hit",
              "Each link is the app's web URL plus that record's own route; the party link opens the party record")
        def _(shot):
            page = state["admin"]
            patterns = {"pracroc": r"^http://127\.0\.0\.1:48622/#(company|filings|documents|clients)/[0-9a-f-]{36}$",
                        "pracgst": r"^http://127\.0\.0\.1:48631/(taxpayers|returns)\?taxpayer=[0-9a-f-]{36}$",
                        "practax": r"^http://127\.0\.0\.1:48641/(clients\?q=|itr\?client=|notices\?client=)",
                        "pracvault": r"^http://127\.0\.0\.1:48652/clients/\d+",
                        "pracworkos": r"/(jobs/job-details/[0-9a-f-]{36}|tasks/list-view\?task=[0-9a-f-]{36})$",
                        "pracaudit": r"^http://127\.0\.0\.1:48672/(audits/[0-9a-f-]{36}|notices\?open=[0-9a-f-]{36})$",
                        "praclegal": r"^http://127\.0\.0\.1:48682/(matters|workspace/clients)/[0-9a-f-]{36}$"}
            for k, pat in patterns.items():
                for title, href in hits(page, k):
                    assert re.search(pat, href), f"{k}: {title} -> {href}"
            # the record behind a link is the one titled: PracAudit engagement and PracVault client read back by id
            t = {"Authorization": "Bearer " + token("admin")}
            eng = next(h for ti, h in hits(page, "pracaudit") if "/audits/" in h)
            got = httpx.get("http://127.0.0.1:48670/api/engagements/" + eng.rsplit("/", 1)[1], headers=t).json()
            assert got["audit_reference"].startswith(Q), got
            cli = next(h for ti, h in hits(page, "pracvault") if ti.startswith(Q + "-VAULT"))
            got = httpx.get("http://127.0.0.1:48650/api/clients/" + cli.rsplit("/", 1)[1], headers=t).json()
            assert got["name"].startswith(Q), got
            section(page, "prachub").locator("[data-testid='search-hit'] a").first.click()
            page.wait_for_url(re.compile(r"/parties/[0-9a-f-]{36}$"))
            page.get_by_text(f"{Q} Party").first.wait_for()
            page.screenshot(path=str(shot))
            page.go_back()
            page.locator("[data-testid^='status-']").first.wait_for()
            return "all links match their app's record route; party, audit engagement and vault client resolve to the UAT records"

        @step("admin-masking-and-confidential", "Read the snippets; look for the pracworkos legal-confidential job",
              "No full PAN/GSTIN in any snippet; the legal-confidential pracworkos job is not listed; the other firm's records are not listed")
        def _(shot):
            page = state["admin"]
            text = page.locator("main, .ant-layout-content").first.inner_text()
            assert not re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b", text), "unmasked PAN-shaped value on the page"
            assert not re.search(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]{3}\b", text), "unmasked GSTIN on the page"
            assert "legal-confidential" not in text.lower(), "legal-confidential job listed"
            assert "HIDDEN" not in text and "AUD-OTHER" not in text and "OTHER-MATTER" not in text
            page.screenshot(path=str(shot), full_page=True)

        @step("type-filter", "Pick 'Matter' in the record-type filter", "Only matter hits remain")
        def _(shot):
            page = state["admin"]
            page.get_by_test_id("type-filter").click()
            page.locator(".ant-select-item-option", has_text="Matter").click()
            page.wait_for_url(re.compile(r"type=matter"))
            page.wait_for_timeout(300)
            types = [t.inner_text().strip() for t in page.get_by_test_id("hit-type").all()]
            assert types and all(t == "Matter" for t in types), types
            page.screenshot(path=str(shot))

        @step("empty-state", "Search for a term nothing matches", "Empty state 'No results you can open'; each app shows 0 results")
        def _(shot):
            page = state["admin"]
            search(page, "zzq-no-such-record-p108")
            page.get_by_text("No results you can open").wait_for()
            page.screenshot(path=str(shot))

        @step("audit", "Admin reads PracHub audit log (API)", "One search.query row per search: who and when, query masked, no result titles")
        def _(shot):
            t = {"Authorization": "Bearer " + token("admin")}
            rows = httpx.get(f"{WEB}/api/audit", params={"action": "search.query", "page_size": 50}, headers=t).json()
            items = [r for r in rows.get("items", []) if r.get("action") == "search.query"]
            assert items, rows
            blob = json.dumps(items)
            assert "Alpha Private Limited" not in blob and "engagement letter" not in blob, "result titles stored"
            assert all(r.get("actor_name") and r.get("ts") for r in items)
            return f"{len(items)} search.query rows, none holding results"

        @step("signout", "Sign out from the user menu", "PracAuth sign-out is called and the browser returns to PracHub's sign-in")
        def _(shot):
            page = state["admin"]
            page.locator(".ant-layout-header .ant-avatar").click()
            page.get_by_text("Sign out").click()
            page.wait_for_url(re.compile(r"48600/login"))
            page.get_by_test_id("as-admin").wait_for()
            page.screenshot(path=str(shot))
            page.context.close()

        @step("low-grant-search", f"Sign in as UAT low-grant and search '{Q}'",
              "Only PracHub, PracGST, PracWorkOS, PracAudit and PracLegal are asked (no pracROC, PracTax or PracVault card); "
              "PracGST shows the assigned taxpayer only; PracWorkOS shows the shared job and task only; PracLegal shows only "
              "the matter of the low-grant user's own firm")
        def _(shot):
            page = sign_in(browser, "low", "low")
            state["low"] = page
            search(page, Q)
            page.wait_for_timeout(500)
            page.screenshot(path=str(shot), full_page=True)
            for k in ("pracroc", "practax", "pracvault"):
                assert section(page, k).count() == 0, f"{k} card shown to low-grant"
            gst = [t for t, _ in hits(page, "pracgst")]
            assert any("Assigned" in t for t in gst) and not any("Restricted" in t for t in gst), gst
            pw = [t for t, _ in hits(page, "pracworkos")]
            assert pw and not any("private" in t.lower() or "confidential" in t.lower() for t in pw), pw
            legal = [t for t, _ in hits(page, "praclegal")]
            assert legal and all("OTHER" in t for t in legal) and not any("MATTER-1" in t for t in legal), legal
            return f"gst={gst} workos={pw} legal={legal}"

        @step("low-grant-direct-api", "Low-grant token sent straight to the source apps",
              "PracGST search for the restricted taxpayer: 0 hits; PracTax and PracVault: 403; pracROC: 403")
        def _(shot):
            t = {"Authorization": "Bearer " + token("low")}
            g = httpx.get("http://127.0.0.1:48630/api/search", params={"q": "Restricted"}, headers=t)
            assert g.status_code == 200 and g.json()["items"] == [], g.text
            for port in (48640, 48650, 48620):
                r = httpx.get(f"http://127.0.0.1:{port}/api/search", params={"q": Q}, headers=t)
                assert r.status_code == 403, f"{port}: {r.status_code}"
            return "restricted taxpayer hidden; no-grant apps refuse with 403"

        @step("app-down", f"Stop the app on port {STOP_PORT} (PracTax) and search again as admin",
              "Results still come back within the timeout; PracTax shows 'Not answered' and the note lists it; other apps answer")
        def _(shot):
            subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"Get-NetTCPConnection -LocalPort {STOP_PORT} -State Listen -ErrorAction SilentlyContinue | "
                            "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }"], check=False)
            time.sleep(1.5)
            page = sign_in(browser, "admin2", "admin")
            t0 = time.monotonic()
            search(page, Q)
            page.wait_for_timeout(300)
            took = time.monotonic() - t0
            expect(page.get_by_test_id("status-practax")).to_have_text("Not answered")
            page.get_by_test_id("not-answered-note").wait_for()
            expect(page.get_by_test_id("status-pracgst")).to_contain_text("result")
            page.screenshot(path=str(shot), full_page=True)
            assert took < 12, f"search took {took:.1f}s"
            return f"answered in {took:.1f}s with PracTax not answered"

        @step("console-and-network", "Review console and network logs of every page",
              "No console errors; no 4xx/5xx from PracHub's API")
        def _(shot):
            assert not console_errors, console_errors[:5]
            assert not bad_responses, bad_responses[:5]

        browser.close()
    (HERE / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    failed = [r for r in results if r["result"] != "pass"]
    print(f"{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())

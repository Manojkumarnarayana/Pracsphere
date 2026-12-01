"""gap1 P2-10 browser UAT (Playwright, Chromium 1440x900). Re-runnable against Pass A (local) or Pass B (live).

Env: UAT_BASE (web origin, e.g. http://127.0.0.1:47812), UAT_PASSWORD, UAT_IDS (JSON printed by seed_uat.py),
UAT_FIXTURE (JSON from make_browser_fixture.mjs). Writes results.json and screenshots next to this file.
Outside hosts are blocked; only UAT_BASE is reachable from the browser.
"""

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Page, sync_playwright

HERE = Path(__file__).parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
BASE = os.environ["UAT_BASE"].rstrip("/")
PASSWORD = os.environ["UAT_PASSWORD"]
IDS = json.loads(os.environ["UAT_IDS"])
FIXTURE = json.loads(Path(os.environ["UAT_FIXTURE"]).read_text(encoding="utf-8"))
ORG = IDS["org"]
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
# Expected: maker-checker refusals, access denials, /auth/me before sign-in, and the pre-existing honest 501 for the
# unimplemented billing dashboard (not part of this batch).
EXPECTED_DENIALS = re.compile(r"/drafts/[^/]+(/review|/status)?$|/workspace-state/|/auth/me$|/billing/dashboard$")
signed_out: list[str] = []
signed_out_labels: set[str] = set()


def step(n: str, action: str, expected: str, ok: bool, actual: str, shot: str = "") -> None:
    results.append({"step": n, "action": action, "expected": expected, "actual": actual, "result": "pass" if ok else "fail", "screenshot": shot})
    print(f"{'PASS' if ok else 'FAIL'} {n} {action}: {actual}")


def guard(context, label: str) -> None:
    host = urlparse(BASE).netloc
    context.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).netloc == host else route.abort())

    def on_page(page: Page) -> None:
        page.on("console", lambda m: console_errors.append(f"{label}: {m.text}") if m.type == "error" else None)
        page.on("response", lambda r: (signed_out if label in signed_out_labels else bad_responses).append(f"{label} {r.status} {r.request.method} {urlparse(r.url).path}")
                if r.status >= 400 else None)
    context.on("page", on_page)


def login(page: Page, username: str) -> None:
    page.goto(f"{BASE}/login")
    page.get_by_placeholder("Enter your username or email").fill(username)
    page.get_by_placeholder("Enter your password").fill(PASSWORD)
    page.locator("button[type=submit]").click()
    page.wait_for_url(re.compile(r"/(dashboard|workspace)"), timeout=30000)


def api(page: Page, method: str, path: str, body: dict | None = None) -> dict:
    return page.evaluate("""async ([method, path, body]) => {
        const r = await fetch('/api' + path, {method, credentials: 'include', headers: {'Content-Type': 'application/json'},
                                               body: body ? JSON.stringify(body) : undefined});
        let data = null; try { data = await r.json(); } catch {}
        return {status: r.status, data};
    }""", [method, path, body])


def shot(page: Page, name: str) -> str:
    path = SHOTS / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    return f"uat/screenshots/{name}.png"


with sync_playwright() as p:
    browser = p.chromium.launch()
    vp = {"width": 1440, "height": 900}

    # 1-2. Author's browser still holds pre-P2-10 data; the import banner appears, preview, import, keys removed.
    a = browser.new_context(viewport=vp); guard(a, "author")
    page = a.new_page()
    page.goto(f"{BASE}/login")
    page.evaluate("data => { for (const [k, v] of Object.entries(data)) localStorage.setItem(k, JSON.stringify(v)); }", FIXTURE)
    login(page, "uat_p210_author")
    step("1", "Sign in (local mode) as UAT author", "lands on the workspace", True, page.url, shot(page, "01-signed-in"))
    banner = page.get_by_test_id("browser-import-banner")
    banner.wait_for(timeout=20000)
    step("2a", "Import banner shown", "banner names 3 modules", "3 modules" in banner.inner_text(), banner.inner_text()[:160], shot(page, "02-import-banner"))
    page.get_by_role("button", name="Review and import").click()
    badges = page.locator(".browser-import-table .badge")
    badges.filter(has_text=re.compile(r"^ready$")).first.wait_for(timeout=20000)
    rows = page.locator(".browser-import-table tbody tr")
    ready = badges.filter(has_text=re.compile(r"^ready$")).count()
    step("2b", "Preview (server dry run)", "3 rows marked ready", rows.count() == 3 and ready == 3, f"{rows.count()} rows, {ready} ready", shot(page, "03-import-preview"))
    page.get_by_role("button", name=re.compile(r"^Import 3 modules")).click()
    page.get_by_role("button", name="Done").wait_for(timeout=20000)
    imported = badges.filter(has_text=re.compile(r"^imported$")).count()
    left = page.evaluate("keys => keys.filter(k => localStorage.getItem(k) !== null)", list(FIXTURE))
    step("2c", "Import selected modules", "all imported; browser keys removed", imported == 3 and left == [], f"{imported} imported; keys left: {len(left)}", shot(page, "04-import-done"))
    page.get_by_role("button", name="Done").click()
    page.wait_for_load_state("networkidle")

    # 3. Second browser profile (no local data): records come from the server.
    b = browser.new_context(viewport=vp); guard(b, "author-2nd-profile")
    page2 = b.new_page()
    login(page2, "uat_p210_author")
    checks = {}
    for route, text, name in (("/workspace/finance/estimates", "UAT-GAP1-P2-10 estimate", "05-estimates-second-profile"),
                              ("/workspace/legal-research/case-law", "UAT-GAP1-P2-10 case law", "06-case-law-second-profile"),
                              ("/workspace/tasks-and-workflow/internal-notes", "UAT-GAP1-P2-10 note", "07-notes-second-profile")):
        page2.goto(f"{BASE}{route}")
        try:
            page2.get_by_text(text).first.wait_for(timeout=20000)
            checks[route] = True
        except Exception:
            checks[route] = False
        checks[route + ":shot"] = shot(page2, name)
    banner2 = page2.get_by_test_id("browser-import-banner").count()
    step("3", "Open Estimates, Case Law, Internal Notes in a second browser profile", "imported records shown from the server; no banner",
         all(v for k, v in checks.items() if not k.endswith(":shot")) and banner2 == 0, json.dumps({k: v for k, v in checks.items() if not k.endswith(':shot')}),
         checks["/workspace/finance/estimates:shot"])

    # 4. Author drafts a petition and cannot approve or finalise it.
    created = api(page2, "POST", f"/organisations/{ORG}/drafts", {"title": "UAT-GAP1-P2-10 Petition", "draft_type": "petition", "category": "Legal",
                                                                    "content": "<p>UAT-GAP1-P2-10 petition text</p>", "variables": {"petition_type": "Writ Petition"}})
    draft_id = created["data"]["data"]["id"]
    page2.goto(f"{BASE}/workspace/drafting/petitions/{draft_id}")
    panel = page2.get_by_test_id("draft-review-panel")
    panel.wait_for(timeout=20000)
    approve_btn = panel.get_by_role("button", name="Approve current draft")
    finalise_btn = panel.get_by_role("button", name="Finalise")
    lock = page2.get_by_test_id("draft-approve-lock").inner_text()
    step("4a", "Author opens own petition", "Approve and Finalise disabled with reasons", approve_btn.is_disabled() and finalise_btn.is_disabled()
         and "reviewer other than the author" in lock, lock, shot(page2, "08-author-own-draft-locked"))
    forced = api(page2, "POST", f"/organisations/{ORG}/drafts/{draft_id}/review", {"decision": "approve"})
    final = api(page2, "PATCH", f"/organisations/{ORG}/drafts/{draft_id}", {"status": "exported"})
    step("4b", "Author forces approval and finalise through the API", "403 and 409 with reasons", forced["status"] == 403 and final["status"] == 409,
         f"approve {forced['status']}: {forced['data'].get('error')}; finalise {final['status']}: {final['data'].get('error')}")

    # 5. Reviewer (another member) approves.
    c = browser.new_context(viewport=vp); guard(c, "reviewer")
    page3 = c.new_page()
    login(page3, "uat_p210_reviewer")
    page3.goto(f"{BASE}/workspace/drafting/petitions/{draft_id}")
    panel3 = page3.get_by_test_id("draft-review-panel")
    panel3.wait_for(timeout=20000)
    panel3.get_by_role("button", name="Approve current draft").click()
    page3.get_by_test_id("draft-review-state").filter(has_text="Approved").wait_for(timeout=20000)
    step("5", "Reviewer approves the petition", "state Approved", True, page3.get_by_test_id("draft-review-state").inner_text(), shot(page3, "09-reviewer-approved"))
    # Reviewer's personal module does not show the author's note.
    page3.goto(f"{BASE}/workspace/tasks-and-workflow/internal-notes")
    page3.wait_for_load_state("networkidle")
    seen = page3.get_by_text("UAT-GAP1-P2-10 note").count()
    step("5b", "Reviewer opens Internal Notes", "author's personal notes not visible", seen == 0, f"matches: {seen}", shot(page3, "10-reviewer-notes-private"))

    # 6. Author finalises after the approval.
    page2.goto(f"{BASE}/workspace/drafting/petitions/{draft_id}")
    panel2 = page2.get_by_test_id("draft-review-panel")
    panel2.wait_for(timeout=20000)
    panel2.get_by_role("button", name="Finalise").click()
    page2.get_by_test_id("draft-review-state").filter(has_text="Finalised").wait_for(timeout=20000)
    step("6", "Author finalises after approval", "state Finalised", True, page2.get_by_test_id("draft-review-state").inner_text(), shot(page2, "11-author-finalised"))

    # 7. Access: viewer cannot write module data; another organisation's user gets 404.
    d = browser.new_context(viewport=vp); guard(d, "viewer")
    page4 = d.new_page()
    login(page4, "uat_p210_viewer")
    v = api(page4, "PUT", f"/organisations/{ORG}/workspace-state/case-law", {"state": {"records": []}, "version": 1})
    e = browser.new_context(viewport=vp); guard(e, "outsider")
    page5 = e.new_page()
    login(page5, "uat_p210_outsider")
    o = api(page5, "GET", f"/organisations/{ORG}/workspace-state/estimates")
    step("7", "Viewer writes module data; other organisation reads it", "403 and 404", v["status"] == 403 and o["status"] == 404, f"viewer {v['status']}, outsider {o['status']}")

    # 8. Sign out returns to the login page.
    page2.goto(f"{BASE}/dashboard")
    page2.wait_for_load_state("networkidle")
    signed_out_labels.add("author-2nd-profile")  # 401s after sign-out are the expected redirect
    out = api(page2, "POST", "/auth/logout")
    page2.goto(f"{BASE}/dashboard")
    page2.wait_for_url(re.compile(r"/login"), timeout=20000)
    step("8", "Sign out", "back on the login page; session ended", out["status"] == 200 and "/login" in page2.url, page2.url, shot(page2, "12-signed-out"))

    unexpected = [r for r in bad_responses if not EXPECTED_DENIALS.search(r.split(" ", 3)[-1])]
    # "Failed to load resource" console lines mirror the responses checked above; anything else is a real error.
    real_console = [m for m in console_errors if "Failed to load resource" not in m]
    step("9", "Console and network log", "no console errors; only expected 401/403/404/409 (and the known billing 501)", not real_console and not unexpected,
         json.dumps({"console": real_console[:5], "unexpected": unexpected[:10], "expected": len(bad_responses) - len(unexpected), "after_sign_out": len(signed_out)}))
    browser.close()

(HERE / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
failed = [r for r in results if r["result"] != "pass"]
print(f"{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)

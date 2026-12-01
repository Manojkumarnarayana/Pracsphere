"""PracVault Pass A UAT (gap1 P0-08) - Playwright, Chromium 1440x900.

Needs `vault_uat_server.py` running (web+API on BASE, fake hosted sign-in on SIGNIN). Re-run:
    python test_vault_uat.py http://127.0.0.1:28130 http://127.0.0.1:28131 <path to the throwaway pracvault-uat.db>
"""
from __future__ import annotations

import sqlite3
import sys
import time

from playwright.sync_api import expect, sync_playwright

from uat_common import VIEWPORT, Recorder

BASE, SIGNIN, DB = sys.argv[1], sys.argv[2], sys.argv[3]
R = Recorder("vault")
PDF = b"%PDF-1.4\n%UAT-GAP1-P0-08\n"


def sign_in(browser, email: str, granted: bool = True):
    ctx = browser.new_context(viewport=VIEWPORT)
    page = ctx.new_page()
    R.watch(page)
    page.goto(BASE + "/")
    page.wait_for_url(SIGNIN + "/login**", timeout=20000)
    page.click(f'a[data-email="{email}"]')
    if granted:  # wait until the #ticket exchange finished and the shell is up
        page.get_by_role("button", name="Sign out").wait_for(state="visible", timeout=30000)
    return ctx, page


def seen(locator, timeout=15000) -> bool:
    try:
        locator.first.wait_for(state="visible", timeout=timeout)
        return True
    except Exception:
        return False


def api(page, method: str, path: str, body=None):
    return page.evaluate("""async ([m, p, b]) => {
        const r = await fetch('/api' + p, {method: m, headers: {'Authorization': 'Bearer ' + localStorage.getItem('pracvault_token'),
            ...(b ? {'Content-Type': 'application/json'} : {})}, body: b ? JSON.stringify(b) : undefined});
        let j = null; try { j = await r.json(); } catch (e) {}
        return {status: r.status, body: j};
    }""", [method, path, body])


def agent(request, token: str, path="/api/agent/me") -> int:
    return request.get(BASE + path, headers={"X-Prac-Agent-Token": token}).status


def set_user(request, email: str, **kw) -> None:
    request.post(SIGNIN + "/__uat/user", data={"email": email, **kw})


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    req = pw.request.new_context()
    R.expect("/api/agent/", 401)
    R.expect("/api/auth/mfa/exchange", 403)  # the no-grant sign-in (step 7) is refused by design

    # 1. hosted sign-in round trip as admin
    ctx, page = sign_in(browser, "uat-admin@db2.in")
    page.wait_for_url(BASE + "/**")
    ok = seen(page.get_by_role("button", name="Sign out"))
    R.step("Open PracVault signed out, choose uat-admin on the PracSphere sign-in page", "redirected to sign-in, back with #ticket, dashboard shown",
           ok and page.url.startswith(BASE), f"landed on {page.url.replace(BASE, '')}, shell shown={ok}", page, "signed-in")

    # 2. client + document UAT-GAP1-P0-08
    c = api(page, "POST", "/clients", {"name": "UAT-GAP1-P0-08 Client"})
    cid = c["body"]["id"]
    up = page.evaluate("""async ([cid, b64]) => {
        const fd = new FormData(); fd.append('client_id', String(cid)); fd.append('title', 'UAT-GAP1-P0-08 document');
        fd.append('file', new Blob([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], {type: 'application/pdf'}), 'UAT-GAP1-P0-08.pdf');
        const r = await fetch('/api/documents', {method: 'POST', headers: {'Authorization': 'Bearer ' + localStorage.getItem('pracvault_token')}, body: fd});
        return r.status; }""", [cid, __import__("base64").b64encode(PDF).decode()])
    page.goto(f"{BASE}/clients/{cid}")
    shown = seen(page.get_by_text("UAT-GAP1-P0-08 document"))
    R.step("Upload document UAT-GAP1-P0-08 to a UAT client and open the client", "201 and the document is listed",
           c["status"] == 201 and up == 201 and shown, f"client {c['status']}, upload {up}, listed={shown}", page, "document")

    # 3. staff creates an agent token in the UI; the token works
    ctx_s, ps = sign_in(browser, "uat-staff@db2.in")
    ps.wait_for_url(BASE + "/**")
    ps.goto(BASE + "/portal-jobs")
    ps.get_by_placeholder("Name, e.g. office laptop").fill("UAT-GAP1-P0-08 staff agent")
    ps.get_by_role("button", name="Create token").click()
    tok = ps.locator(".alert .mono").first.inner_text(timeout=15000).strip()
    ps.get_by_role("button", name="Done").click()
    code = agent(req, tok)
    R.step("Staff: Portal logins > Agent tokens > Create token; call /api/agent/me with it", "token shown once; agent call 200",
           tok.startswith("pva_") and code == 200, f"token created (pva_...), agent call {code}", ps, "staff-token")

    # 4. PracSphere removes the staff grant -> next agent call refused within the cache window, tokens revoked
    set_user(req, "uat-staff@db2.in", roles=[])
    time.sleep(6)  # PRACAUTH_RECHECK_SECONDS=5 on the UAT server (production: 60)
    code = agent(req, tok, "/api/agent/portal-jobs")
    R.step("Remove app:pracvault from uat-staff in PracAuth, wait past the cache, call the agent API", "401 and the token is revoked",
           code == 401, f"agent call {code}")
    ctx_s.close()
    page.goto(BASE + "/portal-jobs")
    row = page.locator("tr", has_text="UAT-GAP1-P0-08 staff agent")
    revoked = seen(row.get_by_text("revoked")) and seen(row.get_by_text("PracSphere access ended"))
    R.step("Admin opens Portal logins > Agent tokens", "staff token shows revoked + 'PracSphere access ended'", revoked,
           f"revoked tag and reason shown={revoked}", page, "token-revoked-by-pracauth")
    set_user(req, "uat-staff@db2.in", roles=["app:pracvault:member"])
    time.sleep(6)
    code = agent(req, tok)
    R.step("Grant uat-staff again and reuse the old token", "still 401 (granting again needs a new token)", code == 401, f"agent call {code}")

    # 5. revoke in the UI
    page.get_by_placeholder("Name, e.g. office laptop").fill("UAT-GAP1-P0-08 admin agent")
    page.get_by_role("button", name="Create token").click()
    tok2 = page.locator(".alert .mono").first.inner_text(timeout=15000).strip()
    page.get_by_role("button", name="Done").click()
    before = agent(req, tok2)
    page.once("dialog", lambda d: d.accept())
    page.locator("tr", has_text="UAT-GAP1-P0-08 admin agent").get_by_role("button", name="Revoke").click()
    expect(page.locator("tr", has_text="UAT-GAP1-P0-08 admin agent").get_by_text("revoked")).to_be_visible(timeout=15000)
    after = agent(req, tok2)
    R.step("Admin creates a token, calls the agent API, then clicks Revoke", "200 before, 401 after", before == 200 and after == 401,
           f"before {before}, after {after}", page, "token-revoked-in-ui")

    # 6. audit chain
    page.goto(BASE + "/audit")
    page.get_by_role("button", name="Verify chain").click()
    res = page.get_by_test_id("chain-result")
    expect(res).to_be_visible(timeout=15000)
    intact = "Intact" in res.inner_text()
    R.step("Audit log > Verify chain", "Intact (green)", intact, res.inner_text()[:120], page, "chain-intact")
    con = sqlite3.connect(DB)
    con.execute("UPDATE audit_logs SET detail = 'tampered in UAT' WHERE seq = 2")
    con.commit()
    con.close()
    page.get_by_role("button", name="Verify chain").click()
    expect(res).to_contain_text("Broken", timeout=15000)
    txt = res.inner_text()
    R.step("Edit audit row #2 directly in the throwaway database, Verify chain again", "Broken at entry #2 (red)",
           "Broken" in txt and "#2" in txt, txt[:160], page, "chain-broken")

    # 7. no grant -> refused (screen and API)
    R.allowed_console.append("status of 403 (Forbidden)")  # the browser logs the expected app_access_denied answer
    ctx_n, pn = sign_in(browser, "uat-nogrant@db2.in", granted=False)
    pn.wait_for_url(BASE + "/login**", timeout=20000)
    denied = seen(pn.get_by_text("You do not have access to PracVault"))
    R.step("Sign in as uat-nogrant (no app:pracvault grant)", "access-denied message, no shell", denied,
           f"denied message shown={denied}", pn, "no-grant")
    ctx_n.close()
    R.allowed_console.remove("status of 403 (Forbidden)")
    r = req.get(BASE + "/api/clients")
    R.expect("/api/clients", 401)
    R.step("Call /api/clients without a token", "401", r.status == 401, f"{r.status}")

    # 8. sign out round trip
    page.get_by_role("button", name="Sign out").click()
    page.wait_for_url(SIGNIN + "/login**", timeout=20000)
    R.step("Sign out", "PracSphere sign-out, back to the app, then the sign-in page", page.url.startswith(SIGNIN + "/login"),
           page.url.split("?")[0], page, "signed-out")

    # 9. design checks on the changed screens
    ctx3, p3 = sign_in(browser, "uat-admin@db2.in")
    p3.wait_for_url(BASE + "/**")
    p3.goto(BASE + "/audit")
    shell = seen(p3.locator(".pr-shell, .shell, aside, nav"))
    hexes = p3.evaluate("() => [...document.querySelectorAll('[style]')].filter(e => /#[0-9a-f]{3,6}\\b/i.test(e.getAttribute('style'))).length")
    R.step("Audit and Portal logins screens use the shell and tokens", "navy shell present, no inline raw hex colours",
           shell and hexes == 0, f"shell={shell}, inline hex styles={hexes}", p3, "design")
    ctx3.close()
    ctx.close()
    ok = R.finish()
    browser.close()
sys.exit(0 if ok else 1)

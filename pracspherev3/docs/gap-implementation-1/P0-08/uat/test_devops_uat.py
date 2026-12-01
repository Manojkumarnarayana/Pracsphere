"""PracDevOps Pass A UAT (gap1 P0-08) - Playwright, Chromium 1440x900, against devops_uat_server.py whose REPO_ROOT holds
only the UAT compose copies (gap1p008-pracvault, gap1p008-pracsync). Re-run:
    python test_devops_uat.py http://127.0.0.1:28940 http://127.0.0.1:28941
"""
from __future__ import annotations

import sys
import time

from playwright.sync_api import sync_playwright

from uat_common import VIEWPORT, Recorder

BASE, SIGNIN = sys.argv[1], sys.argv[2]
R = Recorder("devops")


def seen(locator, timeout=20000) -> bool:
    try:
        locator.first.wait_for(state="visible", timeout=timeout)
        return True
    except Exception:
        return False


def sign_in(browser, email: str, granted=True):
    ctx = browser.new_context(viewport=VIEWPORT)
    page = ctx.new_page()
    R.watch(page)
    page.goto(BASE + "/")
    page.wait_for_url(SIGNIN + "/login**", timeout=30000)
    page.click(f'a[data-email="{email}"]')
    if granted:
        page.wait_for_url(lambda u: u.startswith(BASE) and "/login" not in u, timeout=30000)
    return ctx, page


def api(page, method, path):
    return page.evaluate("""async ([m, p]) => {
        const keys = Object.keys(localStorage); const k = keys.find(x => /token/i.test(x) && !/refresh/i.test(x));
        const r = await fetch('/api' + p, {method: m, headers: {'Authorization': 'Bearer ' + localStorage.getItem(k)}});
        let j = null; try { j = await r.json(); } catch (e) {}
        return {status: r.status, body: j}; }""", [method, path])


def wait_job(page, jid, timeout=600):
    end = time.time() + timeout
    while time.time() < end:
        j = api(page, "GET", f"/ops/jobs/{jid}")["body"]
        if j and j.get("status") not in ("queued", "running"):
            return j
        time.sleep(3)
    return {"status": "timeout"}


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx, page = sign_in(browser, "uat-admin@db2.in")
    R.step("Open PracDevOps, sign in through the (fake) PracSphere sign-in as an admin", "console shell", page.url.startswith(BASE),
           page.url.replace(BASE, ""), page, "signed-in")

    page.goto(BASE + "/backups")
    card = page.get_by_test_id("backup-coverage")
    ok = seen(card) and seen(card.locator("tr", has_text="PracVault")) and seen(card.locator("tr", has_text="PracSync"))
    vt = card.locator("tr", has_text="PracVault").first.inner_text() if ok else ""
    st = card.locator("tr", has_text="PracSync").first.inner_text() if ok else ""
    R.step("Backups > Backup coverage", "PracVault: sqlite + storage; PracSync: postgres + evidence + data",
           ok and "sqlite" in vt and "storage" in vt and "postgres" in st and "evidence" in st and "data" in st,
           f"PracVault: {vt!r}; PracSync: {st!r}".replace("\n", " ").replace("\t", " "), page, "coverage")

    for stack, expect_services in (("PracVault", {"api:sqlite", "api:storage"}), ("PracSync", {"postgres", "app:evidence", "app:data"})):
        r = api(page, "POST", f"/ops/stacks/{stack}/backup")
        job = wait_job(page, r["body"]["id"]) if r["status"] == 202 else {"status": f"HTTP {r['status']}"}
        items = api(page, "GET", f"/ops/backups?stack={stack}")["body"]["items"]
        got = {b["service"] for b in items}
        verified = all(b["verified_ok"] for b in items)
        R.step(f"Back up {stack} (UAT stack gap1p008-{stack.lower()})", f"job ok; items {sorted(expect_services)} verified",
               job["status"] == "ok" and expect_services <= got and verified, f"job {job['status']}; items {sorted(got)}; verified={verified}")
    page.goto(BASE + "/backups")
    seen(page.get_by_text("api:sqlite"))
    R.step("Backups list after the runs", "file backups listed with checks; Restore disabled for them",
           page.locator("tr", has_text="api:sqlite").get_by_role("button", name="Restore").first.is_disabled(),
           "Restore disabled on file backups", page, "backups-list")

    R.expect("/restore", 409, console="status of 409 (Conflict)")  # the refusal is the point of this step
    fid = next(b["id"] for b in api(page, "GET", "/ops/backups?stack=PracVault")["body"]["items"] if b["service"] == "api:sqlite")
    rr = page.evaluate("""async ([id]) => { const keys = Object.keys(localStorage); const k = keys.find(x => /token/i.test(x) && !/refresh/i.test(x));
        const r = await fetch('/api/ops/backups/' + id + '/restore', {method: 'POST', headers: {'Authorization': 'Bearer ' + localStorage.getItem(k),
            'Content-Type': 'application/json'}, body: JSON.stringify({confirm: 'PracVault'})}); return r.status; }""", [fid])
    R.step("POST restore on a file backup", "409 manual_restore", rr == 409, f"{rr}")

    ctx2, p2 = sign_in(browser, "uat-viewer@db2.in")
    R.expect("/backup", 403)
    R.allowed_console.append("status of 403 (Forbidden)")
    code = api(p2, "POST", "/ops/stacks/PracVault/backup")["status"]
    cov = api(p2, "GET", "/ops/backups/coverage")["status"]
    R.step("Viewer: read coverage, try a backup", "coverage 200, backup 403", cov == 200 and code == 403, f"coverage {cov}, backup {code}")
    ctx2.close()

    ctx3, p3 = sign_in(browser, "uat-nogrant@db2.in", granted=False)
    R.expect("/api/auth/exchange", 403)
    p3.wait_for_timeout(4000)
    denied = "/login" in p3.url
    R.step("Sign in without an app:pracdevops grant", "refused, stays on the login page", denied, p3.url.replace(BASE, ""), p3, "no-grant")
    ctx3.close()
    ctx.close()
    ok = R.finish()
    browser.close()
sys.exit(0 if ok else 1)

r"""gap1 P1-09 UAT (Playwright, Chromium 1440x900): PracHub Governance console with two retention apps.

Pass A runs against the local throwaway stack: fake_pracauth.py (48490), PracHub API (48410) + Vite (48411) on a
throwaway SQLite DB seeded by seed_hub.py, PracIPR (48420, deletion enabled on its throwaway DB) and PracLicenses (48430,
deletion left off) seeded by seed_app.py. Every request to a host other than 127.0.0.1 is aborted.

Environment:
  UAT_WEB    web origin (default http://127.0.0.1:48411)
  UAT_AUTH   fake PracAuth origin (default http://127.0.0.1:48490)
  UAT_KEYS   path to the keys JSON written by seed_hub.py (git-ignored scratch file)
  UAT_STOP   command run between the "all green" and "red" contract checks to stop PracLicenses
Writes results.json and screenshots/ next to this file. Exit code 0 only when every step passed.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from playwright.sync_api import Page, expect, sync_playwright

HERE = Path(__file__).resolve().parent
expect.set_options(timeout=30_000)  # this host is slow; each dry run calls every app in turn
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
WEB = os.environ.get("UAT_WEB", "http://127.0.0.1:48411").rstrip("/")
AUTH = os.environ.get("UAT_AUTH", "http://127.0.0.1:48490").rstrip("/")
KEYS = json.loads(Path(os.environ["UAT_KEYS"]).read_text(encoding="utf-8"))
TAG = "UAT-GAP1-P1-09"
HELD, FREE = f"{TAG} Client", f"{TAG} Other Client"
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
state: dict = {"expect_denials": True}  # 403/409 on /api/governance/ are the refusals this script provokes
# expected refusals: the viewer and the other-app user probing governance, and the self-review / self-approval checks
EXPECTED = [r"/api/governance/"]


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
                    pg.keyboard.press("Escape")
                except Exception:  # noqa: BLE001
                    pass
        entry["screenshot"] = f"uat/screenshots/{shot.name}" if shot.exists() else None
        results.append(entry)
        print(f"[{entry['result']}] {entry['step']:02d} {name}: {entry['actual']}")
        return fn
    return wrap


def api_token(who: str) -> str:
    r = httpx.get(f"{AUTH}/login", params={"return_to": WEB + "/", "as": who}, follow_redirects=False, timeout=60)
    ticket = parse_qs(urlparse(r.headers["location"]).fragment)["ticket"][0]
    x = httpx.post(f"{WEB}/api/auth/exchange", json={"ticket": ticket}, timeout=60)
    x.raise_for_status()
    return x.json()["access_token"]


def api(tok: str, method: str, path: str, **kw) -> httpx.Response:
    return httpx.request(method, f"{WEB}/api{path}", headers={"Authorization": f"Bearer {tok}"}, timeout=60, **kw)


def new_page(browser, label: str) -> Page:  # noqa: ANN001
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost")
              else route.abort())
    page = ctx.new_page()
    page.set_default_timeout(20000)
    page.on("pageerror", lambda e: console_errors.append(f"{label} pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and not re.search(r"status of 40[139]", m.text)
            and console_errors.append(f"{label} console: {m.text}"))

    def resp(r):  # noqa: ANN001
        if r.status >= 400 and "/api/" in r.url:
            if r.status in (403, 409) and any(re.search(p, r.url) for p in EXPECTED) and state.get("expect_denials"):
                return
            if r.status == 401 and "/api/auth/" in r.url:
                return
            bad_responses.append(f"{label} {r.status} {r.request.method} {r.url}")
    page.on("response", resp)
    return page


def sign_in(browser, label: str, name: str) -> Page:  # noqa: ANN001
    page = new_page(browser, label)
    page.goto(WEB + "/")
    page.get_by_text("PracSphere sign-in (UAT FAKE)").wait_for()
    page.get_by_role("link", name=re.compile(name)).click()
    page.get_by_role("heading", name=re.compile("Welcome")).wait_for()
    state["last_page"] = page
    return page


def tab(page: Page, name: str) -> None:
    page.get_by_role("tab", name=name).click()
    page.wait_for_timeout(400)


def pick_party(page: Page, scope, label) -> None:  # noqa: ANN001
    box = scope.get_by_label(label)
    box.click()
    box.fill(state.get("party_query", ""))
    opt = page.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text=state["party_query"]).first
    opt.wait_for()
    opt.click()


def party(page: Page, scope, label, name: str) -> None:  # noqa: ANN001
    state["party_query"] = name
    pick_party(page, scope, label)


def panel(page: Page):  # noqa: ANN201
    return page.get_by_role("tabpanel")


def main() -> int:
    toks = {w: api_token(w) for w in ("uat-admin@uat.test", "uat-admin2@uat.test", "uat-manager@uat.test",
                                       "uat-viewer@uat.test", "uat-otherapp@uat.test")}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        @step("signin-admin", "Sign in as UAT Admin; open Governance from the sidebar",
              "Governance page with stat row and tabs Retention, Legal holds, Deletion requests, Access reviews, Consents, Lineage and contracts, App keys")
        def _(shot):
            p = state["admin"] = sign_in(browser, "admin", "UAT Admin")
            p.get_by_role("menuitem", name="Governance").click()
            p.get_by_role("heading", name="Governance").wait_for()
            for t in ("Retention", "Legal holds", "Deletion requests", "Access reviews", "Consents", "Lineage and contracts", "App keys"):
                expect(p.get_by_role("tab", name=t)).to_be_visible()
            p.screenshot(path=str(shot))

        @step("app-keys", "App keys: add the governance key for pracipr and praclicenses (API URL of each UAT app)",
              "Both rows show the key's last four characters and Enabled; the key itself is never shown")
        def _(shot):
            p = state["admin"]
            tab(p, "App keys")
            for app in ("pracipr", "praclicenses"):
                k = KEYS["apps"][app]
                panel(p).locator("tr", has_text=app).get_by_role("button", name=re.compile("Add|Change")).click()
                dlg = p.get_by_role("dialog")
                dlg.get_by_label(re.compile("^Key")).fill(k["gov_key"])
                dlg.get_by_label(re.compile("^API URL")).fill(k["api"])
                dlg.get_by_role("button", name="Save").click()
                expect(panel(p).locator("tr", has_text=app)).to_contain_text("…" + k["gov_key"][-4:])
            assert KEYS["apps"]["pracipr"]["gov_key"] not in p.content()
            p.screenshot(path=str(shot))

        @step("retention-overview", "Retention tab", "Both apps list their classes with period, cited source tagged Unverified, record and past-period counts; Dry run only")
        def _(shot):
            p = state["admin"]
            tab(p, "Retention")
            row = panel(p).locator("tr", has_text="Trade marks closed or lapsed")
            expect(row).to_contain_text("8 years")
            expect(row).to_contain_text("Unverified")
            expect(panel(p).locator("tr", has_text="Licences ended")).to_be_visible()
            expect(p.get_by_text("Dry run only").first).to_be_visible()
            body = api(toks["uat-admin@uat.test"], "GET", "/governance/retention").json()
            ipr = next(a for a in body["apps"] if a["app_key"] == "pracipr")["data"]
            tm = next(c for c in ipr["classes"] if c["key"] == "trademarks_closed")
            assert (tm["total"], tm["due"], tm["held"]) == (5, 4, 0), tm
            p.screenshot(path=str(shot))
            return f"pracipr trademarks: total {tm['total']}, past period {tm['due']}, held {tm['held']}"

        @step("place-hold", f"Legal holds > Place a hold on party {HELD} (reason, matter reference)",
              "Hold LH-2026-0001 listed as active, covering the party")
        def _(shot):
            p = state["admin"]
            tab(p, "Legal holds")
            p.get_by_role("button", name="Place a hold").click()
            dlg = p.get_by_role("dialog")
            party(p, dlg, re.compile("^Party$"), HELD)
            dlg.get_by_label("Matter, case or notice reference").fill(f"{TAG}-NOTICE-1")
            dlg.get_by_label("Reason").fill(f"{TAG}: notice under appeal, keep every record")
            dlg.get_by_role("button", name="Place hold").click()
            row = p.locator("tr", has_text=f"{TAG}-NOTICE-1")
            expect(row).to_contain_text(HELD)
            expect(row).to_contain_text("LH-")
            p.screenshot(path=str(shot))

        @step("dry-run-held-excluded", "Retention > Dry run for pracipr; open the run", "Held records are excluded: 2 held, 2 deletable; nothing deleted")
        def _(shot):
            p = state["admin"]
            tab(p, "Retention")
            panel(p).get_by_role("button", name="Dry run").first.click()
            run = panel(p).locator("tr", has_text="Retention · dry run").first
            expect(run).to_contain_text("2 deletable, 2 held")
            run.click()
            drawer = p.get_by_role("dialog").first
            expect(drawer.locator("tr", has_text="Trade marks closed")).to_be_visible()
            p.screenshot(path=str(shot))
            p.keyboard.press("Escape")
            body = api(toks["uat-admin@uat.test"], "GET", "/governance/runs?app_key=pracipr").json()["items"][0]
            tm = next(c for c in body["result"]["classes"] if c["key"] == "trademarks_closed")
            assert (tm["due"], tm["held"], tm["deletable"], tm["deleted"]) == (4, 2, 2, 0), tm
            return "trademarks: 4 past period, 2 held, 2 deletable, 0 deleted"

        @step("deletion-request", f"Deletion requests > Log a request for {FREE}; open it; Run dry run",
              "Checklist 2 / 5 done (logged, dry run green); approval locked for the requester with the maker-checker reason; per-app answers listed")
        def _(shot):
            p = state["admin"]
            tab(p, "Deletion requests")
            p.get_by_role("button", name="Log a request").click()
            dlg = p.get_by_role("dialog")
            party(p, dlg, re.compile("^Party"), FREE)
            dlg.get_by_label("How staff refer to the request").fill(f"{TAG} erasure request")
            dlg.get_by_role("button", name="Log request").click()
            p.locator("tr", has_text=f"{TAG} Other Client").first.click()
            d = p.get_by_role("dialog").first
            d.get_by_role("button", name="Run dry run").click()
            expect(d.locator(".pr-tag", has_text="2 / 5 done").first).to_be_visible()
            expect(d.get_by_test_id("dsr-dry_run")).to_have_attribute("data-done", "true")
            expect(d.get_by_test_id("dsr-approved")).to_contain_text("Maker-checker: the requester cannot approve")
            expect(d.locator("tr", has_text="praclicenses")).to_be_visible()
            p.screenshot(path=str(shot))
            state["dsr_id"] = api(toks["uat-admin@uat.test"], "GET", "/governance/requests").json()["items"][0]["id"]
            state["expect_denials"] = True
            r = api(toks["uat-admin@uat.test"], "POST", f"/governance/requests/{state['dsr_id']}/approve", json={"note": "self"})
            assert r.status_code == 409 and r.json()["detail"]["code"] == "maker_checker", r.text
            p.keyboard.press("Escape")
            return "2 / 5 done; requester's approval refused (409 maker_checker)"

        @step("approve-execute", "Sign in as UAT Checker (another admin): approve, then Delete in apps",
              "Approved; pracipr deletes the person's records past retention, praclicenses refuses (deletion switched off): the run shows the refusal and the step stays open")
        def _(shot):
            p = state["checker"] = sign_in(browser, "checker", "UAT Checker")
            p.goto(WEB + "/governance?tab=requests")
            p.locator("tr", has_text=f"{TAG} Other Client").first.click()
            d = p.get_by_role("dialog").first
            d.get_by_role("button", name="Approve").click()
            expect(d.get_by_test_id("dsr-approved")).to_have_attribute("data-done", "true")
            d.get_by_role("button", name="Delete in apps").click()
            expect(p.locator(".ant-message-notice", has_text="Not every app deleted")).to_be_visible()
            expect(d.locator("tr", has_text="purge_disabled")).to_be_visible()
            p.screenshot(path=str(shot))
            req = api(toks["uat-admin2@uat.test"], "GET", f"/governance/requests/{state['dsr_id']}").json()
            ex = [r for r in req["runs"] if not r["dry_run"]]
            ipr = next(r for r in ex if r["app_key"] == "pracipr")
            lic = next(r for r in ex if r["app_key"] == "praclicenses")
            assert ipr["ok"] and ipr["result"]["totals"]["deleted"] == 2, ipr
            assert not lic["ok"] and lic["error"] == "purge_disabled" and req["executed_at"] is None
            # held party's records are still in PracIPR
            ret = api(toks["uat-admin@uat.test"], "GET", "/governance/retention").json()
            tm = next(c for c in next(a for a in ret["apps"] if a["app_key"] == "pracipr")["data"]["classes"] if c["key"] == "trademarks_closed")
            assert (tm["total"], tm["held"]) == (3, 2), tm
            p.keyboard.press("Escape")
            return "pracipr deleted 2 (the other client's closed marks); praclicenses refused (purge_disabled); held party's 2 marks kept"

        @step("access-review", "Access reviews > Start a review; Keep UAT Manager's grant; Remove UAT Other App's pracipr grant with a reason; try own grant",
              "Every grant from PracAuth listed; decisions recorded with the reviewer's name; own grant refused (self review)")
        def _(shot):
            p = state["admin"]
            p.goto(WEB + "/governance?tab=reviews")
            p.get_by_role("button", name="Start a review").click()
            dlg = p.get_by_role("dialog")
            dlg.get_by_label("Title").fill(f"{TAG} quarterly access review")
            dlg.get_by_role("button", name="Start").click()
            p.locator("tr", has_text=f"{TAG} quarterly access review").first.click()
            d = p.get_by_role("dialog").first
            expect(d.locator("tr", has_text="app:pracipr:admin")).to_be_visible()
            expect(d.locator("tr", has_text="platform:admin")).to_be_visible()
            d.locator("tr", has_text="app:prachub:manager").get_by_role("button", name="Keep").click()
            expect(d.locator("tr", has_text="app:prachub:manager")).to_contain_text("Keep")
            d.locator("tr", has_text="app:pracipr:admin").get_by_role("button", name="Remove").click()
            conf = p.locator(".ant-modal-confirm")
            conf.get_by_label("Reason").fill(f"{TAG}: no longer works on IP matters")
            conf.get_by_role("button", name="Flag for removal").click()
            expect(d.locator("tr", has_text="app:pracipr:admin")).to_contain_text("Mark removed")
            d.locator("tr", has_text="uat-admin@uat.test").filter(has_text="app:prachub:admin").get_by_role("button", name="Keep").click()
            expect(p.get_by_text("You cannot review your own access")).to_be_visible()
            p.screenshot(path=str(shot))
            p.keyboard.press("Escape")
            return "grants listed; keep and remove recorded; own grant refused"

        @step("consents", f"Consents > Record consent for {HELD} (compliance_reminders, whatsapp, evidence note); check it; withdraw",
              "Granted row; the consent check answers allowed; after withdrawal the row stays (Withdrawn) and the check answers not allowed")
        def _(shot):
            p = state["admin"]
            p.goto(WEB + "/governance?tab=consents")
            p.get_by_role("button", name="Record consent").click()
            dlg = p.get_by_role("dialog")
            party(p, dlg, re.compile("^Party$"), HELD)
            dlg.get_by_label("Purpose").fill("compliance_reminders")
            dlg.locator(".ant-form-item", has_text="Channel").locator(".ant-select").click()
            p.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text="whatsapp").click()
            dlg.get_by_label("Evidence").fill(f"{TAG}: signed engagement letter")
            dlg.get_by_role("button", name="Record").click()
            row = p.locator("tr", has_text="compliance_reminders")
            expect(row).to_contain_text("Granted")
            q = {"party_id": KEYS["party_held"], "purpose": "compliance_reminders", "channel": "whatsapp"}
            assert api(toks["uat-manager@uat.test"], "GET", "/governance/consents/check", params=q).json()["allowed"] is True
            row.get_by_role("button", name="Withdraw").click()
            expect(row).to_contain_text("Withdrawn")
            assert api(toks["uat-manager@uat.test"], "GET", "/governance/consents/check", params=q).json()["allowed"] is False
            p.screenshot(path=str(shot))

        @step("contracts-green", "Lineage and contracts > Check now", "PracHub, pracipr and praclicenses: manifest, health and retention ok (search not offered); ownership registry listed")
        def _(shot):
            p = state["admin"]
            p.goto(WEB + "/governance?tab=contracts")
            p.get_by_role("button", name="Check now").click()
            expect(p.locator(".ant-message-notice", has_text="Checked")).to_be_visible(timeout=60000)
            for app in ("PracIPR", "PracLicenses"):
                row = p.locator("tr", has_text=app).first
                expect(row).to_contain_text("OK")
                expect(row).not_to_contain_text("fail")
            expect(p.locator("tr", has_text="Party / client")).to_contain_text("prachub")
            p.screenshot(path=str(shot))

        @step("contracts-red", "Stop the PracLicenses API; Check now", "PracLicenses shows Failing with manifest, health and retention fail (unreachable); PracIPR stays OK")
        def _(shot):
            subprocess.run(os.environ["UAT_STOP"], shell=True, check=True, capture_output=True)
            p = state["admin"]
            p.get_by_role("button", name="Check now").click()
            row = p.locator("tr", has_text="PracLicenses").first
            expect(row).to_contain_text("Failing", timeout=60000)
            expect(row).to_contain_text("fail")
            expect(p.locator("tr", has_text="PracIPR").first).to_contain_text("OK")
            p.screenshot(path=str(shot))

        @step("viewer-denied", "Sign in as UAT Viewer (PracHub viewer) and as UAT Other App (no PracHub grant); open /governance; call the API",
              "No Governance in the nav; 403 page; API 403 for both")
        def _(shot):
            v = sign_in(browser, "viewer", "UAT Viewer")
            expect(v.get_by_role("menuitem", name="Governance")).to_have_count(0)
            v.goto(WEB + "/governance")
            expect(v.get_by_text("You need more PracHub access for this page")).to_be_visible()
            v.screenshot(path=str(shot))
            assert api(toks["uat-viewer@uat.test"], "GET", "/governance/summary").status_code == 403
            o = toks["uat-otherapp@uat.test"]
            assert api(o, "GET", "/governance/holds/active", params={"app_key": "pracipr"}).status_code == 403
            assert api(o, "GET", "/governance/lineage").status_code == 403
            return "viewer: nav hidden, 403 page, API 403; other-app user: API 403"

        @step("sign-out", "UAT Admin: avatar menu > Sign out", "Back on the hosted sign-in page")
        def _(shot):
            p = state["admin"]
            p.get_by_text("UAT Admin").last.click()
            p.get_by_text("Sign out").click()
            p.get_by_text("PracSphere sign-in (UAT FAKE)").wait_for()
            p.screenshot(path=str(shot))

        @step("console-and-network", "Collect console errors and API 4xx/5xx over the whole run", "None except the expected denials")
        def _(shot):
            assert not console_errors, console_errors[:5]
            assert not bad_responses, bad_responses[:5]
            return "0 console errors; no unexpected 4xx/5xx"

        browser.close()
    (HERE / "results.json").write_text(json.dumps({"web": WEB, "results": results, "console_errors": console_errors,
                                                   "bad_responses": bad_responses}, indent=2), encoding="utf-8")
    failed = [r for r in results if r["result"] != "pass"]
    print(f"{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

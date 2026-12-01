"""gap1 P1-01 UAT (Playwright, Chromium 1440x900): PracHub service catalogue, engagement, setup checklist, links.

Pass A runs against the local throwaway stack (docker-compose.uat.yml + fake_pracauth.py + PracHub API + Vite). Pass B
can run the same script against hub.db2.in once deployed: Sai signs in himself, only UAT-GAP1-P1-01-* records are made.

Environment:
  UAT_WEB    web origin, e.g. http://127.0.0.1:47531
  UAT_AUTH   fake PracAuth origin (Pass A), e.g. http://127.0.0.1:47590
  UAT_KEY    path to the file holding the simulated pracworkos service key (written by seed_uat.py; git-ignored)

Every request to a host other than 127.0.0.1 is aborted. Writes results.json and screenshots/ next to this file.
Exit code 0 only when every step passed.
"""
from __future__ import annotations

import json
import os
import re
import sys
import traceback
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from playwright.sync_api import Page, expect, sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
WEB = os.environ.get("UAT_WEB", "http://127.0.0.1:47531").rstrip("/")
AUTH = os.environ.get("UAT_AUTH", "http://127.0.0.1:47590").rstrip("/")
KEY = Path(os.environ["UAT_KEY"]).read_text(encoding="utf-8").strip()
TAG = "UAT-GAP1-P1-01"
SVC_CODE = f"{TAG}-ROC"
SVC_NAME = f"{TAG} Annual ROC filing"
PARTY = f"{TAG} Client Pvt Ltd"
TITLE = f"{TAG} Annual compliance 2026-27"
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
state: dict = {}
# expected denials: viewer PATCH, other-app user hitting engagement routes, /api/users probes are not made
EXPECTED = [r"/api/engagements(\?|/|$)", r"/api/engagements/people", r"/api/services"]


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
                    for b in pg.locator(".ant-modal-close:visible, .ant-drawer-close:visible").all():
                        b.click()
                except Exception:  # noqa: BLE001
                    pass
        entry["screenshot"] = f"uat/screenshots/{shot.name}" if shot.exists() else None
        results.append(entry)
        print(f"[{entry['result']}] {entry['step']:02d} {name}: {entry['actual']}")
        return fn
    return wrap


def api_token(who: str) -> str:
    """Pass A: sign a UAT user in through the fake hosted page and exchange the ticket, like the web app does."""
    r = httpx.get(f"{AUTH}/login", params={"return_to": WEB + "/", "as": who}, follow_redirects=False)
    ticket = parse_qs(urlparse(r.headers["location"]).fragment)["ticket"][0]
    x = httpx.post(f"{WEB}/api/auth/exchange", json={"ticket": ticket})
    x.raise_for_status()
    return x.json()["access_token"]


def new_page(browser, label: str) -> Page:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost")
              else route.abort())
    page = ctx.new_page()
    page.on("pageerror", lambda e: console_errors.append(f"{label} pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and not re.search(r"status of 40[13]", m.text)
            and console_errors.append(f"{label} console: {m.text}"))

    def resp(r):  # noqa: ANN001
        if r.status >= 400 and "/api/" in r.url:
            if r.status == 403 and label in ("viewer", "otherapp") and any(re.search(p, r.url) for p in EXPECTED):
                return
            if r.status == 401 and "/api/auth/" in r.url:
                return
            bad_responses.append(f"{label} {r.status} {r.request.method} {r.url}")
    page.on("response", resp)
    return page


def sign_in(browser, label: str, name: str) -> Page:
    page = new_page(browser, label)
    page.goto(WEB + "/")
    page.get_by_text("PracSphere sign-in (UAT FAKE)").wait_for()
    page.get_by_role("link", name=re.compile(name)).click()
    page.get_by_role("heading", name=re.compile("Welcome")).wait_for()
    state["last_page"] = page
    return page


def menu(page: Page, name: str) -> None:
    page.get_by_role("menuitem", name=name).click()


def pick(page: Page, label: str, option: str, scope=None) -> None:  # noqa: ANN001
    page.set_default_timeout(10000)
    s = scope or page
    box = s.get_by_label(label, exact=True)
    box.click()
    page.wait_for_timeout(300)
    opt = page.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text=option)
    if opt.count() == 0:  # virtual list: the option is not rendered yet; type to filter (searchable selects)
        page.keyboard.type(option)
        page.wait_for_timeout(300)
    if opt.count() == 0:  # not searchable: scroll the list with the keyboard until it shows
        for _ in range(30):
            page.keyboard.press("ArrowDown")
            if opt.count():
                break
    opt.first.click()


def prog(page: Page):
    return page.locator(".pr-card", has=page.get_by_role("heading", name="Setup checklist")).locator(".pr-tag").first


def progress(page: Page) -> str:
    return prog(page).inner_text()


def main() -> int:
    # people exist in PracHub only after their first sign-in (JIT): sign the reviewer and viewer in once via the API
    tok = {who: api_token(who) for who in ("uat-manager@uat.test", "uat-member@uat.test", "uat-viewer@uat.test",
                                           "uat-otherapp@uat.test")}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        @step("signin-admin", "Open PracHub, pick UAT Admin on the hosted sign-in page", "Lands on Home (Welcome) in the AppShell")
        def _(shot):
            state["admin"] = sign_in(browser, "admin", "UAT Admin")
            p = state["admin"]
            expect(p.get_by_role("menuitem", name="Engagements")).to_be_visible()
            expect(p.get_by_role("menuitem", name="Services")).to_be_visible()
            p.screenshot(path=str(shot))

        @step("create-service", f"Services > New service: {SVC_NAME}, owning app pracroc, annual, fee 15000",
              "Row shows the code, pracroc, Annual, INR 15,000.00 and an Active tag")
        def _(shot):
            p = state["admin"]
            menu(p, "Services")
            p.get_by_role("heading", name="Services").wait_for()
            p.get_by_role("button", name="New service").click()
            dlg = p.get_by_role("dialog")
            dlg.get_by_label("Code", exact=True).fill(SVC_CODE)
            dlg.get_by_label("Name", exact=True).fill(SVC_NAME)
            pick(p, "Owning app", "pracroc", dlg)
            dlg.get_by_label("Checklist template", exact=True).fill("annual_filing")
            pick(p, "Recurrence", "Annual", dlg)
            dlg.get_by_label("Default fee (INR)", exact=True).fill("15000")
            dlg.get_by_role("button", name="Save").click()
            p.get_by_text("Service added").wait_for()
            row = p.locator("tr", has_text=SVC_CODE)
            expect(row).to_contain_text("pracroc")
            expect(row).to_contain_text("15,000.00")
            expect(row.locator(".pr-tag")).to_have_text("Active")
            p.screenshot(path=str(shot))

        @step("create-party", f"Parties > New party: company, private limited, {PARTY}", "Party detail opens with an Engagements tab")
        def _(shot):
            p = state["admin"]
            menu(p, "Parties")
            p.get_by_role("heading", name="Parties").wait_for()
            p.get_by_role("button", name="New party").click()
            d = p.locator(".ant-drawer")
            pick(p, "Type", "Company", d)
            pick(p, "Sub-type", "Private Limited", d)
            d.get_by_label("Legal name", exact=True).fill(PARTY)
            if d.get_by_role("button", name="Remove identifier").count():
                d.get_by_role("button", name="Remove identifier").first.click()
            d.get_by_role("button", name="Create").click()
            p.get_by_role("heading", name=PARTY).wait_for()
            state["party_url"] = p.url
            expect(p.get_by_role("tab", name="Engagements")).to_be_visible()
            p.screenshot(path=str(shot))

        p_member = None

        @step("create-engagement", "Sign in as UAT Preparer (member); Engagements > New engagement for the party with the service, "
              "retainer, fee 60000, owner UAT Preparer, reviewer UAT Reviewer",
              "Workspace opens: ENG reference, Draft tag, setup checklist 0 / 5 done, five items, Linked work empty")
        def _(shot):
            nonlocal p_member
            p_member = sign_in(browser, "member", "UAT Preparer")
            p = p_member
            menu(p, "Engagements")
            p.get_by_role("heading", name="Engagements").wait_for()
            p.get_by_role("button", name="New engagement").click()
            dlg = p.get_by_role("dialog")
            dlg.get_by_label("Client", exact=True).click()
            p.keyboard.type(TAG)
            p.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text=PARTY).first.click()
            dlg.get_by_label("Title", exact=True).fill(TITLE)
            dlg.get_by_label("Services", exact=True).click()
            p.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text=SVC_CODE).first.click()
            p.keyboard.press("Escape")
            pick(p, "Billing mode", "Retainer", dlg)
            dlg.get_by_label("Fee (INR)", exact=True).fill("60000")
            pick(p, "Owner", "UAT Preparer", dlg)
            pick(p, "Reviewer", "UAT Reviewer", dlg)
            dlg.get_by_role("button", name="Create").click()
            p.get_by_role("heading", name="Setup checklist").wait_for()
            state["eng_url"] = p.url
            state["eng_id"] = p.url.rstrip("/").split("/")[-1]
            expect(prog(p)).to_have_text("0 / 5 done")
            assert p.locator("[data-testid^=check-]").count() == 5
            expect(p.get_by_text("Draft").first).to_be_visible()
            p.screenshot(path=str(shot))
            return f"engagement {state['eng_id']} created, 0 / 5 done"

        @step("tick-any-order", "Tick 'Owner assigned' first, then 'Fee agreed'; look at 'Scope agreed' and 'Client authorisation'",
              "2 / 5 done; ticked items show a green tick and a Done tag; Scope and Client authorisation show their lock reasons")
        def _(shot):
            p = p_member
            p.get_by_role("checkbox", name="Owner assigned").click()
            p.get_by_text("Owner assigned: done").wait_for()
            expect(p.locator("[data-testid=check-owner_assigned]")).to_have_attribute("data-done", "true")
            p.get_by_role("checkbox", name="Fee agreed").click()
            p.get_by_text("Fee agreed: done").wait_for()
            expect(p.locator("[data-testid=check-fee_agreed] .pr-tag")).to_have_text("Done")
            expect(prog(p)).to_have_text("2 / 5 done")
            expect(p.get_by_role("checkbox", name="Scope agreed")).to_be_disabled()
            expect(p.locator("[data-testid=check-scope_agreed]")).to_contain_text("Write the agreed scope first")
            expect(p.locator("[data-testid=check-client_authorisation]")).to_contain_text("PracVault document id")
            expect(p.locator("[data-testid=check-reviewer_approval]")).to_contain_text("Only the reviewer (UAT Reviewer) can approve")
            p.screenshot(path=str(shot))

        @step("add-evidence", "Edit: write the scope and the PracVault authorisation document id; tick Client authorisation, then Scope agreed",
              "4 / 5 done; reviewer approval still locked for the preparer (maker-checker)")
        def _(shot):
            p = p_member
            p.get_by_role("button", name="Edit").click()
            dlg = p.get_by_role("dialog")
            dlg.get_by_label("Scope", exact=True).fill("Annual return and financial statements filing, board and AGM minutes.")
            dlg.get_by_label("Client authorisation (PracVault document id)", exact=True).fill(str(uuid.uuid4()))
            dlg.get_by_role("button", name="Save").click()
            p.get_by_text("Engagement saved").wait_for()
            p.get_by_role("checkbox", name="Client authorisation uploaded").click()
            p.get_by_text("Client authorisation uploaded: done").wait_for()
            p.get_by_role("checkbox", name="Scope agreed").click()
            p.get_by_text("Scope agreed: done").wait_for()
            expect(prog(p)).to_have_text("4 / 5 done")
            expect(p.get_by_role("checkbox", name="Reviewer approval")).to_be_disabled()
            p.screenshot(path=str(shot))

        @step("register-link", "Simulated pracworkos registers job UAT-GAP1-P1-01-JOB-1 with POST /api/engagement-links (service key), twice",
              "First call 201, second call 200 with the same link id")
        def _(shot):
            h = {"X-Prac-Service-Key": KEY}
            body = {"engagement_id": state["eng_id"], "app_key": "pracworkos", "record_type": "job", "record_id": f"{TAG}-JOB-1",
                    "label": f"{TAG} annual filing job", "status": "open"}
            r1 = httpx.post(f"{WEB}/api/engagement-links", headers=h, json=body)
            r2 = httpx.post(f"{WEB}/api/engagement-links", headers=h, json={**body, "status": "in_progress"})
            assert r1.status_code == 201 and r2.status_code == 200, (r1.status_code, r2.status_code, r1.text[:200])
            assert r1.json()["id"] == r2.json()["id"]
            other = httpx.post(f"{WEB}/api/engagement-links", headers=h, json={**body, "app_key": "pracroc"})
            assert other.status_code == 403, other.status_code
            return f"201 then 200 (same id); a pracroc record from the pracworkos key: {other.status_code}"

        @step("reviewer-approves", "Sign in as UAT Reviewer (manager), open the engagement, tick Reviewer approval; open Linked work",
              "5 / 5 done, every item green; Linked work lists the pracworkos job once, status In Progress")
        def _(shot):
            p = sign_in(browser, "reviewer", "UAT Reviewer")
            state["reviewer"] = p
            p.goto(state["eng_url"])
            p.get_by_role("heading", name="Setup checklist").wait_for()
            p.get_by_role("checkbox", name="Reviewer approval").click()
            p.get_by_text("Reviewer approval: done").wait_for()
            expect(prog(p)).to_have_text("5 / 5 done")
            assert p.locator("[data-testid^=check-][data-done=true]").count() == 5
            p.get_by_role("tab", name=re.compile("Linked work")).click()
            panel = p.get_by_role("tabpanel")
            expect(panel.locator("tbody tr", has_text=f"{TAG} annual filing job")).to_have_count(1)
            expect(panel).to_contain_text("In Progress")
            p.screenshot(path=str(shot))

        @step("activity", "Open the Activity tab", "Created, checklist ticks and the link are listed")
        def _(shot):
            p = state["reviewer"]
            p.get_by_role("tab", name="Activity").click()
            panel = p.get_by_role("tabpanel")
            expect(panel).to_contain_text("Reviewer approval: done (5 / 5 done)")
            expect(panel).to_contain_text("Linked pracworkos job")
            expect(panel).to_contain_text("New engagement")
            p.screenshot(path=str(shot))

        @step("viewer-read-only", "Sign in as UAT Viewer, open the engagement; PATCH it through the API",
              "Page opens read-only (checkboxes disabled, no Edit button); API answers 403")
        def _(shot):
            p = sign_in(browser, "viewer", "UAT Viewer")
            p.goto(state["eng_url"])
            p.get_by_role("heading", name="Setup checklist").wait_for()
            expect(p.get_by_role("button", name="Edit")).to_have_count(0)
            expect(p.get_by_role("button", name="Link a record")).to_have_count(0)
            assert p.locator("[data-testid^=check-] input:disabled").count() == 5
            r = httpx.patch(f"{WEB}/api/engagements/{state['eng_id']}", headers={"Authorization": f"Bearer {tok['uat-viewer@uat.test']}"},
                            json={"title": "x"})
            assert r.status_code == 403, r.status_code
            p.screenshot(path=str(shot))
            return "read-only page; API PATCH 403"

        @step("other-app-denied", "Sign in as UAT Other App (only a PracDraftDesk grant); open /engagements; call the API",
              "No Engagements or Services in the nav; page shows 'You need more PracHub access'; API 403 app_access_denied")
        def _(shot):
            p = sign_in(browser, "otherapp", "UAT Other App")
            expect(p.get_by_role("menuitem", name="Engagements")).to_have_count(0)
            p.goto(WEB + "/engagements")
            p.get_by_text("You need more PracHub access for this page").wait_for()
            r = httpx.get(f"{WEB}/api/engagements", headers={"Authorization": f"Bearer {tok['uat-otherapp@uat.test']}"})
            assert r.status_code == 403 and r.json()["detail"]["code"] == "app_access_denied", r.text[:200]
            p.screenshot(path=str(shot))
            return "nav hidden, page 403, API 403 app_access_denied"

        @step("party-engagements-tab", "As UAT Admin open the party, Engagements tab", "The engagement is listed with 5 / 5 done")
        def _(shot):
            p = state["admin"]
            p.goto(state["party_url"])
            p.get_by_role("tab", name="Engagements").click()
            row = p.get_by_role("tabpanel").locator("tbody tr", has_text=TITLE).first
            expect(row).to_contain_text("5 / 5 done")
            p.screenshot(path=str(shot))

        @step("engagements-list", "As UAT Admin open Engagements and search the UAT tag", "One row: client, service code, owner, Retainer, 5 / 5 done")
        def _(shot):
            p = state["admin"]
            menu(p, "Engagements")
            p.get_by_label("Search engagements", exact=True).fill(TAG)
            row = p.locator("tr", has_text=TITLE)
            expect(row).to_contain_text(PARTY)
            expect(row).to_contain_text(SVC_CODE)
            expect(row).to_contain_text("5 / 5 done")
            expect(row).to_contain_text("Retainer")
            p.screenshot(path=str(shot))

        @step("sign-out", "UAT Admin: avatar menu > Sign out", "Back on the hosted sign-in page")
        def _(shot):
            p = state["admin"]
            p.get_by_text("UAT Admin").last.click()
            p.get_by_text("Sign out").click()
            p.get_by_text("PracSphere sign-in (UAT FAKE)").wait_for()
            p.screenshot(path=str(shot))

        @step("console-and-network", "Collect console errors and API 4xx/5xx over the whole run", "None except the expected 403 denials")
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

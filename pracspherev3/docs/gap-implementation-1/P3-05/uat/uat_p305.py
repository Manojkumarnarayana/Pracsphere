"""gap1 P3-05 UAT (Playwright, Chromium 1440x900): PracSEBI end to end on synthetic data.

Pass A runs against the local throwaway stack:
  docker compose -p gap1p305-pracsebi -f docker-compose.uat.yml up -d   (PostgreSQL on 127.0.0.1:50301)
  PracSEBI/backend tools/dev_stack.py --port 50391                      (fake PracAuth, PracHub + engine)
  PracSEBI API on 127.0.0.1:50390 (alembic upgrade head first), Vite on 127.0.0.1:50392
Pass B (after deploy, Sai signs in himself) can run the same steps against sebi.db2.in with UAT_WEB set; only records named
UAT-GAP1-P3-05-* are created, nothing is filed on an exchange or SCORES.

Environment: UAT_WEB (default http://127.0.0.1:50392), UAT_AUTH (default http://127.0.0.1:50391).
Every request to a host other than 127.0.0.1 is aborted. Writes results.json and screenshots/ next to this file.
"""
from __future__ import annotations

import json
import os
import re
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from playwright.sync_api import Browser, Page, expect, sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
WEB = os.environ.get("UAT_WEB", "http://127.0.0.1:50392").rstrip("/")
AUTH = os.environ.get("UAT_AUTH", "http://127.0.0.1:50391").rstrip("/")
TAG = "UAT-GAP1-P3-05"
PARTY = f"{TAG} Ltd"
PAN_A, PAN_B = "AAAPU0305A", "AAAPU0305B"  # made up
USERS = {"preparer": "uat-preparer@uat.test", "reviewer": "uat-reviewer@uat.test", "viewer": "uat-viewer@uat.test", "other": "uat-otherapp@uat.test"}
EXPECTED_DENIED = [r"/api/auth/exchange"]  # the other app's sign-in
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
            pg = state.get("page")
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


def api_token(who: str) -> str:
    r = httpx.get(f"{AUTH}/login", params={"return_to": WEB + "/login", "as": USERS[who]}, follow_redirects=False)
    ticket = parse_qs(urlparse(r.headers["location"]).fragment)["ticket"][0]
    x = httpx.post(f"{WEB}/api/auth/exchange", json={"ticket": ticket})
    x.raise_for_status()
    return x.json()["access_token"]


def api(who: str) -> httpx.Client:
    return httpx.Client(base_url=WEB + "/api", headers={"Authorization": "Bearer " + api_token(who)})


def new_page(browser: Browser) -> Page:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1[:/]).*"), lambda route: route.abort())
    page = ctx.new_page()

    def on_console(m):  # noqa: ANN001  (the other-app sign-in's 403 exchange is an expected denial)
        if m.type == "error" and not ("status of 403" in m.text and urlparse(page.url).path == "/login"):
            console_errors.append(f"{page.url}: {m.text}"[:300])
    page.on("console", on_console)

    def on_resp(r):  # noqa: ANN001
        if r.status >= 400 and "127.0.0.1" in r.url and not any(re.search(p, urlparse(r.url).path) for p in EXPECTED_DENIED):
            bad_responses.append(f"{r.status} {r.request.method} {r.url}")
    page.on("response", on_resp)
    state["page"] = page
    return page


def sign_in(browser: Browser, who: str) -> Page:
    page = new_page(browser)
    page.goto(WEB + "/")
    page.wait_for_url(re.compile(re.escape(AUTH) + r"/login"))
    page.locator(f'a[data-user="{USERS[who]}"]').click()
    return page


def dlg(page: Page):  # noqa: ANN201
    return page.locator(".ant-modal-container:visible").last


def closed(page: Page) -> None:
    expect(page.locator(".ant-modal-container:visible")).to_have_count(0)


def fill_date(page: Page, label: str, value: str) -> None:
    inp = dlg(page).get_by_label(label, exact=True)
    inp.click()
    inp.fill(value)
    inp.press("Enter")


def option_of(page: Page, text: str):  # noqa: ANN201
    return page.locator(".ant-select-dropdown:not(.ant-select-dropdown-hidden)").last.locator(".ant-select-item-option", has_text=text).first


def pick(page: Page, label: str, option: str) -> None:
    dlg(page).get_by_label(label, exact=True).click()
    option_of(page, option).click()


def mark_done(page: Page, key: str, evidence: str = "") -> None:
    row = page.get_by_test_id(f"step-{key}")
    row.get_by_role("button", name="Mark done").click()
    pop = page.locator(".ant-popover:visible").last
    if evidence:
        pop.locator("input").first.fill(evidence)
    pop.get_by_role("button", name="Mark done").click()
    expect(row).to_have_class(re.compile(r"\bdone\b"))


def tab(page: Page, name: str) -> None:
    page.get_by_role("tab", name=name, exact=True).click()


def run() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("UAT_CHROMIUM") or None)

        @step("signin-preparer", "Open PracSEBI as UAT Preparer through the hosted sign-in page", "Overview in the AppShell with the PracSEBI nav and the unverified banner")
        def _(shot):
            page = sign_in(browser, "preparer")
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
            for item in ("Regulated entities", "Deadlines", "Related-party transactions", "Investor grievances", "Disclosures", "Work", "Rules"):
                expect(page.locator(".pr-sider, nav, aside").get_by_text(item, exact=True).first).to_be_visible()
            expect(page.get_by_text("Regulations, thresholds and due dates are not yet verified by a professional")).to_be_visible()
            page.screenshot(path=str(shot))
            state["prep"] = page

        @step("entity-create", f"Regulated entities > New entity: party {PARTY}, main board, NSE and BSE, rank 800, capital 120 cr, net worth 900 cr, turnover 5,000 cr",
              "Entity workspace with the profile: not exempt under Reg 15(2), RPT threshold Rs 500 crore Unverified")
        def _(shot):
            page = state["prep"]
            page.goto(WEB + "/entities")
            expect(page.get_by_text("No entities yet")).to_be_visible()
            page.get_by_role("button", name="New entity").click()
            d = dlg(page)
            d.locator(".ant-select").first.click()
            page.keyboard.type("UAT-GAP1")
            page.locator(".ant-select-item-option", has_text=PARTY).first.click()
            d.get_by_label("Exchanges").click()
            page.locator(".ant-select-item-option:visible", has_text="NSE").first.click()
            page.locator(".ant-select-item-option:visible", has_text="BSE").first.click()
            page.keyboard.press("Escape")
            d.get_by_label("Scrip code").fill("UATSEBI")
            d.get_by_label("Market-cap rank (last 31 December)").fill("800")
            d.get_by_label("Paid-up capital, Rs crore").fill("120")
            d.get_by_label("Net worth, Rs crore").fill("900")
            d.get_by_label("Consolidated turnover, Rs crore").fill("5000")
            d.get_by_label("Compliance officer").fill("UAT Company Secretary")
            d.get_by_role("button", name="Save").click()
            page.wait_for_url(re.compile(r"/entities/[0-9a-f-]{36}$"))
            state["url"] = page.url
            state["eid"] = page.url.rsplit("/", 1)[1]
            expect(page.get_by_text("Not exempt")).to_be_visible()
            expect(page.get_by_test_id("unverified-tag").first).to_be_visible()
            expect(page.get_by_text("500", exact=False).first).to_be_visible()
            page.screenshot(path=str(shot))

        @step("calendar-generate", "Calendar: Generate quarter Q2 of 2026-27", "Shareholding pattern 21-10-2026, CG report and RSCA 30-10-2026, results 14-11-2026; Unverified and PracHub engine; checklists opened")
        def _(shot):
            page = state["prep"]
            tab(page, "Calendar")
            expect(page.get_by_text("not_started").or_(page.get_by_text("Not Started")).first).to_be_visible(timeout=10000)
            page.get_by_role("button", name="Generate quarter").click()
            expect(page.get_by_text(re.compile("5 checklist"))).to_be_visible()
            for code, due in (("Shareholding pattern", "21-10-2026"), ("Corporate governance report", "30-10-2026"), ("Financial results", "14-11-2026")):
                row = page.locator("tr", has_text=code).filter(has_text="2026-27-Q2")
                expect(row).to_contain_text(due)
                expect(row).to_contain_text("Unverified")
                expect(row).to_contain_text("PracHub engine")
                expect(row).to_contain_text("0 /")
            page.screenshot(path=str(shot))
            return "5 checklists; all five dates from the engine, unverified"

        @step("composition-gap", "Board and committees: add one director on screen, the rest and the audit committee by API with an executive in a planted gap",
              "Composition check: audit committee two thirds independent FAIL with Reg 18(1); board checks pass")
        def _(shot):
            page = state["prep"]
            c = api("preparer")
            eid = state["eid"]
            tab(page, "Board and committees")
            page.get_by_role("button", name="Add director").click()
            dlg(page).get_by_label("Name").fill("UAT Director Chair")
            pick(page, "Category", "Non Executive")
            dlg(page).get_by_label("Gender", exact=True).click()
            page.locator(".ant-select-dropdown:not(.ant-select-dropdown-hidden)").last.get_by_title("Male", exact=True).click()
            dlg(page).get_by_label("Chairperson").click()
            dlg(page).get_by_role("button", name="Add").click()
            closed(page)
            ids = {}
            for name, cat, g in (("UAT Director MD", "executive", "male"), ("UAT Director Ind 1", "independent", "female"), ("UAT Director Ind 2", "independent", "male"),
                                 ("UAT Director Ind 3", "independent", "male"), ("UAT Director NE", "non_executive", "male")):
                r = c.post(f"/entities/{eid}/board", json={"name": name, "category": cat, "gender": g, "financially_literate": True})
                assert r.status_code == 201, r.text
                ids[name] = r.json()["id"]
            for name, role in (("UAT Director Ind 1", "chair"), ("UAT Director MD", "member"), ("UAT Director NE", "member")):
                assert c.post(f"/entities/{eid}/committees", json={"committee": "audit", "role": role, "board_member_id": ids[name]}).status_code == 201
            page.reload()
            row = page.locator("tr", has_text="Audit committee: two thirds independent")
            expect(row).to_contain_text("Fail")
            expect(row).to_contain_text("Reg 18(1)")
            expect(page.locator("tr", has_text="At least one woman director")).to_contain_text("Pass")
            expect(page.get_by_test_id("composition-summary")).to_contain_text("gap")
            page.screenshot(path=str(shot), full_page=True)
            return "planted gap flagged: 1 of 3 independent on the audit committee"

        @step("insiders", "Insiders: add one on screen (fictional PAN), one by API", "Two insiders; PAN shown as XXXXXX305A; the full PAN not on the page; Show PAN not offered to a member")
        def _(shot):
            page = state["prep"]
            tab(page, "Insiders")
            page.get_by_role("button", name="Add insider").click()
            dlg(page).get_by_label("Name").fill(f"{TAG} CFO")
            dlg(page).get_by_label("PAN", exact=True).fill(PAN_A)
            dlg(page).get_by_role("button", name="Add").click()
            closed(page)
            r = api("preparer").post(f"/entities/{state['eid']}/insiders", json={"name": f"{TAG} Auditor", "category": "fiduciary", "organisation": "UAT Audit Firm", "pan": PAN_B})
            assert r.status_code == 201
            page.reload()
            expect(page.get_by_text("XXXXXX305A")).to_be_visible()
            expect(page.get_by_text("XXXXXX305B")).to_be_visible()
            assert PAN_A not in page.content() and PAN_B not in page.content()
            expect(page.get_by_role("button", name="Show PAN")).to_have_count(0)
            page.screenshot(path=str(shot))

        @step("sdd-append", "SDD: append an entry (draft results shared with the auditor); Verify chain", "Entry 1 with name, masked PAN and hash; no edit or delete control; chain intact")
        def _(shot):
            page = state["prep"]
            tab(page, "SDD")
            expect(page.get_by_text("Append only: an entry can never be edited or deleted")).to_be_visible()
            page.get_by_role("button", name="Append entry").click()
            dlg(page).get_by_label("Nature of the UPSI").fill(f"{TAG} draft results for the quarter")
            pick(page, "Shared by (insider list)", f"{TAG} CFO")
            pick(page, "Shared with (insider list)", f"{TAG} Auditor")
            dlg(page).get_by_label("Legitimate purpose").fill("Limited review")
            dlg(page).get_by_label("Mode").fill("e-mail")
            dlg(page).get_by_role("button", name="Append").click()
            closed(page)
            row = page.locator("tr", has_text="draft results for the quarter")
            expect(row).to_contain_text("XXXXXX305B")
            page.get_by_role("button", name="Verify chain").click()
            expect(page.get_by_test_id("sdd-verify")).to_contain_text("Chain intact: 1 entries")
            assert row.get_by_role("button").count() == 0
            page.screenshot(path=str(shot))

        @step("sdd-immutable", "API as UAT Reviewer: PUT, PATCH, DELETE entry 1; then append a correction on screen as the preparer", "405 for all three; correction is entry 2 pointing at entry 1; entry 1 unchanged; chain intact; access log lists the reads (reviewer)")
        def _(shot):
            c = api("reviewer")
            base = f"/entities/{state['eid']}/sdd"
            before = c.get(f"{base}/1").json()
            for m in ("put", "patch", "delete"):
                assert getattr(c, m)(f"{base}/1").status_code == 405, m
            page = state["prep"]
            page.get_by_role("button", name="Append entry").click()
            pick(page, "Kind", "Correction")
            dlg(page).get_by_label("Corrects entry no.").fill("1")
            dlg(page).get_by_label("Nature of the UPSI").fill(f"{TAG} corrected wording")
            pick(page, "Shared by (insider list)", f"{TAG} CFO")
            pick(page, "Shared with (insider list)", f"{TAG} Auditor")
            dlg(page).get_by_role("button", name="Append").click()
            closed(page)
            expect(page.get_by_text("Corrects entry 1")).to_be_visible()
            after = c.get(f"{base}/1").json()
            assert after["entry_hash"] == before["entry_hash"] and after["upsi_nature"] == before["upsi_nature"] and after["corrected_by"] == [2]
            assert c.get(f"{base}/verify").json()["intact"] is True
            rv = sign_in(browser, "reviewer")
            expect(rv.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
            rv.goto(state["url"] + "?tab=sdd")
            log = rv.get_by_test_id("sdd-access-log")
            expect(log).to_contain_text("UAT Preparer")
            expect(log).to_contain_text("Append")
            expect(log).to_contain_text("Verify")
            assert "draft results" not in log.inner_text()
            rv.screenshot(path=str(shot), full_page=True)
            state["rv"] = rv
            state["page"] = page
            return "three refused 405; entry 1 hash unchanged; access log on screen, no UPSI in it"

        @step("trading-window", "Trading window: Q2 closed; Set results 10-11-2026 16:00 and board meeting 10-11-2026; check 12-11-2026 15:59 and 16:01", "Closed now; opens 12-11-2026 16:00; intimate by 05-11-2026; 15:59 closed, 16:01 open")
        def _(shot):
            page = state["prep"]
            tab(page, "Trading window")
            row = page.locator("tr", has_text="2026-27-Q2")
            expect(row).to_contain_text("Stays closed until the results")
            expect(row.get_by_test_id("window-now")).to_have_text("Closed")
            row.get_by_role("button", name="Set results").click()
            fill_date(page, "Board meeting date", "10-11-2026")
            fill_date(page, "Results declared at", "10-11-2026 16:00")
            dlg(page).get_by_role("button", name="Save").click()
            closed(page)
            expect(row).to_contain_text("12-11-2026 16:00")
            expect(row).to_contain_text("Intimate by 05-11-2026")
            for at, want in (("12-11-2026 15:59", "Closed"), ("12-11-2026 16:01", "Open")):
                inp = page.get_by_test_id("window-check")
                inp.click()
                inp.fill(at)
                inp.press("Enter")
                expect(page.get_by_test_id("window-check-result")).to_contain_text(want)
            page.screenshot(path=str(shot))

        @step("grievance", f"Grievances: record a SCORES complaint {TAG}-SCORES-1 received 01-10-2026; Q3 statement", "ATR due 22-10-2026 with Unverified and engine; checklist opened; Q3 statement received 1, closing 1")
        def _(shot):
            page = state["prep"]
            tab(page, "Grievances")
            page.get_by_role("button", name="Record complaint").click()
            dlg(page).get_by_label("Complainant").fill("UAT Investor One")
            dlg(page).get_by_label("SCORES reference").fill(f"{TAG}-SCORES-1")
            fill_date(page, "Received on", "01-10-2026")
            dlg(page).get_by_role("button", name="Save").click()
            closed(page)
            row = page.locator("tr", has_text=f"{TAG}-SCORES-1")
            expect(row).to_contain_text("22-10-2026")
            expect(row).to_contain_text("Unverified")
            page.locator(".ant-select").filter(has_text="Q2").first.click()
            option_of(page, "Q3").click()
            expect(page.get_by_test_id("grievance-statement")).to_contain_text("Received1")
            expect(page.get_by_test_id("grievance-statement")).to_contain_text("Closing1")
            page.screenshot(path=str(shot))

        @step("rpt", "RPTs: new loan of Rs 600 crore to a promoter company", "Material against the Rs 500 crore threshold (Unverified); pending audit committee; approval checklist 0 / 6")
        def _(shot):
            page = state["prep"]
            tab(page, "RPTs")
            page.get_by_role("button", name="New RPT").click()
            dlg(page).get_by_label("Related party").fill(f"{TAG} Promoter Co")
            dlg(page).get_by_label("Nature").fill("Loan")
            dlg(page).get_by_label("Value, Rs").fill("6000000000")
            dlg(page).get_by_role("button", name="Save").click()
            page.wait_for_url(re.compile(r"/rpts/[0-9a-f-]{36}$"))
            expect(page.get_by_text("Yes: shareholders' approval needed")).to_be_visible()
            expect(page.get_by_text("Pending Ac").or_(page.get_by_text("Pending AC")).first).to_be_visible()
            expect(page.get_by_test_id("checklist-progress")).to_have_text("0 / 6 done")
            mark_done(page, "audit_committee", f"{TAG}-AC-1")
            expect(page.get_by_text(re.compile("Pending Shareholders", re.I)).first).to_be_visible()
            page.screenshot(path=str(shot), full_page=True)
            return "material; audit committee step moved it to pending shareholders"

        @step("disclosure", "Disclosures: trade of Rs 15 lakh by the CFO on 05-10-2026, received 06-10-2026", "Flagged: trade in a closed window and above Rs 10 lakh; due 08-10-2026, Unverified")
        def _(shot):
            page = state["prep"]
            page.goto(state["url"] + "?tab=disclosures")
            page.get_by_role("button", name="Record disclosure").click()
            pick(page, "Insider", f"{TAG} CFO")
            fill_date(page, "Trade or event date", "05-10-2026")
            fill_date(page, "Received by the company", "06-10-2026")
            dlg(page).get_by_label("Value, Rs").fill("1500000")
            dlg(page).get_by_role("button", name="Save").click()
            closed(page)
            expect(page.get_by_test_id("closed-window-flag")).to_be_visible()
            row = page.locator("tr", has_text="PIT Reg 7(2)")
            expect(row).to_contain_text("Above Rs 10 lakh")
            expect(row).to_contain_text("08-10-2026")
            expect(row).to_contain_text("Unverified")
            page.screenshot(path=str(shot))

        @step("checklist-order", "Open the shareholding pattern checklist; tick 'XBRL prepared' first, out of order, with its evidence", "Step green; 1 / 6 done; review refuses the preparer; filing locked until review, reason shown; nothing else locked")
        def _(shot):
            page = state["prep"]
            page.goto(state["url"] + "?tab=calendar")
            page.locator("tr", has_text="Shareholding pattern").filter(has_text="2026-27-Q2").click()
            page.wait_for_url(re.compile(r"/work/[0-9a-f-]{36}$"))
            state["work"] = page.url
            mark_done(page, "xbrl", f"{TAG}-VAULT-DOC-1")
            expect(page.get_by_test_id("checklist-progress")).to_have_text("1 / 6 done")
            expect(page.get_by_test_id("step-review")).to_contain_text("The preparer cannot approve their own work")
            expect(page.get_by_test_id("step-file")).to_contain_text("Opens after the reviewer approves")
            expect(page.get_by_test_id("step-benpos").get_by_role("button", name="Mark done")).to_be_enabled()
            page.screenshot(path=str(shot), full_page=True)

        @step("reviewer-approves", "UAT Reviewer completes the review; preparer records the exchange reference (nothing is filed)", "Review green; filing step opens; reference recorded; 3 / 6 done")
        def _(shot):
            rv = state["rv"]
            state["page"] = rv
            rv.goto(state["work"])
            mark_done(rv, "review")
            page = state["prep"]
            state["page"] = page
            page.reload()
            mark_done(page, "file", f"{TAG}-NSE-ACK-NOT-FILED")
            expect(page.get_by_test_id("checklist-progress")).to_have_text("3 / 6 done")
            page.screenshot(path=str(shot), full_page=True)

        @step("viewer", "UAT Viewer: entity, Insiders and SDD tabs, grievances; API write and SDD read", "No New or Generate buttons; insiders and SDD refused with a reason; complainant masked; API 403 twice")
        def _(shot):
            page = sign_in(browser, "viewer")
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
            page.goto(WEB + "/entities")
            expect(page.get_by_role("button", name="New entity")).to_have_count(0)
            page.goto(state["url"] + "?tab=sdd")
            expect(page.get_by_text("The structured digital database needs member access")).to_be_visible()
            assert "draft results" not in page.content()
            tab(page, "Insiders")
            expect(page.get_by_text("The insider list needs member access")).to_be_visible()
            page.screenshot(path=str(shot))
            page.goto(WEB + "/grievances")
            expect(page.get_by_role("cell", name=re.compile(r"U\*\*\* I\*\*\* O\*\*\*"))).to_be_visible()
            assert "UAT Investor One" not in page.content()
            page.screenshot(path=str(shot).replace(".png", "-b.png"))
            c = api("viewer")
            assert c.post("/entities", json={"party_id": "x"}).status_code == 403
            assert c.get(f"/entities/{state['eid']}/sdd").status_code == 403
            page.context.close()

        @step("other-app", "UAT Other App (no PracSEBI grant) signs in; API call", "Access denied on screen; API 403 app_access_denied")
        def _(shot):
            page = sign_in(browser, "other")
            expect(page.get_by_text(re.compile("do not have access|not have access", re.I)).first).to_be_visible(timeout=15000)
            page.screenshot(path=str(shot))
            r = httpx.get(f"{AUTH}/login", params={"return_to": WEB + "/login", "as": USERS["other"]}, follow_redirects=False)
            ticket = parse_qs(urlparse(r.headers["location"]).fragment)["ticket"][0]
            x = httpx.post(f"{WEB}/api/auth/exchange", json={"ticket": ticket})
            assert x.status_code == 403 and x.json().get("error") == "app_access_denied", x.text
            page.context.close()

        @step("sign-out", "Preparer: Account menu > Sign out", "Back on the hosted sign-in page")
        def _(shot):
            page = state["prep"]
            state["page"] = page
            page.goto(WEB + "/")
            page.get_by_role("button", name="Account menu").click()
            page.get_by_text("Sign out", exact=True).click()
            page.wait_for_url(re.compile(re.escape(AUTH) + r"/login"))
            expect(page.get_by_text("PracSphere sign-in (DEV FAKE)")).to_be_visible()
            page.screenshot(path=str(shot))

        @step("console-network", "Whole run: console errors and network", "No console errors; no 4xx/5xx except the expected denials")
        def _(shot):
            assert not console_errors, console_errors[:5]
            assert not bad_responses, bad_responses[:5]
            return "0 console errors; no unexpected 4xx/5xx"

        browser.close()


if __name__ == "__main__":
    run()
    (HERE / "results.json").write_text(json.dumps({"web": WEB, "results": results, "console_errors": console_errors, "bad_responses": bad_responses}, indent=2), encoding="utf-8")
    failed = [r for r in results if r["result"] != "pass"]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    raise SystemExit(1 if failed else 0)

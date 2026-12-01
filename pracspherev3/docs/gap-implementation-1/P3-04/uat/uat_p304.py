"""gap1 P3-04 UAT (Playwright, Chromium 1440x900): PracIBC end to end on synthetic data.

Pass A runs against the local throwaway stack:
  docker compose -p gap1p304-pracibc -f docker-compose.uat.yml up -d   (PostgreSQL on 127.0.0.1:50201)
  PracIBC/backend tools/dev_stack.py --port 50291                      (fake PracAuth, PracHub + engine, PracDraftDesk)
  PracIBC API on 127.0.0.1:50290 (alembic upgrade head first), Vite on 127.0.0.1:50292
Pass B (after deploy, Sai signs in himself) can run the same steps against ibc.db2.in with UAT_WEB set; only records named
UAT-GAP1-P3-04-* are created, and nothing is filed with IBBI or the NCLT.

Environment: UAT_WEB (default http://127.0.0.1:50292), UAT_AUTH (default http://127.0.0.1:50291).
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
WEB = os.environ.get("UAT_WEB", "http://127.0.0.1:50292").rstrip("/")
AUTH = os.environ.get("UAT_AUTH", "http://127.0.0.1:50291").rstrip("/")
TAG = "UAT-GAP1-P3-04"
PARTY = f"{TAG} Debtor"
USERS = {"preparer": "uat-preparer@uat.test", "reviewer": "uat-reviewer@uat.test", "viewer": "uat-viewer@uat.test", "other": "uat-otherapp@uat.test"}
# other-app sign-in, the preparer's refused claim decision, the viewer's refused write, the viewer's distribution read
EXPECTED_DENIED = [r"/api/auth/exchange", r"/decide$", r"/api/engagements/[^/]+/claims$", r"/approve$"]
CLAIMS = [(f"{TAG} Bank A", "Financial secured", "6000000", {"Value of the security": "4000000"}),
          (f"{TAG} Bank B", "Financial unsecured", "3000000", {}),
          (f"{TAG} Home Buyers", "Financial in class", "1000000", {"Class": "Home buyers"}),
          (f"{TAG} Holding Co", "Financial unsecured", "9000000", {"related": True}),
          (f"{TAG} Supplier", "Operational trade", "2000000", {}),
          (f"{TAG} Workers", "Workmen", "500000", {"Part within the s.53 period": "400000"})]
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
    return page.locator(".ant-modal-container").last


def fill_date(page: Page, label: str, value: str) -> None:
    inp = dlg(page).get_by_label(label, exact=True)
    inp.click()
    inp.fill(value)
    inp.press("Enter")


def pick(page: Page, label: str, text: str) -> None:
    dlg(page).get_by_label(label, exact=True).click()
    page.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text=re.compile(f"^{re.escape(text)}$")).first.click()


def ok_modal(page: Page, name: str) -> None:
    dlg(page).get_by_role("button", name=name, exact=True).click()
    expect(page.locator(".ant-modal-container")).to_have_count(0, timeout=10000)


def tab(page: Page, name: str) -> None:
    page.get_by_role("tab", name=name, exact=True).click()


def mark_done(page: Page, key: str, evidence: str = "") -> None:
    row = page.get_by_test_id(f"step-{key}")
    row.get_by_role("button", name="Mark done").click()
    pop = page.locator(".ant-popover:visible").last
    if evidence:
        pop.locator("input").first.fill(evidence)
    pop.get_by_role("button", name="Mark done").click()
    expect(row).to_have_class(re.compile(r"\bdone\b"))


def due(page: Page, code: str):  # noqa: ANN201
    return page.get_by_test_id(f"due-{code}")


def run() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()

        @step("signin-preparer", "Open PracIBC as UAT Preparer through the hosted sign-in page", "Overview in the AppShell, PracIBC nav, unverified banner")
        def _(shot):
            page = sign_in(browser, "preparer")
            state["prep"] = page
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
            expect(page.get_by_text("not yet verified by a professional")).to_be_visible()
            expect(page.get_by_role("link", name="Rules and sources")).to_be_visible()
            page.screenshot(path=str(shot))

        @step("engagement-timeline", f"Engagements > New: party {PARTY}, reference {TAG}, Hyderabad bench, ICD 01-04-2026",
              "Timeline: announcement 04-04-2026, claims 15-04-2026, first CoC 01-05-2026, IM 05-07-2026, CIRP end 28-09-2026; Unverified and engine tags")
        def _(shot):
            page = state["prep"]
            page.goto(WEB + "/engagements")
            page.get_by_role("button", name="New engagement").click()
            picker = dlg(page).get_by_test_id("party-picker")
            picker.click()
            page.keyboard.type(PARTY)
            page.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text=PARTY).first.click(timeout=10000)
            dlg(page).get_by_label("Reference", exact=True).fill(TAG)
            dlg(page).get_by_label("NCLT bench", exact=True).fill("Hyderabad Bench")
            dlg(page).get_by_label("Case number", exact=True).fill("CP(IB) 304/2026")
            fill_date(page, "Insolvency commencement date", "01-04-2026")
            dlg(page).get_by_label("Insolvency professional", exact=True).fill("UAT Insolvency Professional")
            ok_modal(page, "Open")
            page.wait_for_url(re.compile(r"/engagements/[0-9a-f-]{36}"))
            state["eng"] = page.url.split("?")[0]
            for code, d in (("IBC-CIRP-PA", "04-04-2026"), ("IBC-CIRP-CLAIMS", "15-04-2026"), ("IBC-CIRP-COC1", "01-05-2026"), ("IBC-CIRP-IM", "05-07-2026"), ("IBC-CIRP-END", "28-09-2026")):
                expect(due(page, code)).to_contain_text(d, timeout=10000)
            expect(page.get_by_test_id("unverified-tag").first).to_be_visible()
            expect(page.get_by_text("PracHub engine").first).to_be_visible()
            page.screenshot(path=str(shot), full_page=True)

        @step("timeline-any-order", "Record the IM date before anything else, then the CoC report date 20-04-2026", "IM green, 1 then 2 / 24 done; first CoC moves to 27-04-2026 (7 days from the report); no lock anywhere")
        def _(shot):
            page = state["prep"]
            page.get_by_test_id("record-IBC-CIRP-IM").click()
            fill_date(page, "Date it happened", "10-04-2026")
            ok_modal(page, "Save")
            expect(page.get_by_test_id("timeline-progress-cirp")).to_have_text("1 / 24 done")
            page.get_by_test_id("record-IBC-CIRP-COC-REPORT").click()
            fill_date(page, "Date it happened", "20-04-2026")
            ok_modal(page, "Save")
            expect(page.get_by_test_id("timeline-progress-cirp")).to_have_text("2 / 24 done")
            expect(due(page, "IBC-CIRP-COC1")).to_contain_text("27-04-2026")
            page.screenshot(path=str(shot), full_page=True)

        @step("six-claims", "Claims > Record claim, six synthetic claims across classes, one related party", "Register lists 6 with the right forms; preparer's Decide is disabled; API decision by the preparer 409 maker_checker")
        def _(shot):
            page = state["prep"]
            tab(page, "Claims")
            for name, cls, amount, extra in CLAIMS:
                page.get_by_role("button", name="Record claim").click()
                dlg(page).get_by_label("Claimant", exact=True).fill(name)
                pick(page, "Creditor class", cls)
                dlg(page).get_by_label("Amount claimed", exact=True).fill(amount)
                fill_date(page, "Received on", "10-04-2026")
                for k, v in extra.items():
                    if k == "related":
                        dlg(page).get_by_label("Related party of the corporate debtor (no vote)").check()
                    else:
                        dlg(page).get_by_label(k, exact=True).fill(v)
                ok_modal(page, "Record")
                expect(page.get_by_text(name).first).to_be_visible(timeout=10000)
            expect(page.get_by_test_id("decide-locked")).to_have_count(6)
            expect(page.get_by_text("Form CA")).to_be_visible()
            page.screenshot(path=str(shot), full_page=True)
            eid = state["eng"].rsplit("/", 1)[1]
            tok = api_token("preparer")
            h = {"Authorization": f"Bearer {tok}"}
            first = httpx.get(f"{WEB}/api/engagements/{eid}/claims", headers=h).json()["items"][0]
            x = httpx.post(f"{WEB}/api/claims/{first['id']}/decide", headers=h, json={"status": "admitted"})
            assert x.status_code == 409 and x.json()["detail"]["code"] == "maker_checker", x.text
            state["eid"] = eid

        @step("reviewer-decides", "UAT Reviewer admits five claims and part-admits Bank B at Rs 20,00,000 with a reason", "Statuses green; the reason shows; decider named")
        def _(shot):
            page = sign_in(browser, "reviewer")
            state["rev"] = page
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
            page.goto(state["eng"] + "?tab=claims")
            for name, *_x in CLAIMS:
                page.get_by_test_id(f"decide-{name}").click()
                if name.endswith("Bank B"):
                    pick(page, "Decision", "Partly admitted")
                    dlg(page).get_by_label("Amount admitted", exact=True).fill("2000000")
                    dlg(page).get_by_label("Reason (sent to the creditor, Reg 13(1A))", exact=True).fill("UAT: interest not proved")
                ok_modal(page, "Save decision")
            expect(page.get_by_text("UAT: interest not proved")).to_be_visible()
            page.screenshot(path=str(shot), full_page=True)

        @step("coc-shares", "CoC tab", "Bank A 66.67%, Bank B 22.22%, Home buyers 11.11% of admitted financial debt; Holding Co has no vote; operational note")
        def _(shot):
            page = state["rev"]
            tab(page, "CoC")
            shares = page.get_by_test_id("share")
            expect(shares).to_have_count(3, timeout=10000)
            assert [x.strip() for x in shares.all_inner_texts()] == ["66.67%", "22.22%", "11.11%"], shares.all_inner_texts()
            expect(page.get_by_text("Related party: no vote")).to_be_visible()
            page.screenshot(path=str(shot), full_page=True)
            return "66.67 / 22.22 / 11.11; related party excluded"

        @step("meeting", "Meetings > New: 01-05-2026, notice 29-04-2026; request the notice draft; add a 66% resolution; Bank A for, Bank B against", "Short-notice warning; draft id from PracDraftDesk; 66.67% for: passed")
        def _(shot):
            page = state["prep"]
            state["page"] = page
            page.goto(state["eng"] + "?tab=meetings")
            page.get_by_role("button", name="New meeting").click()
            fill_date(page, "Meeting date", "01-05-2026")
            fill_date(page, "Notice date", "29-04-2026")
            dlg(page).get_by_label("Agenda", exact=True).fill("UAT agenda: appoint the resolution professional")
            ok_modal(page, "Add")
            page.wait_for_url(re.compile(r"/meetings/[0-9a-f-]{36}"))
            state["meeting"] = page.url
            expect(page.get_by_text("Notice is shorter than 5 days")).to_be_visible(timeout=10000)
            page.get_by_test_id("draft-notice").click()
            expect(page.get_by_text(re.compile(r"UAT-DRAFT-\d+"))).to_be_visible(timeout=10000)
            page.get_by_label("Resolution", exact=True).fill("Appoint the IRP as resolution professional")
            page.get_by_label("Kind", exact=True).click()
            page.locator(".ant-select-dropdown:visible .ant-select-item-option", has_text="Appoint or confirm").first.click()
            page.get_by_role("button", name="Add", exact=True).first.click()
            res = page.get_by_test_id("vote-result")
            expect(res).to_contain_text("For 0.00%", timeout=10000)
            for name, v in ((f"{TAG} Bank A", "For"), (f"{TAG} Bank B", "Against")):
                page.get_by_test_id(f"vote-{name}").click()
                page.locator(".ant-select-dropdown:not(.ant-select-dropdown-hidden):not([class*=leave]) .ant-select-item-option", has_text=re.compile(f"^{v}$")).last.click()
                page.wait_for_timeout(350)  # let the dropdown close before the next one opens
            page.get_by_role("button", name="Save votes").click()
            expect(res).to_contain_text("For 66.67%", timeout=10000)
            expect(page.get_by_text("Passed", exact=True)).to_be_visible()
            page.screenshot(path=str(shot), full_page=True)

        @step("meeting-checklist", "Meeting checklist as the preparer: tick 'held' first; try the review; then Reviewer approves", "Held green, 1 / 9; review locked for the preparer; after the review the minutes step opens")
        def _(shot):
            page = state["prep"]
            mark_done(page, "held")
            expect(page.get_by_test_id("checklist-progress")).to_have_text("1 / 9 done")
            expect(page.get_by_test_id("step-review")).to_contain_text("preparer cannot approve")
            expect(page.get_by_test_id("step-minutes_sent")).to_contain_text("maker-checker")
            page.screenshot(path=str(shot), full_page=True)
            rev = state["rev"]
            rev.goto(state["meeting"])
            mark_done(rev, "review")
            expect(rev.get_by_test_id("step-minutes_sent")).not_to_contain_text("Opens after the reviewer")
            state["page"] = rev
            rev.screenshot(path=str(shot).replace(".png", "-b.png"), full_page=True)

        @step("plan", "Plans: applicant and a plan of Rs 50,00,000", "Listed with its amount for the preparer")
        def _(shot):
            page = state["prep"]
            state["page"] = page
            page.goto(state["eng"] + "?tab=plans")
            page.get_by_role("button", name="Add applicant").click()
            dlg(page).get_by_label("Name", exact=True).fill(f"{TAG} Applicant")
            ok_modal(page, "Add")
            page.get_by_role("button", name="Record plan").click()
            pick(page, "Applicant", f"{TAG} Applicant")
            dlg(page).get_by_label("Plan value", exact=True).fill("5000000")
            ok_modal(page, "Record")
            expect(page.get_by_text("₹50,00,000")).to_be_visible(timeout=10000)
            page.screenshot(path=str(shot), full_page=True)

        @step("liquidation", "Edit details: liquidation commencement date 01-10-2026; Estate: add a realised asset", "Second timeline: completion 30-03-2027; distribute-by date 16-11-2026; Filings shows the liquidation checklist")
        def _(shot):
            page = state["prep"]
            page.goto(state["eng"])
            page.get_by_role("button", name="Edit details").click()
            fill_date(page, "Liquidation date", "01-10-2026")
            ok_modal(page, "Save")
            expect(due(page, "IBC-LIQ-END")).to_contain_text("30-03-2027", timeout=10000)
            expect(due(page, "IBC-LIQ-LIST")).to_contain_text("14-11-2026")
            page.screenshot(path=str(shot), full_page=True)
            tab(page, "Estate")
            page.get_by_role("button", name="Add asset").click()
            dlg(page).get_by_label("Description", exact=True).fill(f"{TAG} Plant")
            dlg(page).get_by_label("Valuation", exact=True).fill("12000000")
            dlg(page).get_by_label("Realised", exact=True).fill("10000000")
            fill_date(page, "Realised on", "01-11-2026")
            ok_modal(page, "Add")
            expect(page.get_by_text("16-11-2026")).to_be_visible(timeout=10000)
            expect(page.get_by_test_id("estate-total")).to_contain_text("₹1,00,00,000")
            page.screenshot(path=str(shot).replace(".png", "-b.png"), full_page=True)

        @step("waterfall", "Distribution: Rs 1,00,00,000; CIRP costs 5,00,000; liquidation costs 5,00,000; fee 3,00,000", "(a) 10,00,000; (b) 44,00,000 in full; (d) gets the rest of 46,00,000; below it nil; preparer cannot approve; reviewer approves")
        def _(shot):
            page = state["prep"]
            tab(page, "Distribution")
            page.get_by_label("Label", exact=True).fill(f"{TAG} worked example")
            page.get_by_label("Proceeds", exact=True).fill("10000000")
            page.get_by_label("CIRP costs", exact=True).fill("500000")
            page.get_by_label("Liquidation costs", exact=True).fill("500000")
            page.get_by_label("Liquidator's fee (s.53(3))", exact=True).fill("300000")
            page.get_by_role("button", name="Work out").click()
            expect(page.get_by_test_id("run-summary")).to_contain_text("Distributed ₹1,00,00,000", timeout=10000)
            expect(page.get_by_test_id("run-summary")).to_contain_text("Surplus ₹0")
            tok = api_token("preparer")
            run = httpx.get(f"{WEB}/api/engagements/{state['eid']}/waterfall-runs", headers={"Authorization": f"Bearer {tok}"}).json()["items"][0]["result"]
            t = {x["tier"]: x for x in run["tiers"]}
            assert (t["a"]["gross"], t["b"]["gross"], t["c"]["gross"], t["d"]["gross"], t["e"]["gross"], t["f"]["gross"]) == (
                "1000000.00", "4400000.00", "0.00", "4600000.00", "0.00", "0.00"), run
            assert t["b"]["paid_pct"] == "100.00" and t["d"]["claimed"] == "14000000.00" and t["d"]["paid_pct"] == "32.86", t["d"]
            assert run["liquidator_fee"] == "300000.00" and run["verified"] is False
            for tier, gross in (("a", "₹10,00,000"), ("b", "₹44,00,000"), ("d", "₹46,00,000")):
                expect(page.locator("tr", has=page.get_by_test_id(f"tier-{tier}")).first).to_contain_text(gross)
            expect(page.get_by_test_id("approve-locked")).to_be_disabled()
            page.screenshot(path=str(shot), full_page=True)
            rev = state["rev"]
            state["page"] = rev
            rev.goto(state["eng"] + "?tab=distribution")
            rev.get_by_test_id("approve-run").click()
            expect(rev.get_by_text(re.compile(r"Approved by UAT Reviewer"))).to_be_visible(timeout=10000)
            rev.screenshot(path=str(shot).replace(".png", "-b.png"), full_page=True)

        @step("filings", "Filings tab, CIRP filings checklist as the preparer", "Filing steps locked with the reason; filing needs a reference; nothing goes to IBBI or the NCLT")
        def _(shot):
            page = state["prep"]
            state["page"] = page
            page.goto(state["eng"] + "?tab=filings")
            expect(page.get_by_text("Nothing is filed with IBBI")).to_be_visible(timeout=10000)
            page.get_by_text(re.compile(r"^CIRP: IBBI and NCLT filings")).first.click()
            page.wait_for_url(re.compile(r"/work/[0-9a-f-]{36}"))
            expect(page.get_by_test_id("step-cp5")).to_contain_text("maker-checker", timeout=10000)
            mark_done(page, "prep")
            page.screenshot(path=str(shot), full_page=True)

        @step("viewer", "UAT Viewer: engagement Plans and Estate tabs; POST a claim", "No write buttons; no plan amount; no Distribution tab; API 403")
        def _(shot):
            page = sign_in(browser, "viewer")
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
            page.goto(state["eng"] + "?tab=plans")
            expect(page.get_by_text("Plan amounts are confidential")).to_be_visible(timeout=10000)
            expect(page.get_by_text("₹50,00,000")).to_have_count(0)
            expect(page.get_by_role("button", name="Record plan")).to_have_count(0)
            expect(page.get_by_role("tab", name="Distribution")).to_have_count(0)
            page.screenshot(path=str(shot), full_page=True)
            tok = api_token("viewer")
            x = httpx.post(f"{WEB}/api/engagements/{state['eid']}/claims", headers={"Authorization": f"Bearer {tok}"},
                           json={"claimant_name": "x y", "creditor_class": "other", "received_on": "2026-04-10", "amount_claimed": 1})
            assert x.status_code == 403, x.text
            page.context.close()

        @step("other-app-denied", "UAT Other App (no PracIBC grant) signs in; call the API", "Access denied message; API 403 app_access_denied")
        def _(shot):
            page = sign_in(browser, "other")
            expect(page.get_by_text("You do not have access to PracIBC")).to_be_visible(timeout=15000)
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
            page.get_by_role("link", name="Overview").click()
            expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15000)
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
    (HERE / "results.json").write_text(json.dumps({"web": WEB, "results": results, "console_errors": console_errors,
                                                   "bad_responses": bad_responses}, indent=2), encoding="utf-8")
    failed = [r for r in results if r["result"] != "pass"]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    raise SystemExit(1 if failed else 0)

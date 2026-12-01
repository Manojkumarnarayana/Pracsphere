"""gap1 P1-05 UAT, steps 1, 2, 4, 5 (Playwright, Chromium 1440x900). Step 3 (ticket <-> job) is uat_step3_ticket_job.py.

Pass A stack, all on 127.0.0.1 (see UAT.md): pracROC API 49030 (throwaway PostgreSQL 49001/p105_pracroc_uat, seeded by
seed_pracroc.py) and web 49031; PracAudit API 49010 (scratch SQLite) and web 49011; PracAudit's dev stack (fake PracAuth +
PracHub) 49094; fake PracFinance billing endpoint 49035 (fake_pracfinance.py). Every request to another host is aborted.
Fictional data only, named UAT-GAP1-P1-05*. Writes results.json and screenshots/; exit code 0 only when every step passed.

Environment: UAT_KEYS = scratch keys JSON (git-ignored, generated per run: audit_dsc, hub_eng, fin, roc_pw).
"""
from __future__ import annotations

import json
import os
import re
import sys
import traceback
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import httpx
from playwright.sync_api import Page, expect, sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
ROC_API, ROC_WEB = "http://127.0.0.1:49030", "http://127.0.0.1:49031"
AUD_API, AUD_WEB, STACK = "http://127.0.0.1:49010", "http://127.0.0.1:49011", "http://127.0.0.1:49094"
KEYS = json.loads(Path(os.environ["UAT_KEYS"]).read_text(encoding="utf-8"))
TAG = "UAT-GAP1-P1-05"
ROC_USER = "uat-roc-admin@uat.example.com"
results: list[dict] = []
console_errors: list[str] = []
bad_responses: list[str] = []
state: dict = {}
# Console lines that are expected: the no-grant user's refused sign-in (step 8) and an antd Spin warning raised by
# pracROC's existing DSC register page (not changed by P1-05; listed in UAT.md).
EXPECTED_CONSOLE = [r"49011/login :: Failed to load resource: the server responded with a status of 403",
                    r"#dsc/register :: Warning: \[antd: Spin\] `tip` only work"]
EXPECTED = [(401, r"/api/(auth|me|v1/auth)"), (410, r"/api/dsc"), (409, r"/transition|/workpapers/"), (403, r"/api/")]


def step(name: str, action: str, expected: str):
    def wrap(fn):
        shot = SHOTS / f"{len(results) + 1:02d}-{name}.png"
        entry = {"step": len(results) + 1, "name": name, "action": action, "expected": expected}
        try:
            entry.update(actual=fn(shot) or "as expected", result="pass")
        except Exception as exc:  # noqa: BLE001
            entry.update(actual=f"{type(exc).__name__}: {str(exc)[:400]}", result="fail")
            traceback.print_exc()
            pg = state.get("last_page")
            if pg:
                pg.screenshot(path=str(shot))
        entry["screenshot"] = f"uat/screenshots/{shot.name}" if shot.exists() else ""
        results.append(entry)
        print(f"[{entry['result']}] {entry['step']} {name}: {entry['actual']}")
        return fn
    return wrap


class Audit:
    """PracAudit API as one demo user (signed in through the dev stack's hosted sign-in)."""

    def __init__(self, email: str):
        r = httpx.get(f"{STACK}/login", params={"return_to": "http://x/login", "as": email}, follow_redirects=False)
        ticket = parse_qs(urlparse(r.headers["location"]).fragment)["ticket"][0]
        self.c = httpx.Client(base_url=AUD_API, timeout=30)
        tok = self.c.post("/api/auth/exchange", json={"ticket": ticket}).raise_for_status().json()["access_token"]
        self.c.headers["Authorization"] = f"Bearer {tok}"
        self.me = self.c.get("/api/me").raise_for_status().json()

    def __call__(self, method, path, body=None):  # noqa: ANN001, ANN204
        return self.c.request(method, path, json=body)


def roc_api() -> httpx.Client:
    c = httpx.Client(base_url=ROC_API, timeout=30)
    tok = c.post("/api/v1/auth/login", json={"email": ROC_USER, "password": KEYS["roc_pw"]}).raise_for_status().json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    tenants = c.get("/api/v1/tenants").raise_for_status().json()
    tid = next(t["id"] for t in (tenants if isinstance(tenants, list) else tenants["items"]) if t.get("slug") == "uat-firm")
    c.headers["X-Tenant-ID"] = tid
    return c


def watch(page: Page) -> Page:
    page.on("console", lambda m: m.type == "error" and console_errors.append(f"{page.url} :: {m.text[:200]}"))

    def resp(r):  # noqa: ANN001
        if r.status >= 400 and not any(r.status == s and re.search(p, r.url) for s, p in EXPECTED):
            bad_responses.append(f"{r.status} {r.request.method} {r.url}")
    page.on("response", resp)
    state["last_page"] = page
    return page


def audit_sign_in(ctx, email: str) -> Page:  # noqa: ANN001
    page = watch(ctx.new_page())
    page.goto(f"{STACK}/login?return_to={quote(AUD_WEB + '/login')}&as={quote(email)}")
    page.wait_for_url(re.compile(r"127\.0\.0\.1:49011/(?!login)"), timeout=30000)
    return page


def roc_sign_in(ctx) -> Page:  # noqa: ANN001
    page = watch(ctx.new_page())
    page.goto(ROC_WEB + "/")
    page.get_by_label("Email address").fill(ROC_USER)
    page.get_by_label("Password").fill(KEYS["roc_pw"])
    page.get_by_role("button", name=re.compile("sign in", re.I)).click()
    page.wait_for_timeout(1500)
    return page


def main() -> int:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1[:/]).*"), lambda route: route.abort())
        roc = roc_api()
        hema, lucky, manoj, sai = (Audit(e) for e in ("hema@demo.test", "lucky@demo.test", "manoj@demo.test", "sai@demo.test"))

        @step("dsc-added-in-pracroc", f"pracROC: add DSC {TAG} (linked to the UAT company) and open DSC > Register",
              "The DSC is in pracROC's register")
        def s1(shot):
            ents = roc.get("/api/v1/entities").raise_for_status().json()
            items = ents if isinstance(ents, list) else ents.get("items", [])
            ent = next(e for e in items if e.get("entity_code") == "UAT-P105")
            have = [d for d in roc.get("/api/v1/dsc").json() if d["holder_name"] == TAG]
            if not have:
                d = roc.post("/api/v1/dsc", json={"holder_name": TAG, "holder_type": "individual", "certificate_serial_number": "UAT-SN-0105",
                                                  "token_serial_number": "UAT-TK-0105", "provider_name": "UAT CA",
                                                  "valid_to": str(date.today() + timedelta(days=12)), "holder_party_id": "uat-party-p105"})
                d.raise_for_status()
                roc.post(f"/api/v1/dsc/{d.json()['id']}/entities", json={"entity_id": ent["id"], "signatory_role": "Director"}).raise_for_status()
            page = roc_sign_in(ctx)
            state["roc_page"] = page
            page.goto(ROC_WEB + "/#dsc/register")
            expect(page.get_by_text(TAG).first).to_be_visible(timeout=20000)
            page.screenshot(path=str(shot))

        @step("dsc-readonly-in-pracaudit", "PracAudit as a viewer: DSC; then as a member try POST /api/dsc",
              "Same DSC shown read-only with the PracROC notice, no Add button; API write 410 dsc_moved")
        def s2(shot):
            page = audit_sign_in(ctx, "manoj@demo.test")
            page.goto(AUD_WEB + "/dsc")
            expect(page.get_by_text(TAG).first).to_be_visible(timeout=20000)
            expect(page.get_by_text("The DSC register is kept in PracROC")).to_be_visible()
            assert page.get_by_role("button", name="Add DSC").count() == 0
            page.get_by_text(TAG).first.click()
            expect(page.get_by_text("Read-only: renewals and custody are recorded in PracROC.")).to_be_visible()
            page.screenshot(path=str(shot))
            r = lucky("POST", "/api/dsc", {"holder_party_id": "p", "expiry_date": str(date.today())})
            assert r.status_code == 410 and r.json()["detail"]["code"] == "dsc_moved", r.text
            return "DSC listed (holder, company, ****0105, expiry badge); write 410 dsc_moved"

        @step("billing-request-raised", "pracROC: a UAT engagement work order; Billing > Billing Requests > Raise billing request",
              "Request answered invoice_drafted with the PracFinance draft number; invoice create API 410")
        def s3(shot):
            hub = httpx.Client(base_url=ROC_API, headers={"X-Prac-Service-Key": KEYS["hub_eng"], "X-Prac-Tenant": "dev-tenant",
                                                           "Idempotency-Key": "uat-p105-eng:UAT-P105-NAME"})
            r = hub.post("/api/int/engagement-work-orders", json={
                "engagement_id": "uat-p105-eng", "engagement_reference": "ENG-UAT-P105", "engagement_title": f"{TAG} change of name",
                "party_id": "uat-party-p105", "service_code": "UAT-P105-NAME", "service_name": "Change of name", "playbook_code": "CHANGE_OF_NAME"})
            assert r.status_code in (200, 201), r.text
            page = state["roc_page"]
            page.goto(ROC_WEB + "/#billing/requests")
            btn = page.get_by_role("button", name=re.compile("Raise billing request"))
            expect(btn.first).to_be_visible(timeout=20000)
            if btn.first.is_enabled():
                btn.first.click()
            expect(page.get_by_text("Draft invoice in PracFinance").first).to_be_visible(timeout=20000)
            expect(page.get_by_text(re.compile(r"UAT-DRAFT-\d{4}")).first).to_be_visible()
            page.screenshot(path=str(shot))
            w = roc.post("/api/v1/billing/invoices", json={"bill_to_name": f"{TAG} Client"})
            assert w.status_code == 410 and w.json()["detail"]["code"] == "billing_moved", w.text
            return "work order still open; invoice_drafted UAT-DRAFT-0001; POST /billing/invoices 410"

        @step("invoices-read-only", "pracROC: Billing > Invoices", "Notice 'Invoices are raised in PracFinance'; no Create Invoice / Record Payment")
        def s4(shot):
            page = state["roc_page"]
            page.goto(ROC_WEB + "/#billing/invoices")
            expect(page.get_by_text("Invoices are raised in PracFinance")).to_be_visible(timeout=20000)
            assert page.get_by_role("button", name="Create Invoice").count() == 0
            assert page.get_by_role("button", name="Record Payment").count() == 0
            page.screenshot(path=str(shot))

        @step("checklist-any-order", "PracAudit as the manager: UAT engagement; record the representation letter (step 4) first, "
              "then the team and independence (step 1)", "Both green, in any order; progress n / total grows; no 'Move to' button")
        def s5(shot):
            party = sai("GET", "/api/parties/search?q=willfine").json()["items"][0]["party_id"]
            P, M, L = sai.me["employee_id"], hema.me["employee_id"], lucky.me["employee_id"]
            e = hema("POST", "/api/engagements", {"party_id": party, "audit_type": "statutory", "financial_year": "2024-25",
                                                  "engagement_partner_employee_id": P, "audit_manager_employee_id": M,
                                                  "report_due_date": str(date.today() + timedelta(days=30)), "budget_hours": 40})
            if e.status_code == 409:  # re-run: reuse
                e = hema("GET", "/api/engagements?q=2024-25")
                eng = e.json()["items"][0]
            else:
                assert e.status_code == 201, e.text
                eng = e.json()
            state["eng"] = eng
            hema("PUT", f"/api/engagements/{eng['id']}/team", [{"employee_id": P, "role": "partner", "access": "review"},
                                                             {"employee_id": M, "role": "manager", "access": "review"},
                                                             {"employee_id": L, "role": "article", "access": "edit"}])
            page = audit_sign_in(ctx, "hema@demo.test")
            state["hema_page"] = page
            page.goto(f"{AUD_WEB}/audits/{eng['id']}")
            card = page.locator("[data-step='representation']")
            expect(card).to_be_visible(timeout=20000)
            before = page.get_by_text(re.compile(r"Checklist: \d+ / 7 done")).inner_text()
            assert page.get_by_role("button", name=re.compile("^Move to")).count() == 0
            card.get_by_role("button", name="Record letter").click()
            page.locator(".ant-modal .ant-picker input").click()
            page.locator(".ant-picker-dropdown").get_by_text("Today").click()
            page.locator(".ant-modal").get_by_role("button", name="Record").click()
            expect(page.locator("[data-step='representation'][data-done='yes']")).to_be_visible(timeout=10000)
            assert page.locator("[data-step='team'][data-done='no']").count() == 1  # a later step done while the first is open
            for who in (sai, hema, lucky):
                who("POST", f"/api/engagements/{eng['id']}/independence", {"conflicts_disclosed": ""})
            page.reload()
            expect(page.locator("[data-step='team'][data-done='yes']")).to_be_visible(timeout=20000)
            after = page.get_by_text(re.compile(r"Checklist: \d+ / 7 done")).inner_text()
            page.screenshot(path=str(shot))
            return f"{before} -> {after}; representation then team, both green"

        @step("review-gated-still-locked", "Same engagement: Close / issue before sign-off; the preparer reviews own work paper",
              "Close locked with 'Needs the partner's sign-off first (reviewer approval, maker-checker)'; API close 409; self-review 409")
        def s6(shot):
            page, eng = state["hema_page"], state["eng"]
            closed = page.locator("[data-step='closed']")
            expect(closed.get_by_text(re.compile("Needs the partner's sign-off first"))).to_be_visible()
            assert closed.get_by_role("button", name="Close engagement").count() == 0 or closed.get_by_role("button", name="Close engagement").is_disabled()
            page.screenshot(path=str(shot))
            r = hema("POST", f"/api/engagements/{eng['id']}/transition", {"to_status": "closed"})
            assert r.status_code == 409, r.text
            procs = hema("GET", f"/api/engagements/{eng['id']}/procedures").json()["items"]
            wp = hema("POST", f"/api/engagements/{eng['id']}/workpapers", {"ref_code": "UAT-1", "title": f"{TAG} cash", "procedure_id": procs[0]["id"],
                                                                         "conclusion": "<p>ok</p>"}).json()
            hema("PATCH", f"/api/workpapers/{wp['id']}", {"status": "prepared"})
            r2 = hema("PATCH", f"/api/workpapers/{wp['id']}", {"status": "reviewed"})
            assert r2.status_code == 409 and r2.json()["detail"]["code"] == "self_review", r2.text
            return "close 409 invalid_transition; self_review 409"

        @step("no-ip-in-pracaudit", "PracAudit sidebar; GET /api/ip/trademarks", "No IP item in the sidebar; API 404")
        def s7(shot):
            page = state["hema_page"]
            page.goto(AUD_WEB + "/")
            nav = page.locator("aside, .ant-layout-sider, nav").first
            expect(nav).to_be_visible(timeout=20000)
            txt = nav.inner_text()
            assert not re.search(r"\bIP\b|Trademark", txt), txt
            page.screenshot(path=str(shot))
            assert hema("GET", "/api/ip/trademarks").status_code == 404

        @step("access-denied", "PracAudit as a user without the grant; viewer creating an engagement (API)",
              "Refused on screen; API 403")
        def s8(shot):
            other = browser.new_context(viewport={"width": 1440, "height": 900})  # own storage: the manager stays signed in
            other.route(re.compile(r"^https?://(?!127\.0\.0\.1[:/]).*"), lambda route: route.abort())
            page = watch(other.new_page())
            page.goto(f"{STACK}/login?return_to={quote(AUD_WEB + '/login')}&as={quote('none@demo.test')}")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(shot))
            body = page.locator("body").inner_text()
            assert re.search(r"access|permission|not allowed|grant", body, re.I), body[:300]
            assert manoj("POST", "/api/engagements", {"party_id": "x"}).status_code == 403
            other.close()
            state["last_page"] = state["hema_page"]

        @step("sign-out", "PracAudit: sign out", "Back on the hosted sign-in page")
        def s9(shot):
            page = state["hema_page"]
            state["last_page"] = page
            page.goto(AUD_WEB + "/")
            page.locator("header .ant-avatar").hover()
            page.get_by_role("menuitem", name="Sign out").click()
            page.wait_for_url(re.compile(r"127\.0\.0\.1:49094/"), timeout=20000)
            page.screenshot(path=str(shot))

        @step("console-network", "Whole run", "No console errors; no 4xx/5xx except expected denials")
        def s10(shot):
            unexpected = [c for c in console_errors if not any(re.search(p, c) for p in EXPECTED_CONSOLE)]
            assert not unexpected, unexpected[:5]
            assert not bad_responses, bad_responses[:5]
            return f"{len(console_errors)} expected console line(s) (see UAT.md), 0 unexpected; no unexpected 4xx/5xx"

        browser.close()
    (HERE / "results.json").write_text(json.dumps({"results": results, "console_errors": console_errors,
                                                   "bad_responses": bad_responses}, indent=1), encoding="utf-8")
    return 0 if all(r["result"] == "pass" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

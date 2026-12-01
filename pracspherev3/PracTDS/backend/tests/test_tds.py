"""PracTDS through the API: deductor -> deductions -> challan -> statements -> checklist filing."""
from __future__ import annotations

from .helpers import code_of, company, ok

from .portal_helpers import portal_on  # noqa: E402  (gap1 P1-03: feeds need the tenant and a shared party)


def _setup(http, hub, login):  # noqa: ANN001, ANN202
    heads = {"m": login("member", "prep@acme.test", "Pia Preparer"), "r": login("member", "rev@acme.test", "Ravi Reviewer"),
             "v": login("viewer", "v@acme.test", "Vani Viewer")}
    party = company(hub)
    d = ok(http.post("/api/tds/deductors", headers=heads["m"], json={"party_id": party, "tan": "hydw12345b", "forms": ["24Q", "26Q"],
                                                                    "responsible_person": "Sai Kumar"}), 201)
    return heads, party, d


def test_deductor_tan_rules(http, hub, login):
    heads, party, d = _setup(http, hub, login)
    assert d["tan"] == "HYDW12345B" and d["party"]["name"].startswith("Willfine")
    assert code_of(http.post("/api/tds/deductors", headers=heads["m"], json={"party_id": party, "tan": "HYDW12345B"})) == "duplicate"
    assert code_of(http.post("/api/tds/deductors", headers=heads["m"], json={"party_id": party, "tan": "BAD1234567"})) == "invalid_tan"
    assert http.post("/api/tds/deductors", headers=heads["v"], json={"party_id": party, "tan": "HYDW99999Z"}).status_code == 403


def test_deduction_challan_interest_and_statement(http, hub, login, fake_auth, monkeypatch):
    heads, party, d = _setup(http, hub, login)
    g = ok(http.post(f"/api/tds/deductors/{d['id']}/returns/generate", headers=heads["m"], json={"fy": "2026-27"}))
    assert g["created"] == 8
    assert ok(http.post(f"/api/tds/deductors/{d['id']}/returns/generate", headers=heads["m"], json={"fy": "2026-27"}))["created"] == 0
    c = ok(http.post("/api/tds/challans", headers=heads["m"], json={"deductor_id": d["id"], "section": "194J(b)", "period": "2026-04",
                                                                   "tax": 10000, "paid_on": "2026-05-20", "bsr_code": "0510308",
                                                                   "challan_serial": "12345"}), 201)
    assert c["deposit_due"] == "2026-05-07" and c["late"] is True
    x = ok(http.post("/api/tds/deductions", headers=heads["m"], json={"deductor_id": d["id"], "section": "194J(b)", "deductee_name": "Hema Jasti",
                                                                     "pan": "ABCPJ1234K", "credited_on": "2026-04-15", "amount": 100000,
                                                                     "rate": 10, "deducted_on": "2026-04-15", "challan_id": c["id"]}), 201)
    assert x["tax"] == 10000 and x["pan"] == "XXXXXX234K" and (x["fy"], x["quarter"]) == ("2026-27", 1)
    assert x["interest"]["late_payment_months"] == 2 and x["interest"]["late_payment_interest"] == 300.0
    rets = ok(http.get(f"/api/tds/returns?deductor_id={d['id']}&quarter=1&form=140", headers=heads["v"]))["items"]  # 26Q from FY 2026-27
    assert len(rets) == 1 and rets[0]["due_date"] == "2026-07-31" and rets[0]["certificate_due"] == "2026-08-15"
    assert rets[0]["kind"] == "26Q" and rets[0]["certificate"] == "Form 131" and rets[0]["late_fee_section"].startswith("s.427")
    r = ok(http.get(f"/api/tds/returns/{rets[0]['id']}", headers=heads["v"]))
    assert r["summary"] == {"deductions": 1, "tax_deducted": 10000.0, "challans": 1, "tax_deposited": 10000.0, "unlinked_deductions": 0}
    # checklist filing (maker-checker) marks the statement filed with its token
    w = ok(http.post(f"/api/tds/returns/{r['id']}/checklist", headers=heads["m"]), 201)
    w = ok(http.get(f"/api/work/{w['id']}", headers=heads["m"]))
    step = {s["key"]: s for s in w["steps"]}
    assert code_of(http.post(f"/api/work/{w['id']}/steps/{step['file']['id']}/done", headers=heads["m"], json={"evidence_value": "1"})) == "step_locked"
    ok(http.post(f"/api/work/{w['id']}/steps/{step['review']['id']}/done", headers=heads["r"], json={}))
    ok(http.post(f"/api/work/{w['id']}/steps/{step['file']['id']}/done", headers=heads["m"], json={"evidence_value": "123456789012345"}))
    r = ok(http.get(f"/api/tds/returns/{r['id']}", headers=heads["v"]))
    assert r["token_no"] == "123456789012345" and r["filed_on"] and r["status"] in ("filed", "filed_late") and r["work_progress"]["done"] == 2
    feed = ok(http.get(f"/api/portal/parties/{party}/tds-returns", headers=portal_on(http, heads["m"], party, fake_auth.tenant_id, monkeypatch)))["items"]
    assert any(i["token_no"] == "123456789012345" for i in feed)
    rep = http.get("/api/tds/reports/returns.xlsx", headers=heads["v"])
    assert rep.status_code == 200 and rep.content[:2] == b"PK"


def test_calculators_deadlines_dashboard(http, hub, login):
    heads, party, d = _setup(http, hub, login)
    i = ok(http.post("/api/tds/calc/interest", headers=heads["v"], json={"tax": 100000, "credited_on": "2026-04-15", "deducted_on": "2026-06-10",
                                                                         "paid_on": "2026-07-20"}))
    assert i["total"] == 6000.0
    lf = ok(http.post("/api/tds/calc/late-fee", headers=heads["v"], json={"form": "27EQ", "fy": "2025-26", "quarter": 1, "filed_on": "2025-07-25",
                                                                          "tax": 100000}))
    assert lf["due_date"] == "2025-07-15" and lf["fee"] == 2000.0 and lf["form"] == "27EQ"
    # a form of the other Act is read as that year's form: 27EQ in FY 2026-27 is Form 143 (due on the 31st), 140 in FY 2025-26 is 26Q
    lf = ok(http.post("/api/tds/calc/late-fee", headers=heads["v"], json={"form": "27EQ", "fy": "2026-27", "quarter": 1, "filed_on": "2026-07-25",
                                                                          "tax": 100000}))
    assert lf["form"] == "143" and lf["due_date"] == "2026-07-31" and lf["fee"] == 0
    lf = ok(http.post("/api/tds/calc/late-fee", headers=heads["v"], json={"form": "140", "fy": "2025-26", "quarter": 1, "filed_on": "2025-08-01"}))
    assert lf["form"] == "26Q" and lf["section"] == "s.234E"
    assert len(ok(http.get("/api/tds/sections", headers=heads["v"]))["items"]) > 20
    dl = ok(http.get("/api/tds/deadlines?days=60", headers=heads["v"]))["items"]
    assert any(x["kind"] == "deposit" and x["tan"] == "HYDW12345B" for x in dl)
    dash = ok(http.get("/api/tds/dashboard", headers=heads["v"]))
    assert dash["deductors"] == 1
    m = ok(http.get("/api/meta", headers=heads["v"]))
    assert "26Q" in m["forms"] and m["sections"]


def test_old_and_new_act_forms(http, hub, login):
    heads, party, d = _setup(http, hub, login)
    ok(http.patch(f"/api/tds/deductors/{d['id']}", headers=heads["m"], json={"forms": ["26Q", "27EQ"]}))
    ok(http.post(f"/api/tds/deductors/{d['id']}/returns/generate", headers=heads["m"], json={"fy": "2025-26"}))
    ok(http.post(f"/api/tds/deductors/{d['id']}/returns/generate", headers=heads["m"], json={"fy": "2026-27"}))
    q1 = {(r["fy"], r["form"]): r for r in ok(http.get(f"/api/tds/returns?deductor_id={d['id']}&quarter=1&limit=50", headers=heads["v"]))["items"]}
    assert set(q1) == {("2025-26", "26Q"), ("2025-26", "27EQ"), ("2026-27", "140"), ("2026-27", "143")}
    assert q1[("2025-26", "27EQ")]["due_date"] == "2025-07-15" and q1[("2025-26", "27EQ")]["certificate"] == "Form 27D"
    assert q1[("2026-27", "143")]["due_date"] == "2026-07-31" and q1[("2026-27", "143")]["kind"] == "27EQ"
    assert code_of(http.patch(f"/api/tds/deductors/{d['id']}", headers=heads["m"], json={"forms": ["140"]})) == "invalid_form"
    lf = ok(http.post("/api/tds/calc/late-fee", headers=heads["v"], json={"form": "143", "fy": "2026-27", "quarter": 1, "filed_on": "2026-08-10", "tax": 1}))
    assert lf["due_date"] == "2026-07-31" and lf["section"].startswith("s.427")


def test_entry_checks_summary_by_form_and_delete(http, hub, login, monkeypatch):
    """Found testing with dummy data (2026-11-13): bad entries were accepted, every statement of a quarter showed the same
    totals, a bad filter id was a 500, and a wrong challan or deduction could not be removed."""
    from datetime import date

    from app.services import dates
    monkeypatch.setattr(dates, "today_ist", lambda: date(2026, 11, 13))
    heads, party, d = _setup(http, hub, login)
    m, D = heads["m"], None
    D = d["id"]
    ok(http.patch(f"/api/tds/deductors/{D}", headers=m, json={"forms": ["24Q", "26Q", "27EQ"]}))
    ok(http.post(f"/api/tds/deductors/{D}/returns/generate", headers=m, json={"fy": "2026-27"}))

    def challan(**kw):  # noqa: ANN003, ANN202
        return http.post("/api/tds/challans", headers=m, json={"deductor_id": D, "period": "2026-05", "tax": 1000, **kw})

    assert code_of(challan(bsr_code="123")) == "invalid_bsr"
    assert code_of(challan(challan_serial="12x")) == "invalid_serial"
    assert code_of(challan(paid_on="2026-04-30")) == "paid_before_period"
    assert code_of(challan(paid_on="2026-12-01")) == "future_date"
    assert code_of(challan(tax=0)) == "empty_challan"
    c26 = ok(challan(section="194J(b)", paid_on="2026-06-05", bsr_code="0510308", challan_serial="21"), 201)
    c24 = ok(challan(section="192", tax=5000), 201)
    assert c24["overdue"] is True and c26["overdue"] is False and c26["late"] is False
    assert code_of(http.patch(f"/api/tds/challans/{c24['id']}", headers=m, json={"paid_on": "2026-04-01"})) == "paid_before_period"
    assert ok(http.patch(f"/api/tds/challans/{c24['id']}", headers=m, json={"paid_on": "2026-06-06", "bsr_code": "0510308"}))["overdue"] is False

    def deduction(**kw):  # noqa: ANN003, ANN202
        return http.post("/api/tds/deductions", headers=m, json={"deductor_id": D, "section": "194J(b)", "deductee_name": "Dummy Consultants",
                                                                "credited_on": "2026-05-10", "amount": 100000, "rate": 10, **kw})

    assert code_of(deduction(amount=100, tax=5000)) == "tax_exceeds_amount"
    assert code_of(deduction(credited_on="2031-06-10")) == "future_date"
    assert code_of(deduction(deducted_on="2026-12-25")) == "future_date"
    x26 = ok(deduction(deducted_on="2026-05-10", challan_id=c26["id"]), 201)
    x24 = ok(deduction(section="192", deductee_name="Dummy Employee", tax=5000, rate=0), 201)
    ok(deduction(nature="tcs", section="206C(1)", deductee_name="Dummy Scrap Buyer", rate=1), 201)
    ok(deduction(section="194IA", deductee_name="Dummy Seller", rate=1), 201)  # 26QB / Form 141: in no quarterly statement
    assert code_of(http.patch(f"/api/tds/deductions/{x24['id']}", headers=m, json={"tax": 200000})) == "tax_exceeds_amount"
    assert ok(http.patch(f"/api/tds/deductions/{x24['id']}", headers=m, json={"challan_id": c24["id"], "deducted_on": "2026-05-10"}))["challan_id"] == c24["id"]

    q1 = {r["form"]: r["id"] for r in ok(http.get(f"/api/tds/returns?deductor_id={D}&quarter=1&fy=2026-27", headers=m))["items"]}
    summary = {f: ok(http.get(f"/api/tds/returns/{i}", headers=m))["summary"] for f, i in q1.items()}
    assert summary["140"] == {"deductions": 1, "tax_deducted": 10000.0, "challans": 1, "tax_deposited": 1000.0, "unlinked_deductions": 0}
    assert summary["138"] == {"deductions": 1, "tax_deducted": 5000.0, "challans": 1, "tax_deposited": 5000.0, "unlinked_deductions": 0}
    assert summary["143"] == {"deductions": 1, "tax_deducted": 1000.0, "challans": 0, "tax_deposited": 0.0, "unlinked_deductions": 1}

    # "due in 30 days" no longer lists what is already overdue, so it agrees with the overview count
    due30 = ok(http.get("/api/tds/returns?status=due30", headers=m))["total"]
    assert due30 == ok(http.get("/api/tds/dashboard", headers=m))["due_30d"] == 0
    assert code_of(http.patch(f"/api/tds/returns/{q1['140']}", headers=m, json={"filed_on": "2030-01-01"})) == "future_date"
    for path in ("returns", "challans", "deductions"):
        assert code_of(http.get(f"/api/tds/{path}?deductor_id=abc", headers=m)) == "invalid_id"

    assert code_of(http.delete(f"/api/tds/challans/{c26['id']}", headers=m)) == "challan_in_use"
    assert http.delete(f"/api/tds/deductions/{x26['id']}", headers=heads["v"]).status_code == 403
    ok(http.delete(f"/api/tds/deductions/{x26['id']}", headers=m))
    ok(http.delete(f"/api/tds/challans/{c26['id']}", headers=m))
    assert http.get(f"/api/tds/challans?deductor_id={D}", headers=m).json()["total"] == 1

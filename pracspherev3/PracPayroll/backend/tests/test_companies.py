"""Many companies per firm (D-11), identity numbers masked (D-12), loans, Form 16, ECR and the full 39 reports."""
from __future__ import annotations

from decimal import Decimal

from app.database import SessionLocal
from app.models import Company


def _emp(code="E1", ctc=240000, **kw):
    body = {"code": code, "name": f"Test {code}", "date_of_joining": "2026-04-01", "annual_ctc": ctc,
            "components": [{"code": "HRA"}], "epf": True, "esi": False, "pt": False}
    body.update(kw)
    return body


def _company(http, h, name):
    r = http.post("/api/companies", json={"name": name}, headers=h)
    assert r.status_code == 201, r.text
    return f"/api/companies/{r.json()['id']}", r.json()


def _paid_run(http, P, period, maker, checker):
    run = http.post(f"{P}/payruns", json={"period": period}, headers=maker).json()
    assert http.post(f"{P}/payruns/{run['id']}/calculate", headers=maker).status_code == 200
    assert http.post(f"{P}/payruns/{run['id']}/steps/approve", json={"done": True}, headers=checker).status_code == 200
    r = http.post(f"{P}/payruns/{run['id']}/steps/payment", json={"done": True}, headers=checker)
    assert r.status_code == 200, r.text
    return r.json()


def test_companies_crud_and_admin_only(http, login):
    admin = login("admin")
    assert http.post("/api/companies", json={"name": "X"}, headers=login("manager")).status_code == 403
    P, co = _company(http, admin, "Skynex Marketing Services Private Limited")
    assert co["code"] == "SKYNEXMARKET" and co["active_employees"] == 0 and co["next_period"]
    assert http.post("/api/companies", json={"name": "skynex marketing services private limited"}, headers=admin).status_code == 409
    _company(http, admin, "Compacx Support Services Private Limited")
    names = [c["name"] for c in http.get("/api/companies", headers=login("viewer")).json()]
    assert names == ["Compacx Support Services Private Limited", "Skynex Marketing Services Private Limited"]
    upd = http.put(P, json={"name": co["name"], "tan": "hydx12345a", "epf_code": "APHYD1234567000"}, headers=admin)
    assert upd.status_code == 200 and upd.json()["tan"] == "HYDX12345A"
    # profile, tax details and statutory numbers on the settings pages are the company record
    assert http.get(f"{P}/settings/pages/tax_details", headers=admin).json()["values"]["tan"] == "HYDX12345A"
    assert http.get(f"{P}/settings/pages/statutory", headers=admin).json()["values"]["epf_code"] == "APHYD1234567000"
    http.put(f"{P}/settings/pages/org_profile", json={"city": "Hyderabad"}, headers=admin)
    assert http.get(P, headers=admin).json()["city"] == "Hyderabad"
    assert http.post(f"{P}/archive", headers=admin).json()["status"] == "archived"
    assert len(http.get("/api/companies", headers=admin).json()) == 1
    assert len(http.get("/api/companies?status=all", headers=admin).json()) == 2


def test_each_company_is_separate(http, login):
    admin, m = login("admin"), login("manager")
    A, _ = _company(http, admin, "Alpha Pvt Ltd")
    B, _ = _company(http, admin, "Beta Pvt Ltd")
    ea = http.post(f"{A}/employees", json=_emp("E1"), headers=m).json()
    assert http.post(f"{B}/employees", json=_emp("E1", 600000), headers=m).status_code == 201  # same ID, other company
    assert [e["annual_ctc"] for e in http.get(f"{B}/employees", headers=m).json()] == ["600000.00"]
    assert http.get(f"{B}/employees/{ea['id']}", headers=m).status_code == 404
    run = http.post(f"{A}/payruns", json={"period": "2026-11"}, headers=m).json()
    assert http.get(f"{B}/payruns/{run['id']}", headers=m).status_code == 404
    assert http.post(f"{B}/payruns", json={"period": "2026-11"}, headers=m).status_code == 201  # same month, other company
    http.put(f"{A}/settings/pages/statutory", json={"pf_wage_ceiling": "15000"}, headers=admin)
    assert http.get(f"{B}/settings/pages/statutory", headers=admin).json()["values"]["pf_wage_ceiling"] == "25000"
    http.post(f"{A}/employees/{ea['id']}/adjustments", json={"kind": "deduction", "name": "Canteen", "monthly": 100, "from_period": "2026-04"}, headers=m)
    assert http.get(f"{B}/employees/{ea['id']}/adjustments", headers=m).status_code == 404
    with SessionLocal() as db:
        other = Company(tenant_id="someone-else", code="OTH", name="Other firm's company")
        db.add(other)
        db.commit()
        oid = other.id
    assert http.get(f"/api/companies/{oid}/employees", headers=admin).status_code == 404
    assert all(c["name"] != "Other firm's company" for c in http.get("/api/companies?status=all", headers=admin).json())
    ov = http.get("/api/overview", headers=m).json()
    assert ov["totals"]["companies"] == 2 and ov["totals"]["active_employees"] == 2
    # each company's activity log shows only its own changes
    acts = http.get(f"{B}/activity", headers=m).json()
    assert acts and all("Canteen" not in (a["summary"] or "") for a in acts)


def test_identity_numbers_are_masked(http, login, P):
    maker, checker = login("manager", "maker@acme.test"), login("manager", "checker@acme.test")
    e = http.post(f"{P}/employees", json=_emp("P1", 300000, pan="abcde1234f", uan="100200300400",
                                             bank={"account_number": "123456786665", "ifsc": "cnrb0013650", "bank_name": "Canara Bank"}),
                  headers=maker).json()
    assert e["pan"] == "XXXXXX234F" and e["bank"]["account_number"] == "XXXXXXXX6665" and e["bank"]["ifsc"] == "CNRB0013650"
    assert e["pan_available"] is True
    assert http.post(f"{P}/employees", json=_emp("P2", pan="12345"), headers=maker).status_code == 422
    assert http.get(f"{P}/employees/{e['id']}/sensitive", headers=login("viewer")).status_code == 403
    assert http.get(f"{P}/employees/{e['id']}/sensitive", headers=maker).json()["pan"] == "ABCDE1234F"
    # saving the form without retyping keeps the stored numbers
    http.put(f"{P}/employees/{e['id']}", json=_emp("P1", 300000, designation="Lead", uan="100200300400"), headers=maker)
    full = http.get(f"{P}/employees/{e['id']}/sensitive", headers=maker).json()
    assert full["bank"]["account_number"] == "123456786665" and full["pan"] == "ABCDE1234F" and full["designation"] == "Lead"
    run = _paid_run(http, P, "2026-11", maker, checker)
    assert "123456786665" in http.get(f"{P}/payruns/{run['id']}/bank-advice", headers=maker).text
    ecr = http.get(f"{P}/ecr?period=2026-11", headers=maker)
    assert ecr.status_code == 200 and ecr.text.startswith("100200300400#~#TEST P1#~#")
    assert any(a["action"] == "employee.sensitive_viewed" for a in http.get(f"{P}/activity", headers=maker).json())


def test_loans_are_recovered_by_pay_runs(http, login, P):
    maker, checker = login("manager", "maker@acme.test"), login("manager", "checker@acme.test")
    e = http.post(f"{P}/employees", json=_emp("L1", 360000), headers=maker).json()
    assert http.post(f"{P}/loans", json={"employee_id": e["id"], "amount": 1000, "disbursed_on": "2026-10-15", "instalment": 4000,
                                        "start_period": "2026-11"}, headers=maker).status_code == 422
    ln = http.post(f"{P}/loans", json={"employee_id": e["id"], "amount": 10000, "disbursed_on": "2026-10-15", "instalment": 4000,
                                      "start_period": "2026-11", "perquisite_rate": 9.25}, headers=maker).json()
    assert ln["number"] == "LOAN-0001" and ln["instalments_left"] == 3
    nov = _paid_run(http, P, "2026-11", maker, checker)
    assert nov["items"][0]["payslip"]["other_deductions"] == {"Loan EMI (LOAN-0001)": "4000"}
    loan = http.get(f"{P}/loans", headers=maker).json()[0]
    assert loan["outstanding"] == "6000.00" and loan["repayments"][0]["period"] == "2026-11"
    # undoing the payment removes the repayment, recording it again restores it
    rid = nov["id"]
    http.post(f"{P}/payruns/{rid}/steps/payment", json={"done": False}, headers=checker)
    assert http.get(f"{P}/loans", headers=maker).json()[0]["outstanding"] == "10000.00"
    http.post(f"{P}/payruns/{rid}/steps/payment", json={"done": True}, headers=checker)
    _paid_run(http, P, "2026-12", maker, checker)
    jan = _paid_run(http, P, "2027-01", maker, checker)
    assert jan["items"][0]["payslip"]["other_deductions"] == {"Loan EMI (LOAN-0001)": "2000"}
    assert http.get(f"{P}/loans?status=closed", headers=maker).json()[0]["number"] == "LOAN-0001"
    out = http.get(f"{P}/reports/loan-summary", headers=maker).json()
    assert out["rows"][0]["outstanding"] == "0.00" and out["rows"][0]["status"] == "Closed"


def test_form16_and_every_report(http, login, P):
    maker, checker = login("manager", "maker@acme.test"), login("manager", "checker@acme.test")
    e = http.post(f"{P}/employees", json=_emp("F1", 3600000, pan="ABCDE1234F"), headers=maker).json()
    http.post(f"{P}/employees/{e['id']}/adjustments", json={"kind": "donation", "name": "PM CARES", "monthly": 100, "from_period": "2026-04"},
              headers=maker)
    x = http.post(f"{P}/employees", json=_emp("F2", 300000), headers=maker).json()
    http.post(f"{P}/employees/{x['id']}/exit", json={"date_of_exit": "2026-11-20", "reason": "Resigned"}, headers=maker)
    run = _paid_run(http, P, "2026-11", maker, checker)
    slip = next(i["payslip"] for i in run["items"] if i["employee_code"] == "F1")
    tds = Decimal(slip["tds"])
    assert tds > 0 and slip["other_deductions"]["PM CARES"] == "100"
    f16 = http.get(f"{P}/employees/{e['id']}/form16?fy=2026-27", headers=maker).json()
    assert f16["generated"] and f16["employee"]["pan"] == "ABCDE1234F" and Decimal(f16["quarters"]["Q3"]) == tds
    cat = http.get(f"{P}/reports", headers=maker).json()
    assert len(cat["reports"]) == 39 and "Loan Reports" in cat["categories"]
    for rep in cat["reports"]:
        r = http.get(f"{P}/reports/{rep['key']}?from=2026-04&to=2027-03&fy=2026-27", headers=maker)
        assert r.status_code == 200, (rep["key"], r.text)
    don = http.get(f"{P}/reports/employee-donations?from=2026-11&to=2026-11", headers=maker).json()
    assert don["rows"][0]["item"] == "PM CARES"
    fnf = http.get(f"{P}/reports/fnf?from=2026-11&to=2026-11", headers=maker).json()
    assert fnf["rows"][0]["status"] == "Paid"

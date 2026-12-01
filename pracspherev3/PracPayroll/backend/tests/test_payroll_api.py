"""API tests: employees, structure preview, pay-run checklist (any order, evidence + maker-checker locks), parity."""
from __future__ import annotations

from decimal import Decimal


def _emp(code="E1", ctc=240000, **kw):
    body = {"code": code, "name": f"Test {code}", "date_of_joining": "2026-04-01", "annual_ctc": ctc,
            "components": [{"code": "HRA"}], "epf": True, "esi": True}
    body.update(kw)
    return body


def test_structure_preview_matches_zoho_case(http, login, P):
    r = http.post(f"{P}/structure/preview", json={"annual_ctc": 264000, "epf": True, "esi": True,
                                                  "components": [{"code": "HRA"}, {"code": "CONVEYANCE", "monthly": 1600}]},
                  headers=login("viewer"))
    assert r.status_code == 200, r.text
    lines = {ln["code"]: Decimal(ln["monthly"]) for ln in r.json()["lines"]}
    assert lines == {"BASIC": 11000, "HRA": 5500, "CONVEYANCE": 1600, "FIXED": 2132, "EMPLOYER_PF": 1768}


def test_employee_crud_and_permissions(http, login, P):
    assert http.post(f"{P}/employees", json=_emp(), headers=login("viewer")).status_code == 403
    r = http.post(f"{P}/employees", json=_emp(), headers=login("member"))
    assert r.status_code == 201, r.text
    assert r.json()["structure"]["gross_monthly"] == "18393.00"
    assert http.post(f"{P}/employees", json=_emp(), headers=login("member")).status_code == 409
    eid = r.json()["id"]
    upd = http.put(f"{P}/employees/{eid}", json=_emp(ctc=600000, esi=False), headers=login("member"))
    assert upd.status_code == 200 and upd.json()["annual_ctc"] == "600000.00"
    bad = http.put(f"{P}/employees/{eid}", json=_emp(ctc=12000, components=[{"code": "CONVEYANCE", "monthly": 5000}]),
                   headers=login("member"))
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "invalid_structure"


def test_unknown_component_rejected(http, login, P):
    r = http.post(f"{P}/employees", json=_emp(components=[{"code": "NOPE"}]), headers=login("member"))
    assert r.status_code == 422


def test_payrun_checklist_and_maker_checker(http, login, P):
    maker, checker = login("manager", "maker@acme.test"), login("manager", "checker@acme.test")
    http.post(f"{P}/employees", json=_emp("E1"), headers=maker)
    http.post(f"{P}/employees", json=_emp("E2", 600000, esi=False), headers=maker)
    http.post(f"{P}/employees", json=_emp("E3", date_of_joining="2026-12-01"), headers=maker)  # joins after the month
    run = http.post(f"{P}/payruns", json={"period": "2026-11"}, headers=maker).json()
    assert [i["employee_code"] for i in run["items"]] == ["E1", "E2"]
    assert run["progress"] == {"done": 0, "total": 6}
    assert http.post(f"{P}/payruns", json={"period": "2026-11"}, headers=maker).status_code == 409

    # Rule 3: an independent step can be ticked first, in any order.
    r = http.post(f"{P}/payruns/{run['id']}/steps/inputs", json={"done": True}, headers=maker)
    assert r.status_code == 200 and r.json()["progress"]["done"] == 1
    # Evidence lock: cannot approve before calculation, and the reason is given.
    locked = http.post(f"{P}/payruns/{run['id']}/steps/approve", json={"done": True}, headers=checker)
    assert locked.status_code == 409 and "Calculate" in locked.json()["detail"]["message"]
    assert http.post(f"{P}/payruns/{run['id']}/steps/payment", json={"done": True}, headers=maker).status_code == 409

    item = run["items"][0]
    http.put(f"{P}/payruns/{run['id']}/items/{item['id']}", json={"lop_days": 5}, headers=maker)
    calc = http.post(f"{P}/payruns/{run['id']}/calculate", headers=maker).json()
    e1 = next(i for i in calc["items"] if i["employee_code"] == "E1")["payslip"]
    assert Decimal(e1["payable_days"]) == 25 and Decimal(e1["lop_days"]) == 5
    assert calc["status"] == "calculated"

    # Maker-checker: the calculator cannot approve; someone else can.
    me = http.post(f"{P}/payruns/{run['id']}/steps/approve", json={"done": True}, headers=maker)
    assert me.status_code == 409 and "maker-checker" in me.json()["detail"]["message"]
    ok = http.post(f"{P}/payruns/{run['id']}/steps/approve", json={"done": True}, headers=checker)
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    # Approved runs are locked against edits.
    assert http.put(f"{P}/payruns/{run['id']}/items/{item['id']}", json={"lop_days": 1}, headers=maker).status_code == 409
    # After approval, payslips/payment/statutory open in any order.
    for key in ("statutory", "payslips", "payment"):
        assert http.post(f"{P}/payruns/{run['id']}/steps/{key}", json={"done": True}, headers=maker).status_code == 200
    final = http.get(f"{P}/payruns/{run['id']}", headers=maker).json()
    assert final["status"] == "paid" and final["progress"] == {"done": 6, "total": 6}


def test_input_change_marks_calculation_stale(http, login, P):
    h = login("manager")
    http.post(f"{P}/employees", json=_emp(), headers=h)
    run = http.post(f"{P}/payruns", json={"period": "2026-11"}, headers=h).json()
    assert run["stale"] is False  # never calculated: nothing to be out of date
    assert http.post(f"{P}/payruns/{run['id']}/calculate", headers=h).json()["stale"] is False
    r = http.put(f"{P}/payruns/{run['id']}/items/{run['items'][0]['id']}", json={"lop_days": 2}, headers=h).json()
    assert r["status"] == "draft"
    assert r["stale"] is True  # old totals kept but flagged, so screens can say so
    assert next(s for s in r["steps"] if s["key"] == "calculate")["done"] is False
    assert next(x for x in http.get(f"{P}/payruns", headers=h).json() if x["id"] == run["id"])["stale"] is True
    assert http.post(f"{P}/payruns/{run['id']}/calculate", headers=h).json()["stale"] is False


def test_prior_runs_feed_tds_projection(http, login, P):
    maker, checker = login("manager", "m@acme.test"), login("manager", "c@acme.test")
    http.post(f"{P}/employees", json=_emp("HI", 3600000, esi=False), headers=maker)
    oct_ = http.post(f"{P}/payruns", json={"period": "2026-10"}, headers=maker).json()
    http.post(f"{P}/payruns/{oct_['id']}/calculate", headers=maker)
    http.post(f"{P}/payruns/{oct_['id']}/steps/approve", json={"done": True}, headers=checker)
    nov = http.post(f"{P}/payruns", json={"period": "2026-11"}, headers=maker).json()
    nov = http.post(f"{P}/payruns/{nov['id']}/calculate", headers=maker).json()
    w = nov["items"][0]["payslip"]["tds_workings"]
    assert Decimal(w["tds_so_far"]) > 0 and w["months_left"] == 5


def test_zoho_parity_endpoint_and_test_data(http, login, P):
    h = login("admin")
    p = http.get("/api/parity/zoho", headers=h).json()
    assert p["structure"]["matched"] == p["structure"]["checked"] == 33
    assert p["epf_preview"]["matched"] == 3
    r = http.post(f"{P}/parity/zoho/load-test-data", headers=h).json()
    assert r["employees_added"] == 7
    assert http.post(f"{P}/parity/zoho/load-test-data", headers=h).json()["employees_added"] == 0
    run = http.get(f"{P}/payruns/{r['pay_run_id']}", headers=h).json()
    assert {i["employee_code"]: i["lop_days"] for i in run["items"]}["PP004"] == "5.0"


def test_settings_admin_only_and_applied(http, login, P):
    assert http.put(f"{P}/settings", json={"statutory": {"pf_wage_ceiling": 15000}}, headers=login("manager")).status_code == 403
    s = http.put(f"{P}/settings", json={"statutory": {"pf_wage_ceiling": 15000}}, headers=login("admin")).json()
    assert s["statutory"]["pf_wage_ceiling"] == "15000"
    r = http.post(f"{P}/structure/preview", json={"annual_ctc": 600000, "components": [{"code": "HRA"}]}, headers=login("viewer"))
    assert {ln["code"]: ln["monthly"] for ln in r.json()["lines"]}["EMPLOYER_PF"] == "1800"

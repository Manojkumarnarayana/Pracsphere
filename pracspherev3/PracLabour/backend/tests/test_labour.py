"""PracLabour API: establishments, roster import (encrypted, masked), wage months, ECR / ESIC files, minimum-wage flags,
checklists with maker-checker, registers, inspections pushed to the PracHub register, PracHRMS feed, access and tenants.
Synthetic data only."""
from __future__ import annotations

from app.database import SessionLocal
from app.models import Establishment, Worker
from app.services import compliance_engine

from .fake_hrms import EST
from .helpers import ROSTER, WAGES, code_of, employer, ok, step

RATES = {"unskilled": "400", "semi_skilled": "450", "skilled": "500", "highly_skilled": "600"}
WORKER_ONE = "100000000001#~#UAT Worker One#~#18000#~#14000#~#14000#~#14000#~#1680#~#1166#~#514#~#0#~#0"
WORKER_THREE = "100000000003#~#UAT Worker Three#~#24000#~#15000#~#0#~#15000#~#1800#~#0#~#1800#~#0#~#0"
WORKER_FOUR = "100000000004#~#UAT Worker Four#~#40000#~#30000#~#0#~#15000#~#3600#~#0#~#3600#~#0#~#0"


def make_est(http, h, hub, **kw):  # noqa: ANN001, ANN201
    body = {"party_id": employer(hub), "name": "UAT-GAP1-P3-02 Factory Unit 1", "state": "TS", "mw_sphere": "state",
            "mw_employment": "UAT engineering", "pf_code": "TSHYD0000302001", "esic_code": "52000302000000301",
            "praclicenses_license_id": "lic-uat-se-1", **kw}
    return ok(http.post("/api/establishments", headers=h, json=body), 201)


def add_rates(http, mgr):  # noqa: ANN001
    for cat, r in RATES.items():
        ok(http.post("/api/rates", headers=mgr, json={"sphere": "state", "state": "TS", "employment": "UAT engineering", "category": cat,
                                                       "daily_rate": r, "effective_from": "2026-04-01",
                                                       "citation": "UAT-GAP1-P3-02 fictional rate for tests (not a real G.O.)"}), 201)


def setup_month(http, hub, login, month="2026-09", rates=True):  # noqa: ANN001, ANN201
    m, mgr = login("member"), login("manager")
    if rates:
        add_rates(http, mgr)
    e = make_est(http, m, hub)
    ok(http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER}))
    wm = ok(http.post(f"/api/establishments/{e['id']}/wage-months", headers=m, json={"month": month, "csv": WAGES}), 201)
    return m, mgr, e, wm


def test_establishment_codes_masked_in_lists_and_for_viewers(http, hub, login):
    m = login("member")
    e = make_est(http, m, hub)
    assert e["pf_code"] == "TSHYD0000302001" and e["praclicenses_license_id"] == "lic-uat-se-1"
    listed = ok(http.get("/api/establishments", headers=m))["items"][0]
    assert listed["pf_code"].endswith("2001") and listed["pf_code"].startswith("XXXX") and "TSHYD" not in str(listed)
    v = ok(http.get(f"/api/establishments/{e['id']}", headers=login("viewer")))
    assert "TSHYD" not in v["pf_code"] and v["esic_code"].endswith("0301")
    assert http.post("/api/establishments", headers=login("viewer"), json={}).status_code == 403
    bad = http.post("/api/establishments", headers=m, json={"party_id": employer(hub), "name": "X Unit", "source": "prachrms"})
    assert bad.status_code == 422 and code_of(bad) == "hrms_establishment_required"


def test_roster_import_encrypts_masks_and_validates(http, hub, login):
    m = login("member")
    e = make_est(http, m, hub)
    assert ok(http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER})) == {"added": 4, "updated": 0, "rows": 4}
    ws = ok(http.get(f"/api/establishments/{e['id']}/workers", headers=m))["items"]
    assert ws[0]["uan"] == "XXXXXXXX0001" and "100000000001" not in str(ws)
    with SessionLocal() as db:
        w = db.query(Worker).filter_by(code="W01").one()
        assert w.uan_last4 == "0001" and "100000000001" not in w.uan_enc
    bad = "employee_code,name,uan,category\nW09,UAT Bad,12345,unskilled\nW10,UAT Bad Two,,expert\n"
    r = http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": bad})
    assert r.status_code == 422 and code_of(r) == "import_errors"
    assert {x["column"] for x in r.json()["detail"]["errors"]} == {"uan", "category"}
    assert len(ok(http.get(f"/api/establishments/{e['id']}/workers", headers=m))["items"]) == 4  # nothing saved


def test_roster_without_pii_key_fails_closed(http, hub, login, monkeypatch):
    from app.config import get_settings

    m = login("member")
    e = make_est(http, m, hub)
    monkeypatch.setattr(get_settings(), "pii_key", "")
    r = http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER})
    assert r.status_code == 503 and code_of(r) == "pii_key_missing"


def test_wage_month_contributions_ecr_file_and_esic_file(http, hub, login):
    m, _, e, wm = setup_month(http, hub, login)
    t = wm["totals"]
    assert (t["pf_members"], t["epf_wages"], t["edli"], t["admin"], t["esi_covered"]) == (4, "68000.00", "265.00", "500.00", 2)
    assert (t["pf_ee"], t["pf_eps"], t["pf_er_diff"], t["esi_ee"], t["esi_er"]) == ("8160.00", "1916.00", "6244.00", "225.00", "975.00")
    assert t["verified"] is False and wm["due"]["ecr"]["due_date"] == "2026-10-15" and wm["due"]["ecr"]["due_source"] == "local"
    w3 = next(x for x in wm["lines"] if x["code"] == "W03")
    assert w3["age"] == 60 and "eps_age_58" in w3["flags"] and w3["esi"]["covered"] is False
    r = http.get(f"/api/wage-months/{wm['id']}/ecr", headers=m)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    lines = r.text.strip().split("\n")
    assert len(lines) == 4 and all(len(x.split("#~#")) == 11 for x in lines)
    assert WORKER_ONE in lines and WORKER_THREE in lines and WORKER_FOUR in lines
    es = http.get(f"/api/wage-months/{wm['id']}/esic", headers=m)
    rows = es.text.strip().split("\n")
    assert rows[0].startswith("IP Number,IP Name") and rows[1] == "1000000001,UAT Worker One,26,18000,," and len(rows) == 3
    assert http.get(f"/api/wage-months/{wm['id']}/ecr", headers=login("viewer")).status_code == 403
    out = ok(http.get(f"/api/wage-months/{wm['id']}", headers=m))
    assert step(out["work"], "ecr")["done"] and step(out["work"], "esic")["done"] and step(out["work"], "wages")["done"]
    assert "100000000001" not in str(out)  # never in JSON, only in the file


def test_esi_coverage_continues_in_the_contribution_period(http, hub, login):
    m, mgr = login("member"), login("manager")
    add_rates(http, mgr)
    e = make_est(http, m, hub)
    ok(http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER}))
    aug = WAGES.replace("W03,26,0,20000,24000", "W03,26,0,18000,20000")
    ok(http.post(f"/api/establishments/{e['id']}/wage-months", headers=m, json={"month": "2026-08", "csv": aug}), 201)
    sep = ok(http.post(f"/api/establishments/{e['id']}/wage-months", headers=m, json={"month": "2026-09", "csv": WAGES}), 201)
    w3 = next(x for x in sep["lines"] if x["code"] == "W03")
    assert w3["esi"]["covered"] is True and (w3["esi"]["ee"], w3["esi"]["er"]) == ("180.00", "780.00")
    octo = ok(http.post(f"/api/establishments/{e['id']}/wage-months", headers=m, json={"month": "2026-10", "csv": WAGES}), 201)
    assert next(x for x in octo["lines"] if x["code"] == "W03")["esi"]["covered"] is False  # new period, wages above the limit


def test_minimum_wage_shortfall_flag_needs_input_and_four_eyes(http, hub, login):
    m, mgr, e, wm = setup_month(http, hub, login)
    w2 = next(x for x in wm["lines"] if x["code"] == "W02")
    assert w2["min_wage"]["status"] == "shortfall" and w2["min_wage"]["shortfall"] == "1400.00" and "below_minimum_wage" in w2["flags"]
    assert wm["totals"]["below_minimum_wage"] == 1
    assert all(x["min_wage"]["status"] == "ok" for x in wm["lines"] if x["code"] != "W02")
    flagged = ok(http.get("/api/wage-months?flagged=true", headers=m))["items"]
    assert [x["id"] for x in flagged] == [wm["id"]]
    rate = ok(http.get("/api/rates?state=TS", headers=m))["items"][0]
    assert rate["verified"] is False
    r = http.post(f"/api/rates/{rate['id']}/verify", headers=mgr)
    assert r.status_code == 409 and code_of(r) == "four_eyes"
    assert ok(http.post(f"/api/rates/{rate['id']}/verify", headers=login("manager", email="m2@acme.test")))["verified"] is True
    assert http.post("/api/rates", headers=m, json={}).status_code == 403  # member cannot add rates
    shipped = next(x for x in ok(http.get("/api/rates?sphere=central", headers=m))["items"] if x["shipped"])
    assert http.post(f"/api/rates/{shipped['id']}/verify", headers=mgr).status_code == 409


def test_no_rate_on_file_needs_input(http, hub, login):
    _, _, _, wm = setup_month(http, hub, login, rates=False)
    assert {x["min_wage"]["status"] for x in wm["lines"]} == {"needs_input"}
    assert wm["totals"]["minimum_wage_needs_input"] == 4 and wm["totals"]["below_minimum_wage"] == 0


def test_central_sphere_shipped_rates_apply(http, hub, login):
    m = login("member")
    e = make_est(http, m, hub, mw_sphere="central", mw_zone="A")
    ok(http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER}))
    wm = ok(http.post(f"/api/establishments/{e['id']}/wage-months", headers=m, json={"month": "2026-09", "csv": WAGES}), 201)
    w2 = next(x for x in wm["lines"] if x["code"] == "W02")  # unskilled, area A: Rs 783 x 26 = 20,358
    assert w2["min_wage"]["daily_rate"] == "783.00" and w2["min_wage"]["required"] == "20358.00" and w2["min_wage"]["verified"] is False


def test_monthly_return_checklist_maker_checker_and_filed_month(http, hub, login):
    m, mgr, e, wm = setup_month(http, hub, login)
    w = wm["work"]
    assert w["progress"] == {"done": 1, "total": 9}
    up = step(w, "ecr_upload")
    assert up["locked_reason"] and "maker-checker" in up["locked_reason"]
    r = http.post(f"/api/work/{w['id']}/steps/{up['id']}/done", headers=m, json={"evidence_value": "TRRN-UAT"})
    assert r.status_code == 409 and code_of(r) == "step_locked"
    rv = step(w, "review")
    assert http.post(f"/api/work/{w['id']}/steps/{rv['id']}/done", headers=m, json={}).status_code == 409  # preparer
    ok(http.post(f"/api/work/{w['id']}/steps/{rv['id']}/done", headers=mgr, json={}))
    r = http.post(f"/api/work/{w['id']}/steps/{up['id']}/done", headers=m, json={})
    assert r.status_code == 422 and code_of(r) == "evidence_required"
    ok(http.post(f"/api/work/{w['id']}/steps/{up['id']}/done", headers=m, json={"evidence_value": "UAT-TRRN-0302"}))
    assert ok(http.get(f"/api/wage-months/{wm['id']}", headers=m))["status"] == "filed"
    again = http.post(f"/api/establishments/{e['id']}/wage-months", headers=m, json={"month": "2026-09", "csv": WAGES})
    assert again.status_code == 409 and code_of(again) == "month_filed"


def test_wage_import_rejects_unknown_codes(http, hub, login):
    m = login("member")
    e = make_est(http, m, hub)
    ok(http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER}))
    r = http.post(f"/api/establishments/{e['id']}/wage-months", headers=m,
                  json={"month": "2026-09", "csv": "employee_code,paid_days,basic_da,gross\nZZ9,26,1,1\nW01,40,10,5\n"})
    assert r.status_code == 422
    cols = {x.get("column") for x in r.json()["detail"]["errors"]}
    assert {"employee_code", "paid_days", "basic_da"} <= cols
    assert ok(http.get("/api/wage-months", headers=m))["total"] == 0


def test_registers(http, hub, login):
    m, _, e, _ = setup_month(http, hub, login)
    ok(http.post(f"/api/establishments/{e['id']}/contractors", headers=m,
                 json={"name": "UAT-GAP1-P3-02 Contractor", "nature_of_work": "Loading", "max_workmen": 20, "licence_no": "UAT-LIC-1",
                       "praclicenses_license_id": "lic-uat-clra-1"}), 201)
    roster = ROSTER + "C01,UAT Contract Worker,male,1999-01-01,2026-01-01,Loader,unskilled,100000000005,1000000005,yes,yes,no,no\n"
    roster = roster.replace("employee_code,name,gender,date_of_birth,date_of_joining,designation,category,uan,esic_ip,pf_member,eps_member,pf_on_actual,disability",
                            "employee_code,name,gender,date_of_birth,date_of_joining,designation,category,uan,esic_ip,pf_member,eps_member,pf_on_actual,disability,contractor")
    roster = "\n".join(x + ("," + ("UAT-GAP1-P3-02 Contractor" if x.startswith("C01") else "") if i else "") for i, x in enumerate(roster.strip().split("\n")))
    ok(http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": roster}))
    a = http.get(f"/api/establishments/{e['id']}/registers/form_a", headers=m).text
    assert "100000000001" in a and "Form A" in a and "UNVERIFIED" in a
    b = http.get(f"/api/establishments/{e['id']}/registers/form_b?month=2026-09", headers=m).text
    assert "UAT Worker Two" in b and "Form B" in b
    assert "UAT-GAP1-P3-02 Contractor" in http.get(f"/api/establishments/{e['id']}/registers/form_xii", headers=m).text
    xiii = http.get(f"/api/establishments/{e['id']}/registers/form_xiii", headers=m).text
    assert "UAT Contract Worker" in xiii and "UAT Worker One" not in xiii
    assert http.get(f"/api/establishments/{e['id']}/registers/form_b?month=2026-01", headers=m).status_code == 404
    assert ok(http.get("/api/contractors", headers=m))["items"][0]["workmen"] == 1


def test_inspection_pushed_to_notice_register_without_notes(http, hub, login):
    m, mgr = login("member"), login("manager")
    e = make_est(http, m, hub)
    n = ok(http.post("/api/inspections", headers=m, json={
        "establishment_id": e["id"], "authority": "esic", "kind": "notice", "section": "s.45A", "reference_no": "UAT-ESIC-0302",
        "subject": "UAT-GAP1-P3-02 contribution notice", "issue_date": "2026-10-20", "reply_due": "2026-11-20",
        "notes": "internal: do not send"}), 201)
    assert n["register_state"] == "created" and n["work"]["kind"] == "inspection_reply"
    (path, body), = hub.notices.items()
    assert path.endswith(f"/praclabour/inspection/{n['id']}") and body["authority"] == "labour" and body["kind"] == "notice"
    assert body["reply_due"] == "2026-11-20" and "internal" not in str(body) and body["_tenant"]
    w = n["work"]
    ok(http.post(f"/api/work/{w['id']}/steps/{step(w, 'review')['id']}/done", headers=mgr, json={}))
    ok(http.post(f"/api/work/{w['id']}/steps/{step(w, 'reply')['id']}/done", headers=m, json={"evidence_value": "UAT-INWARD-1"}))
    assert ok(http.get(f"/api/inspections/{n['id']}", headers=m))["stage"] == "reply_filed"
    assert hub.notices[path]["stage"] == "reply_filed"
    dl = ok(http.get("/api/deadlines?days=730", headers=m))["items"]
    assert not any(d["kind"] == "inspection_reply" for d in dl)  # reply filed: no longer a deadline


def test_prachrms_establishment_reads_feed_masked_never_reveals(http, hub, login, hrms):
    m = login("member")
    linked = ok(http.get("/api/hrms/establishments", headers=m))
    assert linked["connected"] and linked["items"][0]["pf_code"].endswith("2000") and "TSHYD" not in str(linked)
    e = make_est(http, m, hub, source="prachrms", hrms_establishment_id=EST, name="UAT-GAP1-P3-02 Firm office")
    ws = ok(http.get(f"/api/establishments/{e['id']}/workers", headers=m))
    assert ws["source"] == "prachrms" and ws["items"][0]["uan"] == "XXXXXXXX0001"
    with SessionLocal() as db:
        assert db.query(Worker).count() == 0  # never copied
    r = http.post(f"/api/establishments/{e['id']}/workers/import", headers=m, json={"csv": ROSTER})
    assert r.status_code == 409
    wm = ok(http.post(f"/api/establishments/{e['id']}/wage-months/fetch-hrms", headers=m, json={"month": "2026-09"}), 201)
    ln = wm["lines"][0]
    assert ln["uan"] == "XXXXXXXX0001" and ln["min_wage"]["status"] == "needs_input" and wm["source"] == "prachrms"
    assert ln["differences"] is None  # PracHRMS's amounts agree with the recomputation
    assert http.get(f"/api/wage-months/{wm['id']}/ecr", headers=m).status_code == 409  # PracHRMS's own ECR (D-L04)
    assert all("reveal" not in str(c.url) for c in hrms.calls)
    assert all(c.headers["x-prac-tenant"] for c in hrms.calls)
    assert http.post(f"/api/establishments/{e['id']}/wage-months/fetch-hrms", headers=m, json={"month": "2026-01"}).status_code == 404
    hrms.down = True
    assert ok(http.get(f"/api/establishments/{e['id']}/workers", headers=m))["connected"] is False
    r = http.post(f"/api/establishments/{e['id']}/wage-months/fetch-hrms", headers=m, json={"month": "2026-09"})
    assert r.status_code == 503 and code_of(r) == "hrms_unavailable"


def test_prachrms_difference_is_flagged(http, hub, login, hrms):
    m = login("member")
    hrms.wages["2026-09"][0]["pf_employee"] = "1500.00"
    e = make_est(http, m, hub, source="prachrms", hrms_establishment_id=EST, name="UAT-GAP1-P3-02 Firm office")
    wm = ok(http.post(f"/api/establishments/{e['id']}/wage-months/fetch-hrms", headers=m, json={"month": "2026-09"}), 201)
    ln = wm["lines"][0]
    assert "differs_from_prachrms" in ln["flags"] and ln["differences"]["pf_employee"] == {"praclabour": "1440.00", "prachrms": "1500.00"}


def test_hrms_not_configured_says_not_connected(http, hub, login):
    m = login("member")
    assert ok(http.get("/api/hrms/establishments", headers=m))["connected"] is False


def test_returns_due_dates_local_and_engine(http, hub, login):
    m = login("member")
    e = make_est(http, m, hub, clra_role="contractor")
    x = ok(http.post(f"/api/establishments/{e['id']}/returns", headers=m, json={"kind": "clra_half_yearly", "half_year": "2026-06"}), 201)
    assert x["due_date"] == "2026-07-30" and x["due"]["due_source"] == "local" and x["due"]["verified"] is False
    again = http.post(f"/api/establishments/{e['id']}/returns", headers=m, json={"kind": "clra_half_yearly", "half_year": "2026-06"})
    assert again.status_code == 200 and again.json()["id"] == x["id"]
    y = ok(http.post(f"/api/establishments/{e['id']}/returns", headers=m, json={"kind": "clra_annual", "year": 2026}), 201)
    assert y["due_date"] == "2027-02-15"
    hub.compliance[("LAB-BONUS-PAY", "2025-26")] = {"rule_code": "LAB-BONUS-PAY", "rule_version": 1, "period": "2025-26",
                                                     "statutory_due_date": "2026-11-30", "due_date": "2026-11-30", "extension": None,
                                                     "verified": False, "warning": "unverified rule", "citation": "s.19"}
    compliance_engine.set_transport(hub.transport())
    b = ok(http.post(f"/api/establishments/{e['id']}/returns", headers=m, json={"kind": "bonus_annual", "fy": "2025-26"}), 201)
    assert b["due_date"] == "2026-11-30" and b["due"]["due_source"] == "engine" and b["due"]["verified"] is False
    assert b["obligation_link"]["state"] == "linked" and hub.obligation_links[-1]["rule_code"] == "LAB-BONUS-PAY"
    assert http.post(f"/api/establishments/{e['id']}/returns", headers=m, json={"kind": "gratuity_payment"}).status_code == 422


def test_calculator_endpoints(http, hub, login):
    v = login("viewer")
    b = ok(http.post("/api/calc/bonus", headers=v, json={"months": [{"month": f"2025-{i:02d}", "salary": "18000", "days_worked": 26}
                                                                   for i in range(1, 13)], "min_wage_monthly": "12000"}))
    assert b["bonus"] == "11995.00" and "Payment of Bonus Act 1965" in b["citation"]
    g = ok(http.post("/api/calc/gratuity", headers=v, json={"monthly_wages": "26000", "date_of_joining": "2015-01-01",
                                                            "date_of_leaving": "2025-08-01"}))
    assert g["gratuity"] == "165000.00" and g["due"]["due_date"] == "2025-08-31"
    assert http.post("/api/calc/bonus", headers=v, json={"months": [{"month": "x", "salary": "1", "days_worked": 30}],
                                                         "percentage": "30"}).status_code == 422


def test_dashboard_and_deadlines(http, hub, login):
    m, _, e, wm = setup_month(http, hub, login)
    d = ok(http.get("/api/dashboard", headers=m))
    assert d["establishments"] == 1 and d["workers"] == 4 and d["wage_months_below_minimum"] == 1 and "21-11-2025" in d["codes_note"]
    dl = ok(http.get("/api/deadlines?days=730", headers=m))["items"]
    assert any(x["kind"] == "monthly_return" and x["verified"] is False for x in dl)


def test_other_tenant_is_404_and_no_grant_is_403(http, hub, login):
    m = login("member")
    e = make_est(http, m, hub)
    with SessionLocal() as db:
        x = Establishment(tenant_id="other-firm", party_id="p-x", name="Someone else's unit")
        db.add(x)
        db.commit()
        xid = str(x.id)
    assert http.get(f"/api/establishments/{xid}", headers=m).status_code == 404
    assert http.post(f"/api/establishments/{xid}/workers/import", headers=m, json={"csv": ROSTER}).status_code == 404
    assert "Someone else's unit" not in str(ok(http.get("/api/establishments", headers=m)))
    assert http.get("/api/establishments", headers=login(None)).status_code == 403
    assert http.get(f"/api/establishments/{e['id']}", headers=login("viewer")).status_code == 200


def test_retention_dry_run(http, hub, login, monkeypatch, fake_auth):
    import hashlib

    from app.config import get_settings
    from app.services import governance_engine as G

    s = get_settings()
    monkeypatch.setattr(s, "service_keys", s.service_keys + ";prachub:" + hashlib.sha256(b"svc-gov").hexdigest() + ":governance")
    monkeypatch.delenv("GOVERNANCE_PURGE_ENABLED", raising=False)
    G.set_holds_provider(lambda t: G.Holds(checked=True))
    try:
        m, _, _, _ = setup_month(http, hub, login, month="2016-09")
        hdr = {"X-Prac-Service-Key": "svc-gov", "X-Prac-Tenant": fake_auth.tenant_id}
        cls = {c["key"]: c for c in ok(http.get("/api/governance/retention", headers=hdr))["classes"]}
        assert cls["wage_months"]["total"] == 1 and cls["wage_months"]["due"] == 1 and cls["wage_months"]["verified"] is False
        out = ok(http.post("/api/governance/purge", headers=hdr, json={}))
        assert out["dry_run"] is True and out["executed"] is False
        assert http.post("/api/governance/purge", headers=hdr, json={"dry_run": False, "confirm": True}).status_code == 409
        assert http.get("/api/governance/retention", headers=m).status_code == 403
    finally:
        G.set_holds_provider(None)

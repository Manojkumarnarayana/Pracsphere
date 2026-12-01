"""gap1 P2-02 API: ITR preparation per form with schema validation and rule categories, export, AIS import and
reconciliation, revised / belated options, 15CA/15CB checklist with evidence locks and maker-checker, appeals pushed
to the notice register, PracAudit / PracFEMA read links, viewer denials. Synthetic data only."""
import json
from datetime import date

import httpx
import pytest

from app import notice_register, peer_apps
from app.config import settings
from app.routers import itr_prep as itr_prep_router
from app.tax import itr_prep as P

TAN1, TAN2, IFSC = "UATX00001A", "UATB00002B", "UATB0000001"


def _client(client, auth, pan, **kw):
    body = {"name": f"UAT-GAP1-P2-02 {pan}", "pan": pan, "entity_type": "individual", "dob_or_incorporation": "1980-05-01"}
    body.update(kw)
    r = client.post("/api/clients", headers=auth, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _itr(client, auth, cid, ay="2026-27", **kw):
    r = client.post("/api/itr", headers=auth, json={"client_id": cid, "ay": ay, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _base(**over):
    d = {"general": {"residential_status": "RES", "regime": "new"},
         "salary": [{"employer_name": "UAT Employer", "employer_tan": TAN1, "gross": 1500000, "basic_da": 600000}],
         "other_sources": {"savings_interest": 12000},
         "tds": [{"tan": TAN1, "deductor": "UAT Employer", "section": "192", "income": 1500000, "tds": 150000}],
         "bank_accounts": [{"ifsc": IFSC, "bank_name": "UAT Bank", "account_last4": "1234", "refund": True}]}
    d.update(over)
    return d


LOTS = [
    {"ref": "EQ1", "asset_class": "listed_equity", "acquired_on": "2017-01-01", "sold_on": "2025-06-02", "sale_value": 250000,
     "cost": 100000, "fmv_31jan2018": 200000},
    {"ref": "PROP1", "asset_class": "land_building", "acquired_on": "2005-09-01", "sold_on": "2025-09-01", "sale_value": 4000000,
     "cost": 1000000},
]


@pytest.fixture()
def fixed_today(monkeypatch):
    monkeypatch.setattr(itr_prep_router, "today", lambda: date(2026, 11, 4))


def _save(client, auth, fid, form, data):
    return client.put(f"/api/itr/{fid}/prep", headers=auth, json={"form": form, "data": data})


def _cats(view):
    return {r["code"] for r in view["validation"]["rules"]}


# ------------------------------------------------------------------------------------------------ preparation + schema
@pytest.mark.parametrize("form, extra", [
    ("ITR-1", {}),
    ("ITR-2", {"capital_gains": {"lots": LOTS}}),
    ("ITR-3", {"business": {"kind": "regular", "gross_receipts": 900000, "income": 300000, "books_maintained": True}}),
    ("ITR-4", {"business": {"kind": "44ADA", "gross_receipts": 1000000, "income": 500000}}),
])
def test_synthetic_returns_pass_schema_and_export(client, auth, form, extra, fixed_today):
    pans = {"ITR-1": "UATPA1001A", "ITR-2": "UATPA1002A", "ITR-3": "UATPA1003A", "ITR-4": "UATPA1004A"}
    c = _client(client, auth, pans[form], has_business_income=form in ("ITR-3", "ITR-4"))
    f = _itr(client, auth, c["id"])
    data = _base(**extra)
    data["taxes_paid"] = [{"kind": "self_assessment", "bsr": "0510002", "serial": "12", "paid_on": "2026-07-10", "amount": 400000}]
    r = _save(client, auth, f["id"], form, data)
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["validation"]["blocked"] is False, [x for x in v["validation"]["rules"] if x["category"] == "A"]
    assert {"R02", "R03", "R04"} <= _cats(v)                 # unverified rates / rules and portal reminders
    exp = client.post(f"/api/itr/{f['id']}/prep/export", headers=auth)
    assert exp.status_code == 200, exp.text
    assert "NOT_FOR_UPLOAD" in exp.headers["content-disposition"] and exp.headers["x-rates-verified"] == "false"
    doc = exp.json()
    P.ITRExport.model_validate(doc)                          # the export matches the published schema
    key = form.replace("-", "")
    assert doc["ITR"][key]["Form_ITR"]["FormName"] == form and doc["PracTaxStatus"]["StatutoryDataVerified"] is False
    assert "account_number" not in json.dumps(doc).lower()
    if form == "ITR-2":
        cg = doc["ITR"][key]["ScheduleCG"]
        assert {lot["Section"] for lot in cg["Lots"]} == {"112A", "112 (20% indexed)"}
        assert cg["AfterSetOff"]["ltcg_112a"] == 50000 and cg["AfterSetOff"]["ltcg_112_indexed"] == 786325


def test_schema_endpoint_and_category_a_blocks(client, auth, fixed_today):
    s = client.get("/api/itr/prep-schema", headers=auth).json()
    assert s["$id"] == "practax-itr-export/1" and "NOT the department schema" in s["description"]
    c = _client(client, auth, "UATPA1005A")
    f = _itr(client, auth, c["id"])
    bad = _base(bank_accounts=[], tds=[{"tan": "BADTAN", "deductor": "X", "income": 1, "tds": 1}],
                capital_gains={"lots": LOTS}, general={"filing_section": "139(5)"})
    v = _save(client, auth, f["id"], "ITR-1", bad).json()
    codes = _cats(v)
    assert {"A04", "A05", "A07"} <= codes and v["validation"]["blocked"]
    assert all(r["plain"] for r in v["validation"]["rules"])  # every rule explained in plain words
    r = client.post(f"/api/itr/{f['id']}/prep/export", headers=auth)
    assert r.status_code == 409 and r.json()["detail"]["error"] == "validation_failed"
    # schema-level error (bad TAN) surfaces as A09 once the form fits
    v = _save(client, auth, f["id"], "ITR-2", {**bad, "bank_accounts": _base()["bank_accounts"], "general": {}}).json()
    assert any(r["code"] == "A09" and "TAN" in r["message"] for r in v["validation"]["rules"])
    # unsupported form and schedule outside the form
    v = _save(client, auth, f["id"], "ITR-5", _base()).json()
    assert _cats(v) == {"A01"} or "A01" in _cats(v)
    v = _save(client, auth, f["id"], "ITR-2", _base(business={"kind": "44AD", "gross_receipts": 100, "income": 8})).json()
    assert {"A03", "A08"} <= _cats(v)


def test_category_b_and_d_rules_and_foreign(client, auth, fixed_today):
    c = _client(client, auth, "UATPA1006A", has_business_income=True)
    f = _itr(client, auth, c["id"])
    data = _base(business={"kind": "44AD", "gross_receipts": 1000000, "digital_receipts": 1000000, "income": 30000},
                 deductions={"d80c": 150000},
                 tds=[{"tan": TAN1, "deductor": "UAT Employer", "section": "192", "income": 1500000, "tds": 10000}],
                 foreign={"income": [{"country": "US", "head": "other_sources", "income": 100000, "tax_paid_abroad": 25000,
                                      "dtaa_article": "11"}]})
    v = _save(client, auth, f["id"], "ITR-3", data).json()
    codes = _cats(v)
    assert {"B01", "B02", "B04", "D03", "R01"} <= codes          # 44AD below 6%, tax unpaid, no Schedule FA, 80C in new regime, Form 67
    ftc = v["computation"]["foreign_tax_credit"]
    assert ftc["rows"][0]["credit"] <= 25000 and ftc["rows"][0]["credit"] == min(25000, ftc["rows"][0]["indian_tax_on_it"])
    data["foreign"]["form67_filed_on"] = "2027-05-01"           # after 31 March 2027 (end of AY 2026-27)
    assert "D05" in _cats(_save(client, auth, f["id"], "ITR-3", data).json())


def test_prep_change_withdraws_approval_and_viewer_denied(client, auth, reviewer, approve_itr, fixed_today):
    c = _client(client, auth, "UATPA1007A")
    f = _itr(client, auth, c["id"])
    _save(client, auth, f["id"], "ITR-1", _base())
    approve_itr(f["id"])
    r = _save(client, auth, f["id"], "ITR-1", _base(other_sources={"savings_interest": 13000}))
    assert r.json()["approved"] is False
    client.post("/api/users", headers=auth, json={"username": "p202viewer", "password": "viewpass202", "access_level": "viewer"})
    vh = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "p202viewer", "password": "viewpass202"}).json()["access_token"]}
    assert client.get(f"/api/itr/{f['id']}/prep", headers=vh).status_code == 200
    assert _save(client, vh, f["id"], "ITR-1", _base()).status_code == 403
    assert client.post(f"/api/itr/{f['id']}/prep/export", headers=vh).status_code == 403
    assert client.post("/api/remittances", headers=vh, json={"client_id": c["id"]}).status_code == 403
    assert client.post("/api/appeals", headers=vh, json={"client_id": c["id"], "forum": "cit_a", "served_on": "2026-10-01"}).status_code == 403


# ------------------------------------------------------------------------------------------------ AIS
def test_ais_import_reconcile_and_notes(client, auth, fixed_today):
    c = _client(client, auth, "UATPA1008A")
    f = _itr(client, auth, c["id"])
    _save(client, auth, f["id"], "ITR-1", _base())
    body = {"layout": "practax-ais/1", "source": "AIS", "fy": "2025-26", "items": [
        {"category": "salary", "source_name": "UAT Employer", "source_id": TAN1, "amount": 1500000, "tax": 150000},
        {"category": "interest_savings", "amount": 18000}, {"category": "dividend", "amount": 4000},
        {"category": "tds", "source_id": TAN1, "amount": 1500000, "tax": 150000}]}
    r = client.post(f"/api/itr/{f['id']}/ais", headers=auth, json=body)
    assert r.status_code == 201, r.text
    lines = {x["key"]: x for x in r.json()["lines"]}
    assert lines["head:salary"]["status"] == "match"
    assert lines["head:interest_savings"]["status"] == "mismatch" and lines["head:dividend"]["status"] == "only_in_ais"
    assert client.post(f"/api/itr/{f['id']}/ais", headers=auth, json={**body, "fy": "2024-25"}).status_code == 422
    assert client.put(f"/api/itr/{f['id']}/ais/notes/head:dividend", headers=auth, json={"resolution": "accept_ais"}).status_code == 422
    r = client.put(f"/api/itr/{f['id']}/ais/notes/head:dividend", headers=auth, json={"note": "Add to the return", "resolution": "accept_ais"})
    assert {x["key"]: x for x in r.json()["lines"]}["head:dividend"]["resolution"] == "accept_ais"
    v = client.get(f"/api/itr/{f['id']}/prep", headers=auth).json()
    assert "D01" in _cats(v) and v["reconciliation"]["unresolved"] == 1
    # re-import of the same source replaces the earlier one
    client.post(f"/api/itr/{f['id']}/ais", headers=auth, json={**body, "items": body["items"][:1]})
    assert len(client.get(f"/api/itr/{f['id']}/ais", headers=auth).json()["imports"]) == 1


# ------------------------------------------------------------------------------------------------ revised / belated
def test_revised_return_needs_filed_original(client, auth, approve_itr, fixed_today):
    c = _client(client, auth, "UATPA1009A")
    f = _itr(client, auth, c["id"])
    _save(client, auth, f["id"], "ITR-1", _base())
    o = client.get(f"/api/itr/{f['id']}/options", headers=auth).json()
    assert o["belated"]["eligible"] is True and o["revised"]["eligible"] is False   # 4 Nov 2026: late, nothing filed
    r = client.post(f"/api/itr/{f['id']}/revise", headers=auth)
    assert r.status_code == 409 and r.json()["detail"]["error"] == "not_eligible"
    approve_itr(f["id"])
    assert client.post(f"/api/itr/{f['id']}/transition", headers=auth,
                       json={"status": "filed", "filed_date": "2026-07-25", "ack_number": "123456789012345"}).status_code == 200
    o = client.get(f"/api/itr/{f['id']}/options", headers=auth).json()
    assert o["revised"]["eligible"] is True and o["belated"]["eligible"] is False
    assert _save(client, auth, f["id"], "ITR-1", _base()).status_code == 409             # filed: figures change via revision
    r = client.post(f"/api/itr/{f['id']}/revise", headers=auth)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    v = client.get(f"/api/itr/{rid}/prep", headers=auth).json()
    assert v["data"]["general"]["filing_section"] == "139(5)" and v["data"]["general"]["original_ack"] == "123456789012345"
    assert client.post(f"/api/itr/{f['id']}/revise", headers=auth).json()["id"] == rid   # one revised record per year


def test_assessment_order_closes_belated_and_revised(client, auth, fixed_today):
    c = _client(client, auth, "UATPA1010A")
    f = _itr(client, auth, c["id"])
    client.post("/api/notices", headers=auth, json={"client_id": c["id"], "section": "143(3)", "ay": "2026-27",
                                                     "received_date": "2026-10-01"})
    o = client.get(f"/api/itr/{f['id']}/options", headers=auth).json()
    assert o["belated"]["eligible"] is False and "assessment" in o["belated"]["reason"]


# ------------------------------------------------------------------------------------------------ 15CA / 15CB
def test_remittance_checklist_evidence_locks_and_maker_checker(client, auth, reviewer):
    c = _client(client, auth, "UATPA1011A")
    j = client.post("/api/remittances", headers=auth, json={"client_id": c["id"], "remittee_name": "UAT-GAP1-P2-02 Remittee",
                                                            "remittee_country": "SG", "nature": "Software licence fee",
                                                            "currency": "usd", "amount_fc": 12000, "amount_inr": 1000000}).json()
    assert j["checklist"]["part"] == "C" and j["checklist"]["total"] == 7 and j["currency"] == "USD"
    jid = j["id"]
    r = client.post(f"/api/remittances/{jid}/steps/draft", headers=auth)
    assert r.status_code == 409 and r.json()["detail"]["error"] == "evidence_required"
    assert client.post(f"/api/remittances/{jid}/steps/details", headers=auth).status_code == 200   # any order
    client.put(f"/api/remittances/{jid}", headers=auth, json={"chargeable": True, "dtaa_article": "12", "rate": 10, "tax_withheld": 100000})
    assert "Form 10F" in client.post(f"/api/remittances/{jid}/steps/documents", headers=auth).json()["detail"]["detail"]
    client.put(f"/api/remittances/{jid}", headers=auth, json={"trc": True, "form10f": True})
    for k in ("taxability", "documents", "draft"):
        assert client.post(f"/api/remittances/{jid}/steps/{k}", headers=auth).status_code == 200, k
    j = client.get(f"/api/remittances/{jid}", headers=auth).json()
    assert "DRAFT - Form 15CB" in j["draft_text"] and j["checklist"]["done"] == 4
    r = client.post(f"/api/remittances/{jid}/steps/review", headers=auth)          # preparer reviews own file
    assert r.status_code == 409 and r.json()["detail"]["error"] == "maker_checker"
    assert client.post(f"/api/remittances/{jid}/steps/udin", headers=reviewer).status_code == 409  # before the review
    assert client.post(f"/api/remittances/{jid}/steps/review", headers=reviewer).status_code == 200
    client.put(f"/api/remittances/{jid}", headers=auth, json={"udin": "26123456uatudin001"})
    assert client.post(f"/api/remittances/{jid}/steps/udin", headers=auth).status_code == 200
    assert client.post(f"/api/remittances/{jid}/steps/form15ca", headers=auth).status_code == 409   # ack missing
    client.put(f"/api/remittances/{jid}", headers=auth, json={"form15ca_ack": "UAT-15CA-ACK-1"})
    j = client.post(f"/api/remittances/{jid}/steps/form15ca", headers=auth).json()
    assert j["checklist"]["done"] == j["checklist"]["total"] == 7
    assert client.put(f"/api/remittances/{jid}", headers=auth, json={"rate": 15}).status_code == 409   # filed: locked
    # changing reviewed facts withdraws the review (after un-ticking the filing)
    client.delete(f"/api/remittances/{jid}/steps/form15ca", headers=auth)
    j = client.put(f"/api/remittances/{jid}", headers=auth, json={"rate": 15}).json()
    assert not any(s["done"] for s in j["checklist"]["steps"] if s["key"] in ("review", "udin"))


# ------------------------------------------------------------------------------------------------ appeals + register
def test_appeal_limitation_and_register_push(client, auth):
    calls = []

    def handler(req: httpx.Request):
        calls.append((req.method, req.url.path, json.loads(req.content) if req.content else None))
        return httpx.Response(201, json={"result": "created"})

    c = _client(client, auth, "UATPA1012A")
    n = client.post("/api/notices", headers=auth, json={"client_id": c["id"], "section": "143(3)", "ay": "2024-25",
                                                         "received_date": "2026-10-01"}).json()
    old_key = settings.hub_service_key
    settings.hub_service_key = "test-key"
    notice_register.set_transport(httpx.MockTransport(handler))
    try:
        r = client.post("/api/appeals", headers=auth, json={"client_id": c["id"], "notice_id": n["id"], "ay": "2024-25",
                                                            "forum": "cit_a", "order_section": "143(3)", "order_date": "2026-09-28",
                                                            "served_on": "2026-10-01", "demand_disputed": 50000})
        assert r.status_code == 201, r.text
        a = r.json()
        assert a["limitation_date"] == "2026-10-31" and a["form"] == "Form 35" and "s.249(2)" in a["limitation_rule"]
        put = [x for x in calls if x[0] == "PUT" and "/appeal/" in x[1]]
        assert put and put[0][1].endswith(f"/api/notices/sources/practax/appeal/{a['id']}")
        body = put[0][2]
        assert body["kind"] == "appeal" and body["limitation_date"] == "2026-10-31" and body["appeal_level"] == "Commissioner (Appeals)"
        bad = client.put(f"/api/appeals/{a['id']}", headers=auth, json={"client_id": c["id"], "forum": "cit_a", "served_on": "2026-10-01",
                                                                        "status": "filed"})
        assert bad.status_code == 422 and bad.json()["detail"]["error"] == "evidence_required"
        late = client.put(f"/api/appeals/{a['id']}", headers=auth, json={"client_id": c["id"], "forum": "cit_a", "served_on": "2026-10-01",
                                                                         "status": "filed", "filed_on": "2026-11-20", "ack_number": "UAT-35-1"})
        assert late.status_code == 422 and late.json()["detail"]["error"] == "delay_reason_required"
        ok = client.put(f"/api/appeals/{a['id']}", headers=auth, json={"client_id": c["id"], "forum": "cit_a", "served_on": "2026-10-01",
                                                                       "status": "filed", "filed_on": "2026-11-20", "ack_number": "UAT-35-1",
                                                                       "delay_reason": "UAT: illness of the assessee"})
        assert ok.status_code == 200 and ok.json()["filed_late"] is True
        assert client.delete(f"/api/appeals/{a['id']}", headers=auth).status_code == 204
        assert any(x[0] == "DELETE" and "/appeal/" in x[1] for x in calls)
    finally:
        settings.hub_service_key = old_key
        notice_register.set_transport(None)
    other = _client(client, auth, "UATPA1013A")
    r = client.post("/api/appeals", headers=auth, json={"client_id": other["id"], "notice_id": n["id"], "forum": "itat", "served_on": "2026-10-01"})
    assert r.status_code == 422 and r.json()["detail"]["error"] == "bad_notice"


# ------------------------------------------------------------------------------------------------ PracAudit / PracFEMA links
def test_peer_links_status_and_ok(client, auth, monkeypatch):
    c = _client(client, auth, "UATPA1014A", tax_audit_applicable=True, has_business_income=True)
    f = _itr(client, auth, c["id"])
    ta = client.get(f"/api/itr/{f['id']}/tax-audit", headers=auth).json()
    assert ta["audit_case"] is True and ta["status"] == "not_linked" and ta["due_date"] == "2026-09-30" and ta["due_source"] == "local"
    # direct client checks with a fake PracAudit / PracFEMA
    seen = []

    def handler(req: httpx.Request):
        seen.append(req.headers.get("authorization"))
        if req.url.path == "/api/engagements":
            return httpx.Response(200, json={"items": [{"id": "e1", "audit_reference": "UAT-TA-1", "status": "fieldwork",
                                                        "tax_audit_form": "3CB", "report_due_date": "2026-09-30"}]})
        if req.url.path == "/api/engagements/e1/form-3cd":
            return httpx.Response(200, json={"items": [{"clause": "1", "title": "a", "status": "done"},
                                                       {"clause": "2", "title": "b", "status": "pending"}]})
        if req.url.path == "/api/fema/transactions":
            return httpx.Response(200, json={"items": [{"id": "t1", "txn_type": "odi_investment", "counterparty": "UAT Sub",
                                                        "country": "SG", "currency": "USD", "amount_fc": 1, "amount_inr": 85,
                                                        "txn_date": "2026-05-01", "notes": "secret"}]})
        return httpx.Response(403)

    monkeypatch.setattr(settings, "pracaudit_url", "http://pracaudit.test")
    monkeypatch.setattr(settings, "pracfema_url", "http://pracfema.test")
    peer_apps.set_transport(httpx.MockTransport(handler))
    try:
        assert peer_apps.tax_audit("p1", "2025-26", None)["status"] == "not_connected"      # local mode: no token to pass on
        res = peer_apps.tax_audit("p1", "2025-26", "tok")
        assert res["status"] == "ok" and res["done"] == 1 and res["total"] == 2 and res["complete"] is False
        assert seen[-1] == "Bearer tok"
        fx = peer_apps.fema_transactions("p1", "tok")
        assert fx["items"][0]["counterparty"] == "UAT Sub" and "notes" not in fx["items"][0]
        peer_apps.set_transport(httpx.MockTransport(lambda r: httpx.Response(403)))
        assert peer_apps.tax_audit("p1", "2025-26", "tok")["status"] == "denied"
    finally:
        peer_apps.set_transport(None)
    monkeypatch.setattr(settings, "pracaudit_url", "")
    assert peer_apps.tax_audit("p1", "2025-26", "tok")["status"] == "not_configured"
    assert client.get("/api/remittances/fema-transactions", headers=auth, params={"client_id": c["id"]}).json()["status"] == "not_linked"

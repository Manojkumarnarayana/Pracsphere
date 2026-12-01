"""Routes: engagement, timeline, claims with maker-checker, CoC, meetings, plans, estate, distribution, checklists, access, tenancy."""
from __future__ import annotations

from datetime import date

import httpx

from app.config import get_settings
from app.database import SessionLocal
from app.models import AuditLog, Claim, IbcEngagement
from app.services import compliance_engine, drafts, retention

from .helpers import admit, claim, code_of, debtor, engagement, ok, step


def people(login):  # noqa: ANN001, ANN201
    return login("member", "maker@acme.test", "Maker"), login("manager", "checker@acme.test", "Checker")


def six_claims(http, eid, m, c):  # noqa: ANN001, ANN201
    ids = [claim(http, eid, m, "Bank A", "financial_secured", 6000000, security_value=4000000)["id"],
           claim(http, eid, m, "Bank B", "financial_unsecured", 3000000)["id"],
           claim(http, eid, m, "Home buyers", "financial_in_class", 1000000, class_label="Home buyers")["id"],
           claim(http, eid, m, "Holding Co", "financial_unsecured", 9000000, related_party=True)["id"],
           claim(http, eid, m, "Supplier", "operational_trade", 2000000)["id"],
           claim(http, eid, m, "Workers", "workmen", 500000, priority_amount=400000)["id"]]
    for i in ids:
        admit(http, i, c)
    return ids


def test_create_opens_checklists_and_timeline(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    t = ok(http.get(f"/api/engagements/{e['id']}/timeline", headers=m))
    rows = {r["code"]: r for r in t["sections"][0]["rows"]}
    assert rows["IBC-CIRP-PA"]["due_date"] == "2026-04-04" and rows["IBC-CIRP-PA"]["verified"] is False
    work = ok(http.get(f"/api/work?subject_id={e['id']}", headers=m))["items"]
    assert {w["kind"] for w in work} == {"cirp_admission", "cirp_filings"}


def test_commencement_required_and_party_must_exist(http, hub, login):
    m, _ = people(login)
    r = http.post("/api/engagements", headers=m, json={"reference": "X-1", "party_id": debtor(hub), "process": "cirp"})
    assert r.status_code == 422 and code_of(r) == "commencement_required"
    r = http.post("/api/engagements", headers=m, json={"reference": "X-2", "party_id": "00000000-0000-0000-0000-000000000000", "commencement_date": "2026-04-01"})
    assert r.status_code == 422 and code_of(r) == "unknown_party"


def test_engine_date_used_and_marked_with_fallback_when_down(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    hub.compliance[("IBC-CIRP-PA", "2026-27")] = {"rule_code": "IBC-CIRP-PA", "rule_version": 1, "due_date": "2026-04-06", "verified": False, "warning": "w"}
    rows = {r["code"]: r for r in ok(http.get(f"/api/engagements/{e['id']}/timeline", headers=m))["sections"][0]["rows"]}
    assert rows["IBC-CIRP-PA"]["due_date"] == "2026-04-06" and rows["IBC-CIRP-PA"]["due_source"] == "engine"
    assert rows["IBC-CIRP-CLAIMS"]["due_source"] == "local"  # no rule answered: fallback, said so
    compliance_engine._cache.clear()
    hub.down = True
    rows = {r["code"]: r for r in ok(http.get(f"/api/engagements/{e['id']}/timeline", headers=m))["sections"][0]["rows"]}
    assert rows["IBC-CIRP-PA"]["due_date"] == "2026-04-04" and rows["IBC-CIRP-PA"]["due_source"] == "local" and rows["IBC-CIRP-PA"]["due_warning"]
    hub.down = False
    compliance_engine.set_transport(hub.transport())


def test_timeline_rows_recorded_in_any_order(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    t = ok(http.put(f"/api/engagements/{e['id']}/timeline/IBC-CIRP-IM", headers=m, json={"actual_date": "2026-04-05", "reference": "IM-1"}))  # far ahead of the rest
    t = ok(http.put(f"/api/engagements/{e['id']}/timeline/IBC-CIRP-AR", headers=m, json={"not_applicable": True}))
    sec = t["sections"][0]
    rows = {r["code"]: r for r in sec["rows"]}
    assert rows["IBC-CIRP-IM"]["actual_date"] == "2026-04-05" and rows["IBC-CIRP-IM"]["due_level"] == "done"
    assert rows["IBC-CIRP-AR"]["not_applicable"] is True and sec["progress"]["done"] == 2
    r = http.put(f"/api/engagements/{e['id']}/timeline/NOT-A-ROW", headers=m, json={})
    assert r.status_code == 404


def test_extension_capped_at_90(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    assert http.patch(f"/api/engagements/{e['id']}", headers=m, json={"extension_days": 91}).status_code == 422
    ok(http.patch(f"/api/engagements/{e['id']}", headers=m, json={"extension_days": 90}))


def test_preparer_cannot_decide_own_claim(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    x = claim(http, e["id"], m, "Bank A", "financial_secured", 1000)
    assert x["form"] == "C" and x["status"] == "received" and x["you_prepared"] is True
    r = http.post(f"/api/claims/{x['id']}/decide", headers=m, json={"status": "admitted"})
    assert r.status_code == 409 and code_of(r) == "maker_checker"
    assert admit(http, x["id"], c)["amount_admitted"] == "1000.00"


def test_decision_rules(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    x = claim(http, e["id"], m, "Bank A", "financial_secured", 1000)
    d = lambda b: http.post(f"/api/claims/{x['id']}/decide", headers=c, json=b)  # noqa: E731
    assert code_of(d({"status": "partly_admitted", "amount_admitted": 400})) == "reason_required"
    assert code_of(d({"status": "partly_admitted", "amount_admitted": 1000, "reason": "x"})) == "invalid_amount"
    assert code_of(d({"status": "rejected"})) == "reason_required"
    assert code_of(d({"status": "admitted", "amount_admitted": 400})) == "use_partly_admitted"
    assert ok(d({"status": "partly_admitted", "amount_admitted": 400, "reason": "Interest not proved"}))["amount_admitted"] == "400.00"
    assert ok(d({"status": "rejected", "reason": "No proof"}))["amount_admitted"] == "0.00"


def test_late_claim_accepted_and_flagged(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    late = claim(http, e["id"], m, "Late Bank", "financial_secured", 10, received_on="2026-05-20")
    assert late["late"] is True and claim(http, e["id"], m, "On time", "financial_secured", 10, received_on="2026-04-15")["late"] is False


def test_voting_shares_through_the_api(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    six_claims(http, e["id"], m, c)
    v = ok(http.get(f"/api/engagements/{e['id']}/coc", headers=m))
    assert {x["name"]: x["share_pct"] for x in v["members"]} == {"Bank A": "60.0000", "Bank B": "30.0000", "Home buyers": "10.0000"}
    assert [x["name"] for x in v["excluded"]] == ["Holding Co"] and v["verified"] is False
    by = {x["creditor_class"]: x for x in ok(http.get(f"/api/engagements/{e['id']}/claims", headers=m))["by_class"]}
    assert by["financial_unsecured"]["count"] == 2 and by["workmen"]["admitted"] == "500000.00"


def test_meeting_snapshot_votes_and_late_creditor(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    six_claims(http, e["id"], m, c)
    mt = ok(http.post(f"/api/engagements/{e['id']}/meetings", headers=m, json={"meeting_date": "2026-05-01", "notice_date": "2026-04-29"}), 201)
    assert mt["number"] == 1 and any("shorter than 5 days" in w for w in mt["warnings"])
    assert mt["minutes_due"] == "2026-05-03" and mt["next_meeting_due"] == "2026-05-31" and mt["work"]["kind"] == "coc_meeting"
    mt = ok(http.post(f"/api/meetings/{mt['id']}/resolutions", headers=m, json={"text": "Appoint the IRP as RP", "kind": "appoint_rp"}), 201)
    res = mt["resolutions"][0]
    by = {x["name"]: x["key"] for x in mt["snapshot"]["members"]}
    u = f"/api/meetings/{mt['id']}/resolutions/{res['id']}/votes"
    assert ok(http.put(u, headers=m, json={"votes": {by["Bank A"]: "for"}}))["resolutions"][0]["passed"] is False  # 60%
    out = ok(http.put(u, headers=m, json={"votes": {by["Bank A"]: "for", by["Bank B"]: "for", by["Home buyers"]: "against"}}))
    assert out["resolutions"][0]["passed"] is True and out["resolutions"][0]["for_pct"] == "90.0000"
    assert http.put(u, headers=m, json={"votes": {"stranger": "for"}}).status_code == 422
    assert http.put(u, headers=m, json={"votes": {by["Bank A"]: "maybe"}}).status_code == 422
    # a creditor admitted later joins from admission; the meeting keeps its shares (Reg 12(3))
    admit(http, claim(http, e["id"], m, "Late Bank", "financial_secured", 10000000)["id"], c)
    assert len(ok(http.get(f"/api/meetings/{mt['id']}", headers=m))["snapshot"]["members"]) == 3
    assert len(ok(http.get(f"/api/engagements/{e['id']}/coc", headers=m))["members"]) == 4
    r = http.post(f"/api/meetings/{mt['id']}/snapshot", headers=m)
    assert r.status_code == 409 and code_of(r) == "votes_recorded"


def test_meeting_checklist_maker_checker_and_any_order(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    mt = ok(http.post(f"/api/engagements/{e['id']}/meetings", headers=m, json={"meeting_date": "2026-05-01", "notice_date": "2026-04-20"}), 201)
    w = mt["work"]
    assert mt["warnings"] == []
    sent = step(w, "minutes_sent")
    assert "maker-checker" in sent["locked_reason"]
    r = http.post(f"/api/work/{w['id']}/steps/{sent['id']}/done", headers=m, json={"evidence_value": "x"})
    assert r.status_code == 409
    held = step(w, "held")  # out of order, no lock
    assert ok(http.post(f"/api/work/{w['id']}/steps/{held['id']}/done", headers=m, json={}))["progress"]["done"] == 1
    rv = step(w, "review")
    assert http.post(f"/api/work/{w['id']}/steps/{rv['id']}/done", headers=m, json={}).status_code == 409  # preparer
    w2 = ok(http.post(f"/api/work/{w['id']}/steps/{rv['id']}/done", headers=c, json={}))
    assert step(w2, "minutes_sent")["locked_reason"] is None
    r = http.post(f"/api/work/{w['id']}/steps/{sent['id']}/done", headers=m, json={})
    assert r.status_code == 422 and code_of(r) == "evidence_required"


class FakeDesk:
    def __init__(self):  # noqa: ANN204
        self.calls = []
        self.answer = httpx.Response(201, json={"id": "d-1", "status": "draft", "url": "http://draft.test/drafts/d-1"})

    def __call__(self, req):  # noqa: ANN001, ANN204
        self.calls.append(req)
        return self.answer


def test_draft_request_and_its_failures(http, hub, login, monkeypatch):
    m, _ = people(login)
    e = engagement(http, hub, m)
    mt = ok(http.post(f"/api/engagements/{e['id']}/meetings", headers=m, json={"meeting_date": "2026-05-01"}), 201)
    u = f"/api/meetings/{mt['id']}/draft"
    r = http.post(u, headers=m, json={"kind": "notice"})
    assert r.status_code == 409 and code_of(r) == "draftdesk_not_configured"
    s = get_settings()
    monkeypatch.setattr(s, "draftdesk_url", "http://draft.test")
    monkeypatch.setattr(s, "draftdesk_service_key", "desk-key")
    desk = FakeDesk()
    drafts.set_transport(httpx.MockTransport(desk))
    try:
        desk.answer = httpx.Response(422, json={"detail": {"code": "unknown_template", "message": "x"}})
        r = http.post(u, headers=m, json={"kind": "notice"})
        assert r.status_code == 409 and code_of(r) == "draftdesk_unknown_template" and "ibc_coc_notice" in r.json()["detail"]["message"]
        desk.answer = httpx.Response(201, json={"id": "d-1", "status": "draft", "url": "http://draft.test/drafts/d-1"})
        out = ok(http.post(u, headers=m, json={"kind": "notice"}))
        assert out["notice_draft_id"] == "d-1" and out["notice_draft_url"].endswith("/drafts/d-1")
        q = desk.calls[-1]
        assert q.headers["idempotency-key"] == f"pracibc:{mt['id']}:notice" and q.headers["x-prac-service-key"] == "desk-key" and q.headers["x-prac-tenant"]
    finally:
        drafts.set_transport(None)


def test_plans_warn_and_viewer_sees_no_amounts(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    ok(http.patch(f"/api/engagements/{e['id']}", headers=m, json={"liquidation_value": 5000000, "fair_value": 7000000}))
    a = ok(http.post(f"/api/engagements/{e['id']}/applicants", headers=m, json={"name": "UAT Applicant", "s29a_status": "ineligible"}), 201)
    p = ok(http.post(f"/api/engagements/{e['id']}/plans", headers=m, json={"applicant_id": a["id"], "plan_value": 4000000, "to_operational": 10,
                                                                         "oc_liquidation_amount": 100, "status": "approved_by_coc"}), 201)
    assert len(p["warnings"]) == 4 and p["status"] == "approved_by_coc"  # warnings, never a lock
    v = login("viewer")
    seen = ok(http.get(f"/api/engagements/{e['id']}/applicants", headers=v))
    assert seen["plans"][0]["status"] == "approved_by_coc" and "plan_value" not in seen["plans"][0] and seen["amounts_visible"] is False
    d = ok(http.get(f"/api/engagements/{e['id']}", headers=v))
    assert "liquidation_value" not in d and "fair_value" not in d and "notes" not in d
    with SessionLocal() as db:
        assert not [x for x in db.query(AuditLog).all() if "5000000" in x.summary]


def test_plan_from_another_engagement_refused(http, hub, login):
    m, _ = people(login)
    e1, e2 = engagement(http, hub, m), engagement(http, hub, m, reference="UAT-2")
    a = ok(http.post(f"/api/engagements/{e1['id']}/applicants", headers=m, json={"name": "UAT Applicant"}), 201)
    r = http.post(f"/api/engagements/{e2['id']}/plans", headers=m, json={"applicant_id": a["id"]})
    assert r.status_code == 422 and code_of(r) == "wrong_engagement"


def test_liquidation_date_opens_filings_and_second_timeline(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    ok(http.patch(f"/api/engagements/{e['id']}", headers=m, json={"liquidation_date": "2026-10-01", "status": "in_liquidation"}))
    t = ok(http.get(f"/api/engagements/{e['id']}/timeline", headers=m))
    assert [s["key"] for s in t["sections"]] == ["cirp", "liquidation"]
    assert "liquidation_filings" in {w["kind"] for w in ok(http.get(f"/api/work?subject_id={e['id']}", headers=m))["items"]}
    ok(http.patch(f"/api/engagements/{e['id']}", headers=m, json={"liquidation_date": "2026-10-02"}))
    assert sum(w["kind"] == "liquidation_filings" for w in ok(http.get(f"/api/work?subject_id={e['id']}", headers=m))["items"]) == 1


def test_estate_totals_exclude_section_36_assets_and_distribute_by(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m, process="liquidation", liquidation_date="2026-10-01")
    u = f"/api/engagements/{e['id']}/estate"
    a = ok(http.post(u, headers=m, json={"description": "UAT plant", "category": "plant_machinery", "valuation": 900, "realised_amount": 800, "realised_on": "2026-11-01"}), 201)
    ok(http.post(u, headers=m, json={"description": "UAT gratuity fund", "excluded": True, "excluded_reason": "s.36(4)", "realised_amount": 500}), 201)
    assert a["distribute_by"] == "2026-11-16"
    out = ok(http.get(u, headers=m))
    assert out["total_realised"] == "800.00"
    v = ok(http.get(u, headers=login("viewer")))
    assert "total_realised" not in v and "realised_amount" not in v["items"][0]


def test_distribution_run_from_claims_and_maker_checker(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    six_claims(http, e["id"], m, c)
    r = ok(http.post(f"/api/engagements/{e['id']}/waterfall-runs", headers=m, json={
        "label": "UAT run", "proceeds": 10000000, "cirp_costs": 500000, "liquidation_costs": 500000, "liquidator_fee": 0,
        "lines": [{"tier": "h", "claimant": "Equity", "amount": 100}]}), 201)
    t = {x["tier"]: x for x in r["result"]["tiers"]}
    # (b): workmen 4 lakh, Bank A 40 lakh up to its security; (d): Bank A balance 20, Bank B 30, buyers 10, Holding Co 90 lakh
    assert t["a"]["gross"] == "1000000.00" and t["b"]["gross"] == "4400000.00" and t["d"]["claimed"] == "15000000.00" and t["d"]["gross"] == "4600000.00"
    assert t["h"]["gross"] == "0.00" and r["status"] == "draft"
    u = f"/api/waterfall-runs/{r['id']}/approve"
    x = http.post(u, headers=m)
    assert x.status_code == 409 and code_of(x) == "maker_checker"
    assert ok(http.post(u, headers=c))["status"] == "approved"
    bad = http.post(f"/api/engagements/{e['id']}/waterfall-runs", headers=m, json={"proceeds": 1, "use_claims": False, "lines": [{"tier": "a", "claimant": "x", "amount": 1}]})
    assert bad.status_code == 422 and code_of(bad) == "invalid_line"
    assert http.get(f"/api/engagements/{e['id']}/waterfall-runs", headers=login("viewer")).status_code == 403


def test_viewer_cannot_write_and_no_grant_is_refused(http, hub, login):
    m, _ = people(login)
    e = engagement(http, hub, m)
    v = login("viewer")
    ok(http.get(f"/api/engagements/{e['id']}", headers=v))
    assert http.post(f"/api/engagements/{e['id']}/claims", headers=v, json={}).status_code == 403
    assert http.put(f"/api/engagements/{e['id']}/timeline/IBC-CIRP-PA", headers=v, json={}).status_code == 403
    r = http.get("/api/engagements", headers=login(None))
    assert r.status_code == 403 and r.json()["error"] == "app_access_denied"


def test_other_tenant_looks_missing(http, hub, login):
    m, _ = people(login)
    with SessionLocal() as db:
        x = IbcEngagement(tenant_id="other-firm", party_id="p", reference="SECRET-OTHER")
        db.add(x)
        db.flush()
        cl = Claim(tenant_id="other-firm", engagement_id=x.id, claimant_name="Other claimant", creditor_class="other", received_on=date(2026, 4, 1), amount_claimed=1)
        db.add(cl)
        db.commit()
        xid, cid = str(x.id), str(cl.id)
    for path in (f"/api/engagements/{xid}", f"/api/engagements/{xid}/timeline", f"/api/engagements/{xid}/claims", f"/api/engagements/{xid}/coc"):
        assert http.get(path, headers=m).status_code == 404, path
    assert http.post(f"/api/claims/{cid}/decide", headers=m, json={"status": "admitted"}).status_code == 404
    assert "SECRET-OTHER" not in http.get("/api/engagements", headers=m).text
    assert "Other claimant" not in http.get("/api/search?q=Other", headers=m).text


def test_search_contract(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    claim(http, e["id"], m, "UAT Searchable Bank", "financial_secured", 777)
    s = ok(http.get("/api/search?q=Searchable", headers=m))
    assert s["app_key"] == "pracibc" and s["types"] == ["engagement", "claim"] and s["items"][0]["type"] == "claim"
    assert s["items"][0]["url"].startswith("/engagements/") and "777" not in str(s)
    assert ok(http.get("/api/search?q=UAT-GAP1", headers=m))["items"][0]["type"] == "engagement"
    assert http.get("/api/search?q=x", headers=m).status_code == 422
    assert http.get("/api/search?q=abc&types=plan", headers=m).status_code == 422
    assert http.get("/api/search?q=abc", headers=login(None)).status_code == 403
    assert http.get("/api/manifest").json()["search"]["types"] == ["engagement", "claim"]


def test_deadlines_and_dashboard(http, hub, login):
    m, c = people(login)
    e = engagement(http, hub, m)
    claim(http, e["id"], m, "Pending", "financial_secured", 1)
    ok(http.put(f"/api/engagements/{e['id']}/timeline/IBC-CIRP-PA", headers=m, json={"actual_date": "2026-04-03"}))
    items = ok(http.get("/api/deadlines?days=400", headers=m))["items"]
    assert items and "IBC-CIRP-PA" not in [x["code"] for x in items] and all(x["verified"] is False for x in items)
    d = ok(http.get("/api/dashboard", headers=m))
    assert d["cirp"] == 1 and d["claims_pending"] == 1 and d["open_work"] == 2


def test_rules_page_is_cited_and_unverified(http, login):
    r = ok(http.get("/api/rules", headers=login("viewer")))
    assert r["verified"] is False and len(r["sections"]) == 3 and {x["pct"] for x in r["thresholds"]} == {51, 66, 90}
    assert all("UNVERIFIED" in x["citation"] for s in r["sections"] for x in s["rows"])


def test_retention_classes_and_purge_dry_run(http, hub, login):
    m, _ = people(login)
    engagement(http, hub, m)
    keys = {c.key for c in retention.classes()}
    assert keys == {"engagements_ended", "work_items_finished"}
    out = ok(http.get("/api/governance/retention", headers=login("manager", "mgr@acme.test")))
    assert {c["key"] for c in out["classes"]} == keys and all(c["verified"] is False for c in out["classes"])

"""PracLicenses through the API: register, obligations, renewal checklist, application checklist that adds the licence."""
from __future__ import annotations

from datetime import timedelta

from app.services.dates import today_ist

from .helpers import code_of, company, ok

from .portal_helpers import portal_on  # noqa: E402  (gap1 P1-03: feeds need the tenant and a shared party)


def _heads(login):  # noqa: ANN001, ANN202
    return {"m": login("member", "prep@acme.test", "Pia Preparer"), "r": login("member", "rev@acme.test", "Ravi Reviewer"),
            "v": login("viewer", "v@acme.test", "Vani Viewer")}


def _finish(http, w, h, values=None):  # noqa: ANN001, ANN202
    values = values or {}
    for st in w["steps"]:
        if st["done"] or st["not_applicable"]:
            continue
        body = {"evidence_value": values.get(st["key"], "REF-1")} if st["evidence"] in ("reference", "document") else {}
        w = ok(http.post(f"/api/work/{w['id']}/steps/{st['id']}/done", headers=h["r"] if st["evidence"] == "review" else h["m"], json=body))
    return w


def test_register_obligations_and_renewal(http, hub, login, fake_auth, monkeypatch):
    h = _heads(login)
    party = company(hub)
    t = today_ist()
    x = ok(http.post("/api/licenses", headers=h["m"], json={"party_id": party, "license_type": "fssai_licence", "license_no": "13626999000123",
                                                           "valid_from": str(t - timedelta(days=350))}), 201)
    assert x["authority"].startswith("Food Safety") and x["renewal_lead_days"] == 30 and x["standing"] == "renewal_due"
    assert x["obligations"][0]["title"].startswith("Annual return")
    o = ok(http.post(f"/api/obligations/{x['obligations'][0]['id']}/done", headers=h["m"], json={"reference": "D1-2026"}))
    assert o["next"]["due_date"][:4] == str(int(o["done"]["due_date"][:4]) + 1)
    assert code_of(http.post(f"/api/obligations/{o['done']['id']}/done", headers=h["m"], json={})) == "already_done"
    w = ok(http.post(f"/api/licenses/{x['id']}/renew", headers=h["m"]), 201)
    assert code_of(http.post(f"/api/licenses/{x['id']}/renew", headers=h["m"])) == "renewal_open"
    w = ok(http.get(f"/api/work/{w['id']}", headers=h["m"]))
    assert w["due_date"] == x["renewal_due"]
    old_until = x["valid_until"]
    _finish(http, w, h, {"renewed": "vault-doc-9"})
    x2 = ok(http.get(f"/api/licenses/{x['id']}", headers=h["v"]))
    assert x2["valid_until"] > old_until and x2["standing"] == "active" and x2["vault_document_id"] == "vault-doc-9"
    dl = ok(http.get("/api/deadlines?days=730", headers=h["v"]))["items"]
    assert {d["kind"] for d in dl} >= {"expiry", "obligation"}
    feed = ok(http.get(f"/api/portal/parties/{party}/licenses", headers=portal_on(http, h["m"], party, fake_auth.tenant_id, monkeypatch)))["items"]
    assert feed[0]["license_no"] == "13626999000123"
    rep = http.get("/api/reports/licenses.xlsx", headers=h["v"])
    assert rep.status_code == 200 and rep.content[:2] == b"PK"


def test_new_licence_checklist_adds_to_register(http, hub, login):
    h = _heads(login)
    party = company(hub)
    w = ok(http.post("/api/work", headers=h["m"], json={"kind": "licence_new", "party_id": party,
                                                       "data": {"license_type": "trade_licence", "license_no": "GHMC/TL/2026/555",
                                                                "valid_from": "2026-11-01"}}), 201)
    granted = next(s for s in w["steps"] if s["key"] == "granted")
    assert granted["locked_reason"] is None  # receiving the licence is not maker-checker gated; any order
    w = _finish(http, w, h, {"granted": "vault-lic-1"})
    assert w["subject_type"] == "license" and w["subject_id"] and w["status"] == "done"
    x = ok(http.get(f"/api/licenses/{w['subject_id']}", headers=h["v"]))
    assert x["license_no"] == "GHMC/TL/2026/555" and x["valid_until"] == "2027-10-31" and x["authority"].startswith("Greater Hyderabad")


def test_validation_dashboard_and_levels(http, hub, login):
    h = _heads(login)
    party = company(hub)
    assert code_of(http.post("/api/licenses", headers=h["m"], json={"party_id": party, "license_type": "nope"})) == "invalid_type"
    assert code_of(http.post("/api/licenses", headers=h["m"], json={"party_id": party, "license_type": "fire_noc", "valid_from": "2026-05-01",
                                                                   "valid_until": "2026-04-01"})) == "invalid_dates"
    ok(http.post("/api/licenses", headers=h["m"], json={"party_id": party, "license_type": "fire_noc", "valid_until": "2025-01-01"}), 201)
    ok(http.post("/api/licenses", headers=h["m"], json={"party_id": party, "license_type": "udyam", "license_no": "UDYAM-TS-02-0012345"}), 201)
    d = ok(http.get("/api/dashboard", headers=h["v"]))
    assert d["total"] == 2 and d["expired"] == 1 and d["active"] == 1
    exp = ok(http.get("/api/licenses?standing=expired", headers=h["v"]))
    assert exp["total"] == 1
    assert http.post("/api/licenses", headers=h["v"], json={"party_id": party, "license_type": "udyam"}).status_code == 403
    assert len(ok(http.get("/api/license-types", headers=h["v"]))["items"]) >= 18

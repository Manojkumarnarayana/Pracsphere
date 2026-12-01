"""Contract 28: PracFinancials's final statements into a CMA report's actual years, pracROC's company master into the
company details. PracFinancials and pracROC are in-process fakes answering in their real feed shapes
(PracFinancials `routers/sync.py` + `services/integrations.statements_feed`, pracROC `platform/companies_feed.py`)."""
from __future__ import annotations

import httpx
import pytest
from sqlalchemy import select

from app import peers
from app.cma import statements_map
from app.config import get_settings
from app.database import SessionLocal
from app.models import AuditLog

from .test_cma_api import COMPANY, ok

PARTY = "11111111-2222-3333-4444-555555555555"
CIN = "U51909TG2020PTC140001"
FIN_CO = "aaaaaaaa-0000-0000-0000-000000000001"


def _items(d: dict) -> list[dict]:
    return [{"code": c, "label": c.replace("_", " ").capitalize(), "amount": f"{d.get(c, 0):.2f}"} for c in (
        "share_capital", "reserves_surplus", "lt_borrowings", "trade_payables_others", "other_current_liabilities", "ppe",
        "inventories", "trade_receivables", "cash_equivalents", "st_loans_advances", "revenue_operations", "other_income",
        "purchases", "inventory_change", "employee_benefits", "finance_costs", "depreciation", "other_expenses")]


# FY 2024-25: PracFinancials's own test company (SHEL-B shape): balanced, PBT = PAT = -2,63,000, opening surplus 4,12,000.
FY25 = {"share_capital": 1000000, "reserves_surplus": 149000, "lt_borrowings": 600000, "trade_payables_others": 410000,
        "other_current_liabilities": 78000, "ppe": 630000, "inventories": 380000, "trade_receivables": 620000,
        "cash_equivalents": 565000, "st_loans_advances": 42000, "revenue_operations": 5600000, "other_income": 12000,
        "purchases": 4380000, "inventory_change": 0, "employee_benefits": 960000, "finance_costs": 80000, "depreciation": 95000,
        "other_expenses": 360000}
LEDGERS25 = {"reserves_surplus": [{"label": "Profit and Loss A/c", "amount": "412000.00"}],
             "lt_borrowings": [{"label": "HDFC Term Loan", "amount": "600000.00"}],
             "other_current_liabilities": [{"label": "GST Payable", "amount": "60000.00"}, {"label": "TDS Payable", "amount": "18000.00"}],
             "cash_equivalents": [{"label": "Cash", "amount": "25000.00"}, {"label": "HDFC Bank Current A/c", "amount": "540000.00"}],
             "st_loans_advances": [{"label": "TDS Receivable", "amount": "42000.00"}],
             "other_income": [{"label": "Interest Received", "amount": "12000.00"}],
             "finance_costs": [{"label": "Bank Charges", "amount": "8000.00"}, {"label": "Interest on Term Loan", "amount": "72000.00"}]}
# FY 2023-24: only as the comparative column of FY 2024-25 (no working file of its own). PBT 3,50,000, tax 87,500.
FY24 = {"share_capital": 1000000, "reserves_surplus": 412000, "lt_borrowings": 700000, "trade_payables_others": 300000,
        "other_current_liabilities": 50000, "ppe": 725000, "inventories": 380000, "trade_receivables": 700000,
        "cash_equivalents": 600000, "st_loans_advances": 57000, "revenue_operations": 5000000, "purchases": 4000000,
        "inventory_change": -100000, "employee_benefits": 400000, "finance_costs": 50000, "depreciation": 80000,
        "other_expenses": 220000}


class FakeApps:
    def __init__(self):
        self.calls: list[tuple[str, str, dict, dict]] = []
        self.final = {"2024-25"}

    def transport(self, app: str) -> httpx.MockTransport:
        return httpx.MockTransport(lambda req: self.handle(app, req))

    def handle(self, app: str, req: httpx.Request) -> httpx.Response:
        p, params = req.url.path, dict(req.url.params)
        self.calls.append((app, p, params, dict(req.headers)))
        if app == "pracfinancials" and p == "/api/sync/companies":
            if params.get("party_id") not in (None, PARTY) or params.get("cin") not in (None, CIN):
                return httpx.Response(200, json={"items": []})
            return httpx.Response(200, json={"items": [{"id": FIN_CO, "name": "Pracsphere Test Traders Private Limited", "cin": CIN,
                                                        "hub_party_id": PARTY, "years": [
                                                            {"financial_year": "2024-25", "status": "final", "final": "2024-25" in self.final}]}]})
        if app == "pracfinancials" and p == f"/api/sync/companies/{FIN_CO}/statements":
            fy = params["fy"]
            if fy != "2024-25":
                return httpx.Response(404, json={"detail": {"code": "no_working_file", "message": f"PracFinancials has no working file for FY {fy}."}})
            if fy not in self.final:
                return httpx.Response(409, json={"detail": {"code": "no_final_version", "message": f"The FY {fy} statements are not final yet in PracFinancials."}})
            return httpx.Response(200, json={
                "company": {"id": FIN_CO, "name": "Pracsphere Test Traders Private Limited", "cin": CIN}, "financial_year": fy,
                "version": {"version_no": 3, "status": "final", "content_sha256": "ab" * 32},
                "items": _items(FY25), "ledgers": LEDGERS25,
                "totals": {"total_assets": "2237000.00", "pbt": "-263000.00", "current_tax": "0.00", "deferred_tax": "0.00", "pat": "-263000.00"},
                "prior": {"available": True, "source": "final_version", "financial_year": "2023-24", "items": _items(FY24),
                          "totals": {"total_assets": "2462000.00", "pbt": "350000.00", "current_tax": "87500.00", "deferred_tax": "0.00",
                                     "pat": "262500.00"}}})
        if app == "pracroc" and p == "/api/int/companies":
            assert req.headers.get("x-prac-service-key") == "key-pracroc"
            return httpx.Response(200, json={"owner": "pracroc", "items": [{
                "name": "PRACSPHERE TEST TRADERS PRIVATE LIMITED", "entity_type": "PRIVATE_LIMITED", "cin": CIN,
                "registered_office": ["Plot 7, Test Road", "Madhapur", "Hyderabad, Telangana - 500081"]}]})
        return httpx.Response(404, json={"detail": {"code": "not_found", "message": p}})


@pytest.fixture()
def apps(monkeypatch):
    fake = FakeApps()
    s = get_settings()
    for app in peers.PEERS:
        monkeypatch.setattr(s, f"{app}_url", f"http://{app}.test")
        monkeypatch.setattr(s, f"{app}_service_key", f"key-{app}")
        peers.set_transport(app, fake.transport(app))
    yield fake
    for app in peers.PEERS:
        peers.set_transport(app, None)


def _report(http, h, **company):
    body = {"company": {**COMPANY, "business_type": "Trading", **company}, "party_id": PARTY,
            "party_snapshot": {"party_id": PARTY, "name": "Pracsphere Test Traders Private Limited", "entity_type": "company",
                               "primary_identifier": CIN}}
    return ok(http.post("/api/reports", json=body, headers=h), 201)


def test_mapping_keeps_every_rupee_and_splits_by_ledger():
    m = statements_map.map_year(_items(FY25), LEDGERS25, {"current_tax": "0", "deferred_tax": "0"}, "Trading")
    v = m["values"]
    assert v["cl.other_statutory_liabilities"] == 78000 and v["cl.other_current_liabilities"] == 0  # GST / TDS payable
    assert v["ca.advance_tax"] == 42000 and v["non_op_income.interest_dividends"] == 12000
    assert v["nw.pl_surplus"] == 149000  # the surplus ledger is the opening balance: the line, not the ledger, is kept
    assert v["fa.gross_block"] - v["fa.depreciation_current_year"] == 630000 and v["cos.depreciation"] == 95000
    assert v["cos.closing_fg"] == v["cos.opening_fg"] == v["ca.finished_goods"] == 380000
    assert v["tl.term_loans"] == 600000 and v["interest_finance_cost"] == 80000
    # ledgers that do not fit inside the line stay on the default row, with a note
    m2 = statements_map.map_year(_items(FY25), {"other_current_liabilities": [{"label": "GST Payable", "amount": "90000"}]}, {}, "Trading")
    assert m2["values"]["cl.other_current_liabilities"] == 78000 and any("do not fit" in n for n in m2["notes"])
    # manufacturing-only rules
    items = _items({**FY25, "other_expenses": 360000})
    led = {"other_expenses": [{"label": "Power and Fuel", "amount": "60000"}]}
    assert statements_map.map_year(items, led, {}, "Manufacturing")["values"]["cos.power_fuel"] == 60000
    assert statements_map.map_year(items, led, {}, "Trading")["values"]["cos.power_fuel"] == 0
    assert statements_map.constitution_of("PRIVATE_LIMITED") == "Company" and statements_map.constitution_of("llp") == "Partnership/LLP"


def test_preview_and_apply_statements(http, login, apps):
    m, v = login("member"), login("viewer")
    rep = _report(http, m)
    rid = rep["id"]
    src = ok(http.get(f"/api/reports/{rid}/import/statements/sources", headers=v))
    assert src["connected"] and src["companies"][0]["match"] == "client" and src["companies"][0]["covers"] == ["2024-25"]
    assert [y["financial_year"] for y in src["actual_years"]] == ["2023-24", "2024-25"]
    pv = ok(http.post(f"/api/reports/{rid}/import/statements/preview", json={"company_id": FIN_CO}, headers=v))
    y24, y25 = pv["years"]
    assert y25["source"] == "final" and y25["version"]["version_no"] == 3 and y25["checks"]["ok"], y25["checks"]
    assert y25["checks"]["pbt"] == {"statements": -263000.0, "cma": -263000.0, "ok": True}
    assert y24["source"] == "comparative" and y24["checks"]["ok"] and y24["checks"]["pat"]["cma"] == 262500.0
    assert "previous-year column" in y24["notes"][0] and y25["has_figures"] is False and pv["can_apply"]
    assert any(line["source"] == "Other current liabilities: GST Payable" and line["key"] == "cl.other_statutory_liabilities"
               for line in y25["lines"])
    # every call carried this app's key and the firm
    assert all(c[3].get("x-prac-service-key") == "key-pracfinancials" and c[3].get("x-prac-tenant") == "acme"
               for c in apps.calls if c[0] == "pracfinancials")

    assert http.post(f"/api/reports/{rid}/import/statements/apply", json={"company_id": FIN_CO, "fy_ends": [2025]},
                     headers=v).status_code == 403
    assert http.post(f"/api/reports/{rid}/import/statements/apply", json={"company_id": FIN_CO, "fy_ends": [2027]},
                     headers=m).status_code == 422
    d = ok(http.post(f"/api/reports/{rid}/import/statements/apply", json={"company_id": FIN_CO, "fy_ends": [2024, 2025]}, headers=m))
    assert d["actuals"]["gross_sales.domestic"] == [5000000, 5600000] and d["actuals"]["provision_for_taxes"] == [87500, 0]
    assert d["imports"]["2025"]["version_no"] == 3 and d["imports"]["2024"]["source"] == "comparative"
    assert d["headline"]["actuals_balanced"] and d["headline"]["pat_last_actual"] == -263000
    res = ok(http.get(f"/api/reports/{rid}/results", headers=v))
    assert all(s["balanced"] for s in res["strip"][:2])
    with SessionLocal() as db:
        row = db.scalars(select(AuditLog).where(AuditLog.action == "cma_report.statements_imported")).one()
        assert "FY 2023-24, 2024-25" in row.summary
    # a later preview shows the figures are already in and nothing would change
    again = ok(http.post(f"/api/reports/{rid}/import/statements/preview", json={"company_id": FIN_CO}, headers=v))
    assert again["years"][1]["has_figures"] and again["years"][1]["changed_lines"] == 0


def test_year_without_final_statements_cannot_be_applied(http, login, apps):
    m = login("member")
    apps.final = set()
    rep = _report(http, m)
    pv = ok(http.post(f"/api/reports/{rep['id']}/import/statements/preview", json={"company_id": FIN_CO}, headers=m))
    assert [y["source"] for y in pv["years"]] == [None, None] and "not final" in pv["years"][1]["reason"] and not pv["can_apply"]
    r = http.post(f"/api/reports/{rep['id']}/import/statements/apply", json={"company_id": FIN_CO, "fy_ends": [2025]}, headers=m)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "no_statements"


def test_not_connected_says_so(http, login):
    m = login("member")
    rep = _report(http, m)
    src = ok(http.get(f"/api/reports/{rep['id']}/import/statements/sources", headers=m))
    assert src["connected"] is False and "PRACFINANCIALS_URL" in src["message"]
    st = ok(http.get("/api/integrations", headers=m))
    assert {a["app"]: a["connected"] for a in st["apps"]} == {"pracfinancials": False, "pracroc": False}
    sug = ok(http.get(f"/api/reports/{rep['id']}/import/company", headers=m))
    assert sug["sources"][0] == {"app": "pracroc", "name": "pracROC", "connected": False,
                                 "message": "pracROC is not connected (PRACROC_URL, PRACROC_SERVICE_KEY with scope companies)."}


def test_company_details_from_pracroc(http, login, apps):
    m = login("member")
    rep = _report(http, m, address="", constitution="Partnership/LLP")
    sug = ok(http.get(f"/api/reports/{rep['id']}/import/company", headers=m))
    assert sug["suggested"]["address"] == {"value": "Plot 7, Test Road, Madhapur, Hyderabad, Telangana - 500081", "from": "pracROC"}
    assert sug["changes"]["constitution"] == "Company" and sug["changes"]["name"] == "PRACSPHERE TEST TRADERS PRIVATE LIMITED"
    assert ("pracroc", "/api/int/companies", {"cin": CIN, "party_id": PARTY}) in [c[:3] for c in apps.calls]

"""gap1 P1-07: the PracTax compliance calendar takes due dates from the PracHub compliance engine; local table as fallback."""
from __future__ import annotations

import httpx
import pytest

from app import compliance_engine as CE
from app.config import settings


@pytest.fixture()
def hub(monkeypatch):
    monkeypatch.setattr(settings, "hub_url", "http://hub.test")
    monkeypatch.setattr(settings, "hub_service_key", "hub-key")
    yield
    CE.set_transport(None)


def _transport(items, calls, fail=False):
    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if fail:
            raise httpx.ConnectError("hub down")
        fy = req.url.params["fy"]
        return httpx.Response(200, json={"items": [i for i in items if i.pop("_fy", fy) == fy]})
    return httpx.MockTransport(handler)


def _events(client, auth, firm):
    r = client.get("/api/calendar", headers=auth, params={"client_id": firm["id"], "fy": "2026-27"})
    assert r.status_code == 200, r.text
    return r.json()["items"] if isinstance(r.json(), dict) else r.json()


def test_tax_key_mapping():
    fy = "2026-27"
    assert CE.tax_key({"category": "advance_tax", "code": "AT2"}, fy, "audit") == ("IT-ADVTAX", "2026-27-Q2")
    assert CE.tax_key({"category": "tds_deposit", "code": "2027-03"}, fy, "audit") == ("TDS-DEPOSIT", "2027-03")
    assert CE.tax_key({"category": "tds_return", "code": "26Q-Q4", "form": "26Q", "quarter": "Q4"}, fy, "audit") == ("TDS-STMT-NONSALARY", "2026-27-Q4")
    assert CE.tax_key({"category": "tds_return", "code": "27Q-Q4", "form": "27Q", "quarter": "Q4"}, fy, "audit")[0] is None
    assert CE.tax_key({"category": "tds_certificate", "code": "16A-Q1"}, fy, "audit") == ("TDS-CERT-NONSALARY", "2026-27-Q1")
    assert CE.tax_key({"category": "itr", "code": "ITR"}, fy, "non_audit_business") == ("IT-ITR-NONAUDIT-BUS", fy)
    assert CE.tax_key({"category": "itr", "code": "ITR"}, fy, "transfer_pricing") == (None, fy)
    assert CE.tax_key({"category": "itr", "code": "ITR-LAST"}, fy, "audit") == (None, None)


def test_calendar_uses_engine_date_and_keeps_keys(client, auth, firm, hub):
    calls: list = []
    CE.set_transport(_transport([{"rule_code": "TDS-DEPOSIT", "period": "2026-05", "due_date": "2026-06-10", "rule_version": 1,
                                  "verified": False, "warning": "unverified",
                                  "extension": {"reference": "UAT-GAP1-P1-07 circular", "new_due_date": "2026-06-10"}}], calls))
    evs = _events(client, auth, firm)
    may = next(e for e in evs if e["category"] == "tds_deposit" and e["code"] == "2026-05")
    assert may["due_date"] == "2026-06-10" and may["due_source"] == "engine" and may["extension"]
    assert may["key"] == "tds_deposit:2026-05:2026-06-07"  # key keeps the local date: earlier completions still match
    jun = next(e for e in evs if e["category"] == "tds_deposit" and e["code"] == "2026-06")
    assert jun["due_source"] == "local" and "local table" in jun["due_warning"]
    assert calls and "TDS-DEPOSIT" in calls[0].url.params["rule_codes"]


def test_calendar_falls_back_when_hub_down(client, auth, firm, hub):
    CE.set_transport(_transport([], [], fail=True))
    evs = _events(client, auth, firm)
    assert evs and all(e["due_source"] == "local" for e in evs)

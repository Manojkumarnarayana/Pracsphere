"""gap1 P1-07: pracROC annual filings take due dates (FY-based) and extensions (AGM-based) from the PracHub compliance
engine; the local rule files stay the fallback."""
from datetime import date

import httpx
import pytest

from app.compliance import hub_engine
from app.compliance.evaluator import evaluate_rule
from app.core.config import settings

CTX = {"entity_type": "COMPANY", "company_subtype": "PRIVATE", "agm_date": date(2026, 9, 25), "fy_end": date(2026, 3, 31)}


@pytest.fixture()
def hub(monkeypatch):
    calls: list = []
    items = [
        {"rule_code": "ROC-AGM", "period": "2025-26", "due_date": "2026-09-30", "rule_version": 1, "verified": False,
         "warning": "unverified", "extension": None},
        {"rule_code": "ROC-AOC4", "period": "2025-26", "due_date": "2026-11-15", "rule_version": 1, "verified": False,
         "warning": "unverified", "extension": {"reference": "UAT-GAP1-P1-07 MCA circular", "new_due_date": "2026-11-15"}},
        {"rule_code": "ROC-MGT7", "period": "2025-26", "due_date": "2026-11-29", "rule_version": 1, "verified": False,
         "warning": "unverified", "extension": None},
    ]

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return httpx.Response(200, json={"items": items})

    monkeypatch.setattr(settings, "hub_url", "http://hub.test")
    monkeypatch.setattr(settings, "hub_service_key", "hub-key")
    hub_engine.set_transport(httpx.MockTransport(handler))
    yield calls
    hub_engine.set_transport(None)


def test_engine_dates_and_extensions(hub):
    agm = evaluate_rule("CO_AGM", CTX, today=date(2026, 9, 1))
    assert agm["due_date"] == "2026-09-30" and agm["engine"]["due_source"] == "engine"
    aoc4 = evaluate_rule("CO_AOC4", CTX, today=date(2026, 9, 1))
    assert aoc4["statutory_due_date"] == "2026-10-25" and aoc4["due_date"] == "2026-11-15"
    assert aoc4["extension"]["source"] == "UAT-GAP1-P1-07 MCA circular" and aoc4["days_remaining"] == 75
    mgt7 = evaluate_rule("CO_MGT7", CTX, today=date(2026, 9, 1))
    assert mgt7["due_date"] == "2026-11-24" and mgt7["engine"]["due_source"] == "local_agm"  # recorded AGM date stands
    assert hub and hub[0].url.params["fy"] == "2025-26"


def test_unmapped_rule_untouched(hub):
    r = evaluate_rule("CO_DIR12", {"entity_type": "COMPANY", "event_date": date(2026, 9, 30)}, today=date(2026, 10, 5))
    assert r["due_date"] == "2026-10-30" and "engine" not in r


def test_no_hub_keeps_local():
    r = evaluate_rule("CO_AOC4", CTX, today=date(2026, 9, 1))
    assert r["due_date"] == "2026-10-25" and r["engine"]["due_source"] == "local" and "local table" in r["engine"]["due_warning"]

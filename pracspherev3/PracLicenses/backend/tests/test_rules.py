"""Table tests for the licence rules (services/licrules.py)."""
from __future__ import annotations

from datetime import date

from app.services import licrules as r

D = date.fromisoformat


def test_default_validity_and_renewal_window():
    assert r.default_valid_until("trade_licence", D("2026-04-01")) == D("2027-03-31")
    assert r.default_valid_until("iec", D("2026-04-01")) is None
    assert r.renewal_due(D("2027-03-31"), 30) == D("2027-03-01") and r.renewal_due(None, 30) is None


def test_licence_state():
    t = D("2026-11-02")
    assert r.licence_state("active", D("2027-03-31"), 30, t) == "active"
    assert r.licence_state("active", D("2026-11-20"), 30, t) == "renewal_due"
    assert r.licence_state("active", D("2026-10-31"), 30, t) == "expired"
    assert r.licence_state("active", None, 30, t) == "no_expiry"
    assert r.licence_state("applied", None, 30, t) == "applied"


def test_occurrences_and_recurrence():
    assert r.next_occurrence("05-31", D("2026-11-02")) == D("2027-05-31")
    assert r.next_occurrence("12-31", D("2026-11-02")) == D("2026-12-31")
    assert r.next_due(D("2026-06-30"), "yearly") == D("2027-06-30") and r.next_due(D("2026-01-31"), "quarterly") == D("2026-04-30")
    assert r.next_due(D("2026-01-31"), "none") is None
    assert r.quarter_end_plus(D("2026-11-02"), 15) == D("2027-01-15")
    assert r.quarter_end_plus(D("2026-10-10"), 15) == D("2026-10-15")


def test_renewed_until():
    assert r.renewed_until("trade_licence", D("2027-03-31"), D("2027-03-10")) == D("2028-03-31")
    assert r.renewed_until("trade_licence", D("2027-03-31"), D("2027-05-10")) == D("2028-05-09")  # renewed after expiry
    assert r.renewed_until("iec", None, D("2027-05-10")) is None


def test_catalogue_defaults_obligations():
    obs = r.default_obligations("fssai_licence", D("2026-11-02"))
    assert obs == [{"title": "Annual return (Form D-1) for manufacturers / importers", "due_date": D("2027-05-31"), "recurrence": "yearly"}]
    assert all(v["label"] and "lead_days" in v for v in r.CATALOGUE.values())

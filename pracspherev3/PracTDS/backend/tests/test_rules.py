"""Table tests for the TDS / TCS rules (services/tdsrules.py)."""
from __future__ import annotations

from datetime import date

import pytest

from app.services import tdsrules as r

D = date.fromisoformat


@pytest.mark.parametrize("tan,ok", [("HYDW12345B", True), ("hydw12345b", True), ("HYD12345B", False), ("HYDW1234BB", False), ("", False)])
def test_tan(tan, ok):
    assert r.tan_valid(tan) is ok


@pytest.mark.parametrize("period,nature,due", [("2026-04", "tds", "2026-05-07"), ("2027-03", "tds", "2027-04-30"),
                                               ("2027-03", "tcs", "2027-04-07"), ("2026-12", "tds", "2027-01-07")])
def test_deposit_due(period, nature, due):
    assert r.deposit_due(period, nature) == D(due)


@pytest.mark.parametrize("form,q,due", [("26Q", 1, "2026-07-31"), ("24Q", 2, "2026-10-31"), ("27Q", 3, "2027-01-31"), ("26Q", 4, "2027-05-31"),
                                        ("27EQ", 1, "2026-07-15"), ("27EQ", 4, "2027-05-15")])
def test_return_due(form, q, due):
    assert r.return_due(form, "2026-27", q) == D(due)


@pytest.mark.parametrize("kind,fy,form", [("24Q", "2025-26", "24Q"), ("24Q", "2026-27", "138"), ("26Q", "2026-27", "140"),
                                          ("27Q", "2027-28", "144"), ("27EQ", "2026-27", "143"), ("27EQ", "2025-26", "27EQ")])
def test_statement_form_by_act(kind, fy, form):
    assert r.statement_form(kind, fy) == form


def test_new_act_due_dates_and_certificates():
    assert r.return_due("143", "2026-27", 1) == D("2026-07-31") and r.return_due("143", "2026-27", 4) == D("2027-05-31")
    assert r.return_due("138", "2026-27", 4) == D("2027-05-31")
    assert r.certificate_due("138", "2026-27", 4) == D("2027-06-15") and r.certificate_due("140", "2026-27", 2) == D("2026-11-15")
    assert r.CERTIFICATE["140"] == "Form 131" and r.CERTIFICATE["26Q"] == "Form 16A"


def test_certificates_and_quarters():
    assert r.certificate_due("24Q", "2026-27", 4) == D("2027-06-15")
    assert r.certificate_due("26Q", "2026-27", 1) == D("2026-08-15")
    assert r.quarter_of(D("2027-03-31")) == ("2026-27", 4) and r.quarter_of(D("2026-04-01")) == ("2026-27", 1)


def test_months_or_part_counts_both_ends():
    assert r.months_or_part(D("2026-04-30"), D("2026-05-01")) == 2  # one day across a month end = 2 months or part
    assert r.months_or_part(D("2026-04-10"), D("2026-04-20")) == 1
    assert r.months_or_part(D("2026-04-10"), D("2026-04-10")) == 0


def test_interest_late_deduction_and_late_payment():
    # credited 15 Apr, deducted 10 Jun (Apr, May, Jun = 3 months @1%), paid 20 Jul after the 7 Jul due date (Jun, Jul = 2 @1.5%)
    i = r.interest(100000, D("2026-04-15"), D("2026-06-10"), D("2026-07-20"))
    assert i["deposit_due"] == D("2026-07-07")
    assert (i["late_deduction_months"], i["late_deduction_interest"]) == (3, 3000.0)
    assert (i["late_payment_months"], i["late_payment_interest"]) == (2, 3000.0) and i["total"] == 6000.0
    on_time = r.interest(100000, D("2026-04-15"), D("2026-04-15"), D("2026-05-07"))
    assert on_time["total"] == 0


def test_late_fee_234e_capped_at_tax():
    assert r.late_fee_234e(D("2026-07-31"), D("2026-08-10"), 50000) == {"days_late": 10, "fee": 2000.0, "capped": False, "running": False}
    assert r.late_fee_234e(D("2026-07-31"), D("2026-12-31"), 5000)["fee"] == 5000.0
    assert r.late_fee_234e(D("2026-07-31"), None, 0, today=D("2026-08-01"))["running"] is True


def test_return_status():
    assert r.return_status(D("2026-07-31"), D("2026-07-30"), D("2026-08-05")) == "filed"
    assert r.return_status(D("2026-07-31"), D("2026-08-02"), D("2026-08-05")) == "filed_late"
    assert r.return_status(D("2026-07-31"), None, D("2026-08-05")) == "overdue"
    assert r.return_status(D("2026-07-31"), None, D("2026-07-10")) == "due"
    assert r.return_status(D("2026-07-31"), None, D("2026-05-10")) == "not_due"

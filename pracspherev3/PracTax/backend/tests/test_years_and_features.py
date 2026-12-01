"""Rate sets per year (FY 2025-26, tax year 2026-27), dividend surcharge cap, presumptive income, 234A / 234F,
ITR due-date categories and calendar labels. Pure functions; hand-worked numbers in comments."""
from datetime import date

import pytest

from app.tax import compliance_calendar as CAL
from app.tax import itr as I
from app.tax import presumptive as P
from app.tax import rates as R
from app.tax import tds as T
from app.tax.engine import TaxInput, compare_regimes


# ---------------------------------------------------------------- rate sets
def test_rate_sets_and_fallback():
    assert R.KNOWN_FYS == ("2025-26", "2026-27")
    assert R.resolve("2026-27") == ("2026-27", True)
    assert R.resolve("2027-28") == ("2026-27", False)   # later year: newest set
    assert R.resolve("2024-25") == ("2025-26", False)   # earlier year: oldest set
    assert R.RATES_VERSION.startswith("FA2025")         # default set outside use_fy
    with R.use_fy("2026-27") as used:
        assert used == "2026-27" and R.ACT == "Income-tax Act, 2025" and R.ASSESSMENT_YEAR == "2027-28"
        assert R.TDS_FORM_LABELS["24Q"].startswith("Form 138") and R.SECTION_LABELS["112A"] == "198"
    assert R.ACT == "Income-tax Act, 1961"               # restored after the block
    assert R.for_fy("2026-27").ITR_DUE["non_audit_business"] == (8, 31)
    assert R.for_fy("2025-26").ITR_DUE["non_audit_business"] == (8, 31)   # FA 2026, in force 1 Mar 2026 (AY 2026-27)
    assert R.for_fy("2026-27").CERT_LABELS["16A"].startswith("Form 131") and R.for_fy("2025-26").CERT_LABELS["16A"] == "Form 16A"


def test_2026_27_amounts_unchanged_from_2025_26():
    """Budget 2026 kept slabs, rebate, standard deduction, surcharge, cess, capital-gains and TDS rates."""
    a, b = R.for_fy("2025-26"), R.for_fy("2026-27")
    for name in ("NEW_REGIME_SLABS", "OLD_REGIME_SLABS", "STD_DEDUCTION_NEW", "REBATE_NEW_LIMIT", "REBATE_NEW_MAX",
                 "SURCHARGE_NEW", "SURCHARGE_OLD", "CESS", "STCG_111A_RATE", "LTCG_112A_RATE", "LTCG_112A_EXEMPTION",
                 "TDS_SECTIONS", "ADVANCE_TAX_SCHEDULE"):
        assert getattr(a, name) == getattr(b, name), name


def test_compute_reports_year():
    i = dict(gross_salary=1500000, d80c=150000)
    r25 = compare_regimes(TaxInput(fy="2025-26", **i))
    r26 = compare_regimes(TaxInput(fy="2026-27", **i))
    assert r25["new"]["total_tax"] == r26["new"]["total_tax"] == 97500   # same amounts (see test_engine 15 lakh case)
    assert r25["assessment_year"] == "2026-27" and r26["assessment_year"] == "2027-28"
    assert r26["act"] == "Income-tax Act, 2025" and r26["rates_exact"] is True and r26["rates_verified"] is False
    r30 = compare_regimes(TaxInput(fy="2030-31", **i))
    assert r30["rates_exact"] is False and r30["rates_fy"] == "2026-27"
    with pytest.raises(ValueError):
        TaxInput(fy="2026-28")


# ---------------------------------------------------------------- dividend surcharge cap
def test_dividend_surcharge_capped_at_15_percent():
    # New regime, Rs 6 crore of dividend only (no salary).
    # Slab tax: 20,000 + 40,000 + 60,000 + 80,000 + 1,00,000 + 30% x (6,00,00,000 - 24,00,000) = 1,75,80,000
    # Surcharge: 25% band (> 2 crore), capped at 15% for dividend = 26,37,000
    # Cess 4% x 2,02,17,000 = 8,08,680 -> total 2,10,25,680
    r = compare_regimes(TaxInput(fy="2025-26", other_income=60000000, dividend_income=60000000))["new"]
    assert r["surcharge"] == 2637000 and r["total_tax"] == 21025680 and r["dividend_surcharge_capped"]
    # Same income as interest: full 25% surcharge 43,95,000; total (1,75,80,000 + 43,95,000) x 1.04 = 2,28,54,000
    r = compare_regimes(TaxInput(fy="2025-26", other_income=60000000))["new"]
    assert r["surcharge"] == 4395000 and r["total_tax"] == 22854000 and not r["dividend_surcharge_capped"]


def test_dividend_cap_irrelevant_below_15_percent_band():
    # Rs 80 lakh (10% band): the cap does not bite, dividend or not.
    a = compare_regimes(TaxInput(fy="2025-26", other_income=8000000, dividend_income=8000000))["new"]
    b = compare_regimes(TaxInput(fy="2025-26", other_income=8000000))["new"]
    assert a["total_tax"] == b["total_tax"] and not a["dividend_surcharge_capped"]


# ---------------------------------------------------------------- presumptive
def test_44ad():
    # 6% x 1,00,00,000 + 8% x 20,00,000 = 6,00,000 + 1,60,000 = 7,60,000; turnover 1.2 crore <= 2 crore
    r = P.compute_44ad(10000000, 2000000, fy="2026-27")
    assert r["income"] == 760000 and r["eligible"] and r["limit"] == 20000000
    # 2.5 crore with cash receipts 3%: enhanced 3 crore limit applies
    r = P.compute_44ad(25000000, 0, cash_receipts_pct=3)
    assert r["eligible"] and r["enhanced_limit_applied"] and r["income"] == 1500000
    assert not P.compute_44ad(25000000, 0, cash_receipts_pct=10)["eligible"]
    assert P.compute_44ad(1000000, 0, declared_income=90000)["income"] == 90000   # higher declared income wins


def test_44ada_and_44ae():
    assert P.compute_44ada(4000000)["income"] == 2000000                     # 50% of 40 lakh
    assert not P.compute_44ada(6000000)["eligible"]                          # > 50 lakh, no cash share given
    assert P.compute_44ada(6000000, cash_receipts_pct=2)["eligible"]          # 75 lakh limit
    # heavy 15 t x 12 months x 1,000 = 1,80,000; other 6 months x 7,500 = 45,000 -> 2,25,000
    r = P.compute_44ae([{"tons": 15, "months": 12}], [{"months": 6}])
    assert r["income"] == 225000 and r["eligible"] and r["vehicle_count"] == 2
    assert not P.compute_44ae([], [{"months": 12}] * 11)["eligible"]


# ---------------------------------------------------------------- ITR due dates, 234F, 234A
def test_itr_due_categories_by_year():
    assert I.due_category("individual", False, False, has_business_income=True) == "non_audit_business"
    assert I.due_category("firm", False, False) == "non_audit_business"
    assert I.due_category("individual", False, False) == "non_audit"
    assert I.due_category("individual", True, False, True) == "audit"
    assert I.due_date("2026-27", "non_audit_business") == date(2026, 8, 31)   # AY 2026-27: 31 August (FA 2026)
    assert I.due_date("2026-27", "non_audit") == date(2026, 7, 31)
    # belated: 31 Dec of the AY; revised: 31 Mar after it (12 months from year end), fee after 31 Dec
    assert I.last_date_belated("2026-27") == date(2026, 12, 31) and I.last_date_revised("2026-27") == date(2027, 3, 31)
    assert I.fee_late_revision("2026-27", 800000, date(2026, 12, 31)) == 0
    assert I.fee_late_revision("2026-27", 800000, date(2027, 1, 15)) == 5000
    assert I.fee_late_revision("2026-27", 450000, date(2027, 1, 15)) == 1000
    f = I.filing_flags("2026-27", date(2026, 7, 31), date(2027, 2, 1), is_revised=True)
    assert not f["revised_after_last_date"] and not f["belated_after_last_date"]
    assert I.due_date("2027-28", "non_audit_business") == date(2027, 8, 31)   # tax year 2026-27: 31 August
    assert I.due_date("2027-28", "non_audit") == date(2027, 7, 31)


def test_fee_234f():
    due = date(2026, 7, 31)
    assert I.fee_234f("2026-27", 400000, due, date(2026, 9, 1)) == 1000      # income <= 5 lakh
    assert I.fee_234f("2026-27", 600000, due, date(2026, 9, 1)) == 5000
    assert I.fee_234f("2026-27", 600000, due, date(2026, 7, 30)) == 0
    assert I.fee_234f("2026-27", 600000, due, None) == 0


def test_interest_234a():
    # unpaid 25,050 -> base 25,000; 1 Aug to 15 Sep = 2 months (part counts) -> 1% x 2 x 25,000 = 500
    r = I.interest_234a("2026-27", 25050, date(2026, 7, 31), date(2026, 9, 15))
    assert r == {"months": 2, "base": 25000.0, "interest": 500.0}
    assert I.interest_234a("2026-27", 25050, date(2026, 7, 31), date(2026, 7, 31))["interest"] == 0
    # one day late is one month; due on the 30th counts from the 1st (reviewer case): 30 Nov -> 31 Dec = 1 month
    assert I.interest_234a("2026-27", 10000, date(2026, 7, 31), date(2026, 8, 1))["months"] == 1
    assert I.interest_234a("2026-27", 10000, date(2026, 11, 30), date(2026, 12, 31))["months"] == 1
    assert I.interest_234a("2026-27", 10000, date(2026, 11, 30), date(2027, 1, 31))["months"] == 2
    assert I.interest_234a("2026-27", 10000, date(2026, 7, 31), date(2026, 9, 1))["months"] == 2


# ---------------------------------------------------------------- calendar and TDS labels
def test_calendar_uses_year_rates_and_labels():
    prof = {"entity_type": "individual", "advance_tax_applicable": False, "is_tds_deductor": True, "tds_forms": ["26Q"],
            "tax_audit_applicable": False, "tp_applicable": False, "has_business_income": True}
    ev26 = {e["code"]: e for e in CAL.generate(prof, "2026-27")}
    assert ev26["ITR"]["due_date"] == date(2027, 8, 31) and "tax year 2026-27" in ev26["ITR"]["title"]
    assert ev26["26Q-Q1"]["title"].startswith("Form 140 (was 26Q)")
    ev25 = {e["code"]: e for e in CAL.generate(prof, "2025-26")}
    assert ev25["ITR"]["due_date"] == date(2026, 8, 31) and "AY 2026-27" in ev25["ITR"]["title"]
    assert ev25["ITR-REV"]["due_date"] == date(2027, 3, 31) and ev26["ITR-REV"]["due_date"] == date(2028, 3, 31)
    assert ev25["26Q-Q1"]["title"].startswith("26Q TDS return")
    assert T.form_label("27Q", "2026-27").startswith("Form 144") and T.form_label("27Q", "2025-26") == "27Q"

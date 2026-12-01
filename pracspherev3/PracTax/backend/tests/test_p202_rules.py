"""gap1 P2-02 pure rules: capital gains worked examples, set-off, revised/belated eligibility, appeal limitation,
15CA/15CB checklist locks, AIS reconciliation, citations. All statutory values are UNVERIFIED (depth_rules)."""
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from app.tax import ais as AIS
from app.tax import cg as CG
from app.tax import depth_rules as DR
from app.tax import remit as RM
from app.tax import returns as RET


# ------------------------------------------------------------------------------------------------ citations / flags
def test_every_depth_constant_is_cited_and_unverified():
    for name in DR.CITED_NAMES:
        assert hasattr(DR, name)
        assert DR.CITATIONS.get(name), name
    public = {n for n in vars(DR) if n.isupper() and n not in ("D", "VERSION", "VERIFIED", "WARNING", "CITATIONS", "CITED_NAMES")}
    assert public <= set(DR.CITED_NAMES), public - set(DR.CITED_NAMES)
    assert DR.VERIFIED is False
    assert DR.depth_rules_status()["verified"] is False and DR.depth_rules_status()["warning"]


# ------------------------------------------------------------------------------------------------ capital gains
@pytest.mark.parametrize("sale, fmv, expected_cost, expected_gain", [
    # CBDT FAQ on LTCG u/s 112A (F.No. 370149/20/2018-TPL, 4-Feb-2018), scenarios with cost 100 bought before 1-Feb-2018:
    (250, 200, 200, 50),    # FMV 200, sold 250: gain 50
    (150, 200, 150, 0),     # FMV 200, sold 150: cost = higher(100, lower(200, 150)) = 150, gain 0
    (150, 50, 100, 50),     # FMV 50, sold 150: cost = higher(100, lower(50, 150)) = 100, gain 50
    (50, 200, 100, -50),    # FMV 200, sold 50: cost = higher(100, lower(200, 50)) = 100, loss 50
])
def test_grandfathering_cbdt_faq_scenarios(sale, fmv, expected_cost, expected_gain):
    assert CG.grandfathered_cost(100, fmv, sale) == D(expected_cost)
    lot = CG.Lot(asset_class="listed_equity", acquired_on=date(2017, 1, 1), sold_on=date(2025, 6, 2), sale_value=D(sale),
                 cost=D(100), fmv_31jan2018=D(fmv))
    r = CG.evaluate_lot(lot)
    assert r["term"] == "long" and r["bucket"] == "ltcg_112a" and r["section"] == "112A"
    assert r["cost_used"] == expected_cost and r["gain"] == expected_gain
    assert any("Grandfathering" in x for x in r["explanation"])


def test_grandfathering_needs_fmv_otherwise_warns():
    lot = CG.Lot(asset_class="listed_equity", acquired_on=date(2017, 1, 1), sold_on=date(2025, 6, 2), sale_value=D(250), cost=D(100))
    r = CG.evaluate_lot(lot)
    assert r["cost_used"] == 100 and r["warnings"]


def test_holding_period_boundaries():
    # listed: more than 12 months is long-term; exactly 12 months is short-term (s.2(42A))
    assert CG.is_long_term("listed_equity", date(2024, 6, 10), date(2025, 6, 10)) == (False, 12)
    assert CG.is_long_term("listed_equity", date(2024, 6, 10), date(2025, 6, 11)) == (True, 12)
    # other assets after 23-Jul-2024: 24 months
    assert CG.is_long_term("land_building", date(2023, 8, 1), date(2025, 8, 1))[0] is False
    assert CG.is_long_term("land_building", date(2023, 8, 1), date(2025, 8, 2)) == (True, 24)
    # before 23-Jul-2024 other assets needed 36 months
    assert CG.is_long_term("other", date(2021, 7, 1), date(2024, 7, 1)) == (False, 36)


def test_indexation_option_worked_examples():
    """Hand-worked from s.48 and the CII (depth_rules.CII; FY 2015-16 = 254, FY 2005-06 = 117, FY 2025-26 = 376)."""
    # Land bought 10-May-2015 for 20,00,000, sold 15-Jun-2025 for 60,00,000, expenses 50,000.
    # Without indexation: 59,50,000 - 20,00,000 = 39,50,000 x 12.5% = 4,93,750.
    # With indexation: cost 20,00,000 x 376 / 254 = 29,60,629.92; gain 29,89,370.08 x 20% = 5,97,874.02 -> 12.5% chosen.
    a = CG.evaluate_lot(CG.Lot(asset_class="land_building", acquired_on=date(2015, 5, 10), sold_on=date(2025, 6, 15),
                               sale_value=D(6000000), cost=D(2000000), expenses=D(50000)))
    assert a["option"] == {"without_indexation_tax": 493750.0, "with_indexation_tax": 597874.02, "chosen": "without_indexation"}
    assert a["bucket"] == "ltcg_112_other" and a["gain"] == 3950000.0 and a["indexed_cost"] == 2960629.92
    # Bought FY 2005-06 for 10,00,000, sold FY 2025-26 for 40,00,000: indexed cost 32,13,675.21, gain 7,86,324.79,
    # tax 1,57,264.96 at 20% against 3,75,000 at 12.5% -> indexation chosen.
    b = CG.evaluate_lot(CG.Lot(asset_class="land_building", acquired_on=date(2005, 9, 1), sold_on=date(2025, 9, 1),
                               sale_value=D(4000000), cost=D(1000000)))
    assert b["option"]["chosen"] == "with_indexation" and b["bucket"] == "ltcg_112_indexed"
    assert b["indexed_cost"] == 3213675.21 and b["gain"] == 786324.79 and b["option"]["with_indexation_tax"] == 157264.96
    # a non-resident does not get the option
    c = CG.evaluate_lot(CG.Lot(asset_class="land_building", acquired_on=date(2005, 9, 1), sold_on=date(2025, 9, 1),
                               sale_value=D(4000000), cost=D(1000000)), resident_individual_or_huf=False)
    assert c["option"] is None and c["bucket"] == "ltcg_112_other" and c["gain"] == 3000000.0


def test_pre_2001_fmv_and_specified_fund_and_no_stt():
    old = CG.evaluate_lot(CG.Lot(asset_class="other", acquired_on=date(1995, 1, 1), sold_on=date(2025, 7, 1), sale_value=D(500000),
                                 cost=D(20000), fmv_1apr2001=D(60000)))
    assert old["cost_used"] == 60000 and old["gain"] == 440000 and old["term"] == "long"
    fund = CG.evaluate_lot(CG.Lot(asset_class="specified_fund", acquired_on=date(2020, 1, 1), sold_on=date(2025, 7, 1),
                                  sale_value=D(150000), cost=D(100000)))
    assert fund["term"] == "short" and fund["bucket"] == "stcg_other"
    nostt = CG.evaluate_lot(CG.Lot(asset_class="listed_equity", stt_paid=False, acquired_on=date(2025, 4, 2),
                                   sold_on=date(2025, 7, 1), sale_value=D(1200), cost=D(1000)))
    assert nostt["bucket"] == "stcg_other"


def test_set_off_and_carry_forward():
    lots = [
        CG.Lot(ref="A", asset_class="listed_equity", acquired_on=date(2025, 4, 10), sold_on=date(2025, 8, 1), sale_value=D(100000), cost=D(160000)),  # STCL 60,000
        CG.Lot(ref="B", asset_class="listed_equity", acquired_on=date(2022, 4, 10), sold_on=date(2025, 8, 1), sale_value=D(300000), cost=D(100000)),  # LTCG 112A 2,00,000
        CG.Lot(ref="C", asset_class="unlisted_shares", acquired_on=date(2020, 4, 10), sold_on=date(2025, 8, 1), sale_value=D(50000), cost=D(130000)),  # LTCL 80,000
    ]
    s = CG.summarize(lots, [CG.BroughtForward(ay="2016-17", long_term=D(10000)),                  # expired (8 years)
                            CG.BroughtForward(ay="2024-25", short_term=D(500000)),                 # used, rest carried
                            CG.BroughtForward(ay="2023-24", long_term=D(5000), filed_in_time=False)],  # s.80
                     ay="2026-27")
    t = s["totals"]
    # STCL 60,000 then LTCL 80,000 against 112A 2,00,000 -> 60,000; then b/f STCL of AY 2024-25 absorbs 60,000
    assert t["ltcg_112a"] == 0.0
    assert s["current_year_loss"] == {"short_term": 60000.0, "long_term": 80000.0}
    bf = {b["ay"]: b for b in s["brought_forward"]}
    assert bf["2016-17"]["status"] == "expired" and bf["2023-24"]["status"] == "not_allowed"
    assert bf["2024-25"]["short_term_used"] == 60000.0 and bf["2024-25"]["short_term_left"] == 440000.0
    assert s["carry_forward"] == [{"ay": "2024-25", "short_term": 440000.0, "long_term": 0.0, "use_by_ay": "2032-33",
                                   "condition": "Brought forward from an earlier year."}]


def test_current_year_long_term_loss_only_against_long_term():
    lots = [CG.Lot(asset_class="unlisted_shares", acquired_on=date(2020, 4, 1), sold_on=date(2025, 8, 1), sale_value=D(10000), cost=D(50000)),
            CG.Lot(asset_class="other", acquired_on=date(2025, 4, 2), sold_on=date(2025, 9, 1), sale_value=D(70000), cost=D(50000))]
    s = CG.summarize(lots, ay="2026-27")
    assert s["totals"]["stcg_other"] == 20000.0            # a long-term loss never reduces a short-term gain (s.70(3))
    assert s["carry_forward"][0]["long_term"] == 40000.0 and s["carry_forward"][0]["use_by_ay"] == "2034-35"


# ------------------------------------------------------------------------------------------------ revised / belated
def _opts(**kw):
    base = dict(original_filed=False, original_filed_on=None, original_ack=None, assessed=False, has_revised=False)
    base.update(kw)
    return RET.options("2026-27", date(2026, 7, 31), **base)


def test_belated_eligibility_window():
    assert _opts(today=date(2026, 7, 1))["belated"]["eligible"] is False                 # not late yet
    assert _opts(today=date(2026, 9, 1))["belated"]["eligible"] is True
    assert _opts(today=date(2027, 1, 1))["belated"]["eligible"] is False                 # after 31 December of the AY
    assert _opts(today=date(2026, 9, 1), assessed=True)["belated"]["eligible"] is False
    assert _opts(today=date(2026, 9, 1), original_filed=True, original_ack="1")["belated"]["eligible"] is False


def test_revised_eligibility_window_and_fee():
    assert _opts(today=date(2026, 9, 1))["revised"]["eligible"] is False                 # nothing filed to revise
    ok = _opts(today=date(2026, 9, 1), original_filed=True, original_filed_on=date(2026, 7, 20), original_ack="123456")
    assert ok["revised"]["eligible"] is True and ok["revised"]["late_fee_applies"] is False
    late = _opts(today=date(2027, 2, 1), original_filed=True, original_filed_on=date(2026, 7, 20), original_ack="123456")
    assert late["revised"]["eligible"] is True and late["revised"]["late_fee_applies"] is True
    assert _opts(today=date(2027, 4, 1), original_filed=True, original_ack="1")["revised"]["eligible"] is False  # after 31 Mar
    assert _opts(today=date(2026, 9, 1), original_filed=True, original_ack=None)["revised"]["eligible"] is False
    assert _opts(today=date(2026, 9, 1), original_filed=True, original_ack="1", assessed=True)["revised"]["eligible"] is False


def test_appeal_limitation():
    assert RET.appeal_limitation("cit_a", date(2026, 1, 10))[0] == date(2026, 2, 9)          # 30 days from service
    assert RET.appeal_limitation("itat", date(2025, 11, 15))[0] == date(2026, 1, 31)          # 2 months from month end
    assert RET.appeal_limitation("itat", date(2024, 9, 10))[0] == date(2024, 11, 9)           # old rule: 60 days


# ------------------------------------------------------------------------------------------------ 15CA / 15CB
def _job(**kw):
    base = dict(remittee_name="UAT Remittee", remittee_country="SG", nature="Software licence", currency="USD", amount_fc=10000,
                amount_inr=850000, aggregate_inr_in_fy=None, chargeable=True, order_197=False, section="195", dtaa_article="",
                rate=10.0, grossed_up=False, tax_withheld=85000, trc=False, form10f=False, no_pe=False, steps={}, draft_text=None,
                prepared_by_id=1, udin="", form15ca_part="", form15ca_ack="", purpose_code="", remit_date=None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_remittance_parts_and_evidence_locks():
    assert RM.suggested_part(_job()) == "C"
    assert RM.suggested_part(_job(amount_inr=400000)) == "A"
    assert RM.suggested_part(_job(chargeable=False)) == "D"
    assert RM.suggested_part(_job(order_197=True)) == "B"
    j = _job(rate=None)
    assert "rate of TDS" in RM.lock(j, "taxability", 1) and "rate of TDS" in RM.lock(j, "draft", 1)
    j = _job(dtaa_article="12")
    assert "Form 10F" in RM.lock(j, "documents", 1)
    assert RM.lock(_job(dtaa_article="12", trc=True, form10f=True), "documents", 1) is None
    assert "not need" in RM.lock(_job(amount_inr=400000), "draft", 1)
    cl = RM.checklist(_job(amount_inr=400000), 1)
    assert cl["total"] == 5 and cl["part"] == "A"          # draft and UDIN are not applicable for Part A


def test_remittance_maker_checker_and_udin():
    j = _job(draft_text="x", steps={"draft": {"by": "a"}})
    assert "different person" in RM.lock(j, "review", 1)       # preparer cannot review own file
    assert RM.lock(j, "review", 2) is None
    assert "second person" in RM.lock(j, "udin", 2)            # UDIN only after the review
    j.steps["review"] = {"by": "b"}
    assert "18-character" in RM.lock(j, "udin", 2)
    j.udin = "26123456ABCDEFGHIJ"
    assert RM.lock(j, "udin", 2) is None
    assert "UDIN first" in RM.lock(j, "form15ca", 2)
    j.steps["udin"] = {"by": "b"}
    assert "acknowledgement" in RM.lock(j, "form15ca", 2)
    j.form15ca_ack = "UAT-ACK-1"
    assert RM.lock(j, "form15ca", 2) is None
    assert RM.lock(_job(draft_text="x"), "review", 1, maker_checker=False) is None


# ------------------------------------------------------------------------------------------------ AIS
def test_ais_parse_and_reconcile():
    imp = AIS.parse({"layout": "practax-ais/1", "source": "ais", "fy": "2025-26", "items": [
        {"category": "salary", "source_name": "UAT Employer", "source_id": "UATX00001A", "amount": 1200000, "tax": 90000},
        {"category": "interest_savings", "amount": 15000},
        {"category": "tds", "source_id": "UATX00001A", "amount": 1200000, "tax": 90000},
        {"category": "tds", "source_id": "UATB00002B", "amount": 50000, "tax": 5000}]})
    csv26 = AIS.parse({"source": "26AS", "fy": "2025-26", "csv": "category,source_id,amount,tax\ntds,UATX00001A,1200000,90000\n"})
    rec = AIS.reconcile([{"source": "AIS", "items": imp["items"]}, {"source": "26AS", "items": csv26["items"]}],
                        {"salary": 1200000, "interest_savings": 0, "tds": 95000, "tds_by_tan": {"UATX00001A": 90000, "UATZ00003C": 5000}},
                        {"head:interest_savings": {"note": "Joint account, half reported", "resolution": "explained"}})
    by = {x["key"]: x for x in rec["lines"]}
    assert by["head:salary"]["status"] == "match"
    assert by["head:interest_savings"]["status"] == "only_in_ais" and by["head:interest_savings"]["resolution"] == "explained"
    assert by["head:tds"]["source"] == "26AS" and by["head:tds"]["status"] == "mismatch"
    assert by["tds:UATZ00003C"]["status"] == "only_in_return"
    assert rec["unresolved"] >= 2
    with pytest.raises(AIS.ImportError_):
        AIS.parse({"source": "AIS", "items": [{"category": "lottery", "amount": 1}]})
    with pytest.raises(AIS.ImportError_):
        AIS.parse({"source": "XYZ", "items": []})

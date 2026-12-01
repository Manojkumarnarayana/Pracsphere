"""Parity with Saral Pro (Income Tax module) on the same dummy return.

The case was entered in Saral Pro (incometax.saral.pro, AY 2026-27) on 13-11-2026 and the figures below are Saral's,
read from its Computation screen in both regimes. Every figure was also worked by hand (comments). If a rule change
moves any of these, check it against Saral (and the statute) before changing the expected value.

Dummy assessee "Demo Testcase": resident individual, born 15-06-1985, ITR-2, due date 31-07-2026, filed 13-11-2026
u/s 139(4).
- Salary (basic) 18,00,000 from "Demo Employer Pvt Ltd", TDS 2,50,000.
- Let-out flat: annual value 3,00,000, municipal tax 20,000, home-loan interest 1,50,000.
- Savings interest 25,000, FD interest 60,000.
- Listed equity sold 10-01-2026: 5,00,000 for 4,00,000 cost (STCG 111A 1,00,000).
- Listed equity bought after 31-01-2018, sold 15-02-2026: 8,00,000 for 6,00,000 (LTCG 112A 2,00,000).
- 80C (PPF) 1,50,000, 80D (self) 25,000, 80TTA automatic.
"""
from datetime import date
from decimal import Decimal as D

import pytest

from app.tax import cg as CG
from app.tax import itr_prep as P

AY = "2026-27"
DUE, FILED = date(2026, 7, 31), date(2026, 11, 13)


def _prep(regime: str) -> P.PrepData:
    return P.PrepData(
        general=P.General(residential_status="RES", residence_condition="6(1)(a)", filing_section="139(4)", regime=regime),
        salary=[P.SalaryRow(employer_name="Demo Employer Pvt Ltd", employer_tan="HYDD00000A", gross=D(1800000))],
        house_property=[P.HPRow(kind="let_out", rent=D(300000), municipal_tax=D(20000), interest=D(150000),
                                tenants="Demo Tenant")],
        capital_gains=P.CapitalGains(lots=[
            CG.Lot(asset_class="listed_equity", acquired_on=date(2025, 6, 1), sold_on=date(2026, 1, 10),
                   sale_value=D(500000), cost=D(400000)),
            CG.Lot(asset_class="listed_equity", acquired_on=date(2020, 6, 1), sold_on=date(2026, 2, 15),
                   sale_value=D(800000), cost=D(600000)),
        ]),
        other_sources=P.OtherSources(savings_interest=D(25000), deposit_interest=D(60000)),
        deductions=P.Deductions(d80c=D(150000), d80d_self=D(25000)),
        tds=[P.TdsRow(tan="HYDD00000A", deductor="Demo Employer Pvt Ltd", section="192", income=D(1800000), tds=D(250000))],
    )


def _comp(regime: str) -> dict:
    return P.compute(_prep(regime), ay=AY, entity_type="individual", dob=date(1985, 6, 15), due=DUE, filed_on=FILED)


def test_new_regime_matches_saral():
    c = _comp("new")
    ch, li = c["chosen"], c["liability"]
    # Salary 18L - 75,000 = 17,25,000; HP 3L - 20k = 2.8L, less 30% (84k) and 1.5L interest = 46,000;
    # CG 3L; other sources 85,000. GTI 21,56,000 (full 112A LTCG stays in income).
    assert ch["heads"]["salary"] == 1725000
    assert ch["heads"]["house_property"] == 46000
    assert ch["gross_total_income"] == 2156000
    assert ch["total_deductions"] == 0
    assert ch["total_income"] == 2156000
    # Normal 18,56,000: 20,000 + 40,000 + 60,000 + 2,56,000 x 20% = 1,71,200; STCG 20% = 20,000;
    # LTCG (2L - 1.25L) x 12.5% = 9,375 -> 2,00,575. Cess 8,023. Saral 2,08,598; PracTax rounds to 2,08,600 (s.288A).
    assert li["tax_on_total_income"] == 200575
    assert li["cess"] == 8023
    assert li["total_tax"] == 208600
    # TDS 2,50,000 covers the tax: no 234A/B/C. 234F 5,000 (late, income over 5 lakh).
    assert li["interest_234a"]["interest"] == 0
    assert li["interest_234b"]["interest"] == 0
    assert li["interest_234c"]["interest_234c"] == 0
    assert li["fee_234f"] == 5000
    # Saral: Net Pay/Refund -36,400
    assert li["net"] == -36400 and li["refund"] == 36400


def test_old_regime_matches_saral():
    c = _comp("old")
    ch, li = c["chosen"], c["liability"]
    # Salary 18L - 50,000 = 17,50,000; GTI 21,81,000; VI-A 1,50,000 + 25,000 + 10,000 (80TTA) = 1,85,000.
    assert ch["heads"]["salary"] == 1750000
    assert ch["gross_total_income"] == 2181000
    assert ch["total_deductions"] == 185000
    assert ch["total_income"] == 1996000
    # Normal 16,96,000: 12,500 + 1,00,000 + 6,96,000 x 30% = 3,21,300; + 20,000 + 9,375 = 3,50,675; cess 14,027.
    assert li["tax_on_total_income"] == 350675
    assert li["cess"] == 14027
    assert li["total_tax"] == 364700
    # Unpaid 1,14,700. 234A: 4 months (Aug-Nov) x 1% = 4,588. 234B: 8 months (Apr-Nov) x 1% = 9,176.
    assert li["interest_234a"]["interest"] == 4588
    assert li["interest_234b"]["interest"] == 9176
    # 234C: CG tax (29,375 + 4% = 30,550) arose after 15 Dec, so instalments 1-3 use 1,14,700 - 30,550 = 84,150:
    # 15% 12,622 -> 12,600 x 3% = 378; 45% 37,867 -> 37,800 x 3% = 1,134; 75% 63,112 -> 63,100 x 3% = 1,893;
    # 100% 1,14,700 x 1% = 1,147. Total 4,552 (Saral 4,552).
    assert li["interest_234c"]["interest_234c"] == 4552
    assert li["fee_234f"] == 5000
    # 3,64,700 + 23,316 - 2,50,000 = 1,38,016 -> 1,38,020 (s.288B). Saral: 1,38,020.
    assert li["interest_and_fee"] == 23316
    assert li["net"] == 138020 and li["payable"] == 138020


def test_no_interest_or_fee_when_filed_on_time():
    c = P.compute(_prep("old"), ay=AY, entity_type="individual", dob=date(1985, 6, 15), due=DUE, filed_on=date(2026, 7, 20))
    li = c["liability"]
    assert li["interest_234a"]["interest"] == 0 and li["fee_234f"] == 0
    # 234B still runs Apr-Jul (4 months x 1,14,700 = 4,588); 234C unchanged (4,552).
    assert li["interest_234b"]["interest"] == 4588
    assert li["interest_234c"]["interest_234c"] == 4552


@pytest.mark.parametrize("share,expected_hp", [(D(100), 46000), (D(50), -10000)])
def test_house_property_share_and_unrealised_rent(share, expected_hp):
    # Whole property: rent 3,20,000 with 20,000 unrealised and 20,000 municipal tax -> 2,80,000 annual value.
    # 100%: 2,80,000 - 84,000 - 1,50,000 = 46,000.
    # 50% share: annual value 1,40,000 - 30% (42,000) - own interest 1,08,000 = -10,000 (loss, old regime).
    p = _prep("old")
    interest = D(150000) if share == 100 else D(108000)
    p.house_property = [P.HPRow(kind="let_out", share_percent=share, rent=D(320000), unrealised_rent=D(20000),
                                municipal_tax=D(20000), interest=interest, tenants="Demo Tenant")]
    c = P.compute(p, ay=AY, entity_type="individual", dob=date(1985, 6, 15))
    assert c["chosen"]["heads"]["house_property"] == expected_hp


def test_arrears_25a_and_pre_construction_interest():
    # Arrears 50,000 received: 70% = 35,000 taxable. Pre-construction instalment 20,000 adds to the s.24(b) interest.
    p = _prep("old")
    p.house_property[0].arrears = D(50000)
    p.house_property[0].pre_construction_interest = D(20000)
    c = P.compute(p, ay=AY, entity_type="individual", dob=date(1985, 6, 15))
    # 2,80,000 - 84,000 - (1,50,000 + 20,000) + 35,000 = 61,000
    assert c["chosen"]["heads"]["house_property"] == 61000


def test_validation_flags_missing_tenant_and_residence_condition():
    p = _prep("new")
    p.general.residence_condition = ""
    p.house_property[0].tenants = ""
    comp = P.compute(p, ay=AY, entity_type="individual", dob=date(1985, 6, 15))
    codes = {r["code"] for r in P.validate(p, "ITR-2", comp, ay=AY, entity_type="individual", client_name="Demo Testcase",
                                           pan="ABCPD1234E")}
    assert {"B05", "B06"} <= codes

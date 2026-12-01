"""PracGST rate set: every statutory number the GST logic uses, with its source (gap1 P0-07).

One rate set ("gst") covers the law as the authors understood it on 2026-11-04. Modules import from here
(`returns.py`, `extras.py`, `gstr3b.py`, `tax.py`, `states.py`, `invoice_service.py`); never hard-code a rate, fee,
cap, threshold or due day elsewhere. Every UPPER-CASE name below must have an entry in CITATIONS
(tests/test_p007_access.py scans this file). When any value changes, bump RATES_VERSION: that lapses the recorded
verification so a professional has to review the set again.

ALL VALUES AND CITATIONS ARE UNVERIFIED. They are entered from the authors' reading of the CGST Act 2017, IGST Act
2017, CGST Rules 2017 and CBIC notifications, not checked by a qualified professional. A set counts as verified only
while the rate-set register (app/rate_register.py, table rate_set_verifications) holds a professional's sign-off for
the current RATES_VERSION. The VERIFIED flag below is never a bypass.

"CT" = Central Tax notification; "CTR" = Central Tax (Rate) notification. Amounts are INR; per-day late fees are
totals (CGST + SGST); rates in percent unless stated.
"""
from __future__ import annotations

from decimal import Decimal

RATE_SET_KEY = "gst"
LABEL = "GST (CGST / IGST Acts, CGST Rules, notifications) as of 2026-11-04"
ACT = "Central Goods and Services Tax Act, 2017 and Integrated Goods and Services Tax Act, 2017"
RATES_VERSION = "GST-2026-11/5"  # /5: GSTR-2B generation day (2026-11-20); /4: B2CL threshold Rs 1 lakh from 1-Aug-2024 (2026-11-14); /3: IMS deemed acceptance (2026-11-13); /2: gap1 P2-01 time limits, appeals, HSN digits
VERIFIED = False  # developer flag only; the register decides (never flip this to skip the review)

CRORE = Decimal("10000000")

# ---- tax rates and invoice classification -----------------------------------------------------------------------
ALLOWED_RATES = [Decimal(x) for x in ("0", "0.1", "0.25", "1", "1.5", "3", "5", "6", "7.5", "12", "14", "18", "28", "40")]
B2CL_THRESHOLD = Decimal("100000")       # invoices dated on or after B2CL_THRESHOLD_FROM
B2CL_THRESHOLD_FROM = "2024-08-01"       # ISO date the Rs 1 lakh limit applies from
B2CL_THRESHOLD_BEFORE = Decimal("250000")  # invoices dated before B2CL_THRESHOLD_FROM
EINVOICE_THRESHOLD_DEFAULT = "50000000"  # default of the editable setting einvoice_threshold
EWAY_THRESHOLD_DEFAULT = "50000"         # default of the editable setting eway_threshold

# ---- interest -------------------------------------------------------------------------------------------------------
INTEREST_RATE = Decimal("18")            # s.50(1)
INTEREST_RATE_ITC = Decimal("24")        # SUSPECT: see CITATIONS (may be 18%)

# ---- late fees ------------------------------------------------------------------------------------------------------
LATE_FEE_PER_DAY = {"GSTR-1": Decimal("50"), "GSTR-3B": Decimal("50"), "CMP-08": Decimal("50")}
LATE_FEE_NIL_PER_DAY = {"GSTR-1": Decimal("20"), "GSTR-3B": Decimal("20"), "CMP-08": Decimal("20")}
LATE_FEE_CAP_NIL = Decimal("500")
# (turnover up to, cap); None = no upper limit
LATE_FEE_CAP_MONTHLY = [(Decimal("15000000"), Decimal("2000")), (Decimal("50000000"), Decimal("5000")), (None, Decimal("10000"))]
# return type -> (per day, cap); cap 0 = uncapped
LATE_FEE_OTHER = {
    "GSTR-8": (Decimal("200"), Decimal("10000")),
    "GSTR-5": (Decimal("200"), Decimal("10000")),
    "GSTR-6": (Decimal("50"), Decimal("0")),
    "GSTR-10": (Decimal("200"), Decimal("10000")),
    "GSTR-7": (Decimal("50"), Decimal("2000")),
}
GSTR4_LATE_FEE = {"per_day": Decimal("50"), "per_day_nil": Decimal("20"), "cap": Decimal("2000"), "cap_nil": Decimal("500")}
# (turnover up to, per day, cap as a fraction of turnover); None = no upper limit
GSTR9_LATE_FEE = [(5 * CRORE, Decimal("50"), Decimal("0.0004")), (20 * CRORE, Decimal("100"), Decimal("0.0004")),
                  (None, Decimal("200"), Decimal("0.005"))]

# ---- due dates ------------------------------------------------------------------------------------------------------
# day of the month after the tax period
DUE_DAY = {"GSTR-1": 11, "GSTR-1_quarterly": 13, "GSTR-3B": 20, "GSTR-3B_qrmp_22": 22, "GSTR-3B_qrmp_24": 24,
           "CMP-08": 18, "GSTR-5": 13, "GSTR-11": 28, "GSTR-6": 13, "GSTR-7": 10, "GSTR-8": 10}
# annual returns: (month, day) in the calendar year after the FY start year + 1
ANNUAL_DUE = {"GSTR-9": (12, 31), "GSTR-9C": (12, 31), "GSTR-4": (4, 30)}
GSTR9C_TURNOVER_LIMIT = 5 * CRORE
QRMP_22ND_STATES = {"22", "23", "24", "25", "26", "27", "29", "30", "31", "32", "33", "34", "35", "36", "37"}

# day of the following month on which the portal generates GSTR-2B for a month (the Recon page's portal fetch)
GSTR2B_GENERATION_DAY = 14

# ---- ITC, TCS, TDS --------------------------------------------------------------------------------------------------
ITC_LAST_CLAIM_MONTH = 10
TCS_RATE = Decimal("0.5")
TDS_RATE = Decimal("2")
TDS_CONTRACT_THRESHOLD = Decimal("250000")

# ---- composition, reversals, refunds, final return ----------------------------------------------------------------
COMPOSITION_RATES = {"manufacturer": Decimal("1"), "trader": Decimal("1"), "restaurant": Decimal("5"), "services": Decimal("6")}
NON_BUSINESS_SHARE = Decimal("0.05")
CAPITAL_GOODS_LIFE_MONTHS = 60
CAPITAL_GOODS_REDUCTION_PER_QUARTER = Decimal("5")
DELAYED_REFUND_INTEREST = Decimal("6")
REFUND_SANCTION_DAYS = 60

# ---- registration, revocation, LUT time limits (gap1 P2-01) ---------------------------------------------------------
REGISTRATION_APPLY_DAYS = 30        # REG-01 after becoming liable
AMENDMENT_APPLY_DAYS = 15           # REG-14 after the change
CANCELLATION_APPLY_DAYS = 30        # REG-16 after the event
SCN_REPLY_WORKING_DAYS = 7          # REG-18 reply to a REG-17 show cause notice
REVOCATION_APPLY_DAYS = 90          # REG-21 after the cancellation order (REG-19) is served
REVOCATION_EXTENSION_DAYS = 180     # further period an officer may allow
FINAL_RETURN_MONTHS = 3             # GSTR-10 after cancellation
LUT_VALIDITY = "financial year"     # one RFD-11 per financial year, before the first zero-rated supply
ASMT10_REPLY_DAYS = 30              # ASMT-11 reply window (guidance; the notice states the date)

# ---- appeals (gap1 P2-01) -------------------------------------------------------------------------------------------
# level -> (months to appeal, further months a delay can be condoned)
APPEAL_LIMITS = {"first_appeal": (3, 1), "tribunal": (3, 3)}
# level -> (percent of the disputed tax, cap per head in rupees: CGST, SGST, IGST)
PRE_DEPOSIT = {
    "first_appeal": (Decimal("10"), {"cgst": 20 * CRORE, "sgst": 20 * CRORE, "igst": 40 * CRORE}),
    "tribunal": (Decimal("10"), {"cgst": 20 * CRORE, "sgst": 20 * CRORE, "igst": 40 * CRORE}),
}
PRE_DEPOSIT_PENALTY_ONLY_PCT = Decimal("25")  # orders under s.129(3) (goods in transit): percent of the penalty

# ---- data checks (gap1 P2-01) ---------------------------------------------------------------------------------------
# (aggregate turnover up to, minimum HSN digits on B2B invoices); None = no upper limit
HSN_MIN_DIGITS = [(5 * CRORE, 4), (None, 6)]

# ---- IMS (Invoice Management System, 2026-11-13) ----------------------------------------------------------------------
IMS_DEEMED_ACCEPTED = True  # a document with no action counts as accepted when GSTR-2B is generated

_U = " - UNVERIFIED"
CITATIONS: dict[str, str] = {
    "RATE_SET_KEY": "Rate-set metadata (not a statutory value)",
    "LABEL": "Rate-set metadata (not a statutory value)",
    "ACT": "Rate-set metadata (not a statutory value)",
    "RATES_VERSION": "Rate-set metadata (not a statutory value)",
    "VERIFIED": "Rate-set metadata: developer flag; the register decides",
    "CRORE": "Unit (Rs 1,00,00,000), not a statutory value",
    "ALLOWED_RATES": "Notification 1/2017-CTR (28-Jun-2017) as amended, incl. 9/2025-CTR (17-Sep-2025, from 22-Sep-2025, "
                     "40% slab) and special rates 0.1/0.25/1.5/3/7.5%" + _U,
    "B2CL_THRESHOLD": "CGST Rule 59(4)(a)(ii) / GSTR-1 table 5, as amended by Notification 12/2024-CT (10-Jul-2024): "
                      "'two and a half lakh rupees' replaced by 'one lakh rupees' with effect from 1-Aug-2024 (GSTN "
                      "advisory 03-Sep-2024)" + _U,
    "B2CL_THRESHOLD_FROM": "Notification 12/2024-CT (10-Jul-2024): the Rule 59(4) amendment applies from 1-Aug-2024" + _U,
    "B2CL_THRESHOLD_BEFORE": "CGST Rule 59(4)(a)(ii) as it stood before 1-Aug-2024: Rs 2.5 lakh" + _U,
    "EINVOICE_THRESHOLD_DEFAULT": "CGST Rule 48(4) with Notification 13/2020-CT as amended by 10/2023-CT (10-May-2023, "
                                  "from 1-Aug-2023: aggregate turnover above Rs 5 crore)" + _U,
    "EWAY_THRESHOLD_DEFAULT": "CGST Rule 138(1) (consignment value exceeding Rs 50,000)" + _U,
    "INTEREST_RATE": "CGST Act s.50(1) with Notification 13/2017-CT (28-Jun-2017): 18% p.a." + _U,
    "INTEREST_RATE_ITC": "CGST Act s.50(3) with Notification 13/2017-CT. SUSPECT: Notification 9/2022-CT (05-Jul-2022, "
                         "from 1-Jul-2017) appears to have set 18% - professional to confirm (spec/09)" + _U,
    "LATE_FEE_PER_DAY": "CGST Act s.47 with Notifications 19/2021-CT (GSTR-3B) and 20/2021-CT (GSTR-1) (01-Jun-2021); "
                        "CMP-08 - SUSPECT: CMP-08 may carry no late fee (spec/09)" + _U,
    "LATE_FEE_NIL_PER_DAY": "Notifications 19/2021-CT and 20/2021-CT (01-Jun-2021): Rs 20/day for nil returns" + _U,
    "LATE_FEE_CAP_NIL": "Notifications 19/2021-CT and 20/2021-CT (01-Jun-2021): cap Rs 500 for nil returns" + _U,
    "LATE_FEE_CAP_MONTHLY": "Notifications 19/2021-CT and 20/2021-CT (01-Jun-2021): caps Rs 2,000 / 5,000 / 10,000 by "
                            "turnover up to Rs 1.5 crore / 5 crore / above" + _U,
    "LATE_FEE_OTHER": "CGST Act s.47(1) (Rs 100/day CGST + Rs 100/day SGST, max Rs 5,000 each) for GSTR-5/8/10; GSTR-7 "
                      "per Notification 22/2021-CT (01-Jun-2021, Rs 50/day, max Rs 2,000); GSTR-6 s.47(1) uncapped" + _U,
    "GSTR4_LATE_FEE": "Notification 21/2021-CT (01-Jun-2021): GSTR-4 Rs 50/day (Rs 20 nil), cap Rs 2,000 (Rs 500 nil)" + _U,
    "GSTR9_LATE_FEE": "CGST Act s.47(2) with Notification 07/2023-CT (31-Mar-2023, from FY 2022-23): Rs 50/100/200 per "
                      "day by turnover up to Rs 5 crore / 20 crore / above; cap 0.04% / 0.04% / 0.5% of turnover" + _U,
    "DUE_DAY": "GSTR-1 11th (CGST Rule 59(1)) and 13th quarterly (Rule 59(2)); GSTR-3B 20th (Rule 61(5)) and QRMP "
               "22nd/24th (Rule 61(5) proviso, Notification 82/2020-CT, 10-Nov-2020); CMP-08 18th (Rule 62(1)(i)); "
               "GSTR-5 13th (s.39(5) as amended by Finance Act 2022); GSTR-6 13th (s.39(4), Rule 65); GSTR-7 10th "
               "(s.39(3), Rule 66); GSTR-8 10th (s.52(4), Rule 67); GSTR-11 28th (Rule 82)" + _U,
    "ANNUAL_DUE": "GSTR-9/9C 31 December (CGST Act s.44, Rule 80); GSTR-4 30 April (Rule 62(1)(ii), Notification "
                  "21/2019-CT)" + _U,
    "GSTR9C_TURNOVER_LIMIT": "CGST Rule 80(3) as amended by Notification 30/2021-CT (30-Jul-2021): self-certified 9C "
                             "above Rs 5 crore" + _U,
    "QRMP_22ND_STATES": "Notification 82/2020-CT (10-Nov-2020) Rule 61(5) proviso: category-1 states/UTs file GSTR-3B "
                        "(QRMP) by the 22nd, the rest by the 24th" + _U,
    "GSTR2B_GENERATION_DAY": "CGST Rules r.60(7): the auto-drafted statement in FORM GSTR-2B is made available on the 14th of "
                             "the month following the tax period" + _U,
    "ITC_LAST_CLAIM_MONTH": "CGST Act s.16(4) as amended by Finance Act 2022 (from 1-Oct-2022): 30 November of the next "
                            "FY, i.e. the October return" + _U,
    "TCS_RATE": "CGST Act s.52(1) with Notification 15/2024-CT (10-Jul-2024): 0.25% CGST + 0.25% SGST (0.5% IGST)" + _U,
    "TDS_RATE": "CGST Act s.51(1): 1% CGST + 1% SGST (2% IGST)" + _U,
    "TDS_CONTRACT_THRESHOLD": "CGST Act s.51(1) proviso: contract value exceeding Rs 2.5 lakh" + _U,
    "COMPOSITION_RATES": "CGST Act s.10 with CGST Rule 7 (1% manufacturer / trader, 5% restaurant); 6% services under "
                         "Notification 2/2019-CTR (07-Mar-2019); total of CGST + SGST" + _U,
    "NON_BUSINESS_SHARE": "CGST Rule 42(1)(g): D2 = 5% of C2" + _U,
    "CAPITAL_GOODS_LIFE_MONTHS": "CGST Rule 43(1)(c): useful life five years" + _U,
    "CAPITAL_GOODS_REDUCTION_PER_QUARTER": "CGST Rule 44(1)(b) / Rule 40(2): 5 percentage points per quarter or part" + _U,
    "DELAYED_REFUND_INTEREST": "CGST Act s.56 with Notification 13/2017-CT: 6% p.a." + _U,
    "REFUND_SANCTION_DAYS": "CGST Act s.54(7) and s.56: 60 days from the application" + _U,
    # gap1 P2-01
    "REGISTRATION_APPLY_DAYS": "CGST Act s.25(1) with CGST Rule 8: apply in REG-01 within 30 days from the date of becoming "
                               "liable to register" + _U,
    "AMENDMENT_APPLY_DAYS": "CGST Rule 19(1): REG-14 within 15 days of the change in particulars" + _U,
    "CANCELLATION_APPLY_DAYS": "CGST Rule 20: REG-16 within 30 days of the occurrence of the event warranting cancellation" + _U,
    "SCN_REPLY_WORKING_DAYS": "CGST Rule 22(1)-(2): reply to the REG-17 notice in REG-18 within seven working days of its "
                              "service" + _U,
    "REVOCATION_APPLY_DAYS": "CGST Act s.30(1) as amended by Finance Act 2022 (from 1-Oct-2022, Notification 18/2022-CT) "
                             "and CGST Rule 23(1): REG-21 within 90 days of service of the cancellation order" + _U,
    "REVOCATION_EXTENSION_DAYS": "s.30(1) proviso and Rule 23(1) proviso as amended by Notification 38/2023-CT "
                                 "(04-Aug-2023): extension up to 180 days by the Additional / Joint Commissioner or "
                                 "Commissioner on sufficient cause" + _U,
    "FINAL_RETURN_MONTHS": "CGST Act s.45 with CGST Rule 81: GSTR-10 within three months of the date of cancellation or of "
                           "the cancellation order, whichever is later" + _U,
    "LUT_VALIDITY": "CGST Rule 96A(1) with Notification 37/2017-CT (04-Oct-2017): LUT in RFD-11 for a financial year, "
                    "furnished before the zero-rated supply" + _U,
    "ASMT10_REPLY_DAYS": "CGST Act s.61 with CGST Rule 99(1)-(2): reply in ASMT-11 within the time in the notice, not "
                         "exceeding 30 days (guidance only)" + _U,
    "APPEAL_LIMITS": "CGST Act s.107(1) (3 months from communication of the order) and s.107(4) (further 1 month on "
                     "sufficient cause); s.112(1) (3 months to the Tribunal) and s.112(6) (further 3 months)" + _U,
    "PRE_DEPOSIT": "CGST Act s.107(6) (admitted amount in full + 10% of the disputed tax) and s.112(8) (further 10% before the "
                   "Tribunal), caps Rs 20 crore CGST and SGST each as amended by Finance (No. 2) Act, 2024 (Notification "
                   "17/2024-CT, from 1-Nov-2024); IGST Act s.20 (IGST cap double, Rs 40 crore)" + _U,
    "PRE_DEPOSIT_PENALTY_ONLY_PCT": "CGST Act s.107(6) proviso (Finance Act 2021): appeals against s.129(3) orders need 25% "
                                    "of the penalty" + _U,
    "IMS_DEEMED_ACCEPTED": "CGST Act s.38 and Rule 60 (GSTR-2B); GSTN advisories on the Invoice Management System (from the "
                           "October 2024 tax period): no action = deemed accepted; pending is not available for some "
                           "documents (credit notes: one tax period from October 2025)" + _U,
    "HSN_MIN_DIGITS": "Notification 78/2020-CT (15-Oct-2020, from 1-Apr-2021): 4-digit HSN up to Rs 5 crore aggregate "
                      "turnover (B2B; optional for B2C), 6 digits above" + _U,
}


def constant_names() -> list[str]:
    """Every UPPER-CASE module-level name except CITATIONS itself (the citation scan uses this)."""
    return sorted(k for k in globals() if k.isupper() and not k.startswith("_") and k != "CITATIONS")

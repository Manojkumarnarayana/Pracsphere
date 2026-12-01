"""UT-FU6-02-0x: Feature Upgrade 6, Part 02, item 2.1 - the line tax fields of a supplier bill payload (no database)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.payables.schemas import SupplierBillCreate, SupplierBillLineRead, SupplierBillRead

LINE = {"description": "Rent", "quantity": "1", "unit_price": "100"}


def bill(lines=None, **overrides):
    base = dict(
        organisation_id="o", legal_entity_id="e", supplier_id="s", number="B1", supplier_invoice_number="INV1", bill_date=date(2026, 9, 1),
        due_date=date(2026, 9, 30), currency="INR", payable_account_id="ap", expense_account_id="exp", tax_recoverable_account_id="gst",
        lines=lines or [dict(LINE)],
    )
    base.update(overrides)
    return SupplierBillCreate(**base)


def test_ut_fu6_02_01_older_payload_means_no_category_no_rcm_no_tds():
    payload = bill()
    line = payload.lines[0]
    assert (line.itc_category, line.rcm, line.tds_section, payload.tds_mode) == (None, False, None, "none")


def test_ut_fu6_02_02_explicit_ineligible_needs_the_17_5_clause():
    with pytest.raises(ValidationError, match="Line 1: say which section 17\\(5\\) clause"):
        bill([{**LINE, "itc_category": "ineligible_17_5"}])
    payload = bill([{**LINE, "itc_category": "ineligible_17_5", "itc_block_reason": "  s17_5_food_beverages "}])
    assert payload.lines[0].itc_block_reason == "s17_5_food_beverages"


def test_ut_fu6_02_03_a_reason_on_an_eligible_line_is_dropped():
    payload = bill([{**LINE, "itc_category": "capital_goods", "itc_block_reason": "x"}])
    assert payload.lines[0].itc_block_reason is None


def test_ut_fu6_02_04_unknown_category_refused():
    with pytest.raises(ValidationError):
        bill([{**LINE, "itc_category": "blocked"}])


def test_ut_fu6_02_05_tds_modes_must_match_where_the_section_is():
    with pytest.raises(ValidationError, match="Choose the TDS section of the bill"):
        bill(tds_mode="bill")
    with pytest.raises(ValidationError, match="needs the TDS mode 'bill'"):
        bill(tds_section="194C")
    with pytest.raises(ValidationError, match="Line 1: TDS on a line needs the bill's TDS mode 'line'"):
        bill([{**LINE, "tds_section": "194C"}])
    with pytest.raises(ValidationError, match="needs a TDS section on at least one line"):
        bill(tds_mode="line")
    assert bill(tds_mode="bill", tds_rule_key="s194c_contractor").tds_rule_key == "s194c_contractor"
    assert bill([{**LINE, "tds_section": "194J"}], tds_mode="line").lines[0].tds_section == "194J"


def test_ut_fu6_02_06_tds_rate_and_amount_ranges():
    with pytest.raises(ValidationError, match="TDS rate must be between 0 and 100"):
        bill(tds_mode="bill", tds_section="194C", tds_rate="101")
    with pytest.raises(ValidationError, match="TDS amount cannot be negative"):
        bill([{**LINE, "tds_section": "194C", "tds_amount": "-1"}], tds_mode="line")


def test_ut_fu6_02_07_ineligible_rcm_line_needs_no_input_account():
    rcm = {**LINE, "tax_rate": "18", "rcm": True, "itc_category": "ineligible_17_5", "itc_block_reason": "s17_5_food_beverages"}
    assert bill([rcm], tax_recoverable_account_id=None).lines[0].rcm is True
    with pytest.raises(ValidationError, match="Tax recoverable account is required"):
        bill([{**rcm, "itc_category": "eligible"}], tax_recoverable_account_id=None)
    with pytest.raises(ValidationError, match="Tax recoverable account is required"):  # tax the supplier charges: as before, whatever the category
        bill([{**LINE, "tax_rate": "18"}], tax_recoverable_account_id=None, itc_eligible=False)


def test_ut_fu6_02_08_read_models_carry_the_new_fields_with_defaults():
    line = SupplierBillLineRead(id="l", description="d", quantity=Decimal("1"), unit_price=Decimal("1"), tax_rate=Decimal("0"), line_subtotal=Decimal("1"),
                                tax_amount=Decimal("0"), line_total=Decimal("1"))
    assert (line.itc_category, line.rcm, line.tds_amount) == (None, False, None)
    assert {"tds_mode", "tds_amount", "tds_base", "rcm_tax_total"} <= set(SupplierBillRead.model_fields)

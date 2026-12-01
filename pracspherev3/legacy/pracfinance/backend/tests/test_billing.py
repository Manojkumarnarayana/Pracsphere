from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.billing import gst
from app.modules.billing.common import financial_year, price_document
from app.modules.billing.schemas import (
    CustomerCreate,
    EwayBillCreate,
    FollowUpCreate,
    InvoiceCreate,
    InvoiceLineCreate,
    ReceiptAllocationCreate,
    ReceiptCreate,
)
from app.modules.billing.service import calculate_lines

SCOPE = {"organisation_id": "org-1", "legal_entity_id": "entity-1"}


def line(**kw):
    base = {"item_name": "Laptop", "quantity": Decimal("1"), "unit_price": Decimal("100"), "tax_rate": Decimal("18")}
    base.update(kw)
    return InvoiceLineCreate(**base)


# ---------------------------------------------------------------- legacy calculation
def test_invoice_line_calculation_rounds_money():
    rows, subtotal, tax, total = calculate_lines([line(description="Consulting", quantity=Decimal("2"), unit_price=Decimal("100.005"))])
    assert subtotal == Decimal("200.01")
    assert tax == Decimal("36.00")
    assert total == Decimal("236.01")
    assert rows[0][3] == Decimal("236.01")


def test_due_date_cannot_precede_invoice_date():
    with pytest.raises(ValidationError):
        InvoiceCreate(**SCOPE, customer_id="c", invoice_date=date(2026, 9, 27), due_date=date(2026, 9, 26), lines=[line()])


def test_negative_quantity_is_rejected():
    with pytest.raises(ValidationError):
        line(quantity=Decimal("-1"))


def test_receipt_allocation_requires_settlement_lineage():
    payload = ReceiptAllocationCreate(**SCOPE, invoice_id="invoice", source_type="bank.transaction", source_id="txn",
                                      settlement_account_id="bank-ledger", settlement_date=date(2026, 9, 28), amount=Decimal("100.00"))
    assert payload.settlement_account_id == "bank-ledger"


# ---------------------------------------------------------------- GST helpers
def test_gstin_validation_and_state_match():
    assert gst.validate_gstin("36aabca1234f1z5") == "36AABCA1234F1Z5"
    assert gst.validate_gstin("36AABCA1234F1Z5", "Telangana") == "36AABCA1234F1Z5"
    with pytest.raises(ValueError):
        gst.validate_gstin("36AABCA1234F1Z5", "27")
    with pytest.raises(ValueError):
        gst.validate_gstin("99AABCA1234F1Z5")
    with pytest.raises(ValueError):
        gst.validate_gstin("36AABCA1234F1X5")


def test_pan_must_match_gstin():
    assert gst.validate_pan("AABCA1234F", "36AABCA1234F1Z5") == "AABCA1234F"
    with pytest.raises(ValueError):
        gst.validate_pan("AABCB1234F", "36AABCA1234F1Z5")


def test_intra_state_splits_cgst_sgst_and_inter_state_uses_igst():
    intra = gst.line_tax(Decimal("5"), Decimal("50000"), Decimal("5"), Decimal("18"), inter_state=False)
    assert intra.taxable == Decimal("237500.00")
    assert intra.cgst == intra.sgst == Decimal("21375.00") and intra.igst == 0
    inter = gst.line_tax(Decimal("5"), Decimal("50000"), Decimal("5"), Decimal("18"), inter_state=True)
    assert inter.igst == Decimal("42750.00") and inter.cgst == inter.sgst == 0
    assert intra.total == inter.total


def test_document_totals_round_to_rupee():
    lines = [gst.line_tax(Decimal("3"), Decimal("33.33"), Decimal("0"), Decimal("18"), False)]
    totals = gst.document_totals(lines)
    assert totals.total == Decimal("118.00")
    assert totals.round_off == totals.total - (totals.taxable + totals.tax)


def test_price_document_with_charges_and_export():
    priced = price_document([line(quantity=Decimal("2"), unit_price=Decimal("1000"), discount_pct=Decimal("10"))], "intra", [(Decimal("500"), Decimal("18"))])
    assert priced.lines_gross == Decimal("2000.00")
    assert priced.lines_discount == Decimal("200.00")
    assert priced.charges_total == Decimal("500.00")
    assert priced.totals.taxable == Decimal("2300.00")
    assert priced.totals.cgst == Decimal("207.00")
    export = price_document([line()], "export")
    assert export.totals.tax == 0


def test_gstr1_section_classification():
    assert gst.gstr1_section(customer_gstin="36AABCA1234F1Z5", inter_state=False, invoice_value=Decimal("10")) == "B2B"
    assert gst.gstr1_section(customer_gstin=None, inter_state=True, invoice_value=Decimal("150000")) == "B2CL"
    assert gst.gstr1_section(customer_gstin=None, inter_state=True, invoice_value=Decimal("100000")) == "B2CS"
    assert gst.gstr1_section(customer_gstin=None, inter_state=False, invoice_value=Decimal("500000")) == "B2CS"
    assert gst.gstr1_section(customer_gstin=None, inter_state=True, invoice_value=Decimal("1"), is_export=True) == "EXP"


def test_eway_validity_one_day_per_200_km_expiring_at_midnight():
    ist = timezone(timedelta(hours=5, minutes=30))
    generated = datetime(2026, 9, 20, 11, 24, tzinfo=ist)
    assert gst.eway_validity(generated, 150) == datetime(2026, 9, 21, 23, 59, 59, tzinfo=ist)
    assert gst.eway_validity(generated, 320) == datetime(2026, 9, 22, 23, 59, 59, tzinfo=ist)
    assert gst.eway_validity(generated, 25, over_dimensional=True) == datetime(2026, 9, 22, 23, 59, 59, tzinfo=ist)
    with pytest.raises(ValueError):
        gst.eway_validity(generated, 0)


def test_financial_year_starts_in_april():
    assert financial_year(date(2026, 3, 31)) == 2025
    assert financial_year(date(2026, 4, 1)) == 2026


# ---------------------------------------------------------------- request validation
def test_registered_customer_requires_valid_gstin_and_derives_pan_and_state():
    c = CustomerCreate(**SCOPE, name="ABC Pvt Ltd", gstin="36AABCA1234F1Z5")
    assert c.pan == "AABCA1234F" and c.state_code == "36" and c.place_of_supply == "36"
    with pytest.raises(ValidationError):
        CustomerCreate(**SCOPE, name="No GSTIN Ltd")
    with pytest.raises(ValidationError):
        CustomerCreate(**SCOPE, name="Mismatch", gstin="36AABCA1234F1Z5", state_code="27")
    with pytest.raises(ValidationError):
        CustomerCreate(**SCOPE, name="Consumer", gst_registration_type="consumer", gstin="36AABCA1234F1Z5")
    consumer = CustomerCreate(**SCOPE, name="Walk-in", gst_registration_type="consumer", state_code="Telangana")
    assert consumer.state_code == "36"


def test_line_rejects_non_gst_rate_and_bad_hsn():
    with pytest.raises(ValidationError):
        line(tax_rate=Decimal("17"))
    with pytest.raises(ValidationError):
        line(hsn_sac="12A4")
    assert line(hsn_sac="998231").hsn_sac == "998231"


def test_invoice_source_requires_reference():
    with pytest.raises(ValidationError):
        InvoiceCreate(**SCOPE, customer_id="c", invoice_date=date(2026, 9, 1), source_type="sales_order", lines=[line()])


def test_receipt_allocations_cannot_exceed_amount_and_need_reference():
    with pytest.raises(ValidationError):
        ReceiptCreate(**SCOPE, customer_id="c", receipt_date=date(2026, 9, 1), amount=Decimal("100"), payment_mode="neft", settlement_account_id="a",
                      reference="UTR1", allocations=[{"invoice_id": "i", "amount": "90"}], advance_amount=Decimal("20"))
    with pytest.raises(ValidationError):
        ReceiptCreate(**SCOPE, customer_id="c", receipt_date=date(2026, 9, 1), amount=Decimal("100"), payment_mode="neft", settlement_account_id="a")
    cash = ReceiptCreate(**SCOPE, customer_id="c", receipt_date=date(2026, 9, 1), amount=Decimal("100"), payment_mode="cash", settlement_account_id="a")
    assert cash.reference is None


def test_follow_up_promise_needs_amount_and_date():
    with pytest.raises(ValidationError):
        FollowUpCreate(**SCOPE, customer_id="c", scheduled_at=datetime(2026, 9, 1, tzinfo=timezone.utc), channel="call", assigned_to="R", note="n", promise_amount=Decimal("10"))


def test_eway_bill_vehicle_format():
    ok = EwayBillCreate(**SCOPE, source_type="invoice", invoice_id="i", distance_km=100, vehicle_number="ts 09 ab 1234")
    assert ok.vehicle_number == "TS09AB1234"
    with pytest.raises(ValidationError):
        EwayBillCreate(**SCOPE, source_type="invoice", invoice_id="i", distance_km=100, vehicle_number="BAD")
    with pytest.raises(ValidationError):
        EwayBillCreate(**SCOPE, source_type="invoice", invoice_id="i", distance_km=5000)

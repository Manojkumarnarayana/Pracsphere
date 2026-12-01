from app.modules.payables.schemas import PaymentAllocationCreate
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.payables.schemas import SupplierBillCreate, SupplierBillLineCreate
from app.modules.payables.service import calculate_lines


def test_supplier_bill_calculation():
    rows, subtotal, tax, total = calculate_lines([
        SupplierBillLineCreate(
            description="Cloud hosting",
            quantity=Decimal("2"),
            unit_price=Decimal("500.005"),
            tax_rate=Decimal("18"),
        )
    ])
    assert subtotal == Decimal("1000.01")
    assert tax == Decimal("180.00")
    assert total == Decimal("1180.01")
    assert rows[0][3] == Decimal("1180.01")


def test_tax_requires_recoverable_tax_account():
    with pytest.raises(ValidationError):
        SupplierBillCreate(
            organisation_id="org-1",
            legal_entity_id="entity-1",
            supplier_id="supplier-1",
            number="PB-1",
            supplier_invoice_number="SUP-100",
            bill_date=date(2026, 9, 27),
            due_date=date(2026, 10, 27),
            currency="INR",
            payable_account_id="ap",
            expense_account_id="expense",
            lines=[
                SupplierBillLineCreate(
                    description="Service",
                    quantity=Decimal("1"),
                    unit_price=Decimal("100"),
                    tax_rate=Decimal("18"),
                )
            ],
        )


def test_due_date_before_bill_date_rejected():
    with pytest.raises(ValidationError):
        SupplierBillCreate(
            organisation_id="org-1",
            legal_entity_id="entity-1",
            supplier_id="supplier-1",
            number="PB-2",
            supplier_invoice_number="SUP-101",
            bill_date=date(2026, 9, 27),
            due_date=date(2026, 9, 26),
            currency="INR",
            payable_account_id="ap",
            expense_account_id="expense",
            lines=[
                SupplierBillLineCreate(
                    description="Service",
                    quantity=Decimal("1"),
                    unit_price=Decimal("100"),
                )
            ],
        )


def test_negative_quantity_rejected():
    with pytest.raises(ValidationError):
        SupplierBillLineCreate(
            description="Service",
            quantity=Decimal("-1"),
            unit_price=Decimal("100"),
        )

def test_payment_allocation_requires_settlement_lineage():
    payload = PaymentAllocationCreate(
        organisation_id="org",
        legal_entity_id="entity",
        bill_id="bill",
        source_type="bank.transaction",
        source_id="txn",
        settlement_account_id="bank-ledger",
        settlement_date=date(2026, 9, 28),
        amount=Decimal("100.00"),
    )
    assert payload.settlement_account_id == "bank-ledger"
    assert payload.settlement_date == date(2026, 9, 28)


def _line(**kw):
    base = dict(description="Water bottles", quantity=Decimal("1"), unit_price=Decimal("1000"), tax_rate=Decimal("5"))
    base.update(kw)
    return SupplierBillLineCreate(**base)


def test_split_tax_same_state_is_cgst_plus_sgst():
    from app.modules.payables.service import split_tax

    (c, s, i, t), = split_tax([_line(unit_price=Decimal("35379.05"))], "36", "36")
    assert (c, s, i, t) == (Decimal("884.48"), Decimal("884.47"), Decimal("0"), Decimal("1768.95"))


def test_split_tax_other_state_is_igst():
    from app.modules.payables.service import split_tax

    (c, s, i, t), = split_tax([_line()], "27", "36")
    assert (c, s, i, t) == (Decimal("0"), Decimal("0"), Decimal("50.00"), Decimal("50.00"))


def test_split_tax_printed_amounts_win_over_rate():
    from app.modules.payables.service import split_tax

    (c, s, i, t), = split_tax([_line(cgst_amount=Decimal("25.01"), sgst_amount=Decimal("25.00"))], "36", "36")
    assert (c, s, i, t) == (Decimal("25.01"), Decimal("25.00"), Decimal("0"), Decimal("50.01"))


def test_split_tax_without_place_of_supply_stays_unsplit():
    from app.modules.payables.service import split_tax

    (c, s, i, t), = split_tax([_line()], None, None)
    assert (c, s, i, t) == (Decimal("0"), Decimal("0"), Decimal("0"), Decimal("50.00"))


def test_supplier_gstin_checksum_rejected():
    from app.modules.payables.schemas import SupplierCreate

    with pytest.raises(ValidationError):
        SupplierCreate(organisation_id="o", legal_entity_id="e", code="S1", name="Bad", gstin="36AAKCN8635K1ZX")
    ok = SupplierCreate(organisation_id="o", legal_entity_id="e", code="S1", name="Ok", gstin="36AAKCN8635K1ZU")
    assert ok.state_code == "36"

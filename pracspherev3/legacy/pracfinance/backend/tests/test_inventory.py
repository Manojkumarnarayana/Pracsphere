from app.modules.inventory.schemas import StockCountAdjustment
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.inventory.schemas import MovementCreate, TransferCreate


def test_receipt_requires_unit_cost():
    with pytest.raises(ValidationError):
        MovementCreate(
            organisation_id="org",
            legal_entity_id="entity",
            item_id="item",
            warehouse_id="wh",
            movement_type="receipt",
            movement_date=date(2026, 9, 27),
            quantity=Decimal("1"),
            counter_account_id="grni",
        )


def test_issue_can_derive_average_cost():
    movement = MovementCreate(
        organisation_id="org",
        legal_entity_id="entity",
        item_id="item",
        warehouse_id="wh",
        movement_type="issue",
        movement_date=date(2026, 9, 27),
        quantity=Decimal("2"),
    )
    assert movement.unit_cost is None


def test_transfer_requires_distinct_warehouses():
    with pytest.raises(ValidationError):
        TransferCreate(
            organisation_id="org",
            legal_entity_id="entity",
            item_id="item",
            source_warehouse_id="wh-1",
            destination_warehouse_id="wh-1",
            movement_date=date(2026, 9, 27),
            quantity=Decimal("1"),
        )


def test_negative_quantity_is_rejected():
    with pytest.raises(ValidationError):
        MovementCreate(
            organisation_id="org",
            legal_entity_id="entity",
            item_id="item",
            warehouse_id="wh",
            movement_type="issue",
            movement_date=date(2026, 9, 27),
            quantity=Decimal("-1"),
        )

def test_stock_count_adjustment_contract():
    payload = StockCountAdjustment(
        variance_account_id="variance",
        adjustment_date=date(2026, 9, 28),
        unit_cost=Decimal("12.50"),
    )
    assert payload.unit_cost == Decimal("12.50")

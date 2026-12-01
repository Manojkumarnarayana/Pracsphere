from decimal import Decimal
from uuid import uuid4

from app.models.fixed_asset import FixedAsset
from app.models.fixed_asset_history import FixedAssetHistory


def test_fixed_asset_is_tenant_scoped():
    tenant_id = uuid4()

    row = FixedAsset(
        tenant_id=tenant_id,
        entity_id=uuid4(),
        asset_code="FA-001",
        asset_name="Laptop",
        asset_category="COMPUTERS",
        acquisition_cost=Decimal("75000"),
    )

    assert row.tenant_id == tenant_id


def test_fixed_asset_history_links_asset():
    asset_id = uuid4()

    row = FixedAssetHistory(
        tenant_id=uuid4(),
        asset_id=asset_id,
        event_type="STATUS_CHANGED",
    )

    assert row.asset_id == asset_id

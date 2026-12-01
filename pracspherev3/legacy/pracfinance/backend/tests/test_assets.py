from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.assets.models import Asset, AssetStatus
from app.modules.assets.schemas import AssetCreate, AssetDisposal, AssetImpairment
from app.modules.assets.service import depreciation_amount_for_run, monthly_depreciation


def make_asset():
    return Asset(
        organisation_id="org",
        legal_entity_id="entity",
        asset_class_id="class",
        asset_number="FA-1",
        name="Laptop",
        acquisition_date=date(2026, 4, 1),
        capitalisation_date=date(2026, 4, 1),
        acquisition_cost=Decimal("120000"),
        residual_value=Decimal("12000"),
        useful_life_months=36,
        status=AssetStatus.ACTIVE,
        accumulated_depreciation=Decimal("0"),
        impairment_amount=Decimal("0"),
        net_book_value=Decimal("120000"),
    )


def test_monthly_straight_line_depreciation():
    assert monthly_depreciation(make_asset()) == Decimal("3000.00")


def test_depreciation_does_not_go_below_residual():
    asset = make_asset()
    asset.net_book_value = Decimal("13000")
    assert depreciation_amount_for_run(asset, date(2026, 9, 30)) == Decimal("1000.00")


def test_asset_residual_cannot_exceed_cost():
    with pytest.raises(ValidationError):
        AssetCreate(
            organisation_id="org",
            legal_entity_id="entity",
            asset_class_id="class",
            asset_number="FA-2",
            name="Asset",
            acquisition_date=date(2026, 4, 1),
            capitalisation_date=date(2026, 4, 1),
            acquisition_cost=Decimal("100"),
            residual_value=Decimal("101"),
            counter_account_id="payable",
        )


def test_impairment_must_be_positive():
    with pytest.raises(ValidationError):
        AssetImpairment(
            event_date=date(2026, 9, 27),
            amount=Decimal("0"),
            counter_account_id="impairment-expense",
        )


def test_disposal_proceeds_cannot_be_negative():
    with pytest.raises(ValidationError):
        AssetDisposal(
            disposal_date=date(2026, 9, 27),
            proceeds=Decimal("-1"),
            cash_or_receivable_account_id="bank",
        )


# FU6-03 3.2: templates are constants citing the statute; every template's block exists
def test_fu6_03_templates_cover_the_table():
    from app.modules.assets.templates import TAX_BLOCKS, TEMPLATES

    lives = {t.key: (t.schedule_ii_life_months, t.default_life_months, t.it_wdv_rate) for t in TEMPLATES}
    assert lives == {
        "plant_machinery_general": (180, 180, Decimal("15")), "furniture_fixtures": (120, 120, Decimal("10")),
        "office_equipment": (60, 60, Decimal("15")), "computers_end_user": (36, 36, Decimal("40")),
        "computers_servers_networks": (72, 72, Decimal("40")), "vehicles_motor_cars": (96, 96, Decimal("15")),
        "buildings_non_factory_rcc": (720, 720, Decimal("10")), "buildings_factory": (360, 360, Decimal("10")),
        "intangibles_ipr": (None, 120, Decimal("25")), "leasehold_improvements": (None, 60, Decimal("10")),
    }
    assert all(t.it_block in TAX_BLOCKS and t.citation for t in TEMPLATES)


def test_fu6_03_class_from_template_overrides_and_accounts():
    from app.modules.assets.schemas import ClassFromTemplate
    from app.modules.assets.service import AssetValidationError, class_from_template

    accounts = {"asset": "a", "accumulated_depreciation": "b", "depreciation_expense": "c", "disposal_gain": "d", "disposal_loss": "e"}
    made = class_from_template(ClassFromTemplate(organisation_id="o", legal_entity_id="l", template_key="office_equipment", accounts=accounts,
                                                 overrides={"residual_pct": "2", "it_block": "computers_40"}))
    assert made.code == "OE" and made.default_useful_life_months == 60 and made.residual_pct == Decimal("2")
    assert made.it_block == "computers_40" and made.it_wdv_rate == Decimal("40") and made.asset_account_id == "a"
    with pytest.raises(AssetValidationError):
        class_from_template(ClassFromTemplate(organisation_id="o", legal_entity_id="l", template_key="intangibles_ipr", accounts=accounts,
                                              overrides={"depreciation_method": "written_down_value"}))  # nil residual + WDV


def test_fu6_03_tags_and_residual():
    from app.modules.assets.service import next_tag, resolve_residual

    assert next_tag("FA-OE-", []) == "FA-OE-0001"
    assert next_tag("FA-OE-", ["FA-OE-0001", "FA-OE-0009", "FA-OE-X", "FA-OEM-0099"]) == "FA-OE-0010"
    assert resolve_residual(Decimal("100000"), Decimal("5"), None, None) == (Decimal("5.0000"), Decimal("5000.00"))
    assert resolve_residual(Decimal("100000"), Decimal("5"), Decimal("2.5"), Decimal("9")) == (Decimal("2.5000"), Decimal("2500.00"))
    assert resolve_residual(Decimal("30000"), Decimal("5"), None, Decimal("1000")) == (Decimal("3.3333"), Decimal("1000.00"))

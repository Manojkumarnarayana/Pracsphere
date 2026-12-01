from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.accounting.models import AccountType
from app.modules.pulse.schemas import StatementLayoutCreate
from app.modules.pulse.service import (
    SCHEDULE_III_DIVISION_I_LAYOUTS,
    _schedule_iii_sections,
    build_layout_values,
)


def tagged_row(account_id, code, name, account_type, tags, debit, credit):
    return (
        account_id,
        code,
        name,
        account_type,
        tags,
        Decimal(str(debit)),
        Decimal(str(credit)),
    )


def test_analysis_tag_maps_account_to_schedule_section():
    sections = [
        {
            "key": "trade_receivables",
            "label": "Trade Receivables",
            "account_types": [],
            "account_ids": [],
            "analysis_tags": ["schedule3_trade_receivables"],
            "source_key": None,
            "sign": "natural",
        }
    ]
    values, total, unmapped = build_layout_values(
        "balance_sheet",
        sections,
        [
            tagged_row(
                "ar",
                "1200",
                "Trade Receivables",
                AccountType.ASSET,
                ["schedule3_trade_receivables", "current_asset"],
                125,
                0,
            )
        ],
    )

    assert values == [
        {
            "key": "trade_receivables",
            "label": "Trade Receivables",
            "value": Decimal("125"),
        }
    ]
    assert total == Decimal("125")
    assert unmapped == []


def test_tag_and_account_type_cannot_double_map_same_account():
    sections = [
        {
            "key": "all_assets",
            "label": "All Assets",
            "account_types": ["asset"],
            "account_ids": [],
            "analysis_tags": [],
            "source_key": None,
            "sign": "natural",
        },
        {
            "key": "trade_receivables",
            "label": "Trade Receivables",
            "account_types": [],
            "account_ids": [],
            "analysis_tags": ["schedule3_trade_receivables"],
            "source_key": None,
            "sign": "natural",
        },
    ]

    with pytest.raises(Exception, match="multiple statement sections"):
        build_layout_values(
            "balance_sheet",
            sections,
            [
                tagged_row(
                    "ar",
                    "1200",
                    "Trade Receivables",
                    AccountType.ASSET,
                    ["schedule3_trade_receivables"],
                    125,
                    0,
                )
            ],
        )


def test_duplicate_analysis_tag_is_rejected_by_layout_contract():
    with pytest.raises(ValidationError, match="analysis tags cannot be mapped to multiple sections"):
        StatementLayoutCreate(
            organisation_id="org",
            legal_entity_id="entity",
            code="duplicate-tags",
            name="Duplicate Tags",
            statement_type="balance_sheet",
            sections=[
                {
                    "key": "one",
                    "label": "One",
                    "analysis_tags": ["schedule3_trade_receivables"],
                },
                {
                    "key": "two",
                    "label": "Two",
                    "analysis_tags": ["schedule3_trade_receivables"],
                },
            ],
        )


def test_schedule_iii_division_i_seeds_balance_sheet_and_pnl():
    by_code = {item["code"]: item for item in SCHEDULE_III_DIVISION_I_LAYOUTS}

    assert set(by_code) == {
        "schedule_iii_div_i_bs",
        "schedule_iii_div_i_pnl",
    }
    assert by_code["schedule_iii_div_i_bs"]["statement_type"] == "balance_sheet"
    assert by_code["schedule_iii_div_i_pnl"]["statement_type"] == "profit_and_loss"

    bs_sections = _schedule_iii_sections(by_code["schedule_iii_div_i_bs"])
    pnl_sections = _schedule_iii_sections(by_code["schedule_iii_div_i_pnl"])

    assert any(
        section["analysis_tags"] == ["schedule3_trade_receivables"]
        for section in bs_sections
    )
    assert any(
        section["analysis_tags"] == ["schedule3_equity_share_capital"]
        for section in bs_sections
    )
    assert any(
        section["analysis_tags"] == ["schedule3_revenue_operations"]
        for section in pnl_sections
    )
    assert any(
        section["analysis_tags"] == ["schedule3_finance_costs"]
        for section in pnl_sections
    )


def test_seeded_schedule_iii_tags_are_unique_within_each_layout():
    for definition in SCHEDULE_III_DIVISION_I_LAYOUTS:
        sections = _schedule_iii_sections(definition)
        tags = [tag for section in sections for tag in section["analysis_tags"]]
        assert len(tags) == len(set(tags))

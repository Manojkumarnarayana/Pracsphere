from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.modules.pulse.service import (
    PulseError,
    _validate_cash_flow_layout_sections,
    build_cash_flow_layout_values,
)


def section(source_key: str, *, sign: str = "natural"):
    return SimpleNamespace(source_key=source_key, sign=sign)


def required_sections():
    return [
        section("opening_cash"),
        section("operating"),
        section("investing"),
        section("financing"),
        section("net_change"),
        section("closing_cash"),
        section("cash_reconciliation_difference"),
    ]


def test_cash_flow_layout_requires_core_reconciliation_sources():
    _validate_cash_flow_layout_sections(required_sections())

    with pytest.raises(PulseError, match="missing required"):
        _validate_cash_flow_layout_sections(required_sections()[:-1])


def test_cash_flow_layout_rejects_duplicate_source_keys():
    with pytest.raises(PulseError, match="must be unique"):
        _validate_cash_flow_layout_sections(
            required_sections() + [section("operating")]
        )


def test_cash_flow_layout_builder_uses_summary_values_and_net_change_total():
    summary = {
        "opening_cash": Decimal("100"),
        "operating": Decimal("50"),
        "investing": Decimal("-20"),
        "financing": Decimal("10"),
        "net_change": Decimal("40"),
        "closing_cash": Decimal("140"),
        "cash_reconciliation_difference": Decimal("0"),
    }
    sections = [
        {"key": "opening", "label": "Opening Cash", "source_key": "opening_cash", "sign": "natural"},
        {"key": "investing", "label": "Investing", "source_key": "investing", "sign": "invert"},
        {"key": "net", "label": "Net Change", "source_key": "net_change", "sign": "natural"},
    ]

    values, total = build_cash_flow_layout_values(sections, summary)

    assert values == [
        {"key": "opening", "label": "Opening Cash", "value": Decimal("100")},
        {"key": "investing", "label": "Investing", "value": Decimal("20")},
        {"key": "net", "label": "Net Change", "value": Decimal("40")},
    ]
    assert total == Decimal("40")


def test_cash_flow_layout_builder_rejects_unknown_source_key():
    with pytest.raises(PulseError, match="not available"):
        build_cash_flow_layout_values(
            [{"key": "bad", "label": "Bad", "source_key": "unknown", "sign": "natural"}],
            {"net_change": Decimal("0")},
        )

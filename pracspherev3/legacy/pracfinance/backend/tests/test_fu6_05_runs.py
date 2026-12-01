"""UT-FU6-05-0x: the pure parts of the depreciation run preview (Feature Upgrade 6, Part 05, item 5.1; no database)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.modules.assets.runs import RunItem, build_preview, preview_differences

D = Decimal


def cls(code="OE", **extra):
    return SimpleNamespace(id="c-" + code, code=code, name=code + " class", depreciation_expense_account_id="exp", accumulated_depreciation_account_id="acc", **extra)


def asset(tag, cost="100000", nbv=None, residual="5000", put=date(2026, 6, 1), life=60, method="straight_line", opening_as_of=None, put_to_use=True):
    return SimpleNamespace(id="a-" + tag, asset_tag=tag, asset_number=tag, name="Asset " + tag, acquisition_cost=D(cost), residual_value=D(residual),
                           net_book_value=D(nbv or cost), useful_life_months=life, put_to_use_date=put if put_to_use else None, capitalisation_date=put,
                           book_method=method, opening_as_of=opening_as_of, revaluation_cost_change=D(0))


def test_ut_fu6_05_01_preview_lines_totals_and_accounts():
    oe, it = cls("OE"), cls("IT")
    preview = build_preview([RunItem(asset("FA-OE-0001"), oe, None), RunItem(asset("FA-IT-0001", cost="50000", residual="2500"), it, None)], date(2026, 6, 30))
    by_tag = {line["asset_tag"]: line for line in preview["lines"]}
    assert by_tag["FA-OE-0001"]["depreciation"] == "1560.79"  # 95,000 x 30 / 1,826 (as TT-FU6-03-20)
    assert by_tag["FA-OE-0001"]["opening_nbv"] == "100000.00" and by_tag["FA-OE-0001"]["closing_nbv"] == "98439.21"
    assert by_tag["FA-OE-0001"]["charge_from"] == "2026-06-01" and by_tag["FA-OE-0001"]["charge_to"] == "2026-06-30"
    assert [g["class_code"] for g in preview["class_totals"]] == ["IT", "OE"]
    assert D(preview["total"]) == D(by_tag["FA-OE-0001"]["depreciation"]) + D(by_tag["FA-IT-0001"]["depreciation"])
    assert preview["account_totals"] == [{"expense_account_id": "exp", "accumulated_account_id": "acc", "amount": preview["total"]}]  # one pair, grouped
    assert preview["warnings"] == []


def test_ut_fu6_05_02_warnings():
    oe = cls()
    items = [
        RunItem(asset("FA-OE-0001", put_to_use=False), oe, None),  # no put-to-use date: charged from capitalisation
        RunItem(asset("FA-OE-0002", nbv="5000"), oe, None),  # at its residual
        RunItem(asset("FA-OE-0003"), oe, date(2026, 9, 30)),  # already charged past the period
        RunItem(asset("FA-OE-0004", put=date(2026, 4, 1)), oe, None),  # April and May caught up in June
        RunItem(asset("FA-OE-0005", put=date(2021, 7, 1)), oe, date(2026, 5, 31)),  # life ends 30 Jun 2026
    ]
    preview = build_preview(items, date(2026, 6, 30))
    kinds = {(w["asset_tag"], w["kind"]) for w in preview["warnings"]}
    assert ("FA-OE-0001", "missing_put_to_use") in kinds and ("FA-OE-0002", "fully_depreciated") in kinds
    assert ("FA-OE-0003", "already_charged") in kinds and ("FA-OE-0004", "catch_up") in kinds and ("FA-OE-0005", "life_ends") in kinds
    lines = {line["asset_tag"]: line for line in preview["lines"]}
    assert lines["FA-OE-0002"]["depreciation"] == "0.00" and lines["FA-OE-0003"]["depreciation"] == "0.00"
    assert lines["FA-OE-0005"]["closing_nbv"] == "5000.00"  # trued up to the residual at life end


def test_ut_fu6_05_03_differences():
    oe = cls()
    before = build_preview([RunItem(asset("FA-OE-0001"), oe, None)], date(2026, 6, 30))
    same = build_preview([RunItem(asset("FA-OE-0001"), oe, None)], date(2026, 6, 30))
    assert preview_differences(before, same) == []
    impaired = build_preview([RunItem(asset("FA-OE-0001", nbv="80000"), oe, None)], date(2026, 6, 30))
    diff = preview_differences(before, impaired)
    assert len(diff) == 1 and diff[0].startswith("FA-OE-0001 1560.79 -> ")
    added = build_preview([RunItem(asset("FA-OE-0001"), oe, None), RunItem(asset("FA-OE-0009"), oe, None)], date(2026, 6, 30))
    assert preview_differences(before, added) == ["FA-OE-0009 0.00 -> 1560.79"]
    assert preview_differences(None, before) == ["there is no stored preview"]

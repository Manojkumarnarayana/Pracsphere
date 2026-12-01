"""UT-FU6-06-0x: Feature Upgrade 6, Part 06 - the pure maths of the asset reports (no database)."""
from __future__ import annotations

import io
from datetime import date
from decimal import Decimal

from openpyxl import load_workbook

from app.modules.assets import report_export
from app.modules.assets.reports import (
    COST_ADJUSTMENT,
    DEPRECIATION,
    DISPOSAL,
    IMPAIRMENT,
    IMPAIRMENT_REVERSAL,
    PARTIAL_DISPOSAL,
    REVALUATION,
    STUB,
    AssetFacts,
    CwipEntry,
    Move,
    asset_movement,
    close_legacy_disposal,
    cwip_ageing,
    cwip_movement,
    movement_gaps,
    original_cost,
    position,
    report_range,
)

D = Decimal
FY_START, FY_END = date(2026, 4, 1), date(2027, 3, 31)


def _asset(**extra) -> AssetFacts:
    base = dict(asset_id="a1", tag="FA-OE-0001", name="Printer", class_id="c1", recognised_on=date(2026, 6, 1), cost0=D("100000"))
    return AssetFacts(**{**base, **extra})


def test_ut_fu6_06_01_movement_adds_up_through_every_kind_of_change():
    f = _asset(moves=[
        Move(date(2026, 6, 30), DEPRECIATION, acc=D("1560.79")),
        Move(date(2026, 7, 1), IMPAIRMENT, imp=D("5000")),
        Move(date(2026, 7, 1), PARTIAL_DISPOSAL, cost=D("-40000"), acc=D("-624.32"), imp=D("-2000")),
        Move(date(2026, 7, 31), DEPRECIATION, acc=D("926.05")),
        Move(date(2026, 8, 1), REVALUATION, cost=D("5000")),
        Move(date(2026, 8, 2), IMPAIRMENT_REVERSAL, imp=D("-1000")),
    ])
    m = asset_movement(f, FY_START, FY_END)
    assert m["gross_opening"] == 0 and m["additions"] == D("100000") and m["disposals"] == D("-40000") and m["revaluation"] == D("5000")
    assert m["gross_closing"] == D("65000")
    assert m["dep_for_period"] == D("2486.84") and m["dep_on_disposals"] == D("-2624.32") and m["impairment"] == D("4000")
    assert m["dep_closing"] == D("1862.52") + D("2000")
    assert movement_gaps(m) == (0, 0)
    assert m["net_closing"] == m["gross_closing"] - m["dep_closing"] and m["net_opening"] == 0

    # the next year opens where this one closed; a range inside the year splits it
    nxt = asset_movement(f, date(2027, 4, 1), date(2028, 3, 31))
    assert nxt["gross_opening"] == D("65000") and nxt["dep_opening"] == m["dep_closing"] and nxt["additions"] == 0
    july = asset_movement(f, date(2026, 7, 1), date(2026, 7, 31))
    assert july["gross_opening"] == D("100000") and july["dep_opening"] == D("1560.79") and july["disposals"] == D("-40000")
    assert movement_gaps(july) == (0, 0)
    assert asset_movement(f, date(2026, 4, 1), date(2026, 5, 31)) is None  # not in the register yet


def test_ut_fu6_06_02_full_disposal_and_original_cost():
    moves = [Move(date(2026, 6, 30), DEPRECIATION, acc=D("1000")), Move(date(2026, 7, 15), STUB, acc=D("500")),
             Move(date(2026, 7, 15), DISPOSAL, cost=D("-100000"), acc=D("-1500"))]
    f = _asset(moves=moves)
    assert position(f, date(2026, 7, 14)) == (D("100000"), D("1000"), 0) and position(f, date(2026, 7, 15)) == (0, 0, 0)
    m = asset_movement(f, FY_START, FY_END)
    assert m["dep_for_period"] == D("1500") and m["dep_on_disposals"] == D("-1500") and m["gross_closing"] == 0 and movement_gaps(m) == (0, 0)
    # acquisition_cost keeps the cost at a full disposal; revaluation, debit notes and partial disposals moved it
    assert original_cost(D("100000"), moves) == D("100000")
    assert original_cost(D("63000"), [Move(date(2026, 7, 1), PARTIAL_DISPOSAL, cost=D("-40000")), Move(date(2026, 8, 1), REVALUATION, cost=D("5000")),
                                      Move(date(2026, 6, 5), COST_ADJUSTMENT, cost=D("-2000"))]) == D("100000")


def test_ut_fu6_06_03_opening_import_and_legacy_disposal():
    imported = _asset(recognised_on=date(2026, 3, 31), cost0=D("38500"), acc0=D("19780"), opening_import=True,
                      moves=[Move(date(2026, 4, 30), DEPRECIATION, acc=D("500"))])
    m = asset_movement(imported, FY_START, FY_END)
    assert m["gross_opening"] == D("38500") and m["dep_opening"] == D("19780") and m["additions"] == 0 and not m["imported_in_period"]
    late = _asset(recognised_on=date(2026, 9, 30), cost0=D("38500"), acc0=D("19780"), opening_import=True)
    m = asset_movement(late, FY_START, FY_END)
    assert m["gross_opening"] == D("38500") and m["additions"] == 0 and m["imported_in_period"] and movement_gaps(m) == (0, 0)

    legacy = _asset(moves=[Move(date(2026, 6, 30), DEPRECIATION, acc=D("1000")), Move(date(2026, 7, 1), IMPAIRMENT, imp=D("300"))])
    close_legacy_disposal(legacy, date(2026, 8, 10))
    assert position(legacy, date(2026, 8, 10)) == (0, 0, 0)
    m = asset_movement(legacy, FY_START, FY_END)
    assert m["disposals"] == D("-100000") and m["dep_on_disposals"] == D("-1300") and movement_gaps(m) == (0, 0)


def test_ut_fu6_06_04_cwip_movement_and_fifo_ageing():
    entries = [CwipEntry(date(2023, 1, 10), "bill_line", D("100000")), CwipEntry(date(2024, 12, 1), "journal_line", D("50000")),
               CwipEntry(date(2025, 6, 1), "bill_line", D("30000")), CwipEntry(date(2026, 5, 1), "bill_line", D("20000")),
               CwipEntry(date(2026, 6, 1), "debit_note", D("-5000")), CwipEntry(date(2026, 9, 1), "capitalisation", D("-110000"))]
    mv = cwip_movement(entries, FY_START, FY_END)
    assert mv == {"opening": D("180000"), "additions": D("15000"), "capitalised": D("-110000"), "closing": D("85000")}
    ageing = cwip_ageing(entries, FY_END)
    # 115,000 out takes the 2023 cost (100,000) and 15,000 of December 2024; left: 35,000 (2-3 y... Dec 2024 is 2y4m -> 2-3), 30,000 (1-2), 20,000 (<1)
    assert ageing == {"lt_1y": D("20000"), "y1_2": D("30000"), "y2_3": D("35000"), "gt_3y": 0}
    assert sum(ageing.values()) == mv["closing"]
    assert cwip_ageing(entries, date(2026, 4, 30))["gt_3y"] == D("100000")  # before anything went out


def test_ut_fu6_06_05_range_defaults_to_the_financial_year():
    assert report_range(None, None, today=date(2026, 10, 23)) == (FY_START, FY_END)
    assert report_range(None, None, today=date(2027, 2, 1)) == (FY_START, FY_END)
    assert report_range(date(2026, 7, 1), None) == (date(2026, 7, 1), FY_END)
    assert report_range(None, date(2026, 9, 30)) == (FY_START, date(2026, 9, 30))
    try:
        report_range(date(2026, 9, 1), date(2026, 8, 1))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_ut_fu6_06_06_register_workbook():
    total = {k: "0.00" for k in ("gross_opening", "additions", "disposals", "revaluation", "gross_closing", "dep_opening", "dep_for_period",
                                 "dep_on_disposals", "impairment", "dep_closing", "net_closing", "net_opening")}
    row = {**total, "class_id": "c1", "class_code": "OE", "class_name": "Office equipment", "assets": 2, "additions": "142000.00", "gross_closing": "142000.00"}
    report = {"entity_name": "Synthetic Foods Private Limited", "from": FY_START, "to": FY_END, "notes": ["a note"], "warnings": [],
              "sections": [{"nature": "tangible", "label": "Property, plant and equipment", "classes": [row], "total": {**total, "gross_closing": "142000.00"}},
                           {"nature": "intangible", "label": "Intangible assets", "classes": [], "total": total}],
              "total": {**total, "gross_closing": "142000.00"},
              "cwip": {"projects": [{"code": "WH2", "name": "Warehouse 2", "status": "open", "opening": "0.00", "additions": "160000.00", "capitalised": "0.00",
                                     "closing": "160000.00", "lt_1y": "160000.00", "y1_2": "0.00", "y2_3": "0.00", "gt_3y": "0.00"}],
                       "total": {"opening": "0.00", "additions": "160000.00", "capitalised": "0.00", "closing": "160000.00", "lt_1y": "160000.00",
                                 "y1_2": "0.00", "y2_3": "0.00", "gt_3y": "0.00"}}}
    wb = load_workbook(io.BytesIO(report_export.register_xlsx(report)))
    assert wb.sheetnames == ["Register", "CWIP"]
    values = [c for r in wb["Register"].iter_rows(values_only=True) for c in r if c is not None]
    assert "Synthetic Foods Private Limited" in values and "Gross block" in values and "OE · Office equipment" in values and D("142000.00") in values
    assert "Total fixed assets" in values and "Intangible assets" not in values  # an empty section is left out
    cwip = [c for r in wb["CWIP"].iter_rows(values_only=True) for c in r if c is not None]
    assert "WH2 · Warehouse 2" in cwip and "Less than 1 year" in cwip

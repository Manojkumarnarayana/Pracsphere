"""UT-FU6-05-2x: the pure parts of the opening import (Feature Upgrade 6, Part 05, item 5.3; no database): template, reading, row validation."""
from __future__ import annotations

import io
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from openpyxl import Workbook, load_workbook

from app.modules.assets.opening_import import COLUMNS, build_template, read_workbook, tax_openings, validate_rows

D = Decimal
OE = SimpleNamespace(id="c-oe", code="OE", template_key="office_equipment", residual_pct=D("5"), it_block="pm_15", depreciation_method="straight_line",
                     default_useful_life_months=60)
VEH = SimpleNamespace(id="c-veh", code="VEH", template_key=None, residual_pct=D("5"), it_block=None, depreciation_method="written_down_value",
                      default_useful_life_months=96)


def row(n=2, **values):
    base = {"_row": n, "class": "OE", "asset_name": "Printer", "cost": 100000, "put_to_use_date": datetime(2024, 4, 1), "opening_accumulated_depreciation": 38000,
            "as_of_date": "2026-03-31"}
    return {**base, **values}


def test_ut_fu6_05_20_template_round_trip():
    content = build_template([("OE", "Office equipment", "office_equipment")])
    wb = load_workbook(io.BytesIO(content))
    assert wb.sheetnames == ["Assets", "Instructions"]
    headers = [c.value for c in wb["Assets"][1]]
    assert headers[0] == "Class *" and len(headers) == len(COLUMNS) and "Tax WDV" in headers and "Additional depreciation" in headers
    instructions = " ".join(str(c.value) for r in wb["Instructions"].iter_rows() for c in r if c.value)
    assert "posts NO journal" in instructions and "office_equipment" in instructions and "pm_15" in instructions
    ws = wb["Assets"]
    ws.append(["OE", "Printer", None, 42000, "2025-06-01", "HO", "Asha", 5000, "2026-03-31", None, None, None, "N"])
    ws.append([None] * len(COLUMNS))  # blank rows are skipped
    out = io.BytesIO()
    wb.save(out)
    rows = read_workbook(out.getvalue())
    assert len(rows) == 1 and rows[0]["_row"] == 2 and rows[0]["asset_name"] == "Printer" and rows[0]["cost"] == 42000


def test_ut_fu6_05_21_read_refuses_bad_files():
    with pytest.raises(ValueError, match="not an Excel"):
        read_workbook(b"not a workbook")
    wb = Workbook()
    wb.active.append(["Class", "Asset name"])
    out = io.BytesIO()
    wb.save(out)
    with pytest.raises(ValueError, match="Missing column"):
        read_workbook(out.getvalue())


def test_ut_fu6_05_22_valid_row_and_class_by_template_key():
    [ok] = validate_rows([row(**{"class": "office_equipment", "tax_wdv": "52,000", "additional_dep": "y", "tag": "fa-oe-0100"})], [OE], set())
    assert ok["errors"] == [] and ok["class_id"] == "c-oe" and ok["tag"] == "FA-OE-0100" and ok["cost"] == D("100000.00")
    assert ok["put_to_use_date"] == date(2024, 4, 1) and ok["as_of_date"] == date(2026, 3, 31) and ok["residual_value"] == D("5000.00")
    assert ok["tax_block"] == "pm_15" and ok["tax_wdv"] == D("52000.00") and ok["additional_dep"] is True
    assert tax_openings([ok]) == [{"it_block": "pm_15", "fy_start": date(2026, 4, 1), "opening_wdv": D("52000.00")}]


def test_ut_fu6_05_23_row_errors():
    rows = validate_rows([
        row(2, **{"class": "XX"}),
        row(3, cost="abc"),
        row(4, put_to_use_date="31/13/2025"),
        row(5, opening_accumulated_depreciation=96000),  # > cost - residual (95,000)
        row(6, as_of_date="2024-03-31"),  # before put to use
        row(7, tag="FA-OE-0001"),  # exists in the company
        row(8, tag="T-1"), row(9, tag="t-1"),  # repeated in the file
        row(10, tax_block="nonsense"),
        row(11, **{"class": "VEH", "residual_pct": "0"}),  # WDV with a nil residual
        row(12, additional_dep="maybe"),
        row(13, asset_name=""),
    ], [OE, VEH], {"FA-OE-0001"})
    errors = {r["row"]: " | ".join(r["errors"]) for r in rows}
    assert "does not exist" in errors[2] and "not a number" in errors[3] and "not a date" in errors[4]
    assert "more than cost - residual" in errors[5] and "before the put-to-use date" in errors[6] and "already exists" in errors[7]
    assert errors[8] == "" and "repeated (row 8)" in errors[9] and "Tax block" in errors[10] and "residual above 0%" in errors[11]
    assert "Y or N" in errors[12] and "Asset name is required" in errors[13]
    assert tax_openings(rows) == []


def test_ut_fu6_05_24_warnings():
    [r] = validate_rows([row(put_to_use_date="2019-04-01", opening_accumulated_depreciation=90000, tax_wdv=1000, as_of_date="2026-06-30")], [OE], set())
    assert r["errors"] == [] and any("useful life ended" in w for w in r["warnings"]) and any("not 31 March" in w for w in r["warnings"])
    assert tax_openings([r])[0]["fy_start"] == date(2026, 4, 1)

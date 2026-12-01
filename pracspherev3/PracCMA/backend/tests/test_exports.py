"""Exports: Excel layout and live formulas (recalculated by LibreOffice when installed), CMA and BS & PL PDFs."""
from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
from pathlib import Path

import openpyxl
import pytest

from app.cma import layout
from app.cma.export_pdf import balance_sheet, build_bspl_pdf, build_cma_pdf, profit_and_loss
from app.cma.export_xlsx import build_workbook

from .capture import company, result, settings

R = result()
XLSX = build_workbook(company(), R)


def test_workbook_has_the_six_sheets_of_the_sample():
    wb = openpyxl.load_workbook(io.BytesIO(XLSX))
    assert wb.sheetnames == ["Index", "CMA", "Ratios", "DSCR", "Repayment Schedules", "Cross Check"]


@pytest.mark.parametrize("cell,label", [
    ("A1", "FORM - II : OPERATING STATEMENT"), ("B13", "Net Sales (Item 1 - Item 2)"), ("B62", "Net Profit/Loss (14-15)"),
    ("A71", "FORM - III"), ("B116", "TOTAL LIABILITIES"), ("B168", "TOTAL ASSETS (41+44+50+51)"), ("A179", "FORM - IV"),
    ("B246", "Assessed Bank Finance / MPBF"), ("A260", "FORM - VI"), ("B300", " Total"),
])
def test_cma_sheet_rows_are_at_the_sample_positions(cell, label):
    ws = openpyxl.load_workbook(io.BytesIO(XLSX))["CMA"]
    assert ws[cell].value == label


def test_inputs_are_values_and_totals_are_formulas():
    ws = openpyxl.load_workbook(io.BytesIO(XLSX))["CMA"]
    assert ws["C8"].value == 30000000 and ws["C11"].value == "=C8+C9+C10"
    assert ws["D14"].value == "=IF(C13>0,(D13-C13)/C13,0)" and ws["C14"].value == "=0"
    ratios = openpyxl.load_workbook(io.BytesIO(XLSX))["Ratios"]
    assert ratios["C7"].value == "='CMA'!C11-'CMA'!C12"
    dscr = openpyxl.load_workbook(io.BytesIO(XLSX))["DSCR"]
    assert dscr["C7"].value == "='CMA'!E62"  # DSCR starts at the estimated year


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
def test_every_formula_recalculates_to_the_screen_value():
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "cma.xlsx"
        src.write_bytes(XLSX)
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(Path(d) / "out"), str(src)],
                       check=True, capture_output=True, timeout=180)
        calc = openpyxl.load_workbook(Path(d) / "out" / "cma.xlsx", data_only=True)
    n_act = 2
    checked = 0
    for sheet, rows in layout.SHEETS.items():
        for row in rows:
            if row.kind != "calc":
                continue
            for yi in range(len(R.years)):
                col = 3 + yi if sheet != "DSCR" else (3 + yi - n_act if yi >= n_act else None)
                if col is None:
                    continue
                got, want = calc[sheet].cell(row.row, col).value, R.values[row.key][yi]
                if isinstance(want, str):
                    assert got == want
                else:
                    assert got is not None and abs(float(got) - want) <= max(0.1, abs(want) * 1e-9), (sheet, row.key, yi, got, want)
                checked += 1
    assert checked > 1300


def test_cma_pdf_pages():
    pdf = build_cma_pdf(company(), R, settings(), "Test Firm")
    assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page ") >= 14


def test_bspl_profit_and_totals_agree_with_form_ii():
    for yi in range(len(R.years)):
        pl = profit_and_loss(R, yi)
        assert pl[-1][2] == pytest.approx(R.values["pat"][yi], abs=0.01)
        bs = balance_sheet(R, yi)
        totals = [x[3] for x in bs if x[1] == "Total"]
        assert totals[0] == pytest.approx(totals[1], abs=0.5)
        subs = [x[3] for x in bs if x[4] == "sub"]
        assert sum(subs[:3]) == pytest.approx(totals[0], abs=0.5) and sum(subs[3:]) == pytest.approx(totals[1], abs=0.5)
    pdf = build_bspl_pdf(company(), R, "Test Firm")
    assert pdf.startswith(b"%PDF")

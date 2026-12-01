import io
import json
import uuid
import zipfile
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from xml.sax.saxutils import escape

import pytest
from fastapi import HTTPException

from app.api.v1 import financial_statements as fs_api
from app.core.tenancy import TenantContext
from app.models.financial_statement import FinancialStatement
from app.models.financial_statement_history import FinancialStatementHistory
from app.models.financial_statement_line import FinancialStatementLine
from app.services.financials import summary as summary_service
from app.services.financials.line_catalogue import match_label
from app.services.financials.statement_import import (
    ImportFileError,
    parse_sheet,
    read_workbook,
)


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.value


class FakeDb:
    def __init__(self, *results):
        self.results = list(results)
        self.statements = []
        self.added = []
        self.committed = False

    def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self.results.pop(0) if self.results else None)

    def add(self, row):
        if getattr(row, "id", None) is None:
            row.id = uuid.uuid4()
        self.added.append(row)

    def flush(self):
        pass

    def commit(self):
        self.committed = True

    def refresh(self, row):
        pass

    def of_type(self, model):
        return [row for row in self.added if isinstance(row, model)]


def make_context(role="owner"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Amit Sharma"),
    )


def column_letter(index):
    return chr(ord("A") + index)


def make_xlsx(sheets):
    """Builds a minimal .xlsx: text cells use shared strings, numbers are stored inline."""
    shared = []

    def shared_index(text):
        if text not in shared:
            shared.append(text)
        return shared.index(text)

    sheet_xml = []
    for rows in sheets.values():
        body = []
        for row_index, row in enumerate(rows, start=1):
            cells = []
            for column_index, value in enumerate(row):
                if value is None or value == "":
                    continue
                reference = f"{column_letter(column_index)}{row_index}"
                if isinstance(value, (int, float)):
                    cells.append(f'<c r="{reference}"><v>{value}</v></c>')
                else:
                    cells.append(f'<c r="{reference}" t="s"><v>{shared_index(value)}</v></c>')
            body.append(f'<row r="{row_index}">{"".join(cells)}</row>')
        sheet_xml.append(
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(body)}</sheetData></worksheet>'
        )

    names = list(sheets)
    workbook = (
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + "".join(
            f'<sheet name="{escape(name)}" sheetId="{index}" r:id="rId{index}"/>'
            for index, name in enumerate(names, start=1)
        )
        + "</sheets></workbook>"
    )
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{index}" Target="worksheets/sheet{index}.xml" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/>'
            for index in range(1, len(names) + 1)
        )
        + "</Relationships>"
    )
    strings = (
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        + "".join(f"<si><t>{escape(text)}</t></si>" for text in shared)
        + "</sst>"
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/sharedStrings.xml", strings)
        for index, xml in enumerate(sheet_xml, start=1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", xml)
    return buffer.getvalue()


PROFIT_AND_LOSS_ROWS = [
    ["ABC Private Limited"],
    ["Particulars", "Note", "31 Mar 2025", "31 Mar 2024"],
    ["Income"],
    ["Revenue from Operations", "18", 14943320, 12652011],
    ["Other Income", "19", 235420, 198000],
    ["Expenses"],
    ["(a) Employee Benefits Expense", "21", 1245760, 1100000],
    ["Finance Costs", "22", "3,29,450", "(1,000)"],
    ["Loss on sale of asset", "23", 125000, None],
    ["Depreciation", "24", "12 lakh", 400000],
    ["Profit After Tax", None, 1723645, 1411233],
]


def upload(content, name="financials.xlsx"):
    return SimpleNamespace(filename=name, file=io.BytesIO(content))


# --- parsing ------------------------------------------------------------------


def test_xlsx_rows_are_mapped_validated_and_grouped():
    sheets = read_workbook("financials.xlsx", make_xlsx({"Profit & Loss": PROFIT_AND_LOSS_ROWS}))
    parsed = parse_sheet(sheets[0])

    assert parsed.sheet == "Profit & Loss"
    assert parsed.statement_type == "PROFIT_AND_LOSS"
    assert (parsed.columns.label, parsed.columns.note, parsed.columns.current, parsed.columns.comparative) == (0, 1, 2, 3)
    assert parsed.columns.header_row == 1

    rows = {row.label: row for row in parsed.rows}
    # Title and section heading rows carry no amounts and are not lines.
    assert "ABC Private Limited" not in rows and "Income" not in rows

    revenue = rows["Revenue from Operations"]
    assert (revenue.row_number, revenue.line_code, revenue.status) == (4, "REVENUE_FROM_OPERATIONS", "MAPPED")
    assert revenue.current_value == Decimal("14943320")
    assert revenue.note == "18"

    assert rows["(a) Employee Benefits Expense"].line_code == "EMPLOYEE_BENEFITS_EXPENSE"
    assert rows["Finance Costs"].current_value == Decimal("329450")
    assert rows["Finance Costs"].comparative_value == Decimal("-1000")

    unmapped = rows["Loss on sale of asset"]
    assert unmapped.status == "UNMAPPED" and unmapped.line_group == "Expenses"

    bad = rows["Depreciation"]
    assert bad.status == "ERROR"
    assert bad.issues[0] == {"severity": "ERROR", "message": "Amount format mismatch"}

    assert parsed.summary() == {
        "rows_detected": 7,
        "mapped": 5,
        "unmapped": 1,
        "errors": 1,
        "warnings": 1,
    }


def test_user_override_remaps_a_row():
    sheets = read_workbook("financials.xlsx", make_xlsx({"PL": PROFIT_AND_LOSS_ROWS}))

    parsed = parse_sheet(sheets[0], overrides={9: "OTHER_EXPENSES", 4: None})

    rows = {row.row_number: row for row in parsed.rows}
    assert rows[9].line_code == "OTHER_EXPENSES" and rows[9].status == "MAPPED"
    assert rows[4].line_code is None and rows[4].status == "UNMAPPED"


def test_csv_without_header_row_is_read():
    content = b"Share Capital,500000,500000\nReserves and Surplus,7952011,6923287\nTotal Assets,12367890,10874521\n"

    parsed = parse_sheet(read_workbook("bs.csv", content)[0])

    assert parsed.statement_type == "BALANCE_SHEET"
    assert [row.line_code for row in parsed.rows] == ["SHARE_CAPITAL", "RESERVES_AND_SURPLUS", "TOTAL_ASSETS"]


def test_balance_sheet_totals_must_agree():
    content = b"Particulars,Amount\nTotal Assets,1000\nTotal Equity and Liabilities,900\n"

    parsed = parse_sheet(read_workbook("bs.csv", content)[0])

    assert parsed.rows[1].status == "ERROR"
    assert parsed.rows[1].issues[-1]["message"] == "Total does not match Total Assets"


@pytest.mark.parametrize(
    ("name", "content"),
    [("notes.pdf", b"%PDF"), ("empty.xlsx", b""), ("broken.xlsx", b"not a zip"), ("blank.csv", b"\n\n")],
)
def test_unreadable_files_are_rejected(name, content):
    with pytest.raises(ImportFileError):
        read_workbook(name, content)


def test_label_matching_is_limited_to_the_statement_type():
    assert match_label("Sundry Debtors").code == "TRADE_RECEIVABLES"
    assert match_label("Sundry Debtors", "PROFIT_AND_LOSS") is None
    assert match_label("II. Other income").code == "OTHER_INCOME"


# --- endpoints ----------------------------------------------------------------


def test_preview_parses_on_the_server_and_stores_nothing():
    content = make_xlsx({"PL": PROFIT_AND_LOSS_ROWS, "Notes": [["Prepared by", "Accounts"]]})

    preview = fs_api.preview_statement_import(
        file=upload(content),
        options=json.dumps({"sheet": "PL", "overrides": {"9": "OTHER_EXPENSES"}}),
        context=make_context(),
    )

    assert [sheet.name for sheet in preview.sheets] == ["PL", "Notes"]
    assert preview.file_size == len(content)
    assert preview.headers == ["Particulars", "Note", "31 Mar 2025", "31 Mar 2024"]
    assert (preview.summary.rows_detected, preview.summary.mapped, preview.summary.errors) == (7, 6, 1)


def test_preview_reports_an_unreadable_file_as_bad_request():
    with pytest.raises(HTTPException) as error:
        fs_api.preview_statement_import(file=upload(b"junk"), options="{}", context=make_context())

    assert error.value.status_code == 400


def test_import_requires_financial_statement_admin():
    with pytest.raises(HTTPException) as denied:
        fs_api.preview_statement_import(file=upload(b""), options="{}", context=make_context("member"))

    assert denied.value.status_code == 403


def confirm_options(**overrides):
    values = {"entity_id": str(uuid.uuid4()), "financial_year_id": str(uuid.uuid4())}
    values.update(overrides)
    return json.dumps(values)


def test_confirm_creates_statement_lines_and_history():
    context = make_context()
    # entity lookup, financial year lookup, existing statement lookup
    db = FakeDb(SimpleNamespace(), SimpleNamespace(), None)

    result = fs_api.confirm_statement_import(
        file=upload(make_xlsx({"PL": PROFIT_AND_LOSS_ROWS})),
        options=confirm_options(),
        db=db,
        context=context,
    )

    statement = db.of_type(FinancialStatement)[0]
    lines = db.of_type(FinancialStatementLine)
    history = db.of_type(FinancialStatementHistory)[0]

    assert statement.tenant_id == context.tenant.id
    assert statement.statement_type == "PROFIT_AND_LOSS"
    # One row had a bad amount and one is unmapped, so a person must review it.
    assert statement.status == "REVIEW_REQUIRED"
    assert (result.imported, result.skipped) == (6, 1)

    assert all(line.tenant_id == context.tenant.id and line.statement_id == statement.id for line in lines)
    assert [line.sort_order for line in lines] == [1, 2, 3, 4, 5, 6]
    revenue = lines[0]
    assert (revenue.line_code, revenue.current_value, revenue.source_reference_id) == (
        "REVENUE_FROM_OPERATIONS",
        Decimal("14943320"),
        "PL!4",
    )
    assert "Depreciation" not in {line.line_label for line in lines}

    assert history.event_type == "LINES_IMPORTED"
    assert history.related_reference_id == "financials.xlsx"
    assert db.committed


def test_confirm_can_leave_unmapped_rows_out():
    db = FakeDb(SimpleNamespace(), SimpleNamespace(), None)

    result = fs_api.confirm_statement_import(
        file=upload(make_xlsx({"PL": PROFIT_AND_LOSS_ROWS})),
        options=confirm_options(include_unmapped=False),
        db=db,
        context=make_context(),
    )

    assert (result.imported, result.skipped) == (5, 2)
    assert all(line.line_code for line in db.of_type(FinancialStatementLine))


def existing_statement(**overrides):
    values = dict(
        id=uuid.uuid4(),
        status="IMPORTED",
        approval_status="PENDING",
        audit_status="NOT_AUDITED",
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_confirm_never_overwrites_an_approved_statement():
    db = FakeDb(SimpleNamespace(), SimpleNamespace(), existing_statement(approval_status="APPROVED"))

    with pytest.raises(HTTPException) as error:
        fs_api.confirm_statement_import(
            file=upload(make_xlsx({"PL": PROFIT_AND_LOSS_ROWS})),
            options=confirm_options(replace_existing=True),
            db=db,
            context=make_context(),
        )

    assert error.value.status_code == 409
    assert db.added == [] and not db.committed


def test_confirm_keeps_existing_lines_unless_replacement_is_requested():
    db = FakeDb(SimpleNamespace(), SimpleNamespace(), existing_statement(), uuid.uuid4())

    with pytest.raises(HTTPException) as error:
        fs_api.confirm_statement_import(
            file=upload(make_xlsx({"PL": PROFIT_AND_LOSS_ROWS})),
            options=confirm_options(),
            db=db,
            context=make_context(),
        )

    assert error.value.status_code == 409
    assert db.added == []


def test_confirm_rejects_an_entity_outside_the_tenant():
    db = FakeDb(None)

    with pytest.raises(HTTPException) as error:
        fs_api.confirm_statement_import(
            file=upload(make_xlsx({"PL": PROFIT_AND_LOSS_ROWS})),
            options=confirm_options(),
            db=db,
            context=make_context(),
        )

    assert error.value.status_code == 400
    assert error.value.detail == "Invalid entity"


# --- summary ------------------------------------------------------------------


def test_key_figures_and_ratios_come_from_catalogue_lines():
    current = {
        "REVENUE_FROM_OPERATIONS": Decimal("1000"),
        "PROFIT_BEFORE_TAX": Decimal("150"),
        "FINANCE_COSTS": Decimal("30"),
        "DEPRECIATION_AND_AMORTISATION": Decimal("20"),
        "PROFIT_AFTER_TAX": Decimal("115"),
        "SHARE_CAPITAL": Decimal("100"),
        "RESERVES_AND_SURPLUS": Decimal("400"),
        "TOTAL_ASSETS": Decimal("900"),
        "TRADE_RECEIVABLES": Decimal("200"),
        "TRADE_PAYABLES": Decimal("100"),
        "PROPERTY_PLANT_AND_EQUIPMENT": Decimal("450"),
    }

    figures = summary_service.key_figures(current)
    assert figures["EBITDA"] == Decimal("200")
    assert figures["NET_WORTH"] == Decimal("500")
    assert figures["TOTAL_LIABILITIES"] == Decimal("400")

    ratios = {row["code"]: row for row in summary_service.build_ratios(current, {})}
    assert ratios["NET_PROFIT_MARGIN"]["current"] == Decimal("11.50")
    assert ratios["CURRENT_RATIO"]["current"] == Decimal("2.00")
    # No borrowings and no prior year on file: reported as unknown, never guessed.
    assert ratios["DEBT_TO_EQUITY"]["current"] is None
    assert ratios["NET_PROFIT_MARGIN"]["comparative"] is None

    assert summary_service.build_asset_mix(current) == [
        {"group": "Current Assets", "value": Decimal("200")},
        {"group": "Fixed Assets", "value": Decimal("450")},
    ]


def test_summary_endpoint_reads_selected_year_and_is_tenant_scoped():
    context = make_context()
    entity_id = uuid.uuid4()
    prior = SimpleNamespace(
        id=uuid.uuid4(), fy_label="FY 2023-24", start_date=date(2023, 4, 1), end_date=date(2024, 3, 31),
        prior_financial_year_id=None,
    )
    latest = SimpleNamespace(
        id=uuid.uuid4(), fy_label="FY 2024-25", start_date=date(2024, 4, 1), end_date=date(2025, 3, 31),
        prior_financial_year_id=prior.id,
    )
    statements = [
        SimpleNamespace(id=uuid.uuid4(), financial_year_id=prior.id, statement_type="PROFIT_AND_LOSS"),
        SimpleNamespace(id=uuid.uuid4(), financial_year_id=latest.id, statement_type="PROFIT_AND_LOSS"),
    ]

    def line(statement, code, current, comparative=None):
        return SimpleNamespace(
            statement_id=statement.id, line_code=code, current_value=current, comparative_value=comparative
        )

    lines = [
        line(statements[0], "REVENUE_FROM_OPERATIONS", Decimal("800")),
        line(statements[0], "PROFIT_AFTER_TAX", Decimal("80")),
        line(statements[1], "REVENUE_FROM_OPERATIONS", Decimal("1000"), Decimal("810")),
        line(statements[1], "PROFIT_AFTER_TAX", Decimal("120")),
        line(statements[1], "CUSTOM_LINE", Decimal("5")),
    ]
    db = FakeDb(SimpleNamespace(id=entity_id), [prior, latest], statements, lines)

    summary = fs_api.get_financial_summary(
        entity_id=entity_id, financial_year_id=None, db=db, context=context
    )

    assert summary.fy_label == "FY 2024-25"
    metrics = {metric.code: metric for metric in summary.metrics}
    # The statement's own comparative column wins over the prior year's statement.
    assert (metrics["REVENUE"].current, metrics["REVENUE"].comparative) == (Decimal("1000"), Decimal("810"))
    assert metrics["PROFIT_AFTER_TAX"].comparative == Decimal("80")
    assert [(point.fy_label, point.revenue) for point in summary.trend] == [
        ("FY 2023-24", Decimal("800")),
        ("FY 2024-25", Decimal("1000")),
    ]

    for statement in db.statements:
        compiled = statement.compile()
        assert "tenant_id" in str(compiled)
        assert context.tenant.id in compiled.params.values()


def test_summary_is_empty_when_no_statements_are_on_file():
    entity_id = uuid.uuid4()
    db = FakeDb(SimpleNamespace(id=entity_id), [], [])

    summary = fs_api.get_financial_summary(
        entity_id=entity_id, financial_year_id=None, db=db, context=make_context("member")
    )

    assert summary.financial_year_id is None
    assert summary.metrics == [] and summary.trend == []

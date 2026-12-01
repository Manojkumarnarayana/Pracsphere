"""PracFinancials engine: pure statements logic, no database. The SHEL-B FY 2024-25 working papers are the reference case: the engine must give
the figures the signed workbook gives (balance sheet Rs 90,440, loss before tax Rs 44,000, deferred tax asset Rs 11,440, loss Rs 32,560)."""
from __future__ import annotations

from decimal import Decimal

import pytest

from app.modules.financials import engine
from app.modules.financials.heads import suggest_head
from app.modules.financials.schemas import PackInputs

D = Decimal


def shelb(**overrides) -> PackInputs:
    data = {
        "period": {"start": "2024-06-16", "end": "2025-03-31", "label": "16.06.2024 to 31.03.2025"},
        "company": {"name": "SHEL-B TECHNOLOGIES (P) Ltd", "cin": "U62013TS2024PTC182369", "incorporation_date": "2024-02-19"},
        "lines": [
            {"ledger": "Share Capital", "credit": "100000", "head": "share_capital"},
            {"ledger": "Audit fee Payable", "credit": "5000", "head": "other_current_liabilities"},
            {"ledger": "Rent Payable", "credit": "8000", "head": "other_current_liabilities"},
            {"ledger": "Salaries Payable", "credit": "10000", "head": "other_current_liabilities"},
            {"ledger": "Training Fee", "credit": "25000", "head": "revenue_operations"},
            {"ledger": "Rental Deposit", "debit": "63000", "head": "other_non_current_assets"},
            {"ledger": "Bank Account", "debit": "16000", "head": "cash_equivalents"},
            {"ledger": "Audit Fee Exp A/c", "debit": "5000", "head": "other_expenses"},
            {"ledger": "Rent Exp A/c", "debit": "24000", "head": "other_expenses"},
            {"ledger": "salaries Exp a/c", "debit": "40000", "head": "employee_benefits"},
        ],
        "share_capital": {"face_value": "10", "authorised_shares": 100000, "issued_shares": 10000, "holders": [
            {"name": "Varikuti Venkata Sai Kumar", "shares": 9800, "promoter": True},
            {"name": "Varikuti Sarala Kumari", "shares": 100, "promoter": True},
            {"name": "Naveen Babu Kola", "shares": 100, "promoter": True},
        ]},
        "tax": {"regime": "normal_25", "deferred_tax_rate": "26"},
    }
    data.update(overrides)
    return PackInputs.model_validate(data)


def test_shelb_reference_figures():
    r = engine.compute(shelb())
    assert r["profit_loss"]["total_revenue"] == "25000.00"
    assert r["profit_loss"]["total_expenses"] == "69000.00"
    assert r["profit_loss"]["pbt"] == "-44000.00"
    assert D(r["profit_loss"]["current_tax"]) == 0
    assert D(r["profit_loss"]["deferred_tax"]) == D("-11440")
    assert D(r["profit_loss"]["pat"]) == D("-32560")
    assert r["profit_loss"]["eps"] == "-3.26"
    assert D(r["balance_sheet"]["total_assets"]) == D("90440")
    assert D(r["balance_sheet"]["total_equity_liabilities"]) == D("90440")
    assert D(r["figures"]["reserves_surplus"]) == D("-32560")
    assert D(r["figures"]["deferred_tax_asset"]) == D("11440")
    assert [c for c in r["checks"] if c["level"] == "error"] == []
    assert r["headline"]["balanced"] is True


def test_shelb_ratios_are_from_this_pack():
    ratios = {x["key"]: x for x in engine.compute(shelb())["ratios"]}
    assert D(ratios["current_ratio"]["current"]) == D("0.6957")  # 16,000 / 23,000
    assert D(ratios["debt_equity"]["current"]) == 0
    assert D(ratios["return_on_equity"]["current"]) == D("-0.4828")  # -32,560 / 67,440, not the -34.4 of the external link
    assert D(ratios["net_profit"]["current"]) == D("-1.3024")
    assert ratios["debt_service_coverage"]["current"] is None  # no debt service
    assert ratios["current_ratio"]["prior"] is None


def test_notes_are_numbered_in_schedule_iii_order_and_skip_nil_lines():
    notes = engine.compute(shelb())["notes"]
    assert [(n["no"], n["code"]) for n in notes] == [
        (1, "corporate_information"), (2, "accounting_policies"), (3, "share_capital"), (4, "reserves_surplus"), (5, "other_current_liabilities"),
        (6, "deferred_tax_asset"), (7, "other_non_current_assets"), (8, "cash_equivalents"), (9, "revenue_operations"), (10, "employee_benefits"),
        (11, "other_expenses"), (12, "tax_expense"),
    ]
    share = notes[2]
    assert share["issued_amount"] == "100000" and share["authorised_amount"] == "1000000"
    assert [h["name"] for h in share["over_five_percent"]] == ["Varikuti Venkata Sai Kumar"]
    assert share["holders_reconcile"] is True


def test_unmapped_and_unbalanced_trial_balance_are_errors():
    inputs = shelb()
    inputs.lines[0].head = None
    inputs.lines[1].credit = D("5001")
    codes = {c["code"] for c in engine.compute(inputs)["checks"] if c["level"] == "error"}
    assert {"unmapped_lines", "tb_not_balanced", "bs_not_balanced"} <= codes


def test_profit_brings_tax_provision_and_balances():
    inputs = shelb()
    inputs.lines[4].credit = D("525000")  # revenue 5,25,000 -> profit 4,56,000
    inputs.lines[6].debit = D("516000")
    r = engine.compute(inputs)
    tax = r["tax_computation"]
    assert tax["taxable_income"] == "456000"
    # 25% = 1,14,000; MAT 15% of 4,56,000 = 68,400 is lower; cess 4% = 4,560 -> 1,18,560
    assert tax["basis"] == "normal" and tax["total_tax"] == "118560"
    assert D(r["figures"]["st_provisions"]) == D("118560")
    assert r["headline"]["balanced"] is True


def test_brought_forward_losses_are_set_off_and_mat_can_bind():
    inputs = shelb(tax={"regime": "normal_25", "losses_brought_forward": [{"assessment_year": "2024-25", "amount": "100000"}]})
    inputs.lines[4].credit = D("125000")
    inputs.lines[6].debit = D("116000")  # profit 56,000, all absorbed by the loss
    tax = engine.compute(inputs)["tax_computation"]
    assert tax["losses_set_off"] == "56000.00" and tax["taxable_income"] == "0"
    assert tax["basis"] == "mat"  # 15% of 56,000 = 8,400 + cess
    assert tax["total_tax"] == "8740"
    assert D(tax["losses_carried_forward"]) == D("44000")


def test_115baa_has_no_mat_and_ten_percent_surcharge():
    inputs = shelb(tax={"regime": "section_115baa"})
    inputs.lines[4].credit = D("1025000")
    inputs.lines[6].debit = D("1016000")
    tax = engine.compute(inputs)["tax_computation"]
    # 9,56,000 x 22% = 2,10,320; surcharge 10% = 21,032; cess 4% of 2,31,352 = 9,254.08 -> 2,40,606.08 -> 2,40,610
    assert tax["mat"] == "0" and tax["total_tax"] == "240610"


def test_prior_year_gives_comparatives_and_variance():
    prior = engine.compute(shelb())
    current = shelb()
    current.lines[6].debit = D("26000")
    current.lines[1].credit = D("15000")
    r = engine.compute(current, prior)
    ratios = {x["key"]: x for x in r["ratios"]}
    assert ratios["current_ratio"]["prior"] == "0.6957"
    assert ratios["current_ratio"]["needs_reason"] is False  # 26,000 / 33,000 = 0.7879, +13%
    rows = {row["code"]: row for s in r["balance_sheet"]["sections"] for row in s["rows"]}
    assert rows["cash_equivalents"]["prior"] == "16000.00"


def test_compute_is_deterministic():
    assert engine.compute(shelb()) == engine.compute(shelb())


@pytest.mark.parametrize(("name", "group", "head"), [
    ("Audit fee Payable", None, "other_current_liabilities"),
    ("Training Fee", None, "revenue_operations"),
    ("Rental Deposit", None, "other_non_current_assets"),
    ("Bank Account", None, "cash_equivalents"),
    ("Bank Charges", None, "finance_costs"),
    ("salaries Exp a/c", None, "employee_benefits"),
    ("Rent Exp A/c", None, "other_expenses"),
    ("Share Capital", None, "share_capital"),
    ("Kaveri Industries", ["Sundry Creditors", "Current Liabilities"], "trade_payables_others"),
    ("Director Salary", ["Indirect Expenses"], "employee_benefits"),
    ("IDFC CA -7899", ["Bank Accounts", "Current Assets"], "cash_equivalents"),
    ("Staff Advances", ["Loans & Advances (Asset)", "Current Assets"], "st_loans_advances"),
])
def test_suggested_heads(name, group, head):
    assert suggest_head(name, group) == head


def test_excel_export_is_linked_by_formulas():
    import io
    import re
    from datetime import datetime
    from types import SimpleNamespace

    from openpyxl import load_workbook

    from app.modules.financials.export import build_workbook

    inputs = shelb()
    result = engine.compute(inputs)
    version = SimpleNamespace(inputs_json=engine.jsonable(inputs.model_dump(mode="python")), result_json=result, version_no=3, status="final", source="upload",
                              change_note="=cmd|' /C calc'!A0", created_by_user_id=None, created_at=datetime(2026, 10, 17), finalised_by_user_id=None,
                              finalised_at=None, content_sha256="a" * 64)
    wb = load_workbook(io.BytesIO(build_workbook(SimpleNamespace(financial_year="2024-25"), version, {})))
    formulas = [(ws.title, c.coordinate, c.value) for ws in wb for row in ws.iter_rows() for c in row if c.data_type == "f"]
    # every sheet a formula names exists
    named = {m.strip("'") for _, _, f in formulas for m in re.findall(r"('[^']+'|[A-Za-z][A-Za-z ]*)!", f)}
    assert named <= set(wb.sheetnames), named - set(wb.sheetnames)
    bs = {c.value for row in wb["Balance Sheet"].iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=Notes!")}
    assert bs, "the balance sheet takes its lines from the notes"
    notes = [f for title, _, f in formulas if title == "Notes" and "TB!" in f]
    assert len(notes) >= 8, "the notes add up trial-balance cells"
    assert wb["P&L"]["C22"].value == "=C10-C20-C21" and "Def Tax" in wb["P&L"]["C26"].value
    # a text that looks like a formula (here the change note) is stored as text
    stamp = {r[0]: r[1] for r in wb["Version"].iter_rows(values_only=True) if r[0]}
    assert stamp["Change note"] == "=cmd|' /C calc'!A0" and wb["Version"]["B10"].data_type == "s"


# ------------------------------------------------------------------------------------------- engine 2: the CalcGuru parity set
def two_years(**overrides) -> PackInputs:
    """A small company in its second year on the books: last year's trial balance gives the comparatives and the opening cash."""
    data = {
        "period": {"start": "2025-04-01", "end": "2026-03-31"},
        "company": {"name": "Pracsphere Test Traders Private Limited"},
        "lines": [
            {"ledger": "Share Capital", "group": "Capital Account", "credit": "100000", "head": "share_capital"},
            {"ledger": "Profit and Loss A/c", "group": "Reserves and Surplus", "credit": "15000", "head": "reserves_surplus"},
            {"ledger": "Sales", "group": "Sales Accounts", "credit": "50000", "head": "revenue_operations"},
            {"ledger": "Salaries", "group": "Indirect Expenses", "debit": "20000", "head": "employee_benefits"},
            {"ledger": "Computers", "group": "Fixed Assets", "debit": "30000", "head": "ppe"},
            {"ledger": "Depreciation", "group": "Indirect Expenses", "debit": "3000", "head": "depreciation"},
            {"ledger": "ABC Industries Ltd", "group": "Sundry Debtors", "debit": "10000", "head": "trade_receivables"},
            {"ledger": "HDFC Bank", "group": "Bank Accounts", "debit": "102000", "head": "cash_equivalents"},
        ],
        "prior_lines": [
            {"ledger": "Share Capital", "credit": "100000", "head": "share_capital"},
            {"ledger": "Sales", "credit": "20000", "head": "revenue_operations"},
            {"ledger": "Rent", "debit": "5000", "head": "other_expenses"},
            {"ledger": "HDFC Bank", "debit": "115000", "head": "cash_equivalents"},
        ],
        "share_capital": {"face_value": "10", "issued_shares": 10000},
        "tax": {"current_tax_override": "0", "deferred_tax_rate": "0"},
    }
    data.update(overrides)
    return PackInputs.model_validate(data)


def test_previous_year_trial_balance_gives_comparatives_and_a_cash_flow_that_ties():
    r = engine.compute(two_years())
    assert r["has_prior"] is True and r["prior_source"] == "trial_balance"
    assert r["profit_loss"]["prior"]["pat"] == "15000.00"
    assert D(r["profit_loss"]["pat"]) == D(27000)
    cf = r["cash_flow"]
    assert D(cf["net_operating"]) == D(20000)  # 27,000 + 3,000 depreciation - 10,000 more receivables
    assert D(cf["net_investing"]) == D(-33000)  # the net block rose by 30,000 after 3,000 of depreciation
    assert D(cf["opening_cash"]) == D(115000) and D(cf["closing_derived"]) == D(102000) == D(cf["closing_bs"])
    assert D(cf["difference"]) == 0
    summary = {row["key"]: row["result"] for row in r["check_summary"]}
    assert summary == {"tb_cy": "pass", "tb_py": "pass", "unmapped": "pass", "adjustments": "pass", "bs_cy": "pass", "bs_py": "pass", "cash_flow": "pass"}
    assert not [c for c in r["checks"] if c["code"] == "cash_flow_not_tied"]


def test_last_years_final_version_wins_over_its_trial_balance():
    prior = engine.compute(two_years(prior_lines=[]))
    r = engine.compute(two_years(adjustments=[{"no": 1, "year": "py", "lines": [{"ledger": "Rent", "debit": "1"}, {"ledger": "HDFC Bank", "credit": "1"}]}]), prior)
    assert r["prior_source"] == "final_version"
    assert any(c["code"] == "py_adjustments_ignored" for c in r["checks"])


def test_cash_flow_without_a_previous_year_explains_the_opening_reserves():
    r = engine.compute(two_years(prior_lines=[]))
    cf = r["cash_flow"]
    assert D(cf["difference"]) == D(-15000)  # with nothing before, the opening reserves look like cash that came from nowhere
    assert cf["explanations"] and "Reserves moved by 15000.00" in cf["explanations"][0]
    assert {row["key"]: row["result"] for row in r["check_summary"]}["cash_flow"] == "fail"
    accepted = engine.compute(two_years(prior_lines=[], cash_flow={"accepted_difference": "-15000", "accepted_reason": "first year on the app"}))
    assert {row["key"]: row["result"] for row in accepted["check_summary"]}["cash_flow"] == "pass"
    exempt = engine.compute(two_years(prior_lines=[], cash_flow={"required": False}))
    assert {row["key"]: row["result"] for row in exempt["check_summary"]}["cash_flow"] == "na"
    assert "exempt" in next(n for n in exempt["notes"] if n["code"] == "accounting_policies")["text"]


def test_adjustment_entries_move_the_statements_and_keep_the_books():
    entry = {"no": 1, "kind": "provision", "narration": "Audit fee for the year", "lines": [
        {"ledger": "Audit Fee", "head": "other_expenses", "debit": "5000"},
        {"ledger": "Audit Fee Payable", "head": "other_current_liabilities", "credit": "5000"},
    ]}
    reclass = {"no": 2, "kind": "reclassification", "lines": [
        {"ledger": "Salaries", "credit": "2000"}, {"ledger": "Staff Welfare", "head": "employee_benefits", "debit": "2000"},
    ]}
    base = engine.compute(two_years())
    r = engine.compute(two_years(adjustments=[entry, reclass]))
    assert D(r["profit_loss"]["pat"]) == D(base["profit_loss"]["pat"]) - 5000
    assert r["trial_balance"]["total_debit"] == base["trial_balance"]["total_debit"]  # the books as imported
    assert r["trial_balance"]["adjusted_lines"] == 11
    moved = {x["ledger"]: x for x in r["adjustments"]["ledgers"]}
    assert D(moved["Salaries"]["book"]) == 20000 and D(moved["Salaries"]["final"]) == 18000 and moved["Salaries"]["entries"] == [2]
    assert moved["Audit Fee Payable"]["new"] is True
    assert D(r["balance_sheet"]["difference"]) == 0
    unbalanced = engine.compute(two_years(adjustments=[{"no": 1, "lines": [{"ledger": "Audit Fee", "head": "other_expenses", "debit": "5000"},
                                                                           {"ledger": "Audit Fee Payable", "head": "other_current_liabilities", "credit": "4000"}]}]))
    assert any(c["code"] == "adjustment_not_balanced" for c in unbalanced["checks"])
    assert unbalanced["profit_loss"]["pat"] == base["profit_loss"]["pat"]  # left out until it balances


def test_previous_year_adjustment_entries_correct_the_comparatives():
    r = engine.compute(two_years(adjustments=[{"no": 1, "year": "py", "lines": [{"ledger": "Rent", "debit": "1000"}, {"ledger": "Rent Payable", "head": "other_current_liabilities", "credit": "1000"}]}]))
    assert r["profit_loss"]["prior"]["pat"] == "14000.00"


def test_exceptional_and_extraordinary_items_sit_below_the_operating_profit():
    lines = two_years().model_dump(mode="json")["lines"]
    lines[-1]["debit"] = "100000"
    lines.append({"ledger": "Loss by fire", "debit": "2000", "head": "exceptional_items"})
    r = engine.compute(two_years(lines=lines))
    pl = r["profit_loss"]
    assert D(pl["profit_before_exceptional"]) == D(27000)
    assert D(pl["pbt"]) == D(25000) and pl["exceptional"]["note"]


def test_policies_follow_the_company():
    policies = [x["title"] for x in next(n for n in engine.compute(two_years())["notes"] if n["code"] == "accounting_policies")["items"]]
    assert "Inventories" not in policies and "Property, plant and equipment and depreciation" in policies
    with_stock = two_years(lines=[*two_years().model_dump(mode="json")["lines"][:-1], {"ledger": "Closing Stock", "debit": "2000", "head": "inventories"},
                                  {"ledger": "HDFC Bank", "debit": "100000", "head": "cash_equivalents"}])
    assert "Inventories" in [x["title"] for x in next(n for n in engine.compute(with_stock)["notes"] if n["code"] == "accounting_policies")["items"]]


@pytest.mark.parametrize(("name", "group", "head"), [
    ("TDS Receivable", ["Loans & Advances (Asset)"], "st_loans_advances"),
    ("Interest on Term Loan", ["Indirect Expenses"], "finance_costs"),
    ("Profit and Loss A/c", ["Reserves and Surplus"], "reserves_surplus"),
    ("GST Payable", ["Duties and Taxes"], "other_current_liabilities"),
    ("Share warrants money", None, "share_warrants"),
    ("Software under development", None, "intangible_under_development"),
])
def test_suggestions_read_and_and_ampersand_alike(name, group, head):
    assert suggest_head(name, group) == head


def test_excel_export_carries_adjustments_and_the_cash_flow():
    import io
    from datetime import datetime
    from types import SimpleNamespace

    from openpyxl import load_workbook

    from app.modules.financials.export import build_workbook

    inputs = two_years(adjustments=[{"no": 1, "narration": "Audit fee", "lines": [
        {"ledger": "Audit Fee", "head": "other_expenses", "debit": "5000"}, {"ledger": "Audit Fee Payable", "head": "other_current_liabilities", "credit": "5000"}]}])
    result = engine.compute(inputs)
    version = SimpleNamespace(inputs_json=engine.jsonable(inputs.model_dump(mode="python")), result_json=result, version_no=1, status="draft", source="manual",
                              change_note="test", created_by_user_id=None, created_at=datetime(2026, 11, 15), finalised_by_user_id=None, finalised_at=None,
                              content_sha256="b" * 64)
    wb = load_workbook(io.BytesIO(build_workbook(SimpleNamespace(financial_year="2025-26"), version, {})))
    assert {"Adjustments", "Cash Flow"} <= set(wb.sheetnames)
    tb_ledgers = {row[0].value for row in wb["TB"].iter_rows()}
    assert "Audit Fee Payable" in tb_ledgers  # the TB sheet is the adjusted trial balance, so the formulas tie


def test_calcguru_reference_case():
    """The trial balance keyed into the CalcGuru Balance Sheet App on 2026-11-15: same balance sheet, loss and EPS (Rs in thousands there)."""
    rows = [("Furniture & Fixtures", "Fixed Assets", 450000, 0), ("Computers", "Fixed Assets", 180000, 0), ("ABC Industries Ltd", "Sundry Debtors", 620000, 0),
            ("Closing Stock", "Stock-in-Hand", 380000, 0), ("Cash", "Cash-in-Hand", 25000, 0), ("HDFC Bank Current A/c", "Bank Accounts", 540000, 0),
            ("TDS Receivable", "Loans & Advances (Asset)", 42000, 0), ("Purchases", "Purchase Accounts", 4380000, 0), ("Salaries", "Indirect Expenses", 960000, 0),
            ("Rent", "Indirect Expenses", 360000, 0), ("Depreciation", "Indirect Expenses", 95000, 0), ("Bank Charges", "Indirect Expenses", 8000, 0),
            ("Interest on Term Loan", "Indirect Expenses", 72000, 0), ("Share Capital", "Capital Account", 0, 1000000),
            ("Profit and Loss A/c", "Reserves and Surplus", 0, 412000), ("HDFC Term Loan", "Secured Loans", 0, 600000),
            ("XYZ Suppliers Pvt Ltd", "Sundry Creditors", 0, 410000), ("GST Payable", "Duties and Taxes", 0, 60000), ("TDS Payable", "Duties and Taxes", 0, 18000),
            ("Sales", "Sales Accounts", 0, 5600000), ("Interest Received", "Indirect Incomes", 0, 12000)]
    lines = [{"ledger": n, "group": g, "debit": str(d), "credit": str(c), "head": suggest_head(n, [g])} for n, g, d, c in rows]
    assert all(line["head"] for line in lines)
    r = engine.compute(PackInputs.model_validate({"period": {"start": "2025-04-01", "end": "2026-03-31"}, "lines": lines,
                                                  "share_capital": {"face_value": "10", "issued_shares": 100000},
                                                  "tax": {"current_tax_override": "0", "deferred_tax_rate": "0"}}))
    assert D(r["balance_sheet"]["total_assets"]) == D(2237000) and D(r["balance_sheet"]["difference"]) == 0
    assert D(r["figures"]["reserves_surplus"]) == D(149000)
    assert D(r["profit_loss"]["total_revenue"]) == D(5612000) and D(r["profit_loss"]["total_expenses"]) == D(5875000)
    assert D(r["profit_loss"]["pat"]) == D(-263000) and r["profit_loss"]["eps"] == "-2.63"
    assert D(r["cash_flow"]["difference"]) == D(-412000)  # exactly the opening reserves, which it explains

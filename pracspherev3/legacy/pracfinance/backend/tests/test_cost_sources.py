"""UT-COST02-xx: pure rules of PracCost phase 02 - cost basis, source identity and hashing, currency and dedupe (no database)."""
from __future__ import annotations

from decimal import Decimal

from app.modules.cost import basis as B

D = Decimal


def _v(*rules, inventory_basis="consumption"):
    return B.BasisVersion(id="v", version_no=1, inventory_basis=inventory_basis, rules=tuple(rules))


def test_ut_cost02_01_account_type_defaults_count_a_bill_and_its_payment_once():
    v = B.DEFAULT_VERSION
    # Bill: Dr expense 1000 / Cr AP 1000. Payment: Dr AP 1000 / Cr bank 1000.
    assert B.decide(v, "exp", "expense", "payables.bill").basis == B.COST
    assert B.decide(v, "ap", "liability", "payables.bill") == B.Classification(B.EXCLUDED, "balance_sheet", None, "exclude")
    assert B.decide(v, "ap", "liability", "payables.payment").basis == B.EXCLUDED
    assert B.decide(v, "bank", "asset", "payables.payment").basis == B.EXCLUDED
    # Invoice revenue counts; the receipt only moves AR and bank.
    assert B.decide(v, "sales", "income", "billing.invoice").basis == B.REVENUE
    assert B.decide(v, "ar", "asset", "billing.receipt").basis == B.EXCLUDED


def test_ut_cost02_02_most_specific_rule_wins_whatever_the_order():
    by_type = B.BasisRule("r1", "exclude", "not_operating", account_type="expense")
    by_source = B.BasisRule("r2", "exclude", "internal_transfer", source_type="cash.transfer")
    by_account = B.BasisRule("r3", "cost", account_id="tax")
    by_both = B.BasisRule("r4", "exclude", "recoverable_tax", account_id="tax", source_type="payables.bill")
    for rules in ((by_type, by_source, by_account, by_both), (by_both, by_account, by_source, by_type)):
        v = _v(*rules)
        assert B.decide(v, "tax", "expense", "payables.bill").rule_id == "r4"
        assert B.decide(v, "tax", "expense", "expenses.claim").rule_id == "r3"
        assert B.decide(v, "other", "expense", "cash.transfer").rule_id == "r2"
        assert B.decide(v, "other", "expense", "expenses.claim").rule_id == "r1"
        assert B.decide(v, "other", "income", "billing.invoice").rule_id is None


def test_ut_cost02_03_inventory_basis_counts_purchase_or_consumption_never_both():
    purchase = B.BasisRule("p", "inventory_purchase", account_id="purch")
    cogs = B.BasisRule("c", "inventory_consumption", account_id="cogs")
    cons = _v(purchase, cogs, inventory_basis="consumption")
    assert B.decide(cons, "purch", "expense", "payables.bill") == B.Classification(B.EXCLUDED, "counted_at_consumption", "p", "inventory_purchase")
    assert B.decide(cons, "cogs", "expense", "inventory.issue").basis == B.COST
    buy = _v(purchase, cogs, inventory_basis="purchase")
    assert B.decide(buy, "purch", "expense", "payables.bill").basis == B.COST
    assert B.decide(buy, "cogs", "expense", "inventory.issue") == B.Classification(B.EXCLUDED, "counted_at_purchase", "c", "inventory_consumption")


def test_ut_cost02_04_signs_make_returns_credits_and_reversals_reduce():
    assert B.signed_amount(B.COST, D("1000"), D("0")) == D("1000")
    assert B.signed_amount(B.COST, D("0"), D("200")) == D("-200")  # purchase return / reversal of an expense
    assert B.signed_amount(B.REVENUE, D("0"), D("5000")) == D("5000")
    assert B.signed_amount(B.REVENUE, D("300"), D("0")) == D("-300")  # credit note debits revenue
    assert B.signed_amount(B.COST, D("1000"), D("0")) + B.signed_amount(B.COST, D("0"), D("1000")) == 0


def test_ut_cost02_05_rule_validation():
    assert B.validate_rule("exclude", "capex", "a", None, None, None) == []
    assert B.validate_rule("exclude", None, "a", None, None, None) == ["Say why the lines are excluded"]
    assert B.validate_rule("exclude", "other", "a", None, None, " ") == ["An 'other' exclusion needs a note"]
    assert B.validate_rule("cost", "capex", "a", None, None, None) == ["Only an exclusion carries a reason"]
    assert B.validate_rule("cost", None, None, None, None, None) == ["A rule needs an account, an account type or a source type"]
    assert B.validate_rule("cost", None, "a", "expense", None, None) == ["An account-type rule cannot also name an account or a source type"]
    assert B.validate_rule("magic", None, "a", None, None, None) == ["Unknown treatment 'magic'"]


# ---------------------------------------------------------------- sources (pure helpers)
from datetime import date  # noqa: E402

from app.modules.cost import authority as A  # noqa: E402
from app.modules.cost import basis_policy as P  # noqa: E402
from app.modules.cost import documents as DOC  # noqa: E402
from app.modules.cost import sources as S  # noqa: E402


def test_ut_cost02_06_tally_entries_net_per_ledger_with_tally_signs():
    entries = [{"ledger": "Freight  Inward", "amount": "-400.00"}, {"ledger": "freight inward", "amount": "-300.00"}, {"ledger": "HDFC Bank", "amount": "700.00"},
               {"ledger": "Round off", "amount": "0.50"}, {"ledger": "Round off", "amount": "-0.50"}, {"ledger": "", "amount": "5"}]
    assert S.tally_lines_of(entries) == [("Freight Inward", D("700.00"), D("0")), ("HDFC Bank", D("0"), D("700.00"))]


def test_ut_cost02_07_authority_defaults_to_ledger_and_duplicates_need_an_explicit_link():
    ranges = [S.AuthorityRange("cost", "tally", date(2026, 9, 1), date(2026, 9, 30))]
    assert S.authority_for(ranges, "cost", date(2026, 9, 15)) == "tally"
    assert S.authority_for(ranges, "cost", date(2026, 10, 1)) == "pracledger"
    assert S.authority_for(ranges, "revenue", date(2026, 9, 15)) == "pracledger"
    assert S.authority_status("ledger", "pracledger", linked=True) == "counted"
    assert S.authority_status("tally", "pracledger", linked=True) == "duplicate"
    assert S.authority_status("tally", "pracledger", linked=False) == "outside_authority"
    assert S.authority_status("ledger", "tally", linked=False) == "outside_authority"
    assert A.overlaps(date(2026, 4, 1), None, date(2027, 1, 1), date(2027, 3, 31))
    assert not A.overlaps(date(2026, 4, 1), date(2026, 6, 30), date(2026, 7, 1), None)


def test_ut_cost02_08_hashes_change_only_with_what_matters():
    base = dict(line_id="l", journal_id="j", account_id="a", debit=D("10.000000"), credit=D("0"), dimension_set_id=None, status="posted",
                effective_date=date(2026, 9, 1), currency="INR", reversal_of_id=None, reversed_by_id=None)
    h = S.ledger_hash(**base)
    assert h == S.ledger_hash(**{**base, "debit": D("10")})  # the same amount however it is written
    assert h != S.ledger_hash(**{**base, "status": "reversed", "reversed_by_id": "r"})
    t = S.tally_hash("g", "1", "Rent", D("-300"), date(2026, 9, 1), False, True)
    assert t == S.tally_hash("g", "1", " rent ", D("-300.00"), date(2026, 9, 1), False, True)
    assert t != S.tally_hash("g", "2", "Rent", D("-300"), date(2026, 9, 1), False, True)
    assert t != S.tally_hash("g", "1", "Rent", D("-300"), date(2026, 9, 1), False, False)


def test_ut_cost02_09_policy_version_for_date():
    v1 = B.BasisVersion("v1", 1)
    v2 = B.BasisVersion("v2", 2)
    versions = [(None, B.DEFAULT_VERSION), (date(2026, 9, 1), v1), (date(2026, 10, 1), v2)]
    assert P.for_date(versions, date(2026, 8, 31)) is B.DEFAULT_VERSION
    assert P.for_date(versions, date(2026, 9, 30)) is v1
    assert P.for_date(versions, date(2026, 10, 1)) is v2


def test_ut_cost02_10_totals_count_only_counted_converted_lines():
    def row(basis, amount, authority="counted", base=True, coverage="mapped", reason=None, currency="INR"):
        return {"debit": max(amount, D(0)), "credit": max(-amount, D(0)), "authority": authority, "basis": basis, "amount": amount,
                "base_amount": amount if base else None, "currency": currency, "coverage": coverage, "basis_reason": reason, "basis_reason_label": reason}
    t = S.totals([row("cost", D("100")), row("cost", D("50"), authority="duplicate"), row("cost", D("25"), base=False, currency="USD"),
                  row("revenue", D("300"), coverage="not_cost"), row("excluded", D("18"), coverage="not_cost", reason="recoverable_tax"),
                  row("cost", D("-10"), coverage="unclassified")])
    assert t["counted"] == {"cost": D("90"), "revenue": D("300"), "excluded": D("18"), "lines": 4}
    assert t["by_authority"]["duplicate"] == {"lines": 1, "amount": D("50")}
    assert t["unconverted"] == {"USD": {"lines": 1, "amount": D("25")}}
    assert t["coverage"]["mapped"] == {"lines": 1, "amount": D("100")} and t["coverage"]["unclassified"] == {"lines": 1, "amount": D("-10")}
    assert t["excluded_by_reason"]["recoverable_tax"]["amount"] == D("18")


def test_ut_cost02_11_document_registry_is_explicit():
    assert DOC.doc_ref("billing.invoice", "inv-1")[1] == "inv-1"
    assert DOC.doc_ref("billing.receipt-application", "rcpt-1:abc")[1] == "rcpt-1"
    assert DOC.doc_ref("automate.voucher", "v-1:r3")[1] == "v-1" and DOC.voucher_revision("v-1:r3") == 3 and DOC.voucher_revision("v-1") == 1
    assert DOC.doc_ref("assets.impairment", "asset-1:2026-09-30")[1] == "asset-1"
    assert DOC.doc_ref("billing.credit-note-allocation", "random") is None  # its source_id is not a document id: no link rather than a guess
    assert DOC.doc_ref("billing.invoice-void", "journal-id") is None  # a void is resolved through reversal_of_id, not its source_id
    for a in DOC.ADAPTORS.values():
        assert ":e" in a.sql and ":o" in a.sql  # every document read is company-scoped

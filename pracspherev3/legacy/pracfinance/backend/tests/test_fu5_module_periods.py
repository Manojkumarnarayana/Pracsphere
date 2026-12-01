"""UT-FU5-01-xx: the pure rules of module-wise period status (Feature Upgrade 5, Part 01). No database."""
from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.accounting import module_periods as mp
from app.accounting.models import Period, PeriodModule, PeriodStatus
from app.accounting.schemas import ModuleReopenRequestCreate, ModuleStatusChange
from app.accounting.service import PeriodNotPostableError


def _period(start: date, end: date, name: str = "Sep 2026") -> Period:
    return Period(id="p1", legal_entity_id="e1", name=name, start_date=start, end_date=end, status=PeriodStatus.OPEN)


def test_ut_fu5_01_01_modules_are_the_request_list_and_gl_is_not_one():
    assert mp.MODULES == ("BANK", "CASH", "BILLING", "PAYABLES", "EXPENSES", "INVENTORY", "ASSETS", "TAX")
    assert mp.GL not in mp.MODULES and {m.value for m in PeriodModule} == set(mp.MODULES)
    assert set(mp.MODULE_LABELS) == {mp.GL, *mp.MODULES} and mp.MODULE_LABELS["BILLING"] == "PracBilling"
    assert mp.normalise_module("billing") == "BILLING" and mp.normalise_module("GL") is None and mp.normalise_module("ledger") is None


def test_ut_fu5_01_02_only_forward_moves_are_moves():
    assert mp.is_forward("open", "soft_locked") and mp.is_forward("open", "hard_closed") and mp.is_forward("soft_locked", "hard_closed")
    for a, b in (("soft_locked", "open"), ("hard_closed", "soft_locked"), ("hard_closed", "open"), ("open", "open"), ("hard_closed", "hard_closed")):
        assert not mp.is_forward(a, b)


def test_ut_fu5_01_03_messages_name_the_app_and_the_month():
    period = _period(date(2026, 9, 1), date(2026, 9, 30), name="2026-09")
    assert mp.period_label(period) == "Sep 2026"
    assert mp.period_label(_period(date(2026, 7, 1), date(2026, 9, 30), name="Q2 FY 2026-27")) == "Q2 FY 2026-27"
    closed = mp.ModuleClosedError(module="BILLING", period=period, status="hard_closed")
    assert str(closed) == "PracBilling is closed for Sep 2026 - ask an approver to reopen"
    soft = mp.ModuleClosedError(module="BILLING", period=period, status="soft_locked")
    assert str(soft) == "PracBilling is soft-locked for Sep 2026 - only adjusting entries by an approver can be posted"
    assert isinstance(closed, PeriodNotPostableError)  # every caller that handles a closed period still does
    assert closed.payload == {"code": "module_period_closed", "module": "BILLING", "module_label": "PracBilling", "period_id": "p1",
                              "period_name": "2026-09", "period_label": "Sep 2026", "status": "hard_closed"}


def test_ut_fu5_01_04_request_bodies_need_reasons():
    with pytest.raises(ValidationError):
        ModuleStatusChange(status="soft_locked", reason="")
    with pytest.raises(ValidationError):
        ModuleReopenRequestCreate(reason="too short")  # 9 characters
    assert ModuleReopenRequestCreate(reason="Late supplier bill").reason == "Late supplier bill"
    assert mp.clean_reason("  two   words ", 3) == "two words" and mp.clean_reason("ab", 3) is None


# ------------------------------------------------------------------------------------------------------------- 1.2 module of a journal
def test_ut_fu5_01_05_module_of_a_journal_by_source_type_and_voucher_type():
    assert mp.module_for_source_type("billing.invoice") == "BILLING"
    assert mp.module_for_source_type("billing.something-new") == "BILLING"  # the prefix rule
    assert mp.module_for_source_type("payables.bill") == "PAYABLES" and mp.module_for_source_type("cash.transaction") == "CASH"
    assert mp.module_for_source_type("expenses.claim") == "EXPENSES" and mp.module_for_source_type("inventory.movement") == "INVENTORY"
    assert mp.module_for_source_type("assets.depreciation_run") == "ASSETS"
    assert mp.module_for_source_type("bank.suspense-reclass") == "BANK" and mp.module_for_source_type("bank.cheque-bounce-charge") == "BANK"
    for gl in ("close.adjustment", "manual", "", None, "test.fu06", "connect.import"):
        assert mp.module_for_source_type(gl) == "GL"
    expected = {"sales": "BILLING", "receipt": "BILLING", "credit_note": "BILLING", "purchase": "PAYABLES", "payment": "PAYABLES",
                "debit_note": "PAYABLES", "contra": "BANK", "journal": "GL"}
    for voucher_type, module in expected.items():
        assert mp.module_for_source_type("automate.voucher", voucher_type) == module
        assert mp.module_for_source_type("automate.voucher.reversal", voucher_type) == module
    assert mp.module_for_source_type("automate.voucher") == "GL" and mp.module_for_source_type("automate.voucher", "unknown") == "GL"
    from app.modules.automate.bookkeeping.classify import VoucherType

    assert set(mp.PAM_VOUCHER_TYPE_MODULES) == {t.value for t in VoucherType}  # every voucher type is mapped


# The functions that hand a journal source_type to the engine, and where the source_type is: (keyword, position).
POSTING_CALLS = {
    "JournalCreate": ("source_type", None), "EntryRequest": ("source_type", 2), "reverse_entry": ("source_type", None),
    "reverse_for_document_void": ("source_type", None), "reverse_journal": ("source_type", 2), "reverse_journal_once": ("source_type", None),
    "unwind_receipt": ("source_type", None), "Identity": ("source_type", 0), "_post": ("source_type", None),
    "reverse_as_planned": ("source_type", None),  # FU5-04 4.3: the auto-reversal of a manual journal
}
# Names that are posting helpers only in one file (``Identity`` and ``_post`` mean other things elsewhere).
POSTING_CALL_FILES = {"Identity": {"modules/automate/vouchers/posting_logic.py"},
                      "_post": {"modules/billing/invoicing_service.py", "modules/billing/service.py",  # billing/service.py imports invoicing_service._post
                                "modules/assets/lifecycle.py"}}  # FU6-05 lifecycle._post(session, asset, source_type, ...) (FU5 / FU6 merge)
# Where a helper of one file takes the source type at another position than POSTING_CALLS says.
POSTING_CALL_POSITIONS = {("_post", "modules/assets/lifecycle.py"): 2}
# Indirections the scan cannot resolve to a literal, each checked by hand: the value is a parameter that carries one of the literals found
# elsewhere (or the caller's own, for the manual journal route).
ALLOWED_INDIRECT = {
    ("accounting/posting/__init__.py", "request.source_type"),  # _payload: the EntryRequest's own
    ("accounting/posting/__init__.py", "source_type"),  # _reverse: the caller's reversal source type
    ("modules/automate/vouchers/posting.py", "identity.source_type"),  # posting_logic.Identity(SOURCE_TYPE / REVERSAL_SOURCE_TYPE)
    ("modules/billing/invoicing_service.py", "source_type"),  # _post / reverse_journal parameters (literals at their callers)
    ("modules/bank/suspense_service.py", "source_type"),  # reverse_journal_once / unwind_receipt parameters (literals at their callers)
    ("modules/assets/lifecycle.py", "source_type"),  # FU6-05 _post's parameter (literals at its callers)
}


def _journal_source_types() -> tuple[set[str], set[tuple[str, str]]]:
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app"
    literals: set[str] = set()
    unresolved: set[tuple[str, str]] = set()
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        constants: dict[str, ast.AST] = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                constants[node.targets[0].id] = node.value

        def resolve(value: ast.AST, depth: int = 0) -> list[str] | None:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                return [value.value]
            if isinstance(value, ast.Name) and value.id in constants and depth < 6:
                return resolve(constants[value.id], depth + 1)
            if isinstance(value, ast.Dict):
                out: list[str] = []
                for item in value.values:
                    got = resolve(item, depth + 1)
                    if got is None:
                        return None
                    out += got
                return out
            if isinstance(value, ast.Subscript):
                return resolve(value.value, depth + 1)
            return None

        rel = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name not in POSTING_CALLS or rel not in POSTING_CALL_FILES.get(name, {rel}):
                continue
            keyword, position = POSTING_CALLS[name]
            position = POSTING_CALL_POSITIONS.get((name, rel), position)
            value = next((kw.value for kw in node.keywords if kw.arg == keyword), None)
            if value is None and position is not None and len(node.args) > position:
                value = node.args[position]
            if value is None:
                continue
            got = resolve(value)
            if got is None:
                unresolved.add((rel, ast.unparse(value)))
            else:
                literals.update(got)
    return literals, unresolved


def test_ut_fu5_01_06_every_journal_source_type_in_the_code_is_mapped_to_a_module():
    """A new kind of journal fails here until it is listed in KNOWN_JOURNAL_SOURCE_TYPES with its module (or the scan is taught its indirection)."""
    literals, unresolved = _journal_source_types()
    assert unresolved <= ALLOWED_INDIRECT, f"source types the scan cannot resolve: {sorted(unresolved - ALLOWED_INDIRECT)}"
    assert literals, "the scan found no posting call at all"
    unmapped = sorted(literals - set(mp.KNOWN_JOURNAL_SOURCE_TYPES))
    assert not unmapped, f"journal source types with no module in module_periods.KNOWN_JOURNAL_SOURCE_TYPES: {unmapped}"
    stale = sorted(set(mp.KNOWN_JOURNAL_SOURCE_TYPES) - literals)
    assert not stale, f"listed source types that no code posts any more: {stale}"
    for source_type, module in mp.KNOWN_JOURNAL_SOURCE_TYPES.items():
        assert module in (*mp.MODULES, mp.GL)
        prefix = next((m for p, m in mp.PREFIX_MODULES if source_type.startswith(p)), None)
        assert prefix in (None, module), f"{source_type} is listed as {module} but its prefix says {prefix}"

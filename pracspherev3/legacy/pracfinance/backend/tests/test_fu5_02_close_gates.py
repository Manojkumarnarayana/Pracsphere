"""UT-FU5-02-xx: Feature Upgrade 5, Part 02 - the pure parts of the GL close gates (no database). docs/architecture/FU5-02-GL-CLOSE-GATES.md."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.accounting import module_periods as mp
from app.core.authorization_enforcement import permission_for_request
from app.modules.bank import coverage_logic
from app.modules.close import settings as close_settings
from app.modules.close import ties
from app.modules.close.models import ChecklistStatus
from app.modules.close.schemas import ChecklistItemRead
from app.modules.close.service import _status


def req(path: str, method: str = "GET"):
    return SimpleNamespace(url=SimpleNamespace(path=path), method=method)


def test_ut_fu5_02_01_routes_map_to_their_permissions():
    assert permission_for_request(req("/api/v1/close/settings"))[1] == "close.view"
    assert permission_for_request(req("/api/v1/close/settings", "PUT"))[1] == "close.approve"
    assert permission_for_request(req("/api/v1/close/periods/p-1/pre-close-checks"))[1] == "close.view"


def test_ut_fu5_02_02_modules_gate_lists_the_open_modules_in_order():
    period = SimpleNamespace(id="p-1", start_date=date(2025, 4, 1), end_date=date(2025, 4, 30), name="Apr-2025")
    statuses = {m: "soft_locked" for m in mp.MODULES} | {"TAX": "open", "BANK": "open"}
    clear, evidence = mp.modules_gate(period, statuses)
    assert not clear and evidence["open_count"] == 2 and [m["module"] for m in evidence["open_modules"]] == ["BANK", "TAX"]
    assert (evidence["period_label"], evidence["as_of"]) == ("Apr 2025", "2025-04-30")
    assert mp.modules_gate(period, {m: "hard_closed" for m in mp.MODULES})[0] is True


def test_ut_fu5_02_03_overridable_gates_and_the_item_flag():
    assert coverage_logic.OVERRIDABLE_GATES >= {"bank_reconciliation", "bank_gl_vs_statement"}
    for key in ("modules_closed", "earlier_periods_closed", ties.GATE_INVENTORY_GL, ties.GATE_ASSETS_GL, ties.GATE_UNPOSTED):
        assert key not in coverage_logic.OVERRIDABLE_GATES
    base = {"id": "i", "label": "x", "status": "blocked", "blocking": True, "evidence_json": {}, "refreshed_at": "2026-10-22T00:00:00Z"}
    assert ChecklistItemRead(item_key="bank_gl_vs_statement", **base).overridable is True
    assert ChecklistItemRead(item_key="modules_closed", **base).overridable is False


def test_ut_fu5_02_04_a_check_may_answer_a_status_of_its_own():
    assert _status(True) == ChecklistStatus.CLEAR and _status(False) == ChecklistStatus.BLOCKED
    assert _status(ChecklistStatus.WARNING) == ChecklistStatus.WARNING


def test_ut_fu5_02_05_money_to_the_paisa_and_the_close_order_default():
    assert ties.money(Decimal("1000")) == "1000.00" and ties.money(Decimal("0.005")) == "0.01" and ties.money(None) == "0.00"
    assert close_settings.DEFAULT_MODE == "warn" and close_settings.MODES == ("block", "warn")
    assert close_settings.CloseSettings().as_dict() == {"close_order_mode": "warn"}

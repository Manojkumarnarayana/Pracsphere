"""UT-FU5-06-xx: Feature Upgrade 5, Part 06 - the pure parts of the shell's viewer read (no database). docs/architecture/FU5-06-SHELL-AND-PERIODS-MATRIX.md."""
from types import SimpleNamespace

import pytest

from app.core.authorization_enforcement import permission_for_request
from app.modules.finance_home import viewer


def req(path: str, method: str = "GET"):
    return SimpleNamespace(url=SimpleNamespace(path=path), method=method)


def test_ut_fu5_06_01_the_viewer_read_needs_accounting_view():
    assert permission_for_request(req("/api/v1/accounting/viewer"))[1] == "accounting.view"


def test_ut_fu5_06_02_permission_codes_are_parsed_trimmed_and_deduplicated():
    assert viewer.parse_permission_codes(None) == []
    assert viewer.parse_permission_codes("") == []
    assert viewer.parse_permission_codes(" period.module.close, close.view ,period.module.close,,") == ["period.module.close", "close.view"]
    assert viewer.parse_permission_codes("period.module.reopen.request") == ["period.module.reopen.request"]
    for bad in ("close", "Close.View", "close.view;drop", "a..b", "close.view,x y.z"):
        with pytest.raises(ValueError):
            viewer.parse_permission_codes(bad)
    with pytest.raises(ValueError):
        viewer.parse_permission_codes(",".join(f"a.p{i}" for i in range(viewer.MAX_PERMISSION_QUESTIONS + 1)))


def test_ut_fu5_06_03_one_view_permission_per_suite_app():
    # the shared sidebar lists the suite's 19 apps; Finance Home's summary and the viewer read use this one table
    assert len(viewer.MODULE_VIEW_PERMISSIONS) == 19
    assert viewer.MODULE_VIEW_PERMISSIONS["ledger"] == "accounting.view" and viewer.MODULE_VIEW_PERMISSIONS["close"] == "close.view"
    assert all(code.endswith(".view") for code in viewer.MODULE_VIEW_PERMISSIONS.values())

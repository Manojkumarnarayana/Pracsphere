"""UT-FU5-04-xx: Feature Upgrade 5, Part 04 - manual journals, the pure rules (no database). docs/architecture/FU5-04-JOURNALS-BACKEND.md."""
from __future__ import annotations

from datetime import date

import pytest

from app.accounting.journals import numbering


# ------------------------------------------------------------------------------------------------------------- 4.1 numbering
def test_ut_fu5_04_01_default_formats_and_numbers():
    assert numbering.DEFAULT_FORMATS == {"journal": "JV/{fy_short}/{n}", "adjustment": "ADJ/{fy_short}/{n}", "reversal": "REV/{fy_short}/{n}",
                                         "opening": "OB/{fy_short}/{n}", "system": "SYS/{fy_short}/{n}"}
    assert numbering.VOUCHER_TYPES == ("journal", "adjustment", "reversal", "opening", "system")
    assert numbering.render("journal", numbering.DEFAULT_FORMATS["journal"], 2026, 1) == "JV/2627/1"
    assert numbering.render("adjustment", "{prefix}-{fy}-{n:04d}", 2025, 12) == "ADJ-2025-26-0012"


def test_ut_fu5_04_02_the_series_follows_the_financial_year_unless_the_format_has_no_year_token():
    assert numbering.series_year("JV/{fy_short}/{n}", 2026) == "2026-27"
    assert numbering.series_year("JV-{yy}-{n}", 2025) == "2025-26"
    assert numbering.series_year("JV-{n:05d}", 2026) == numbering.RUNNING_SERIES == "*"
    # the year of the period's financial year wins; without one, April-March
    assert numbering.fy_start_year(date(2026, 1, 1), date(2026, 6, 1)) == 2026
    assert numbering.fy_start_year(None, date(2026, 3, 31)) == 2025 and numbering.fy_start_year(None, date(2026, 4, 1)) == 2026


def test_ut_fu5_04_03_formats_are_validated_with_the_billing_tokens():
    assert numbering.validate_formats({"journal": " JV/{fy}/{n:04d} "}) == {"journal": "JV/{fy}/{n:04d}"}
    for bad, words in (({"journal": "JV/{fy}"}, "exactly one {n}"), ({"journal": "JV/{month}/{n}"}, "Unknown token"),
                       ({"invoice": "{n}"}, "Unknown voucher type"), ({"journal": "JV {n}"}, "letters, digits"), ("x", "object")):
        with pytest.raises(numbering.FormatError, match=words):
            numbering.validate_formats(bad)
    # a stored format that no longer validates falls back to the default; unknown keys are ignored
    assert numbering.effective_formats({"journal": "bad", "adjustment": "A{n}", "x": "{n}"}) == {**numbering.DEFAULT_FORMATS, "adjustment": "A{n}"}
    assert numbering.effective_formats(None) == numbering.DEFAULT_FORMATS


# ------------------------------------------------------------------------------------------------------------- 4.2 approval policy
def test_ut_fu5_04_04_the_approval_policy_off_always_above_amount():
    from decimal import Decimal as D

    from app.accounting.journals import policy as pol

    assert pol.parse(None) == pol.ApprovalPolicy("off") and not pol.parse(None).requires_approval(D("1e9"))
    assert pol.parse({"mode": "always"}).requires_approval(D("0.01"))
    above = pol.parse({"mode": "above_amount", "threshold": "1000.00"})
    assert not above.requires_approval(D("999.99")) and above.requires_approval(D("1000.00")) and "at or above" in above.reason(D("1000"))
    # a hand-edited row never switches approval off silently
    assert pol.parse({"mode": "above_amount", "threshold": "x"}).mode == "always" and pol.parse({"mode": "nope"}).mode == "off"
    assert pol.validate("above_amount", "1000").as_dict() == {"mode": "above_amount", "threshold": "1000.00"}
    for mode, threshold in (("sometimes", None), ("above_amount", None), ("above_amount", "0"), ("above_amount", "1.001")):
        with pytest.raises(pol.PolicyError):
            pol.validate(mode, threshold)


def test_ut_fu5_04_05_draft_routes_map_maker_and_checker_permissions():
    from starlette.requests import Request

    from app.core.authorization_enforcement import permission_for_request

    def perm(path: str, method: str) -> str | None:
        return permission_for_request(Request({"type": "http", "method": method, "path": path, "headers": [], "query_string": b""}))[1]

    base = "/api/v1/accounting/journal-drafts"
    assert perm(base, "GET") == "accounting.view" and perm(f"{base}/x", "GET") == "accounting.view"
    for verb in ("", "/x", "/x/submit", "/x/cancel", "/x/post", "/x/attachments"):
        assert perm(base + verb, "POST" if verb != "/x" else "PATCH") == "accounting.post", verb
    assert perm(f"{base}/x/approve", "POST") == perm(f"{base}/x/reject", "POST") == "accounting.journal.approve"
    assert perm("/api/v1/accounting/journals", "POST") == "accounting.post"


def test_ut_fu5_04_06_draft_lines_are_normalised_and_must_balance():
    from app.accounting.journals.drafts import normalise_lines
    from app.modules.automate.errors import ValidationFailedError

    lines, total = normalise_lines([{"account_id": "a", "debit": "10", "credit": "0", "description": " Rent "}, {"account_id": "b", "credit": 10}])
    assert total == 10 and lines[0] == {"account_id": "a", "description": "Rent", "debit": "10.00", "credit": "0.00", "dimension_set_id": None}
    for bad in ([{"account_id": "a", "debit": "10"}], [{"account_id": "a", "debit": "10"}, {"account_id": "b", "credit": "9"}],
                [{"account_id": "a", "debit": "10", "credit": "10"}, {"account_id": "b", "credit": "0"}],
                [{"account_id": "a", "debit": "1.005"}, {"account_id": "b", "credit": "1.005"}], [{"account_id": "", "debit": "1"}, {"account_id": "b", "credit": "1"}]):
        with pytest.raises(ValidationFailedError):
            normalise_lines(bad)


# ------------------------------------------------------------------------------------------------------------- 4.4 journal list
def test_ut_fu5_04_07_the_journal_cursor_round_trips_and_filters_are_validated():
    from app.accounting.journals import listing

    token = listing.JournalCursor(date(2026, 10, 5), "abc").encode()
    assert listing.JournalCursor.decode(token) == listing.JournalCursor(date(2026, 10, 5), "abc") and "=" not in token
    for bad in ("garbage", "e30", ""):
        with pytest.raises(listing.ListError):
            listing.JournalCursor.decode(bad)
    listing.JournalFilters("e", voucher_types=("system", "journal"), statuses=("posted",), sources=("billing", "manual")).validate()
    for bad in (dict(statuses=("draft",)), dict(voucher_types=("invoice",)), dict(from_date=date(2026, 2, 1), to_date=date(2026, 1, 1)),
                dict(sources=("billing.%",))):
        with pytest.raises(listing.ListError):
            listing.JournalFilters("e", **bad).validate()

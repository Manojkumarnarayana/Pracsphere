"""Return-period helpers. Period strings are MMYYYY (e.g. 042026)."""
from __future__ import annotations

import calendar
import re
from datetime import date

from .rates import GSTR2B_GENERATION_DAY

PERIOD_RE = re.compile(r"^(0[1-9]|1[0-2])\d{4}$")


def valid_period(p: str) -> bool:
    return bool(p and PERIOD_RE.match(p))


def period_of(d: date) -> str:
    return f"{d.month:02d}{d.year}"


def parse_period(p: str) -> tuple[int, int]:
    if not valid_period(p):
        raise ValueError(f"Invalid period '{p}', expected MMYYYY")
    return int(p[:2]), int(p[2:])


def quarter_periods(period: str) -> list[str]:
    """Indian-FY quarter containing `period` -> its three MMYYYY periods (Apr-Jun, Jul-Sep, Oct-Dec, Jan-Mar)."""
    m, y = parse_period(period)
    start = ((m - 1) // 3) * 3 + 1
    return [f"{mm:02d}{y}" for mm in range(start, start + 3)]


def is_quarter_end(period: str) -> bool:
    m, _ = parse_period(period)
    return m in (3, 6, 9, 12)


def periods_covered(period: str, quarterly: bool) -> list[str]:
    return quarter_periods(period) if quarterly else [period]


def period_bounds(period: str) -> tuple[date, date]:
    m, y = parse_period(period)
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def add_months(period: str, n: int) -> str:
    m, y = parse_period(period)
    idx = y * 12 + (m - 1) + n
    return f"{idx % 12 + 1:02d}{idx // 12}"


def next_month(period: str) -> tuple[int, int]:
    p = add_months(period, 1)
    return int(p[:2]), int(p[2:])


def gstr2b_ready_on(period: str) -> date:
    """Date the portal generates GSTR-2B for `period` (MMYYYY), Rule 60(7). Before it there is nothing to download, so the
    portal fetch is refused instead of signing in for nothing."""
    m, y = next_month(period)
    return date(y, m, GSTR2B_GENERATION_DAY)


def fy_of_period(period: str) -> str:
    m, y = parse_period(period)
    start = y if m >= 4 else y - 1
    return f"{start}-{str(start + 1)[2:]}"


def fy_periods(fy: str) -> list[str]:
    start = int(fy[:4])
    return [f"{m:02d}{start}" for m in range(4, 13)] + [f"{m:02d}{start + 1}" for m in range(1, 4)]

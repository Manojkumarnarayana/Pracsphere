"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .vendor.pracauth_client import LEVELS

DESCRIPTION = "CMA data and CMA reports for bank loan proposals: operating statement, balance sheet analysis, Forms II-VI, MPBF, ratios, DSCR, loan and depreciation schedules, Excel and PDF in bank format"
ICON = "bank"
NAV: list[dict] = [{"label": "CMA reports", "path": "/", "min_level": "viewer"}]
PORTAL_FEEDS: list[str] = []


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": NAV, "portal_feeds": PORTAL_FEEDS,
        "mcp": {"url": "/api/mcp", "transport": "streamable-http"},
    }

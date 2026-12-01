"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .vendor.pracauth_client import LEVELS

DESCRIPTION = ("Monthly payroll for Indian employers, for many companies each in its own workspace: salary structures, "
               "pay runs, PF, ESI, PT, TDS, payslips, loans and Form 16")
ICON = "wallet"
# Firm-level pages; each company's screens live under /companies/<id>/ (D-15).
NAV: list[dict] = [{"label": "Companies", "path": "/", "min_level": "viewer"},
                   {"label": "Zoho Parity", "path": "/parity", "min_level": "viewer"}]
PORTAL_FEEDS: list[str] = []


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": NAV, "portal_feeds": PORTAL_FEEDS,
    }

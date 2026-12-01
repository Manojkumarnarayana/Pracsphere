"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .vendor.pracauth_client import LEVELS

DESCRIPTION = ("Labour-law compliance for client establishments and the firm's own: roster and wage imports (or the PracHRMS "
               "labour feed), EPF ECR and ESIC contribution files, minimum-wage checks, bonus and gratuity calculators, contract "
               "labour registers, statutory registers, inspections and notices, and the returns calendar. Nothing is filed on "
               "EPFO, ESIC or any state portal by the app.")
ICON = "team"
NAV: list[dict] = [
    {"label": "Overview", "path": "/", "min_level": "viewer"},
    {"label": "Establishments", "path": "/establishments", "min_level": "viewer"},
    {"label": "Wage months", "path": "/wages", "min_level": "viewer"},
    {"label": "Contractors", "path": "/contractors", "min_level": "viewer"},
    {"label": "Inspections and notices", "path": "/inspections", "min_level": "viewer"},
    {"label": "Calculators", "path": "/calculators", "min_level": "viewer"},
    {"label": "Rates", "path": "/rates", "min_level": "viewer"},
    {"label": "Work", "path": "/work", "min_level": "viewer"},
    {"label": "Deadlines", "path": "/deadlines", "min_level": "viewer"},
]
PORTAL_FEEDS: list[str] = []


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": NAV, "portal_feeds": PORTAL_FEEDS,
        "mcp": {"url": "/api/mcp", "transport": "streamable-http"},  # contract 9
    }

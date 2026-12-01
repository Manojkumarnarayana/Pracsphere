"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .vendor.pracauth_client import LEVELS

DESCRIPTION = "HR and payroll; the staff master of PracSphere"
ICON = "team"
NAV: list[dict] = [
    {"label": "Employees", "path": "/employees", "min_level": "viewer"},
    {"label": "Attendance", "path": "/attendance", "min_level": "viewer"},
    {"label": "Leave", "path": "/leave", "min_level": "viewer"},
    {"label": "Payroll", "path": "/payroll", "min_level": "admin"},
    {"label": "Claims", "path": "/claims", "min_level": "viewer"},
    {"label": "Visitors", "path": "/visitors", "min_level": "viewer"},
    {"label": "Settings", "path": "/settings", "min_level": "admin"},
]
PORTAL_FEEDS: list[str] = []


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": NAV, "portal_feeds": PORTAL_FEEDS,
        "mcp": {"url": "/api/mcp", "transport": "streamable-http"},  # contract 9: tools for PracMCP
    }

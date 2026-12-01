"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .vendor.pracauth_client import LEVELS

DESCRIPTION = ("Insolvency engagements under the IBC 2016: CIRP and liquidation timelines from the commencement date, claims by creditor "
               "class, CoC voting shares and meetings, resolution applicants and plans, liquidation estate and the s.53 distribution, "
               "IBBI and NCLT filing checklists. Nothing is filed by the app; NCLT litigation stays in praclegal.")
ICON = "bank"
NAV: list[dict] = [
    {"label": "Overview", "path": "/", "min_level": "viewer"},
    {"label": "Engagements", "path": "/engagements", "min_level": "viewer"},
    {"label": "Deadlines", "path": "/deadlines", "min_level": "viewer"},
    {"label": "Work", "path": "/work", "min_level": "viewer"},
    {"label": "Rules and sources", "path": "/rules", "min_level": "viewer"},
]
PORTAL_FEEDS: list[str] = []


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": NAV, "portal_feeds": PORTAL_FEEDS,
        "mcp": {"url": "/api/mcp", "transport": "streamable-http"},  # contract 9
        "search": {"url": "/api/search", "types": ["engagement", "claim"]},  # contract 15
    }

"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .portal_access import portal_enabled
from .vendor.pracauth_client import LEVELS

DESCRIPTION = "Business licence applications, amendments, renewals and regulatory tracking"
ICON = "award"
NAV: list[dict] = [
    {"label": "Licences", "path": "/licenses", "min_level": "viewer"},
    {"label": "Obligations", "path": "/obligations", "min_level": "viewer"},
    {"label": "Work", "path": "/work", "min_level": "viewer"},
    {"label": "Playbooks", "path": "/playbooks", "min_level": "viewer"},
    {"label": "Deadlines", "path": "/deadlines", "min_level": "viewer"},
]
EMITS = ["license.create", "license.update", "license.renewed", "license.standing", "obligation.create", "obligation.done",
         "obligation.due_level", "work.create", "work.step_done", "work.due_level"]
PORTAL_FEEDS: list[str] = ["licenses", "calendar"]  # served only when PORTAL_ENABLED (gap1 P1-03)


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": [{**n, "url": s.web_url.rstrip("/") + n["path"]} for n in NAV],
        "portal_feeds": PORTAL_FEEDS if portal_enabled() else [], "mcp": {"url": "/api/mcp", "transport": "streamable-http"}, "emits": EMITS, "category": "compliance",
        "party_view_url": s.web_url.rstrip("/") + "/parties/{party_id}",
    }

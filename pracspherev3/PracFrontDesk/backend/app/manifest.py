"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .vendor.pracauth_client import LEVELS

DESCRIPTION = ("Front desk: one queue; leads, engagements and client intake checklists; conversations; and the money "
               "counter with approve / send back")
ICON = "desktop"
NAV: list[dict] = [
    {"label": "My queue", "path": "/queue", "min_level": "viewer"},
    {"label": "Client requests", "path": "/requests", "min_level": "viewer"},
    {"label": "Chat", "path": "/chat", "min_level": "viewer"},
    {"label": "WhatsApp", "path": "/whatsapp", "min_level": "member"},
    {"label": "Leads", "path": "/leads", "min_level": "viewer"},
    {"label": "Engagements", "path": "/engagements", "min_level": "viewer"},
    {"label": "Conversations", "path": "/conversations", "min_level": "member"},
    {"label": "Counter", "path": "/money", "min_level": "member"},
    {"label": "Approvals", "path": "/approvals", "min_level": "manager"},
    {"label": "Team", "path": "/team", "min_level": "member"},
    {"label": "Team cash", "path": "/team-cash", "min_level": "manager"},
    {"label": "Reports", "path": "/reports", "min_level": "manager"},
    {"label": "Intake templates", "path": "/templates", "min_level": "viewer"},
    {"label": "Audit", "path": "/audit", "min_level": "manager"},
]
MCP = {"url": "/api/mcp", "transport": "streamable-http"}
PORTAL_FEEDS: list[str] = []


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": NAV, "portal_feeds": PORTAL_FEEDS, "mcp": MCP,
    }

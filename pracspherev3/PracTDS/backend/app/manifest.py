"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this."""
from __future__ import annotations

from .config import get_settings
from .portal_access import portal_enabled
from .vendor.pracauth_client import LEVELS

DESCRIPTION = "End-to-end deduction, challan, return filing, TRACES, notices and correction workflows"
ICON = "table"
NAV: list[dict] = [
    {"label": "Deductors", "path": "/deductors", "min_level": "viewer"},
    {"label": "Statements", "path": "/returns", "min_level": "viewer"},
    {"label": "Challans", "path": "/challans", "min_level": "viewer"},
    {"label": "Deductions", "path": "/deductions", "min_level": "viewer"},
    {"label": "Work", "path": "/work", "min_level": "viewer"},
    {"label": "Deadlines", "path": "/deadlines", "min_level": "viewer"},
]
EMITS = ["deductor.create", "challan.create", "deduction.create", "tds_return.generate", "tds_return.filed", "tds_return.due_level",
         "work.create", "work.step_done", "work.due_level"]
PORTAL_FEEDS: list[str] = ["tds-returns", "calendar"]  # served only when PORTAL_ENABLED (gap1 P1-03)


def build_manifest() -> dict:
    s = get_settings()
    return {
        "manifest_version": 1, "app_key": s.app_key, "name": s.app_name, "description": DESCRIPTION, "icon": ICON,
        "web_url": s.web_url, "api_url": s.api_url, "health_url": s.api_url.rstrip("/") + "/api/health",
        "version": s.app_version, "levels": list(LEVELS), "nav": [{**n, "url": s.web_url.rstrip("/") + n["path"]} for n in NAV],
        "portal_feeds": PORTAL_FEEDS if portal_enabled() else [], "mcp": {"url": "/api/mcp", "transport": "streamable-http"},
        "client_sync": {"url": "/api/client-sync", "kind": "deductor", "needs": "tan"},  # contract 25
        "emits": EMITS, "category": "compliance",
        "party_view_url": s.web_url.rstrip("/") + "/parties/{party_id}",
    }

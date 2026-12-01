"""App manifest (PLATFORM-CONTRACTS.md, contract 3). PracHub builds its app catalogue from this.

Sign-in is PracAuth (gap1 P0-01): the standard levels gate the app (`app:pracwebtools:<level>`). It offers no
portal feeds. Nav entries are the category dashboards from toolsFrontend/src/data/toolsRegistry.ts; `min_level`
is the Hub's default ("viewer") so the Hub launcher shows them to anyone who can see the tile.
"""
from __future__ import annotations

import app.config as config_module

NAME = "PracWebTools"
DESCRIPTION = (
    "Practice toolbox: PDF and OCR utilities, GST JSON and reconciliation helpers, bank statement extraction, "
    "income tax and TDS calculators, accounting, MCA, payroll, registration and legal drafting tools"
)
ICON = "wrench"
LEVELS: list[str] = ["admin", "manager", "member", "viewer"]  # PracAuth spec 09 standard levels
_NAV = [
    ("All tools", "/tools"),
    ("PDF Tools", "/pdf-tools"),
    ("OCR Tools", "/ocr-tools"),
    ("GST", "/gst-tools"),
    ("Income Tax", "/income-tax-tools"),
    ("TDS", "/tds-tools"),
    ("Banking", "/banking-tools"),
    ("Accounting", "/accounting-tools"),
    ("MCA & Compliance", "/compliance-tools"),
    ("Payroll", "/payroll-tools"),
    ("Registrations", "/registration-tools"),
    ("Legal", "/legal-tools"),
    ("Word Tools", "/word-tools"),
    ("Spreadsheet Tools", "/spreadsheet-tools"),
    ("Utilities", "/utility-tools"),
]
NAV = [{"label": label, "path": path, "min_level": "viewer"} for label, path in _NAV]
PORTAL_FEEDS: list[str] = []  # nothing client-visible; see docs/platform-integration.md


def build_manifest() -> dict:
    s = config_module.settings
    api_url = s.public_api_url
    return {
        "manifest_version": 1,
        "app_key": s.app_key,
        "name": NAME,
        "description": DESCRIPTION,
        "icon": ICON,
        "web_url": s.public_web_url,
        "api_url": api_url,
        "health_url": api_url + "/api/health",
        "version": s.app_version,
        "levels": list(LEVELS),
        "nav": [dict(n) for n in NAV],
        "portal_feeds": list(PORTAL_FEEDS),
    }

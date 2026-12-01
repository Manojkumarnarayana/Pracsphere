"""Enumerations served by GET /api/meta."""
from __future__ import annotations

from .models.tds import DEDUCTOR_CATEGORIES, FORMS, KINDS, NATURES, NEW_FORMS, PAN_STATUSES
from .services.tdsrules import SECTIONS


def enums() -> dict:
    return {"deductor_categories": DEDUCTOR_CATEGORIES, "forms": FORMS, "kinds": [{"value": k, "label": f"{k} / {NEW_FORMS[k]}"} for k in KINDS], "natures": NATURES, "pan_statuses": PAN_STATUSES,
            "sections": SECTIONS}

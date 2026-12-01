"""Enumerations served by GET /api/meta."""
from __future__ import annotations

from .models import sebi as M
from .services import sebirules as SR


def enums() -> dict:
    return {"entity_kinds": M.ENTITY_KINDS, "segments": M.SEGMENTS, "exchanges": M.EXCHANGES, "intermediary_categories": M.INTERMEDIARY_CATEGORIES,
            "director_categories": M.DIRECTOR_CATEGORIES, "genders": M.GENDERS, "committees": M.COMMITTEES, "committee_roles": M.COMMITTEE_ROLES,
            "insider_categories": M.INSIDER_CATEGORIES, "sdd_kinds": M.SDD_KINDS, "sdd_origins": M.SDD_ORIGINS, "disclosure_regimes": M.DISCLOSURE_REGIMES,
            "grievance_sources": M.GRIEVANCE_SOURCES, "grievance_statuses": M.GRIEVANCE_STATUSES, "grievance_categories": M.GRIEVANCE_CATEGORIES,
            "params": SR.params_out()}

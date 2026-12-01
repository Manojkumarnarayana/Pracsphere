"""Enumerations served by GET /api/meta."""
from __future__ import annotations

from .models import ibc as M
from .services import ibcrules as R
from .services.waterfall import TIERS


def enums() -> dict:
    return {"processes": M.PROCESSES, "engagement_statuses": M.ENGAGEMENT_STATUSES, "initiated_by": M.INITIATED_BY, "ip_roles": M.IP_ROLES,
            "creditor_classes": M.CREDITOR_CLASSES, "claim_statuses": M.CLAIM_STATUSES, "claim_forms": R.CLAIM_FORM,
            "security_choices": [x for x in M.SECURITY_CHOICES if x], "meeting_phases": M.MEETING_PHASES, "meeting_modes": M.MEETING_MODES,
            "meeting_statuses": M.MEETING_STATUSES, "s29a_statuses": M.S29A_STATUSES, "applicant_statuses": M.APPLICANT_STATUSES,
            "plan_statuses": M.PLAN_STATUSES, "asset_categories": M.ASSET_CATEGORIES, "asset_statuses": M.ASSET_STATUSES,
            "thresholds": [{"kind": k, **v} for k, v in R.THRESHOLDS.items()], "tiers": TIERS}

"""PracSphere user-governance contract (PracAuth spec 09).

PracAuth is the only place that decides WHO may use WHICH app at WHICH standard level. A grant is a PracAuth role:

    app:<app_key>:<level>     level = admin | manager | member | viewer   (one per app; the highest wins if several)
    platform:admin            break-glass administrator of every app (treated as app admin everywhere)

An app maps the standard level onto its own local role at every sign-in (just-in-time provisioning) and refuses a
signed-in person without a grant for it (403 ``app_access_denied``). Fine-grained permissions stay inside the app.
"""
from __future__ import annotations

from typing import Iterable

LEVELS: tuple[str, ...] = ("admin", "manager", "member", "viewer")  # most to least privileged
PLATFORM_ADMIN = "platform:admin"

# Registry of app keys (spec 09 section 3). Kept here so every app and the governance CLI agree on spelling.
APPS: dict[str, str] = {
    "pracroc": "PracROC",
    "pracfinance": "PracFinance",
    "pracworkos": "PracWorkOS",
    "pracsupport": "PracSupport",
    "pracca": "PracCA",
    "practax": "PracTax",
    "pracgst": "PracGST",
    "pracvault": "PracVault",
    "praclead": "Praclead",
    "pracsync": "PracSync",
    "praclegal": "PracLegal",
    "pracwebtools": "PracWebTools",
    "prac2fa": "Prac2FA console",
    "prachub": "PracHub",
    "pracdraftdesk": "PracDraftDesk",
    "pracclientportal": "PracClientPortal",
    "prachrms": "PracHRMS",
    "pracaudit": "PracAudit",
    "pracipr": "PracIPR",
    "practds": "PracTDS",
    "pracfema": "PracFEMA",
    "praclicenses": "PracLicenses",
    "pracsivault": "PracSIVault",
    "pracai": "PracAI",
}


def grant(app_key: str, level: str) -> str:
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}")
    return f"app:{app_key}:{level}"


def app_level(roles: Iterable[str], app_key: str) -> str | None:
    """The person's standard level for ``app_key`` (highest grant wins), or None when they have no access."""
    roles = list(roles)
    if PLATFORM_ADMIN in roles:
        return "admin"
    prefix = f"app:{app_key}:"
    found = [r[len(prefix):] for r in roles if r.startswith(prefix) and r[len(prefix):] in LEVELS]
    return min(found, key=LEVELS.index) if found else None


def at_least(level: str | None, minimum: str) -> bool:
    return level is not None and LEVELS.index(level) <= LEVELS.index(minimum)

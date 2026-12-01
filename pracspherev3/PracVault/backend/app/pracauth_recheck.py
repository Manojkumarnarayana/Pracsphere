"""Live PracAuth grant re-check for agent tokens (gap1 P0-08). Pattern copied, not imported, from PracSIVault.

An agent token (`pva_...`) is minted from a PracAuth sign-in but used later without one, by pracAuto / PracAutoDex.
In AUTH_MODE=pracauth every agent-token call asks PracAuth (`GET /v1/admin/users/{id}`, PRACAUTH_ADMIN_KEY) whether
the person is still ACTIVE and still holds `app:pracvault:<level>`. The answer is cached per person for at most
PRACAUTH_RECHECK_SECONDS (<= 60 s):

* deleted, disabled or no grant -> `PersonRevoked` (the caller revokes the person's tokens and answers 401);
* PracAuth unreachable and no answer younger than the cache window -> `RecheckUnavailable` (503, fail closed);
* no PRACAUTH_ADMIN_KEY -> `RecheckUnavailable` (the agent API is off until the key is set).

AUTH_MODE=local has no PracAuth: the local `users.is_active` check in `agent_user` is the whole check.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any

from .config import get_settings
from .vendor.pracauth_client import app_level

log = logging.getLogger("pracvault")


class PersonRevoked(Exception):
    """PracAuth says this person may no longer use PracVault (reason: deleted | disabled | no_grant)."""


class RecheckUnavailable(Exception):
    """PracAuth could not be asked (no admin key, or unreachable) and no fresh answer is cached."""


_lock = threading.Lock()
_cache: dict[str, tuple[float, str]] = {}  # pracauth_user_id -> (monotonic time of last good answer, level)
_clock = time.monotonic  # tests replace this to move time forward


def clear() -> None:
    with _lock:
        _cache.clear()


def _fetch(pracauth_user_id: str) -> dict[str, Any] | None:
    """PracAuth's view of the person ({status, roles, ...}); None when PracAuth has no such user."""
    from . import pracauth
    from .vendor.pracauth_client import PracAuthUnavailable

    client = pracauth.get_client()
    r = client._admin("GET", f"/v1/admin/users/{pracauth_user_id}")  # noqa: SLF001 - the vendored SDK has no get_user yet
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise PracAuthUnavailable(f"user lookup failed: HTTP {r.status_code}")
    body = r.json()
    return body if isinstance(body, dict) else {}


def check(pracauth_user_id: str) -> str:
    """The person's live PracVault level. Raises PersonRevoked or RecheckUnavailable."""
    s = get_settings()
    now = _clock()
    with _lock:
        hit = _cache.get(pracauth_user_id)
    if hit and now - hit[0] < s.pracauth_recheck_seconds:
        return hit[1]
    if not s.pracauth_admin_key:
        raise RecheckUnavailable("PRACAUTH_ADMIN_KEY is not set: agent tokens cannot be re-checked")
    try:
        view = _fetch(pracauth_user_id)
    except Exception as e:  # noqa: BLE001 - PracAuthUnavailable, network errors
        log.warning("PracAuth grant re-check failed (%s); refusing the agent call", type(e).__name__)
        raise RecheckUnavailable(type(e).__name__) from e
    status = str((view or {}).get("status") or "").upper()
    level = app_level(list((view or {}).get("roles") or []), s.pracauth_app_key) if view is not None else None
    if view is None or status != "ACTIVE" or level is None:
        with _lock:
            _cache.pop(pracauth_user_id, None)
        raise PersonRevoked("deleted" if view is None else ("disabled" if status != "ACTIVE" else "no_grant"))
    with _lock:
        _cache[pracauth_user_id] = (now, level)
    return level

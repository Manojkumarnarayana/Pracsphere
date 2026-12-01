"""Service-to-service keys for PracClientPortal (decision D-21), the same format as the other PracSphere v3 apps.

Callers send `X-Prac-Service-Key: <key>`. PracVault keeps only SHA-256 hashes, in SERVICE_KEYS:
    "<caller>:<sha256 hex>:<scope>|<scope>;<caller2>:<sha256 hex>:<scope>"
The portal's key needs scope `portal`. Generate a key and its entry with:
    python -m app.service_auth new pracclientportal portal
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sys
from dataclasses import dataclass

from fastapi import Header, HTTPException

from .config import get_settings


@dataclass(frozen=True)
class ServiceCaller:
    name: str
    scopes: frozenset[str]


def _parse(raw: str) -> list[tuple[str, str, frozenset[str]]]:
    out = []
    for part in filter(None, (p.strip() for p in raw.split(";"))):
        bits = part.split(":")
        if len(bits) != 3:
            continue
        name, digest, scopes = bits
        out.append((name.strip(), digest.strip().lower(), frozenset(x.strip() for x in scopes.split("|") if x.strip())))
    return out


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def caller_for_key(key: str | None) -> ServiceCaller | None:
    if not key:
        return None
    digest = hash_key(key)
    found = None
    for name, want, scopes in _parse(get_settings().service_keys):
        if hmac.compare_digest(digest, want):  # compare every entry: constant time overall
            found = ServiceCaller(name, scopes)
    return found


@dataclass(frozen=True)
class PortalCaller:
    name: str
    on_behalf_of: str  # the client's PracAuth user id (for the audit trail)


def portal_caller(x_prac_service_key: str | None = Header(default=None), x_prac_tenant: str | None = Header(default=None),
                  x_prac_on_behalf_of: str | None = Header(default=None)) -> PortalCaller:
    """The portal feed is off (404) unless PORTAL_ENABLED; then a `portal` key and this firm's tenant are required."""
    s = get_settings()
    if not s.portal_enabled:
        raise HTTPException(404, {"code": "portal_disabled", "message": "The client portal feed is not enabled"})
    caller = caller_for_key(x_prac_service_key)
    if caller is None:
        raise HTTPException(401, {"code": "invalid_service_key", "message": "Unknown or missing service key"})
    if "portal" not in caller.scopes:
        raise HTTPException(403, {"code": "scope_denied", "message": "Service key lacks scope portal"})
    if not x_prac_tenant:
        raise HTTPException(400, {"code": "tenant_required", "message": "X-Prac-Tenant is required"})
    if s.portal_tenant_id and x_prac_tenant != s.portal_tenant_id:
        raise HTTPException(403, {"code": "wrong_tenant", "message": "This PracVault serves another firm"})
    return PortalCaller(caller.name, (x_prac_on_behalf_of or "")[:64])


if __name__ == "__main__":  # pragma: no cover
    if len(sys.argv) < 4 or sys.argv[1] != "new":
        print(__doc__)
        sys.exit(1)
    k = "psk_" + secrets.token_urlsafe(32)
    print("key (give to the caller, shown once):", k)
    print("SERVICE_KEYS entry:", f"{sys.argv[2]}:{hash_key(k)}:{'|'.join(sys.argv[3:])}")

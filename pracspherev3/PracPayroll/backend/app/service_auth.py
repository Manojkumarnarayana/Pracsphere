"""Interim service-to-service authentication (until PracAuth issues client-credentials tokens).

Callers send `X-Prac-Service-Key: <key>`. This app keeps only SHA-256 hashes, in SERVICE_KEYS:
    "<caller>:<sha256 hex>:<scope>|<scope>;<caller2>:<sha256 hex>:<scope>"
Generate a key and its hash with:  python -m app.service_auth new <caller> <scope> [<scope> ...]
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
        out.append((name.strip(), digest.strip().lower(), frozenset(s.strip() for s in scopes.split("|") if s.strip())))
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


def require_service(scope: str):
    def dep(x_prac_service_key: str | None = Header(default=None)) -> ServiceCaller:
        caller = caller_for_key(x_prac_service_key)
        if caller is None:
            raise HTTPException(401, {"code": "invalid_service_key", "message": "Unknown or missing service key"})
        if scope not in caller.scopes:
            raise HTTPException(403, {"code": "scope_denied", "message": f"Service key lacks scope {scope}"})
        return caller

    return dep


if __name__ == "__main__":  # pragma: no cover
    if len(sys.argv) < 4 or sys.argv[1] != "new":
        print(__doc__)
        sys.exit(1)
    k = "psk_" + secrets.token_urlsafe(32)
    print("key (give to the caller, shown once):", k)
    print("SERVICE_KEYS entry:", f"{sys.argv[2]}:{hash_key(k)}:{'|'.join(sys.argv[3:])}")

"""Small helpers every router uses: the caller's firm (PracAuth tenant) and errors in the suite's shape."""
from __future__ import annotations

from fastapi import HTTPException

from .config import get_settings
from .models import User


def tenant_of(user: User) -> str:
    s = get_settings()
    return user.tenant_id or s.pracauth_tenant_id or s.pracauth_tenant or "default"


def fail(status: int, code: str, message: str, details: object = None) -> HTTPException:
    body: dict = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return HTTPException(status, body)

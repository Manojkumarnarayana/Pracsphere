from __future__ import annotations

from datetime import date

from typing import Optional

from fastapi import Depends, HTTPException, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import WRITE_LEVELS, Client, User
from .security import decode_claims, password_stamp

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if settings.auth_mode == "pracauth":
        return _pracauth_user(creds.credentials, db)
    claims = decode_claims(creds.credentials) or {}
    username = claims.get("sub")
    user = db.query(User).filter(User.username == username, User.active.is_(True)).first() if username else None
    if user is not None and "pv" in claims and claims["pv"] != password_stamp(user.password_hash):
        user = None  # password changed or reset since the token was issued
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    return user


def _pracauth_user(token: str, db: Session) -> User:
    """AUTH_MODE=pracauth: accept PracAuth access tokens only (EdDSA via JWKS), map sub/tid/roles to the local user."""
    from . import pracauth  # imported lazily so local mode never loads the PracAuth client
    from .vendor.pracauth_client import AuthError, PracAuthUnavailable

    bad = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    try:
        client = pracauth.get_client()
        principal = client.verify(token)
        if settings.pracauth_strict and not client.introspect(token).get("active"):
            raise bad
        return pracauth.user_for_principal(db, principal, token)
    except pracauth.AppAccessDenied:
        raise  # main.py turns it into 403 {"error": "app_access_denied"}
    except AuthError:
        raise bad
    except PracAuthUnavailable:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Authentication service unavailable")  # never fail open


# POST routes that only calculate (nothing is stored): open to view-only users too.
READ_ONLY_POSTS = frozenset({"/api/tax/compute", "/api/tax/presumptive", "/api/tds/calc", "/api/itr/suggest-form"})
READ_ONLY_DETAIL = {"error": "read_only", "detail": "Your PracTax access is view-only. Ask an administrator for member access."}


def can_write(user: User) -> bool:
    return (user.access_level or "member") in WRITE_LEVELS


def staff_user(request: Request, user: User = Depends(current_user)) -> User:
    """Router-level guard: any signed-in user may read; only admin/manager/member may change data (viewer = read-only)."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path not in READ_ONLY_POSTS and not can_write(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, READ_ONLY_DETAIL)
    return user


def require_writer(user: User = Depends(current_user)) -> User:
    if not can_write(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, READ_ONLY_DETAIL)
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if not (user.is_admin or user.access_level == "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"error": "admin_only", "detail": "Only a PracTax administrator can do this."})
    return user


class Page:
    """Optional pagination for list endpoints: ?limit=&offset=. Without `limit` the whole list is returned (as before).
    The unpaged total is always sent in the X-Total-Count header."""

    def __init__(self, limit: Optional[int] = Query(None, ge=1, le=1000), offset: int = Query(0, ge=0)) -> None:
        self.limit, self.offset = limit, offset

    def apply(self, items: list, response: Response) -> list:
        response.headers["X-Total-Count"] = str(len(items))
        return items[self.offset:self.offset + self.limit] if self.limit else items[self.offset:]


def get_client_or_404(db: Session, client_id: int) -> Client:
    c = db.get(Client, client_id)
    if c is None:
        raise HTTPException(404, f"Client {client_id} not found")
    return c


def today() -> date:
    return date.today()

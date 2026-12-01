import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import User
from .security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def _unauth() -> HTTPException:
    return HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})


# Personal endpoints a read-only (viewer) PracAuth user may still write to: their own session and MCP (the tools
# check the level themselves). Every other non-read answers 403 read_only (E2E audit 1 J10, D-J10-11).
_VIEWER_WRITABLE = ("/api/auth/", "/api/mcp")
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                     db: Session = Depends(get_db), request: Request = None) -> User:
    if not creds:
        raise _unauth()
    if get_settings().auth_mode == "pracauth":
        user = _pracauth_user(creds.credentials, db)
        if (request is not None and getattr(user, "_prac_level", None) == "viewer" and request.method not in _SAFE_METHODS
                and not request.url.path.startswith(_VIEWER_WRITABLE)):
            raise HTTPException(403, {"code": "read_only", "message": "Your PracVault access is read-only."})
        return user
    try:
        payload = decode_access_token(creds.credentials)
        user = db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _unauth()
    if not user or not user.is_active:
        raise _unauth()
    return user


def _pracauth_user(token: str, db: Session) -> User:
    """AUTH_MODE=pracauth: only PracAuth access tokens (EdDSA via JWKS) are accepted; never fails open."""
    from . import pracauth  # lazy: local mode never loads the PracAuth client
    from .vendor.pracauth_client import AuthError, PracAuthUnavailable

    try:
        client = pracauth.get_client()
        principal = client.verify(token)
        if get_settings().pracauth_strict and not client.introspect(token).get("active"):
            raise _unauth()
        user = pracauth.user_for_principal(db, principal, token)
        user._prac_level = pracauth.level_for(principal)  # not a column: the PracAuth level of this request
        return user
    except AuthError:
        raise _unauth()
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    # pracauth.AppAccessDenied propagates; main.py answers 403 {"error": "app_access_denied"}


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator role required")
    return user

"""Platform routes every app has: health, manifest, hosted sign-in session handling, audit log."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from .. import audit
from ..auth import AppAccessDenied, get_client, get_current_user, manager, user_for_principal
from ..config import get_settings
from ..database import get_db
from ..manifest import build_manifest
from ..models import AuditLog, OutboxEvent, User
from ..schemas_common import AuditOut, Page, RefreshIn, SessionOut, TicketIn, UserOut
from ..vendor.pracauth_client import AuthError, PracAuthUnavailable

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    s = get_settings()
    stuck = 0
    try:
        db.execute(text("SELECT 1"))
        db_ok = "ok"
        stuck = db.scalar(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.sent_at.is_(None),
                                                                              OutboxEvent.attempts >= 10)) or 0
    except Exception:  # noqa: BLE001  (unreachable DB or migrations not applied)
        db.rollback()
        db_ok = "error"
    return {"status": "ok" if db_ok == "ok" else "degraded", "app_key": s.app_key, "version": s.app_version,
            "db": db_ok, "auth_mode": "pracauth", "sign_in_origin": s.sign_in_origin, "outbox_stuck": stuck}


@router.get("/manifest")
def manifest():
    return build_manifest()


# ---- hosted sign-in (PracAuth spec 10): the browser comes back with #ticket=... ----
def _session(tokens: dict, db: Session, request: Request | None) -> SessionOut:
    access = tokens.get("access_token") or ""
    try:
        user = user_for_principal(db, get_client().verify(access), access)
    except AppAccessDenied:
        try:
            get_client().logout(access)  # do not leave a PracAuth session this app will never accept
        except PracAuthUnavailable:
            pass
        raise
    except AuthError:
        raise HTTPException(401, "Sign-in could not be completed")
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if request is not None:
        audit.record(db, actor=user, action="auth.login", entity_type="user", entity_id=str(user.id), label=user.email,
                     request=request, emit=False)
        db.commit()
    return SessionOut(access_token=access, refresh_token=tokens.get("refresh_token"), expires_in=tokens.get("expires_in"),
                      user=UserOut.model_validate(user))


@router.post("/auth/exchange", response_model=SessionOut)
def exchange(body: TicketIn, request: Request, db: Session = Depends(get_db)):
    try:
        out = get_client().exchange_ticket(body.ticket)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if not out.authenticated or not out.tokens:
        raise HTTPException(401, "Invalid or expired sign-in ticket")
    return _session(out.tokens, db, request)


@router.post("/auth/refresh", response_model=SessionOut)
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    try:
        code, tokens = get_client().refresh(body.refresh_token)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if code != 200:
        raise HTTPException(429 if code == 429 else 401, "Invalid or expired refresh token")
    return _session(tokens, db, None)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, user: User = Depends(get_current_user)):
    try:
        get_client().logout(request.state.access_token)
    except PracAuthUnavailable:
        pass  # the browser still discards its tokens
    return Response(status_code=204)


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


# ---- the signed-in person's own account (Account menu: My profile, Account settings). PracAuth holds it; these
# routes pass the person's own token through, so PracAuth's rules (password policy, rate limits) apply unchanged. ----
def _pracauth_error(code: int, body: dict, default: str) -> HTTPException:
    if code == 401 and body.get("error") == "invalid_credentials":
        return HTTPException(400, "The current password is not correct.")
    if code == 429:
        return HTTPException(429, "Too many attempts. Try again in a minute.")
    if code == 404:
        return HTTPException(404, "Not found")
    if code == 401:
        return HTTPException(401, "Your sign-in has expired. Sign in again.")
    return HTTPException(400, str(body.get("message") or default))


@router.get("/auth/account")
def account(request: Request, user: User = Depends(get_current_user)):
    """My profile: who PracAuth says the person is, plus this app's access level."""
    try:
        code, me = get_client().me(request.state.access_token)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if code != 200:
        raise _pracauth_error(code, me, "Could not read your account")
    return {"email": me.get("email") or user.email, "display_name": me.get("display_name") or user.display_name,
            "level": user.level, "tenant_id": user.tenant_id, "status": me.get("status"),
            "email_verified": bool(me.get("email_verified")), "mfa_enabled": bool(me.get("mfa_enabled")),
            "must_change_password": bool(me.get("must_change_password")), "last_login_at": me.get("last_login_at"),
            "created_at": me.get("created_at")}


@router.post("/auth/password", status_code=204)
def change_password(body: dict, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    current, new = str(body.get("current_password") or ""), str(body.get("new_password") or "")
    if not current or not new:
        raise HTTPException(422, "Enter the current and the new password.")
    try:
        code, out = get_client().change_password(request.state.access_token, current, new)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if code not in (200, 204):
        raise _pracauth_error(code, out, "The new password was not accepted")
    audit.record(db, actor=user, action="auth.password_changed", entity_type="user", entity_id=str(user.id), label=user.email,
                 request=request, emit=False)
    db.commit()
    return Response(status_code=204)


@router.get("/auth/sessions")
def my_sessions(request: Request, user: User = Depends(get_current_user)):
    try:
        code, out = get_client().list_sessions(request.state.access_token)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if code != 200:
        raise _pracauth_error(code, out, "Could not list your sessions")
    return {"sessions": out.get("sessions") or []}


@router.delete("/auth/sessions/{session_id}", status_code=204)
def end_session(session_id: str, request: Request, user: User = Depends(get_current_user)):
    try:
        code = get_client().revoke_session(request.state.access_token, session_id)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    if code not in (200, 204):
        raise _pracauth_error(code, {}, "Could not end that session")
    return Response(status_code=204)


@router.post("/auth/logout-all", status_code=204)
def logout_everywhere(request: Request, user: User = Depends(get_current_user)):
    """Sign out on every device, this one included."""
    try:
        get_client().logout(request.state.access_token, all_sessions=True)
    except PracAuthUnavailable:
        raise HTTPException(503, "Authentication service unavailable")
    return Response(status_code=204)


@router.get("/audit", response_model=Page[AuditOut])
def audit_log(user: User = Depends(manager), db: Session = Depends(get_db), page: int = Query(1, ge=1),
              page_size: int = Query(50, ge=1, le=200), action: str | None = None, entity_type: str | None = None,
              entity_id: str | None = None):
    s = get_settings()
    # Only the caller's firm. Rows written before audit_logs.tenant_id existed have NULL there; they are shown only when this
    # deployment is pinned to the caller's tenant (PRACAUTH_TENANT_ID), the one case where they can only belong to that firm.
    mine = AuditLog.tenant_id == user.tenant_id
    if s.pracauth_tenant_id and s.pracauth_tenant_id == user.tenant_id:
        mine = or_(mine, AuditLog.tenant_id.is_(None))
    q = select(AuditLog).where(mine)
    if action:
        q = q.where(AuditLog.action.like(action.replace("*", "%")))
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    if entity_id:
        q = q.where(AuditLog.entity_id == entity_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AuditLog.ts.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[AuditOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)

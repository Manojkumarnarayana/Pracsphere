"""On/off switches on the home tiles: start or stop an app's Docker stack through PracDevOps.

PracHub keeps no power state of its own. It forwards the signed-in person's own PracAuth token to the PracDevOps API
(`GET /api/ops/stacks`, `POST /api/ops/stacks/{name}/start|stop`), so PracDevOps decides who may act (its admin level),
runs the job, guards its own stacks and audits under the person's name. An app's key is its stack name in lower case
(PracDevOps `stacks.get_stack` is case-insensitive).

Off is a plain stop: the app stays off until someone switches it on (opening it does not start it again). An app the
idle check shut down shows as off and its switch starts it.
"""
from __future__ import annotations

from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import audit
from ..auth import get_current_user
from ..config import get_settings
from ..database import get_db
from ..models import AppRegistration, User
from ..services import net
from ..vendor.pracauth_client import at_least

router = APIRouter(prefix="/app-power", tags=["catalogue"])

ON_STATES = ("healthy", "starting", "degraded")
# Stacks a switch on the launcher must never stop: sign-in, the launcher itself and the console that starts them again.
NEVER_STOP = ("prachub", "pracauth", "pracdevops", "prac2fa")


def _devops_level(user: User) -> str | None:
    levels = getattr(user, "_app_levels", {})
    if getattr(user, "_platform_admin", False):
        return "admin"
    return levels.get("pracdevops")


def _base() -> str:
    return get_settings().pracdevops_url.rstrip("/")


def _forward(request: Request, method: str, path: str, **kw) -> httpx.Response:
    s = get_settings()
    headers = {"Authorization": request.headers.get("authorization", "")}
    try:
        with net.client(s.pracdevops_timeout_s) as c:
            return c.request(method, _base() + path, headers=headers, **kw)
    except httpx.HTTPError as e:
        raise HTTPException(502, {"code": "devops_unreachable", "message": f"PracDevOps is not reachable ({type(e).__name__})"})


def _devops_error(r: httpx.Response) -> HTTPException:
    try:
        body = r.json()
    except ValueError:
        body = {}
    d = body.get("detail") if isinstance(body, dict) else None
    if isinstance(d, dict) and d.get("message"):
        return HTTPException(r.status_code, {"code": d.get("code") or "devops_error", "message": d["message"]})
    if r.status_code == 403:
        return HTTPException(403, {"code": "insufficient_level", "message": "You need admin access in PracDevOps"})
    if r.status_code == 404:
        return HTTPException(404, {"code": "not_managed", "message": "PracDevOps does not manage this app"})
    return HTTPException(502, {"code": "devops_error", "message": f"PracDevOps answered {r.status_code}"})


@router.get("")
def power_states(request: Request, user: User = Depends(get_current_user)):
    """{enabled, items: {app_key: {state, on, can_switch, reason}}}. `enabled` is false (and no switches are shown)
    when PracDevOps is not configured or the person is not a PracDevOps admin."""
    if not _base():
        return {"enabled": False, "reason": "not_configured", "items": {}}
    if not at_least(_devops_level(user), "admin"):
        return {"enabled": False, "reason": "no_access", "items": {}}
    r = _forward(request, "GET", "/api/ops/stacks")
    if r.status_code != 200:
        raise _devops_error(r)
    items = {}
    for st in r.json().get("items", []):
        key = str(st.get("name", "")).lower()
        state = str(st.get("state", ""))
        reason = ""
        if key in NEVER_STOP:
            reason = "Always on: sign-in and the launcher depend on it"
        elif state in ("missing", "not_configured", "error"):
            reason = {"missing": "No compose file", "not_configured": "Not configured (create its env file first)"}.get(
                state, "PracDevOps cannot read its state")
        items[key] = {"state": state, "on": state in ON_STATES, "can_switch": not reason, "reason": reason}
    return {"enabled": True, "items": items}


@router.post("/{app_key}/{action}", status_code=202)
def switch(app_key: str, action: Literal["start", "stop"], request: Request, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    """Start or stop one app's stack. Returns the PracDevOps job ({id, status, ...})."""
    if not _base():
        raise HTTPException(409, {"code": "not_configured", "message": "PRACDEVOPS_URL is not set for PracHub"})
    if not at_least(_devops_level(user), "admin"):
        raise HTTPException(403, {"code": "insufficient_level", "message": "You need admin access in PracDevOps"})
    key = app_key.lower()
    app = db.get(AppRegistration, key)
    if app is None:
        raise HTTPException(404, {"code": "not_found", "message": f"No app {app_key}"})
    if key in NEVER_STOP:
        raise HTTPException(409, {"code": "always_on", "message": f"{app.name} is always on"})
    r = _forward(request, "POST", f"/api/ops/stacks/{key}/{action}", json={})
    if r.status_code not in (200, 202):
        raise _devops_error(r)
    job = r.json()
    audit.record(db, actor=user, action=f"app.power_{action}", entity_type="app", entity_id=key, label=app.name,
                 summary=f"{'Switched on' if action == 'start' else 'Switched off'} {app.name} (PracDevOps job {job.get('id', '')})",
                 metadata={"job_id": job.get("id")}, request=request, emit=False)
    db.commit()
    return job

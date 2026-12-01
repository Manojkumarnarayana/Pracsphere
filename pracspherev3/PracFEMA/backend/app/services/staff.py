"""Staff come from PracHRMS (INT-HR-01..03). PracFEMA stores `employee_id` plus a name snapshot, never a staff list.

When HRMS_URL is empty (development, or before PracHRMS is live) the picker offers PracFEMA's own signed-in users with
`employee_id = "user:<pracauth_user_id>"` (decision D-04).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..deps import err
from ..models import User

_transport: httpx.BaseTransport | None = None


def set_transport(t: httpx.BaseTransport | None) -> None:
    global _transport
    _transport = t


def _client() -> httpx.Client:
    return httpx.Client(base_url=get_settings().hrms_url.rstrip("/"), timeout=8.0, transport=_transport)


def _headers(token: str | None) -> dict[str, str]:
    key = get_settings().hrms_service_key
    if key:
        return {"X-Prac-Service-Key": key}
    return {"Authorization": f"Bearer {token}"} if token else {}


def _emp(e: dict[str, Any]) -> dict[str, Any]:
    return {"employee_id": str(e.get("id") or e.get("employee_id")),
            "name": e.get("display_name") or e.get("name") or e.get("full_name") or "",
            "designation": e.get("designation") or "", "pracauth_user_id": e.get("pracauth_user_id") or "",
            # PracHRMS sends membership_body + membership_no; only an ICAI number is an ICAI membership number
            "icai_membership_no": e.get("icai_membership_no")
            or (e.get("membership_no") if (e.get("membership_body") or "ICAI") == "ICAI" else "") or "",
            "cop_no": e.get("cop_no") or ""}


def _service() -> bool:
    """With HRMS_SERVICE_KEY PracFEMA calls PracHRMS's staff-master routes (/api/int/employees, scope `staff`); without it, it forwards
    the signed-in user's token to /api/employees, which needs that user to have a PracHRMS grant."""
    return bool(get_settings().hrms_service_key)


def search(db: Session, tenant: str, q: str, token: str | None) -> list[dict]:
    if get_settings().hrms_url:
        if _service():
            path, params = "/api/int/employees", {"tenant": tenant, "q": q, "status": "active"}
        else:
            path, params = "/api/employees", {"q": q, "status": "active", "page_size": 30}
        try:
            with _client() as c:
                r = c.get(path, params=params, headers=_headers(token))
        except httpx.HTTPError:
            raise err(503, "hrms_unavailable", "PracHRMS (staff master) is unreachable")
        if r.status_code != 200:
            raise err(503, "hrms_unavailable", f"PracHRMS answered {r.status_code}")
        data = r.json()
        return [_emp(e) for e in (data.get("items", data) if isinstance(data, dict) else data)][:30]
    like = f"%{q.strip()}%"
    rows = db.scalars(select(User).where(User.tenant_id == tenant, User.is_active.is_(True),
                                         or_(User.display_name.ilike(like), User.email.ilike(like))).limit(30)).all()
    return [{"employee_id": f"user:{u.pracauth_user_id}", "name": u.display_name or u.email, "designation": u.level,
             "pracauth_user_id": u.pracauth_user_id, "icai_membership_no": "", "cop_no": ""} for u in rows]


def lookup(db: Session, employee_id: str, token: str | None, tenant: str | None = None) -> dict | None:
    """Employee profile, or None when it cannot be read (the caller keeps the name it was given)."""
    if not employee_id:
        return None
    if employee_id.startswith("user:"):
        u = db.scalar(select(User).where(User.pracauth_user_id == employee_id[5:]))
        return {"employee_id": employee_id, "name": u.display_name or u.email, "pracauth_user_id": u.pracauth_user_id,
                "icai_membership_no": "", "cop_no": ""} if u else None
    if not get_settings().hrms_url:
        return None
    try:
        with _client() as c:
            if _service():  # tenant pins the firm: another firm's employee answers 404
                r = c.get(f"/api/int/employees/{employee_id}", params={"tenant": tenant} if tenant else None, headers=_headers(token))
            else:
                r = c.get(f"/api/employees/{employee_id}", headers=_headers(token))
    except httpx.HTTPError:
        return None
    return _emp(r.json()) if r.status_code == 200 else None


def employee_ref(db: Session, employee_id: str | None, name: str | None, token: str | None,
                 tenant: str | None = None) -> tuple[str, str, str]:
    """(employee_id, name snapshot, pracauth_user_id) for a picked person."""
    eid = (employee_id or "").strip()
    if not eid:
        return "", "", ""
    prof = lookup(db, eid, token, tenant)
    if prof is None and get_settings().hrms_url and not eid.startswith("user:"):
        if not name:
            raise err(422, "unknown_employee", "Employee not found in PracHRMS")
    return eid, (prof or {}).get("name") or (name or "")[:200], (prof or {}).get("pracauth_user_id") or ""


def employee_for_user(user: User) -> str:
    return f"user:{user.pracauth_user_id}"


def timesheet_hours(reference: str, token: str | None) -> Decimal | None:
    """INT-HR-03: hours booked to the engagement reference; None when PracHRMS is not reachable or not configured."""
    if not get_settings().hrms_url:
        return None
    try:
        with _client() as c:
            r = c.get("/api/timesheets", params={"project_ref": reference}, headers=_headers(token))
    except httpx.HTTPError:
        return None
    if r.status_code != 200:
        return None
    data = r.json()
    if isinstance(data, dict) and "total_hours" in data:
        return Decimal(str(data["total_hours"]))
    items = data.get("items", []) if isinstance(data, dict) else data
    return sum((Decimal(str(i.get("hours") or 0)) for i in items), Decimal(0))

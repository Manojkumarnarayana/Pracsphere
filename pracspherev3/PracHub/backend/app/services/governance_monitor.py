"""Cross-app contract monitor (gap1 P1-09, contract 13).

For every enabled registered app: the manifest (contract 3), health, the search URL when the manifest declares one, and
the retention endpoint (contract 13) when PracHub holds that app's governance key. Results go to `contract_checks`
(kept 7 days) and show on the Governance console. The worker runs it every 15 minutes; "Check now" runs it at once.
"""
from __future__ import annotations

import time
from datetime import timedelta

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal, utcnow
from ..models import AppRegistration, ContractCheck, GovernanceAppKey
from . import catalogue, net
from .governance import call_app

EVERY_S = 15 * 60
KEEP_DAYS = 7
_last_run = 0.0


def _get(url: str) -> tuple[str, int | None, int, str, dict]:
    t0 = time.monotonic()
    try:
        with net.client(get_settings().health_check_timeout_s) as c:
            r = c.get(url)
    except httpx.HTTPError as e:
        return "fail", None, int((time.monotonic() - t0) * 1000), f"unreachable: {type(e).__name__}", {}
    ms = int((time.monotonic() - t0) * 1000)
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code != 200:
        return "fail", r.status_code, ms, f"HTTP {r.status_code}", {}
    return "ok", 200, ms, "", data if isinstance(data, dict) else {}


def _search_url(app: AppRegistration, manifest: dict) -> str:
    s = manifest.get("search")
    url = s.get("url") if isinstance(s, dict) else (s if isinstance(s, str) else "")
    if not url:
        return ""
    return url if url.startswith(("http://", "https://")) else app.api_url.rstrip("/") + "/" + url.lstrip("/")


def check_app(db: Session, app: AppRegistration, tenant_ids: list[str]) -> list[ContractCheck]:
    out: list[ContractCheck] = []

    def add(endpoint: str, status: str, code: int | None = None, ms: int | None = None, detail: str = "",
            tenant: str = "") -> None:
        row = ContractCheck(tenant_id=tenant, app_key=app.app_key, endpoint=endpoint, status=status, http_status=code,
                            latency_ms=ms, detail=detail[:300])
        db.add(row)
        out.append(row)

    st, code, ms, detail, manifest = _get(app.manifest_url)
    if st == "ok":
        try:
            catalogue.validate_manifest(manifest)
        except catalogue.ManifestError as e:
            st, detail = "fail", f"invalid manifest: {e}"
    add("manifest", st, code, ms, detail)
    hst, hcode, hms, hdetail, health = _get(app.health_url)
    if hst == "ok" and health.get("status") not in ("ok", "degraded"):
        hst, hdetail = "fail", f"status={health.get('status')!r}"
    add("health", hst, hcode, hms, hdetail)
    surl = _search_url(app, manifest) if st == "ok" else ""
    if surl:
        sst, scode, sms, sdetail, _ = _get(surl)
        # a search endpoint that answers 401/403 without a token is up and protected
        if sst == "fail" and scode in (401, 403):
            sst, sdetail = "ok", f"protected (HTTP {scode})"
        add("search", sst, scode, sms, sdetail)
    else:
        add("search", "not_offered", detail="the manifest declares no search endpoint" if st == "ok" else "manifest unavailable")
    for t in tenant_ids:
        if db.get(GovernanceAppKey, (t, app.app_key)) is None:
            add("retention", "not_configured", detail="PracHub holds no governance key for this app", tenant=t)
            continue
        t0 = time.monotonic()
        res = call_app(db, t, app.app_key, "GET", "/api/governance/retention")
        ok = res["ok"] and isinstance(res["data"].get("classes"), list)
        add("retention", "ok" if ok else "fail", res["http_status"], int((time.monotonic() - t0) * 1000),
            "" if ok else (res["error"] or "answer has no classes"), tenant=t)
    return out


def run_checks(db: Session) -> dict[str, str]:
    """One pass over every enabled app. Returns {app_key: "ok" | "fail"} (worst status of its checks)."""
    tenants = sorted(set(db.scalars(select(GovernanceAppKey.tenant_id).distinct()).all()))
    summary: dict[str, str] = {}
    for app in db.scalars(select(AppRegistration).where(AppRegistration.enabled.is_(True))).all():
        rows = check_app(db, app, tenants)
        summary[app.app_key] = "fail" if any(r.status == "fail" for r in rows) else "ok"
    db.execute(delete(ContractCheck).where(ContractCheck.checked_at < utcnow() - timedelta(days=KEEP_DAYS)))
    db.commit()
    return summary


def latest(db: Session, tenant_id: str) -> list[dict]:
    """The newest result per app and endpoint (retention: this tenant's)."""
    sub = (select(ContractCheck.app_key, ContractCheck.endpoint, func.max(ContractCheck.checked_at).label("at"))
           .where(ContractCheck.tenant_id.in_(["", tenant_id])).group_by(ContractCheck.app_key, ContractCheck.endpoint)
           .subquery())
    rows = db.scalars(select(ContractCheck).join(sub, (ContractCheck.app_key == sub.c.app_key)
                                                 & (ContractCheck.endpoint == sub.c.endpoint)
                                                 & (ContractCheck.checked_at == sub.c.at))
                      .where(ContractCheck.tenant_id.in_(["", tenant_id]))).all()
    apps: dict[str, dict] = {}
    names = {a.app_key: a.name for a in db.scalars(select(AppRegistration)).all()}
    for r in rows:
        a = apps.setdefault(r.app_key, {"app_key": r.app_key, "name": names.get(r.app_key, r.app_key), "checks": {},
                                        "checked_at": None, "status": "ok"})
        a["checks"][r.endpoint] = {"status": r.status, "http_status": r.http_status, "latency_ms": r.latency_ms,
                                   "detail": r.detail, "checked_at": r.checked_at.isoformat()}
        if a["checked_at"] is None or r.checked_at.isoformat() > a["checked_at"]:
            a["checked_at"] = r.checked_at.isoformat()
        if r.status == "fail":
            a["status"] = "fail"
    return sorted(apps.values(), key=lambda x: x["app_key"])


def maybe_run() -> dict[str, str] | None:
    """Worker hook: run at most every 15 minutes, in its own session. Never raises."""
    global _last_run
    now = time.monotonic()
    if _last_run and now - _last_run < EVERY_S:
        return None
    _last_run = now
    try:
        with SessionLocal() as db:
            return run_checks(db)
    except Exception:  # noqa: BLE001  (the worker loop must keep going)
        return {"error": "contract monitor failed"}

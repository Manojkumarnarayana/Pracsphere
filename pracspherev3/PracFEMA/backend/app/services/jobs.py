"""Nightly jobs: run by the worker after NIGHTLY_HOUR_IST once per IST day (`job_runs` keeps one row per job and day).

Every job is idempotent and alert events go out once per level crossing (services/alerts.py), so re-running is safe.
The shared job announces work-item due levels; the app adds its own in `services/app_jobs.py`.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import utcnow
from ..models import JobRun, PartySnapshot, WorkItem
from . import alerts, dates

log = logging.getLogger("prac.jobs")


def tenants(db: Session) -> list[str]:
    from .app_jobs import TENANT_MODELS

    out: set[str] = set()
    for model in (WorkItem, PartySnapshot, *TENANT_MODELS):
        out |= {t for (t,) in db.execute(select(model.tenant_id).distinct()).all() if t}
    return sorted(out)


def work_due(db: Session, tenant: str, today: date) -> dict:
    n = 0
    for w in db.scalars(select(WorkItem).where(WorkItem.tenant_id == tenant, WorkItem.due_date.is_not(None))).all():
        level = dates.due_level(w.due_date, today, done=w.status != "open")
        n += alerts.announce(db, tenant=tenant, kind="work.due_level", entity_type="work_item", entity_id=str(w.id), level=level,
                             label=w.title, party_id=w.party_id or None, summary=f"{w.title}: due {w.due_date} ({level})")
    return {"alerts": n}


def all_jobs() -> dict:
    from .app_jobs import JOBS

    return {"work_due": work_due, **JOBS}


def nightly(db: Session, now: datetime | None = None, *, force: bool = False) -> dict:
    """Run each job at most once per IST day (all of them again when `force`)."""
    now = now or utcnow()
    today = dates.today_ist(now)
    if not force and now.astimezone(dates.IST).hour < get_settings().nightly_hour_ist:
        return {}
    out: dict = {}
    jobs = all_jobs()
    for name, fn in jobs.items():
        if not force:
            try:
                db.add(JobRun(job=name, run_date=today))
                db.commit()
            except IntegrityError:
                db.rollback()
                continue  # already ran today
        res = {}
        for t in tenants(db):
            res[t] = fn(db, t, today)
            db.commit()
        row = db.scalar(select(JobRun).where(JobRun.job == name, JobRun.run_date == today))
        if row is not None:
            row.finished_at, row.result = utcnow(), res
            db.commit()
        out[name] = res
    return out

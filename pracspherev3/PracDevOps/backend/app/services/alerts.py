"""Alerts: what the person running the server should hear about without opening the console.

Raised by:
- a job that fails (`on_job_finished`, called by jobs.submit). Automatic jobs (schedule, idle check, wake, visit) are
  emailed; a failure of a job someone started by hand is shown on the Alerts page and emailed only when the setting
  `email_manual_failures` is on (the person saw it fail);
- a scheduled refresh that could not start (`schedule_skipped`, called by scheduler.tick);
- the checks every 5 minutes (`run_checks`): a stack degraded or erroring for `stack_down_checks` checks in a row (not
  while a job runs on it, not when stopped by hand or by the idle check), an always-on stack that is not running, and
  less than `disk_min_gb` free on the backup or repository drive.

Stack and disk alerts resolve by themselves; job and schedule alerts close when acknowledged. New alerts wait a minute
so a burst goes out as one email; recoveries are emailed when `email_resolved` is on. Email goes through the Gmail API
(services/mailer.py). A failed send is kept on the settings row and retried after 10 minutes. Nothing here ever lets an
alert problem break a job or the scheduler.
"""
from __future__ import annotations

import html as _html
import logging
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from ..config import get_settings
from ..database import SessionLocal, utcnow
from ..models import Alert, AlertSetting, Job
from ..stacks import CATALOG, Stack, get_stack
from . import mailer

log = logging.getLogger("prac.devops.alerts")
CHECK_EVERY = timedelta(minutes=5)
BATCH_WAIT = timedelta(seconds=60)
RETRY_AFTER = timedelta(minutes=10)
AUTOMATIC_TRIGGERS = ("schedule", "request", "assistant", "check")
JOB_TITLE = {"refresh_all": "Weekly refresh", "redeploy": "Redeploy", "deploy": "Deploy", "backup": "Backup",
             "restore": "Restore", "verify": "Backup check", "idle_check": "Idle check", "idle_stop": "Idle shutdown",
             "wake": "Starting a shut-down app"}

_down_streak: dict[str, int] = {}  # stack -> consecutive checks seen degraded


def get_settings_row(db) -> AlertSetting:
    row = db.get(AlertSetting, 1)
    if row is None:
        row = AlertSetting(id=1, recipients=[])
        db.add(row)
        db.flush()
    return row


# ---------------------------------------------------------------- raise and resolve
def raise_alert(db, *, key: str, kind: str, title: str, detail: str = "", severity: str = "warning", stack: str = "",
                job_id=None, email: bool = True) -> Alert:
    """Open an alert, or bump the open one with the same key."""
    now = utcnow()
    a = db.scalars(select(Alert).where(Alert.key == key, Alert.resolved_at.is_(None))).first()
    if a is not None:
        a.count += 1
        a.last_seen_at = now
        a.title, a.detail = title[:200], detail[:4000]
        if severity == "critical":
            a.severity = "critical"
        return a
    a = Alert(key=key[:120], kind=kind, severity=severity, stack=stack, title=title[:200], detail=detail[:4000],
              job_id=job_id, opened_at=now, last_seen_at=now, email=email)
    db.add(a)
    db.flush()
    return a


def resolve(db, key: str) -> Alert | None:
    a = db.scalars(select(Alert).where(Alert.key == key, Alert.resolved_at.is_(None))).first()
    if a is not None:
        a.resolved_at = utcnow()
    return a


def acknowledge(db, alert: Alert, who: str) -> None:
    """Seen by a person. Job and schedule alerts close; stack and disk alerts stay open until the problem is gone,
    but are not emailed again."""
    now = utcnow()
    alert.acked_at, alert.acked_by = now, who
    if alert.kind in ("job_failed", "schedule_skipped") and alert.resolved_at is None:
        alert.resolved_at = now
        alert.resolved_emailed_at = now  # closed by hand: no "resolved" email


# ---------------------------------------------------------------- sources
def on_job_finished(job_id) -> None:
    """Called by jobs.submit after a job ends. Never raises."""
    try:
        with SessionLocal() as db:
            j = db.get(Job, job_id)
            if j is None or j.status != "failed":
                return
            automatic = j.trigger in AUTOMATIC_TRIGGERS or j.requested_by in ("schedule", "idle check")
            s = get_settings_row(db)
            what = JOB_TITLE.get(j.kind, j.kind.replace("git_", "git ").replace("_", " ").capitalize())
            on = f" of {j.stack}" if j.stack and not j.stack.startswith("__") else ""
            failed = (j.result or {}).get("stacks") or {}
            lines = [f"{k}: {v}" for k, v in failed.items() if str(v).startswith("FAILED")]
            tail = "\n".join((j.log or "").strip().splitlines()[-15:])
            detail = ("\n".join(lines) + "\n\n" if lines else "") + tail
            raise_alert(db, key=f"job:{j.id}", kind="job_failed", severity="critical" if automatic else "warning",
                        stack=j.stack if not j.stack.startswith("__") else "", job_id=j.id,
                        title=f"{what}{on} failed" + ("" if automatic else f" (started by {j.requested_by})"),
                        detail=detail, email=automatic or s.email_manual_failures)
            db.commit()
    except Exception:  # noqa: BLE001
        log.exception("could not record an alert for job %s", job_id)


def schedule_skipped(reason: str) -> None:
    try:
        with SessionLocal() as db:
            today = utcnow().date().isoformat()
            raise_alert(db, key=f"schedule:{today}", kind="schedule_skipped", severity="warning",
                        title="The weekly refresh did not run", detail=f"It was due but could not start: {reason}.")
            db.commit()
    except Exception:  # noqa: BLE001
        log.exception("could not record a skipped-schedule alert")


def _busy(db, name: str) -> bool:
    from .jobs import busy_reason
    return busy_reason(db, name) is not None


def _check_stack(db, s: Stack, st: dict, needed: int) -> None:
    from . import power
    key = f"stack:{s.name}"
    state = st.get("state", "missing")
    from ..models import StackPower
    always_on = power.effective(s, db.get(StackPower, s.name))[0] == "always_on"
    if state in ("missing", "not_configured") or _busy(db, s.name):
        _down_streak.pop(s.name, None)
        return
    if state in ("degraded", "error"):
        _down_streak[s.name] = _down_streak.get(s.name, 0) + 1
        if _down_streak[s.name] >= needed:
            bad = [c for c in st.get("containers", []) if c.get("state") != "running" or c.get("health") == "unhealthy"]
            what = ", ".join(f"{c.get('service')} {c.get('state')}" + (f" (exit {c.get('exit_code')})" if c.get("state") == "exited" else "")
                             + (f" {c.get('health')}" if c.get("health") == "unhealthy" else "") for c in bad[:8])
            raise_alert(db, key=key, kind="stack_down", severity="critical" if always_on else "warning", stack=s.name,
                        title=f"{s.name} is {state}", detail=(what or st.get("error", "")) + "\nCheck its logs on the Stacks page.")
        return
    _down_streak.pop(s.name, None)
    if state == "stopped" and always_on and not s.optional and not power.is_shut_down(s.name):
        raise_alert(db, key=key, kind="always_on_stopped", severity="critical", stack=s.name,
                    title=f"{s.name} is stopped but is set to always on",
                    detail="Other apps depend on it. Start it on the Stacks page, or set it to shut down when idle.")
        return
    resolve(db, key)


def _check_disks(db, min_gb: int) -> None:
    s = get_settings()
    drives: dict[str, Path] = {}
    from .ops import repo_root
    for p in (Path(s.backup_root), repo_root()):
        try:
            anchor = p.anchor or str(p)
            drives.setdefault(anchor, p if p.exists() else Path(anchor))
        except OSError:
            continue
    for anchor, p in drives.items():
        try:
            free = shutil.disk_usage(p).free
        except OSError:
            continue
        key = f"disk:{anchor}"
        gb = free / 1024 ** 3
        if gb < min_gb:
            raise_alert(db, key=key, kind="disk_low", severity="critical" if gb < min_gb / 2 else "warning",
                        title=f"Low disk space on {anchor} ({gb:.1f} GB free)",
                        detail=f"Less than {min_gb} GB free. Backups, Docker images and builds need room; old dumps are in {s.backup_root}.")
        elif gb >= min_gb + 1:  # a little margin so it does not flap at the line
            resolve(db, key)


def run_checks(state_of=None) -> None:
    """Stack states and disk space. `state_of(stack)` defaults to the Stacks page's cached status."""
    if state_of is None:
        from ..routers import ops as ops_routes
        state_of = ops_routes._status  # noqa: SLF001  (shares the status cache)
    with SessionLocal() as db:
        row = get_settings_row(db)
        for s in CATALOG:
            try:
                _check_stack(db, s, state_of(s), max(1, row.stack_down_checks))
            except Exception:  # noqa: BLE001
                log.exception("alert check failed for %s", s.name)
        _check_disks(db, max(1, row.disk_min_gb))
        row.last_check_at = utcnow()
        db.commit()


# ---------------------------------------------------------------- email
def _link(path: str = "/alerts") -> str:
    base = (get_settings().web_url or "").rstrip("/")
    return f"{base}{path}" if base else path


def _compose(new: list[Alert], resolved: list[Alert]) -> tuple[str, str, str]:
    if new:
        names = ", ".join(a.title for a in new[:3]) + (f" and {len(new) - 3} more" if len(new) > 3 else "")
        subject = f"[PracDevOps] {len(new)} alert{'s' if len(new) > 1 else ''}: {names}"
    else:
        subject = f"[PracDevOps] Resolved: " + ", ".join(a.title for a in resolved[:3]) + (f" and {len(resolved) - 3} more" if len(resolved) > 3 else "")
    text, rows = [], []
    for a in new:
        text.append(f"[{a.severity.upper()}] {a.title}\n{a.detail.strip()}\n")
        job = f'<br><a href="{_html.escape(_link(f"/jobs/{a.job_id}"))}">Open the job</a>' if a.job_id else ""
        rows.append(f'<tr><td style="padding:8px 12px;border-bottom:1px solid #ddd;vertical-align:top">'
                    f'<b>{_html.escape(a.severity.upper())}</b></td><td style="padding:8px 12px;border-bottom:1px solid #ddd">'
                    f'<b>{_html.escape(a.title)}</b><pre style="white-space:pre-wrap;font-size:12px;margin:6px 0 0">'
                    f'{_html.escape(a.detail.strip()[:1500])}</pre>{job}</td></tr>')
    for a in resolved:
        text.append(f"[RESOLVED] {a.title}\n")
        rows.append(f'<tr><td style="padding:8px 12px;border-bottom:1px solid #ddd">RESOLVED</td>'
                    f'<td style="padding:8px 12px;border-bottom:1px solid #ddd">{_html.escape(a.title)}</td></tr>')
    text.append(f"\nAll alerts: {_link()}")
    html = (f'<div style="font-family:Arial,sans-serif;font-size:14px"><table style="border-collapse:collapse">{"".join(rows)}</table>'
            f'<p><a href="{_html.escape(_link())}">Open the Alerts page</a></p></div>')
    return subject, "\n".join(text), html


def send_pending(force: bool = False) -> dict:
    """Email new alerts (after the batch wait) and recoveries. Returns what happened."""
    now = utcnow()
    with SessionLocal() as db:
        row = get_settings_row(db)
        if not row.email_enabled or not mailer.configured() or not row.recipients:
            db.commit()
            return {"sent": 0, "reason": "email off or not set up"}
        if not force and row.last_send_error_at and now - _aware(row.last_send_error_at) < RETRY_AFTER:
            return {"sent": 0, "reason": "waiting to retry"}
        new = [a for a in db.scalars(select(Alert).where(Alert.emailed_at.is_(None), Alert.resolved_at.is_(None),
                                                         Alert.email.is_(True), Alert.acked_at.is_(None))).all()
               if force or now - _aware(a.opened_at) >= BATCH_WAIT]
        resolved = []
        if row.email_resolved:
            resolved = db.scalars(select(Alert).where(Alert.resolved_at.is_not(None), Alert.resolved_emailed_at.is_(None),
                                                      Alert.emailed_at.is_not(None))).all()
        # Alerts that resolved before anyone was told: nothing to say.
        for a in db.scalars(select(Alert).where(Alert.resolved_at.is_not(None), Alert.emailed_at.is_(None),
                                                Alert.resolved_emailed_at.is_(None))).all():
            a.resolved_emailed_at = now
        if not new and not resolved:
            db.commit()
            return {"sent": 0}
        subject, text, html = _compose(new, resolved)
        try:
            mailer.send(list(row.recipients), subject, text, html)
        except mailer.MailError as exc:
            row.last_send_error, row.last_send_error_at = str(exc)[:500], now
            db.commit()
            log.warning("alert email failed: %s", exc)
            return {"sent": 0, "error": str(exc)}
        for a in new:
            a.emailed_at = now
        for a in resolved:
            a.resolved_emailed_at = now
        row.last_sent_at, row.last_send_error, row.last_send_error_at = now, "", None
        db.commit()
        return {"sent": len(new) + len(resolved)}


def send_test(to: list[str]) -> str:
    subject = "[PracDevOps] Test alert email"
    text = f"This is a test from PracDevOps. Alert emails will look like this.\n\nAlerts page: {_link()}"
    return mailer.send(to, subject, text, f'<p>This is a test from PracDevOps.</p><p><a href="{_html.escape(_link())}">Open the Alerts page</a></p>')


def _aware(d: datetime) -> datetime:
    from datetime import timezone
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- the scheduler's minute
def tick() -> None:
    """Called by the scheduler loop (every 30 s): the checks every 5 minutes, then pending email."""
    if not get_settings().alerts_enabled:
        return
    try:
        with SessionLocal() as db:
            last = get_settings_row(db).last_check_at
            db.commit()
        if last is None or utcnow() - _aware(last) >= CHECK_EVERY:
            run_checks()
        send_pending()
    except Exception:  # noqa: BLE001
        log.exception("alerts tick failed")


def summary(db) -> dict:
    open_ = db.scalars(select(Alert).where(Alert.resolved_at.is_(None))).all()
    return {"open": len(open_), "critical": sum(1 for a in open_ if a.severity == "critical"),
            "unacked": sum(1 for a in open_ if a.acked_at is None)}

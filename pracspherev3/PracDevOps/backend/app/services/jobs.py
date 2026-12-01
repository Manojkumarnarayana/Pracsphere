"""Job execution: every action is a Job row, run on a worker thread, with its log saved as it grows."""
from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import get_settings
from ..database import SessionLocal, utcnow
from ..models import Job
from .runner import CommandResult, get_runner

log = logging.getLogger("prac.devops.jobs")
MAX_LOG = 400_000

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="devops-job")
_stack_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()
_inline = False  # tests run jobs on the calling thread


def set_inline(value: bool) -> None:
    global _inline
    _inline = value


def stack_lock(name: str) -> threading.Lock:
    with _guard:
        return _stack_locks.setdefault(name.lower(), threading.Lock())


class JobContext:
    """What an action sees: log lines, command running with live output, and a result dictionary."""

    def __init__(self, job_id: uuid.UUID) -> None:
        self.job_id = job_id
        self._buf: list[str] = []
        self._last_flush = time.monotonic()
        self.result: dict = {}
        self._size = 0

    def log(self, line: str) -> None:
        self._buf.append(line)
        if len(self._buf) >= 25 or time.monotonic() - self._last_flush > 1.0:
            self.flush()

    def flush(self) -> None:
        if not self._buf:
            return
        text, self._buf, self._last_flush = "\n".join(self._buf) + "\n", [], time.monotonic()
        with SessionLocal() as db:
            job = db.get(Job, self.job_id)
            if job is not None and len(job.log) < MAX_LOG:
                job.log = (job.log + text)[:MAX_LOG]
                db.commit()

    def run(self, args: list[str], cwd: Path | None = None, timeout: int | None = None, quiet: bool = False) -> CommandResult:
        s = get_settings()
        if not quiet:
            self.log("$ " + " ".join(args))
        return get_runner()(args, cwd, timeout or s.command_timeout_s, None if quiet else self.log)


Action = Callable[[JobContext], None]


def create_job(db, *, kind: str, stack: str = "", params: dict | None = None, requested_by: str = "", trigger: str = "manual") -> Job:
    job = Job(kind=kind, stack=stack, params=params or {}, requested_by=requested_by, trigger=trigger, status="queued")
    db.add(job)
    db.flush()
    return job


def busy_reason(db, stack: str) -> str | None:
    """A stack takes one action at a time; a full refresh blocks everything."""
    from sqlalchemy import select
    rows = db.scalars(select(Job).where(Job.status.in_(("queued", "running")))).all()
    for j in rows:
        if j.kind == "refresh_all":
            return "A full refresh is running"
        if stack and j.stack.lower() == stack.lower():
            return f"{j.kind} is already running on {stack}"
        if stack and j.kind == "redeploy" and stack.lower() in {x.lower() for x in (j.params or {}).get("stacks", [])}:
            return f"A redeploy that includes {stack} is running"
    return None


def submit(job_id: uuid.UUID, action: Action, lock_names: list[str] | None = None) -> None:
    def work() -> None:
        ctx = JobContext(job_id)
        locks = [stack_lock(n) for n in (lock_names or [])]
        for lk in locks:
            lk.acquire()
        try:
            with SessionLocal() as db:
                job = db.get(Job, job_id)
                job.status, job.started_at = "running", utcnow()
                db.commit()
            ok = True
            try:
                action(ctx)
            except Exception as exc:  # noqa: BLE001
                log.exception("job %s failed", job_id)
                ctx.log(f"ERROR: {exc}")
                ok = False
            ctx.flush()
            with SessionLocal() as db:
                job = db.get(Job, job_id)
                failed = (not ok) or bool(ctx.result.get("failed"))
                job.status, job.finished_at, job.result = ("failed" if failed else "ok"), utcnow(), ctx.result
                db.commit()
            if failed:
                from . import alerts  # a failed job becomes an alert (never raises)
                alerts.on_job_finished(job_id)
        finally:
            for lk in locks:
                lk.release()

    if _inline:
        work()
    else:
        _pool.submit(work)


def fail_orphans() -> int:
    """Jobs left 'running' by a stopped API can never finish; mark them so nothing looks stuck."""
    from sqlalchemy import select
    with SessionLocal() as db:
        rows = db.scalars(select(Job).where(Job.status.in_(("queued", "running")))).all()
        for j in rows:
            j.status, j.finished_at = "failed", utcnow()
            j.log = (j.log or "") + "\nInterrupted: the PracDevOps API restarted while this job was running.\n"
        db.commit()
        return len(rows)

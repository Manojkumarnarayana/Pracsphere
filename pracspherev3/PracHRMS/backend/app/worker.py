"""PracHRMS worker: activity events to PracHub, postings to PracFinance, auto-closing forgotten check-outs (ATT-05),
training due reminders (gap1 P2-06).
Run it as the compose `worker` service or in a terminal; never an OS scheduled task.

    python -m app.worker          # loop
    python -m app.worker --once   # one pass
"""
from __future__ import annotations

import logging
import sys
import threading
import time

from sqlalchemy import select

from .config import get_settings
from .database import SessionLocal
from .events import send_pending
from .models import Employee
from .services import attendance, payroll, training

log = logging.getLogger("prac.worker")


def run_once() -> dict:
    with SessionLocal() as db:
        out = {"events": send_pending(db), "finance": payroll.send_postings(db)}
        closed = 0
        for tenant in db.scalars(select(Employee.tenant_id).distinct()).all():
            closed += attendance.auto_close(db, tenant, buffer_minutes=get_settings().auto_close_buffer_minutes)
        db.commit()
        out["auto_closed"] = closed
        out["training_reminders"] = training.remind(db)
        db.commit()
        return out


def loop(stop: threading.Event | None = None, every: float = 15.0) -> None:
    while not (stop and stop.is_set()):
        try:
            res = run_once()
            if res["events"]["sent"] or res["events"]["failed"] or res["finance"]["sent"] or res["finance"]["failed"] or res["auto_closed"] or res["training_reminders"]:
                log.info("%s", res)
        except Exception:  # noqa: BLE001  (keep the loop alive)
            log.exception("worker pass failed")
        if stop:
            stop.wait(every)
        else:
            time.sleep(every)


if __name__ == "__main__":  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if "--once" in sys.argv:
        print(run_once())
    else:
        loop()

"""PracLicenses worker: delivers outbox events to PracHub and runs the nightly jobs after 02:00 IST (NFR-03).

    python -m app.worker            # loop (docker-compose `worker` service, or a terminal)
    python -m app.worker --once     # one pass
    python -m app.worker --nightly  # run every nightly job now (e.g. after a restore)

With WORKER_IN_API=true (development) the API runs the same loop in a background thread. Never an OS scheduled task.
"""
from __future__ import annotations

import logging
import sys
import threading
import time

from .database import SessionLocal
from .events import send_pending
from .services import jobs

log = logging.getLogger("prac.worker")


def run_once() -> dict:
    with SessionLocal() as db:
        out = {"outbox": send_pending(db)}
        out["nightly"] = jobs.nightly(db)
        return out


def loop(stop: threading.Event | None = None, every: float = 15.0) -> None:
    while not (stop and stop.is_set()):
        try:
            res = run_once()
            if res["outbox"]["sent"] or res["outbox"]["failed"] or res["nightly"]:
                log.info("%s", res)
        except Exception:  # noqa: BLE001  (keep the loop alive)
            log.exception("worker pass failed")
        if stop:
            stop.wait(every)
        else:
            time.sleep(every)


if __name__ == "__main__":  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if "--nightly" in sys.argv:
        with SessionLocal() as db:
            print(jobs.nightly(db, force=True))
    elif "--once" in sys.argv:
        print(run_once())
    else:
        loop()

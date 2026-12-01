"""PracTrade worker: delivers outbox events to PracHub (contract 2).

    python -m app.worker            # loop (docker-compose `worker` service, or a terminal)
    python -m app.worker --once     # one pass

With WORKER_IN_API=true (development) the API runs the same loop in a background thread. Never an OS scheduled task.
Due-date alerts are not sent by PracTrade yet (spec 09 Q-06); deadlines are shown on the Overview and Deadlines lists.
"""
from __future__ import annotations

import logging
import sys
import threading
import time

from .database import SessionLocal
from .events import send_pending

log = logging.getLogger("prac.worker")


def run_once() -> dict:
    with SessionLocal() as db:
        return {"outbox": send_pending(db)}


def loop(stop: threading.Event | None = None, every: float = 15.0) -> None:
    while not (stop and stop.is_set()):
        try:
            res = run_once()
            if res["outbox"].get("sent") or res["outbox"].get("failed"):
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

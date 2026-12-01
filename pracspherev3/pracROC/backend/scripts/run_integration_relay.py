"""Publish PracROC integration events from the outbox to the Redis stream.

Usage (from backend/):

    python scripts/run_integration_relay.py            # loop every 5 seconds
    python scripts/run_integration_relay.py --once     # relay what is due, then exit
    python scripts/run_integration_relay.py --interval 2 --batch 200

Reads DATABASE_URL, REDIS_URL / INTEGRATION_EVENTS_REDIS_URL, INTEGRATION_EVENTS_STREAM
and INTEGRATION_EVENTS_STREAM_MAXLEN from the environment or ../.env.
See docs/integration/README.md.
"""

import argparse
import signal
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.services.integration_events.relay import make_redis_client  # noqa: E402
from app.workers.integration_relay import run_forever, run_once  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--once", action="store_true", help="relay due events once and exit")
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between cycles (default 5)")
    parser.add_argument("--batch", type=int, default=100, help="rows per batch (default 100)")
    parser.add_argument("--redis-url", default=None, help="override the stream Redis URL")
    args = parser.parse_args(argv)

    configure_logging(settings.log_level, settings.log_format)

    if args.once:
        processed = run_once(make_redis_client(args.redis_url), args.batch)
        print(f"processed {processed} outbox row(s) to stream {settings.integration_events_stream}")
        return 0

    stop = threading.Event()
    for name in ("SIGINT", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: stop.set())

    run_forever(args.interval, args.batch, args.redis_url, stop=stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

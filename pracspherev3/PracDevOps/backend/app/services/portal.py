"""While the idle check has an app shut down, PracDevOps answers on that app's web port (127.0.0.1:<web>, the port
Cloudflare points at). A request starts the app (services/power.py) and gets 503 with Retry-After:

- a page navigation gets a small "Starting <app> ..." page that checks every 3 seconds and opens the app once it answers;
- anything else (the SPA's /api/ calls, uploads) gets JSON `{"detail": {"code": "app_starting", ...}}`.

Machine checks never start an app (`PASSIVE`): PracHub's worker calls every app's public `/api/health` each minute,
and `sync_apps.py` reads `/api/manifest`. They get 503 `{"status": "shut_down"}`. The idle check ignores the same paths
when it counts use.

The listener is a plain ThreadingHTTPServer per port on a daemon thread. It holds no data and runs no app logic: the
only thing a request can do is start that one app, which is what opening it is meant to do.
"""
from __future__ import annotations

import html
import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Health checks, manifests and crawler files: never a person using the app.
PASSIVE = re.compile(r"^/(?:healthz|livez|readyz|health|api/health|api/v\d+/health(?:/[\w-]+)?|api/manifest|robots\.txt|"
                     r"favicon\.ico)/?(?:\?.*)?$")

log = logging.getLogger("prac.devops.portal")
_servers: dict[str, ThreadingHTTPServer] = {}
_lock = threading.Lock()
_last_wake: dict[str, float] = {}
_on_request: Callable[[str], None] | None = None
WAKE_DEBOUNCE_S = 5.0


def set_on_request(fn: Callable[[str], None] | None) -> None:
    global _on_request
    _on_request = fn


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows SO_REUSEADDR lets a second program bind a port that is already in use; never share the app's port.
    allow_reuse_address = os.name != "nt"


def starting_page(label: str) -> str:
    name = html.escape(label)
    # System colours only (Canvas / CanvasText / GrayText): no app stylesheet is available while the app is down.
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<noscript><meta http-equiv="refresh" content="10"></noscript><title>Starting {name}</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; background: Canvas; color: CanvasText;
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
main {{ max-width: 28rem; padding: 2rem 1.5rem; text-align: center; }}
.spin {{ width: 2.25rem; height: 2.25rem; margin: 0 auto 1.25rem; border-radius: 50%;
  border: 3px solid GrayText; border-top-color: CanvasText; animation: s 0.9s linear infinite; }}
@keyframes s {{ to {{ transform: rotate(360deg); }} }}
@media (prefers-reduced-motion: reduce) {{ .spin {{ animation: none; }} }}
h1 {{ font-size: 1.25rem; margin: 0 0 0.5rem; }}
p {{ margin: 0; color: GrayText; }}
</style></head>
<body><main><div class="spin" aria-hidden="true"></div>
<h1>Starting {name}</h1>
<p id="msg">{name} was shut down because nobody had used it for a while. It is starting now and this page opens it by
itself, usually within a minute.</p>
</main>
<script>
// Reload only once the app itself answers. While it starts, this listener answers 503, and for a second or two while
// the port passes back to Docker the tunnel answers 502/504/52x: keep waiting through all of those.
(function () {{
  var started = Date.now(), waiting = {{502: 1, 503: 1, 504: 1, 520: 1, 521: 1, 522: 1, 523: 1, 524: 1, 525: 1, 526: 1, 530: 1}};
  function check() {{
    fetch(location.href, {{ cache: "no-store", headers: {{ Accept: "text/html" }} }})
      .then(function (r) {{ if (waiting[r.status]) later(); else location.reload(); }}, later);
  }}
  function later() {{
    if (Date.now() - started > 300000) {{
      document.getElementById("msg").textContent = "{name} is taking longer than usual to start. Try again in a few minutes; " +
        "if it still does not open, check the latest job in PracDevOps.";
      return;
    }}
    setTimeout(check, 3000);
  }}
  later();
}})();
</script>
</body></html>
"""


def _wake(name: str) -> None:
    now = time.monotonic()
    if now - _last_wake.get(name, 0.0) < WAKE_DEBOUNCE_S:
        return
    _last_wake[name] = now
    if _on_request is not None:
        try:
            _on_request(name)
        except Exception:  # noqa: BLE001 - the visitor still gets the page; the next request tries again
            log.exception("could not start %s", name)
            _last_wake.pop(name, None)


def _handler_for(name: str, label: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "PracDevOps"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def _serve(self) -> None:
            passive = bool(PASSIVE.match(self.path))
            if not passive:
                _wake(name)
            accept = self.headers.get("Accept", "")
            page = self.command == "GET" and "text/html" in accept and not self.path.startswith("/api/") and not passive
            if passive:
                body = json.dumps({"status": "shut_down", "app": label,
                                   "detail": "shut down while idle; opening the app starts it"}).encode()
                ctype = "application/json"
            elif page:
                body, ctype = starting_page(label).encode("utf-8"), "text/html; charset=utf-8"
            else:
                body = json.dumps({"detail": {"code": "app_starting",
                                              "message": f"{label} is starting after being idle. Try again in a few seconds."}}).encode()
                ctype = "application/json"
            self.close_connection = True
            self.send_response(503)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Retry-After", "10")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _serve

        def log_message(self, fmt: str, *args) -> None:  # noqa: ANN002
            log.debug("%s :%s %s", name, self.server.server_address[1], fmt % args)

    return Handler


def listen(name: str, port: int, label: str, host: str = "127.0.0.1") -> bool:
    """Answer on host:port for a shut-down stack. False when the port is taken (Docker still holds it, or the app runs)."""
    with _lock:
        if name in _servers:
            return True
        try:
            srv = _Server((host, port), _handler_for(name, label))
        except OSError as exc:
            log.warning("cannot listen on %s:%s for %s: %s", host, port, name, exc)
            return False
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, name=f"portal-{name}", daemon=True).start()
        _servers[name] = srv
        log.info("answering on %s:%s for %s", host, port, name)
        return True


def release(name: str) -> None:
    """Close the listener so Docker can publish the port again. No-op when there is none."""
    with _lock:
        srv = _servers.pop(name, None)
    if srv is not None:
        srv.shutdown()
        srv.server_close()
        log.info("released the port of %s", name)


def listening(name: str) -> bool:
    with _lock:
        return name in _servers


def release_all() -> None:
    for name in list(_servers):
        release(name)

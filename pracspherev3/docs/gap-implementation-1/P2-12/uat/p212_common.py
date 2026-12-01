"""gap1 P2-12 Pass A: shared harness for the three fresher journeys (LOCAL ONLY, synthetic UAT data).

Every process is started from this worktree on 127.0.0.1 (ports 49700-49899) and stopped by `stop_all()`. Every browser
request to a host other than 127.0.0.1 is aborted. Nothing is sent to any government portal, mail or SMS gateway.

Results: each journey records one row per expert requirement (met / missed / partly) plus the observed evidence; rows are
written to `results-<journey>.json` next to this file and screenshots to `screenshots/`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import time
import traceback
from pathlib import Path
from urllib.parse import urlparse

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]  # the worktree
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
SCRATCH = ROOT / ".scratch"
SCRATCH.mkdir(exist_ok=True)
PROCS: list[subprocess.Popen] = []
NPX = shutil.which("npx.cmd") or shutil.which("npx") or "npx"


def venv_py(app: str) -> str:
    return str(ROOT / app / "backend" / ".venv" / "Scripts" / "python.exe")


def free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def require_free(*ports: int) -> None:
    for p in ports:
        if not free(p):
            raise SystemExit(f"port {p} is busy; refusing to touch someone else's process")


def wait_http(url: str, timeout: float = 180) -> None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            if httpx.get(url, timeout=3).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.7)
    raise RuntimeError(f"not up: {url}")


def start(cmd: list[str], cwd: Path, env: dict, log: Path) -> subprocess.Popen:
    f = open(log, "w", encoding="utf-8")  # noqa: SIM115
    p = subprocess.Popen(cmd, cwd=cwd, env={**os.environ, **env}, stdout=f, stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    PROCS.append(p)
    return p


def stop_all() -> None:
    for p in PROCS:
        if p.poll() is None:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    PROCS.clear()


class Journey:
    """Requirement scorecard plus browser hygiene (console errors, unexpected 4xx/5xx)."""

    def __init__(self, key: str, expected_denials: list[str] | None = None) -> None:
        self.key = key
        self.rows: dict[str, dict] = {}
        self.steps: list[dict] = []
        self.console: list[str] = []
        self.bad: list[str] = []
        self.expected = [re.compile(p) for p in (expected_denials or [])]
        self.last_page = None

    # ---- requirements
    def req(self, rid: str, verdict: str, evidence: str, shot: str = "", defect: str = "") -> None:
        assert verdict in ("met", "missed", "partly"), verdict
        self.rows[rid] = {"id": rid, "verdict": verdict, "evidence": evidence, "screenshot": shot, "defect": defect}
        print(f"  [{verdict:6}] {rid}: {evidence[:160]}", flush=True)

    # ---- steps (what the fresher did)
    def step(self, name: str, fn):  # noqa: ANN001
        print(f"-- {self.key} {name}", flush=True)
        entry = {"n": len(self.steps) + 1, "name": name}
        try:
            entry["actual"] = fn() or "done"
            entry["result"] = "pass"
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            entry["actual"] = f"{type(exc).__name__}: {str(exc)[:300]}"
            entry["result"] = "fail"
            if self.last_page is not None:
                try:
                    self.last_page.screenshot(path=str(SHOTS / f"{self.key}-fail-{entry['n']:02d}.png"), full_page=True)
                except Exception:  # noqa: BLE001
                    pass
        self.steps.append(entry)
        print(f"   {entry['result']}: {str(entry['actual'])[:200]}", flush=True)
        return entry["result"] == "pass"

    def shot(self, page, name: str, full: bool = True) -> str:
        file = f"{self.key}-{name}.png"
        page.screenshot(path=str(SHOTS / file), full_page=full)
        return f"uat/screenshots/{file}"

    # ---- browser
    def page(self, browser, label: str, timeout: int = 30000):  # noqa: ANN001
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        ctx.route("**/*", lambda route: route.continue_()
                  if (urlparse(route.request.url).hostname in ("127.0.0.1", "localhost")
                      or route.request.url.startswith(("data:", "blob:")))
                  else route.abort())
        page = ctx.new_page()
        page.set_default_timeout(timeout)
        page.on("pageerror", lambda e: self.console.append(f"{label} pageerror: {e}"))
        page.on("console", lambda m: m.type == "error" and not re.search(r"status of 40[139]", m.text)
                and self.console.append(f"{label} console: {m.text[:200]}"))

        def resp(r):  # noqa: ANN001
            if r.status >= 400 and "/api" in r.url:
                path = urlparse(r.url).path
                if any(p.search(f"{r.status} {path}") for p in self.expected):
                    return
                self.bad.append(f"{label} {r.status} {r.request.method} {path}")
        page.on("response", resp)
        self.last_page = page
        return page

    def score(self) -> tuple[int, int]:
        met = sum(1 for r in self.rows.values() if r["verdict"] == "met")
        return met, len(self.rows)

    def write(self, extra: dict | None = None) -> Path:
        met, total = self.score()
        out = {"journey": self.key, "score": f"{met} / {total}", "requirements": list(self.rows.values()),
               "steps": self.steps, "console_errors": self.console, "unexpected_http": self.bad, **(extra or {})}
        path = HERE / f"results-{self.key}.json"
        path.write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(f"== {self.key}: {met} / {total} met; steps {sum(s['result'] == 'pass' for s in self.steps)}/"
              f"{len(self.steps)} ran; console errors {len(self.console)}; unexpected http {len(self.bad)}", flush=True)
        return path


def body_text(page) -> str:  # noqa: ANN001
    return page.locator("body").inner_text()


def has_text(page, pattern: str) -> bool:  # noqa: ANN001
    return re.search(pattern, body_text(page), re.I) is not None

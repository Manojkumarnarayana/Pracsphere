"""PracSphere startup services: start the processes that run on the Windows host (not in Docker) at logon.

Today that is only the PracDevOps API (it must drive the host's Docker engine and the repository, see the
"Accepted exceptions" table in CLAUDE.md). Every other app runs in Docker and comes up with Docker Desktop.

Usage (from D:\\pracspherev3, in an elevated PowerShell for install/uninstall):
    python startupservices.py install     register the "PracSphere Startup Services" logon task and start it now
    python startupservices.py uninstall   remove the task (running services keep running until you stop them)
    python startupservices.py status      show the task and whether each service answers its health check
    python startupservices.py run         what the task runs: wait for Docker, start every service, restart on exit

`run` keeps going until the PC shuts down: it waits for Docker and each service's containers, runs the service's
preparation step (database migrations) until it succeeds, starts it, and restarts it 10 seconds after it exits.
If something already answers on a service's port (for example you started it by hand), it is left alone and
watched instead. Output goes to logs\\startupservices\\<service>.log (logs/ is git-ignored).

Add a host service by appending to SERVICES. Keep this list to processes that cannot run in Docker.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG_DIR = ROOT / "logs" / "startupservices"
TASK_NAME = "PracSphere Startup Services"
OLD_TASKS = ["PracDevOps API"]  # per-app tasks this script replaces (setup.ps1 registered this one)
RESTART_DELAY = 10  # seconds after a service exits before it is started again
DOCKER_TIMEOUT = 15 * 60  # how long to wait for Docker Desktop after logon before still trying

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def venv_python(app_backend: Path) -> str:
    win = app_backend / ".venv" / "Scripts" / "python.exe"
    return str(win if win.exists() else app_backend / ".venv" / "bin" / "python")


DEVOPS_BACKEND = ROOT / "PracDevOps" / "backend"
SERVICES = [
    {
        "name": "PracDevOps API",
        "cwd": DEVOPS_BACKEND,
        "containers": ["pracdevops-db-1"],
        "prepare": [venv_python(DEVOPS_BACKEND), "-m", "alembic", "upgrade", "head"],
        "command": [venv_python(DEVOPS_BACKEND), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                    "--port", "8940", "--proxy-headers"],
        "port": 8940,
        "health": "http://127.0.0.1:8940/api/health",
    },
]


# ---------------------------------------------------------------- helpers
def stamp() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Log:
    def __init__(self, name: str):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.path = LOG_DIR / (name.lower().replace(" ", "-") + ".log")
        self.fh = open(self.path, "a", encoding="utf-8", buffering=1)

    def __call__(self, msg: str) -> None:
        self.fh.write(f"[{stamp()}] {msg}\n")


def quiet(cmd: list[str], timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)


def docker_ready() -> bool:
    try:
        return quiet(["docker", "info", "--format", "{{.ServerVersion}}"]).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def container_running(name: str) -> bool:
    try:
        r = quiet(["docker", "inspect", "-f", "{{.State.Running}}", name])
        return r.returncode == 0 and r.stdout.strip() == "true"
    except (OSError, subprocess.TimeoutExpired):
        return False


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def healthy(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return f"{r.status} OK"
    except Exception as e:  # noqa: BLE001
        return f"down ({e.__class__.__name__}: {getattr(e, 'reason', e)})"


# ---------------------------------------------------------------- run
def supervise(svc: dict) -> None:
    log = Log(svc["name"])
    log(f"supervisor started (pid {os.getpid()})")

    for c in svc.get("containers", []):
        if not container_running(c):
            log(f"waiting for container {c}")
            while not container_running(c):
                time.sleep(5)
            log(f"container {c} is running")

    while True:
        if svc.get("port") and port_in_use(svc["port"]):
            log(f"port {svc['port']} already answers (started elsewhere); watching it")
            while port_in_use(svc["port"]):
                time.sleep(30)
            log(f"port {svc['port']} stopped answering; taking over")
            continue

        if svc.get("prepare"):
            r = subprocess.run(svc["prepare"], cwd=svc["cwd"], stdout=log.fh, stderr=subprocess.STDOUT,
                               creationflags=CREATE_NO_WINDOW)
            if r.returncode != 0:
                log(f"prepare step failed (exit {r.returncode}); retrying in {RESTART_DELAY}s")
                time.sleep(RESTART_DELAY)
                continue

        log("starting: " + " ".join(svc["command"]))
        p = subprocess.Popen(svc["command"], cwd=svc["cwd"], stdout=log.fh, stderr=subprocess.STDOUT,
                             creationflags=CREATE_NO_WINDOW)
        code = p.wait()
        log(f"exited with code {code}; restarting in {RESTART_DELAY}s")
        time.sleep(RESTART_DELAY)


def single_instance():
    """Hold an exclusive lock so a second `run` (task started twice, or by hand) exits at once."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    fh = open(LOG_DIR / "run.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return None
    return fh


def cmd_run(_args) -> int:
    lock = single_instance()
    main = Log("startupservices")
    if lock is None:
        main("another `run` already holds the lock; exiting")
        return 0
    main(f"run started (pid {os.getpid()}), {len(SERVICES)} service(s)")

    deadline = time.time() + DOCKER_TIMEOUT
    while not docker_ready() and time.time() < deadline:
        time.sleep(5)
    main("docker is ready" if docker_ready() else "docker still not ready; starting supervisors anyway")

    threads = [threading.Thread(target=supervise, args=(s,), name=s["name"], daemon=True) for s in SERVICES]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return 0


# ---------------------------------------------------------------- task management
def need_windows() -> None:
    if os.name != "nt":
        sys.exit("install/uninstall/status manage a Windows scheduled task; run them on the Windows host.")


def pythonw() -> str:
    w = Path(sys.executable).with_name("pythonw.exe")
    return str(w if w.exists() else sys.executable)


def cmd_install(_args) -> int:
    need_windows()
    tr = f'"{pythonw()}" "{Path(__file__).resolve()}" run'
    r = subprocess.run(["schtasks", "/Create", "/TN", TASK_NAME, "/SC", "ONLOGON", "/RL", "HIGHEST",
                        "/DELAY", "0000:30", "/TR", tr, "/F"], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode != 0:
        print("Could not register the task. Run this from an elevated (Administrator) PowerShell.")
        return r.returncode
    for old in OLD_TASKS:
        if subprocess.run(["schtasks", "/Query", "/TN", old], capture_output=True).returncode == 0:
            subprocess.run(["schtasks", "/Change", "/TN", old, "/DISABLE"], capture_output=True)
            print(f'Disabled the old "{old}" task (this task replaces it; delete it with: schtasks /Delete /TN "{old}" /F).')
    subprocess.run(["schtasks", "/Run", "/TN", TASK_NAME], capture_output=True)
    print(f'Registered and started "{TASK_NAME}" (runs at logon). Logs: {LOG_DIR}')
    return 0


def cmd_uninstall(_args) -> int:
    need_windows()
    r = subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    print("Services already running keep running until you stop them or sign out.")
    return r.returncode


def cmd_status(_args) -> int:
    if os.name == "nt":
        r = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST"], capture_output=True, text=True)
        print(r.stdout.strip() if r.returncode == 0 else f'Task "{TASK_NAME}" is not installed.')
        print()
    for s in SERVICES:
        print(f"{s['name']:<20} {healthy(s['health']) if s.get('health') else '-'}")
    print(f"\nLogs: {LOG_DIR}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("install", cmd_install), ("uninstall", cmd_uninstall), ("status", cmd_status), ("run", cmd_run)):
        sub.add_parser(name).set_defaults(fn=fn)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

"""Shared engine for the per-app pracSI scripts (Python version of Powershell/_common.ps1).

App definitions (ports, commands) live in ../apps.json - edit them there, not here. Standard library only.
Nothing here installs a service or scheduled task: every process opens in its own console window and is stopped with
`stop` or by closing the window (repo rule: no autostart, stop local servers when done). Desktop apps (type "app", e.g.
the pracBrowser Tauri browser) start without a console and are closed gracefully by PID; msedgewebview2.exe is never
killed by name.

    py -3.13 pracAI.py [start|stop|restart|status] [--mode dev|docker] [--only api,web] [--with devstack]
                       [--migrate] [--build] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE.parent / "apps.json").read_text(encoding="utf-8"))
SI_ROOT = HERE.parent.parent  # ...\pracspherev3\pracSI
WIN = os.name == "nt"


def say(msg: str = "") -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    say(f"  ! {msg}")


def run(exe: str, args: list[str], cwd: Path, dry: bool) -> int:
    say(f"  > ({cwd}) {exe} {' '.join(args)}")
    if dry:
        return 0
    return subprocess.call([exe, *args], cwd=str(cwd), shell=WIN and exe.endswith(".cmd"))


def port_up(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def marker(app: str, proc: str) -> str:
    return f"PracSI:{app}:{proc}"


def ps(script: str) -> str:
    """Run a short PowerShell snippet (Windows) and return its output."""
    if not WIN:
        return ""
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", script], capture_output=True, text=True)
    return r.stdout.strip()


def pids_with(text: str, name: str = "powershell.exe", extra: str | None = None) -> list[int]:
    cond = f"$_.CommandLine -and $_.CommandLine.Contains('{text}')"
    if extra:
        cond += f" -and $_.CommandLine.Contains('{extra}')"
    flt = f"-Filter \"Name='{name}'\"" if name else ""
    out = ps(f"Get-CimInstance Win32_Process {flt} | Where-Object {{ {cond} -and $_.ProcessId -ne $PID }} | ForEach-Object {{ $_.ProcessId }}")
    return [int(x) for x in out.split() if x.isdigit()]


def kill_tree(pid: int, dry: bool) -> None:
    say(f"  stop pid {pid}")
    if not dry and WIN:
        subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], capture_output=True)


def port_pids(port: int) -> list[int]:
    out = ps(f"Get-NetTCPConnection -State Listen -LocalPort {port} -ErrorAction SilentlyContinue | ForEach-Object {{ $_.OwningProcess }}")
    return [int(x) for x in out.split() if x.isdigit()]


def cmd_of(proc: dict, app_dir: Path) -> tuple[Path, str | None, str]:
    cwd = app_dir if proc["cwd"] == "." else app_dir / proc["cwd"]
    t = proc["type"]
    if t == "py":
        return cwd, str(cwd / ".venv" / "Scripts" / "python.exe"), proc["args"]
    if t == "vite":
        return cwd, "npx.cmd", "vite " + proc["args"]
    if t == "npm":
        return cwd, "npm.cmd", proc["args"]
    if t == "exe":
        return cwd, proc["path"], proc["args"]
    return cwd, None, proc["args"]  # ps


# ---- desktop (GUI) apps: started without a console, closed gracefully by PID, never by process name ----
def app_paths(proc: dict, app_dir: Path) -> list[Path]:
    out = []
    for raw in proc.get("paths", []):
        e = Path(os.path.expandvars(raw.replace("%LOCALAPPDATA%", os.environ.get("LOCALAPPDATA", "%LOCALAPPDATA%"))))
        out.append(e if e.is_absolute() or str(e).startswith("%") else app_dir / e)
    return out


def app_exe(proc: dict, app_dir: Path) -> Path | None:
    return next((p for p in app_paths(proc, app_dir) if p.exists()), None)


def app_pids(proc: dict, app_dir: Path) -> list[int]:
    paths = ",".join("'" + str(p).replace("'", "''") + "'" for p in app_paths(proc, app_dir))
    out = ps(f"$p=@({paths}); Get-CimInstance Win32_Process | Where-Object {{ $_.ExecutablePath -and ($p -contains $_.ExecutablePath) }} | ForEach-Object {{ $_.ProcessId }}")
    return [int(x) for x in out.split() if x.isdigit()]


def app_action(action: str, proc: dict, app_dir: Path, dry: bool) -> None:
    pids = app_pids(proc, app_dir)
    name = proc["name"]
    if action == "status":
        say(f"  {name:<10} {'UP   (pid ' + ','.join(map(str, pids)) + ')' if pids else 'down'}")
    elif action == "start":
        if pids:
            say(f"  {name:<10} already running (pid {','.join(map(str, pids))})")
            return
        exe = app_exe(proc, app_dir) or (app_paths(proc, app_dir)[0] if dry else None)
        if not exe:
            warn(f"{name}: not built yet. Build it: {proc.get('build', '')}")
            return
        note = f"  ({proc['note']})" if proc.get("note") else ""
        say(f"  {name:<10} start {exe}{note}")
        if not dry:
            flags = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if WIN else 0
            subprocess.Popen([str(exe), *proc.get("args", "").split()], cwd=str(exe.parent), creationflags=flags)
    elif action == "stop":
        for pid in pids:
            say(f"  close {name} (pid {pid})")
            if dry:
                continue
            ps(f"$g = Get-Process -Id {pid} -ErrorAction SilentlyContinue; if ($g) {{ [void]$g.CloseMainWindow(); if (-not $g.WaitForExit(10000)) {{ taskkill.exe /PID {pid} /T /F | Out-Null }} }}")


def select(app_cfg: dict, only: list[str], with_: list[str]) -> list[dict]:
    out = []
    for p in app_cfg["processes"]:
        if only:
            if p["name"] in only:
                out.append(p)
        elif not p.get("optional") or p["name"] in with_:
            out.append(p)
    return out


def docker(app: str, cfg: dict, action: str, build: bool, dry: bool) -> int:
    d = SI_ROOT / cfg["dir"]
    base = ["compose"]
    dk = cfg.get("docker", {})
    if dk.get("file"):
        base += ["-f", dk["file"]]
    elif (d / ".env.docker").exists() and dk.get("envFile") is not False:
        base += ["--env-file", ".env.docker"]
    if action == "start":
        if not dry:
            nets = subprocess.run(["docker", "network", "ls", "--format", "{{.Name}}"], capture_output=True, text=True).stdout.split()
            if CFG["network"] not in nets:
                run("docker", ["network", "create", CFG["network"]], d, dry)
        return run("docker", base + ["up", "-d"] + (["--build"] if build else []), d, dry)
    if action == "stop":
        return run("docker", base + ["stop"], d, dry)  # stop, never down/-v: data is kept
    if action == "restart":
        return run("docker", base + ["restart"], d, dry)
    return run("docker", base + ["ps"], d, dry)


def run_app(app: str, action: str = "start", mode: str = "dev", only=(), with_=(), migrate=False, build=False, dry=False) -> None:
    cfg = CFG["apps"].get(app)
    if not cfg:
        raise SystemExit(f"Unknown app '{app}'. See apps.json.")
    only, with_ = list(only), list(with_)
    app_dir = SI_ROOT / cfg["dir"]
    say(f"\n== {app} : {action} ({mode}) ==")
    if mode == "docker":
        # desktop apps marked "docker": true run on the host next to the stack (their backend is the stack's API)
        desk = [p for p in select(cfg, only, with_) if p["type"] == "app" and p.get("docker")]
        if action in ("stop", "restart"):
            for p in desk:
                app_action("stop", p, app_dir, dry)
        rc = docker(app, cfg, action, build, dry)
        if action in ("start", "restart"):
            if rc != 0:
                warn(f"docker compose failed (exit {rc})")
                return
            for p in desk:
                app_action("start", p, app_dir, dry)
        if action == "status":
            for p in desk:
                app_action("status", p, app_dir, dry)
        return
    if action == "restart":
        run_app(app, "stop", mode, only, with_, dry=dry)
        time.sleep(2)
        action = "start"
    procs = select(cfg, only, with_)

    if action == "status":
        for p in procs:
            if p["type"] == "app":
                app_action("status", p, app_dir, dry)
                continue
            if p.get("port"):
                state = f"{'UP   ' if port_up(p['port']) else 'down '}:{p['port']}"
            else:
                state = "UP" if pids_with(marker(app, p["name"])) else "down"
            say(f"  {p['name']:<10} {state}")
        if cfg.get("health") and any(p["name"] == "api" for p in procs):
            try:
                with urllib.request.urlopen(cfg["health"], timeout=3) as r:
                    say(f"  health     {r.status} {cfg['health']}")
            except Exception:
                say(f"  health     no answer ({cfg['health']})")
        return

    if action == "stop":
        for p in procs:  # desktop apps first, so they close before their backend goes away
            if p["type"] == "app":
                app_action("stop", p, app_dir, dry)
        for p in procs:
            if p["type"] == "app":
                continue
            hits = pids_with(marker(app, p["name"]))
            for pid in hits:
                kill_tree(pid, dry)
            if p.get("port") and port_up(p["port"]):
                for pid in port_pids(p["port"]):  # started outside these scripts: only if it is this app's
                    if pid in pids_with(str(app_dir), name="") or (p.get("match") and pid in pids_with(p["match"], name="")):
                        kill_tree(pid, dry)
                    else:
                        warn(f"port {p['port']} is held by pid {pid}, which does not look like this app's; left alone")
            elif not p.get("port") and p.get("match") and not hits:
                for pid in pids_with(str(app_dir), name="", extra=p["match"]):
                    kill_tree(pid, dry)
        return

    # ---- start ----
    if migrate:
        for m in cfg.get("migrate", []):
            cwd = app_dir / m["cwd"]
            py = cwd / ".venv" / "Scripts" / "python.exe"
            if not py.exists() and not dry:
                warn(f"no venv at {py} - cannot migrate")
                continue
            if run(str(py), m["args"].split(), cwd, dry) != 0:
                warn(f"migration step failed; not starting {app}")
                return
    ordered = [p for p in procs if p["type"] != "app"] + [p for p in procs if p["type"] == "app"]
    for p in ordered:
        if p["type"] == "app":
            api = next((q for q in procs if q["name"] == "api" and q.get("port")), None)
            if api and not dry:  # give the backend up to 30 s, so the desktop does not open signed out
                for _ in range(30):
                    if port_up(api["port"]):
                        break
                    time.sleep(1)
                else:
                    warn(f"api :{api['port']} is not up yet; opening {p['name']} anyway")
            app_action("start", p, app_dir, dry)
            continue
        cwd, exe, args = cmd_of(p, app_dir)
        if p.get("port") and port_up(p["port"]):
            say(f"  {p['name']:<10} already running on :{p['port']}")
            continue
        if p["type"] in ("py", "exe") and not Path(exe).exists() and not dry:
            warn(f"{p['name']}: {exe} not found - skipped (py: follow docs/setup.md first)")
            continue
        if p["type"] in ("vite", "npm") and not (cwd / "node_modules").exists() and not dry:
            say(f"  {p['name']}: node_modules missing, running npm install")
            run("npm.cmd", ["install"], cwd, False)
        if p["type"] == "py" and p["cwd"] == "backend" and not (cwd / ".env").exists() and not dry:
            warn(f"{p['name']}: backend/.env not found (copy .env.example)")
        mk = marker(app, p["name"])
        line = args if p["type"] == "ps" else f"& '{exe}' {args}"
        inner = f"$Host.UI.RawUI.WindowTitle = '{mk}'; Set-Location '{cwd}'; {line}"
        note = f"  ({p['note']})" if p.get("note") else ""
        say(f"  {p['name']:<10} start{note}")
        if dry:
            say(f"    powershell -NoExit -Command {inner}")
            continue
        flags = subprocess.CREATE_NEW_CONSOLE if WIN else 0
        subprocess.Popen(["powershell.exe", "-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", inner], cwd=str(cwd), creationflags=flags)
    web = next((p for p in procs if p["name"] == "web" and p.get("port")), None)
    if web:
        say(f"  open  http://127.0.0.1:{web['port']}")


def _csv(v: str | None) -> list[str]:
    return [x for x in (v or "").split(",") if x]


def main_for(app: str) -> None:
    ap = argparse.ArgumentParser(description=f"Start/stop the pracSI app {app} (definition: ../apps.json)")
    ap.add_argument("action", nargs="?", default="start", choices=["start", "stop", "restart", "status"])
    ap.add_argument("--mode", default="dev", choices=["dev", "docker"])
    ap.add_argument("--only", help="comma list of process names, e.g. api,web")
    ap.add_argument("--with", dest="with_", help="comma list of optional processes to add, e.g. devstack")
    ap.add_argument("--migrate", action="store_true", help="run Alembic (and pracMCP upstream seed) first")
    ap.add_argument("--build", action="store_true", help="docker: --build")
    ap.add_argument("--dry-run", action="store_true", help="print commands, change nothing")
    a = ap.parse_args()
    run_app(app, a.action, a.mode, _csv(a.only), _csv(a.with_), a.migrate, a.build, a.dry_run)


def main_all() -> None:
    ap = argparse.ArgumentParser(description="Start/stop every pracSI app in apps.json order (stop runs in reverse). PracAuth and PracHub must already run.")
    ap.add_argument("action", nargs="?", default="start", choices=["start", "stop", "restart", "status"])
    ap.add_argument("--mode", default="dev", choices=["dev", "docker"])
    ap.add_argument("--skip", help="comma list of apps to leave out")
    ap.add_argument("--migrate", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    apps = [x for x in CFG["order"] if x not in _csv(a.skip)]
    if a.action == "stop":
        apps.reverse()
    for x in apps:
        run_app(x, a.action, a.mode, migrate=a.migrate, build=a.build, dry=a.dry_run)

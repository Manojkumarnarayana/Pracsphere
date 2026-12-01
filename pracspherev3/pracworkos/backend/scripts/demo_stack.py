"""Throwaway demo stack: Postgres + Redis in Docker, migrated, one signed-in user, demo data, backend.

For screenshot comparisons against ``mockscreens/``.  It never touches the live Docker stack
(pracworkos-postgres-1 on 6201) or the shared local Postgres on 5432: it starts its own containers
(``pwos-demo-pg`` / ``pwos-demo-redis``) on loopback ports and passes every setting to the backend as
environment variables (``backend/.env`` is not modified; process env wins over it).

    cd backend
    .venv\\Scripts\\python scripts\\demo_stack.py up            # db + migrate + user + seed + backend
    .venv\\Scripts\\python scripts\\demo_stack.py status
    .venv\\Scripts\\python scripts\\demo_stack.py restart-backend [--as-owner]   # restart only the backend
    .venv\\Scripts\\python scripts\\demo_stack.py down          # stop backend, remove containers (data is discarded)

Database roles: migrations, ``bootstrap_*`` and ``seed_demo_data`` connect as the owner (``postgres``,
``MIGRATION_DATABASE_URL``); ``scripts/provision_runtime_role.py`` creates the non-superuser login role
``pracworkos_runtime`` (password ``demo-runtime``) and the backend connects as it (``DATABASE_URL``), so
PostgreSQL RLS applies as in production. ``--as-owner`` (``up`` / ``restart-backend``) runs the backend
as the owner instead, e.g. to compare responses.

``up`` options: ``--api-port`` (8299), ``--pg-port`` (6299), ``--redis-port`` (6298), ``--web-port``
(4173 when free, else the next free odd port from 4175), ``--email`` / ``--password`` / ``--name``
(sai.kumar@example.com / DemoPass@2026 / Sai Kumar), ``--tz`` (Asia/Kolkata), ``--org-name`` (Prac Solutions:
a TEAM organization owned by the user, made their active organization and seeded; "" seeds the personal
INDIVIDUAL organization instead), ``--no-seed`` (create / activate the organization only),
``--no-backend`` (database only), ``--pg-image`` (postgres:17, as docker-compose.yml).

Sign in (local auth provider, ``PRACWORKOS_AUTH_PROVIDER=local``)
------------------------------------------------------------------
1. Run the web dev server on the web port ``up`` printed (it is the only browser origin the demo
   backend trusts for CORS and the CSRF check on cookie refresh)::

       cd frontend/web
       $env:VITE_API_BASE_URL = "http://localhost:8299/api/v1"     # PowerShell
       npx vite --port <web-port> --strictPort

2. Open ``http://localhost:<web-port>`` and sign in with the e-mail and password above.  Home, My Work,
   Today, Calendar, Inbox, All Workspaces and Office are filled for that user.  The demo team members
   (Anitha Reddy, Ravi Teja, ...) have no password and cannot sign in.

API clients: ``POST http://localhost:<api-port>/api/v1/auth/login`` with ``{"email", "password"}``
returns ``access_token``; send ``Authorization: Bearer <token>``.

State (pids, ports, log files) lives in ``%TEMP%/pracworkos-demo-stack/``.  The backend is not started
with auto-restart and nothing is registered to start at boot; run ``down`` when finished.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PROJECT = BACKEND.parent
STATE_DIR = Path(tempfile.gettempdir()) / "pracworkos-demo-stack"
STATE_FILE = STATE_DIR / "state.json"
PG_CONTAINER = "pwos-demo-pg"
REDIS_CONTAINER = "pwos-demo-redis"
PG_PASSWORD = "demo"
PG_DB = "pracworkos"
RUNTIME_ROLE = "pracworkos_runtime"
RUNTIME_PASSWORD = "demo-runtime"
FORBIDDEN_PG_PORTS = {5432, 6201}  # shared local Postgres, live Docker Postgres

# Bootstrap scripts call asyncio.run() without the selector policy async psycopg needs on Windows.
RUN_WITH_SELECTOR = (
    "import asyncio, runpy, sys; "
    "sys.platform == 'win32' and asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); "
    "script = sys.argv[1]; sys.argv = sys.argv[1:]; runpy.run_path(script, run_name='__main__')"
)


def venv_python() -> Path:
    path = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not path.exists():
        sys.exit(f"No virtualenv at {path.parent.parent}; run `python scripts/run_backend.py --install` first.")
    return path


def port_free(port: int) -> bool:
    """Free on 127.0.0.1 and ::1 (Vite's 'localhost' may bind either)."""
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.5)
                if sock.connect_ex((host, port)) == 0:
                    return False
        except OSError:
            continue
    return True


def pick_web_port(requested: int | None) -> int:
    if requested:
        if not port_free(requested):
            print(f"WARNING: web port {requested} is in use; start Vite there only after it is freed.")
        return requested
    for port in [4173, *range(4175, 4200, 2)]:
        if port_free(port):
            return port
    sys.exit("No free web port between 4173 and 4199; pass --web-port.")


def run(cmd: list[str], env: dict[str, str] | None = None, what: str = "", check: bool = True) -> subprocess.CompletedProcess:
    print(f"> {what or ' '.join(cmd)}", flush=True)
    result = subprocess.run(cmd, cwd=BACKEND, env=env, text=True, capture_output=True)
    if check and result.returncode != 0:
        sys.stderr.write(result.stdout[-4000:] + result.stderr[-4000:])
        sys.exit(f"{what or cmd[0]} failed (exit {result.returncode}).")
    return result


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], text=True, capture_output=True, check=check)


def container_running(name: str) -> bool:
    out = docker("ps", "-q", "--filter", f"name=^{name}$", check=False).stdout.strip()
    return bool(out)


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def stack_env(state: dict, *, as_owner: bool = False) -> dict[str, str]:
    """Environment for every step. DATABASE_URL is the runtime role (the backend) unless ``as_owner``;
    MIGRATION_DATABASE_URL is the owner (alembic, provisioning, bootstrap and seed scripts)."""
    web = state["web_port"]
    origins = f"http://localhost:{web},http://127.0.0.1:{web}"
    owner_url = f"postgresql+psycopg://postgres:{PG_PASSWORD}@127.0.0.1:{state['pg_port']}/{PG_DB}"
    runtime_url = f"postgresql+psycopg://{RUNTIME_ROLE}:{RUNTIME_PASSWORD}@127.0.0.1:{state['pg_port']}/{PG_DB}"
    env = dict(os.environ)
    env.update(
        PYTHONPATH=".",
        APP_ENV="development",
        DATABASE_URL=owner_url if as_owner else runtime_url,
        MIGRATION_DATABASE_URL=owner_url,
        PRACWORKOS_RUNTIME_DB_USER=RUNTIME_ROLE,
        PRACWORKOS_RUNTIME_DB_PASSWORD=RUNTIME_PASSWORD,
        REDIS_URL=f"redis://127.0.0.1:{state['redis_port']}/0",
        PORT=str(state["api_port"]),
        PRACWORKOS_AUTH_PROVIDER="local",
        # The demo data must not be changed behind the screenshots' back (recurring runs, reminders).
        PRACWORKOS_AUTOMATION_INPROCESS="false",
        CORS_ORIGINS=origins,
        SECURITY_TRUSTED_ORIGINS=origins,  # read with os.getenv by the CSRF middleware
        PRACWORKOS_PUBLIC_WEB_URL=f"http://localhost:{web}",
    )
    return env


def wait_for(predicate, timeout: float, what: str, interval: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(interval)
    sys.exit(f"Timed out after {timeout:.0f}s waiting for {what}.")


def http_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:  # noqa: S310 - loopback only
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


# ============================================================================ commands
def cmd_up(args: argparse.Namespace) -> int:
    if args.pg_port in FORBIDDEN_PG_PORTS:
        sys.exit(f"Port {args.pg_port} belongs to a shared/live database; pick another --pg-port.")
    python = venv_python()
    state = load_state()
    if state.get("backend_pid") and pid_alive(state["backend_pid"]):
        sys.exit(f"A demo backend is already running (pid {state['backend_pid']}); run `down` first.")
    state.update(pg_port=args.pg_port, redis_port=args.redis_port, api_port=args.api_port, web_port=pick_web_port(args.web_port),
                 email=args.email, password=args.password, name=args.name, tz=args.tz)
    if not port_free(args.api_port):
        sys.exit(f"API port {args.api_port} is in use; pass --api-port.")
    save_state(state)
    env = stack_env(state)

    # 1. containers
    if not container_running(PG_CONTAINER):
        if not port_free(args.pg_port):
            sys.exit(f"Postgres port {args.pg_port} is in use; pass --pg-port.")
        print(f"> docker run {PG_CONTAINER} ({args.pg_image}) on 127.0.0.1:{args.pg_port}", flush=True)
        docker("run", "-d", "--rm", "--name", PG_CONTAINER, "-e", f"POSTGRES_PASSWORD={PG_PASSWORD}", "-e", f"POSTGRES_DB={PG_DB}",
               "-p", f"127.0.0.1:{args.pg_port}:5432", args.pg_image)
    if not container_running(REDIS_CONTAINER):
        print(f"> docker run {REDIS_CONTAINER} on 127.0.0.1:{args.redis_port}", flush=True)
        docker("run", "-d", "--rm", "--name", REDIS_CONTAINER, "-p", f"127.0.0.1:{args.redis_port}:6379", "redis:7")
    wait_for(lambda: docker("exec", PG_CONTAINER, "pg_isready", "-U", "postgres", "-d", PG_DB, check=False).returncode == 0
             and docker("exec", PG_CONTAINER, "psql", "-U", "postgres", "-d", PG_DB, "-c", "select 1", check=False).returncode == 0,
             120, "Postgres")

    # 2. schema (as the owner) + the non-superuser runtime login role the backend uses
    run([str(python), "-m", "alembic", "upgrade", "heads"], env, "alembic upgrade heads")
    run([str(python), "scripts/provision_runtime_role.py"], env, f"provision_runtime_role ({RUNTIME_ROLE})")

    # 3. user (idempotent: an existing user is reused, the password is reset)
    run([str(python), "-c", RUN_WITH_SELECTOR, "scripts/bootstrap_identity.py", "--email", args.email, "--display-name", args.name],
        env, f"bootstrap_identity {args.email}")
    run([str(python), "-c", RUN_WITH_SELECTOR, "scripts/bootstrap_auth.py", "--email", args.email, "--password", args.password],
        env, "bootstrap_auth (password)")
    # 4. organization + demo data.  With --org-name (default "Prac Solutions") the seeder creates that TEAM
    #    organization owned by the user, makes it the user's active organization (users.primary_organization_id:
    #    what /identity/me reports and the header shows) and fills it.  --org-name "" seeds the personal org.
    def active_org() -> str:
        return docker("exec", PG_CONTAINER, "psql", "-U", "postgres", "-d", PG_DB, "-At", "-c",
                      f"select primary_organization_id from users where email_normalized = lower('{args.email}')").stdout.strip()

    org_args = ["--org-name", args.org_name, "--create-org", "--activate"] if args.org_name else ["--org-id", active_org()]
    seed_cmd = [str(python), "scripts/seed_demo_data.py", *org_args, "--user-email", args.email, "--tz", args.tz]
    if args.no_seed:
        seed_cmd.append("--dry-run")  # still creates / activates the organization; writes no demo rows
    result = run(seed_cmd, env, "seed_demo_data" + (" (organization only)" if args.no_seed else ""))
    print("\n".join(line for line in result.stdout.splitlines() if not line.startswith("{")), flush=True)
    state["org_id"] = active_org()
    save_state(state)

    # 5. backend
    if not args.no_backend:
        start_backend(state, as_owner=args.as_owner, timeout=args.timeout)
    print_summary(state)
    return 0


def start_backend(state: dict, *, as_owner: bool, timeout: float) -> None:
    env = stack_env(state, as_owner=as_owner)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    log_path = STATE_DIR / "backend.log"
    log = open(log_path, "w", encoding="utf-8")  # noqa: SIM115 - owned by the child process
    kwargs: dict = {"cwd": PROJECT, "env": env, "stdout": log, "stderr": subprocess.STDOUT}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    api_port = state["api_port"]
    proc = subprocess.Popen([sys.executable, "scripts/run_backend.py", "--no-reload", "--port", str(api_port)], **kwargs)
    state.update(backend_pid=proc.pid, backend_log=str(log_path), backend_role="postgres" if as_owner else RUNTIME_ROLE)
    save_state(state)
    print(f"> backend pid {proc.pid} as {state['backend_role']}, log {log_path}; waiting for http://127.0.0.1:{api_port}",
          flush=True)
    wait_for(lambda: http_ok(f"http://127.0.0.1:{api_port}/api/v1/auth/provider") or proc.poll() is not None,
             timeout, "the backend", 3)
    if proc.poll() is not None:
        sys.exit(f"The backend exited ({proc.returncode}); see {log_path}.")


def cmd_restart_backend(args: argparse.Namespace) -> int:
    """Restart only the backend (containers and data stay). (Re)provisions the runtime role and its
    grants first, so a stack created before the runtime role existed works. Migrations are not run
    (someone may be developing against the stack); run `alembic upgrade heads` yourself when needed."""
    state = load_state()
    if not state.get("api_port"):
        sys.exit("No demo stack state; run `up` first.")
    python = venv_python()
    pid = state.get("backend_pid")
    if pid and pid_alive(pid):
        print(f"> stopping backend (pid {pid})", flush=True)
        kill_tree(pid)
    wait_for(lambda: port_free(state["api_port"]), 30, f"port {state['api_port']} to be released", 1)
    env = stack_env(state)
    run([str(python), "scripts/provision_runtime_role.py"], env, f"provision_runtime_role ({RUNTIME_ROLE})")
    start_backend(state, as_owner=args.as_owner, timeout=args.timeout)
    print_summary(state)
    return 0


def print_summary(state: dict) -> None:
    api, web = state.get("api_port"), state.get("web_port")
    print(
        f"""
Demo stack
  API       http://localhost:{api}/api/v1   (docs: http://localhost:{api}/docs)
  Postgres  127.0.0.1:{state.get('pg_port')}  ({PG_CONTAINER}, owner postgres/{PG_PASSWORD}, db {PG_DB})
  Backend   connects as {state.get('backend_role', 'postgres')} (runtime role {RUNTIME_ROLE}/{RUNTIME_PASSWORD}: RLS applies)
  Sign in   {state.get('email')} / {state.get('password')}   (local auth provider)
  Web       cd frontend/web
            PowerShell: $env:VITE_API_BASE_URL="http://localhost:{api}/api/v1"; npx vite --port {web} --strictPort
            bash:       VITE_API_BASE_URL=http://localhost:{api}/api/v1 npx vite --port {web} --strictPort
            then open http://localhost:{web}  (the only origin this backend trusts)
  Stop      python scripts/demo_stack.py down
""",
        flush=True,
    )


def cmd_down(_args: argparse.Namespace) -> int:
    state = load_state()
    pid = state.get("backend_pid")
    if pid and pid_alive(pid):
        print(f"> stopping backend (pid {pid})", flush=True)
        kill_tree(pid)
    api = state.get("api_port")
    if api and not port_free(api):
        print(f"WARNING: something still listens on {api}; check it is not a stray uvicorn.", flush=True)
    for name in (PG_CONTAINER, REDIS_CONTAINER):
        if container_running(name):
            print(f"> docker stop {name}", flush=True)
            docker("stop", name, check=False)
    state.pop("backend_pid", None)
    save_state(state)
    print("Demo stack stopped (containers were started with --rm, so their data is gone).")
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    state = load_state()
    if not state:
        print("No demo stack state.")
        return 0
    pid = state.get("backend_pid")
    api = state.get("api_port")
    print(f"backend pid {pid}: {'running' if pid_alive(pid) else 'not running'}; "
          f"API {'up' if api and http_ok(f'http://127.0.0.1:{api}/api/v1/auth/provider') else 'down'}")
    for name in (PG_CONTAINER, REDIS_CONTAINER):
        print(f"{name}: {'running' if container_running(name) else 'stopped'}")
    print_summary(state)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Throwaway PracWorkOS demo stack (Docker Postgres + seeded data + backend).")
    sub = parser.add_subparsers(dest="command", required=True)
    up = sub.add_parser("up", help="start db, migrate, bootstrap the user, seed and start the backend")
    up.add_argument("--api-port", type=int, default=8299)
    up.add_argument("--pg-port", type=int, default=6299)
    up.add_argument("--redis-port", type=int, default=6298)
    up.add_argument("--web-port", type=int, help="browser origin port to trust (default 4173 when free, else 4175, 4177, ...)")
    up.add_argument("--email", default="sai.kumar@example.com")
    up.add_argument("--password", default="DemoPass@2026")
    up.add_argument("--name", default="Sai Kumar")
    up.add_argument("--tz", default="Asia/Kolkata")
    up.add_argument("--org-name", default="Prac Solutions",
                    help='TEAM organization to create, make active and seed (default "Prac Solutions"; "" = the personal org)')
    up.add_argument("--pg-image", default="postgres:17")
    up.add_argument("--no-seed", action="store_true")
    up.add_argument("--no-backend", action="store_true")
    up.add_argument("--timeout", type=float, default=600, help="seconds to wait for the backend (app import is slow on a busy box)")
    up.add_argument("--as-owner", action="store_true", help="run the backend as the owner (RLS bypassed) instead of the runtime role")
    restart = sub.add_parser("restart-backend", help="restart only the backend (provisions the runtime role first)")
    restart.add_argument("--as-owner", action="store_true", help="run the backend as the owner (RLS bypassed)")
    restart.add_argument("--timeout", type=float, default=600)
    sub.add_parser("down", help="stop the backend and remove the containers")
    sub.add_parser("status", help="show what is running")
    args = parser.parse_args(argv)
    commands = {"up": cmd_up, "down": cmd_down, "status": cmd_status, "restart-backend": cmd_restart_backend}
    return commands[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())

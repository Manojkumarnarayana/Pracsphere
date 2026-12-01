# Docker stack (PracWorkOS)

How the built Docker deployment works and how to operate it. Compose file: `docker-compose.yml`; port plan: `PORTS.md` at the repository root; secrets: git-ignored `.env.docker` (template `docker.env.example`).

## Services

| Service | Image / command | Published (127.0.0.1 only) | Notes |
| --- | --- | --- | --- |
| `postgres` | `postgres:17`, volume `pracworkos_postgres` | 6201 | Owner role `POSTGRES_USER` (superuser). |
| `redis` | `redis:7` | 6202 | Events and cache. |
| `migrate` | backend image: `alembic upgrade heads`, then `provision_runtime_role.py --if-configured`, then `replay_role_grants.py --if-needed` | - | One-shot; the API waits for it to finish successfully. |
| `api` | backend image, uvicorn on 8000 | - | Joins the external network `pracsphere` to reach `pracauth-api:8001`. Health: `/api/v1/health/live`. |
| `web` | Vite build behind unprivileged nginx on 8080 | 5210 | Proxies `/api/` to `api:8000`; `/healthz` for the container check. |
| `worker` (profile `workers`) | backend image: `scripts/worker_loop.py` | - | Optional; see below. Not started by a plain `up`. |

All services rotate their JSON logs (10 MB x 5 files) and run with `init: true`.

## Operating it

From the `pracworkos` folder (PowerShell), using `scripts/deployment/Docker-Stack.ps1`:

| Task | Command |
| --- | --- |
| Preflight (compose valid, secrets set, RLS switch, `pracsphere` network) | `.\scripts\deployment\Docker-Stack.ps1 check` |
| Build and start | `.\scripts\deployment\Docker-Stack.ps1 up` |
| Start with the background worker | `.\scripts\deployment\Docker-Stack.ps1 workers` |
| Status / logs | `... status`, `... logs -Service api -Tail 200` |
| Database backup (custom-format `pg_dump` to `backups\database\`) | `... backup` |
| Stop (data volume kept) | `... down` |

Restoring a dump: `docs/operations/11-database-backup-restore-runbook.md`. Rollback of the API connection role: set `PRACWORKOS_DB_CONNECT_AS_RUNTIME=false` in `.env.docker`, then `docker compose up -d api`.

## Role grants on a database built from empty

Most migrations grant their permission keys to the system roles by role key. Only `organization_owner` exists while the migrations run on an empty database; `organization_admin`, `organization_member`, `workspace_admin` and `workspace_member` are created by the API at startup, so those grants were skipped and every organization-level screen (Tasks, Jobs, Projects, Service, Reports, Settings, All Workspaces) answered 403 `PERMISSION_NOT_GRANTED` for anyone but the organization owner.

`scripts/replay_role_grants.py` creates the system roles and re-runs, in revision order, exactly the grant statements of the migrations (idempotent, adds only). The migrate job runs it with `--if-needed`, which does nothing unless `organization_admin` holds no module grants. To repair an existing stack by hand:

```powershell
docker compose exec api python scripts/replay_role_grants.py --dry-run   # report only
docker compose exec api python scripts/replay_role_grants.py
```

Run it once: it also restores a default grant an administrator later removed on purpose.

## Background worker

`scripts/worker_loop.py` runs, every `PRACWORKOS_WORKER_INTERVAL_SECONDS` (default 30, minimum 5) and per organization with the row-level-security tenant setting bound:

1. the event outbox (`process_event_outbox_all_tenants`),
2. notification deliveries (`process_notification_deliveries_all_tenants`),
3. scheduled workflow jobs (`process_scheduled_jobs_all_tenants`).

Each batch has its own transaction; a failing batch is logged and retried on the next pass. `PRACWORKOS_WORKER_BATCH_LIMIT` (default 100) caps rows per organization per batch. SIGTERM stops it after the current pass (`stop_grace_period: 30s`).

Deliberately not in the worker:

- Work automation: the API runs it in-process while `PRACWORKOS_AUTOMATION_INPROCESS=true` (the compose default). Run only one of the in-process loop and `work_automation_worker.py --loop` per database.
- `search_index_worker.py` and `api_async_job_worker.py`: they look for a session factory that `app.core.database` does not define and are not tenant-aware, so as the runtime role they would process nothing.
- INT-1 (`integration_stream_consumer.py`, `integration_reconcile.py`): not deployed as an accepted feature.

## Web server

`infra/nginx/pracworkos.conf` serves the build and proxies the API. Every location sends `X-Content-Type-Options`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy` and `Permissions-Policy` (from `infra/nginx/security-headers.inc`, copied to `/etc/nginx/snippets/` by `frontend/web/Dockerfile`). Dotfiles return 404. There is no `Content-Security-Policy` yet: add one only after testing against the antd inline styles.

## Implementation status

- Built and in use (per `ai-context/03-status-and-known-gaps.md`): postgres, redis, migrate, api, web, PracAuth sign-in over the `pracsphere` network.
- Added 2026-10-27 and **not yet run**: the `worker` service and `worker_loop.py`, log rotation and `init`, the nginx headers and dotfile rule, and `Docker-Stack.ps1`. They were written without Docker available; validate with `Docker-Stack.ps1 check`, `docker compose config`, a rebuild of `web`, and `docker compose --profile workers up -d worker` before relying on them.
- Enabling the worker starts processing the event outbox and notification deliveries for every organization; events queued earlier will be handled on its first pass.
- Not built: a production compose override (public hostname, HTTPS), automated scheduled backups, image publishing, monitoring (`infra/monitoring` is empty).

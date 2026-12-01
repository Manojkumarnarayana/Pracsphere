# Deployment

How PracROC is set up and run today, which configuration it reads, and the production deployment the platform still needs. This document is for developers setting up a workstation and for operators planning the first production environment. It separates what the repository actually provides from the target design, which is largely not built yet.

---

## Current implementation

### What the repository provides

| Artifact | Path | What it does |
| --- | --- | --- |
| Whole application stack | `docker-compose.yml` | Includes `docker-compose.dev.yml` and adds the `migrate` job, `api`, `connector`, `relay` and `web` containers. See [Docker deployment](#docker-deployment-whole-application) |
| Local dependency stack (dev) | `docker-compose.dev.yml` | PostgreSQL 16, Redis 7, MinIO with well-known development credentials, healthchecks, named volumes. Used for host development and referenced by `Makefile`, `Taskfile.yml`, `scripts/development/dev.*` and the root `README.md` |
| Production dependency stack | `docker-compose.prod.yml` | Same three services with `restart: unless-stopped`, no default credentials, Redis started with `--requirepass`. Dependencies only |
| Backend image | `backend/Dockerfile` | `python:3.13-slim`, built from the repository root, runtime requirements pinned by `backend/constraints.txt`, non-root user, `uvicorn app.main:app` on 8000 with proxy headers |
| Web image | `frontend/Dockerfile` | `pnpm build` in `node:24-alpine`, served by `nginxinc/nginx-unprivileged:1.29-alpine` on 8080 with `infrastructure/nginx/pracroc.conf` |
| Deploy scripts | `scripts/deployment/deploy.ps1`, `deploy.sh` | Back up the database, `docker compose up -d --build`, wait for `/api/v1/health/ready` |
| Combined backend runner | `scripts/runbackend.py` | `alembic upgrade head`, then `pytest` (skip with `--skip-tests`), then `uvicorn app.main:app --reload` |
| Make / Task shortcuts | `Makefile`, `Taskfile.yml` | `make dev` / `task dev` run `docker compose -f docker-compose.dev.yml up --build`; `make down` stops it |
| Bootstrap scripts | `backend/scripts/create_admin.py`, `create_tenant.py`, `seed_permissions.py` | First superuser, first organisation, PR-004 permission catalogue |

### Placeholders (no logic)

Verified with `wc -l` on 2026-10-03: none of the files below contains working logic. The shell and Python stubs under `scripts/` are two or three lines that only print a message; the workflows are 11-line stubs; the three `backend/scripts` placeholders are 7 lines that set up `sys.path` and hold a single comment.

- `scripts/setup/bootstrap.py`, `setup.ps1`, `setup.sh`
- `scripts/development/reset-db.py` (`dev.ps1` / `dev.sh` do run `docker compose -f docker-compose.dev.yml up --build`)
- `scripts/quality/lint.ps1`, `test.ps1`, `validate.ps1`
- `.github/workflows/backend-ci.yml`, `frontend-ci.yml`, `migrations.yml`, `release.yml`, `security.yml`, `tests.yml` — `workflow_dispatch` only, one `echo` step
- `infrastructure/{docker,kubernetes,minio,monitoring,postgres,redis,terraform}/` — `.gitkeep` only (`infrastructure/nginx/` holds the web server configuration)
- `backend/scripts/seed.py`, `import_forms.py`, `rebuild_compliance.py`
- `backend/app/workers/celery_app.py` and the `*_tasks.py` modules beside it (one comment line each). The integration relay is the only working background process

---

## Docker deployment (whole application)

`docker-compose.yml` runs the complete application on one machine. This is how https://pracroc.db2.in is served from the Windows host since 2026-10-16: the Cloudflare tunnel's origin for that hostname is `http://localhost:5110` (`PRACROC_WEB_PORT`, default 5110; earlier notes said 5191) (set in the Cloudflare dashboard; the tunnel is token-managed), and the web container is published there. It replaced the hand-started Vite, uvicorn and connector processes under `.runtime/supervise.ps1`.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/deployment/deploy.ps1   # backup, build, migrate, start, wait
# or, without the backup and the readiness wait:
docker compose up -d --build
```

| Container | Image | What it runs | Published |
| --- | --- | --- | --- |
| `postgres`, `redis`, `minio` | from `docker-compose.dev.yml` | dependencies, data on volumes `pracroc_pracroc_postgres`, `pracroc_pracroc_redis`, `pracroc_pracroc_minio` | loopback 5436, 6390, 9010/9011 |
| `migrate` | `pracroc/backend` | `alembic upgrade head`, then exits. `api`, `connector` and `relay` start only after it succeeds | no |
| `api` | `pracroc/backend` | `uvicorn app.main:app` on 8000 | no |
| `connector` | `pracroc/backend` | operational assistant connector (PR-061), `create_connector_app` on 8011 | no |
| `relay` | `pracroc/backend` | `scripts/run_integration_relay.py`, outbox to Redis stream `pracsphere:events:v1` (PR-065) | no |
| `scheduler` | `pracroc/backend` | `python -m app.workers.scheduler --loop`: automation rules, DSC expiry alerts, compliance reminders (safe with several replicas) | no |
| `web` | `pracroc/web` | nginx: the built SPA plus the proxy routes below | `127.0.0.1:${PRACROC_WEB_PORT:-5110}` |

**Routing in `web`** (`infrastructure/nginx/pracroc.conf`) reproduces `frontend/vite.config.ts`: `/api/v1/plugin`, `/mcp`, `/authorize`, `/token`, `/register`, `/revoke` and `/.well-known/oauth*` go to `connector`, the rest of `/api/v1` goes to `api`, and everything else is the hash-routed SPA. The Host header is passed through unchanged because the connector validates it against `PRACROC_PLUGIN_PUBLIC_URL`. Uploads up to 30 MB are accepted (the document cap is 25 MB).

**Client address.** nginx takes the visitor's address from `CF-Connecting-IP` when the request comes through the tunnel and forwards it as `X-Forwarded-For`; uvicorn runs with `--proxy-headers`, so login throttling and audit rows record the caller instead of the proxy. Only `web` is published, and only on loopback, so nothing else can supply those headers.

**Configuration.** Every backend container reads the git-ignored `.env` (`JWT_SECRET`, `PRACAI_URL` / `PRACAI_SERVICE_KEY` for AI answers through pracAI, `PII_ENCRYPTION_KEY`, mail settings). The connection settings (`DATABASE_URL`, `REDIS_URL`, `STORAGE_*`) are fixed in the compose file to the container names, whatever `.env` says for host development. `FRONTEND_BASE_URL` and `PRACROC_PLUGIN_PUBLIC_URL` default to `https://pracroc.db2.in` and can be overridden in `.env`; `PRACROC_WEB_PORT` moves the published port. Keep `JWT_SECRET` unchanged: without `PII_ENCRYPTION_KEY` the identity-number key is derived from it, and the connector refuses to start without a real value.

**Environment mode.** The live stack must run with `APP_ENV=production` (audit finding IDG-1-001, 2026-11-03): in a local mode the start-up refusal rules below are skipped, `/docs` and `/openapi.json` are served and HSTS is not sent. The database and MinIO passwords come from `PRACROC_POSTGRES_PASSWORD` and `PRACROC_MINIO_ROOT_PASSWORD` in `.env`; the compose files fall back to the development values only when they are unset, and production refuses those. To switch an existing stack (backup, new passwords, `ALTER USER`, recreate, health check): `cd D:\pracspherev3\pracROC; powershell -ExecutionPolicy Bypass -File scripts\deployment\switch-to-production.ps1` (`-Rollback` undoes it). Host-side tools that connect to 127.0.0.1:6101 then need the new password.

**Restart policy.** Application containers use `restart: on-failure`: Docker restarts them after a crash but does not start them when Docker itself starts. After a reboot run the deploy script or `docker compose up -d`.

**Operations.**

```powershell
docker compose ps                                  # state and health
docker compose logs -f api connector               # follow logs
docker compose exec api python scripts/create_admin.py --email you@example.com --name "Your Name" --password "<password>"
docker compose exec api python -m scripts.seed_permissions
docker compose stop                                # stop everything, keep data
```

Host development runs beside the stack: the Vite dev server keeps port 5190 and proxies to a host backend on 8010 and connector on 8011, which use the same containerised PostgreSQL on 5436. Changes made that way are not live on pracroc.db2.in until the stack is redeployed.

**Rollback.** Images are tagged `pracroc/backend:latest` and `pracroc/web:latest`. To return to an earlier source version, check it out and redeploy. The deploy script writes `.runtime/backups/pracroc-<timestamp>-pre-deploy.dump` before each deploy; restore one with `pg_restore` only when a migration has to be undone and its downgrade is not safe (see [restore.md](restore.md)).

---

## Local development setup

### 1. Dependencies

```bash
docker compose -f docker-compose.dev.yml up -d
```

| Service | Image | Host port (loopback only) | Credentials |
| --- | --- | --- | --- |
| PostgreSQL | `postgres:16` | `127.0.0.1:5436` → 5432 | db/user/password `pracroc` |
| Redis | `redis:7-alpine` | `127.0.0.1:6390` → 6379 | none |
| MinIO API | `bitnamilegacy/minio:latest` | `127.0.0.1:9010` → 9000 | `minio` / `minio123` |
| MinIO console | same | `127.0.0.1:9011` → 9001 | same |

Named volumes `pracroc_postgres`, `pracroc_redis` and `pracroc_minio` (Docker names `pracroc_pracroc_*`) hold the data. Redis keeps its snapshots on the volume because it carries the integration event stream. This is the same PostgreSQL the Docker deployment uses.

### 2. Environment file

```bash
cp .env.example .env
```

`Settings` in `backend/app/core/config.py` reads `env_file="../.env"`, resolved against the working directory. Run the backend from `backend/` so that the repository-root `.env` is found; otherwise the built-in defaults apply.

### 3. Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8010
```

The frontend API client (`frontend/src/api/client.ts`) defaults to `http://127.0.0.1:8010` unless `VITE_API_BASE_URL` is set. `python scripts/runbackend.py` (from the repository root) prefers `backend/.venv` and starts uvicorn on its default port 8000, so set `VITE_API_BASE_URL=http://127.0.0.1:8000` when using it. It also runs the full test suite before starting unless `--skip-tests` is passed.

Alembic: `backend/alembic.ini` sets `script_location = migrations`; `backend/migrations/env.py` overrides `sqlalchemy.url` with `settings.database_url`. The chain runs `0002_authentication` … `0051_release_acceptance`, then nine parallel `0052_*` revisions that `0053_mockscreen_merge` merges back into one head (read from the files; `alembic heads` was not executed in this review).

### 4. First administrator and organisation

```bash
.venv/Scripts/python scripts/create_admin.py --email you@example.com --name "Your Name" --password "<password>"
.venv/Scripts/python scripts/create_tenant.py --user-email you@example.com --name "Your Firm" --slug your-firm
```

- `create_admin.py` (`--email`, `--name`, `--password`, all required) creates an active user with `is_superuser=True`; exits with `User already exists` if the lower-cased email exists.
- `create_tenant.py` (`--user-email`, `--name`, `--slug`, all required) creates an active tenant and an active `owner` membership for that user; exits on unknown user or duplicate slug.
- `seed_permissions.py` takes no arguments and upserts seven `access.*` / `teams.*` permission codes. Unlike the other two scripts it does not add `backend/` to `sys.path`, so run it as a module from `backend/` (`.venv/Scripts/python -m scripts.seed_permissions`); invoked as `python scripts/seed_permissions.py` the `app` package is not importable.

Passing a password on the command line leaves it in shell history; use a throwaway value locally and rotate it.

### 5. Frontend

```bash
cd frontend
pnpm install
pnpm dev      # Vite dev server on port 5190 (frontend/vite.config.ts)
```

---

## Environment variables

From `.env.example` and `backend/app/core/config.py` (pydantic-settings maps upper-case names to fields).

| Variable | Default in `config.py` | In `.env.example` | Notes |
| --- | --- | --- | --- |
| `APP_NAME` | `PracROC` | yes | |
| `APP_ENV` | `development` | `development` | `development`, `dev`, `local`, `test`, `testing` are local; anything else triggers the refusal rules |
| `DEBUG` | `false` | `false` | must be false outside local |
| `API_PREFIX` | `/api/v1` | no | |
| `LOG_LEVEL` | `INFO` | no | |
| `LOG_FORMAT` | `json` | no | `json` or `text` |
| `DATABASE_URL` | `postgresql+psycopg://pracroc:pracroc@127.0.0.1:5436/pracroc` | same | |
| `REDIS_URL` | `redis://localhost:6390/0` | same | only used by health probes today |
| `STORAGE_ENDPOINT` | `http://127.0.0.1:9010` | same | S3-compatible endpoint for document files |
| `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY` | `minio` / `minio123` | same | |
| `STORAGE_BUCKET` | `pracroc` | same | created on first upload if missing |
| `JWT_SECRET` | `change-me-dev-only-jwt-secret-min-32-bytes` | placeholder | |
| `JWT_ALGORITHM` | `HS256` | `HS256` | `HS256`, `HS384` or `HS512` in every environment |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` / `PASSWORD_RESET_MINUTES` | 15 / 30 / 30 | yes | |
| `CORS_ORIGINS` | localhost and 127.0.0.1 on 5173, 5190, 5191 | 5190 only | JSON list |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_IP_MAX_ATTEMPTS`, `LOGIN_ATTEMPT_WINDOW_SECONDS` | 5, 50, 900 | no | |
| `PASSWORD_RESET_MAX_REQUESTS`, `PASSWORD_RESET_WINDOW_SECONDS` | 5, 900 | no | |
| `AUTH_MODE` | `local` | `local` | `local` or `pracauth`. Leave `local` until users are imported into PracAuth; see [Authentication](../security/authentication.md) "PracAuth mode" |
| `PRACAUTH_URL`, `PRACAUTH_TENANT` | empty | commented | required when `AUTH_MODE=pracauth` |
| `PRACAUTH_TENANT_ID` | empty | commented | required when `AUTH_MODE=pracauth` outside local environments (the API refuses to start without it, E2E audit 1 J10 D-J10-01): without it tokens of every PracAuth tenant are accepted |
| `PRACAUTH_ISSUER`, `PRACAUTH_ADMIN_KEY`, `PRACAUTH_STRICT` | empty / empty / `false` | commented | optional; `PRACAUTH_ADMIN_KEY` is a secret, keep it in `.env` only |

### Start-up refusal rules

`Settings._validate_security_settings` always rejects a `JWT_ALGORITHM` outside the HS allow-list. Outside local environments it raises (the process does not start) when any of these hold, listing every problem in one message:

- `JWT_SECRET` is one of the two known placeholders or shorter than 32 characters
- `DATABASE_URL` contains `pracroc:pracroc@`
- `STORAGE_SECRET_KEY` equals `minio123`
- `DEBUG` is true
- `CORS_ORIGINS` contains `*`

Outside local environments `/docs`, `/redoc` and `/openapi.json` are disabled and HSTS is sent (`backend/app/main.py`). See root [SECURITY.md](../../SECURITY.md#configuration).

---

## Production compose requirements

`docker-compose.prod.yml` uses `${VAR:?message}` so `docker compose` refuses to start without `POSTGRES_USER`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD` (`POSTGRES_DB` defaults to `pracroc`). Ports stay on `127.0.0.1`. Consequences for the backend's own environment:

- `DATABASE_URL` must carry the production user and password.
- `REDIS_URL` must include the password (`redis://:<password>@host:6390/0`) once Redis is actually used; the current TCP probe does not authenticate.
- `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY` must match the MinIO root (or, better, a scoped) credential.

The compose file covers dependencies only; it does not run the API, a worker, the frontend or a reverse proxy.

---

## Target production deployment (not yet built)

| Area | Target | Status |
| --- | --- | --- |
| API container | `backend/Dockerfile` image run by an orchestrator or compose service, several uvicorn workers, non-root user | Partly built — non-root image with a compose healthcheck; still one uvicorn process |
| Frontend | `pnpm build` output served as static files by the reverse proxy | Built for one host — `frontend/Dockerfile`, same-origin API calls, so `VITE_API_BASE_URL` stays unset |
| Workers | Celery (in `requirements.txt`) for reminders, reports, integrations | Planned — the Celery modules are placeholders; the integration relay runs as its own container |
| Reverse proxy and TLS | TLS termination, HTTP→HTTPS redirect, request size limit at least 25 MB (document upload cap `MAX_UPLOAD_BYTES`) | Built for one host — nginx in the `web` container (30 MB limit); TLS is terminated by Cloudflare in front of the tunnel |
| Client IP | run uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy>`; login throttling keys on `request.client.host` and would otherwise see only the proxy address | Built — nginx forwards `CF-Connecting-IP` as `X-Forwarded-For`, uvicorn trusts it (only nginx can reach the API) |
| Migrations | `alembic upgrade head` as a one-off release step before new app containers start, never at container start in every replica | Built — the `migrate` compose job; `scripts/runbackend.py` remains a development tool |
| Secrets | from a secret manager or orchestrator secrets, never committed; rotation procedure for `JWT_SECRET` (rotation invalidates all tokens) | Planned |
| CI/CD | build, test, audit gate (`scripts/audit/final_release_gate.py`), image publish | Planned — workflows are placeholders |
| Rollback | redeploy previous image tag; schema rollback by `alembic downgrade` only when the downgrade is verified safe, otherwise restore (see [restore.md](restore.md)) | Planned |
| Rate limiting at scale | move `backend/app/core/rate_limit.py` counters to Redis before running more than one worker | Planned |

### Release sequence (proposal)

```text
1. Backup database and object storage; record references (backups.md)
2. Build and tag images; run tests and the final release gate
3. Run alembic upgrade head once against production
4. Roll out API containers; wait for GET /api/v1/health/ready = 200 on each
5. Publish frontend static build
6. Smoke test; record evidence in the production readiness module (PR-050)
7. On failure: roll back image; restore data only if the migration was destructive
```

---

## Gaps

1. The Docker deployment is a single-host stack on development credentials. There is no production variant of the application containers (`docker-compose.prod.yml` still covers dependencies only) and no image registry or version tags.
2. Setup and quality scripts and all CI workflows are placeholders.
3. `infrastructure/` holds only the nginx configuration.
4. No documented secret management or `JWT_SECRET` rotation procedure.
5. Login throttling is per process (in memory), so it resets when the API container restarts.
6. MinIO has no healthcheck; `api` waits only for its container to start.

## Related

- [health-checks.md](health-checks.md), [observability.md](observability.md), [backups.md](backups.md), [restore.md](restore.md), [runbooks.md](runbooks.md)
- [../../specs/PR-001-foundation/README.md](../../specs/PR-001-foundation/README.md)
- [../../specs/PR-050-production-readiness/README.md](../../specs/PR-050-production-readiness/README.md)
- [../../specs/PR-060-final-release-gate/README.md](../../specs/PR-060-final-release-gate/README.md)
- [../../SECURITY.md](../../SECURITY.md), [../../README.MD](../../README.MD)

_Last reviewed: 2026-10-16 (Docker deployment added and run on the Windows host)._

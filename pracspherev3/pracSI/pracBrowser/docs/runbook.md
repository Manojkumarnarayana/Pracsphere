# Runbook

Operations for the headless job service (first slice, 2026-10-30). The planned desktop browser has no runbook yet.

## Health
- `GET /api/health`: `status`, `db`, `worker_alive` (the worker's 127.0.0.1:8382/health answers), `queue_depth`,
  `waiting_for_human`, `playbooks_stale` (newest fetch > 24 h), `outbox_backlog`, `webhooks_pending`,
  `chromium_available`. Worker detail: `GET http://127.0.0.1:8382/health` (jobs run, busy slots, open live views).

## Common issues
| Symptom | Likely cause | Action |
|---|---|---|
| Jobs stay `queued` | worker not running, or another job on the same session is waiting for a human | start the worker; open the waiting job and finish or cancel it |
| Many jobs `waiting_for_human` with `session_expired` | portal session timed out | Sessions > Re-sign in; the jobs continue |
| `Executable doesn't exist ... chromium` / `chromium_available: false` | no Playwright Chromium installed | set `CHROMIUM_EXECUTABLE` to an installed build, or install one yourself (docs/setup.md) |
| Live view says the page is not open | wait time passed (browser closed), or `WORKER_INTERNAL_KEY` / `WORKER_URL` differ between API and worker | press Continue (restarts from the last completed step); check both env values |
| `database is locked` (SQLite dev) | an old build without WAL | use the current `database.py`; production uses PostgreSQL |
| Worker crashes with `/dev/shm` errors in Docker | shared memory too small | keep `shm_size: 1gb` on the worker |
| Every job fails at one step | portal page changed | check the step screenshot; ask for a new playbook version in pracAgentChromeEX; refresh playbooks |
| `playbooks_stale` | pracAgentChromeEX unreachable or key wrong | check `PLAYBOOKS_URL` / `PLAYBOOKS_SERVICE_KEY` |
| Caller never gets results | no integration for the caller's app key, or webhook failing | Settings > Webhook targets; inspect `webhook_deliveries.last_error`; deliveries are retried with the same `event_id` |
| 403 `app_access_denied` | missing grant | grant `app:pracbrowser:<level>` in PracAuth |
| A portal blocks or warns the account | pacing too fast or too many jobs | raise `ACTION_DELAY_*`, lower jobs per hour, pause schedules; never add evasion |

## Operations
- Migrations: `docker compose run --rm migrate` (or `alembic upgrade head`). Forward-only.
- Revoke all sessions of a person who leaves: Sessions > filter by owner > Revoke (admin). Also ask them to log out on
  the portal.
- Rotate the session key: add the new key first in `SESSION_KEYS`, restart, run
  `python -m app.services.crypto reencrypt` (also rotates STORAGE_KEYS files), then remove the old key.
- Orphan Chromium after a crash (Windows dev): find the `chrome-headless-shell` processes whose parent chain is this
  worker's PID and stop those by PID; other apps may run Chromium too, so never stop them by name.
- Backups: nightly `pg_dump` of `pracbrowser` and a copy of `STORAGE_DIR`; `SESSION_KEYS` stored separately.
- Do not install Windows services or scheduled tasks for local runs.

## Required setting: PRACAUTH_TENANT_ID (prod1 PR-01)

The API refuses to start outside `APP_ENV=local|test` when `PRACAUTH_TENANT_ID` is empty (the message says so).
Set it in `.env.docker` to the firm's PracAuth tenant id before deploying. Local runs and tests set `APP_ENV=local` or `test`.

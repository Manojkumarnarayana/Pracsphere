# Runbook

Status: Docker stack and `D:\pracspherev3\deploy-pracsivault.ps1` exist; first deployment not yet run (see
`ai-context/03-status-and-known-gaps.md`). Listed in master-refresh and the PracDevOps catalog.

## Health
- `GET /api/health` (no sign-in): `{status, app_key, version, db, auth_mode, sign_in_origin, outbox_stuck}`.
  `status` is `degraded` when the database is unreachable or migrations are not applied. `outbox_stuck` counts events
  that failed 10 or more times.
- Docker: `http://127.0.0.1:5340/api/health`; local: `http://127.0.0.1:8340/api/health`.

## First deployment (once)
```powershell
cd D:\pracspherev3; powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracsivault.ps1
```
Creates `.env.docker` (DB password, a new `VAULT_KEYS`, service keys), builds and starts the stack, and writes
`service-keys-ONCE.txt`. Then: back up `VAULT_KEYS` off the machine; restart PracAuth; grant access with
`cd D:\pracspherev3\PracAuth; python scripts\govern.py grant <email> pracsivault admin`; add the Cloudflare route
`sivault.db2.in` to `127.0.0.1:5340`; register the manifest in PracHub and set `HUB_SERVICE_KEY`; paste each service
key into the app the file names and delete the file. Re-running is safe: an existing `.env.docker` and the database
volume are kept.

## Common issues
| Symptom | Likely cause | Action |
|---|---|---|
| 500 / "VAULT_KEYS is not set" or "cannot unwrap item key" | key missing, wrong, or an old key removed too early | restore the backed-up `VAULT_KEYS` line; never remove a key before `rotate` has run |
| 403 `app_access_denied` | no grant | `govern.py grant <email> pracsivault <level>` in PracAuth |
| Person can open the app but not see an item | no item grant (by design) | the owner or an admin shares the item |
| Sign-in loops back | return origin not allowed | PracAuth `ALLOWED_RETURN_ORIGINS`, restart PracAuth |
| PracAgent request stays `pending_approval` | sensitive action | another person approves in Approvals |
| Executor gets 404 on redeem | lease expired (10 min), already used, or access revoked | ask PracAgent to request again |
| `outbox_stuck` > 0 | PracHub down or `HUB_SERVICE_KEY` wrong | fix, then the worker retries |
| 503 after PracAuth outage of over 30 min | live re-check grace ended | bring PracAuth back |

## Operations
- Migrations: `docker compose run --rm migrate` (runs `alembic upgrade head` on start too). Forward only.
- Master key rotation: put a new key (`python -m app.crypto newkey`) first in `VAULT_KEYS`, restart api and worker,
  run `python -m app.crypto rotate` in the api container, then remove the old key and back up the new line.
- Leaver: People > Remove access (`POST /api/people/{uid}/offboard`), then change the passwords flagged for rotation.
  Also remove the person's grant in PracAuth.
- Backups: `pg_dump` of `pracsivault` into `D:\pracsphere-backups`; keep `VAULT_KEYS` apart from those backups.
- Restart: `cd D:\pracspherev3\pracSI\PracSIVault; docker compose --env-file .env.docker restart api worker web`.
- Never edit ciphertext or run ad-hoc SQL on production; never paste a secret into a ticket, chat or log.

## Required setting: PRACAUTH_TENANT_ID (prod1 PR-01)

The API refuses to start outside `APP_ENV=local|test` when `PRACAUTH_TENANT_ID` is empty (the message says so).
Set it in `.env.docker` to the firm's PracAuth tenant id before deploying. Local runs and tests set `APP_ENV=local` or `test`.

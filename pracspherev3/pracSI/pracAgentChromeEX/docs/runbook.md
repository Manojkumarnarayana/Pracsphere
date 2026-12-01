# Runbook

Status: scaffold. Items marked *(planned)* describe the intended operation.

## Health
- `GET /api/health` returns status, DB check, outbox backlog and version (built, from `_apptemplate`).
- *(planned)* status `degraded` when the outbox backlog is older than 60 minutes or a source connection test fails.

## Common issues (planned behaviour)
| Symptom | Likely cause | Action |
|---|---|---|
| Side panel: "This tab: not a supported portal" on a portal page | tab opened before the extension was loaded/reloaded | reload the portal tab |
| Side panel: "Extension out of date" | backend `min_extension_version` raised | load the new `dist` (reload on `chrome://extensions`) |
| Step fails `portal_changed` | the portal changed its page | do the step by hand ("done by hand"), report it; an admin updates the playbook selectors as a new version |
| Step fails `selector_not_found` once | slow page | Retry; pacing/timeouts are in the playbook |
| Step fails `vault_unavailable` | pracAI down or key wrong | check `PRACAI_URL`, `PRACAI_SERVICE_KEY`; fill PII fields by hand and mark done |
| Step fails `source_unavailable` | PracROC/PracGST down or credentials wrong | Portals & permissions -> Connections -> Test |
| Run stuck at `waiting_for_human` | the person has not confirmed, or `verify` failed | the side panel shows the reason; finish the step on the portal and click Continue, or mark done by hand |
| 409 `portal_busy` | another run on that portal is open for the user | finish or abandon it |
| Webhook "failed" in Run detail | calling app down or key wrong | fix, then Retry delivery |
| 403 `app_access_denied` | no PracAuth grant | grant `app:pracagent:<level>` (via PracHub entitlements) |
| CORS error from the extension | extension id not in `CORS_ORIGINS` | pin the id (docs/setup.md) and add it |

## Operations
- Migrations: `docker compose run --rm migrate` or `alembic upgrade head`. Forward-only.
- Revoke a user's extension sessions: console -> Portals & permissions -> Extension sessions *(planned)*.
- Disable a portal for the tenant when it misbehaves (runs on it are then refused) *(planned)*.
- Backups: nightly `pg_dump` of `pracagent`, 30-day retention; artifact storage folder with the same schedule.
- Restart: `docker compose restart api web`. No Windows services, autostart or scheduled tasks for local runs.

## What the extension will never do
Solve or read captchas, read OTPs, sign with a DSC, click final submit or pay, store passwords, or run on a host not in
its manifest. If a playbook seems to need any of these, the playbook is wrong: make the step `human`.

## Required setting: PRACAUTH_TENANT_ID (prod1 PR-01)

The API refuses to start outside `APP_ENV=local|test` when `PRACAUTH_TENANT_ID` is empty (the message says so).
Set it in `.env.docker` to the firm's PracAuth tenant id before deploying. Local runs and tests set `APP_ENV=local` or `test`.

# Runbook
- **Stop one agent now**: Connections > Revoke (also ends its PracAuth session). Admins see everyone's with "Everyone's".
- **Stop all agents for one app**: Apps > Enabled off. **Make an app read only**: Apps > Writes off.
- **Lower what agents may receive from an app**: Apps > Ceiling.
- **Person leaves**: remove their `app:pracmcp` grant in PracAuth; their connections stop on the next call.
- **Rotate ENCRYPTION_KEYS**: put the new key first, keep the old one, `python -m app.crypto rotate`, then drop the old.
- **An app shows "Check failed"**: Apps > Check shows the error; most often the app is down or not yet on a
  version with `/api/mcp`.
- **Investigate**: Call log, filter by app and outcome; each row has the person, the connection and the error code.

## Required setting: PRACAUTH_TENANT_ID (prod1 PR-01)

The API refuses to start outside `APP_ENV=local|test` when `PRACAUTH_TENANT_ID` is empty (the message says so).
Set it in `.env.docker` to the firm's PracAuth tenant id before deploying. Local runs and tests set `APP_ENV=local` or `test`.

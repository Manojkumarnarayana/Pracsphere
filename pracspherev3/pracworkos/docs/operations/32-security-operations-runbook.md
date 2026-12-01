# Security Operations Runbook

## Startup configuration

Production must configure:

```text
APP_ENV=production
SECURITY_AUDIT_HASH_KEY=<strong-secret>
SECURITY_TRUSTED_ORIGINS=https://...
CORS_ALLOWED_ORIGINS=https://...
CORS_ALLOW_CREDENTIALS=true
```

Optional separate integrity key:

```text
SECURITY_AUDIT_INTEGRITY_KEY=<strong-separate-secret>
```

Never print these values into CI logs.

## Security validation

Repository:

```powershell
cd backend
python scripts/scan_secrets.py --repo-root ..
python scripts/check_migration_safety.py
```

Database/runtime:

```powershell
python scripts/security_access_audit.py
python scripts/verify_security_audit_integrity.py
```

## Secret finding

If a scanner finds a likely live credential:

1. do not paste it into tickets/chat/logs,
2. identify the provider,
3. revoke/rotate it,
4. update deployed secret storage,
5. remove it from tracked source,
6. assess repository history,
7. inspect provider/application audit logs,
8. document the incident without reproducing the secret.

## Audit integrity failure

If integrity verification fails:

1. preserve database/storage snapshots,
2. restrict administrative write access,
3. identify affected event IDs/time range,
4. compare backups/replicas,
5. inspect DB/admin credentials and activity,
6. rotate compromised credentials if indicated,
7. do not modify the suspect events,
8. preserve investigation evidence.

## Rate-limit spikes

Review:

- route bucket
- denial volume
- reverse-proxy logs
- authentication failures
- source hashes/patterns
- Redis availability

Do not increase limits solely to remove 429 responses during suspicious traffic.

## CSRF failures

Review:

- browser Origin
- trusted-origin configuration
- CSRF cookie/header presence
- refresh endpoint exemption
- reverse-proxy scheme/host forwarding

Do not disable CSRF globally as a troubleshooting shortcut.

## CORS

A credentialed production API must use explicit origins.

Do not configure:

```text
CORS_ALLOWED_ORIGINS=*
CORS_ALLOW_CREDENTIALS=true
```

## Security audit storage growth

Audit records are intentionally not automatically purged by PW-029.

Retention requirements vary by security/legal/compliance need.

Before implementing purge:

- define retention policy,
- define legal-hold exceptions,
- define export/archive requirements,
- verify incident-investigation needs,
- implement an owner-controlled policy,
- test restore/access to archived audit evidence.

## Session/access review

Run:

```powershell
python scripts/security_access_audit.py
```

Investigate:

- missing critical permissions,
- unexpected session/device growth,
- missing append-only trigger,
- sharp denied/failure event increases,
- unprocessed privacy requests.

## Incident severity

Use your organization’s incident-response process.

PW-029 provides evidence/control foundations; it does not assign legal breach-notification obligations automatically.

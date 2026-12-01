# Restore

Step-by-step procedure for restoring PracROC from backup and for the periodic restore test that proves backups are usable. Written for the operator carrying out a restore and for the reviewer signing off restore readiness. **No restore has been evidenced in the repository**: the production sign-off item "Restore test completed in isolated environment" in `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` is unticked, and the team runbook states that restore readiness must not be marked PASS without a completed restore test. No restore tooling exists; the commands below are standard PostgreSQL / S3 tooling and the repository's own probes and scripts.

---

## Current implementation

| Item | Status |
| --- | --- |
| Restore scripts | None. `scripts/development/reset-db.py` is a placeholder that prints `Reset database` |
| Migration tooling | Alembic: `backend/alembic.ini`, `backend/migrations/env.py` (uses `settings.database_url`); expected single head `0053_mockscreen_merge`, which merges nine `0052_*` branches (read from the files; not executed) |
| Readiness probe | `GET /api/v1/health/ready` runs `SELECT 1`; 200 `ready` or 503 `not_ready` ([health-checks.md](health-checks.md)) |
| Dependency view | `GET /api/v1/settings/system-health` (tenant member) probes database, Redis TCP and storage TCP |
| File integrity data | `document_versions.checksum` (SHA-256 for files uploaded through `/documents/upload` and `/documents/{document_id}/versions/upload`); `storage_key` on `documents` and `document_versions` |
| Evidence register | `production_readiness_evidence` via `POST /api/v1/production-readiness/assessments/{assessment_id}/evidence` |

---

## Restore test (isolated environment)

Run at least before go-live and then on the cadence set in [disaster-recovery.md](disaster-recovery.md).

### Preconditions

- An environment with no network path to production and no outbound email/MCA/AI credentials (none are integrated today, but configure the target as if they were).
- Its own database, object store and secrets. **Never** point a test restore at production storage or reuse production `JWT_SECRET`.
- `APP_ENV` set to a non-local value such as `restore-test` so the start-up refusal rules in `backend/app/core/config.py` apply, with non-default credentials.
- Backup references chosen and written down before starting.

### Procedure

```bash
# 1. Provision empty dependencies (example using the production compose file with test credentials)
POSTGRES_USER=... POSTGRES_PASSWORD=... REDIS_PASSWORD=... MINIO_ROOT_USER=... MINIO_ROOT_PASSWORD=... \
  docker compose -f docker-compose.prod.yml up -d

# 2. Restore the database
#    Logical dump:
pg_restore --no-owner --dbname "postgresql://<user>:<pw>@127.0.0.1:5436/pracroc" pracroc-<timestamp>.dump
#    Or physical base backup + WAL replay to a recovery target time (PITR), per PostgreSQL documentation.

# 3. Restore object storage to the matching point in time
mc alias set target http://127.0.0.1:9010 <user> <pw>
mc mirror <backup-alias>/<bucket> target/pracroc

# 4. Configure the backend environment (.env next to the repo root, or real env vars)
#    DATABASE_URL, STORAGE_*, JWT_SECRET (new value), CORS_ORIGINS, APP_ENV=restore-test

# 5. Check the migration state BEFORE upgrading
cd backend
.venv/bin/python -m alembic current
.venv/bin/python -m alembic heads

# 6. Only if current is behind heads and the target release expects it:
.venv/bin/python -m alembic upgrade head

# 7. Start the API and probe it
.venv/bin/python -m uvicorn app.main:app --port 8000
curl -i http://127.0.0.1:8000/api/v1/health/live
curl -i http://127.0.0.1:8000/api/v1/health/ready
```

Do not run `scripts/runbackend.py` on a restored copy: it runs `alembic upgrade head` and the whole pytest suite against the configured database before starting.

---

## Post-restore validation

| # | Check | How | Pass condition |
| --- | --- | --- | --- |
| 1 | Migration revision | `alembic current` and `alembic heads` | `current` equals the revision recorded with the backup; after any upgrade it equals the single head |
| 2 | Readiness | `GET /api/v1/health/ready` | `200 {"status": "ready", ..., "checks": {"database": "ok"}}` |
| 3 | Dependencies | `GET /api/v1/settings/system-health` with a valid token and `X-Tenant-ID` | `DATABASE`, `REDIS`, `STORAGE` components `HEALTHY` |
| 4 | Authentication | `POST /api/v1/auth/login` with a known test account | Token pair returned (existing tokens from production are invalid because `JWT_SECRET` changed) |
| 5 | Row counts | Compare counts of key tables (`tenants`, `users`, `tenant_memberships`, `entities`, `documents`, `document_versions`, `security_audit_events`) with figures captured at backup time | Equal, or explained by the recovery point |
| 6 | Tenant isolation spot check | Log in as a member of tenant A; request a known record of tenant B with `X-Tenant-ID` of A; then send `X-Tenant-ID` of B | Record of B not returned with A's header (404/empty); B's header → 403 for a non-member |
| 7 | Document integrity | For a sample of `document_versions` rows with a `storage_key`, download via `GET /api/v1/documents/{document_id}/download` (or fetch the object directly) and compute SHA-256 | Object exists and hash equals `checksum`; a missing object returns `404 The stored file is missing` and is a failure |
| 8 | Smoke test | Walk the core screens: dashboard, clients, entities, a filing record, a register | Pages load data; no 5xx in logs (search by `request_id`) |
| 9 | Audit and history | Latest `*_history` and `security_audit_events` rows are present up to the recovery point | Timestamps consistent with the recovery point |

Note for check 7: `POST /api/v1/documents/{document_id}/versions` (JSON body) accepts a client-supplied `storage_key` and `checksum` without storing a file, so a mismatch on such a row may reflect the original data rather than restore damage. Record which kind of row was sampled.

---

## Production restore

Follow the same steps against the production target only within a declared disaster-recovery event ([disaster-recovery.md](disaster-recovery.md), [../runbooks/DISASTER_RECOVERY.md](../runbooks/DISASTER_RECOVERY.md)): freeze writes first, restore to a fresh database rather than over the damaged one where possible, keep the damaged instance for investigation, and obtain operations approval before reopening traffic.

---

## Evidence template

```text
Restore test record
-------------------
Date / start-end (UTC):
Operator:
Source backup reference(s):   database:            storage:
Backup timestamp / recovery target:
Target environment:
alembic current (before):           alembic heads:
alembic current (after):
Readiness probe result:
System-health result:
Row-count comparison:          (attach table)
Tenant isolation spot check:   tenants used:        result:
Document integrity sample:     n checked:   n matched:   n missing:
Smoke test result:
Elapsed time to ready:         (input to RTO)
Data loss window observed:     (input to RPO)
Issues and remediation:
Decision: PASS / FAIL           Reviewer:
Test copy destroyed on:
```

Store the record as a `production_readiness_evidence` row (`evidence_type` such as `RESTORE_TEST`) on the current assessment, with the archive checksum in `checksum_reference`.

---

## Gaps

1. No restore has been performed or evidenced.
2. No restore automation or row-count/integrity verification script exists.
3. There is no maintenance or read-only mode to freeze writes (PR-059 low finding `MAINTENANCE_MODE`).
4. The readiness probe does not check the migration head or storage, so a passing probe alone does not validate a restore.

## Related

- [../runbooks/BACKUP_RESTORE.md](../runbooks/BACKUP_RESTORE.md), [../runbooks/DISASTER_RECOVERY.md](../runbooks/DISASTER_RECOVERY.md)
- [backups.md](backups.md), [disaster-recovery.md](disaster-recovery.md), [health-checks.md](health-checks.md), [runbooks.md](runbooks.md)
- [../../specs/PR-059-resilience-backup-dr/README.md](../../specs/PR-059-resilience-backup-dr/README.md)
- [../../specs/PR-003-tenancy/README.md](../../specs/PR-003-tenancy/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

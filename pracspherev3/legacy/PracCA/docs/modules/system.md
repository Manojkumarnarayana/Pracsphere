# System APIs

**Status:** Implemented

### 5.13 System APIs (`/api/system/*`) — 20 routes

Base file: `internal/system/routes.go` — **localhost-only** unless `SYSTEM_ALLOW_REMOTE=true`

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/api/system/health` | Health |
| GET | `/api/system/status` | Status |
| GET | `/api/system/metrics` | OS metrics (CPU, memory, disk) |
| GET | `/api/system/metrics/history` | Persisted metrics history (`from`, `to`, `interval`) |
| GET | `/api/system/logs` | Tail log files |
| GET | `/api/system/logs/files` | List log files |
| GET | `/api/system/logs/download` | Download log file |
| DELETE | `/api/system/logs/old` | Prune old logs |
| GET | `/api/system/audit-trail` | System audit trail |
| GET/POST | `/api/system/database/*` | Migrations, backup, restore, tables (legacy paths; prefer `/backups` below) |
| GET/POST/PUT/DELETE | `/api/system/backups`, `/backup-schedules`, `/backup-retention` | Enterprise disaster recovery — see below |
| GET/POST | `/api/system/license/*` | License activate/deactivate/import/features (`LICENSE_HMAC_SECRET` required for activation) |

**License activation (July 2026):** Keys are `base64url(payload).hmac_sha256_hex` signed with `LICENSE_HMAC_SECRET` (set in `backend/.env`). The raw key is **never stored** — only `license_key_hash` in `system_licenses`. Dev key generator: `go run ./cmd/genlicense` from `backend/`. UI: `/system/license` (`SystemLicensePage.tsx`) shows active license metadata (company, plan, expiry, modules) — not the key string after activation. Cockpit parallel: `cockpit/src/pages/LicensePage.tsx`.
| POST | `/api/system/users/bootstrap-admin` | Bootstrap first admin |

**Status:** Implemented. Metrics history sampled by scheduler in `cmd/api/main.go` (`SYSTEM_METRICS_SAMPLE_MINUTES`, retention via `SYSTEM_METRICS_RETENTION_DAYS`).

#### Enterprise disaster recovery (backup / restore)

**Status:** **Implemented** — migration `107_system_backup_enterprise.sql`; UI at `/system/backups` and health pre-check at `/system/database`. Verified: `go build ./...`, `go test ./internal/system/...`, `pnpm typecheck`.

**Security:** All backup/restore/download/delete routes use `adminProtect` — **localhost-only** (unless `SYSTEM_ALLOW_REMOTE=true`), **JWT required**, **cockpit/system admin** required when admins exist. Backup files served only via authenticated `GET .../backups/{id}/download` (never public static). Database credentials are never returned in API responses. Restore requires typing `RESTORE DATABASE` or the actual database name.

| Method | Route | Purpose |
|--------|-------|---------|
| GET/POST | `/api/system/backups` | List backup history / create manual backup (**reason required**) |
| GET | `/api/system/backups/{id}` | Job detail |
| GET | `/api/system/backups/{id}/download` | Download `.sql`/`.dump` file (admin + JWT) |
| POST | `/api/system/backups/{id}/restore` | Restore with `confirmation_phrase` |
| DELETE | `/api/system/backups/{id}` | Delete backup file + job record |
| GET/POST | `/api/system/backup-schedules` | List / create schedules (daily/weekly UTC) |
| PUT/DELETE | `/api/system/backup-schedules/{id}` | Update / delete schedule |
| GET/PUT | `/api/system/backup-retention` | Max backups, retention days, auto-prune |

**Tables (`107`):** `system_backup_jobs` (history, reason, status, restore_log), `system_backup_schedules` (cron-like daily/weekly), `system_backup_retention` (singleton policy).

**Scheduler:** `system.StartBackupScheduler` in `cmd/api/main.go` — hourly poll of due schedules; auto-prune when retention enabled.

**Execution:** `pg_dump` → `BACKUP_DIR`; restore via `psql`/`pg_restore`. Orphan files on disk are synced into job history on list.

**Audit (`audit_logs`, module `system`):** manual backup/restore/download/delete, schedule CRUD, retention updates, scheduled backup runs, auto-prune deletes. View at `/audit-logs/system-events` or `GET /api/system/audit-trail`.

**Frontend:** `SystemBackupsPage` (`/system/backups`) — history table, manual backup (required reason), schedule modal, retention form, 3-step restore wizard (health gate → confirmation phrase → result log). `SystemDatabasePage` (`/system/database`) — connection/migrations + health pre-check link to DR panel. API client: `frontend/src/api/system.ts` (`getSystemBackups`, `createSystemBackup`, `restoreSystemBackup`, `downloadSystemBackup`, schedule/retention helpers). Nav: SAP GUI **System** department; app-shell toolbar **Backup** action on DR page.

**Backend files:** `internal/system/backup_entity.go`, `backup_repository.go`, `backup_service.go`, `backup_handler.go`, `backup_scheduler.go`, `backup_audit.go`, `database.go`, `backup_service_test.go`.

**Legacy:** `POST /api/system/database/backup` and `/database/restore` still registered; org settings proxy at `.../settings/data/backups|restore` uses legacy paths (org RBAC, no localhost gate — use system DR panel for production restores).

**Limitations:** Backups run synchronously (no background job queue); scheduler checks hourly (not sub-hour precision); org-settings restore lacks confirmation phrase (prefer `/system/backups`).

---

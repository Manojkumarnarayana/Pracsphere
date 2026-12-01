# PR-059-resilience-backup-dr — CHECKLIST.md

## 1. Purpose

Implementation and verification checklist for PR-059. A box is ticked only where the item was verified by opening the file in the working tree on 2026-10-03 (existence or static content). Runtime items — audit execution, tests, Alembic, TypeScript compile, generator run, backup, restore, sign-off — are left open. The statuses quoted from the committed reports were not re-run.

---

## 2. Generator and artefacts

- [x] `scripts/P059.ps1` exists (906 lines) and writes: `specs/PR-059-resilience-backup-dr/README.md`, `SPEC.md`, `docs/runbooks/BACKUP_RESTORE.md`, `DISASTER_RECOVERY.md`, `DEPENDENCY_FAILURE.md`, `scripts/audit/resilience_backup_dr_audit.py`, `backend/tests/test_resilience_backup_dr_hardening.py`, `backend/tests/test_recent_readiness_backup_fields.py`, `docs/audits/PR059-README.md`.
- [x] Verification block runs, in order: `npx tsc --noEmit`, frontend corruption scan, `python -c "import app.main"`, `alembic upgrade head`, the two test files, the audit, report-existence check; any failure → `exit 1`.
- [x] Working-tree runner, runbooks and tests are identical to the generator's embedded text (diff ignoring BOM/CRLF).
- [ ] Generator run on a clean checkout with all seven checks printing `PASS` (not executed).

## 3. Audit runner (`scripts/audit/resilience_backup_dr_audit.py`)

- [x] `scan_runbooks()` — three required files; HIGH `RUNBOOK` on missing; HIGH `RPO_RTO` when the DR runbook lacks `RPO` or `RTO`.
- [x] `scan_http_timeouts()` — ten substring markers; HIGH `TIMEOUT` when the file lacks `timeout=`; evidence lists the markers.
- [x] `scan_retry_patterns()` — retry markers and `while True`; HIGH `RETRY` only when no `break`/`max_`/`attempt`/`timeout` anywhere in the file.
- [x] `scan_background_jobs()` — seven job markers; MEDIUM `BACKGROUND_JOBS` per missing retry or error marker.
- [x] `scan_backup_restore_evidence()` — candidates by `backup`/`restore`/`readiness`/`recovery`; MEDIUM `BACKUP` only when none.
- [x] `scan_maintenance_mode()` — `maintenance`/`degraded`; LOW `MAINTENANCE_MODE` when none.
- [x] `summary()` — five severity keys; `BLOCKED` when CRITICAL + HIGH > 0, else `PASS_WITH_REVIEW`.
- [x] `markdown()` and `main()` — JSON and Markdown written to `docs/audits/`; four stdout lines; exit code always 0.
- [x] Standard library only; `re` imported and unused; `read()` treats undecodable files as empty.
- [ ] Rule corrected so `pending_requests.get(` in `backend/app/api/v1/clients.py:494` is not a `TIMEOUT` hit (README Known Gap 1).
- [ ] Rule covers `boto3` / other clients or documents why not.
- [ ] Non-zero exit on `BLOCKED` (Known Gap 2).
- [ ] Rules for `RESTORE`, `DEPENDENCY_FAILURE`, `EVIDENCE` or the batch note amended (Known Gap 3).
- [ ] Audit re-run on the current tree; report regenerated and committed (not executed).

## 4. Runbooks

- [x] `docs/runbooks/BACKUP_RESTORE.md` (47 lines): Purpose, Backup Scope (6 items), Evidence Required (8 fields), Restore Test (9 capture fields), closing rule "Do not mark restore readiness as PASS without a completed restore test."
- [x] `docs/runbooks/DISASTER_RECOVERY.md` (34 lines): Recovery Objectives with `RPO` and `RTO`, Activation (6 triggers), Recovery Sequence (10 steps).
- [x] `docs/runbooks/DEPENDENCY_FAILURE.md` (22 lines): 7 dependency classes, 8 expected behaviours.
- [ ] Owners, concrete commands and environment-specific values added to each runbook.
- [ ] RPO and RTO values defined and approved; approval reference recorded.
- [ ] Post-restore session/token/invitation revocation step and automated tenant-isolation check added (SECURITY.md gap 6).
- [x] `docs/operations/backups.md`, `restore.md`, `disaster-recovery.md`, `health-checks.md` present as full reference documents (113 / 135 / 131 / 92 lines).
- [ ] Runbooks link to the operations reference documents (README Known Gap 8).

## 5. Reports and evidence

- [x] `docs/audits/pr059-resilience-backup-dr.md` present: generated 2026-10-02T10:26:20 UTC, overall `PASS_WITH_REVIEW`, Critical 0 / High 0 / Medium 0 / Low 1 / Info 0; the one finding is LOW `MAINTENANCE_MODE` at `backend/app`.
- [x] `docs/audits/pr059-resilience-backup-dr.json` present (235 lines): `runbooks` 3 exist, `http_timeouts` `[]`, `retry_patterns` 6 rows all `while_true: false`, `background_jobs` `[]`, `backup_restore_evidence` 24 rows, `maintenance_mode` `[]`, `blocking_findings` 0.
- [x] `docs/audits/PR059-README.md` present with the "not proof that backups or restores have actually succeeded" statement.
- [x] `scripts/audit/final_release_gate.py` `REQUIRED_AUDITS` includes `pr059-resilience-backup-dr.json`.
- [x] `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` carries "PR-059 resilience/DR audit reviewed", "Backup completed and evidenced", "Restore test completed in isolated environment", "RPO/RTO approved" (all unchecked).
- [ ] Committed report regenerated after the `clients.py` change; expected outcome recorded (grep suggests HIGH `TIMEOUT` / `BLOCKED` until the rule is fixed).
- [ ] Dated copy of the report preserved for sign-off (reports are overwritten on every run).

## 6. Tests

- [x] `backend/tests/test_resilience_backup_dr_hardening.py` — `test_pr059_audit_runner_exists`, `test_required_resilience_runbooks_exist`, `test_dr_runbook_mentions_rpo_and_rto`.
- [x] `backend/tests/test_recent_readiness_backup_fields.py` — `test_production_readiness_has_evidence_and_backup_related_models`, `test_production_readiness_assessment_exists`.
- [x] Pinned sources exist with the pinned strings: `backend/app/models/production_readiness_evidence.py` (`reference`, `checksum_reference`), `production_readiness_assessment.py` (`go_live_target_date`, `status`).
- [ ] `cd backend && python -m pytest tests/test_resilience_backup_dr_hardening.py tests/test_recent_readiness_backup_fields.py -q` (not executed).
- [ ] Rule unit tests T-RBD-01…08 (TESTING.md section 4) written.
- [ ] Storage resilience test T-RBD-09 written.
- [ ] `test_pr059_audit_runner_exists` extended to `scan_backup_restore_evidence` and `scan_maintenance_mode`.

## 7. Application resilience controls (verified as built, other batches)

- [x] `backend/app/core/database.py` — `create_engine(..., pool_pre_ping=True)`.
- [x] `backend/app/api/v1/health.py` — `/health`, `/api/v1/health`, `/live`, `/ready` (503 `not_ready`); `PROBE_TIMEOUT_SECONDS = 1.0`; `probe_database`, `probe_redis`, `probe_storage`.
- [x] `backend/app/api/v1/settings.py` — `GET /settings/system-health` under `get_tenant_context`; components `API`, `DATABASE`, `REDIS`, `STORAGE`; status `HEALTHY` / `DOWN`.
- [x] `backend/app/services/documents/storage.py` — boto3 `connect_timeout=3`, `read_timeout=20`, `retries={"max_attempts": 1}`; typed errors; fresh key per upload.
- [x] `backend/app/api/v1/documents.py` — storage failure → 503 before any commit; missing object → 404.
- [x] `backend/app/workers/*.py`, `backend/app/core/redis.py` — placeholders (no worker, no queue).
- [x] No `maintenance` / `degraded` marker in `backend/app` (grep, consistent with the committed LOW finding).
- [ ] Maintenance / read-only mode with `DEGRADED` / `MAINTENANCE` component states (Planned).
- [ ] Worker with bounded retries populating `observability_job_runs` (Planned).
- [ ] Database engine `pool_timeout` / `statement_timeout` decided and set (Planned).

## 8. Frontend (verified as built)

- [x] `#settings/system-health` → `SystemHealthPage.tsx` renders `PendingScreen`.
- [x] `#settings` → `SettingsOverviewPage.tsx` wired to `getSystemHealth()` via `useTenantQuery(['settings','system-health'])`; "Degraded" label when any component is not `HEALTHY`.
- [x] `#production-readiness/<uuid>` → `ProductionReadinessDetailsPage.tsx` renders the Evidence table with a Checksum column from `listProductionReadinessEvidence()`.
- [x] Sidebar entries "System Health", "Observability", "Production Readiness", "Release Acceptance" under Settings in `navigation.ts`.
- [x] Mock `specs/mockscreens/24-settings/24.6 system-health.png` and prompt `specs/mockscreens/prompts/24-settings/system-health.md` identified; prompt requires Healthy / Degraded / Down / Maintenance.
- [ ] `cd frontend && npx tsc --noEmit` (not executed).
- [ ] System Health screen built to mock 24.6 (Planned).

## 9. Operational outcomes (sign-off evidence, none in repository)

- [ ] PostgreSQL backup taken and evidenced (environment, component, timestamp, reference, retention, checksum, operator, result).
- [ ] Object-storage bucket backup taken and evidenced.
- [ ] Restore test completed in an isolated environment with the nine capture fields, including `alembic current` output and smoke result.
- [ ] RPO / RTO approved and recorded.
- [ ] Sign-off checklist items "Backup completed and evidenced", "Restore test completed in isolated environment" and "RPO/RTO approved" checked with real references.
- [ ] ACCEPTANCE.md sign-off table completed.

## 10. Documentation

- [x] This folder holds the 12 standard files (README, SPEC, REQUIREMENTS, ACCEPTANCE, API, DATABASE, FRONTEND, BACKEND, SECURITY, TESTING, MIGRATION, CHECKLIST); the original README/SPEC facts (scope list, outputs, ten categories, eight checks) are preserved in README Scope and SPEC section 5.
- [ ] Root `SECURITY.md` gains a backup / DR paragraph linking the runbooks (team-maintained; proposal only).
- [ ] `CHANGELOG.md` entry for PR-059 (none found).

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.

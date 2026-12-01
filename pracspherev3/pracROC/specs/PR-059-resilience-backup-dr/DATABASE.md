# PR-059-resilience-backup-dr — DATABASE.md

## 1. Purpose

PR-059 creates no table, alters no column and ships no migration. This document records what the audit inspects that relates to persistence, the data stores that fall inside the backup scope defined by `docs/runbooks/BACKUP_RESTORE.md`, and the existing PR-050 columns that the batch's tests pin because backup and restore evidence is meant to be recorded there. Column facts are taken from the model files and `backend/migrations/versions/0050_prod_readiness.py`; nothing was executed.

---

## 2. Schema changes

None. `backend/migrations/versions/` has no PR-059 revision. The working-tree head at the time of this review is `0053_mockscreen_merge` (a no-op merge of nine `0052_*` module migrations that all revise `0051_release_acceptance`); that head is unrelated to PR-059 but is the "migration revision state" a backup record must capture per the runbook.

---

## 3. What the audit inspects

The audit never connects to a database. Its persistence-related rule is `scan_backup_restore_evidence()`: list every `backend/app/**/*.py` whose lower-cased text contains `backup`, `restore`, `readiness` or `recovery`, with booleans `backup`, `restore`, `evidence`; emit MEDIUM `BACKUP` only if the list is empty. The committed report lists 24 candidates, among them the five PR-050 model files:

```text
backend/app/models/production_readiness_assessment.py
backend/app/models/production_readiness_blocker.py
backend/app/models/production_readiness_check.py
backend/app/models/production_readiness_evidence.py
backend/app/models/production_readiness_history.py
```

plus `financial_year_readiness.py`, `validation_run.py`, the filing workspace models (matching "readiness"), the matching schemas and routers, `models/__init__.py` and `api/router.py`. A match means the word appears, not that the file handles backups; the rule is a presence check for readiness metadata, nothing more.

`test_recent_readiness_backup_fields.py` pins two of those files by text: `production_readiness_evidence.py` must contain `reference` and `checksum_reference`; `production_readiness_assessment.py` must contain `go_live_target_date` and `status`.

---

## 4. Data stores in backup scope (as declared in the repository)

| Store | Where declared | Persistence | Backup mechanism in repo |
| --- | --- | --- | --- |
| PostgreSQL 16 (`pracroc` database) | `docker-compose.yml` / `docker-compose.prod.yml` service `postgres`, loopback port 5436 | Named volume `pracroc_postgres` → `/var/lib/postgresql/data` | None (no `pg_dump`, WAL archiving or snapshot job) |
| MinIO object storage (bucket `settings.storage_bucket`, default `pracroc`) | service `minio`, loopback 9010/9011 | Named volume `pracroc_minio` → `/bitnami/minio/data` | None (no `mc mirror`, versioning or replication) |
| Redis 7 | service `redis`, loopback 6390 | No volume (ephemeral) | Not required today: `backend/app/core/redis.py` is a placeholder and no module stores state in Redis |
| Configuration | `.env` (not committed), `backend/app/core/config.py` | Environment | Runbook lists "configuration references" and "encryption/key references" as backup scope; nothing in repo |
| Migration revision state | `alembic_version` table | Inside PostgreSQL | Captured by a database backup; runbook requires recording it explicitly |

Object keys written by `backend/app/services/documents/storage.py` are `tenants/{tenant_id}/documents/{document_id}/v{version}-{uuid12}/{filename}`, one fresh key per upload. A bucket restore therefore cannot overwrite a newer evidence object with an older one under the same key; it can only re-create missing keys. This is the storage-side support for platform rule 6.

---

## 5. Evidence columns the batch relies on (PR-050, unchanged)

### 5.1 `production_readiness_evidence`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK, `uuid.uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` `ondelete=CASCADE`; index `ix_prod_readiness_evidence_tenant_id` |
| `assessment_id` | UUID | no | FK `production_readiness_assessments.id` `ondelete=CASCADE`; index `ix_prod_readiness_evidence_assessment_id` |
| `evidence_type` | String(80) | no | Free text, upper-cased by the router (`BACKUP`, `RESTORE_TEST`, `RPO_RTO_APPROVAL` are proposed conventions) |
| `evidence_name` | String(280) | no | |
| `reference` | String(300) | yes | Backup location, object key, ticket |
| `environment` | String(80) | yes | Upper-cased by the router |
| `captured_at` | DateTime(tz) | yes | Backup or restore timestamp |
| `captured_by_reference` | String(180) | yes | Operator or automation reference |
| `checksum_reference` | String(180) | yes | Checksum of the backup artefact |
| `metadata_json` | Text | yes | Free text; not validated as JSON; place for retention policy and migration head |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | `TimestampMixin`, `datetime.utcnow` |

No unique constraint. Rows are insert-only through the API (no PATCH or DELETE route for evidence), which gives append-only behaviour at the API layer but not at the database layer.

### 5.2 `production_readiness_assessments` (columns the test pins)

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `status` | String(40) | no | default `"DRAFT"`; free text |
| `go_live_target_date` | Date | yes | |
| `tenant_id` + `assessment_code` | | | `UniqueConstraint("tenant_id", "assessment_code", name="uq_prod_readiness_tenant_code")` |

Full column lists for both tables are in [PR-050-production-readiness/DATABASE.md](../PR-050-production-readiness/DATABASE.md).

---

## 6. Tenant isolation

Not changed by this batch. Evidence rows carry `tenant_id` (indexed) and every PR-050 query filters on `context.tenant.id`. A database backup is whole-cluster: it contains every tenant, so backup artefacts are the most sensitive data object the platform produces (SECURITY.md section 5), and a restore re-creates all tenants together. `DISASTER_RECOVERY.md` step 8 "Validate tenant isolation" is the only post-restore control and is manual.

---

## 7. Status and enum values

The audit's own values: severity `HIGH` / `MEDIUM` / `LOW` (counted: also `CRITICAL`, `INFO`); status `BLOCKED` / `PASS_WITH_REVIEW`. None are stored in the database.

---

## 8. History tables

None added. `production_readiness_history` (PR-050) records assessment-level events; evidence inserts are not written to it by `create_evidence()` (the handler adds the row and commits without a history entry — verified by reading the handler).

---

## 9. Integrity gaps

1. `evidence_type` and `environment` are free text; a `BACKUP` evidence row cannot be distinguished from a typo by a constraint.
2. `metadata_json` is `Text` not `JSONB`; retention policy and migration head cannot be queried.
3. No `CHECK` or trigger prevents `UPDATE`/`DELETE` on evidence rows; append-only is an API-layer property.
4. No table records RPO/RTO values, approvals or backup schedules; a `Planned` table is sketched in MIGRATION.md section 6.
5. `alembic_version` is the only record of the migration head inside the backup; the runbook asks for it to be recorded separately in the evidence.

---

## 10. Retention and immutability

- Backup retention is a runbook field (`retention policy`) with no default and no enforcement in the repository.
- Document objects are immutable by key construction (section 4). Database rows are not.
- Audit reports under `docs/audits/` are overwritten on every run; a report that must be preserved as sign-off evidence has to be copied or committed under a dated name (the final gate reads only the fixed file names).

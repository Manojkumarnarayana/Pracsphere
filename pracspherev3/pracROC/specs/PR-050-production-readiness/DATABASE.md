# PR-050-production-readiness — DATABASE.md

## 1. Purpose

Schema reference for the five production-readiness tables as declared in
`backend/app/models/production_readiness_*.py` and created by
`backend/migrations/versions/0050_prod_readiness.py`. Where model and migration differ, both are
shown. Not applied or inspected at runtime in this review.

---

## 2. Tables

| Table | Model class | Purpose |
|---|---|---|
| `production_readiness_assessments` | `ProductionReadinessAssessment` | One readiness assessment per release candidate / environment |
| `production_readiness_checks` | `ProductionReadinessCheck` | Checks executed for an assessment |
| `production_readiness_blockers` | `ProductionReadinessBlocker` | Go-live blockers and remediation |
| `production_readiness_evidence` | `ProductionReadinessEvidence` | Backup / restore / deployment evidence references |
| `production_readiness_history` | `ProductionReadinessHistory` | Tenant-level readiness ledger |

All inherit `TimestampMixin` (`created_at`, `updated_at` `timestamptz NOT NULL`; model default
`datetime.utcnow`, migration `server_default now()`).

---

## 3. Columns

### 3.1 `production_readiness_assessments`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | no | PK, `uuid.uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE |
| `assessment_code` | String(100) | no | uppercased by router; unique with `tenant_id` |
| `release_reference` | String(160) | no | |
| `environment` | String(80) | no | uppercased by router |
| `status` | String(40) | no | `'DRAFT'` (model default + server default) |
| `readiness_score` | Numeric(8,4) | yes | 0–100 enforced only by Pydantic |
| `go_live_target_date` | Date | yes | |
| `owner_reference` | String(180) | yes | |
| `reviewer_reference` | String(180) | yes | |
| `approver_reference` | String(180) | yes | |
| `started_at` | timestamptz | yes | |
| `completed_at` | timestamptz | yes | |
| `approved_at` | timestamptz | yes | |
| `summary` | Text | yes | searched by `q` |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | timestamptz | no | mixin |

### 3.2 `production_readiness_checks`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE |
| `assessment_id` | UUID | no | FK `production_readiness_assessments.id` ON DELETE CASCADE |
| `check_code` | String(120) | no | uppercased; not unique |
| `check_name` | String(280) | no | |
| `category` | String(80) | no | uppercased |
| `status` | String(40) | no | `'NOT_RUN'` |
| `required` | String(10) | no | `'YES'` (string, not boolean) |
| `executed_at` | timestamptz | yes | |
| `executed_by_reference` | String(180) | yes | |
| `expected_result` | Text | yes | |
| `actual_result` | Text | yes | |
| `evidence_reference` | String(240) | yes | free text, no FK to evidence table |
| `remediation_reference` | String(180) | yes | |
| `waiver_reference` | String(180) | yes | |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | timestamptz | no | mixin |

### 3.3 `production_readiness_blockers`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE |
| `assessment_id` | UUID | no | FK `production_readiness_assessments.id` ON DELETE CASCADE |
| `blocker_code` | String(120) | no | uppercased; not unique |
| `title` | String(320) | no | |
| `severity` | String(40) | no | `'MEDIUM'` |
| `status` | String(40) | no | `'OPEN'` |
| `owner_reference` | String(180) | yes | |
| `due_date` | Date | yes | |
| `resolved_at` | timestamptz | yes | |
| `linked_check_reference` | String(180) | yes | free text, no FK to checks |
| `remediation_plan` | Text | yes | |
| `resolution_notes` | Text | yes | |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | timestamptz | no | mixin |

### 3.4 `production_readiness_evidence`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE |
| `assessment_id` | UUID | no | FK `production_readiness_assessments.id` ON DELETE CASCADE |
| `evidence_type` | String(80) | no | uppercased |
| `evidence_name` | String(280) | no | |
| `reference` | String(300) | yes | location / URI of the artefact |
| `environment` | String(80) | yes | uppercased when given |
| `captured_at` | timestamptz | yes | |
| `captured_by_reference` | String(180) | yes | |
| `checksum_reference` | String(180) | yes | asserted present by `test_recent_readiness_backup_fields.py` |
| `metadata_json` | Text | yes | JSON stored as text; not validated |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | timestamptz | no | mixin |

### 3.5 `production_readiness_history`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE |
| `event_type` | String(100) | no | `ASSESSMENT_CREATED`, `ASSESSMENT_STATUS_CHANGED` |
| `subject_type` | String(80) | yes | `ASSESSMENT` as written |
| `subject_reference` | String(180) | yes | `str(assessment.id)`; no FK |
| `actor_reference` | String(180) | yes | never populated by the router |
| `event_at` | timestamptz | yes | never populated; use `created_at` |
| `from_status` | String(40) | yes | set on status change |
| `to_status` | String(40) | yes | set on create and status change |
| `details_json` | Text | yes | never populated |
| `notes` | Text | yes | never populated |
| `created_at`, `updated_at` | timestamptz | no | mixin |

---

## 4. Keys and constraints

| Constraint | Table | Definition |
|---|---|---|
| PK | all | `id` |
| FK | all | `tenant_id → tenants.id ON DELETE CASCADE` |
| FK | checks, blockers, evidence | `assessment_id → production_readiness_assessments.id ON DELETE CASCADE` |
| `uq_prod_readiness_tenant_code` | assessments | UNIQUE (`tenant_id`, `assessment_code`) — declared in both model and migration |

FK constraint names are not set explicitly in the migration; the generated names were not verified.

---

## 5. Indexes (migration names)

| Index | Table | Columns |
|---|---|---|
| `ix_prod_readiness_assessments_tenant_id` | assessments | `tenant_id` |
| `ix_prod_readiness_assessments_status` | assessments | `status` |
| `ix_prod_readiness_checks_tenant_id` | checks | `tenant_id` |
| `ix_prod_readiness_checks_assessment_id` | checks | `assessment_id` |
| `ix_prod_readiness_checks_status` | checks | `status` |
| `ix_prod_readiness_blockers_tenant_id` | blockers | `tenant_id` |
| `ix_prod_readiness_blockers_assessment_id` | blockers | `assessment_id` |
| `ix_prod_readiness_blockers_status` | blockers | `status` |
| `ix_prod_readiness_evidence_tenant_id` | evidence | `tenant_id` |
| `ix_prod_readiness_evidence_assessment_id` | evidence | `assessment_id` |
| `ix_prod_readiness_history_tenant_id` | history | `tenant_id` |

The models declare `index=True` on `tenant_id` and `assessment_id` only; with
`backend/app/models/base.py` `NAMING_CONVENTION` (`ix_%(column_0_label)s`) those would be named
`ix_<table_name>_<column>`, for example `ix_production_readiness_checks_assessment_id` rather than
the migration's `ix_prod_readiness_checks_assessment_id`. The `status` indexes exist only in the
migration.

---

## 6. Tenant isolation

`tenant_id` is present, non-null, FK-constrained and indexed on all five tables. Child rows carry
their own `tenant_id` (denormalised from the parent) and the router filters on both `tenant_id` and
`assessment_id`. No composite index `(tenant_id, assessment_id)` or `(tenant_id, status)` exists;
single-column indexes serve the current queries.

---

## 7. Status and enum values

No database enum or check constraint. Server defaults: assessment `status = 'DRAFT'`, check
`status = 'NOT_RUN'`, check `required = 'YES'`, blocker `severity = 'MEDIUM'`, blocker
`status = 'OPEN'`. Documented vocabularies are in `SPEC.md` §5.2.

---

## 8. History tables

`production_readiness_history` is the only ledger. It is tenant-level (no `assessment_id` column),
written inline by `create_assessment` and `update_assessment`, and read by `list_history` with
`.limit(500)`. It is not written for checks, blockers or evidence.

---

## 9. Integrity gaps

1. Free-text `status`, `severity`, `category`, `required`, `evidence_type` — no check constraints.
2. `evidence_reference` (checks) and `linked_check_reference` (blockers) are text, not FKs; links
   can dangle.
3. History `subject_reference` is text; no FK, no per-assessment index.
4. Index-name drift between models and migration (section 5) — `alembic autogenerate` would propose
   changes; not executed.
5. `required` is `String(10)` rather than `Boolean`.
6. `metadata_json` is `Text`, not `JSONB`; cannot be queried or validated in SQL.
7. No `(tenant_id, assessment_code)` lookup path other than the unique constraint (sufficient).
8. `TimestampMixin` default `datetime.utcnow` writes naive timestamps into `timestamptz` columns
   (platform-wide behaviour from `base.py`).

---

## 10. Retention and immutability

- Evidence and history rows are append-only through the API (no update / delete routes) but not at
  the database level: `updated_at` exists and nothing prevents SQL updates. Target: revoke UPDATE /
  DELETE or add a trigger on `production_readiness_evidence` and `production_readiness_history` (Planned).
- `ON DELETE CASCADE` from `tenants` and from assessments means deleting an assessment removes its
  checks, blockers and evidence; history survives (no FK) but references a missing id. No delete
  route exists, so this only matters for manual SQL or tenant removal.
- No retention period is defined; readiness records are expected to be kept for the life of the
  tenant as part of the permanent compliance history.

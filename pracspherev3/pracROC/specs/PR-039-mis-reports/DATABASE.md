# PR-039-mis-reports — DATABASE.md

## 1. Purpose

This document records the schema that **PR-039 — MIS & Reports** adds, taken from the four model files in `backend/app/models/` and from `backend/migrations/versions/0039_mis_reports.py`, as read on 2026-10-03. Where the model and the migration differ, both are shown. The migration was not applied in this review.

---

## 2. Tables

| Table | Model class | File | Rows represent |
| --- | --- | --- | --- |
| `report_definitions` | `ReportDefinition` | `backend/app/models/report_definition.py` | Saved report definitions |
| `report_schedules` | `ReportSchedule` | `backend/app/models/report_schedule.py` | Cadence metadata per definition |
| `report_runs` | `ReportRun` | `backend/app/models/report_run.py` | One execution (or recorded history entry) |
| `report_exports` | `ReportExport` | `backend/app/models/report_export.py` | One output of a run |

All four inherit `TimestampMixin` (`backend/app/models/base.py`): `created_at`, `updated_at` as `DateTime(timezone=True)`, not null, Python default `datetime.utcnow`, `onupdate` for `updated_at`. The migration gives both columns `server_default now()`.

The engine and the MIS also **read** (never write) `entities`, `clients`, `users`, `compliance_items`, `filing_records`, `work_tasks`, `billing_invoices`, `director_kmp_appointments`, `shareholder_memberships`, `dsc_certificates`, `dsc_entity_links`, `annual_filing_workspaces`.

---

## 3. `report_definitions`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK, `uuid.uuid4()` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `report_code` | String(100) | no | upper-cased by the router; unique with `tenant_id` |
| `report_name` | String(240) | no | |
| `report_scope` | String(100) | no | upper-cased; engine source key when executable |
| `report_type` | String(60) | no | `TABULAR` (model default and `server_default`) |
| `description` | Text | yes | |
| `filters_json` | Text | yes | JSON list of `{field, operator, value}`; not validated on write |
| `parameters_json` | Text | yes | free; not read by the engine |
| `columns_json` | Text | yes | JSON list of field keys |
| `grouping_json` | Text | yes | JSON object `{group_by, aggregate, aggregate_field}` |
| `sort_json` | Text | yes | JSON list of `{field, direction}` |
| `owner_reference` | String(180) | yes | free text, not an FK |
| `visibility` | String(40) | no | `PRIVATE` |
| `active` | Boolean | no | `true` (`server_default sa.true()`) |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | see section 2 |

Constraints and indexes: `pk_report_definitions`; `uq_report_definition_tenant_code (tenant_id, report_code)`; `ix_report_definitions_tenant_id`; `ix_report_definitions_scope (report_scope)` — **migration only**, the model does not set `index=True` on `report_scope`.

---

## 4. `report_schedules`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE; indexed |
| `report_id` | UUID | no | FK `report_definitions.id` CASCADE; indexed |
| `schedule_name` | String(180) | no | |
| `cadence` | String(60) | no | upper-cased; free text |
| `schedule_expression` | String(220) | yes | cron-like text; not parsed by anything |
| `timezone` | String(80) | yes | |
| `output_format` | String(20) | no | `PDF` |
| `recipient_json` | Text | yes | |
| `next_run_at` | DateTime(tz) | yes | caller-supplied; nothing advances it |
| `last_run_at` | DateTime(tz) | yes | caller-supplied |
| `enabled` | Boolean | no | `true` |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | |

Indexes: `ix_report_schedules_tenant_id`, `ix_report_schedules_report_id`. No unique constraint (several schedules per report, duplicates allowed).

---

## 5. `report_runs`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE; indexed |
| `report_id` | UUID | no | FK `report_definitions.id` CASCADE; indexed |
| `schedule_id` | UUID | yes | FK `report_schedules.id` ON DELETE SET NULL; indexed |
| `run_source` | String(40) | no | `MANUAL` |
| `status` | String(40) | no | `PENDING`; `execute_report` writes `COMPLETED` / `FAILED` |
| `started_at` | DateTime(tz) | yes | |
| `completed_at` | DateTime(tz) | yes | |
| `parameters_json` | Text | yes | `execute_report` stores `ReportQuery.model_dump_json()` |
| `row_count` | Integer | yes | schema enforces `>= 0` |
| `output_reference` | String(220) | yes | |
| `error_code` | String(80) | yes | `INVALID_DEFINITION` written by `execute_report` |
| `error_message` | Text | yes | |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | |

Indexes: `ix_report_runs_tenant_id`, `ix_report_runs_report_id`, `ix_report_runs_schedule_id`, `ix_report_runs_status (status)` — **migration only**, the model has no index on `status`.

---

## 6. `report_exports`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE; indexed |
| `run_id` | UUID | no | FK `report_runs.id` CASCADE; indexed |
| `export_format` | String(20) | no | upper-cased; free text |
| `status` | String(40) | no | `PENDING` |
| `generated_at` | DateTime(tz) | yes | |
| `document_reference` | String(180) | yes | free text; not an FK to `documents` |
| `download_reference` | String(300) | yes | free text |
| `error_message` | Text | yes | |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | |

Indexes: `ix_report_exports_tenant_id`, `ix_report_exports_run_id`.

---

## 7. Keys and cascade summary

```text
tenants ──CASCADE──► report_definitions ──CASCADE──► report_schedules
   │                        │                              │ SET NULL
   │                        └──────────CASCADE──► report_runs ◄┘
   │                                                   │ CASCADE
   └──CASCADE──► (every table above also)              ▼
                                                 report_exports
```

Deleting a tenant removes everything. Deleting a definition removes its schedules and runs (and, through runs, exports). Deleting a schedule keeps runs but nulls `schedule_id`. Deleting a run removes its exports.

---

## 8. Tenant isolation

`tenant_id` is present, not null, FK to `tenants.id` and indexed on all four tables. Child rows also carry `tenant_id` (denormalised) so every query can filter on it without joining the parent; the router filters both parent and child on `context.tenant.id`, and `create_run` checks that a referenced schedule shares tenant and report.

---

## 9. Status and enumerated values

No column is a SQL `ENUM` or has a `CHECK`; the router upper-cases values but accepts anything. Values the code writes or compares:

| Column | Values |
| --- | --- |
| `report_definitions.report_type` | `TABULAR` (default only) |
| `report_definitions.visibility` | `PRIVATE` default; the UI treats anything else as shared |
| `report_definitions.report_scope` | executable when one of `COMPANIES`, `COMPLIANCE`, `FILINGS`, `TASKS`, `INVOICES` |
| `report_schedules.output_format` | `PDF` default |
| `report_runs.run_source` | `MANUAL` (default and written by execute) |
| `report_runs.status` | `PENDING` default; `COMPLETED`, `FAILED` written by execute |
| `report_runs.error_code` | `INVALID_DEFINITION` |
| `report_exports.status` | `PENDING` default |

---

## 10. History tables

None. `report_runs` and `report_exports` are themselves append-only history (no update or delete endpoint). There is no `report_definition_history`; edits to a definition overwrite it, and the only snapshot of what a run used is `report_runs.parameters_json`.

---

## 11. Integrity gaps

1. Model / migration index drift: `ix_report_definitions_scope` and `ix_report_runs_status` exist in the migration only. An autogenerate pass would propose dropping them; either add `index=True` to the models or document the indexes as migration-owned.
2. Free-text enumerations (`visibility`, `report_type`, `cadence`, `output_format`, `run_source`, `status`, `export_format`) — no CHECK constraint.
3. `owner_reference` is text, not a FK to `users.id`, so ownership cannot be enforced or joined.
4. `document_reference` / `download_reference` are text, not FKs to `documents`; an export cannot be tied to an immutable evidence record.
5. JSON stored in `Text` rather than `JSONB`; cannot be indexed or validated at the database level.
6. No composite index on `(tenant_id, report_id)` or `(tenant_id, created_at)`; the per-report lists rely on the single-column indexes.
7. `TimestampMixin` default (`datetime.utcnow`, naive) vs `server_default now()` (timezone-aware): ORM inserts and SQL inserts can produce different clock sources.

---

## 12. Retention and immutability

- Definitions: mutable; soft-retire via `active = false`. Target: version history before any edit of `columns_json` / `filters_json` / `sort_json` / `grouping_json`.
- Schedules: mutable in principle but no update endpoint exists.
- Runs and exports: append-only as built; keep them for as long as the tenant's compliance history (the master plan's "permanent compliance history"). Any future export file must be stored immutably (PR-013) and referenced here, never overwritten.
- Cascade from `tenants` means tenant off-boarding removes report history; if regulatory retention requires otherwise, soft-delete the tenant instead.

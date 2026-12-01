# PR-016-workflow-tasks — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration that creates the Workflow & Tasks schema: what it creates, how it downgrades, how it is run, and what a follow-up migration must add. It is a static description of the file; the migration was not applied, downgraded or checked against a database in this review (2026-10-03).

---

## 2. Revision

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0016_workflow_tasks.py` |
| `revision` | `0016_workflow_tasks` |
| `down_revision` | `0015_compliance_calendar_reminders` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Create date in the docstring | 2026-10-01 |
| Next revision in the chain | `0017_mca_form_engine` (its `down_revision` is `0016_workflow_tasks`) |

The chain is linear from `0002_authentication` through `0051_release_acceptance`. After that, nine `0052_*` revisions each revise `0051_release_acceptance` and are joined by the merge revision `0053_mockscreen_merge`. `0016_workflow_tasks` is not the head, and none of the later revisions alters or references its five tables (checked by searching `backend/migrations/versions/`).

---

## 3. Prerequisite Tables

The migration creates foreign keys to tables created by earlier revisions. They must exist before it runs, which the linear chain guarantees.

| Referenced table | Created by |
|---|---|
| `tenants` | `0003_multitenancy` |
| `users` | `0002_authentication` |
| `entities` | `0006_entity_master` |
| `entity_financial_years` | `0012_financial_year` |
| `document_requests` | `0013_documents` |
| `compliance_items` | `0014_compliance_engine` |

---

## 4. Tables Created

`upgrade()` runs five `op.create_table` calls in dependency order.

| Order | Table | Columns (besides `id`, `tenant_id`, `created_at`, `updated_at`) |
|---|---|---|
| 1 | `workflow_definitions` | `code`, `name`, `module`, `description`, `default_sla_hours`, `version`, `is_active` |
| 2 | `workflow_runs` | `workflow_definition_id`, `entity_id`, `financial_year_id`, `compliance_item_id`, `run_reference`, `status`, `started_at`, `completed_at`, `notes` |
| 3 | `work_tasks` | `workflow_run_id`, `entity_id`, `financial_year_id`, `compliance_item_id`, `document_request_id`, `title`, `task_type`, `module`, `assigned_to_user_id`, `created_by_user_id`, `due_date`, `sla_hours`, `sla_due_at`, `priority`, `status`, `review_status`, `approval_status`, `completed_at`, `notes` |
| 4 | `task_reviews` | `task_id`, `reviewer_user_id`, `review_status`, `reviewed_at`, `comments` |
| 5 | `task_approvals` | `task_id`, `approver_user_id`, `approval_status`, `approved_at`, `comments` |

No existing table is altered. Column types and nullability are listed in [DATABASE.md](DATABASE.md).

Server defaults set by the migration: `workflow_definitions.version = '1'`, `workflow_definitions.is_active = true`, `workflow_runs.status = 'RUNNING'`, `work_tasks.task_type = 'TASK'`, `work_tasks.priority = 'NORMAL'`, `work_tasks.status = 'OPEN'`, `work_tasks.review_status = 'NOT_REQUIRED'`, `work_tasks.approval_status = 'NOT_REQUIRED'`, `task_reviews.review_status = 'PENDING'`, `task_approvals.approval_status = 'PENDING'`.

`id`, `created_at` and `updated_at` have no server default; the ORM supplies them.

---

## 5. Constraints and Indexes Created

Foreign keys (20):

| Table | Column → target | `ondelete` |
|---|---|---|
| all five | `tenant_id` → `tenants.id` | `CASCADE` |
| `workflow_runs` | `workflow_definition_id` → `workflow_definitions.id` | `RESTRICT` |
| `workflow_runs`, `work_tasks` | `entity_id` → `entities.id` | `SET NULL` |
| `workflow_runs`, `work_tasks` | `financial_year_id` → `entity_financial_years.id` | `SET NULL` |
| `workflow_runs`, `work_tasks` | `compliance_item_id` → `compliance_items.id` | `SET NULL` |
| `work_tasks` | `workflow_run_id` → `workflow_runs.id` | `SET NULL` |
| `work_tasks` | `document_request_id` → `document_requests.id` | `SET NULL` |
| `work_tasks` | `assigned_to_user_id`, `created_by_user_id` → `users.id` | `SET NULL` |
| `task_reviews`, `task_approvals` | `task_id` → `work_tasks.id` | `CASCADE` |
| `task_reviews` | `reviewer_user_id` → `users.id` | `SET NULL` |
| `task_approvals` | `approver_user_id` → `users.id` | `SET NULL` |

Indexes (18), created with `op.create_index`:

```text
ix_workflow_definitions_tenant_id        ix_workflow_definitions_code
ix_workflow_runs_tenant_id               ix_workflow_runs_workflow_definition_id
ix_workflow_runs_entity_id               ix_workflow_runs_financial_year_id
ix_workflow_runs_compliance_item_id
ix_work_tasks_tenant_id                  ix_work_tasks_workflow_run_id
ix_work_tasks_entity_id                  ix_work_tasks_financial_year_id
ix_work_tasks_compliance_item_id         ix_work_tasks_document_request_id
ix_work_tasks_assigned_to_user_id
ix_task_reviews_tenant_id                ix_task_reviews_task_id
ix_task_approvals_tenant_id              ix_task_approvals_task_id
```

No unique constraint and no check constraint is created.

---

## 6. Downgrade Behaviour

`downgrade()` drops the five tables in reverse dependency order:

```python
op.drop_table("task_approvals")
op.drop_table("task_reviews")
op.drop_table("work_tasks")
op.drop_table("workflow_runs")
op.drop_table("workflow_definitions")
```

Indexes are not dropped explicitly; they are removed with their tables. The downgrade is destructive: every definition, run, task, review and approval row is deleted and cannot be restored by upgrading again. As built no table of a later revision has a foreign key to these five tables (no other model declares one; the PR-039 report services only read `work_tasks`), so the downgrade is not blocked by dependents, but Alembic would only reach it after downgrading every later revision.

---

## 7. Commands

Not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic downgrade -1
```

`alembic downgrade -1` steps back from the current head, not from `0016_workflow_tasks`. To test this revision in isolation on a scratch database:

```bash
cd backend && python -m alembic upgrade 0016_workflow_tasks
cd backend && python -m alembic downgrade 0015_compliance_calendar_reminders
cd backend && python -m alembic upgrade 0016_workflow_tasks
```

`scripts/runbackend.py` runs `alembic upgrade head`, then pytest, then uvicorn in local development.

---

## 8. Data Backfill

None. The migration creates empty tables and seeds no workflow definitions. `backend/scripts/seed.py` is a placeholder, so a new tenant starts with no definitions; they must be created through `POST /api/v1/workflows`.

Target: a default set of workflow definitions per tenant (for example annual filing and event filing review flows) delivered as versioned seed data, not hard-coded in the migration (`Planned`).

---

## 9. Follow-Up Migrations Required (not yet written)

Each item must be a new revision after the current head. `0016_workflow_tasks` must not be edited once it has been applied anywhere.

| Change | Backfill needed before the constraint can be added | Status |
|---|---|---|
| Unique constraint on `workflow_definitions (tenant_id, code, version)` | Detect and renumber duplicate rows | Planned |
| Check constraints (or lookup tables) for status, priority and decision columns | Map existing free-text values to the agreed vocabulary | Planned |
| Indexes on `work_tasks.created_by_user_id`, `task_reviews.reviewer_user_id`, `task_approvals.approver_user_id` | None | Planned |
| Composite queue indexes on `work_tasks` | None | Planned |
| `workflow_steps` table | None | Planned |
| `work_task_history` table | Optional: seed one "imported" history row per existing task | Planned |
| Row-version column on `work_tasks` | Default `1` for existing rows | Planned |

---

## 10. Rollback and Safety Notes

- Take a database backup before any downgrade past this revision in an environment that holds real review or approval records; the downgrade deletes them.
- The upgrade only creates new tables and takes no lock on existing data tables beyond what foreign-key creation requires on the referenced tables.
- The migration contains no data statements and no tenant-specific logic.
- Backup and restore procedures are described in [docs/runbooks/BACKUP_RESTORE.md](../../docs/runbooks/BACKUP_RESTORE.md); the runbook is maintained by the team and was not exercised in this review.

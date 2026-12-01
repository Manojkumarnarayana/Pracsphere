# Job Confidentiality Data Model

Purpose: the columns, table and permission added for job confidentiality and admin-only hard delete.
Audience: developers, DBAs.
Related: `docs/security/91-work-visibility-and-confidentiality.md`, migration `backend/migrations/versions/20261104_job_confidentiality.py`.
Last reviewed: 2026-11-04 (gap1 P0-03).

## Implementation status

Built 2026-11-04 on branch `gap1/p0-03`, revision `job_confidentiality_0001` (revises `prachub_platform_0001`). Not yet applied to the live database.

## office_jobs (changed)

| Column | Type | Notes |
|---|---|---|
| `confidentiality` | `varchar(32) NOT NULL DEFAULT 'NORMAL'` | `CHECK (confidentiality IN ('NORMAL','PRIVATE','LEGAL_CONFIDENTIAL'))`, index `ix_office_jobs_confidentiality`. Existing jobs become `NORMAL`. |

## office_job_access_members (new)

Named members of a private or legal-confidential job. Tenant table created with `screen_table(scope="organization")`: `organization_id` (GUC default, RLS `tenant_isolation`), composite FK to `workspaces`, standard columns (`id`, timestamps, `version`, soft delete, `created_by_user_id`, `updated_by_user_id`, optional `workspace_id`).

| Column | Type | Notes |
|---|---|---|
| `job_id` | `uuid NOT NULL` | FK `office_jobs.id` ON DELETE CASCADE |
| `user_id` | `uuid NOT NULL` | FK `users.id` ON DELETE CASCADE |
| `note` | `varchar(300)` | optional |

Indexes: `uq_office_job_access_members_live` unique `(job_id, user_id) WHERE deleted_at IS NULL`; `ix_office_job_access_members_user (user_id, job_id)`. Removal is a soft delete (`deleted_at`, `deleted_by_user_id`). `workspace_id` follows the job when it is moved.

ORM: `app.modules.jobs.models.JobAccessMember`.

## Permission

`office.job.purge` (resource `office.job`, action `purge`) granted to `organization_admin` (ORGANIZATION) and `workspace_admin` (WORKSPACE) by the migration and listed in `DEFAULT_PERMISSIONS`; owners grant everything. Not granted to member, manager or viewer roles.

## Rollback

`alembic downgrade prachub_platform_0001`: removes the permission (its role grants cascade), drops `office_job_access_members`, the index, the check constraint and the `confidentiality` column. Named-member rows and levels are lost on downgrade; jobs themselves are kept.

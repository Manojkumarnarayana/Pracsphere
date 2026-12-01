# Engagement Jobs Data Model

Purpose: the table that ties a PracHub engagement service to a PracWorkOS job and holds the state of its billing request to PracFinance.
Audience: developers, DBAs.
Related: `docs/api/92-engagement-jobs-api.md`, migration `backend/migrations/versions/20261104_p102_engagement_jobs.py`, repo-root `PLATFORM-CONTRACTS.md` contract 10.
Last reviewed: 2026-11-04 (gap1 P1-02).

## Implementation status

Built 2026-11-04 on branch `gap1/p1-02`, revision `p102_engagement_jobs_0001` (revises `job_confidentiality_0001`). Not yet applied to the live database.

## engagement_jobs (new)

Tenant table created with `screen_table(scope="organization", standard=False)`: `organization_id` (GUC default, FK `organizations`, RLS `tenant_isolation`), plus `id`, `created_at`, `updated_at`, `version`. No soft delete: the row lives as long as the job (ON DELETE CASCADE).

| Column | Type | Notes |
|---|---|---|
| `job_id` | `uuid NOT NULL` | FK `office_jobs.id` ON DELETE CASCADE; unique (`uq_engagement_jobs_job`) |
| `engagement_id` | `varchar(64) NOT NULL` | PracHub engagement id |
| `engagement_reference` | `varchar(80) NOT NULL` | e.g. `ENG-2026-0007` (job title prefix, timeline) |
| `service_code` | `varchar(80) NOT NULL` | PracHub service code |
| `party_id` | `varchar(64) NOT NULL` | PracHub party id (sent to PracFinance) |
| `billing_item_id` | `uuid` | FK `jobs_checklist_items.id` ON DELETE SET NULL: the "Raise invoice (billing)" item |
| `billing_status` | `varchar(32) NOT NULL DEFAULT 'none'` | `CHECK` in `none, pending, sent, invoice_drafted, needs_customer, needs_fee, failed` |
| `billing_trigger` | `varchar(40)` | `billing_item` or `job_completed` (what queued the request) |
| `billing_triggered_at` | `timestamptz` | when it was queued |
| `billing_attempts` | `integer NOT NULL DEFAULT 0` | sends so far |
| `billing_error` | `varchar(500)` | last reason (PracFinance message, HTTP/transport error, "PracFinance not configured") |
| `billing_next_attempt_at` | `timestamptz` | when the sender may send again; null once `invoice_drafted` |
| `finance_request_id` | `varchar(64)` | PracFinance billing request id |
| `finance_invoice_id` | `varchar(64)` | PracFinance draft invoice id |
| `finance_invoice_number` | `varchar(80)` | PracFinance invoice number/reference |
| `created_by_user_id` | `uuid NOT NULL` | FK `users.id`: the run-as user the job was created as; authors the timeline rows the sender writes |

Constraints and indexes: unique `uq_engagement_jobs_engagement_service (organization_id, engagement_id, service_code)` (the idempotency key of `POST /api/int/engagement-jobs`); `ix_engagement_jobs_billing_due (organization_id, billing_status, billing_next_attempt_at)` for the sender; `ix_engagement_jobs_billing_item (billing_item_id)` for the trigger hook; `ix_engagement_jobs_organization`.

ORM: `app.modules.engagement_link.models.EngagementJob`. Runtime-role grants come from the default privileges (`db_runtime_grants_0001`) and `scripts/provision_runtime_role.py` (re-run after the upgrade).

## Rollback

`alembic downgrade job_confidentiality_0001`: drops `engagement_jobs` and its policy. The jobs, checklist items (including "Raise invoice (billing)") and timeline rows created through the flow stay as normal records; the link to the engagement and the billing request state are lost.

## gap1 P2-05 additions (period jobs)

Revision `p205_practice_work_0001` adds `period varchar(20) NOT NULL DEFAULT ''` (contract 14 format; '' = the standing job made by
PracHub Start work), `service_name varchar(200)` and `template_ref varchar(240)` (to create period jobs later), and widens the unique key
to (`organization_id`, `engagement_id`, `service_code`, `period`). A recurring service gets one row (and one job, one billing request)
per period. See `docs/database/92-practice-work.md`.

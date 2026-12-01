# Database architecture

This document describes how PracROC stores data: the PostgreSQL / SQLAlchemy 2 conventions every
table follows, the tenant-ownership pattern, how history and status are modelled, the Alembic
migration chain, the table families by domain, and the integrity findings from the PR-055 database
audit. It is for engineers adding tables or reviewing migrations. Column-level detail for each
module lives in that module's `specs/PR-NNN-*/DATABASE.md`; this document covers the conventions
that apply across all of them. Facts were read from the working tree on 2026-10-03; no migration or
query was executed.

## Current implementation

### Engine and session

- PostgreSQL 16 (`docker-compose.yml`, published on `127.0.0.1:5436` in development), driver
  `psycopg` (`postgresql+psycopg://...` in `settings.database_url`).
- `backend/app/core/database.py`: `engine = create_engine(settings.database_url, pool_pre_ping=True)`,
  `SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)`.
  `api/deps.py:get_db` yields one session per request and closes it in `finally`.
- Redis and MinIO are not databases of record: Redis is unused by application code; MinIO holds
  document file bytes whose metadata lives in `documents` / `document_versions`.

### Declarative base and naming convention: `backend/app/models/base.py`

```python
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
metadata = MetaData(naming_convention=NAMING_CONVENTION)

class Base(DeclarativeBase):
    metadata = metadata

class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow,
                                                 onupdate=datetime.utcnow, nullable=False)
```

Every concrete model is declared as `class X(TimestampMixin, Base)` with an explicit
`__tablename__`. Multi-column unique constraints are named explicitly in `__table_args__`
(for example `uq_entity_financial_years_tenant_entity_label`, `uq_tenant_memberships_tenant_user`),
and migrations name indexes `ix_<table>_<column>` by hand (498 `op.create_index` calls).
`backend/app/models/__init__.py` imports all 197 models so that `Base.metadata` is complete for
Alembic (`migrations/env.py` sets `target_metadata = Base.metadata`, `compare_type=True`).

### Column types in use

| Purpose | Type as written in models | Notes |
| --- | --- | --- |
| Primary keys | `UUID(as_uuid=True)`, `default=uuid.uuid4` | Python-side default; migrations declare `postgresql.UUID(as_uuid=True)` without a server default |
| Foreign keys | `UUID(as_uuid=True)` + `ForeignKey("<table>.id", ondelete=...)` | `CASCADE` for ownership edges, `SET NULL` for optional references |
| Short text / codes / statuses | `String(n)` (`String(40)` for most status columns) | |
| Long text | `Text` (146 model files) | Also used for JSON payloads: `raw_snapshot_json`, `scope_json`, `findings_json`, `trigger_config_json`, `config_json`, `before_json`, `after_json`, `metadata_json` are `Text`, not `JSONB` |
| Flags | `Boolean` | migrations set `server_default=sa.true()` / `sa.false()` |
| Dates and times | `Date`, `DateTime(timezone=True)` | `TimestampMixin` defaults use naive `datetime.utcnow` on the Python side; migrations `0030_xbrl` onwards (including the `0052_*` revisions) give `created_at` / `updated_at` a `server_default=sa.text("now()")`, while `0002`–`0029` declare no server default |
| Money and quantities | `Numeric(18, 2)` (most common), then `Numeric(20, 4)`, `Numeric(14, 2)`, `Numeric(8, 4)` and a few other precisions | 27 model files |
| Counters | `Integer` | |

Not used anywhere: `sa.Enum`, `JSON` / `JSONB`, `ARRAY`, `CheckConstraint`. Statuses are therefore
free-text strings constrained only by router code (upper-casing and defaults) and by the frontend.

### Tenant ownership pattern

189 of the 197 tables carry

```python
tenant_id: Mapped[uuid.UUID] = mapped_column(
    UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True,
)
```

so deleting a tenant row cascades through everything it owns, and every tenant column has an index
(`ix_<table>_tenant_id`). 38 tables put `tenant_id` first in a composite unique constraint so that
business keys are unique per tenant, not globally (`uq_entities_tenant_entity_code`,
`uq_entity_financial_years_tenant_entity_label`, `uq_tenant_memberships_tenant_user`, the
`tenant_settings` key constraint, ...). The only model-declared composite index is
`ix_notifications_recipient_created` on `notifications (tenant_id, user_id, created_at)`.

The eight tables without `tenant_id` are the platform root and per-user records:

| Table | Why it has no `tenant_id` | Scoped by |
| --- | --- | --- |
| `tenants` | the root | - |
| `users` | one identity across tenants | memberships |
| `auth_sessions`, `password_reset_tokens` | belong to a user, not a tenant | `user_id` |
| `permissions` (PR-004), `rbac_permissions` (PR-047) | platform-wide permission catalogues | superuser-only writes (root `SECURITY.md`) |
| `role_permissions` | join table; the role carries `tenant_id` | `roles.tenant_id` |
| `team_members` | join table; `teams` and `tenant_memberships` carry `tenant_id` | `team_id`, `membership_id` |

Isolation is enforced by the API layer (see [multi-tenancy](multi-tenancy.md)); there is no
row-level security, no per-tenant schema and no database role separation.

### Status columns

155 `status`-style columns are `String(30..40)` with a Python default. The most common defaults are
`ACTIVE` (20 columns), `PENDING` (12), `DRAFT` (8), `NOT_STARTED` (7), `OPEN` (5),
`NOT_APPLICABLE` (3), `UPCOMING` (2). Allowed values exist only as constants or `.upper()` calls in
the router or service for that module (for example `MAPPED`, `VALIDATED`, `SUGGESTED`,
`REVIEW_REQUIRED` in `services/xbrl/validation.py`). The authoritative list for a module is in its
`specs/PR-NNN-*/DATABASE.md`.

### Per-module history tables

36 tables are named `*_history`, plus the event-style tables `dsc_usage_logs`,
`compliance_calendar_events`, `security_audit_events` and `security_events`. The shape is the same
each time, shown here from `models/dsc_history.py`:

```text
dsc_history
  id UUID PK
  tenant_id UUID FK tenants.id ON DELETE CASCADE, indexed
  dsc_id UUID FK dsc_certificates.id ON DELETE CASCADE, indexed
  event_type String(80) NOT NULL          e.g. "DSC_CREATED"
  from_status String(40), to_status String(40)
  event_at DateTime(tz)
  related_reference_type String(80), related_reference_id String(120)
  notes Text
  created_at, updated_at (TimestampMixin)
```

Rows are inserted by the router next to the mutation they describe (`db.add(DscHistory(...))`).
Actor attribution is inconsistent: `company_master_history.actor_user_id`,
`compliance_item_history.changed_by_id`, `annual_filing_history.user_id` and
`event_filing_history.user_id` are user FKs, while `rbac_history`, `security_history`,
`production_readiness_history`, `release_acceptance_history` and `security_audit_events` carry a
free-text `actor_reference`, and most other history tables carry no actor at all.
`security_audit_events` has `previous_event_hash` / `event_hash` columns for a hash chain, but
nothing in the API computes or verifies them: `api/v1/security.py` stores whatever values the caller
sends in the request body, and the other writers leave them empty. History tables inherit `updated_at` and have no database rule
preventing `UPDATE` or `DELETE`; append-only is a code convention.

### Alembic migration chain

`backend/migrations/versions/` holds 60 revisions. There is no `0001`; the chain starts at
`0002_authentication` (`down_revision = None`). Each feature batch PR-002 to PR-051 added exactly
one revision, named after the batch, and each `down_revision` is the previous file's `revision`
(verified for every file: `0003_multitenancy -> 0002_authentication`,
`0012_financial_year -> 0011_auditors_professionals`, `0023_dsc -> 0022_srn_challan_ack`,
`0030_xbrl -> 0029_llp_compliance`, `0047_enterprise_rbac -> 0046_integrations`,
`0051_release_acceptance -> 0050_prod_readiness`, and so on).

After PR-051 the chain branches: nine `0052_*` revisions written for the mock-screen alignment
work all declare `down_revision = "0051_release_acceptance"`, and `0053_mockscreen_merge`
(2026-10-03) merges them with a tuple `down_revision` and empty `upgrade()` / `downgrade()`.

```text
0002_authentication ─ 0003_multitenancy ─ 0004_users_access ─ ... ─ 0050_prod_readiness ─ 0051_release_acceptance
                                                                                                │
      ┌──────────────┬──────────────────┬────────────────────┬──────────────────┬───────────────┼───────────────┬─────────────────┬──────────────────┐
0052_access_   0052_clients_   0052_compliance_   0052_directors_   0052_documents_  0052_mca_filing_  0052_meetings_  0052_settings_   0052_shell_
team_fields    workspace       xbrl_validation    txn_transfer      slice            dsc_ext           records         tenant_settings  notifications
      └──────────────┴──────────────────┴────────────────────┴──────────────────┴───────────────┴───────────────┴─────────────────┴──────────────────┘
                                                                                                │
                                                                                      0053_mockscreen_merge  (head)
```

| 0052 revision | Tables created | Columns added |
| --- | --- | --- |
| `0052_access_team_fields` | - | 2 (team manager, active flag) |
| `0052_clients_workspace` | `client_engagement_members`, `company_master_history` | 9 |
| `0052_compliance_xbrl_validation` | `xbrl_validation_runs`, `xbrl_validation_results` | 4 |
| `0052_directors_txn_transfer` | - | 7 (share transfer fields on `share_capital_transactions`) |
| `0052_documents_slice` | `document_templates`, `document_template_versions` | 11 |
| `0052_mca_filing_dsc_ext` | `mca_form_instance_attachments`, `filing_resubmission_issues`, `dsc_usage_logs` | 2 |
| `0052_meetings_records` | `meeting_minutes_versions`, `meeting_minutes_comments` | 7 |
| `0052_settings_tenant_settings` | `tenant_settings` | 0 |
| `0052_shell_notifications` | `notifications` | 0 |

Other conventions:

- Migrations are hand-written (`op.create_table`, `op.create_index`, `op.add_column`); the
  `downgrade()` of a feature migration drops its tables in reverse order (for example
  `0012_financial_year` drops `financial_year_readiness` then `entity_financial_years`).
- `migrations/env.py` widens `alembic_version.version_num` to `varchar(255)` before running,
  because the descriptive revision IDs exceed Alembic's default 32 characters, and reads the URL
  from `settings.database_url` rather than `alembic.ini`.
- Commands (not executed in this review): `cd backend && python -m alembic upgrade head`,
  `alembic heads` (expected single head `0053_mockscreen_merge`), `alembic downgrade -1`.

### Table families by domain

197 tables, grouped by the batch that owns them (full lists in each spec's `DATABASE.md`):

| Family | Tables | Spec |
| --- | --- | --- |
| Identity and sessions | `users`, `auth_sessions`, `password_reset_tokens` | PR-002 |
| Tenancy | `tenants`, `tenant_memberships`, `tenant_settings` | PR-003, settings slice |
| Access (roles, teams, invitations) | `roles`, `permissions`, `role_permissions`, `invitations`, `teams`, `team_members`, `access_reviews` | PR-004, PR-048 |
| Enterprise RBAC | `rbac_roles`, `rbac_permissions`, `rbac_role_permissions`, `rbac_membership_roles`, `rbac_permission_sets`, `rbac_permission_set_items`, `rbac_history` | PR-047 |
| Clients | `client_groups`, `clients`, `client_contacts`, `client_engagements`, `client_engagement_members` | PR-005 |
| Entity master | `entities`, `entity_addresses`, `entity_registrations`, `entity_financial_year_settings` | PR-006 |
| Company master | `company_profiles`, `company_capital_profiles`, `company_mca_sync_states`, `company_master_history`, `company_office_history` | PR-007 |
| LLP master | `llp_profiles`, `llp_partners`, `llp_agreements`, `llp_contribution_profiles`, `llp_mca_sync_states` | PR-008 |
| Directors / KMP | `director_kmp_people`, `director_kmp_appointments`, `director_kmp_disclosures`, `director_kmp_compliance_status`, `other_directorships` | PR-009 |
| Shareholders | `shareholder_people`, `shareholder_memberships`, `shareholder_holdings`, `shareholder_holding_history`, `shareholder_joint_holders`, `shareholder_nominees`, `shareholder_beneficial_owners` | PR-010 |
| Professionals | `professionals`, `professional_certifications`, `professional_entity_appointments` | PR-011 |
| Financial years | `entity_financial_years`, `financial_year_readiness` | PR-012 |
| Documents | `documents`, `document_versions`, `document_requests`, `document_templates`, `document_template_versions` | PR-013, documents slice |
| Compliance engine and calendar | `compliance_rules`, `compliance_rule_applicability`, `compliance_items`, `compliance_item_history`, `compliance_calendar_events`, `compliance_reminder_rules`, `compliance_reminder_history` | PR-014, PR-015 |
| Work and workflow | `work_tasks`, `task_reviews`, `task_approvals`, `workflow_definitions`, `workflow_runs` | PR-016 |
| MCA forms and validation | `mca_form_definitions`, `mca_form_versions`, `mca_form_fields`, `mca_form_attachment_rules`, `mca_form_signatory_rules`, `mca_form_instances`, `mca_form_instance_attachments`, `form_validation_rules`, `validation_rules`, `validation_runs`, `validation_results` | PR-017, PR-018 |
| Filing workspaces and register | `annual_filing_workspaces`, `annual_filing_checklist_items`, `annual_filing_history`, `event_filing_workspaces`, `event_filing_checklist_items`, `event_filing_history`, `filing_register`, `filing_status_history`, `filing_resubmission_issues`, `filing_references`, `filing_reference_history` | PR-019 to PR-022 |
| DSC | `dsc_certificates`, `dsc_entity_links`, `dsc_history`, `dsc_usage_logs` | PR-023 |
| Meetings, resolutions, minutes | `meetings`, `meeting_agenda_items`, `meeting_attendees`, `meeting_history`, `meeting_minutes`, `meeting_minutes_versions`, `meeting_minutes_comments`, `resolutions`, `resolution_history` | PR-024, PR-025 |
| Statutory registers, capital, certificates | `statutory_registers`, `statutory_register_entries`, `statutory_register_history`, `share_classes`, `share_capital_profiles`, `share_capital_transactions`, `share_capital_history`, `share_certificates`, `share_certificate_history` | PR-026 to PR-028 |
| LLP compliance | `llp_compliance_workspaces`, `llp_compliance_checklist_items`, `llp_compliance_history` | PR-029 |
| XBRL and financials | `xbrl_workspaces`, `xbrl_fact_mappings`, `xbrl_validation_runs`, `xbrl_validation_results`, `xbrl_history`, `financial_statements`, `financial_statement_lines`, `financial_statement_history`, `fixed_assets`, `fixed_asset_history` | PR-030 to PR-032 |
| MCA integration and public documents | `mca_connections`, `mca_sync_jobs`, `mca_snapshots`, `mca_sync_history`, `public_documents`, `public_document_history` | PR-033, PR-034 |
| Regulatory updates and schemes | `regulatory_updates`, `regulatory_update_impacts`, `regulatory_update_history`, `schemes`, `scheme_entities`, `scheme_milestones`, `scheme_history` | PR-035, PR-036 |
| Communications, billing, reports | `communication_threads`, `communication_messages`, `communication_recipients`, `communication_history`, `billing_invoices`, `billing_invoice_lines`, `billing_payments`, `billing_history`, `report_definitions`, `report_runs`, `report_exports`, `report_schedules` | PR-037 to PR-039 |
| Client portal | `client_portal_users`, `client_portal_entity_access`, `client_portal_document_shares`, `client_portal_activity` | PR-040 |
| AI (jobs and human review) | `ai_extraction_jobs`, `ai_extraction_fields`, `ai_extraction_history`, `ai_form_check_jobs`, `ai_form_check_issues`, `ai_form_check_history`, `ai_drafting_jobs`, `ai_drafting_versions`, `ai_drafting_history`, `ai_compliance_sessions`, `ai_compliance_messages`, `ai_compliance_history` | PR-041 to PR-044 |
| Automation and integrations | `automation_rules`, `automation_runs`, `automation_history`, `integration_connections`, `integration_runs`, `integration_history` | PR-045, PR-046 |
| Security, observability, readiness, release | `security_events`, `security_audit_events`, `security_history`, `observability_services`, `observability_metrics`, `observability_alerts`, `observability_errors`, `observability_job_runs`, `observability_history`, `production_readiness_assessments`, `production_readiness_checks`, `production_readiness_blockers`, `production_readiness_evidence`, `production_readiness_history`, `release_acceptances`, `release_acceptance_criteria`, `release_acceptance_evidence`, `release_acceptance_decisions`, `release_acceptance_history` | PR-048 to PR-051 |
| Shell | `notifications` | shell slice |

18 files in `backend/app/models/` are 2-line scaffold placeholders that define no table:
`audit_log.py`, `auditor.py`, `billing.py`, `company.py`, `compliance.py`, `director.py`, `dsc.py`,
`filing.py`, `financial_year.py`, `form_definition.py`, `form_submission.py`, `llp.py`,
`register.py`, `shareholder.py`, `srn.py`, `task.py`, `workflow.py`, `xbrl.py`. The real tables
live in the longer-named files (`dsc_certificate.py`, `filing_record.py`, `entity_financial_year.py`,
and so on). There is no `audit_logs` table; the closest is `security_audit_events`.

### Findings from the PR-055 database integrity audit

Source: `docs/audits/pr055-database-integrity.md` (generated 2026-10-03T03:07Z by
`scripts/audit/`; 60 revisions, single head `0053_mockscreen_merge`, 197 tables, 197 models).
Overall status **PASS_WITH_REVIEW**: 0 critical, 0 high, 12 medium, 33 low.

| Category | Severity | Count | What it means |
| --- | --- | --- | --- |
| `TENANT_SCOPE` | Medium | 12 | `users`, `auth_sessions`, `password_reset_tokens`, `permissions`, `role_permissions`, `team_members` have no `tenant_id`; each is reported once from its migration and once from its model. All six are the by-design global or join tables listed above; the finding is a review item, not a defect, but the join tables rely on their parents for scoping |
| `INDEX_COVERAGE` | Low | 33 | Foreign-key columns without an explicit index. 19 of them point at `users.id` (`uploaded_by_id`, `created_by_id`, `changed_by_id`, `reviewer_user_id`, `updated_by_user_id`, ...); the rest at `shareholder_memberships.id` (3), `roles.id` (2), `entity_financial_years.id` (2: `entity_financial_years.prior_financial_year_id`, `mca_form_instances.financial_year_id`), and one each at `share_capital_transactions`, `resolutions`, `rbac_permissions`, `permissions`, `event_filing_workspaces`, `documents`, `compliance_items`. No `tenant_id` column is unindexed |

The audit reports no model / migration drift. It is a source-level check and does not prove that
the migrations apply cleanly.

## Gaps

| Gap | Detail | Proposed direction |
| --- | --- | --- |
| No database-level tenant isolation | Isolation depends on every query adding `tenant_id == context.tenant.id` | PostgreSQL row-level security keyed on a session variable set from `TenantContext` (`Planned`; see [multi-tenancy](multi-tenancy.md)) |
| Free-text status columns | No `CHECK`, enum or lookup table; typos or lower-case values can be stored by any code path that forgets `.upper()` | Per-module `CHECK` constraints or lookup tables generated from the status constants, added by migration |
| JSON stored as `Text` | `*_json` columns cannot be indexed or queried in SQL | Migrate to `JSONB` where the payload is queried (MCA snapshots, audit before/after) |
| History is append-only by convention | No trigger or privilege prevents `UPDATE`/`DELETE` on `*_history` and `security_audit_events`; the hash-chain columns are never populated | Revoke `UPDATE`/`DELETE` for the application role on history tables; compute `event_hash` in a central audit service |
| Inconsistent actor attribution | User FK in some history tables, free-text `actor_reference` in others, none in most | One `actor_user_id` FK (indexed) plus `actor_membership_id` on every history row, populated from `TenantContext` |
| Python-side timestamps and UUIDs | `created_at` / `updated_at` default to naive `datetime.utcnow` in the ORM; tables created by migrations `0002`–`0029` have no `server_default`, so rows inserted outside the ORM get no timestamps there; no primary key has a server default | `server_default=sa.text("now()")` and `gen_random_uuid()` across tables, and `datetime.now(timezone.utc)` in the mixin |
| 33 unindexed foreign keys | See PR-055 | One corrective migration adding `ix_<table>_<column>` for each |
| No pagination support in schema or API | Lists return every row of a tenant | Covered in [backend-architecture](backend-architecture.md) |
| Legacy placeholder model files | 18 empty files beside the real models invite confusion | Delete them in a cleanup batch (no migration needed) |
| No retention or archival design | Nothing distinguishes operational rows from permanent compliance history | Define retention classes per family; permanent for filings, SRNs, registers, audit |

## Related

- [overview.md](overview.md), [backend-architecture.md](backend-architecture.md), [multi-tenancy.md](multi-tenancy.md)
- Database docs: [../database/schema-overview.md](../database/schema-overview.md),
  [../database/tenancy.md](../database/tenancy.md), [../database/audit.md](../database/audit.md),
  [../database/migrations.md](../database/migrations.md)
- Audit: [../audits/pr055-database-integrity.md](../audits/pr055-database-integrity.md),
  [../audits/README.md](../audits/README.md)
- Specs: [PR-001-foundation](../../specs/PR-001-foundation/README.md),
  [PR-002-authentication](../../specs/PR-002-authentication/README.md),
  [PR-003-tenancy](../../specs/PR-003-tenancy/README.md),
  [PR-012-financial-year](../../specs/PR-012-financial-year/README.md),
  [PR-023-dsc](../../specs/PR-023-dsc/README.md),
  [PR-048-audit-security](../../specs/PR-048-audit-security/README.md),
  [PR-055-database-integrity](../../specs/PR-055-database-integrity/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

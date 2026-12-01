# Schema overview

This document is the map of the PracROC PostgreSQL schema: every table, grouped by domain, with the Alembic migration that creates it and the spec folder that owns it, followed by the conventions every table follows (keys, timestamps, naming, status columns) and the gaps between the schema as built and the platform rules. It is written for backend engineers and reviewers who need to find a table quickly or add a new one consistently. It was produced by a static read of `backend/migrations/versions/` and `backend/app/models/` on 2026-10-03; nothing was executed.

---

## Counts

| Measure | Value | Source |
| --- | --- | --- |
| Tables created by migrations | 197 | `grep -A1 op.create_table backend/migrations/versions/*.py` |
| Real ORM model files | 197 | `backend/app/models/*.py` minus `__init__.py`, `base.py` and 18 two-line scaffold files (`audit_log.py`, `auditor.py`, `billing.py`, `company.py`, `compliance.py`, `director.py`, `dsc.py`, `filing.py`, `financial_year.py`, `form_definition.py`, `form_submission.py`, `llp.py`, `register.py`, `shareholder.py`, `srn.py`, `task.py`, `workflow.py`, `xbrl.py`) |
| Migration revisions | 60 | `0002` … `0051` linear, nine `0052_*` branches, `0053_mockscreen_merge` head |
| Tables with `tenant_id` | 189 | see [tenancy.md](tenancy.md) |
| Tables without `tenant_id` | 8 | `users`, `auth_sessions`, `password_reset_tokens`, `tenants`, `permissions`, `role_permissions`, `team_members`, `rbac_permissions` |
| Per-module `*_history` tables | 36 | see [audit.md](audit.md) |
| `*_json` columns stored as `Text` | 52 | no `JSONB` column exists |

The PR-055 audit report (`docs/audits/pr055-database-integrity.md`, generated 2026-10-03) inventories the same 60 revisions, 197 tables and 197 models and reports a single head, `0053_mockscreen_merge`.

---

## Tables by domain

Migration files live in `backend/migrations/versions/`. Spec folders live in `specs/`. The `0052_*` migrations are the 2026-10-03 "mock-screen alignment" slices; they have no spec folder of their own, so the nearest module spec and the mock-screen folder under `specs/mockscreens/` are given.

### Identity, tenancy and access

| Migration | Spec | Tables |
| --- | --- | --- |
| `0002_authentication.py` | PR-002-authentication | `users`, `auth_sessions`, `password_reset_tokens` |
| `0003_multitenancy.py` | PR-003-tenancy | `tenants`, `tenant_memberships` |
| `0004_users_access.py` | PR-004-users-access | `permissions`, `roles`, `role_permissions`, `invitations`, `teams`, `team_members` (also adds `tenant_memberships.role_id`) |
| `0047_enterprise_rbac.py` | PR-047-enterprise-rbac | `rbac_permissions`, `rbac_roles`, `rbac_permission_sets`, `rbac_role_permissions`, `rbac_permission_set_items`, `rbac_membership_roles`, `rbac_history` |
| `0052_access_team_fields.py` | PR-004-users-access (`mockscreens/23-users-access`) | no new table; adds `teams.manager_membership_id`, `teams.is_active`, indexes on `team_members` |
| `0052_settings_tenant_settings.py` | PR-003-tenancy (`mockscreens/24-settings`) | `tenant_settings` |
| `0052_shell_notifications.py` | PR-001-foundation (`mockscreens/01-global-shell`) | `notifications` |

### Clients and entity master

| Migration | Spec | Tables |
| --- | --- | --- |
| `0005_client_management.py` | PR-005-client-management | `client_groups`, `clients`, `client_contacts`, `client_engagements` |
| `0006_entity_master.py` | PR-006-entity-master | `entities`, `entity_addresses`, `entity_registrations`, `entity_financial_year_settings` |
| `0007_company_master.py` | PR-007-company-master | `company_profiles`, `company_office_history`, `company_capital_profiles`, `company_mca_sync_states` |
| `0008_llp_master.py` | PR-008-llp-master | `llp_profiles`, `llp_partners`, `llp_contribution_profiles`, `llp_agreements`, `llp_mca_sync_states` |
| `0009_directors_kmp.py` | PR-009-directors-kmp | `director_kmp_people`, `director_kmp_appointments`, `director_kmp_compliance_status`, `director_kmp_disclosures`, `other_directorships` |
| `0010_shareholders.py` | PR-010-shareholders | `shareholder_people`, `shareholder_memberships`, `shareholder_holdings`, `shareholder_joint_holders`, `shareholder_nominees`, `shareholder_beneficial_owners`, `shareholder_holding_history` |
| `0011_auditors_professionals.py` | PR-011-auditors-professionals | `professionals`, `professional_entity_appointments`, `professional_certifications` |
| `0012_financial_year.py` | PR-012-financial-year | `entity_financial_years`, `financial_year_readiness` |
| `0052_clients_workspace.py` | PR-005-client-management, PR-007-company-master (`mockscreens/02-clients`, `03-entities`) | `client_engagement_members`, `company_master_history` (also adds columns on `client_groups`, `clients`, `client_contacts`, `client_engagements`) |

### Documents

| Migration | Spec | Tables |
| --- | --- | --- |
| `0013_documents.py` | PR-013-documents | `documents`, `document_versions`, `document_requests` |
| `0034_public_documents.py` | PR-034-public-documents | `public_documents`, `public_document_history` |
| `0052_documents_slice.py` | PR-013-documents (`mockscreens/14-documents`) | `document_templates`, `document_template_versions` (also adds columns on `regulatory_updates`, `regulatory_update_impacts`, `schemes`) |

### Compliance engine and workflow

| Migration | Spec | Tables |
| --- | --- | --- |
| `0014_compliance_engine.py` | PR-014-compliance-engine | `compliance_rules`, `compliance_rule_applicability`, `compliance_items`, `compliance_item_history` |
| `0015_compliance_calendar_reminders.py` | PR-015-compliance-calendar-reminders | `compliance_calendar_events`, `compliance_reminder_rules`, `compliance_reminder_history` |
| `0016_workflow_tasks.py` | PR-016-workflow-tasks | `workflow_definitions`, `workflow_runs`, `work_tasks`, `task_reviews`, `task_approvals` |

### MCA form engine and validation

| Migration | Spec | Tables |
| --- | --- | --- |
| `0017_mca_form_engine.py` | PR-017-mca-form-engine | `mca_form_definitions`, `mca_form_versions`, `mca_form_fields`, `mca_form_attachment_rules`, `mca_form_signatory_rules`, `mca_form_instances` |
| `0018_validation_engine.py` | PR-018-validation-engine | `validation_rules`, `form_validation_rules`, `validation_runs`, `validation_results` |
| `0052_mca_filing_dsc_ext.py` | PR-017-mca-form-engine, PR-021-filing-register, PR-023-dsc (`mockscreens/06-mca-roc`, `07-dsc`) | `mca_form_instance_attachments`, `filing_resubmission_issues`, `dsc_usage_logs` (also adds `dsc_certificates.custodian_name`, `storage_location`) |

### Filing workspaces and filing register

| Migration | Spec | Tables |
| --- | --- | --- |
| `0019_annual_filing.py` | PR-019-annual-filing | `annual_filing_workspaces`, `annual_filing_checklist_items`, `annual_filing_history` |
| `0020_event_filing.py` | PR-020-event-filing | `event_filing_workspaces`, `event_filing_checklist_items`, `event_filing_history` |
| `0021_filing_register.py` | PR-021-filing-register | `filing_register`, `filing_status_history` |
| `0022_srn_challan_ack.py` | PR-022-srn-challan-ack | `filing_references`, `filing_reference_history` |
| `0029_llp_compliance.py` | PR-029-llp-compliance | `llp_compliance_workspaces`, `llp_compliance_checklist_items`, `llp_compliance_history` |

### Company secretarial

| Migration | Spec | Tables |
| --- | --- | --- |
| `0023_dsc.py` | PR-023-dsc | `dsc_certificates`, `dsc_entity_links`, `dsc_history` |
| `0024_meetings.py` | PR-024-meetings | `meetings`, `meeting_attendees`, `meeting_agenda_items`, `meeting_history` |
| `0025_resolutions_minutes.py` | PR-025-resolutions-minutes | `resolutions`, `meeting_minutes`, `resolution_history` |
| `0026_statutory_registers.py` | PR-026-statutory-registers | `statutory_registers`, `statutory_register_entries`, `statutory_register_history` |
| `0027_share_capital.py` | PR-027-share-capital | `share_capital_profiles`, `share_classes`, `share_capital_transactions`, `share_capital_history` |
| `0028_share_certificates.py` | PR-028-share-certificates | `share_certificates`, `share_certificate_history` |
| `0052_directors_txn_transfer.py` | PR-027-share-capital (`mockscreens/05-share-capital`) | no new table; adds transfer columns and two FKs to `shareholder_people` on `share_capital_transactions` |
| `0052_meetings_records.py` | PR-024-meetings, PR-025-resolutions-minutes (`mockscreens/08-meetings`) | `meeting_minutes_versions`, `meeting_minutes_comments` (also adds `version_number` columns on `meeting_minutes`, `resolutions`, `resolution_history`) |

### Financial reporting

| Migration | Spec | Tables |
| --- | --- | --- |
| `0030_xbrl.py` | PR-030-xbrl | `xbrl_workspaces`, `xbrl_fact_mappings`, `xbrl_history` |
| `0031_financial_statements.py` | PR-031-financial-statements | `financial_statements`, `financial_statement_lines`, `financial_statement_history` |
| `0032_fixed_assets.py` | PR-032-fixed-assets | `fixed_assets`, `fixed_asset_history` |
| `0052_compliance_xbrl_validation.py` | PR-030-xbrl (`mockscreens/11-xbrl`) | `xbrl_validation_runs`, `xbrl_validation_results` (also adds review columns on `xbrl_fact_mappings`) |

### MCA integration, regulatory intelligence, schemes, integrations

| Migration | Spec | Tables |
| --- | --- | --- |
| `0033_mca_integration.py` | PR-033-mca-integration | `mca_connections`, `mca_sync_jobs`, `mca_snapshots`, `mca_sync_history` |
| `0035_regulatory_updates.py` | PR-035-regulatory-updates | `regulatory_updates`, `regulatory_update_impacts`, `regulatory_update_history` |
| `0036_schemes.py` | PR-036-schemes | `schemes`, `scheme_entities`, `scheme_milestones`, `scheme_history` |
| `0046_integrations.py` | PR-046-integrations | `integration_connections`, `integration_runs`, `integration_history` |

### Practice operations

| Migration | Spec | Tables |
| --- | --- | --- |
| `0037_communications.py` | PR-037-communications | `communication_threads`, `communication_messages`, `communication_recipients`, `communication_history` |
| `0038_billing.py` | PR-038-billing | `billing_invoices`, `billing_invoice_lines`, `billing_payments`, `billing_history` |
| `0039_mis_reports.py` | PR-039-mis-reports | `report_definitions`, `report_schedules`, `report_runs`, `report_exports` |
| `0040_client_portal.py` | PR-040-client-portal | `client_portal_users`, `client_portal_entity_access`, `client_portal_document_shares`, `client_portal_activity` |
| `0045_automation.py` | PR-045-automation | `automation_rules`, `automation_runs`, `automation_history` |

### AI modules

| Migration | Spec | Tables |
| --- | --- | --- |
| `0041_ai_extraction.py` | PR-041-ai-extraction | `ai_extraction_jobs`, `ai_extraction_fields`, `ai_extraction_history` |
| `0042_ai_form_checker.py` | PR-042-ai-form-checker | `ai_form_check_jobs`, `ai_form_check_issues`, `ai_form_check_history` |
| `0043_ai_drafting.py` | PR-043-ai-drafting | `ai_drafting_jobs`, `ai_drafting_versions`, `ai_drafting_history` |
| `0044_ai_compliance.py` | PR-044-ai-compliance-assistant | `ai_compliance_sessions`, `ai_compliance_messages`, `ai_compliance_history` |

### Security, observability and release governance

| Migration | Spec | Tables |
| --- | --- | --- |
| `0048_audit_security.py` | PR-048-audit-security | `security_audit_events`, `security_events`, `access_reviews`, `security_history` |
| `0049_observability.py` | PR-049-observability | `observability_services`, `observability_metrics`, `observability_job_runs`, `observability_errors`, `observability_alerts`, `observability_history` |
| `0050_prod_readiness.py` | PR-050-production-readiness | `production_readiness_assessments`, `production_readiness_checks`, `production_readiness_blockers`, `production_readiness_evidence`, `production_readiness_history` |
| `0051_release_acceptance.py` | PR-051-release-acceptance | `release_acceptances`, `release_acceptance_criteria`, `release_acceptance_decisions`, `release_acceptance_evidence`, `release_acceptance_history` |

PR-052 to PR-060 are hardening batches and create no tables.

---

## Conventions (current implementation)

### Declarative base and naming

`backend/app/models/base.py` defines one `MetaData` with this naming convention, and every model inherits `Base`:

```python
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
```

Migrations name indexes and unique constraints explicitly and follow the same shape: `ix_<table>_<column>` (for example `ix_entities_tenant_id`) and `uq_<table>_<meaning>` (for example `uq_entities_tenant_entity_code`). A few long names are abbreviated by hand: `ix_entity_fy_settings_tenant_id`, `ix_llp_compliance_checklist_tenant_id`, `ix_prod_readiness_assessments_tenant_id`, `fk_sc_txn_from_shareholder_id_shareholder_people`. Foreign keys declared with `sa.ForeignKeyConstraint` inside `op.create_table` take the convention name `fk_<table>_<column>_<referred_table>`.

### Keys

- Every table has a single-column primary key `id` of type `postgresql.UUID(as_uuid=True)`. The ORM supplies the value (`default=uuid.uuid4`); there is no database-side default, so rows inserted by raw SQL must supply an id.
- Foreign keys are UUID columns with an explicit `ondelete`. The dominant policy is `CASCADE` from the owning parent (`tenants`, `entities`, workspaces, jobs) and `SET NULL` for optional references (users as actors, financial years, compliance items). `RESTRICT` is used only where a definition must outlive its instances: `workflow_runs.workflow_definition_id`, `mca_form_instances.form_version_id`, `share_certificates.share_class_id`.
- Tenant-owned rows carry `tenant_id` with `ForeignKey("tenants.id", ondelete="CASCADE")` and an index. Business-key uniqueness on tenant-owned tables leads with `tenant_id`, for example `uq_clients_tenant_client_code`, `uq_roles_tenant_name`, `uq_entity_financial_years_tenant_entity_label`. Child-scoped constraints are the exception: they are unique within a tenant-owned parent instead (`uq_client_engagement_members_engagement_user`, `uq_document_template_versions_template_number`, `uq_ai_drafting_version_job_number`, `uq_ai_extraction_field_job_key`, `uq_client_portal_entity_access_user_entity`), and the global tables use plain keys (`uq_users_email`, `uq_permissions_code`, `uq_rbac_permission_code`).

### Timestamps

`TimestampMixin` in `base.py` adds `created_at` and `updated_at` as `DateTime(timezone=True)`, `nullable=False`, with Python-side `default=datetime.utcnow` and `onupdate=datetime.utcnow`. Consequences:

- Migrations `0002` to `0029` declare the two columns `NOT NULL` without a server default; a row inserted into those tables outside the ORM fails unless it supplies both.
- Migrations `0030` to `0051` and the `0052_*` migrations declare `server_default=sa.text("now()")` on the timestamp columns, so those tables accept raw inserts.
- `datetime.utcnow` yields a naive value that PostgreSQL interprets in the session time zone when stored into `timestamptz`; the API process must run in UTC for the stored instants to be correct.
- Pure link or catalogue tables carry no timestamps: `permissions`, `role_permissions`, `team_members`. `auth_sessions`, `password_reset_tokens` and `notifications` have `created_at` only.

### Status and enumeration columns

No table uses a PostgreSQL enum, `sa.Enum` or a `CheckConstraint`. Status columns are `String(40)` (occasionally `String(60)`) with a `server_default` that is the initial state, for example `compliance_items.status` → `UPCOMING`, `work_tasks.status` → `OPEN`, `filing_register.filing_status` → `DRAFT`, `mca_form_instances.status` → `DRAFT`. Routers upper-case incoming values (`payload.status.upper()`) and a few define small sets such as `DONE_STATUSES` in `backend/app/api/v1/compliance.py`; the allowed vocabulary is otherwise not enforced by the database. See [compliance-model.md](compliance-model.md) and [form-model.md](form-model.md) for the values actually used.

### Structured data

Structured payloads are stored as JSON text in `Text` columns named `*_json` (52 columns: `schema_json`, `applicability_json`, `validation_json`, `before_json`, `after_json`, `details_json`, `values_json`, …). They are opaque to the database; no GIN index or JSON path query exists.

### Numeric and date columns

Money and capital use `Numeric(18, 2)` or `Numeric(14, 2)`; percentages use `Numeric(10, 6)` or `Numeric(8, 4)`; face values `Numeric(12, 4)`. Statutory dates are `Date`; instants are `DateTime(timezone=True)`. Some counts inherited from MCA master data are deliberately strings (`entities.authorised_capital`, `company_profiles.number_of_members`, `shareholder_holdings.shares_held`) because the import source is free text.

### Model files

One SQLAlchemy model file per table in `backend/app/models/`, named after the model rather than the table where they differ (`filing_record.py` → `filing_register`, `director_kmp_person.py` → `director_kmp_people`, `shareholder_person.py` → `shareholder_people`). `backend/app/models/__init__.py` imports every real model so that `Base.metadata` is complete for Alembic autogenerate comparison in `backend/migrations/env.py`.

---

## Gaps against the target design

1. **Vocabulary is not enforced.** Status, priority, type and channel columns accept any string. Target: PostgreSQL enums or `CHECK` constraints generated from the versioned rule and form definitions, or at minimum a shared constants module referenced by both schema and routers. `Planned`.
2. **JSON is opaque.** `*_json` payloads are `Text`. Target: `JSONB` with schema validation at the API layer and GIN indexes where searched (`security_audit_events.metadata_json`, `mca_form_versions.schema_json`). `Planned`.
3. **No central audit table is written by the application** for most mutations; 36 per-module history tables and `security_audit_events` coexist. See [audit.md](audit.md).
4. **No database-side tenant guard.** Isolation relies on router `where(tenant_id == context.tenant.id)` clauses; there is no row-level security policy. See [tenancy.md](tenancy.md).
5. **Timestamps depend on the ORM.** Tables created by `0002` to `0029` have no server default, and `datetime.utcnow` is naive. Target: `server_default=now()` everywhere and `datetime.now(timezone.utc)` in `TimestampMixin`.
6. **Legacy scaffold models** (`audit_log.py`, `filing.py`, `srn.py`, …) remain as two-line files beside the real models; they map to no table and should be removed or implemented.
7. **Several foreign keys have no index** (33 LOW findings in PR-055, for example `work_tasks.created_by_user_id`, `mca_form_instances.compliance_item_id`, `share_certificates.source_transaction_id`). See [migrations.md](migrations.md).

---

## Related

- [tenancy.md](tenancy.md), [audit.md](audit.md), [entity-model.md](entity-model.md), [compliance-model.md](compliance-model.md), [form-model.md](form-model.md), [migrations.md](migrations.md)
- [../architecture/database-architecture.md](../architecture/database-architecture.md), [../architecture/multi-tenancy.md](../architecture/multi-tenancy.md)
- [../audits/pr055-database-integrity.md](../audits/pr055-database-integrity.md)
- Specs: [PR-001-foundation](../../specs/PR-001-foundation/README.md), [PR-003-tenancy](../../specs/PR-003-tenancy/README.md), [PR-055-database-integrity](../../specs/PR-055-database-integrity/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

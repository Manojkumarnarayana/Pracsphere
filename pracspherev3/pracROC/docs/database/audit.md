# Audit

This document explains how PracROC records change history in the database today — 36 per-module `*_history` tables, a handful of version and log tables, and the PR-048 `security_audit_events` / `security_events` tables — and contrasts that with the target: one immutable, tenant-scoped, hash-chained audit trail that every sensitive mutation writes to. It lists the tables and their key columns, states what the platform rules require to be audited, and describes how actor fields are stamped (and where they still come from the client). It is for backend engineers writing mutations and for security reviewers. Static review of the working tree on 2026-10-03; nothing was executed.

---

## Platform requirement

Rule 4 of `CLAUDE.md` / `AGENTS.md`: *audit sensitive / compliance-relevant mutations*. Rule 6: *never overwrite filing evidence*. Rule 9: *preserve historical form and rule versions; store source provenance*. Rule 5: *AI-derived data needs human review before it becomes statutory data*, which implies the review decision is itself an auditable event. The core flow ends in "Audit trail → Permanent compliance history", so the audit store is a product feature (the firm's defence file), not only a security control.

---

## Current implementation

### Three mechanisms coexist

| Mechanism | Tables | Written by | Readable through |
| --- | --- | --- | --- |
| Per-module status history | 36 `*_history` tables (list below) | the module router, on create / status change, plus a `POST …/history` endpoint in most modules | `GET …/history` per module |
| Security audit trail (PR-048) | `security_audit_events` | `auth.py` (account events), `access.py` (team / invitation / member changes), `directors_kmp.py` (appointment field changes), `settings.py` (tenant settings changes, read back by `GET /api/v1/settings/changes`), and `POST /api/v1/security/audit-events` for clients | `GET /api/v1/security/audit-events` with `q`, `entity_id`, `event_category`, `event_type`, `module_code` filters |
| Version / log tables | `document_versions`, `document_template_versions`, `meeting_minutes_versions`, `ai_drafting_versions`, `mca_form_versions`, `dsc_usage_logs`, `client_portal_activity`, `shareholder_holding_history`, `company_office_history`, `company_master_history` | module routers and `backend/app/services/company_master_service.py` | module `GET` endpoints |

There is **no central audit service**: `backend/app/audit/{events,middleware,service}.py` are two-line placeholders and `backend/app/models/audit_log.py` is a one-line comment with no table. Nothing writes to a common table automatically; each router decides what to record.

### Per-module history tables

Most share the shape `id, tenant_id (FK tenants CASCADE, indexed), <parent>_id (FK CASCADE, indexed), event_type String(80), from_status, to_status String(40), event_at DateTime(tz), notes Text, created_at, updated_at`. The table below lists what differs; `compliance_reminder_history`, `company_office_history` and `shareholder_holding_history` do not follow the status-transition shape at all, and `rbac_history` has no `from_status` / `to_status`.

| Table (migration) | Parent FK | Actor column | Extra columns |
| --- | --- | --- | --- |
| `compliance_item_history` (0014) | `compliance_item_id` | `changed_by_id` → users | — |
| `compliance_reminder_history` (0015) | `compliance_item_id`, `reminder_rule_id` | none | `channel`, `reminder_status`, `recipient`, `scheduled_at`, `sent_at`, `provider_reference`, `error_message` (a delivery log, not a status history) |
| `annual_filing_history` (0019) | `workspace_id` | `user_id` → users | — |
| `event_filing_history` (0020) | `workspace_id` | `user_id` → users | — |
| `filing_status_history` (0021) | `filing_id` → `filing_register` | **none** | `srn`, `challan_number`, `acknowledgement_number` |
| `filing_reference_history` (0022) | `filing_reference_id` | **none** | `srn`, `challan_number`, `acknowledgement_number` |
| `dsc_history` (0023) | `dsc_id` | none | `related_reference_type`, `related_reference_id` |
| `meeting_history` (0024) | `meeting_id` | none | — |
| `resolution_history` (0025, +0052) | `resolution_id` | `actor_name` String(240) (added by `0052_meetings_records.py`) | `version_number`, `previous_subject`, `previous_resolution_text` |
| `statutory_register_history` (0026), `share_capital_history` (0027), `share_certificate_history` (0028), `llp_compliance_history` (0029), `xbrl_history` (0030), `financial_statement_history` (0031), `fixed_asset_history` (0032), `regulatory_update_history` (0035), `scheme_history` (0036), `communication_history` (0037), `billing_history` (0038), `ai_extraction_history` (0041), `ai_form_check_history` (0042), `ai_drafting_history` (0043), `ai_compliance_history` (0044), `automation_history` (0045), `integration_history` (0046) | module parent id | none | `related_reference_type`, `related_reference_id` |
| `mca_sync_history` (0033) | `sync_job_id` | none | `external_reference` |
| `public_document_history` (0034) | `public_document_id` | none | `external_reference`, `document_reference` |
| `rbac_history` (0047) | none (`subject_type`, `subject_reference`) | `actor_reference` String(180) | `details_json` |
| `security_history` (0048), `production_readiness_history` (0050), `release_acceptance_history` (0051) | none (`subject_type`, `subject_reference`) | `actor_reference` | `details_json` |
| `observability_history` (0049) | none (`subject_type`, `subject_reference`) | **none** | `details_json` |
| `company_master_history` (0052_clients_workspace) | `entity_id` | `actor_user_id` → users, `actor_name` | field-level: `field_name`, `field_label`, `old_value`, `new_value`, `mca_value`; indexed on `event_at` |
| `company_office_history` (0007) | `entity_id` | none | address columns, `effective_from`, `effective_to`, `related_form`, `related_srn` (a registered-office timeline) |
| `shareholder_holding_history` (0010) | `shareholder_id`, `membership_id` | none | `event_date`, `shares_before`, `shares_change`, `shares_after`, `percentage_after`, `reference` |

Observations:

- Only 9 of 36 carry an actor column; the other 27 carry none, and most of those record a bare status transition with free-text `notes`.
- The two filing histories — the tables closest to statutory evidence — have no actor column at all.
- No history table stores a before/after snapshot except `company_master_history` and `resolution_history`.
- Every history table has `updated_at` and an ORM model, so rows are technically mutable; no trigger, grant or constraint prevents `UPDATE`/`DELETE`. The API exposes only `GET` and `POST` for history (there are three `DELETE` routes in the whole API: `/access/teams/{team_id}`, `/access/teams/{team_id}/members/{membership_id}`, `/rbac/roles/{role_id}/permissions/{grant_id}`).

### `security_audit_events` (PR-048, `0048_audit_security.py`, model `security_audit_event.py`)

| Column | Type | Notes |
| --- | --- | --- |
| `id`, `tenant_id`, `entity_id` | UUID | `tenant_id` FK CASCADE indexed; `entity_id` FK `entities` SET NULL indexed |
| `event_category` | String(60) | indexed `ix_security_audit_events_category`; values written by code: `ACCOUNT`, `ACCESS`, `DATA_CHANGE`, `SETTINGS` |
| `event_type` | String(100) | indexed; values written by code: `PROFILE_UPDATED`, `PASSWORD_CHANGED`, `PASSWORD_CHANGE_FAILED`, `PASSWORD_RESET_COMPLETED`, `SESSION_REVOKED` (auth); `MEMBER_UPDATED`, `INVITATION_CREATED`, `INVITATION_REVOKED`, `TEAM_CREATED`, `TEAM_UPDATED`, `TEAM_DELETED`, `TEAM_MEMBER_ADDED`, `TEAM_MEMBER_REMOVED` (access); `DIRECTOR_KMP_APPOINTMENT_UPDATED` (directors); `TENANT_SETTINGS_UPDATED` (settings) |
| `event_at` | DateTime(tz) | set to `datetime.now(timezone.utc)` by code paths; taken from payload on the POST route |
| `actor_reference`, `membership_reference`, `request_reference`, `session_reference`, `device_reference` | String(180) | free text; code writes `str(user.id)` or the user's email (auth) and `str(membership.id)` |
| `ip_address` String(120), `user_agent` String(500) | | filled by `auth.py` code paths, or copied from the payload on the POST route |
| `module_code` | String(100) | `AUTH`, `ACCESS`, `DIRECTORS_KMP`, `SETTINGS`, or payload |
| `target_reference_type`, `target_reference_id` | String(80/180) | e.g. `user` / `DIRECTOR_KMP_APPOINTMENT` + id |
| `action`, `outcome` | String(120/60) | e.g. `UPDATE` / `SUCCESS` |
| `before_json`, `after_json`, `metadata_json` | Text | JSON text; `directors_kmp.py` and `settings.py` write before/after snapshots, `access.py` writes `metadata_json` details |
| `previous_event_hash`, `event_hash` | String(128) | **never computed by the server**; only copied from the POST payload (`backend/app/schemas/security.py`) |
| `notes` | Text | |

Routes (`backend/app/api/v1/security.py`, prefix `/api/v1`): `GET` and `POST /security/audit-events` (POST requires `membership_role` in `{owner, admin, superuser}` via `require_security_admin`; it validates `entity_id` against the tenant and upper-cases category/type/module/outcome). No update or delete route exists.

`security_events` (same migration) is an incident queue, not an audit log: `severity` default `INFO`, `status` default `OPEN`, `occurred_at`/`detected_at`/`resolved_at`, `assigned_to_reference`, `disposition`, `resolution_notes`; it has `PATCH /security/events/{event_id}`. `access_reviews` and `security_history` complete the PR-048 set.

### How actor fields are stamped

Root `SECURITY.md` states the rule: *actor fields (`created_by`, `uploaded_by`, `changed_by`, reviewer, approver) are taken from the authenticated session; values supplied in a request body are ignored.* As built:

| Pattern | Where | Example |
| --- | --- | --- |
| Session user id into a UUID FK | `compliance.py` (`changed_by_id=context.user.id`), `annual_filings.py` / `event_filings.py` (`user_id=context.user.id`), `work.py`, `documents.py` (`uploaded_by_id`, `created_by_id`), `company_master_service.py` (`actor_user_id`, `actor_name`) | `# Actor identity always comes from the authenticated session, never the payload.` |
| Session user id into a free-text reference | `access.py:_audit` (`actor_reference=str(context.user.id)`, `membership_reference=str(context.membership.id)`), `rbac.py:actor_reference(context)`, `directors_kmp.py` | `security_audit_events`, `rbac_history` |
| Session user's display name | `resolutions.py:actor_name(context)` → `changed_by_name`, `actor_name`, `author_name`, `resolved_by_name` | `meeting_minutes_versions`, `meeting_minutes_comments`, `resolution_history` |
| Email as actor | `auth.py:_record_account_event` (`actor_reference=user.email`, one row per active tenant membership); `settings.py` (`actor_reference=context.user.email`) | account events, tenant settings changes |
| **Client-supplied** | `POST /security/audit-events`, `POST /security/history`, `POST /security/events` (`actor_reference=payload.actor_reference`); `release_acceptance.py` (`reviewer_reference`, `approver_reference`); `ai_drafting.py` (`editor_reference`, `reviewer_reference`, with a fallback to the session user when omitted) | listed as a known gap in `SECURITY.md` |

`X-Request-ID` (from `backend/app/core/middleware.py`) is available to handlers but is not written into `request_reference` by any code path; it appears only in logs.

### Evidence immutability as built

- `documents` / `document_versions` (`0013`): `POST /documents/{id}/versions/upload` allocates the next `version_number`, writes the object under a new key built by `backend/app/services/documents/storage.py:build_storage_key(tenant_id, document_id, version_number, filename)`, stores a SHA-256 `checksum`, and only then moves `documents.current_version` / `storage_key` forward. Earlier versions are never rewritten. There is no delete route for documents or versions.
- `document_template_versions` (`0052_documents_slice`): `uq_document_template_versions_template_number`, `checksum`, `published_by_id`, `published_at`.
- `meeting_minutes_versions` and `resolution_history.previous_*` (`0052_meetings_records`): text of signed minutes and passed resolutions is versioned rather than overwritten.
- `mca_form_versions`: create-only through the API; see [form-model.md](form-model.md).
- `filing_register`, `filing_references`: SRN, challan and acknowledgement values are copied into every `filing_status_history` / `filing_reference_history` row, and both `PATCH /filings/{filing_id}` and `PATCH /filing-references/{reference_id}` refuse (409) to change an evidence value that is already set. The guard is router code only; no database constraint or trigger backs it.

---

## What must be audited (requirement)

Derived from the platform rules and the core flow; the "Today" column says whether any durable record is produced.

| Event class | Examples | Today |
| --- | --- | --- |
| Authentication and session | login success/failure, password change/reset, session revoke, token refresh | Partial: account events in `security_audit_events`; login failures only throttled and logged |
| Access administration | membership role change, invitation, team change, RBAC role/grant change, superuser acting without membership | Partial: `access.py` and `rbac.py` write events; superuser bypass not recorded |
| Master-data change on statutory fields | entity name, CIN/LLPIN, registered office, capital, director/KMP appointment, shareholder holding, auditor appointment | Partial: `company_master_history` (field level), `DIRECTOR_KMP_APPOINTMENT_UPDATED`, `company_office_history`, `shareholder_holding_history`; most other masters have none |
| Compliance lifecycle | rule change, item status change, due-date override, reminder sent | Partial: `compliance_item_history`; rule edits (`PATCH /compliance/rules/{rule_id}`) overwrite in place with no history |
| Workflow and maker-checker | task review / approval decisions, self-approval attempts | `task_reviews` / `task_approvals` rows exist; no history of decision changes; any member can set them (`SECURITY.md` known gap) |
| Form preparation and validation | form instance data change, version used, validation run and result | `validation_runs` / `validation_results` are kept per run; instance `data_json` edits are not versioned |
| Filing and evidence | status change, SRN/challan/acknowledgement capture, resubmission, document version upload | `filing_status_history`, `filing_reference_history` (no actor); `document_versions` (actor, checksum) |
| AI-derived data | extraction accepted into master data, AI draft approved, AI form-check issue dismissed | `ai_*_history` status rows; acceptance into statutory tables is not linked back to the AI job |
| Administrative | tenant settings change (`tenant_settings.version`, `updated_by_user_id`), integration credential change, data export | Partial: `settings.py` writes a `TENANT_SETTINGS_UPDATED` row with before/after JSON to `security_audit_events` and bumps `tenant_settings.version`; integration credential changes and exports are not recorded |

---

## Target design: immutable central audit trail

| # | Element | Design | Status |
| --- | --- | --- | --- |
| 1 | One table, one writer | Keep `security_audit_events` as the single trail (rename is optional) and implement `backend/app/audit/service.py:record(db, context, *, category, event_type, target, before, after, metadata)` that every router and service calls inside the same transaction as the mutation | Planned |
| 2 | Actor from session only | The service derives `actor_reference` (user id), `membership_reference`, `request_reference` (`X-Request-ID`), `ip_address` and `user_agent` from `TenantContext` and the request; the POST route stops accepting these fields from clients | Planned |
| 3 | Append-only storage | Revoke `UPDATE`/`DELETE` on the trail from the application role; add a `BEFORE UPDATE OR DELETE` trigger that raises; drop `updated_at` from the model so the ORM never issues an update | Planned |
| 4 | Hash chain | Compute `event_hash = sha256(previous_event_hash || canonical JSON of the row)` per tenant inside the service, under a per-tenant advisory lock; add `(tenant_id, created_at)` ordering index; provide a verification command and a scheduled check that records a `security_events` row on break | Planned |
| 5 | Structured payloads | `before_json` / `after_json` / `metadata_json` become `JSONB`; redact secrets (`password_hash`, tokens, DSC PINs) in the service, not in callers | Planned |
| 6 | Module histories become projections | Keep the `*_history` tables for module UIs but write them from the same service call (or derive them from the trail) so that no transition exists in a module history without a trail event; add actor columns to the 27 tables that lack one, starting with `filing_status_history` and `filing_reference_history` | Planned |
| 7 | Required events | Enforce by a syntax-tree rule in `scripts/audit/audit_rules.py`: every `POST`/`PUT`/`PATCH`/`DELETE` handler in a tenant module must call the audit service or be explicitly exempted with a reason | Planned |
| 8 | Retention and export | Trail rows are retained for the life of the tenant plus the statutory retention period for the records they describe (minimum eight years for books of account under the Companies Act 2013 is a common anchor — confirm per record type in versioned compliance rules); tenant offboarding exports the trail before any purge | Planned |
| 9 | Read model | `GET /security/audit-events` gains pagination, `target_reference_id` filter and an entity-centric timeline endpoint used by the entity 360 screens | Planned |

Until items 1–3 exist, the correct statement for any review is: *PracROC records module-level status history and a partial security audit trail; it does not yet have an immutable central audit log.*

---

## Related

- [schema-overview.md](schema-overview.md), [tenancy.md](tenancy.md), [compliance-model.md](compliance-model.md), [form-model.md](form-model.md)
- [../security/audit-logging.md](../security/audit-logging.md), [../security/security-model.md](../security/security-model.md), [../../SECURITY.md](../../SECURITY.md)
- [../audits/pr055-database-integrity.md](../audits/pr055-database-integrity.md)
- Specs: [PR-013-documents](../../specs/PR-013-documents/README.md), [PR-021-filing-register](../../specs/PR-021-filing-register/README.md), [PR-047-enterprise-rbac](../../specs/PR-047-enterprise-rbac/README.md), [PR-048-audit-security](../../specs/PR-048-audit-security/README.md), [PR-052-enterprise-audit](../../specs/PR-052-enterprise-audit/README.md), [PR-056-security-auth-hardening](../../specs/PR-056-security-auth-hardening/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

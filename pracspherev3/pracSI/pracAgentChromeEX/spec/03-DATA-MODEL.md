# 03 - Data Model

PostgreSQL 16 (SQLite in tests). UUID v4 primary keys, `timestamptz` UTC, SQLAlchemy 2 `Mapped[]`, Alembic from day
one. Every tenant table has `tenant_id` (PracAuth tenant id) and is filtered by it in the repository layer.

Built today (scaffold, revision `0001_initial_schema`): `users`, `audit_logs`, `outbox_events` (platform tables
from `_apptemplate`) and the placeholder `portals`. Everything else below is **planned**.

## 1. Platform tables (from `_apptemplate`)
`users` (PracAuth mirror, level re-applied per request), `audit_logs` (same transaction as the change, no FKs),
`outbox_events` (activity events and webhooks waiting for delivery). See `docs/data-model.md`.

## 2. Portals
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| key | varchar(40) unique | `mca`, `gst`, `itd` |
| name | varchar(200) | |
| host_pattern | varchar(200) | must be in the extension `host_permissions` (`backend/app/portals.py`) |
| is_enabled | bool | |
| created_at, updated_at | timestamptz | |

Planned: `tenant_portal_settings (tenant_id, portal_key, is_enabled, pacing_min_ms, pacing_max_ms)`.

## 3. Playbooks
`playbooks`
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| tenant_id | varchar(64) null | NULL = system playbook |
| key | varchar(80) | e.g. `mca.dir3kyc.web`, unique per tenant |
| portal_key | varchar(40) | fk-by-value to `portals.key` |
| form_code | varchar(40) | `DIR-3-KYC`, `INC-22`, `SH-7`, `AOC-4`, `MGT-7`, `GST-REG-01` |
| title | varchar(200) | |
| engines | json | `["extension"]`, `["extension","browser"]` |
| current_version_id | uuid null | latest published |
| copied_from_version_id | uuid null | |
| is_active | bool | |

`playbook_versions`
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| playbook_id | uuid fk | |
| version | int | 1, 2, ... unique per playbook |
| status | varchar(16) | `draft`, `published`, `retired` |
| body | json | the playbook document (spec 05) |
| body_sha256 | char(64) | integrity; extension checks it |
| lint_report | json | last linter output |
| review_status | varchar(32) | `pending_professional_review`, `reviewed` |
| reviewed_by, reviewed_at | varchar(64), timestamptz | |
| published_by, published_at | varchar(64), timestamptz | |
| created_by, created_at | | |

Constraint: a `published` row is never updated except `status -> retired` (enforced in the service and by a
trigger on PostgreSQL).

## 4. Runs
`run_requests` (from calling apps)
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| tenant_id | varchar(64) | |
| source_app | varchar(40) | `pracroc`, `pracgst`, `pracfinance` |
| source_ref | json | e.g. `{"filing_id": "...", "fy": "2025-26"}` |
| form_code, portal_key | varchar(40) | |
| entity | json | snapshot `{kind, id, party_id, name, identifier}` (CIN, DIN, GSTIN masked) |
| assigned_to | varchar(64) null | PracAuth user id |
| callback_url | varchar(300) | must match the caller's registered webhook base |
| status | varchar(16) | `open`, `in_run`, `done`, `cancelled` |
| purpose, data_class | varchar(32) | required |

`runs`
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| tenant_id | varchar(64) | |
| run_no | varchar(32) | `PA/<FY>/<seq>` unique per tenant |
| run_request_id | uuid null | |
| playbook_version_id | uuid fk | exact version used |
| portal_key, form_code | varchar(40) | |
| entity | json | display snapshot only |
| party_id | varchar(64) null | PracHub party |
| purpose | varchar(32) | fixed list (SUITE-CONTRACTS section 4) |
| data_class | varchar(24) | default `personal_sensitive` when missing |
| status | varchar(32) | `draft`, `in_progress`, `waiting_for_human`, `completed`, `completed_with_manual_steps`, `failed`, `abandoned` |
| current_step_seq | int null | resume pointer |
| started_by, started_at, ended_at | | |
| extension_version | varchar(20) | |
| results | json | confirmed results `{srn, challan_no, amount_paid, arn, ack_no, status_text}` |

`run_steps`
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| run_id | uuid fk | |
| seq | int | display order from the playbook |
| step_key | varchar(80) | playbook step id |
| title | varchar(200) | |
| type | varchar(16) | `fill`, `click`, `select`, `upload`, `wait`, `read`, `human` |
| kind | varchar(16) null | for human steps: `captcha`, `otp`, `dsc`, `submit`, `payment`, `other` |
| status | varchar(24) | `pending`, `running`, `waiting_for_human`, `done`, `done_by_hand`, `failed`, `skipped` |
| attempts | int | |
| started_at, ended_at | timestamptz | |
| done_by | varchar(64) null | who confirmed / marked done by hand |
| error_code | varchar(40) null | `selector_not_found`, `verify_mismatch`, `portal_changed`, `source_unavailable`, `wrong_origin`, `timeout`, `blocked_upload` |
| error_message | varchar(500) | masked |
| field_outcomes | json | per field: `{field, outcome: filled|same|skipped_by_user|entered_by_user|missing, value_sha256}` |
| selector_hits | json | per selector matched or not (PBK-08) |
| note | text | |

`run_artifacts`
| Column | Type | Notes |
|---|---|---|
| id | uuid pk | |
| run_id, run_step_id | uuid | |
| kind | varchar(16) | `screenshot`, `acknowledgement`, `challan`, `other` |
| storage_key | varchar(300) | app storage path until PracVault (Q-06) |
| sha256, size_bytes, content_type | | |
| vault_document_id | uuid null | when filed to PracVault |
| retention_until | timestamptz | default run end + tenant retention (90 days) |

## 5. PII and sessions
`reveal_records`: `id, tenant_id, run_id, run_step_id, token (pii:<uuid>), field, purpose, revealed_by, revealed_at,
pracai_access_id`. Never the value.

`extension_sessions`: `id, tenant_id, user_id, token_sha256, created_at, expires_at, revoked_at, extension_version,
user_agent_hint`.

## 6. Delivery and connections
`webhook_deliveries`: `id, run_id, target_app, url, event_id, status (pending|sent|failed), attempts, last_error,
sent_at`. Sent through the outbox.

`source_connections`: `id, tenant_id, app_key (pracroc|pracfinance|pracgst|pracai), base_url, enabled,
last_ok_at, last_error`. Credentials stay in environment settings, not in this table.

## 7. Enumerations
- Purpose: `roc_filing`, `kyc`, `gst_filing`, `income_tax_filing`, `accounting`.
- Data class: `public`, `internal`, `client_confidential`, `personal_sensitive`.
- Step type: `fill`, `click`, `select`, `upload`, `wait`, `read`, `human`.
- Human kind: `captcha`, `otp`, `dsc`, `submit`, `payment`, `other`.

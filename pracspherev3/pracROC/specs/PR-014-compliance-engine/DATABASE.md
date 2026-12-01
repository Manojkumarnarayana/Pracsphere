# PR-014-compliance-engine — DATABASE.md

## 1. Purpose

This document describes the database schema of **PR-014 — Compliance Engine** as defined by the SQLAlchemy models in `backend/app/models/` and by migration `backend/migrations/versions/0014_compliance_engine.py`, read on 2026-10-03. It also lists the schema changes the target engine needs. No database was inspected.

---

## 2. Tables

| Table | Model | Purpose |
| --- | --- | --- |
| `compliance_rules` | `ComplianceRule` (`compliance_rule.py`) | Rule master |
| `compliance_rule_applicability` | `ComplianceRuleApplicability` (`compliance_rule_applicability.py`) | Applicability conditions of a rule |
| `compliance_items` | `ComplianceItem` (`compliance_item.py`) | Obligations of an entity |
| `compliance_item_history` | `ComplianceItemHistory` (`compliance_item_history.py`) | Events on an item |

All four models use `TimestampMixin` from `backend/app/models/base.py` (`created_at`, `updated_at`, timezone-aware, set in Python by `datetime.utcnow`; the migration gives them no server default). All rows are tenant scoped.

`backend/app/models/compliance.py` is a two-line legacy scaffold with no table.

---

## 3. `compliance_rules`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key; `uuid.uuid4` in Python, no server default |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `code` | VARCHAR(80) | No | Indexed; upper-cased by the router; **not unique** |
| `name` | VARCHAR(240) | No | |
| `module` | VARCHAR(80) | No | Free text, upper-cased (example in tests: `ANNUAL_FILING`) |
| `compliance_type` | VARCHAR(60) | No | Free text, upper-cased (example: `ANNUAL`) |
| `form_code` | VARCHAR(80) | Yes | Free-text label; not a foreign key to a form definition |
| `frequency` | VARCHAR(60) | Yes | Free text |
| `trigger_type` | VARCHAR(60) | No | Server default `SCHEDULED` |
| `due_offset_days` | INTEGER | Yes | Days from the basis date; not evaluated |
| `due_date_basis` | VARCHAR(80) | Yes | Name of the basis date; free text; not evaluated |
| `priority` | VARCHAR(40) | No | Server default `NORMAL` |
| `description` | TEXT | Yes | |
| `is_active` | BOOLEAN | No | Server default `true` |
| `created_at` | TIMESTAMPTZ | No | |
| `updated_at` | TIMESTAMPTZ | No | |

Indexes: `ix_compliance_rules_tenant_id` (`tenant_id`), `ix_compliance_rules_code` (`code`).

---

## 4. `compliance_rule_applicability`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `rule_id` | UUID | No | FK `compliance_rules.id` `ON DELETE CASCADE`; indexed |
| `entity_type` | VARCHAR(60) | Yes | Example in tests: `COMPANY` |
| `company_class` | VARCHAR(120) | Yes | |
| `listing_status` | VARCHAR(80) | Yes | |
| `condition_key` | VARCHAR(120) | Yes | Generic condition: fact name |
| `operator` | VARCHAR(40) | Yes | Generic condition: comparison |
| `condition_value` | VARCHAR(240) | Yes | Generic condition: value, as text |
| `created_at` | TIMESTAMPTZ | No | |
| `updated_at` | TIMESTAMPTZ | No | |

Indexes: `ix_compliance_rule_applicability_tenant_id`, `ix_compliance_rule_applicability_rule_id`.

No application code writes or reads this table. The only reference outside the model package is `backend/tests/test_compliance_models.py`.

---

## 5. `compliance_items`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `rule_id` | UUID | Yes | FK `compliance_rules.id` `ON DELETE SET NULL`; indexed |
| `entity_id` | UUID | No | FK `entities.id` `ON DELETE CASCADE`; indexed |
| `financial_year_id` | UUID | Yes | FK `entity_financial_years.id` `ON DELETE SET NULL`; indexed |
| `owner_user_id` | UUID | Yes | FK `users.id` `ON DELETE SET NULL`; indexed |
| `title` | VARCHAR(240) | No | |
| `form_code` | VARCHAR(80) | Yes | Upper-cased by the router |
| `compliance_type` | VARCHAR(60) | No | Upper-cased by the router |
| `due_date` | DATE | Yes | Entered by the caller |
| `completed_date` | DATE | Yes | Entered by the caller; `update_item` stamps the server date when the status moves into `DONE_STATUSES` and the column is empty; never cleared |
| `status` | VARCHAR(40) | No | Server default `UPCOMING`; free text |
| `priority` | VARCHAR(40) | No | Server default `NORMAL`; free text |
| `related_reference_type` | VARCHAR(80) | Yes | Untyped link to another record |
| `related_reference_id` | VARCHAR(120) | Yes | Untyped link to another record |
| `notes` | TEXT | Yes | |
| `created_at` | TIMESTAMPTZ | No | |
| `updated_at` | TIMESTAMPTZ | No | |

Indexes: `ix_compliance_items_tenant_id`, `ix_compliance_items_rule_id`, `ix_compliance_items_entity_id`, `ix_compliance_items_financial_year_id`, `ix_compliance_items_owner_user_id`.

---

## 6. `compliance_item_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `compliance_item_id` | UUID | No | FK `compliance_items.id` `ON DELETE CASCADE`; indexed |
| `event_type` | VARCHAR(80) | No | `STATUS_CHANGED` or `OWNER_CHANGED` for automatic rows; free text (upper-cased) for manual rows |
| `from_status` | VARCHAR(40) | Yes | |
| `to_status` | VARCHAR(40) | Yes | |
| `changed_by_id` | UUID | Yes | FK `users.id` `ON DELETE SET NULL`; **not indexed**; set to the session user on automatic and manual rows |
| `event_at` | TIMESTAMPTZ | Yes | Null on automatic rows |
| `notes` | TEXT | Yes | |
| `created_at` | TIMESTAMPTZ | No | The only reliable time of an automatic row |
| `updated_at` | TIMESTAMPTZ | No | |

Indexes: `ix_compliance_item_history_tenant_id`, `ix_compliance_item_history_compliance_item_id`.

---

## 7. Keys and Constraints

- **Primary keys:** `id` on every table.
- **Foreign keys:** as listed above (11 in total). The migration declares them with `sa.ForeignKeyConstraint` without a name. `backend/migrations/env.py` sets `target_metadata = Base.metadata`, whose naming convention in `backend/app/models/base.py` is `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s` and `pk_%(table_name)s`; the resulting constraint names (for example `fk_compliance_items_entity_id_entities`) were not checked against a database.
- **Unique constraints:** none.
- **CHECK constraints:** none.
- **Indexes:** the 11 single-column indexes named above, each created with `op.create_index`.

Foreign keys from later batches into `compliance_items.id` (declared in migrations `0015`, `0016`, `0017`, `0020`): `compliance_calendar_event` and `compliance_reminder_history` models (`CASCADE`); `work_task`, `workflow_run`, `mca_form_instance`, `event_filing_workspace` models (`SET NULL`).

---

## 8. Tenant Isolation

Every table has a NOT NULL `tenant_id` with a foreign key to `tenants.id` and its own index. The database does not, however, guarantee that a child row and its parent share a tenant: `compliance_items.entity_id`, `rule_id`, `financial_year_id` and `compliance_item_history.compliance_item_id` are single-column foreign keys, so tenant consistency depends on the router checks (`validate_entity_and_fy`, `get_rule_or_404`, `get_item_or_404`). `owner_user_id` points at the global `users` table; the router requires an active `tenant_memberships` row for the tenant (`validate_owner`). There is no row-level security.

---

## 9. Status and Enum Values

There is no database enum. The values that appear in source are `SCHEDULED` (`trigger_type` default), `NORMAL` (`priority` default), `UPCOMING` (`status` default), `STATUS_CHANGED` and `OWNER_CHANGED` (`event_type`), and the router constant `DONE_STATUSES = {"COMPLETED", "COMPLETE", "FILED", "CLOSED", "DONE"}`, which only drives the `completed_date` stamp. See [SPEC.md](SPEC.md) section 5.2 for the wider vocabulary the frontend assumes.

---

## 10. History Tables

`compliance_item_history` is the only history table. It records item status changes and owner changes (written by `update_item`) and manually posted events. Item creation and due-date, priority and notes edits are not recorded. There is no history or version table for `compliance_rules` or `compliance_rule_applicability`; edits to a rule overwrite the row and only `updated_at` changes.

---

## 11. Integrity Gaps

1. `compliance_rules.code` is not unique per tenant.
2. No rule version, `effective_from`, `effective_to` or statutory source columns.
3. `status`, `priority`, `trigger_type`, `frequency`, `compliance_type`, `module`, `operator` are unconstrained text.
4. Nothing prevents duplicate items for the same tenant, entity, rule and financial year.
5. No composite indexes for the list filters and ordering used by the router (`tenant_id` with `status`, `due_date`, `priority`); `compliance_rules.module`, `is_active` and `name` are not indexed.
6. `compliance_item_history.changed_by_id` has no index. The committed PR-055 report (`docs/audits/pr055-database-integrity.md`) lists this as `LOW - INDEX_COVERAGE` with evidence `compliance_item_history.changed_by_id -> users.id`.
7. `related_reference_type` / `related_reference_id` have no referential integrity.
8. `condition_value` is text; numeric and date comparisons depend on an evaluator that does not exist.
9. Timestamps and primary keys have no server defaults, so rows inserted outside the ORM must supply them.
10. Child rows are not constrained to the tenant of their parent (section 8).

---

## 12. Retention and Immutability

- Target: compliance items and their history are permanent records; rule versions are never overwritten.
- As built, hard-deleting an entity would cascade to its compliance items and from there to item history, calendar events and reminder history. Hard-deleting a tenant cascades to everything. Deleting a rule cascades to its applicability rows and sets `compliance_items.rule_id` to null, losing the link between an obligation and the rule that defined it.
- No route in this module deletes rows, and `backend/app/api/v1/entities.py` and `financial_years.py` declare no `DELETE` route in the working tree, so these cascades are reachable only through direct database access or a future endpoint.
- History rows are append-only at the API level only; no trigger or permission prevents an update or delete in the database.

---

## 13. Target Schema Changes (Planned)

| Change | Reason |
| --- | --- |
| `compliance_rules`: add `version`, `effective_from`, `effective_to`, `source_reference`, `supersedes_rule_id`; unique `(tenant_id, code, version)` | Platform rules 2 and 9 |
| `compliance_items`: add `rule_version`, `generated_at`, `generation_key`; unique `(tenant_id, generation_key)` | Idempotent generation and explainability |
| CHECK or lookup for `status`, `priority`, `trigger_type` | Defined lifecycle |
| Composite indexes `(tenant_id, status)`, `(tenant_id, due_date)`, `(tenant_id, entity_id, financial_year_id)` | List and dashboard queries |
| Index on `compliance_item_history.changed_by_id` | PR-055 finding |
| Exceptions table (proposed `compliance_rule_exceptions`) | Exemptions, extensions, relaxations as data |
| Change `ON DELETE CASCADE` on `compliance_items.entity_id` to `RESTRICT` | Permanent history |

Each change must be delivered as a new Alembic revision; `0014_compliance_engine` must not be edited once applied anywhere.

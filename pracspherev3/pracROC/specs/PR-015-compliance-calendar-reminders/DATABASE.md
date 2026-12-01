# PR-015-compliance-calendar-reminders — DATABASE.md

## 1. Purpose

This document describes the database objects owned by PR-015 as they are declared in the SQLAlchemy models under `backend/app/models/` and created by `backend/migrations/versions/0015_compliance_calendar_reminders.py`. It ends with the integrity gaps between that schema and the target specification. The schema was read from source; no database was inspected.

---

## 2. Tables

| Table | Model class | Model file | Purpose |
|---|---|---|---|
| `compliance_calendar_events` | `ComplianceCalendarEvent` | `backend/app/models/compliance_calendar_event.py` | Dated entries on the tenant compliance calendar |
| `compliance_reminder_rules` | `ComplianceReminderRule` | `backend/app/models/compliance_reminder_rule.py` | Tenant-level reminder instructions |
| `compliance_reminder_history` | `ComplianceReminderHistory` | `backend/app/models/compliance_reminder_history.py` | One row per reminder attempt for a compliance item |

All three classes inherit `TimestampMixin` and `Base` from `backend/app/models/base.py` and are imported in `backend/app/models/__init__.py`. All rows are tenant scoped.

---

## 3. compliance_calendar_events

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key. Python default `uuid.uuid4`; no server default |
| `tenant_id` | UUID | No | FK `tenants.id`, `ON DELETE CASCADE`; indexed |
| `compliance_item_id` | UUID | Yes | FK `compliance_items.id`, `ON DELETE CASCADE`; indexed |
| `entity_id` | UUID | Yes | FK `entities.id`, `ON DELETE SET NULL`; indexed |
| `financial_year_id` | UUID | Yes | FK `entity_financial_years.id`, `ON DELETE SET NULL`; indexed |
| `title` | VARCHAR(240) | No | |
| `event_date` | DATE | No | Not indexed |
| `event_type` | VARCHAR(60) | No | Default `COMPLIANCE_DUE` (model default and migration `server_default`) |
| `status` | VARCHAR(40) | No | Default `UPCOMING` (model default and migration `server_default`) |
| `priority` | VARCHAR(40) | No | Default `NORMAL` (model default and migration `server_default`) |
| `notes` | TEXT | Yes | |
| `created_at` | TIMESTAMP WITH TIME ZONE | No | Python default `datetime.utcnow`; no server default |
| `updated_at` | TIMESTAMP WITH TIME ZONE | No | Python default and `onupdate` `datetime.utcnow`; no server default |

Indexes: `ix_compliance_calendar_events_tenant_id`, `ix_compliance_calendar_events_compliance_item_id`, `ix_compliance_calendar_events_entity_id`, `ix_compliance_calendar_events_financial_year_id`.

---

## 4. compliance_reminder_rules

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | UUID | No | FK `tenants.id`, `ON DELETE CASCADE`; indexed |
| `name` | VARCHAR(180) | No | Not unique |
| `channel` | VARCHAR(40) | No | Default `IN_APP` (model default and migration `server_default`) |
| `days_before_due` | INTEGER | No | Default `7` (model default and migration `server_default`) |
| `repeat_interval_days` | INTEGER | Yes | |
| `stop_on_completion` | BOOLEAN | No | Default true (model default and migration `server_default`) |
| `compliance_type` | VARCHAR(60) | Yes | Free-text filter; not a foreign key |
| `priority_filter` | VARCHAR(40) | Yes | Free-text filter |
| `is_active` | BOOLEAN | No | Default true (model default and migration `server_default`) |
| `created_at` | TIMESTAMP WITH TIME ZONE | No | Python default `datetime.utcnow` |
| `updated_at` | TIMESTAMP WITH TIME ZONE | No | Python default and `onupdate` `datetime.utcnow` |

Index: `ix_compliance_reminder_rules_tenant_id`.

---

## 5. compliance_reminder_history

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | UUID | No | FK `tenants.id`, `ON DELETE CASCADE`; indexed |
| `reminder_rule_id` | UUID | Yes | FK `compliance_reminder_rules.id`, `ON DELETE SET NULL`; indexed |
| `compliance_item_id` | UUID | No | FK `compliance_items.id`, `ON DELETE CASCADE`; indexed |
| `channel` | VARCHAR(40) | No | No default |
| `reminder_status` | VARCHAR(40) | No | Default `QUEUED` (model default and migration `server_default`) |
| `recipient` | VARCHAR(320) | Yes | Free text (address, phone number or user reference) |
| `scheduled_at` | TIMESTAMP WITH TIME ZONE | Yes | |
| `sent_at` | TIMESTAMP WITH TIME ZONE | Yes | |
| `provider_reference` | VARCHAR(160) | Yes | |
| `error_message` | TEXT | Yes | |
| `created_at` | TIMESTAMP WITH TIME ZONE | No | Python default `datetime.utcnow` |
| `updated_at` | TIMESTAMP WITH TIME ZONE | No | Python default and `onupdate` `datetime.utcnow` |

Indexes: `ix_compliance_reminder_history_tenant_id`, `ix_compliance_reminder_history_reminder_rule_id`, `ix_compliance_reminder_history_compliance_item_id`.

---

## 6. Keys and constraints

| Table | Column | References | On delete |
|---|---|---|---|
| `compliance_calendar_events` | `tenant_id` | `tenants.id` | CASCADE |
| `compliance_calendar_events` | `compliance_item_id` | `compliance_items.id` | CASCADE |
| `compliance_calendar_events` | `entity_id` | `entities.id` | SET NULL |
| `compliance_calendar_events` | `financial_year_id` | `entity_financial_years.id` | SET NULL |
| `compliance_reminder_rules` | `tenant_id` | `tenants.id` | CASCADE |
| `compliance_reminder_history` | `tenant_id` | `tenants.id` | CASCADE |
| `compliance_reminder_history` | `reminder_rule_id` | `compliance_reminder_rules.id` | SET NULL |
| `compliance_reminder_history` | `compliance_item_id` | `compliance_items.id` | CASCADE |

- Primary keys: `id` on each table.
- Unique constraints: none on any of the three tables.
- Check constraints: none.
- The migration declares its foreign keys with `sa.ForeignKeyConstraint(...)` without a `name`. The naming convention in `backend/app/models/base.py` (`fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`) applies to the model metadata; the constraint names actually present in a database were not inspected.

---

## 7. Tenant isolation

Every table has a non-null `tenant_id` with a foreign key to `tenants.id` and a single-column index. The router filters every read on `tenant_id == context.tenant.id` and sets `tenant_id` from the tenant context on every insert. The database itself does not prevent a row from pointing at a parent that belongs to another tenant: the foreign keys reference `id` alone, not `(tenant_id, id)`. Cross-tenant consistency therefore depends on router validation, which today covers `compliance_item_id` and the event `entity_id` but not `financial_year_id` or `reminder_rule_id` (see [SECURITY.md](SECURITY.md)).

---

## 8. Status and enumerated values

No column is an enumerated type. Defaults and values referenced in source:

| Column | Default | Other values referenced in source |
|---|---|---|
| `compliance_calendar_events.event_type` | `COMPLIANCE_DUE` | none |
| `compliance_calendar_events.status` | `UPCOMING` | `COMPLETED` (router), `OVERDUE` (frontend page) |
| `compliance_calendar_events.priority` | `NORMAL` | none |
| `compliance_reminder_rules.channel` | `IN_APP` | none |
| `compliance_reminder_history.reminder_status` | `QUEUED` | none |

The router upper-cases these values on write, so the stored form is upper case when rows are created through the API.

---

## 9. History tables

This batch has no `*_history` table in the audit sense. `compliance_reminder_history` is a log of reminder attempts, not a change history. Changes to a reminder rule overwrite the row and only `updated_at` moves. Calendar events cannot be changed through the API at all.

---

## 10. Integrity gaps

1. **No index on `event_date`.** The main query filters on `tenant_id` and an `event_date` range and orders by `event_date`. Target: composite index on `(tenant_id, event_date)`.
2. **Free-text status columns.** `status`, `event_type`, `priority`, `channel` and `reminder_status` need check constraints or enumerated types once the value sets in [SPEC.md](SPEC.md) are agreed.
3. **No uniqueness for reminder attempts.** Nothing prevents two history rows for the same rule, item, recipient, channel and schedule. A unique key is required before a scheduler is introduced.
4. **No uniqueness for rule names.** `(tenant_id, name)` is not unique; duplicate rules can be created.
5. **No uniqueness for derived events.** Nothing prevents several `COMPLIANCE_DUE` events for one compliance item.
6. **No tenant-consistent foreign keys.** Parent references are by `id` only (section 7).
7. **No actor columns.** None of the tables records who created or changed a row.
8. **No range checks in the database.** `days_before_due` and `repeat_interval_days` are bounded only by the Pydantic schema.
9. **No escalation storage.** No table or column represents an escalation rule, level or outcome.
10. **No recipient user reference.** `recipient` is text; there is no foreign key to `users.id`, so a reminder cannot be tied to a platform user.
11. **Naive timestamps.** `TimestampMixin` uses `datetime.utcnow` (a naive value) for a `TIMESTAMP WITH TIME ZONE` column; this is a platform-wide convention, not specific to this batch.

---

## 11. Data retention and immutability

- Deleting a tenant removes all three tables' rows for that tenant.
- Deleting a compliance item removes its calendar events and its reminder history (`ON DELETE CASCADE`). If reminder history is to stand as a record that a deadline was chased, this cascade must be replaced by a restricted or soft delete.
- Deleting a reminder rule would keep its history rows with `reminder_rule_id` set to null. No API route deletes a rule today.
- The API has no update or delete route for reminder history, so rows are append-only through the API; the database does not enforce immutability.
- No retention period is defined for reminder history. `recipient` can hold personal contact data and must be covered by the tenant data-retention policy when one is defined.

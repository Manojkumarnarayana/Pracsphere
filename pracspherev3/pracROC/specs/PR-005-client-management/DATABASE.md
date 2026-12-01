# PR-005-client-management — DATABASE.md

## 1. Purpose

This document describes the client-management schema as defined by the SQLAlchemy models in
`backend/app/models/` and created by two migrations: `backend/migrations/versions/0005_client_management.py`
(original batch) and `backend/migrations/versions/0052_clients_workspace.py` (later additive columns and the
engagement team table). Where the model and a migration differ, both are stated. Nothing was run against a database.

---

## 2. Tables

| Table | Model | File | Created by | Purpose |
|---|---|---|---|---|
| `client_groups` | `ClientGroup` | `backend/app/models/client_group.py` | 0005 (columns added in 0052) | Grouping of clients (family, promoter group, business house) |
| `clients` | `Client` | `backend/app/models/client.py` | 0005 (column added in 0052) | The professional-services client |
| `client_contacts` | `ClientContact` | `backend/app/models/client_contact.py` | 0005 (column added in 0052) | People at a client |
| `client_engagements` | `ClientEngagement` | `backend/app/models/client_engagement.py` | 0005 (columns added in 0052) | Agreed units of work for a client |
| `client_engagement_members` | `ClientEngagementMember` | `backend/app/models/client_engagement_member.py` | 0052 | Team members assigned to an engagement |

Revision `0052_clients_workspace` also creates `company_master_history`, which belongs to the company master
(PR-007) and is not described here.

```text
tenants 1 ──< client_groups 1 ──< clients 1 ──< client_contacts
                                          1 ──< client_engagements 1 ──< client_engagement_members
users ──< client_groups.assigned_partner_id
users ──< clients.assigned_manager_id
users ──< client_engagements.assigned_user_id / partner_user_id
users ──< client_engagement_members.user_id
entities ──< client_engagements.entity_id     (SET NULL)
clients 1 ──< entities.client_id              (PR-006, SET NULL)
clients 1 ──< documents.client_id             (PR-013, SET NULL)
clients 1 ──< document_requests.client_id     (PR-013, SET NULL)
```

All five models use `TimestampMixin` (`backend/app/models/base.py`): `created_at` and `updated_at` are
`TIMESTAMP WITH TIME ZONE`, non-null, filled by the application (`datetime.utcnow`); `updated_at` is refreshed by
the ORM on update. Revision 0005 defines no server default for either column on its four tables; revision 0052
gives `client_engagement_members` a `now()` server default for both.

---

## 3. `client_groups`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key; `uuid.uuid4` in the model |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE` |
| `name` | VARCHAR(160) | No | Unique within the tenant |
| `description` | VARCHAR(500) | Yes | |
| `category` | VARCHAR(80) | Yes | Added by 0052; free text |
| `assigned_partner_id` | UUID | Yes | Added by 0052; FK `users.id` `ON DELETE SET NULL` (`fk_client_groups_assigned_partner_id_users`) |
| `status` | VARCHAR(30) | Yes | Added by 0052; server default `ACTIVE`; model default `ACTIVE`; the API reads `NULL` as `ACTIVE` |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | Application default |

- Unique: `uq_client_groups_tenant_name` (`tenant_id`, `name`). The comparison is case-sensitive.
- Indexes: `ix_client_groups_tenant_id`, `ix_client_groups_assigned_partner_id`.

---

## 4. `clients`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE` |
| `group_id` | UUID | Yes | FK `client_groups.id` `ON DELETE SET NULL` |
| `client_code` | VARCHAR(40) | No | Generated `CLI-00001`; unique within the tenant |
| `name` | VARCHAR(220) | No | |
| `client_type` | VARCHAR(50) | No | Default `BUSINESS` (model and server default) |
| `status` | VARCHAR(30) | No | Default `ACTIVE` (model and server default) |
| `pan` | VARCHAR(20) | Yes | Stored upper-case by the router |
| `gstin` | VARCHAR(30) | Yes | Stored upper-case by the router |
| `email` | VARCHAR(320) | Yes | Stored lower-case by the router |
| `phone` | VARCHAR(40) | Yes | |
| `address_line1`, `address_line2` | VARCHAR(240) | Yes | |
| `city`, `state` | VARCHAR(120) | Yes | |
| `postal_code` | VARCHAR(20) | Yes | |
| `country` | VARCHAR(120) | No | Default `India` (model and server default) |
| `assigned_manager_id` | UUID | Yes | FK `users.id` `ON DELETE SET NULL` |
| `notes` | VARCHAR(2000) | Yes | |
| `service_package` | VARCHAR(120) | Yes | Added by 0052; free text |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | Application default |

- Unique: `uq_clients_tenant_client_code` (`tenant_id`, `client_code`).
- Indexes: `ix_clients_tenant_id`, `ix_clients_group_id`, `ix_clients_name`, `ix_clients_assigned_manager_id`.
- ORM relationships: `group`; `contacts` and `engagements` with `cascade="all, delete-orphan"`.

---

## 5. `client_contacts`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE` |
| `client_id` | UUID | No | FK `clients.id` `ON DELETE CASCADE` |
| `name` | VARCHAR(180) | No | |
| `designation` | VARCHAR(120) | Yes | |
| `email` | VARCHAR(320) | Yes | Stored lower-case by the router |
| `phone` | VARCHAR(40) | Yes | |
| `is_primary` | BOOLEAN | No | Default `false` (model and server default) |
| `status` | VARCHAR(30) | No | Default `ACTIVE` (model and server default) |
| `communication_preference` | VARCHAR(30) | Yes | Added by 0052; normalised upper-case by the router |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | Application default |

- Indexes: `ix_client_contacts_tenant_id`, `ix_client_contacts_client_id`. No unique constraint.

---

## 6. `client_engagements`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE` |
| `client_id` | UUID | No | FK `clients.id` `ON DELETE CASCADE` |
| `name` | VARCHAR(220) | No | |
| `service_type` | VARCHAR(120) | No | Free text |
| `financial_year` | VARCHAR(20) | Yes | Free-text label (the UI sends labels such as `FY 2025-26`); not a FK to PR-012 |
| `status` | VARCHAR(30) | No | Default `ACTIVE` (model and server default) |
| `start_date`, `due_date` | DATE | Yes | |
| `assigned_user_id` | UUID | Yes | FK `users.id` `ON DELETE SET NULL`; the engagement owner |
| `billing_amount` | NUMERIC(14, 2) | Yes | Model annotation is `float`; the schemas use `Decimal` |
| `billing_status` | VARCHAR(40) | Yes | Free text |
| `billing_basis` | VARCHAR(40) | Yes | Added by 0052; free text |
| `progress_percent` | INTEGER | Yes | Added by 0052; 0–100 enforced by the schema only |
| `entity_id` | UUID | Yes | Added by 0052; FK `entities.id` `ON DELETE SET NULL` (`fk_client_engagements_entity_id_entities`) |
| `partner_user_id` | UUID | Yes | Added by 0052; FK `users.id` `ON DELETE SET NULL` (`fk_client_engagements_partner_user_id_users`) |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | Application default |

- Indexes: `ix_client_engagements_tenant_id`, `ix_client_engagements_client_id`,
  `ix_client_engagements_assigned_user_id`, `ix_client_engagements_entity_id`, `ix_client_engagements_partner_user_id`.

---

## 7. `client_engagement_members`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE` |
| `engagement_id` | UUID | No | FK `client_engagements.id` `ON DELETE CASCADE` |
| `user_id` | UUID | No | FK `users.id` `ON DELETE CASCADE` |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | Server default `now()` in the migration; application default in the model |

- Unique: `uq_client_engagement_members_engagement_user` (`engagement_id`, `user_id`).
- Indexes: `ix_client_engagement_members_tenant_id`, `ix_client_engagement_members_engagement_id`,
  `ix_client_engagement_members_user_id`.
- The router replaces the whole team on each change (delete, then insert), so rows carry no history.

---

## 8. Keys and delete behaviour

| Foreign key | References | `ondelete` | Effect |
|---|---|---|---|
| `tenant_id` (all five tables) | `tenants.id` | CASCADE | Deleting a tenant removes all its client data |
| `clients.group_id` | `client_groups.id` | SET NULL | Deleting a group ungroups its clients |
| `client_groups.assigned_partner_id`, `clients.assigned_manager_id`, `client_engagements.assigned_user_id`, `client_engagements.partner_user_id` | `users.id` | SET NULL | Deleting a user clears the reference |
| `client_engagements.entity_id` | `entities.id` | SET NULL | Deleting an entity unlinks the engagement |
| `client_contacts.client_id`, `client_engagements.client_id` | `clients.id` | CASCADE | Deleting a client removes its contacts and engagements |
| `client_engagement_members.engagement_id` | `client_engagements.id` | CASCADE | Deleting an engagement removes its team |
| `client_engagement_members.user_id` | `users.id` | CASCADE | Deleting a user removes their team rows |

Revision 0005 declares primary and foreign keys without explicit names. `backend/migrations/env.py` sets
`target_metadata = Base.metadata`, whose naming convention in `base.py` is `pk_<table>` and
`fk_<table>_<column>_<referred table>`, so those names are expected (for example `fk_clients_group_id_client_groups`).
This was not confirmed against a live database. Revision 0052 names its foreign keys explicitly.

---

## 9. Tenant isolation

- `tenant_id` is present, non-null and indexed on all five tables; child tables repeat it so they can be filtered directly.
- Nothing in the database forces a child row to share its parent's tenant: foreign keys are single-column. The router
  enforces consistency by loading the parent with a tenant filter (`get_client_or_404`, the engagement and contact
  lookups) and by validating `group_id`, `entity_id` (same tenant and same client) and every user reference
  (`validate_members` against `tenant_memberships`) before writing.
- `validate_members` does not filter on `tenant_memberships.is_active`, so a deactivated member can still be stored as
  manager, partner, owner or team member.

---

## 10. Status and enumerated values

| Column | Values used in code | Constraint in database |
|---|---|---|
| `clients.status` | `ACTIVE` default; the Edit Client form offers `ACTIVE`, `INACTIVE`, `ON_HOLD`, `ARCHIVED` | None (VARCHAR) |
| `clients.client_type` | `BUSINESS` default; Add Client offers `BUSINESS`, `INDIVIDUAL`, `GROUP` | None |
| `client_groups.status` | `ACTIVE` default; UI offers `ACTIVE`, `INACTIVE` | None |
| `client_contacts.status` | `ACTIVE` default; UI offers `ACTIVE`, `INACTIVE` | None |
| `client_contacts.communication_preference` | UI offers `EMAIL`, `PHONE`, `WHATSAPP`, `SMS`, `IN_PERSON` | None |
| `client_engagements.status` | `ACTIVE` default; UI offers `ACTIVE`, `ON_HOLD`, `COMPLETED`; `COMPLETED` sets progress to 100 | None |

The router normalises group, contact and engagement status values to upper case with underscores but accepts any value.

---

## 11. History tables

None for this module. Changes overwrite the row in place and only `updated_at` moves. The `company_master_history`
table created by 0052 records entity (company master) changes, not client changes.

---

## 12. Integrity gaps

1. No check constraints for any status, `client_type` or `communication_preference` column.
2. No partial unique index enforcing one primary contact per client (proposal: unique on `client_id` where `is_primary`).
3. No composite foreign key `(tenant_id, client_id)` or `(tenant_id, engagement_id)` from child tables.
4. Revision 0005 tables have no server default for `created_at` / `updated_at`; rows inserted outside the ORM must supply them.
5. Group-name uniqueness is case-sensitive; PAN and GSTIN are not unique within a tenant.
6. No `created_by` / `updated_by` columns.
7. No index serves the `ILIKE '%term%'` searches; `ix_clients_name` is a plain B-tree.
8. `financial_year` is not linked to the financial-year tables of PR-012; `service_type` has no catalogue.
9. `progress_percent` range and `billing_amount` sign are not constrained in the database.

---

## 13. Retention and immutability

- Client data is ordinary master data, not filing evidence; rows are mutable. There is no soft-delete column;
  retirement is `status = ARCHIVED`, and no API deletes rows.
- Contacts hold personal data (name, email, phone). No retention period, erasure routine or access log is defined.
- Because deletes cascade from `clients` to contacts, engagements and team rows, a hard delete of a client is
  destructive and must not be exposed without an archive-first policy and an audit record.

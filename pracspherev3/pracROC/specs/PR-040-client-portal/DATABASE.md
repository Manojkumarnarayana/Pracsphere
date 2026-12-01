# PR-040-client-portal — DATABASE.md

## 1. Purpose

Schema reference for the four client-portal tables, read from the SQLAlchemy models in
`backend/app/models/client_portal_*.py` and the migration `backend/migrations/versions/0040_client_portal.py`
on 2026-10-03. Where model and migration differ, both are shown.

---

## 2. Tables

| Table | Model class | File | Rows represent |
| --- | --- | --- | --- |
| `client_portal_users` | `ClientPortalUser` | `backend/app/models/client_portal_user.py` | external client user of a tenant |
| `client_portal_entity_access` | `ClientPortalEntityAccess` | `backend/app/models/client_portal_entity_access.py` | visibility grant for one entity |
| `client_portal_document_shares` | `ClientPortalDocumentShare` | `backend/app/models/client_portal_document_share.py` | explicit document share |
| `client_portal_activity` | `ClientPortalActivity` | `backend/app/models/client_portal_activity.py` | activity / access history row |

All four use `TimestampMixin` from `backend/app/models/base.py` (`created_at`, `updated_at`,
`DateTime(timezone=True)`, Python default `datetime.utcnow`; migration server default `now()`).

---

## 3. `client_portal_users`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK, `uuid.uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE, indexed |
| `email` | String(240) | no | stored lower-cased by the router; schema accepts up to 320 chars (see §11) |
| `full_name` | String(240) | no | |
| `phone` | String(40) | yes | |
| `role` | String(40) | no | default `CLIENT_USER` (model and server default); free text |
| `status` | String(40) | no | default `INVITED`; free text |
| `client_reference_type` | String(80) | yes | free text; no value list in code |
| `client_reference_id` | String(180) | yes | free text; no FK to `clients.id` |
| `invited_at` | DateTime(tz) | yes | caller-supplied |
| `activated_at` | DateTime(tz) | yes | caller-supplied |
| `last_login_at` | DateTime(tz) | yes | caller-supplied; nothing logs in |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | mixin |

Constraints and indexes: `uq_client_portal_user_tenant_email (tenant_id, email)`;
`ix_client_portal_users_tenant_id`; `ix_client_portal_users_status` (migration only — the model declares
no index on `status`).

No credential column (`password_hash`), no invitation token, no `user_id` FK to `users`.

---

## 4. `client_portal_entity_access`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE, indexed |
| `portal_user_id` | UUID | no | FK `client_portal_users.id` CASCADE, indexed |
| `entity_id` | UUID | no | FK `entities.id` CASCADE, indexed |
| `can_view_filings` | Boolean | no | `true` |
| `can_view_compliance` | Boolean | no | `true` |
| `can_view_documents` | Boolean | no | `true` |
| `can_view_billing` | Boolean | no | `false` |
| `can_message` | Boolean | no | `true` |
| `module_access_json` | Text | yes | free text; not parsed or validated as JSON |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | mixin |

Constraints and indexes: `uq_client_portal_entity_access_user_entity (portal_user_id, entity_id)`;
migration indexes `ix_client_portal_entity_access_tenant_id`, `ix_client_portal_entity_access_user_id`,
`ix_client_portal_entity_access_entity_id`.

---

## 5. `client_portal_document_shares`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE, indexed |
| `portal_user_id` | UUID | no | FK `client_portal_users.id` CASCADE, indexed |
| `entity_id` | UUID | yes | FK `entities.id` ON DELETE SET NULL, indexed |
| `document_reference` | String(180) | no | free text; no FK to `documents.id` |
| `document_name` | String(300) | no | |
| `document_type` | String(100) | yes | |
| `source_reference_type` | String(80) | yes | provenance, free text |
| `source_reference_id` | String(180) | yes | |
| `shared_at` | DateTime(tz) | yes | caller-supplied; not defaulted |
| `expires_at` | DateTime(tz) | yes | never evaluated |
| `downloadable` | Boolean | no | `true` |
| `active` | Boolean | no | `true` |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | mixin |

Indexes: `ix_client_portal_document_shares_tenant_id`, `ix_client_portal_document_shares_user_id`,
`ix_client_portal_document_shares_entity_id`. No unique constraint — the same document may be shared
with the same user many times.

---

## 6. `client_portal_activity`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE, indexed |
| `portal_user_id` | UUID | no | FK `client_portal_users.id` CASCADE, indexed |
| `activity_type` | String(80) | no | upper-cased free text; system writes `PORTAL_USER_CREATED` |
| `activity_at` | DateTime(tz) | yes | caller-supplied; the system row leaves it null and relies on `created_at` |
| `related_reference_type` | String(80) | yes | e.g. `PORTAL_USER` |
| `related_reference_id` | String(180) | yes | |
| `ip_reference` | String(120) | yes | never written by the system |
| `user_agent_reference` | String(240) | yes | never written by the system |
| `notes` | Text | yes | |
| `created_at`, `updated_at` | DateTime(tz) | no | mixin |

Indexes: `ix_client_portal_activity_tenant_id`, `ix_client_portal_activity_user_id`. No index on
`(portal_user_id, created_at)` although the list route orders by `created_at desc`.

---

## 7. Keys, indexes and naming

```text
client_portal_users ─┬─< client_portal_entity_access >── entities        (CASCADE / CASCADE)
                     ├─< client_portal_document_shares ·· entities       (CASCADE / SET NULL)
                     └─< client_portal_activity                          (CASCADE)
tenants ──< all four (CASCADE)
```

`backend/app/models/base.py` sets the naming convention `ix_%(column_0_label)s`. The models declare
`index=True` on `tenant_id`, `portal_user_id` and `entity_id`, which autogenerate would name
`ix_client_portal_entity_access_portal_user_id`; the hand-written migration instead creates
`ix_client_portal_entity_access_user_id`, `ix_client_portal_document_shares_user_id` and
`ix_client_portal_activity_user_id`. The columns are indexed either way, but an Alembic autogenerate
diff would propose renames. `ix_client_portal_users_status` exists only in the migration.

---

## 8. Tenant isolation

Every table has a non-null, indexed `tenant_id` with a CASCADE FK to `tenants.id`. Child rows also carry
`tenant_id` directly (not only through `portal_user_id`), and the router filters every query by it. The
unique constraints are per tenant (`tenant_id, email`) or per portal user (`portal_user_id, entity_id`),
which is already tenant-bound.

---

## 9. Status / enum values

| Column | Documented values | Enforced in DB | Enforced in code |
| --- | --- | --- | --- |
| `client_portal_users.role` | `CLIENT_ADMIN`, `CLIENT_USER`, `VIEWER` | no | no (upper-case only) |
| `client_portal_users.status` | `INVITED`, `ACTIVE`, `SUSPENDED`, `DISABLED` | no | no (upper-case only) |
| `client_portal_activity.activity_type` | `PORTAL_USER_CREATED` (system); others free | no | no |

---

## 10. History tables

`client_portal_activity` is the module's history table (append-only by convention: there is no update
or delete route, but nothing at the DB level prevents updates). There is no `*_history` table for
changes to grants or shares, and no central audit log (`backend/app/audit/*` are placeholders).

---

## 11. Integrity gaps

1. `client_reference_id` and `document_reference` are free text; no FK to `clients` or `documents`.
2. `role`, `status`, `activity_type` lack CHECK constraints.
3. `email` column is `String(240)` while the `Email` schema type allows 320 characters; a 241–320 char
   address would fail at the database rather than at validation.
4. Model / migration index-name drift (§7).
5. No uniqueness on document shares; no index supporting `ORDER BY created_at DESC` on shares / activity.
6. `module_access_json` is `Text`, not `JSONB`, and is never parsed.

---

## 12. Retention and immutability

Portal users and their child rows are tenant data and cascade with the tenant. Activity rows should be
treated as retained evidence of what a client could see and did; the target design should forbid
updates / deletes on `client_portal_activity` and keep share rows (deactivate rather than delete) so that
"what was shared when" remains answerable. Document shares must never copy or overwrite the underlying
document; the download path (planned) must serve the immutable version from PR-013.

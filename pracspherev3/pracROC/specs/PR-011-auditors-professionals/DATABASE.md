# PR-011-auditors-professionals — DATABASE.md

## 1. Purpose

This document is the schema reference for PR-011: the three tables that hold professionals, their engagements
by entities and their certification capabilities. Every column, key and index below was read from the model
files in `backend/app/models/` and from `backend/migrations/versions/0011_auditors_professionals.py` on
2026-10-03. Nothing was run against a database in this review.

---

## 2. Tables

| Table | Model | Rows represent |
|---|---|---|
| `professionals` | `Professional` (`backend/app/models/professional.py`) | one auditor / CA / CS / CMA or other professional known to a tenant |
| `professional_entity_appointments` | `ProfessionalEntityAppointment` (`backend/app/models/professional_entity_appointment.py`) | one engagement of a professional by one entity, with its period and ADT-1 reference |
| `professional_certifications` | `ProfessionalCertification` (`backend/app/models/professional_certification.py`) | one certification a professional can or cannot give |

All tables are tenant scoped. All three models inherit `TimestampMixin` and `Base` from
`backend/app/models/base.py` and are imported in `backend/app/models/__init__.py`.

`backend/app/models/auditor.py` is a one-line legacy scaffold (`# auditor model`) and defines no table.

There is no table for an audit firm. A firm is the pair `firm_name` / `firm_registration_number` on a
`professionals` row.

---

## 3. `professionals`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python-side `default=uuid.uuid4`; no server default |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; index `ix_professionals_tenant_id` |
| `professional_type` | `String(60)` | No | Free text. The router stores it upper-case. The "Add Professional" form offers nine values (`PROFESSIONAL_TYPES` in `ProfessionalsPage.tsx`, default `STATUTORY_AUDITOR`) |
| `name` | `String(220)` | No | Index `ix_professionals_name`. Trimmed on create |
| `firm_name` | `String(240)` | Yes | Name of the audit or professional firm |
| `firm_registration_number` | `String(80)` | Yes | FRN |
| `membership_number` | `String(80)` | Yes | Institute membership number |
| `cop_number` | `String(80)` | Yes | Certificate-of-practice number |
| `pan` | `String(20)` | Yes | Stored upper-case by the router; clear text |
| `email` | `String(320)` | Yes | Stored lower-case by the router |
| `phone` | `String(40)` | Yes | |
| `institute` | `String(120)` | Yes | Free text. The add form offers `ICAI`, `ICSI`, `ICMAI`, `IBBI`, `BAR COUNCIL` |
| `city` | `String(120)` | Yes | |
| `state` | `String(120)` | Yes | |
| `status` | `String(40)` | No | Model `default="ACTIVE"`; migration `server_default="ACTIVE"` |
| `created_at` | `DateTime(timezone=True)` | No | `TimestampMixin`, `default=datetime.utcnow`; no server default |
| `updated_at` | `DateTime(timezone=True)` | No | `TimestampMixin`, `default` and `onupdate=datetime.utcnow`; no server default |

---

## 4. `professional_entity_appointments`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python-side `default=uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; index `ix_professional_entity_appointments_tenant_id` |
| `professional_id` | `UUID` | No | FK `professionals.id`, `ondelete="CASCADE"`; index `ix_professional_entity_appointments_professional_id` |
| `entity_id` | `UUID` | No | FK `entities.id`, `ondelete="CASCADE"`; index `ix_professional_entity_appointments_entity_id` |
| `appointment_type` | `String(80)` | No | Free text, stored upper-case. Only sample value in the repository: `STATUTORY_AUDITOR` (test file) |
| `appointment_date` | `Date` | Yes | Date the appointment was made |
| `term_start` | `Date` | Yes | Start of the engagement period |
| `term_end` | `Date` | Yes | End of the engagement period |
| `status` | `String(40)` | No | Model `default="ACTIVE"`; migration `server_default="ACTIVE"`; stored upper-case |
| `resignation_date` | `Date` | Yes | |
| `vacancy_reason` | `String(240)` | Yes | Free text |
| `adt1_status` | `String(60)` | Yes | Free text, stored as supplied (not upper-cased) |
| `adt1_srn` | `String(80)` | Yes | Free text; not a reference to an SRN record |
| `related_resolution_reference` | `String(240)` | Yes | Free text; not a reference to a resolution |
| `created_at` | `DateTime(timezone=True)` | No | `TimestampMixin` |
| `updated_at` | `DateTime(timezone=True)` | No | `TimestampMixin` |

---

## 5. `professional_certifications`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python-side `default=uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; index `ix_professional_certifications_tenant_id` |
| `professional_id` | `UUID` | No | FK `professionals.id`, `ondelete="CASCADE"`; index `ix_professional_certifications_professional_id` |
| `certification_code` | `String(80)` | No | Free text, stored upper-case. Only sample value in the repository: `AOC4` (test file) |
| `description` | `String(240)` | Yes | |
| `can_certify` | `Boolean` | No | Model `default=True`; migration `server_default=sa.true()` |
| `status` | `String(40)` | No | Model `default="ACTIVE"`; migration `server_default="ACTIVE"`; stored upper-case |
| `created_at` | `DateTime(timezone=True)` | No | `TimestampMixin` |
| `updated_at` | `DateTime(timezone=True)` | No | `TimestampMixin` |

---

## 6. Keys, constraints and indexes

### 6.1 Primary and foreign keys

| Table | Key | Target | `ondelete` |
|---|---|---|---|
| `professionals` | PK `id` | — | — |
| `professionals` | FK `tenant_id` | `tenants.id` | `CASCADE` |
| `professional_entity_appointments` | PK `id` | — | — |
| `professional_entity_appointments` | FK `tenant_id` | `tenants.id` | `CASCADE` |
| `professional_entity_appointments` | FK `professional_id` | `professionals.id` | `CASCADE` |
| `professional_entity_appointments` | FK `entity_id` | `entities.id` | `CASCADE` |
| `professional_certifications` | PK `id` | — | — |
| `professional_certifications` | FK `tenant_id` | `tenants.id` | `CASCADE` |
| `professional_certifications` | FK `professional_id` | `professionals.id` | `CASCADE` |

The migration does not name the primary-key or foreign-key constraints. `NAMING_CONVENTION` in
`backend/app/models/base.py` defines `pk_%(table_name)s` and
`fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`; the names present in a database were not
inspected in this review.

No table outside this batch has a foreign key to any of these three tables.

### 6.2 Unique and check constraints

None. No column or column combination is unique, and no check constraint exists.

### 6.3 Indexes

| Index | Table | Columns | Unique |
|---|---|---|---|
| `ix_professionals_tenant_id` | `professionals` | `tenant_id` | No |
| `ix_professionals_name` | `professionals` | `name` | No |
| `ix_professional_entity_appointments_tenant_id` | `professional_entity_appointments` | `tenant_id` | No |
| `ix_professional_entity_appointments_professional_id` | `professional_entity_appointments` | `professional_id` | No |
| `ix_professional_entity_appointments_entity_id` | `professional_entity_appointments` | `entity_id` | No |
| `ix_professional_certifications_tenant_id` | `professional_certifications` | `tenant_id` | No |
| `ix_professional_certifications_professional_id` | `professional_certifications` | `professional_id` | No |

---

## 7. Tenant isolation

- `tenant_id` is present, `NOT NULL` and individually indexed on all three tables.
- The router sets `tenant_id` from `context.tenant.id` on every insert; no schema accepts it from the client.
- Child rows carry their own `tenant_id` in addition to `professional_id`. The database does not check that a
  child's `tenant_id` equals its professional's `tenant_id`, nor that an appointment's `tenant_id` equals its
  entity's `tenant_id`. Consistency depends on `get_professional_or_404` and `validate_entity` in
  `backend/app/api/v1/professionals.py` (REQ-PRO-TEN-004 is `Planned`).
- There is no row-level security policy; isolation is application-level.

---

## 8. Status and enumeration values

No PostgreSQL enum type, lookup table or check constraint constrains any value. As built:

| Column | Values fixed in code | Enforced by the database |
|---|---|---|
| `professionals.status` | default `ACTIVE` | No |
| `professionals.professional_type` | none in the backend; the nine `PROFESSIONAL_TYPES` of the frontend add form (`STATUTORY_AUDITOR` … `VALUER`) | No |
| `professional_entity_appointments.status` | default `ACTIVE` | No |
| `professional_entity_appointments.appointment_type` | none | No |
| `professional_entity_appointments.adt1_status` | none | No |
| `professional_certifications.status` | default `ACTIVE` | No |
| `professional_certifications.certification_code` | none | No |

The target vocabularies are listed in [SPEC.md](SPEC.md) section 5.4 and must be configurable data, not
hard-coded constants.

---

## 9. History, retention and immutability

- **History tables:** none. `updated_at` is the only trace of a change; the prior value is lost.
- **Actor columns:** none (`created_by`, `updated_by` are absent).
- **Soft delete:** none. There is no `deleted_at` or `is_deleted` column; "inactive" is expressed through the
  free-text `status`.
- **Physical delete:** no route deletes a row. At database level every foreign key is `ON DELETE CASCADE`, so
  deleting a tenant removes everything, deleting a professional removes its appointments and certifications,
  and deleting an entity removes the appointments that reference it.
- **Filing evidence:** `adt1_srn` is typed text, not evidence. The acknowledgement and challan belong to
  [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md). Nothing in this schema stores a document.
- **Retention:** no retention rule is implemented. Engagement history is compliance history and must be kept
  for as long as the entity's records are kept; the cascade rules contradict that today.

---

## 10. Integrity gaps

| # | Gap | Effect | Requirement |
|---|---|---|---|
| 1 | No firm table | two partners of one firm are unrelated rows; the firm cannot be appointed or searched as a unit | REQ-PRO-DB-007 |
| 2 | No unique constraint on `membership_number` or `firm_registration_number` per tenant | duplicate masters for the same person or firm | REQ-PRO-DB-008 |
| 3 | No unique or exclusion constraint on appointments | the same professional can be appointed to the same entity with the same type and period any number of times | REQ-PRO-BE-007 |
| 4 | No unique constraint on (`professional_id`, `certification_code`) | the same capability can be recorded twice with conflicting `can_certify` values | — |
| 5 | No check `term_end >= term_start`; no check on `resignation_date` | reversed or inconsistent periods are stored | REQ-PRO-DB-009 |
| 6 | Free-text status, type and code columns | values drift (`Active`, `ACTIVE `, `RESIGNED`, `Resigned`); filters by exact match miss rows | REQ-PRO-BE-005 |
| 7 | `ON DELETE CASCADE` on `entity_id` and `professional_id` | engagement history can be erased by a delete elsewhere | REQ-PRO-DB-010 |
| 8 | Tenant consistency of child rows is not a database guarantee | a defect in another code path could create a cross-tenant appointment | REQ-PRO-TEN-004 |
| 9 | `adt1_srn` and `related_resolution_reference` are text | no referential link to SRN records or resolutions; the values can drift from the real filing | — |
| 10 | Search columns other than `name` are not indexed, and the search uses a leading wildcard | `ILIKE '%q%'` scans the tenant's rows; the list is also unbounded (PR-057 report: `UNBOUNDED_QUERY`, `PAGINATION`, medium) | REQ-PRO-API-007 |
| 11 | No composite index beginning with `tenant_id` | lookups by tenant and status, or tenant and entity, use single-column indexes | — |
| 12 | Server defaults exist in the migration only | model metadata and database differ; see [MIGRATION.md](MIGRATION.md) section 5 | — |
| 13 | PAN, email and phone are plain columns | no masking or column-level protection; see [SECURITY.md](SECURITY.md) | REQ-PRO-SEC-004 |

---

## 11. Example queries

Current statutory auditor candidates for one entity (illustrative; the status and type values are whatever the
tenant typed, because no vocabulary is enforced):

```sql
SELECT p.name, p.firm_name, p.firm_registration_number, a.term_start, a.term_end
FROM professional_entity_appointments AS a
JOIN professionals AS p ON p.id = a.professional_id AND p.tenant_id = a.tenant_id
WHERE a.tenant_id = :tenant_id
  AND a.entity_id = :entity_id
  AND a.appointment_type = 'STATUTORY_AUDITOR'
  AND a.status = 'ACTIVE'
ORDER BY a.appointment_date DESC;
```

No endpoint runs this query today; appointments are reachable only through a professional
(see [API.md](API.md) section 8).

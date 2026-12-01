# PR-009-directors-kmp — BACKEND.md

## 1. Purpose

This document describes the backend of **PR-009 — Directors and KMP** as it exists in the working tree: files,
models, schemas, every router function, the rules it enforces, and the target-state components that are not
built. It was produced by reading the source on 2026-10-03; nothing was executed.

---

## 2. Module Layout

```text
backend/
  app/
    api/
      router.py                              includes directors_kmp_router with prefix settings.api_prefix
      v1/
        directors_kmp.py                     router: 4 helpers + 17 handlers (240 lines)
        directors.py                         comment-only scaffold, not registered, not part of this module
    models/
      director_kmp_person.py                 DirectorKmpPerson          -> director_kmp_people
      director_kmp_appointment.py            DirectorKmpAppointment     -> director_kmp_appointments
      director_kmp_compliance_status.py      DirectorKmpComplianceStatus-> director_kmp_compliance_status
      director_kmp_disclosure.py             DirectorKmpDisclosure      -> director_kmp_disclosures
      other_directorship.py                  OtherDirectorship          -> other_directorships
      security_audit_event.py                SecurityAuditEvent (PR-048), written by update_appointment
      director.py                            comment-only scaffold
      __init__.py                            imports the five classes
    schemas/
      directors_kmp.py                       12 Pydantic models
  migrations/versions/
    0009_directors_kmp.py
  tests/
    test_directors_kmp_models.py
    test_directors_tenant_lists.py
```

There is no service, repository, event or worker file for this module.

---

## 3. Models

All five inherit `TimestampMixin` and `Base` from `backend/app/models/base.py`, use a UUID primary key with
`default=uuid.uuid4`, and carry `tenant_id` (FK `tenants.id`, `ondelete="CASCADE"`, indexed).

| Class | Notable members |
|---|---|
| `DirectorKmpPerson` | `person_type` (default `DIRECTOR`), `din`, `name`, `father_name`, `date_of_birth`, `nationality`, `pan`, `passport_number`, `email`, `phone`, six address columns, `status` (default `ACTIVE`); relationship `appointments` with `cascade="all, delete-orphan"` |
| `DirectorKmpAppointment` | `person_id`, `entity_id`, `designation`, `category`, `appointment_date`, `cessation_date`, `appointment_status` (default `ACTIVE`), `related_form`, `related_srn`; relationship `person` |
| `DirectorKmpComplianceStatus` | `person_id`, `din_status`, `dir3_kyc_status`, `dir3_kyc_last_checked`, `dsc_status`, `dsc_expiry_date`, `disqualification_status`; `UniqueConstraint("tenant_id", "person_id")` |
| `DirectorKmpDisclosure` | `person_id`, optional `entity_id` (`ondelete="SET NULL"`), `disclosure_type`, `financial_year`, `disclosure_date`, `status` (default `PENDING`), `document_reference`, `notes` |
| `OtherDirectorship` | `person_id`, `company_name`, `cin`, `designation`, `appointment_date`, `cessation_date`, `status` (default `ACTIVE`), `source` |

Only appointments have an ORM relationship to the person; the other child tables are reached by explicit queries.
Column detail is in [DATABASE.md](DATABASE.md).

---

## 4. Schemas

`backend/app/schemas/directors_kmp.py`:

| Schema | Use | Notes |
|---|---|---|
| `DirectorKmpCreate` | `POST` person | `name` 2–180 required; `person_type` default `DIRECTOR`; `status` default `ACTIVE`; includes `passport_number` and the six address fields |
| `DirectorKmpUpdate` | `PATCH` person | All fields optional; includes the address fields; no `passport_number` |
| `DirectorKmpRead` | Person responses | `from_attributes`; includes address fields, `created_at`, `updated_at`; no `tenant_id`, no `passport_number` |
| `AppointmentCreate` | `POST` appointment | `entity_id` and `designation` (2–120) required; `appointment_status` default `ACTIVE` |
| `AppointmentUpdate` | `PATCH` appointment | All seven non-key fields optional; no `entity_id` |
| `AppointmentRead` | Appointment responses | `AppointmentCreate` + `id`, `person_id`, `created_at`, `updated_at` |
| `ComplianceStatusUpsert` | `PUT` compliance status | Six optional fields, all default `None` |
| `ComplianceStatusRead` | Status responses | `ComplianceStatusUpsert` + `id`, `person_id`, `updated_at` |
| `DisclosureCreate` | `POST` disclosure | `disclosure_type` (2–40) required; `status` default `PENDING` |
| `DisclosureRead` | Disclosure responses | `DisclosureCreate` + `id`, `person_id`, `created_at` |
| `OtherDirectorshipCreate` | `POST` other directorship | `company_name` (2–240) required; `status` default `ACTIVE` |
| `OtherDirectorshipRead` | Responses | `OtherDirectorshipCreate` + `id`, `person_id` |

Validation is limited to required / optional, type and length. There are no pattern validators, enums,
cross-field validators or `EmailStr`.

---

## 5. Router

`backend/app/api/v1/directors_kmp.py` — `router = APIRouter(tags=["directors-kmp"])`. Every handler depends on
`get_db` and `get_tenant_context`.

### 5.1 Helpers and constants

| Name | Behaviour |
|---|---|
| `require_admin(context)` | Raises 403 `Director/KMP administration permission required` unless `context.membership_role` is `owner`, `admin` or `superuser` |
| `get_person_or_404(db, tenant_id, person_id)` | Selects the person by `id` and `tenant_id`; raises 404 `Director/KMP not found` |
| `validate_entity(db, tenant_id, entity_id)` | Selects the entity by `id` and `tenant_id`; raises 400 `Invalid entity` |
| `APPOINTMENT_AUDIT_FIELDS` | `designation`, `category`, `appointment_date`, `cessation_date`, `appointment_status`, `related_form`, `related_srn` |
| `appointment_snapshot(row)` | `json.dumps` of the audit fields (values as strings or `null`), `sort_keys=True` |

### 5.2 Handlers (router order)

| Handler | Route | Behaviour |
|---|---|---|
| `list_people` | `GET /directors-kmp` | Tenant filter; optional `q` (`ILIKE` on name, DIN, PAN, email), `person_type`, `status` (query alias for `person_status`); ordered by name; returns all rows |
| `create_person` | `POST /directors-kmp` | Admin. Builds the person with upper-cased `person_type`, `din`, `pan`, `status`, lower-cased `email`, stripped `name`, plus passport and address fields; `flush()`; adds an empty `DirectorKmpComplianceStatus`; one `commit()` |
| `list_all_appointments` | `GET /directors-kmp/appointments` | Tenant filter; optional `entity_id`, `status` (upper-cased, alias for `appointment_status`); `appointment_date` desc nulls last, `created_at` desc |
| `list_all_compliance_statuses` | `GET /directors-kmp/compliance-statuses` | Tenant filter only; no ordering |
| `list_all_disclosures` | `GET /directors-kmp/disclosures` | Tenant filter; optional `financial_year`; `disclosure_date` desc nulls last, `created_at` desc |
| `list_all_other_directorships` | `GET /directors-kmp/other-directorships` | Tenant filter; ordered by `company_name` |
| `get_person` | `GET /directors-kmp/{person_id}` | `get_person_or_404` |
| `update_person` | `PATCH /directors-kmp/{person_id}` | Admin. `model_dump(exclude_unset=True)`, normalises case for non-empty `din`, `pan`, `person_type`, `status`, `email`, sets attributes, commits |
| `list_appointments` | `GET …/{person_id}/appointments` | Verifies the person; filters on tenant and person; `appointment_date` descending |
| `create_appointment` | `POST …/{person_id}/appointments` | Admin; verifies person and entity; upper-cases `appointment_status`; commits |
| `update_appointment` | `PATCH …/{person_id}/appointments/{appointment_id}` | Admin; verifies person, then loads the appointment by `id`, `tenant_id`, `person_id` (404 `Appointment not found`); drops explicit `null` for `designation` / `appointment_status`; upper-cases `appointment_status`; compares snapshots and, if changed, adds a `SecurityAuditEvent` (see section 8); commits |
| `get_compliance_status` | `GET …/{person_id}/compliance-status` | Verifies the person; 404 `Compliance status not found` if no row |
| `upsert_compliance_status` | `PUT …/{person_id}/compliance-status` | Admin; loads or creates the row; copies every field of `payload.model_dump()` (omitted fields become `None`); commits |
| `list_disclosures` | `GET …/{person_id}/disclosures` | Verifies the person; `disclosure_date` descending |
| `create_disclosure` | `POST …/{person_id}/disclosures` | Admin; verifies person and, if given, entity; upper-cases `disclosure_type` and `status`; commits |
| `list_other_directorships` | `GET …/{person_id}/other-directorships` | Verifies the person; ordered by `company_name` |
| `create_other_directorship` | `POST …/{person_id}/other-directorships` | Admin; verifies person; upper-cases `cin` and `status`; commits |

The tenant-wide listings are declared before `/directors-kmp/{person_id}` so their literal path segments are not
parsed as a person ID.

---

## 6. Validation and Business Rules Actually Enforced

1. Tenant scoping of every read and write.
2. Entity of an appointment or disclosure must belong to the tenant.
3. An appointment update must match the person in the path and the tenant.
4. One compliance-status row per person per tenant (database unique constraint plus load-or-create in the handler).
5. A compliance-status row is created with every person created through the API.
6. Case normalisation of DIN, PAN, CIN, e-mail, types and statuses (compliance-status values are stored as sent).
7. Length limits from the schemas; `NOT NULL` appointment fields cannot be nulled through `PATCH`.

Not enforced: DIN / PAN / CIN format, DIN uniqueness, allowed values for any type or status, date order
(cessation after appointment), date of birth sanity, overlapping appointments, entity type or status (an
appointment can be attached to any entity of the tenant, including an LLP or an inactive entity), mandatory DIN
for `DIRECTOR`, consistency between `cessation_date` and `appointment_status`, status-transition rules.

Further static observations:

- `update_person` cannot set `passport_number`, does not strip `name` (create does) and accepts explicit `null`
  for the `NOT NULL` columns `name`, `person_type` and `status`.
- `list_people` compares `person_type` and `status` exactly, so a lower-case filter value does not match the
  upper-case stored value; `list_all_appointments` does upper-case its `status` filter.
- `q` is passed as a bound parameter; `%` and `_` inside it act as wildcards.

---

## 7. Authorization as Built

- Reads: any caller for whom `get_tenant_context` succeeds (an active member of the tenant, or a superuser).
- Writes: `require_admin`. `membership_role` is the caller's membership role, or `superuser` when a superuser has
  no membership in the tenant. A superuser who does hold a membership is evaluated on that membership's role.
- `require_permission` (`backend/app/core/permissions.py`) and `require_permission_code`
  (`backend/app/core/rbac.py`) are not used by this router. The PR-056 report (generated 2026-10-02) lists the role
  guard in this file as an informational `AUTHORIZATION` finding to confirm.

---

## 8. History, Audit and Error Handling

- Audit as built: only `update_appointment` writes an audit record. When the snapshot changes it adds a
  `SecurityAuditEvent` with `tenant_id`, `entity_id` (the appointment's entity), `event_category` `DATA_CHANGE`,
  `event_type` `DIRECTOR_KMP_APPOINTMENT_UPDATED`, `event_at` (UTC now), `actor_reference` (the user ID from the
  tenant context), `module_code` `DIRECTORS_KMP`, `target_reference_type` `DIRECTOR_KMP_APPOINTMENT`,
  `target_reference_id`, `action` `UPDATE`, `outcome` `SUCCESS`, `before_json`, `after_json`. The audit row is
  committed in the same transaction as the change.
- Not audited: person create / update, appointment create, compliance-status upsert, disclosure and
  other-directorship create. No module history table exists and no model has actor columns.
  `backend/app/audit/*` is a placeholder, so there is no central audit service; the handler writes the model directly.
- Transactions: one `commit()` per handler; `create_person` commits the person and its status row together.
  No handler catches `IntegrityError`; a database constraint failure surfaces as the generic 500 envelope.
- Errors raised: 400, 403, 404 through `HTTPException`; 422 from FastAPI validation; the envelope is added by
  `backend/app/core/exceptions.py`.
- Performance findings in the PR-057 report for this file (report generated 2026-10-02, before the tenant-wide
  routes were added): medium `UNBOUNDED_QUERY`, medium `PAGINATION`, low `QUERY_EXECUTION` (`db.execute=8`, a
  count the current file exceeds).

---

## 9. Target State (Planned)

| Item | Description | Status |
|---|---|---|
| Service layer | `backend/app/services/` module holding create / update / cessation logic, called by thin handlers | Planned |
| Identifier validation | DIN (eight digits), PAN and CIN pattern checks; duplicate DIN → 409 | Planned |
| Appointment lifecycle | Date-order rule, status transitions, status derived from dates, maker-checker approval of cessations | Planned |
| Value sets | Enumerated `person_type`, statuses, designations and disclosure types, configurable rather than hard-coded | Planned |
| History and audit | Audit record on every mutation (not only appointment updates), through a shared audit service | Planned |
| Pagination | Bounded `limit` / `offset` on all list handlers | Planned |
| Permission codes | Replace `require_admin` with `require_permission_code` and seeded codes | Planned |
| Compliance rules | DIR-3 KYC, MBP-1 and DIR-8 obligations generated by the rule engine (PR-014), not typed by hand | Planned |
| MCA adapter | DIN / KYC status lookups through the PR-033 integration layer, storing source and checked-at | Planned |
| Events / workers | Appointment and cessation events for PR-020 filing and PR-026 registers; DSC-expiry and KYC reminders | Planned |
| Source hygiene | The five model files, the schema file, the router and the migration start with a UTF-8 byte-order mark; remove it when the files are next edited | Planned |

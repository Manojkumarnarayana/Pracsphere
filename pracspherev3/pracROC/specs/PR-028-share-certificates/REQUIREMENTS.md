# PR-028-share-certificates — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for PR-028 Share Certificates and records, for each one,
whether the working tree satisfies it. Status values: `Built` (present in source), `Partial` (present but
incomplete), `Planned` (not implemented). Status reflects a static review on 2026-10-03; nothing was executed.

---

## 2. Scope

Requirements cover the share-certificate record, numbering, distinctive numbers, the issue / reissue /
duplicate lifecycle, certificate generation and printing, the certificate register, the REST API, the two
screens, tenancy, security, audit, tests and documentation. Requirement code: `SCT`.

Evidence path abbreviations used below:

| Abbreviation | Path |
|---|---|
| router | `backend/app/api/v1/share_certificates.py` |
| schemas | `backend/app/schemas/share_certificates.py` |
| model | `backend/app/models/share_certificate.py` |
| history model | `backend/app/models/share_certificate_history.py` |
| migration | `backend/migrations/versions/0028_share_certificates.py` |
| client | `frontend/src/api/shareCertificates.ts` |
| dashboard | `frontend/src/pages/share-certificates/ShareCertificatesDashboardPage.tsx` |
| details | `frontend/src/pages/share-certificates/ShareCertificateDetailsPage.tsx` |
| tests | `backend/tests/test_share_certificate_models.py` |

---

## 3. Backend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-BE-001 | The system must store a share certificate with entity, capital profile, share class, holder, certificate number, folio, number of shares, distinctive range, issue date, type, status, source references, document reference and notes. | Built | model; `create_share_certificate` in router |
| REQ-SCT-BE-002 | On create, the system must reject an entity, capital profile, share class or source transaction that does not belong to the tenant and to each other. | Built | `validate_links` in router |
| REQ-SCT-BE-003 | The system must reject a duplicate certificate number for the same entity. | Built | unique constraint; `IntegrityError` → 409 in router |
| REQ-SCT-BE-004 | The system must allocate the next certificate number from a configured series per entity when none is supplied. | Planned | number is required in `ShareCertificateCreate` |
| REQ-SCT-BE-005 | The system must validate that the distinctive range is numeric, ordered, equal in size to the number of shares and not overlapping another live certificate of the same share class. | Planned | columns are free text |
| REQ-SCT-BE-006 | The system must reject a number of shares that is zero or negative. | Planned | `number_of_shares: Decimal` has no bound in schemas |
| REQ-SCT-BE-007 | The system must restrict `status` and `certificate_type` to a defined set of values and allow only defined status transitions. | Planned | any string is accepted and upper-cased |
| REQ-SCT-BE-008 | The system must provide lifecycle actions for cancel, surrender, mark lost, split, consolidate, renew and issue duplicate, each linking a replacement certificate to the certificate it replaces. | Planned | only a generic PATCH of `status` / `certificate_type` exists |
| REQ-SCT-BE-009 | The system must generate the certificate document from a versioned template and store it as an immutable, versioned document. | Planned | no generation code; `document_reference` is free text |
| REQ-SCT-BE-010 | The system must record each print of a certificate (who, when, copy number) and capture signatories. | Planned | no print code or columns |
| REQ-SCT-BE-011 | The system must produce a certificate register per entity and a register of renewed and duplicate certificates. | Planned | no register code |
| REQ-SCT-BE-012 | The system must write a history row when a certificate is created and whenever its status changes. | Built | `CERTIFICATE_CREATED`, `STATUS_CHANGED` in router |
| REQ-SCT-BE-013 | The system must keep certificate identity fields (entity, class, holder, number, quantity, issue date) immutable after issue. | Built | fields absent from `ShareCertificateUpdate` |
| REQ-SCT-BE-014 | The system must require approval by a second user before a certificate becomes `ISSUED`. | Planned | no approval step |
| REQ-SCT-BE-015 | Business logic must live in a service layer, not in route handlers. | Planned | all logic is in router |

---

## 4. Database requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-DB-001 | `share_certificates` and `share_certificate_history` must exist with the columns in [DATABASE.md](DATABASE.md). | Built | migration; model; history model |
| REQ-SCT-DB-002 | Both tables must carry a non-null, indexed `tenant_id` with a foreign key to `tenants`. | Built | migration (`ix_share_certificates_tenant_id`, `ix_share_certificate_history_tenant_id`) |
| REQ-SCT-DB-003 | `(tenant_id, entity_id, certificate_number)` must be unique. | Built | `uq_share_certificate_tenant_entity_number` |
| REQ-SCT-DB-004 | Every foreign-key column must be indexed. | Partial | `source_transaction_id` has no index (PR-055 Low `INDEX_COVERAGE`) |
| REQ-SCT-DB-005 | `status` and `certificate_type` must be constrained to the allowed values. | Planned | free-text `String(40)` / `String(60)` |
| REQ-SCT-DB-006 | A replacement certificate must reference the certificate it replaces. | Planned | no such column |
| REQ-SCT-DB-007 | Deleting an entity or capital profile must not silently delete certificate history. | Planned | `ON DELETE CASCADE` on `entity_id`, `capital_profile_id` |
| REQ-SCT-DB-008 | History rows must record the acting user. | Planned | no actor column in history model |
| REQ-SCT-DB-009 | All schema must be created by an Alembic migration with a working downgrade. | Built | migration `upgrade()` / `downgrade()` (not executed in this review) |

---

## 5. API requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-API-001 | `GET /api/v1/share-certificates` must list the tenant's certificates with `q`, `entity_id`, `share_class_id` and `status` filters. | Built | `list_share_certificates` |
| REQ-SCT-API-002 | `POST /api/v1/share-certificates` must create a certificate and return 201. | Built | `create_share_certificate` |
| REQ-SCT-API-003 | `GET /api/v1/share-certificates/{certificate_id}` must return one certificate or 404. | Built | `get_share_certificate` |
| REQ-SCT-API-004 | `PATCH /api/v1/share-certificates/{certificate_id}` must update the mutable fields. | Built | `update_share_certificate` |
| REQ-SCT-API-005 | `GET` and `POST /api/v1/share-certificates/{certificate_id}/history` must list and append history. | Built | `list_share_certificate_history`, `create_share_certificate_history` |
| REQ-SCT-API-006 | List endpoints must be paginated with a bounded page size. | Planned | no `limit` / `offset`; PR-057 Medium `UNBOUNDED_QUERY`, `PAGINATION` |
| REQ-SCT-API-007 | Responses must include `created_at` and `updated_at`. | Planned | `ShareCertificateRead` and `ShareCertificateHistoryRead` omit them |
| REQ-SCT-API-008 | The API must expose lifecycle action, generate, print and register endpoints. | Planned | see "Planned endpoints" in [API.md](API.md) |
| REQ-SCT-API-009 | PATCH must reject `null` for `status` and `certificate_type`. | Planned | `ShareCertificateUpdate` types both as optional strings that accept `null` |
| REQ-SCT-API-010 | Errors must use the platform error body (`detail` plus `error{code,message,request_id}`). | Built | `backend/app/core/exceptions.py` (global handlers) |

---

## 6. Frontend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-FE-001 | `#share-certificates` must show a searchable list with certificate number, holder, folio, shares, distinctive range, issue date, type and status. | Built | dashboard |
| REQ-SCT-FE-002 | The list must offer Company, Share Class and Certificate Status filters. | Built | dashboard `FilterBar` (applied in the browser over the full list) |
| REQ-SCT-FE-003 | The list must show share class, face value, signatories, source and print availability columns as in the mock. | Partial | share class, face value and source shown; signatories and print availability absent |
| REQ-SCT-FE-004 | Summary cards must show totals for the tenant, not for the loaded page. | Partial | cards are computed in the browser from the filtered rows |
| REQ-SCT-FE-005 | `#share-certificates/<id>` must show certificate details and activity history. | Built | details |
| REQ-SCT-FE-006 | The details screen must show share class, entity, holder reference and notes. | Planned | not rendered in details |
| REQ-SCT-FE-007 | Users with permission must be able to record, generate, print, cancel, renew and issue a duplicate certificate from the UI. | Partial | dashboard records a certificate (`createShareCertificate`) and cancels / marks issued (`updateShareCertificate`); no generate, print, renew or duplicate action |
| REQ-SCT-FE-008 | Both screens must show loading, empty and error states. | Partial | dashboard uses `QueryState` and empty texts; details has a `Skeleton` but no error handling (PR-058 Low `ERROR_STATE`) |
| REQ-SCT-FE-009 | Both screens must use the shared `ui` primitives and tokens of `DESIGN.md`. | Partial | dashboard uses `Page`, `StatGrid`, `StatCard`, `FilterBar`, `SectionCard`, `QueryState`, `StatusTag`; details uses `Page` with raw antd `Card`, `Descriptions`, `Tag` |
| REQ-SCT-FE-010 | Actions must be hidden or disabled for users without permission. | Planned | `frontend/src/app/permissions.ts` is a placeholder |

---

## 7. Security requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-SEC-001 | Every route must require a valid Bearer token. | Built | `get_tenant_context` depends on `get_current_user` |
| REQ-SCT-SEC-002 | Mutations must be restricted to authorised roles. | Partial | `require_admin`: `owner`, `admin`, `superuser` |
| REQ-SCT-SEC-003 | Access must be governed by permission codes for view, issue, cancel, print and manage. | Planned | no permission code is used |
| REQ-SCT-SEC-004 | Request bodies must be validated for type and length. | Built | `Field(...)` limits in schemas |
| REQ-SCT-SEC-005 | History must not be writable with arbitrary event types by clients. | Planned | `create_share_certificate_history` accepts any `event_type` |

---

## 8. Audit requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-AUD-001 | Creation and status change must be recorded. | Built | history rows written in router |
| REQ-SCT-AUD-002 | Every audit record must identify the acting user and time. | Partial | `created_at` only; no actor; `event_at` is not set on automatic rows |
| REQ-SCT-AUD-003 | Changes to any mutable field must be recorded with old and new values. | Planned | only `status` changes are recorded |
| REQ-SCT-AUD-004 | Mutations must be written to the central audit log. | Planned | `backend/app/audit/*` are placeholders |

---

## 9. Tenancy requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-TEN-001 | Every query must filter by the tenant resolved from `X-Tenant-ID`. | Built | all six handlers and `get_certificate_or_404` |
| REQ-SCT-TEN-002 | A certificate of another tenant must be reported as 404. | Built | `get_certificate_or_404` |
| REQ-SCT-TEN-003 | Referenced records must be validated against the tenant. | Built | `validate_links` |
| REQ-SCT-TEN-004 | History rows must carry the tenant of their certificate. | Built | `tenant_id=context.tenant.id` in both history writes |

---

## 10. Test requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-TEST-001 | Model tests must cover construction of both models. | Built | tests (3 functions) |
| REQ-SCT-TEST-002 | API tests must cover each route, including 400, 403, 404, 409 and 422 paths. | Planned | none |
| REQ-SCT-TEST-003 | A tenant-isolation test must prove cross-tenant reads and writes fail. | Planned | none |
| REQ-SCT-TEST-004 | Frontend tests must cover both screens. | Planned | no component test; `frontend/src/app/routes.test.tsx` only checks that `#share-certificates` resolves |
| REQ-SCT-TEST-005 | Tests must cover numbering, distinctive-range validation and lifecycle transitions once built. | Planned | features not built |

---

## 11. Documentation requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SCT-DOC-001 | The spec folder must contain the 12 standard documents. | Built | this folder |
| REQ-SCT-DOC-002 | The domain reference `docs/secretarial/share-certificates.md` must describe the module. | Partial | file exists; maintained outside this folder |
| REQ-SCT-DOC-003 | Statutory values must be referenced as configurable rules, never as fixed constants. | Built | [SPEC.md](SPEC.md) section 5.1 |

---

## 12. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| Backend (15) | 5 | 0 | 10 |
| Database (9) | 4 | 1 | 4 |
| API (10) | 6 | 0 | 4 |
| Frontend (10) | 3 | 5 | 2 |
| Security (5) | 2 | 1 | 2 |
| Audit (4) | 1 | 1 | 2 |
| Tenancy (4) | 4 | 0 | 0 |
| Test (5) | 1 | 0 | 4 |
| Documentation (3) | 2 | 1 | 0 |

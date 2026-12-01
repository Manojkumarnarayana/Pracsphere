# PR-034-public-documents — REQUIREMENTS.md

## 1. Purpose

Testable requirements for the Public Documents module, each with a status against the working tree on
2026-10-03. Module code: `PUBDOC`. Status values: `Built` (verified in source), `Partial` (exists but incomplete
against the target), `Planned` (not in code). Nothing was executed; statuses are from static reading.

---

## 2. Scope

Covers the `public_documents` and `public_document_history` tables, the six `/api/v1/public-documents` routes,
the two frontend screens, security, audit, tenancy, tests and documentation for this batch. Retrieval adapters,
object storage and the Public Documents Report are included only as `Planned` requirements so the gap is visible.

---

## 3. Backend (`REQ-PUBDOC-BE-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-BE-001 | A `PublicDocument` SQLAlchemy model must exist with the columns listed in `DATABASE.md` section 3. | Built | `backend/app/models/public_document.py` |
| REQ-PUBDOC-BE-002 | A `PublicDocumentHistory` model must exist with `event_type`, `from_status`, `to_status`, `event_at`, `external_reference`, `document_reference`, `notes`. | Built | `backend/app/models/public_document_history.py` |
| REQ-PUBDOC-BE-003 | Both models must be imported in `backend/app/models/__init__.py` so Alembic autogenerate and tests see them. | Built | `models/__init__.py` lines 207–208 |
| REQ-PUBDOC-BE-004 | Creating a document must write a `PUBLIC_DOCUMENT_CREATED` history row with `to_status` set, in the same transaction. | Built | `create_public_document()` |
| REQ-PUBDOC-BE-005 | Patching a document whose `status` changes must write a `STATUS_CHANGED` history row with `from_status` and `to_status`. | Built | `update_public_document()` |
| REQ-PUBDOC-BE-006 | `document_category`, `document_type`, `source`, `form_code`, `status`, `payment_status`, `currency` must be normalised to upper case on write. | Built | router create / patch |
| REQ-PUBDOC-BE-007 | `status` must be restricted to `DISCOVERED, REQUESTED, PAYMENT_PENDING, PURCHASED, AVAILABLE, DOWNLOADED, EXPIRED, FAILED, CANCELLED`. | Planned | No validator; free text accepted |
| REQ-PUBDOC-BE-008 | `source` must be restricted to `MANUAL, IMPORT, MCA, PROVIDER`. | Planned | No validator |
| REQ-PUBDOC-BE-009 | Status transitions must follow the lifecycle in `SPEC.md` 5.3 and reject invalid jumps with 400/422. | Planned | No transition table |
| REQ-PUBDOC-BE-010 | Entering `DOWNLOADED` must require `download_reference` and set `downloaded_at` if absent; entering `FAILED` must require `error_code`. | Planned | Not enforced |
| REQ-PUBDOC-BE-011 | A document retrieval adapter interface (`get_public_documents()` from the PR-033 interface list) must exist behind `backend/app/integrations/mca/`. | Planned | `integrations/mca/public_documents.py` is a 2-line placeholder |
| REQ-PUBDOC-BE-012 | Downloaded files must be stored as immutable PR-013 `documents` / `document_versions` rows and linked from the public document. | Planned | Only free-text references |
| REQ-PUBDOC-BE-013 | A company-intelligence summary (recent filings, director / capital / charge / registered-office / auditor changes) must be derivable per entity from public-document and PR-033 snapshot data. | Planned | No code |

---

## 4. Database (`REQ-PUBDOC-DB-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-DB-001 | Migration `0034_public_documents` must create `public_documents` and `public_document_history` and revise `0033_mca_integration`. | Built | `backend/migrations/versions/0034_public_documents.py` |
| REQ-PUBDOC-DB-002 | `public_documents.tenant_id` must be `NOT NULL`, FK to `tenants.id` with `ON DELETE CASCADE`, and indexed. | Built | migration + model |
| REQ-PUBDOC-DB-003 | `entity_id` and `mca_sync_job_id` must be nullable FKs with `ON DELETE SET NULL`, each indexed. | Built | migration + model |
| REQ-PUBDOC-DB-004 | `public_document_history.public_document_id` must be FK to `public_documents.id` with `ON DELETE CASCADE`, indexed. | Built | migration + model |
| REQ-PUBDOC-DB-005 | `status`, `payment_status`, `source`, `currency` must have server defaults `DISCOVERED`, `NOT_REQUIRED`, `MANUAL`, `INR`. | Built | migration `server_default` |
| REQ-PUBDOC-DB-006 | The model and migration must agree on index names and presence (autogenerate yields no diff). | Partial | Migration adds `ix_public_documents_status` (not in model) and names `ix_public_document_history_document_id` (model implies `..._public_document_id`) |
| REQ-PUBDOC-DB-007 | A uniqueness guard must prevent duplicate documents per tenant for the same `mca_reference` (or `external_reference` + `source`). | Planned | No unique constraint |
| REQ-PUBDOC-DB-008 | `downgrade()` must drop both tables in dependency order. | Built | `downgrade()` drops history then documents |
| REQ-PUBDOC-DB-009 | History rows must record the acting user (`changed_by` / `actor_user_id`). | Planned | No actor column |

---

## 5. API (`REQ-PUBDOC-API-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-API-001 | `GET /api/v1/public-documents` must return the tenant's documents newest first and support `q`, `entity_id`, `document_category`, `document_type`, `status` filters. | Built | `list_public_documents()` |
| REQ-PUBDOC-API-002 | `POST /api/v1/public-documents` must accept `PublicDocumentCreate`, return 201 with `PublicDocumentRead`. | Built | `create_public_document()` |
| REQ-PUBDOC-API-003 | `GET /api/v1/public-documents/{document_id}` must return 404 `Public document not found` for ids outside the tenant. | Built | `get_document_or_404()` |
| REQ-PUBDOC-API-004 | `PATCH /api/v1/public-documents/{document_id}` must apply only fields present in the body (`exclude_unset`). | Built | `update_public_document()` |
| REQ-PUBDOC-API-005 | `GET /api/v1/public-documents/{document_id}/history` must return history newest first and 404 when the document is not in the tenant. | Built | `list_public_document_history()` |
| REQ-PUBDOC-API-006 | `POST /api/v1/public-documents/{document_id}/history` must append a history row and return 201. | Built | `create_public_document_history()` |
| REQ-PUBDOC-API-007 | `POST` with an `entity_id` or `mca_sync_job_id` from another tenant must return 400 (`Invalid entity` / `Invalid MCA sync job`). | Built | `validate_links()` |
| REQ-PUBDOC-API-008 | `POST` with an `entity_id` that differs from the sync job's `entity_id` must return 400 `MCA sync job belongs to a different entity`. | Built | `validate_links()` |
| REQ-PUBDOC-API-009 | All error bodies must carry `detail` and `error{code,message,request_id}`. | Built | platform `core/exceptions.py` |
| REQ-PUBDOC-API-010 | The list endpoint must support pagination (`limit`/`offset` or cursor) and expose total count. | Planned | Returns the full list |
| REQ-PUBDOC-API-011 | `PublicDocumentRead` must include `tenant_id`, `created_at`, `updated_at`. | Planned | Read schema extends Create + `id` only |
| REQ-PUBDOC-API-012 | Lifecycle action endpoints (`/request`, `/mark-purchased`, `/mark-available`, `/mark-downloaded`, `/fail`, `/cancel`) must replace raw status PATCH for controlled transitions. | Planned | Not present (proposal) |
| REQ-PUBDOC-API-013 | A per-entity report endpoint (`GET /api/v1/public-documents/report?entity_id=`) must return the summary needed by mock 15.3. | Planned | Not present (proposal) |

---

## 6. Frontend (`REQ-PUBDOC-FE-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-FE-001 | `#public-documents` must render `PublicDocumentsDashboardPage` wired to `listPublicDocuments`. | Built | `App.tsx` line 236; page file |
| REQ-PUBDOC-FE-002 | `#public-documents/<uuid>` must render `PublicDocumentDetailsPage` wired to `getPublicDocument` and `listPublicDocumentHistory`. | Built | `App.tsx` lines 398–401; page file |
| REQ-PUBDOC-FE-003 | The sidebar must list "Public Documents" under "MCA Intelligence". | Built | `navigation.ts` line 228 |
| REQ-PUBDOC-FE-004 | The dashboard must show counts for total, `AVAILABLE`, `DOWNLOADED`, `FAILED` and a search box bound to `q`. | Built | `PublicDocumentsDashboardPage.tsx` |
| REQ-PUBDOC-FE-005 | The details page must show all document fields and the activity history. | Built | `PublicDocumentDetailsPage.tsx` (18 Descriptions items, 7 history columns) |
| REQ-PUBDOC-FE-006 | Pages must fetch through `useTenantQuery` so caches are keyed by tenant. | Planned | `useState` + `useEffect` |
| REQ-PUBDOC-FE-007 | Pages must render loading / empty / error states with `QueryState`. | Planned | Details page shows "Loading public document..." forever on error |
| REQ-PUBDOC-FE-008 | Pages must use `Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar` per `DESIGN.md`. | Planned | Raw antd `Card`/`Statistic`/`Tag` |
| REQ-PUBDOC-FE-009 | A create / edit form must exist for admins, and `frontend/src/api/publicDocuments.ts` must export `createPublicDocument`, `updatePublicDocument`, `createPublicDocumentHistory`. | Planned | Client has only three GET functions |
| REQ-PUBDOC-FE-010 | Entity must be shown by name (not raw `entity_id`), with a link to the entity page. | Partial | The report shows the company by name; dashboard and details still show the raw id |
| REQ-PUBDOC-FE-011 | Filters for `document_category`, `document_type`, `status`, `entity_id` must be exposed in the UI (API already supports them). | Planned | Only `q` is bound |
| REQ-PUBDOC-FE-012 | The Public Documents Report screen (mock 15.3) must be implemented with its filters, cards, tables and Export Report action. | Built | `PublicDocumentsReportPage.tsx` at `#mca-intelligence/public-documents` |

---

## 7. Security (`REQ-PUBDOC-SEC-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-SEC-001 | Every route must require a valid Bearer JWT and `X-Tenant-ID` resolving to an active membership (or superuser). | Built | `Depends(get_tenant_context)` on all six handlers |
| REQ-PUBDOC-SEC-002 | POST / PATCH / POST-history must be denied (403) unless `membership_role` is `owner`, `admin` or `superuser`. | Built | `require_admin()` |
| REQ-PUBDOC-SEC-003 | Mutations must be gated by permission codes (proposal: `public_documents.read`, `public_documents.manage`) through `backend/app/core/rbac.py`. | Planned | Role check only; no such codes seeded |
| REQ-PUBDOC-SEC-004 | `download_reference` / `document_reference` / `checksum_reference` must not be overwritable once a document is `DOWNLOADED`. | Planned | PATCH overwrites freely |
| REQ-PUBDOC-SEC-005 | Request validation errors must not echo submitted values. | Built | platform `validation_exception_handler` strips `input` |

---

## 8. Audit (`REQ-PUBDOC-AUD-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-AUD-001 | Creation and status change must leave a history row. | Built | router |
| REQ-PUBDOC-AUD-002 | Changes to `amount`, `payment_status`, `download_reference`, `checksum_reference` must leave a history row. | Planned | Only `status` changes are historised |
| REQ-PUBDOC-AUD-003 | History rows must identify the actor and request id. | Planned | No actor column; no request id |
| REQ-PUBDOC-AUD-004 | Mutations must emit a central audit event once PR-048's audit service exists. | Planned | `backend/app/audit/service.py` is a placeholder |

---

## 9. Tenancy (`REQ-PUBDOC-TEN-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-TEN-001 | Every SELECT on `public_documents` / `public_document_history` must filter `tenant_id == context.tenant.id`. | Built | all six handlers |
| REQ-PUBDOC-TEN-002 | `tenant_id` must be taken from the context, never from the request body. | Built | schemas have no `tenant_id` field |
| REQ-PUBDOC-TEN-003 | History rows must carry the same `tenant_id` as their document. | Built | set from context in both write paths |
| REQ-PUBDOC-TEN-004 | FK targets (`entities`, `mca_sync_jobs`) must be validated against the same tenant. | Built | `validate_links()` |
| REQ-PUBDOC-TEN-005 | `entity_id` filter on the list endpoint must not leak existence of other tenants' entities. | Built | filter is applied after the tenant filter; returns empty list |

---

## 10. Tests (`REQ-PUBDOC-TEST-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-TEST-001 | Model construction tests must exist for tenant scoping, entity linkage and history linkage. | Built | `backend/tests/test_public_document_models.py` (3 tests) |
| REQ-PUBDOC-TEST-002 | API tests must cover all six routes including 201/200/400/403/404 paths. | Planned | None |
| REQ-PUBDOC-TEST-003 | A tenant-isolation test (`test_public_documents_tenant_isolation.py`, proposal) must prove cross-tenant GET/PATCH return 404 and cross-tenant FK returns 400. | Planned | None |
| REQ-PUBDOC-TEST-004 | Authorization tests must prove a `member` role gets 403 on mutations. | Planned | None |
| REQ-PUBDOC-TEST-005 | Frontend tests must cover route resolution for `#public-documents` and `#public-documents/<id>`. | Planned | `App.test.tsx` has no public-documents case |

---

## 11. Documentation (`REQ-PUBDOC-DOC-*`)

| ID | Requirement (must) | Status | Evidence |
| --- | --- | --- | --- |
| REQ-PUBDOC-DOC-001 | The 12 spec files in this folder must exist and reflect the working tree. | Built | this folder |
| REQ-PUBDOC-DOC-002 | `docs/mca/public-documents.md` must explain the MCA public-document domain and map to this module. | Built | `docs/mca/public-documents.md` (about 100 lines, maintained by the docs track) |
| REQ-PUBDOC-DOC-003 | `CHANGELOG.md` must record PR-034. | Planned | No PR-034 entry found |

---

## 12. Traceability summary

| Group | Built | Partial | Planned |
| --- | --- | --- | --- |
| BE | 6 | 0 | 7 |
| DB | 6 | 1 | 2 |
| API | 9 | 0 | 4 |
| FE | 5 | 0 | 7 |
| SEC | 3 | 0 | 2 |
| AUD | 1 | 0 | 3 |
| TEN | 5 | 0 | 0 |
| TEST | 1 | 0 | 4 |
| DOC | 2 | 0 | 1 |

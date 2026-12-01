# PR-034-public-documents — README.md

## Overview

PR-034 adds the **Public Documents** module: a tenant-scoped register of MCA public documents (incorporation
papers, annual and event filings, charge documents, master-data extracts and similar) that a firm discovers,
requests, pays for, receives and downloads from the MCA portal or a third-party provider. The batch stores the
classification of each document, its external / MCA / filing references, retrieval and payment metadata, the
lifecycle status with timestamps, error details and an append-only activity history. It exposes a CRUD-style
API under `/api/v1/public-documents` and two wired frontend screens (dashboard list and document details)
under the **MCA Intelligence** sidebar group.

The batch deliberately does **not** perform any live MCA purchase or download. All retrieval metadata is
recorded manually, by import, or by a future adapter; the integration hook
`backend/app/integrations/mca/public_documents.py` is still a two-line placeholder.

The master plan (`PracROC Project Structure and Implementation Batches.md`, section "PR-034 — Public
Documents") lists five deliverables: MCA public document records, classification, document retrieval
metadata, company intelligence, and a public filing report. The first three are built as data capture; the
last two are not built (see Known Gaps).

---

## Specification ID

| Field | Value |
| --- | --- |
| Specification ID | PR-034 |
| Name | Public Documents |
| Product | PracROC |
| Module code | `PUBDOC` (used in requirement IDs) |
| Type | Feature batch |
| Build-order position | After PR-033 (MCA Integration); before PR-035 (Regulatory Updates) |
| Review date | 2026-10-03 (static review of the working tree; nothing executed) |

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Data model (`public_documents`, `public_document_history`) | Built | `backend/app/models/public_document.py`, `backend/app/models/public_document_history.py` |
| Migration `0034_public_documents` | Built | `backend/migrations/versions/0034_public_documents.py` |
| Pydantic schemas | Built | `backend/app/schemas/public_documents.py` |
| REST API (6 routes) | Built | `backend/app/api/v1/public_documents.py`, registered in `backend/app/api/router.py` |
| Entity / MCA sync-job link validation | Built | `validate_links()` in the router |
| Status history on create and status change | Built | `PUBLIC_DOCUMENT_CREATED`, `STATUS_CHANGED` rows written by the router |
| Lifecycle / enum validation (status, source, payment status, category) | Planned | Router only upper-cases free text; no allowed-value check |
| Retrieval actions (request, purchase, download) and MCA adapter | Planned | `backend/app/integrations/mca/public_documents.py` is a placeholder |
| Link to stored files (`documents` table, object storage) | Planned | Only free-text `document_reference` / `download_reference` / `checksum_reference` |
| Company intelligence and public filing report | Planned | No code; mock `15.3 public-documents-report.png` only |
| Frontend dashboard `#public-documents` | Partial | `frontend/src/pages/public-documents/PublicDocumentsDashboardPage.tsx` (read-only, `Page` frame) |
| Frontend details `#public-documents/<id>` | Partial | `frontend/src/pages/public-documents/PublicDocumentDetailsPage.tsx` (read-only, `Page` frame) |
| Public Documents Report `#mca-intelligence/public-documents` | Built | `frontend/src/pages/mca-intelligence/PublicDocumentsReportPage.tsx` (per company, grouped by change type, CSV export) |
| Frontend create / update forms | Planned | No form; API client has no write functions |
| Permission-code authorization | Planned | Router uses local `require_admin()` role check |
| Tests | Partial | `backend/tests/test_public_document_models.py` (3 model-construction tests) |
| Acceptance sign-off | Not accepted | `ACCEPTANCE.md` |

---

## Scope

- Public document records linked to a tenant and optionally to an entity (`entities.id`) and to an MCA sync job
  (`mca_sync_jobs.id`, PR-033).
- Classification: `document_category`, `document_type`, `document_name`, `form_code`.
- Provenance: `source` (default `MANUAL`), `provider_name`, `external_reference`, `mca_reference`,
  `filing_reference`.
- Lifecycle: `status` (default `DISCOVERED`), `payment_status` (default `NOT_REQUIRED`), and the timestamps
  `requested_at`, `purchased_at`, `available_at`, `downloaded_at`, `expires_at`.
- Fee metadata: `amount` (Numeric 14,2), `currency` (default `INR`).
- Retrieval metadata: `document_reference`, `download_reference`, `checksum_reference`.
- Error tracking: `error_code`, `error_message`; free-text `notes`.
- Append-only activity history (`public_document_history`) written automatically on create and status change,
  and accepted manually through the API.
- Tenant-scoped list / create / read / patch / history endpoints.
- Public Documents dashboard and details screens.
- Alembic migration and model tests.

## Out of Scope

- Live MCA portal login, document search, payment, or download (PR-033 adapters; still placeholders).
- Storing the actual PDF / ZIP payload in object storage or the PR-013 `documents` table.
- Company intelligence summaries (director / capital / charge / registered-office / auditor change feeds) and the
  exportable Public Documents Report shown in mock 15.3.
- Reconciliation of public documents against the firm's own filing register (PR-021) or SRN records (PR-022).
- Fee rules or MCA fee tables (these belong in versioned compliance rules, PR-014).
- Permission-code based authorization (PR-047) and central audit logging (PR-048).

---

## Dependencies

**Upstream (this batch builds on):**

| PR | Why |
| --- | --- |
| PR-001-foundation | FastAPI app, `Base` / `TimestampMixin`, naming convention, error envelope |
| PR-002-authentication | Bearer JWT via `get_current_user` |
| PR-003-tenancy | `X-Tenant-ID` → `TenantContext`; `tenant_id` FK to `tenants` |
| PR-006-entity-master | `entities` table referenced by `entity_id` |
| PR-033-mca-integration | `mca_sync_jobs` table referenced by `mca_sync_job_id`; MCA Intelligence sidebar group |

**Downstream (rely on this batch):**

| PR | How |
| --- | --- |
| PR-035-regulatory-updates | Next revision in the migration chain (`0035_regulatory_updates` revises `0034_public_documents`) |
| PR-039-mis-reports | Target: public filing report / company intelligence reporting |
| PR-021-filing-register / PR-022-srn-challan-ack | Target: reconcile `filing_reference` / `mca_reference` with internal filings and SRNs |
| PR-013-documents | Target: downloaded files become immutable `documents` / `document_versions` rows |

---

## As-Built Implementation Map

| Layer | Path | Notes |
| --- | --- | --- |
| Model | `backend/app/models/public_document.py` | `PublicDocument`, table `public_documents` |
| Model | `backend/app/models/public_document_history.py` | `PublicDocumentHistory`, table `public_document_history` |
| Model registry | `backend/app/models/__init__.py` (lines 207–208) | Imports both models |
| Migration | `backend/migrations/versions/0034_public_documents.py` | revision `0034_public_documents`, revises `0033_mca_integration` |
| Schemas | `backend/app/schemas/public_documents.py` | `PublicDocumentCreate/Update/Read`, `PublicDocumentHistoryCreate/Read` |
| Router | `backend/app/api/v1/public_documents.py` | `APIRouter(tags=["public-documents"])`, 6 routes |
| Router registration | `backend/app/api/router.py` (lines 42, 124) | `include_router(public_documents_router, prefix=settings.api_prefix)` |
| Integration hook | `backend/app/integrations/mca/public_documents.py` | 2-line placeholder, no logic |
| Frontend API client | `frontend/src/api/publicDocuments.ts` | `listPublicDocuments`, `getPublicDocument`, `listPublicDocumentHistory` |
| Frontend page | `frontend/src/pages/public-documents/PublicDocumentsDashboardPage.tsx` | Wired to the API (not `PendingScreen`) |
| Frontend page | `frontend/src/pages/public-documents/PublicDocumentDetailsPage.tsx` | Wired to the API (not `PendingScreen`) |
| Hash routes | `frontend/src/App.tsx` (line 236 static, lines 398–401 pattern) | `#public-documents`, `#public-documents/<id>` |
| Sidebar | `frontend/src/app/navigation.ts` (line 228) | "Public Documents" under "MCA Intelligence" |
| Tests | `backend/tests/test_public_document_models.py` | 3 tests |
| Generator script | `scripts/P034.ps1` | Original batch output; working tree is authoritative |

---

## Known Gaps

1. **No lifecycle enforcement.** `status`, `payment_status`, `source`, `document_category` and `document_type`
   are stored as upper-cased free text. The documented values (`DISCOVERED … CANCELLED`, `MANUAL / IMPORT /
   MCA / PROVIDER`) are not validated, transitions are not checked, and timestamps such as `downloaded_at` are
   not required to be consistent with the status.
2. **No retrieval capability.** There is no request / purchase / download action and no MCA or provider
   adapter; `backend/app/integrations/mca/public_documents.py` has no code. Everything is manual data entry.
3. **Retrieved files are not stored.** `document_reference`, `download_reference` and `checksum_reference` are
   free text; nothing links to the PR-013 `documents` table or to MinIO, so evidence immutability cannot be
   enforced and a PATCH may overwrite those references.
4. **Company intelligence and public filing report are not built.** The master-plan items and mock
   `15.3 public-documents-report.png` (company summary, recent filings, director / capital / charge /
   registered-office / auditor changes, Export Report) have no backend or frontend code. The mock's statuses
   `Available / Retrieved / Not Retrieved` are not mapped to the stored status values.
5. **Frontend is read-only and off-pattern.** No create / edit forms; the API client lacks `POST` / `PATCH`
   functions; pages use `useState` + `useEffect` instead of `useTenantQuery`, do not use `Page`, `StatCard`,
   `QueryState` or `StatusTag` from `frontend/src/components/ui`, show `entity_id` as a raw UUID, and have no
   error or empty states (a 404 leaves the details page on "Loading public document...").
6. **Authorization and audit are minimal.** Mutations require `membership_role` in `{owner, admin, superuser}`
   via a local `require_admin()`; no permission codes (PR-047) and no central audit log (PR-048). History rows
   carry no actor, and any admin can POST arbitrary history rows.
7. **Tests cover model construction only.** No API, tenant-isolation, authorization, validation, frontend or
   end-to-end tests exist for this module.
8. **API ergonomics.** The list endpoint has no pagination or sorting parameters; `PublicDocumentRead` omits
   `created_at` / `updated_at`; search uses unanchored `ILIKE` over five columns with no supporting index.
9. **Schema drift.** The migration creates `ix_public_documents_status`, which the model does not declare, and
   names the history index `ix_public_document_history_document_id` while the model's `index=True` implies
   `ix_public_document_history_public_document_id`. An autogenerate diff would report both.

---

## Mock Screens

| Screen | Image | Prompt | Relationship to this batch |
| --- | --- | --- | --- |
| Public Documents Report | `specs/mockscreens/15-mca-intelligence/15.3 public-documents-report.png` | `specs/mockscreens/prompts/15-mca-intelligence/public-documents-report.md` | Target screen for this module; not implemented (dashboard is a flat list) |
| MCA Intelligence Dashboard | `specs/mockscreens/15-mca-intelligence/15.2 mca-intelligence-dashboard.png` | `specs/mockscreens/prompts/15-mca-intelligence/mca-intelligence-dashboard.md` | Built (PR-033); shows sync and filings rather than a public-documents activity feed |
| Company Master Lookup | `specs/mockscreens/15-mca-intelligence/15.1 company-master-lookup.png` | `specs/mockscreens/prompts/15-mca-intelligence/company-master-lookup.md` | Built (PR-033); "Public Documents" opens the report for the company |

---

## Document Index

| File | Content |
| --- | --- |
| `README.md` | This overview, status, implementation map and known gaps |
| `SPEC.md` | Functional specification: domain model, lifecycle, architecture, platform-rule compliance |
| `REQUIREMENTS.md` | Testable `REQ-PUBDOC-*` requirements with Built / Partial / Planned status |
| `ACCEPTANCE.md` | Acceptance criteria, verification commands, sign-off table (not accepted) |
| `API.md` | The six routes, parameters, schemas, status codes, error envelope, examples |
| `DATABASE.md` | Column-level definition of both tables, keys, indexes, integrity gaps |
| `FRONTEND.md` | Routes, sidebar, both screens, API client, state, mock mapping, gaps |
| `BACKEND.md` | Module layout, every handler and helper, rules enforced, planned service layer |
| `SECURITY.md` | Authentication, tenant isolation, authorization matrix, audit, threats |
| `TESTING.md` | Test inventory, coverage gaps, required tests, commands, smoke script |
| `MIGRATION.md` | Revision chain, tables / indexes created, downgrade, rollback notes |
| `CHECKLIST.md` | Implementation checklist with statically verified items ticked |

---

## Related Documentation

- `../PR-033-mca-integration/README.md` — MCA connections, sync jobs and snapshots this module links to.
- `../PR-013-documents/README.md` — target home for downloaded public-document files.
- `../PR-021-filing-register/README.md`, `../PR-022-srn-challan-ack/README.md` — internal filing and SRN
  records that `filing_reference` / `mca_reference` should eventually reconcile with.
- `../PR-047-enterprise-rbac/README.md`, `../PR-048-audit-security/README.md` — target authorization and audit.
- `../../docs/mca/public-documents.md`, `../../docs/mca/integration-boundaries.md`,
  `../../docs/mca/mca-overview.md` — domain documentation.
- `../../docs/architecture/integration-layer.md`, `../../docs/architecture/multi-tenancy.md`.
- `../../DESIGN.md` — design system for the frontend screens; `../../SECURITY.md` — platform security posture.

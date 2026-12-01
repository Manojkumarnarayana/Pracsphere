# PR-013-documents — README.md

## Overview

**PR-013 — Document Management** is the document layer of PracROC: the register of every file a practice holds
for a client or a legal entity (board resolutions, signed financial statements, form attachments, challans,
certificates), the history of each file's versions, and the requests a practice sends to a client asking for a
document it still needs.

Documents sit in the middle of the core platform flow — Checklist → **Document collection** → Form preparation →
Validation → Filing → SRN / challan / acknowledgement — so the same record must be reusable by filings, meetings,
financial statements, directors, shareholders, auditors and statutory registers.

The batch as generated delivered a **metadata register**: three tables, nine JSON endpoints and three wired,
read-only screens. Since then the working tree has added a multipart upload route, a
new-version upload route and a download route backed by an S3-compatible storage service
(`backend/app/services/documents/storage.py`), plus a separate document-template router and tables. The screens
still cannot upload, download or edit anything: `frontend/src/api/documents.ts` has the client functions, but no
page calls them. Folders, an approval workflow, evidence locking and audit history are not built, so the "never
overwrite filing evidence" platform rule is only partly enforced by this module.

---

## Specification ID

```text
PR-013
```

Requirement code used in this folder: `DOC` (for example `REQ-DOC-API-004`).

---

## Status

| Area | Status | Evidence path |
|---|---|---|
| Document metadata register (list, create, read, update) | Built | `backend/app/api/v1/documents.py`, `backend/app/models/document.py` |
| Client / entity / financial-year linkage with tenant check | Built | `validate_links` in `backend/app/api/v1/documents.py` |
| Generic link to a filing, meeting or other record | Partial | free-text `related_reference_type` / `related_reference_id`; returned by `DocumentRead`; not a foreign key |
| File upload (new document and new version) | Partial | `upload_document`, `upload_document_version`; 25 MB limit, server SHA-256; no MIME allow-list or malware hook. Upload dialog takes several files, one request each, with retry (PR-066 item 7). The incorporation document import (PR-066 item 6) opens it with category INCORPORATION, then tags each file from its text (document type, related form INC-32 / INC-33 / INC-34, linked to the company and its recorded filing) and archives an exact copy (same SHA-256) of a document the company already has |
| Object storage (MinIO / S3) | Partial | `backend/app/services/documents/storage.py` (`boto3`); no object lock, versioning or encryption setting |
| Download | Partial | `download_document` streams through the API with a tenant key-prefix check; no signed URL, no access log; no UI |
| Version history (list, append) | Partial | `backend/app/models/document_version.py`; upload path assigns numbers, JSON path accepts any number; no unique constraint |
| Signed / approval / document status | Partial | free-text columns with defaults `UNSIGNED` / `DRAFT` / `ACTIVE`; no transition rules, no approver, no maker-checker |
| Document requests (list, create, update) | Partial | `backend/app/models/document_request.py`; no notification, no portal fulfilment, `fulfilled_document_id` not tenant-checked |
| Folders | Planned | no table, column or endpoint |
| Evidence immutability | Partial | fresh object key per upload; no lock, no checksum verification, status fields freely editable, JSON re-pointing |
| Document templates (backend) | Built (later slice) | `backend/app/api/v1/document_templates.py`, migration `0052_documents_slice` |
| Template screens, merge into documents, PDF generation | Partial | Template library and editor built over `documentTemplates.ts`; server-side merge produces a plain-text document; no PDF (`backend/app/documents/pdf.py` placeholder) |
| Database schema and migration | Built | `backend/migrations/versions/0013_documents.py` |
| Tenant isolation on queries | Built | every statement in `documents.py` filters on `tenant_id` |
| Authorization | Partial | local `require_admin` (owner / admin / superuser) on writes; no permission codes |
| Audit trail of document changes | Planned | no history table for metadata or status changes, no audit-log write, no download log |
| All Documents, Document Details, Document Requests screens | Built | upload, new version, download, mark signed, approval and archive actions; request create and status changes |
| Documents Dashboard, Template Library, Template Editor screens | Built | `DocumentsDashboardPage.tsx`, `TemplateLibraryPage.tsx`, `TemplateEditorPage.tsx` (plain-text editor, test merge, publish, versions, generate document) |
| Backend tests | Partial | `test_document_models.py` (3), `test_documents_slice_uploads.py` (10), `test_documents_slice_templates.py` (16); none at HTTP level |
| Frontend tests | Partial | route and sidebar resolution (`routes.test.tsx`, `navigation.test.ts`); upload dialog component test (`UploadDocumentModal.test.tsx`, PR-066 item 7) |

---

## Scope

- Document master: name, category, document type, owning module, free-text related reference.
- Optional linkage to a client, an entity and an entity financial year, each validated against the active tenant.
- Filing / meeting / financial / company / director / shareholder / generated document categories (free text, upper-cased).
- Document versions: version number, storage reference, MIME type, size, checksum, change notes, creator.
- Signed, approval and document status fields.
- File upload, object storage and download.
- Document requests: what is needed, from whom, by when, priority, status and the document that fulfilled it.
- Tenant-scoped REST API for the above.
- Documents UI: dashboard, all documents, document details with version history, document requests.
- Alembic migration `0013_documents`.
- Tests.
- Target scope from the master plan that remains open: folders, approval workflow, secure (signed, logged) downloads, UI for upload and download.

---

## Out of Scope

- MCA public documents downloaded for an entity — [PR-034-public-documents](../PR-034-public-documents/README.md).
- Digital signature certificates and the act of signing — [PR-023-dsc](../PR-023-dsc/README.md). This batch stores only a `signed_status` label.
- Generic maker-checker workflow and approval tasks — [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md).
- SRN, challan and acknowledgement records as filing evidence — [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md).
- Minutes and resolution drafting — [PR-025-resolutions-minutes](../PR-025-resolutions-minutes/README.md).
- AI extraction from uploaded documents and AI drafting — [PR-041-ai-extraction](../PR-041-ai-extraction/README.md), [PR-043-ai-drafting](../PR-043-ai-drafting/README.md).
- Client-facing upload and document sharing — [PR-040-client-portal](../PR-040-client-portal/README.md).
- Email delivery of document requests — [PR-037-communications](../PR-037-communications/README.md).
- Fine-grained permission codes — [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md).

---

## Dependencies

Upstream (this batch builds on):

| Spec | What is used |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | App skeleton, error body, request ID, storage settings |
| [PR-002-authentication](../PR-002-authentication/README.md) | Bearer JWT, `get_current_user` |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `X-Tenant-ID`, `get_tenant_context`, `tenants.id` foreign key |
| [PR-005-client-management](../PR-005-client-management/README.md) | `clients.id` foreign key |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities.id` foreign key |
| [PR-012-financial-year](../PR-012-financial-year/README.md) | `entity_financial_years.id` foreign key |

Downstream (expected to rely on this batch):

| Spec | Intended use | As built |
|---|---|---|
| [PR-014-compliance-engine](../PR-014-compliance-engine/README.md) | Checklist items satisfied by documents | Migration `0014_compliance_engine` revises `0013_documents`; no foreign key to `documents` |
| [PR-019-annual-filing](../PR-019-annual-filing/README.md), [PR-020-event-filing](../PR-020-event-filing/README.md) | Form attachments | No foreign key to `documents`; `FormPreparationPage.tsx` lists an entity's documents through `listDocuments` |
| [PR-024-meetings](../PR-024-meetings/README.md), [PR-025-resolutions-minutes](../PR-025-resolutions-minutes/README.md) | Notices, minutes, signed resolutions | No foreign key to `documents` |
| [PR-037-communications](../PR-037-communications/README.md) | Message attachments | free-text `communication_messages.document_reference` |
| [PR-040-client-portal](../PR-040-client-portal/README.md) | Sharing documents with clients, fulfilling requests | free-text `client_portal_document_shares.document_reference` |
| [PR-041-ai-extraction](../PR-041-ai-extraction/README.md) | Source document of an extraction job | free-text `ai_extraction_jobs.source_document_reference` |

On 2026-10-03 the only foreign keys that reference `documents.id` are `document_versions.document_id` and
`document_requests.fulfilled_document_id`. Other modules carry their own text references; the global search
(`backend/app/api/v1/search.py`) and several detail pages (`ClientDetailsPage.tsx`, `EntityDetailsPage.tsx`,
`SrnDetailsPage.tsx`, `FormPreparationPage.tsx`, `AppointmentWorkflowPage.tsx`) read the register.

---

## As-Built Implementation Map

| Layer | Path | Notes |
|---|---|---|
| Model | `backend/app/models/document.py` | `Document` → `documents` |
| Model | `backend/app/models/document_version.py` | `DocumentVersion` → `document_versions` |
| Model | `backend/app/models/document_request.py` | `DocumentRequest` → `document_requests` |
| Model registry | `backend/app/models/__init__.py` | imports the three models (and the two template models) |
| Migration | `backend/migrations/versions/0013_documents.py` | revision `0013_documents`, revises `0012_financial_year` |
| Schemas | `backend/app/schemas/documents.py` | eight Pydantic models |
| Router | `backend/app/api/v1/documents.py` | twelve routes, eight helpers |
| Router registration | `backend/app/api/router.py` | `documents_router` under `settings.api_prefix` |
| Storage service | `backend/app/services/documents/storage.py` | `boto3` S3 client, key builder, 25 MB limit |
| Template router (later slice) | `backend/app/api/v1/document_templates.py` | twelve routes; `document_templates_router` |
| Template models (later slice) | `backend/app/models/document_template.py`, `backend/app/models/document_template_version.py` | |
| Template schemas and merge (later slice) | `backend/app/schemas/document_templates.py`, `backend/app/services/documents/merge_fields.py` | |
| Template migration (later slice) | `backend/migrations/versions/0052_documents_slice.py` | revises `0051_release_acceptance`; merged by `0053_mockscreen_merge` |
| Placeholders | `backend/app/documents/{storage,versions,pdf,security,merge,templates}.py` | one comment line each |
| Placeholders | `backend/app/services/documents/__init__.py`, `backend/app/repositories/documents.py` | empty / one comment line |
| Frontend API client | `frontend/src/api/documents.ts` | list, get, upload, upload version, update, download, list versions, list / create / update requests |
| Frontend pages | `frontend/src/pages/documents/DocumentsPage.tsx` | built |
| | `frontend/src/pages/documents/DocumentDetailsPage.tsx` | built |
| | `frontend/src/pages/documents/DocumentRequestsPage.tsx` | built |
| | `frontend/src/pages/documents/DocumentsDashboardPage.tsx` | built |
| | `frontend/src/pages/templates/TemplateLibraryPage.tsx` | built |
| | `frontend/src/pages/templates/TemplateEditorPage.tsx` | built (`#templates/<id>`) |
| Routes | `frontend/src/App.tsx` | `#documents`, `#documents/dashboard`, `#documents/<id>`, `#document-requests`, `#templates`, `#templates/editor` |
| Sidebar | `frontend/src/app/navigation.ts` | group `documents` with four children |
| Tests | `backend/tests/test_document_models.py` | three model tests |
| | `backend/tests/test_documents_slice_uploads.py` | ten upload / download / list handler tests |
| | `backend/tests/test_documents_slice_templates.py` | sixteen template handler tests |
| Generator script | `scripts/P013.ps1` | original batch output; the working tree has since diverged (see below) |

Differences between `scripts/P013.ps1` and the working tree: the generated router took `uploaded_by_id` and
`created_by_id` from the request body, while the working tree sets both from `context.user.id`; the upload,
version-upload and download routes, the display fields (`financial_year_label`, `uploaded_by_name`,
`created_by_name`) and the `client_id` / `document_status` list filters were added later; the generator patched an
`if (hash === '#documents')` chain into `App.tsx`, which has since been replaced by the `staticRoutes` /
`patternRoutes` tables; `DocumentsDashboardPage.tsx` and the two template pages were added after the batch.

---

## Known Gaps

1. **Upload and download have no UI.** The client functions `uploadDocument`, `uploadDocumentVersion` and
   `downloadDocumentFile` exist in `frontend/src/api/documents.ts`, but no page calls them.
2. **Upload controls are partial.** 25 MB limit and server checksum only; no MIME allow-list, content sniffing or
   malware hook; the client-declared content type is stored; the whole file is buffered in memory; an object
   written before a failed database commit is not removed.
3. **No secure download.** Files are proxied through the API to any tenant member; no signed URL, no access log.
   The raw `storage_key` is returned to every member and displayed on the details screen.
4. **Evidence is not immutable.** Upload paths use a fresh key per version, but the JSON paths can register any
   `storage_key` and re-point a document; no checksum is verified on read; the bucket has no object lock; and
   `signed_status` / `approval_status` / `document_status` can be changed freely in either direction by `PATCH`.
5. **No approval workflow.** `approval_status` is a label. There is no submit / approve / reject action, no approver
   or approval timestamp column and no maker-checker separation.
6. **No folders.** The master plan lists folders; no structure exists beyond `category` and `module` text columns.
7. **No audit trail.** Metadata and status changes are overwritten in place. There is no `*_history` table for
   documents or requests and no central audit-log service.
8. **Cross-tenant reference.** `fulfilled_document_id` on a document request is written without checking that the
   document belongs to the active tenant.
9. **Free-text statuses.** No value set is enforced for category, signed, approval, document, request status or
   priority. The UI compares against `SIGNED`, `PENDING`, `APPROVED`, `COMPLETED`; the backend only defines the defaults.
10. **Nullable-update defect.** `PATCH` accepts explicit `null` for `name`, `category`, the status fields and the
    request `title`, `status` and `priority`; these columns are `NOT NULL`, so the write is not rejected by validation.
11. **Unbounded lists.** The three list endpoints have no pagination or limit (also reported by the PR-057 audit).
12. **No e-signature or PDF.** "Mark as signed" records that a signed copy exists; it applies no signature. Generated
    documents are plain-text files; there is no PDF rendering.
13. **No document activity trail.** Only versions and template versions are kept; approval, signed and archive
    changes made through `PATCH` leave no history row.
14. **Linkage consistency.** `validate_links` does not check that the financial year belongs to the given entity
    or that the entity belongs to the given client.
15. **Thin tests.** Handler tests use fake sessions; there is no HTTP-level, database-backed or frontend test, and
    the JSON and request routes have no test at all.
16. **`file_size_bytes` is a string column** (`String(40)`), so sizes cannot be summed or range-checked in SQL.

---

## Mock Screens

| Screen | Image | Prompt | Implemented by |
|---|---|---|---|
| All Documents | `specs/mockscreens/14-documents/14.1 all-documents.png` | `specs/mockscreens/prompts/14-documents/all-documents.md` | `DocumentsPage.tsx` (built; Request Signature omitted) |
| Documents Dashboard | `specs/mockscreens/14-documents/14.2 documents-dashboard.png` | `specs/mockscreens/prompts/14-documents/documents-dashboard.md` | `DocumentsDashboardPage.tsx` (placeholder) |
| Template Editor | `specs/mockscreens/14-documents/14.3 template-editor.png` | `specs/mockscreens/prompts/14-documents/template-editor.md` | `TemplateEditorPage.tsx` (placeholder) |
| Template Library | `specs/mockscreens/14-documents/14.4 template-library.png` | `specs/mockscreens/prompts/14-documents/template-library.md` | `TemplateLibraryPage.tsx` (placeholder) |

Document Details and Document Requests are routed and wired but have no mock screen or prompt in `specs/mockscreens/`.

---

## Document Index

| File | Contents |
|---|---|
| [README.md](README.md) | This overview, status, implementation map and known gaps |
| [SPEC.md](SPEC.md) | Domain model, business rules, architecture and definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-DOC-*` requirements with Built / Partial / Planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands and sign-off table |
| [API.md](API.md) | The twelve document endpoints as built, the template router, payloads, status codes and planned endpoints |
| [DATABASE.md](DATABASE.md) | The three tables, the later template tables, keys, indexes and integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, screens, wiring state and mock-screen mapping |
| [BACKEND.md](BACKEND.md) | Models, schemas, router handlers, storage service, placeholders and enforced rules |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, file-security and evidence rules |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps and required tests |
| [MIGRATION.md](MIGRATION.md) | Revision `0013_documents`, objects created and downgrade |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |
| [BATCH_STATUS.md](BATCH_STATUS.md) | Original validation steps written by `scripts/P013.ps1` |

---

## Related Documentation

- [docs/architecture/document-engine.md](../../docs/architecture/document-engine.md) — document engine design
- [docs/security/file-security.md](../../docs/security/file-security.md) — file handling and download rules
- [docs/mca/attachments.md](../../docs/mca/attachments.md) — attachments required by MCA forms
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md) and [docs/database/tenancy.md](../../docs/database/tenancy.md) — tenant context and `tenant_id` conventions
- [docs/security/audit-logging.md](../../docs/security/audit-logging.md) — audit requirements for sensitive changes
- [docs/api/errors.md](../../docs/api/errors.md) and [docs/api/pagination.md](../../docs/api/pagination.md) — API conventions
- [docs/audits/pr055-database-integrity.md](../../docs/audits/pr055-database-integrity.md), [docs/audits/pr057-performance-query-hardening.md](../../docs/audits/pr057-performance-query-hardening.md) and
  [docs/audits/pr058-frontend-ux-accessibility.md](../../docs/audits/pr058-frontend-ux-accessibility.md) — audit findings that name this module
- [DESIGN.md](../../DESIGN.md) — visual language and shared UI primitives
- [SECURITY.md](../../SECURITY.md) — platform security behaviour and known gaps

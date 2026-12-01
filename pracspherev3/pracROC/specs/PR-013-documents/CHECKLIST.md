# PR-013-documents — CHECKLIST.md

## 1. Purpose

This is the implementation checklist for PR-013 Document Management. A box is ticked only where the source file
was opened during the static review and the item was seen to exist. A tick means "present in source", not
"works": every runtime item is left open. Requirement IDs refer to [REQUIREMENTS.md](REQUIREMENTS.md).

---

## 2. Models and schemas

- [x] `Document` model, table `documents` — `backend/app/models/document.py`
- [x] `DocumentVersion` model, table `document_versions` — `backend/app/models/document_version.py`
- [x] `DocumentRequest` model, table `document_requests` — `backend/app/models/document_request.py`
- [x] The three models are imported in `backend/app/models/__init__.py`
- [x] Non-null, indexed `tenant_id` on all three models
- [x] Eight Pydantic schemas in `backend/app/schemas/documents.py`
- [ ] Status, category and priority restricted to defined values (REQ-DOC-BE-009)
- [ ] Update schemas reject `null` for required fields (REQ-DOC-API-008)
- [x] `DocumentRead` returns `related_reference_type`, `related_reference_id`, `created_at` and display fields `financial_year_label`, `uploaded_by_name`
- [ ] `DocumentRead` returns `updated_at` (REQ-DOC-API-007)
- [ ] Unused `uploaded_by_id` / `created_by_id` removed from the request schemas
- [ ] Numeric `file_size_bytes` (REQ-DOC-DB-006)

---

## 3. Migration

- [x] `backend/migrations/versions/0013_documents.py` exists with `revision = "0013_documents"` and `down_revision = "0012_financial_year"`
- [x] `upgrade()` creates the three tables and nine `ix_*` indexes
- [x] `downgrade()` drops the three tables in dependency order
- [x] Migration columns match the models
- [ ] `alembic upgrade head` run and recorded
- [ ] `alembic downgrade` run and recorded
- [ ] Follow-up migration: unique `(document_id, version_number)` (REQ-DOC-DB-004)
- [ ] Follow-up migration: indexes on `uploaded_by_id`, `created_by_id`, `fulfilled_document_id` (REQ-DOC-DB-007)
- [ ] Follow-up migration: approval, lock, folder and history structures

---

## 4. APIs

- [x] Router `backend/app/api/v1/documents.py` registered in `backend/app/api/router.py` under `/api/v1`
- [x] `GET /api/v1/documents` with search and filters (including `client_id`, `document_status`)
- [x] `POST /api/v1/documents/upload` (multipart) storing the file and creating version `1`
- [x] `POST /api/v1/documents` creating the document and its initial version
- [x] `GET /api/v1/documents/{document_id}`
- [x] `PATCH /api/v1/documents/{document_id}`
- [x] `GET /api/v1/documents/{document_id}/versions`
- [x] `POST /api/v1/documents/{document_id}/versions/upload` (multipart) with server-assigned version number
- [x] `GET /api/v1/documents/{document_id}/download` with optional `version_id`
- [x] `POST /api/v1/documents/{document_id}/versions`
- [x] `GET /api/v1/document-requests`
- [x] `POST /api/v1/document-requests`
- [x] `PATCH /api/v1/document-requests/{request_id}`
- [x] Every handler depends on `get_tenant_context` and filters on `tenant_id`
- [x] `validate_links` checks client, entity and financial year against the tenant
- [x] Write handlers call `require_admin`
- [x] Actor ids set from `context.user.id`
- [ ] Pagination on the three list routes (REQ-DOC-API-006)
- [ ] `fulfilled_document_id` validated against the tenant (REQ-DOC-TEN-003)
- [ ] Client / entity / financial-year consistency check
- [ ] Server-assigned unique version numbers on every path, with a constraint (REQ-DOC-BE-005)
- [ ] Approval endpoints with approver and maker-checker (REQ-DOC-BE-010)
- [ ] Archive instead of delete; evidence lock (REQ-DOC-SEC-005)
- [ ] Folder endpoints (REQ-DOC-BE-011)
- [ ] Permission codes in place of the role set (REQ-DOC-SEC-002)

---

## 5. Files and storage

- [x] Placeholder files confirmed as comment-only: `backend/app/documents/{storage,versions,pdf,security,merge,templates}.py`
- [x] Placeholder confirmed: `backend/app/repositories/documents.py`, `backend/app/services/documents/__init__.py`
- [x] S3-compatible storage service `backend/app/services/documents/storage.py` (`put_object`, `get_object`, `build_storage_key`)
- [x] Upload computes size and SHA-256 on the server (`upload_document`, `upload_document_version`)
- [x] Upload size limit `MAX_UPLOAD_BYTES` (25 MB) and empty-file check in `read_upload`
- [x] Fresh object key per upload under `tenants/<tenant id>/documents/<document id>/`
- [x] Download refuses keys outside the active tenant's prefix
- [ ] Server-detected MIME type, MIME allow-list, malware-scan hook (REQ-DOC-SEC-004)
- [ ] Time-limited signed download URL (REQ-DOC-BE-008)
- [ ] Bucket object lock / versioning and checksum verification on read (REQ-DOC-SEC-005)
- [ ] Cleanup of objects written before a failed database commit
- [ ] Storage key removed from API responses and UI (REQ-DOC-SEC-003)
- [ ] Download access log (REQ-DOC-AUD-002)

---

## 6. Audit

- [ ] History of metadata and status changes (REQ-DOC-AUD-001)
- [ ] History of request status changes (REQ-DOC-AUD-003)
- [ ] Audit events through a platform audit service

---

## 7. Frontend

- [x] API client `frontend/src/api/documents.ts` with `listDocuments`, `getDocument`, `listDocumentVersions`, `listDocumentRequests`, `uploadDocument`, `uploadDocumentVersion`, `updateDocument`, `downloadDocumentFile`, `createDocumentRequest`, `updateDocumentRequest`
- [x] All documents — `DocumentsPage.tsx` with filters, row actions and upload, route `#documents`
- [x] Document details — `DocumentDetailsPage.tsx` with download and new versions, route `#documents/<id>`
- [x] Requests — `DocumentRequestsPage.tsx` with create and status changes, route `#document-requests`
- [x] Sidebar group `documents` with four children in `frontend/src/app/navigation.ts`
- [x] Documents dashboard — `DocumentsDashboardPage.tsx`, route `#documents/dashboard` (REQ-DOC-FE-004)
- [x] Template Library and Template Editor — `#templates`, `#templates/<id>`, client `frontend/src/api/documentTemplates.ts` (REQ-DOC-FE-007)
- [ ] Upload, new version, preview and download actions on the screens (REQ-DOC-FE-005)
- [ ] Create and update document request (REQ-DOC-FE-006)
- [ ] Entity, client, FY, signed and approval filters; category filter reloads the list (REQ-DOC-FE-001)
- [ ] Entity and FY shown by name (REQ-DOC-FE-002)
- [x] Loading, empty and error states on all document and template pages (REQ-DOC-FE-003)
- [x] Shared `ui` primitives and `DESIGN.md` tokens on all document and template pages (REQ-DOC-FE-008)
- [ ] Permission-aware write actions (REQ-DOC-FE-009)
- [ ] "Upload Document" quick action in the command palette leads to a working upload

---

## 8. Tests

- [x] `backend/tests/test_document_models.py` exists with three model tests
- [x] `backend/tests/test_documents_slice_uploads.py` exists with ten handler tests (upload, version upload, download, list)
- [x] `backend/tests/test_documents_slice_templates.py` exists with sixteen template handler tests
- [ ] `python -m pytest tests/test_document_models.py tests/test_documents_slice_uploads.py -q` run and recorded
- [ ] HTTP-level API tests for all twelve routes (REQ-DOC-TEST-002)
- [ ] Tenant-isolation tests (REQ-DOC-TEST-003)
- [ ] Authorization tests (REQ-DOC-TEST-004)
- [ ] Entity / FY linkage test named in the original brief
- [ ] Frontend tests (REQ-DOC-TEST-005)
- [ ] `npx tsc --noEmit` run and recorded
- [ ] `npm run build` run and recorded
- [ ] `npm run test` run and recorded

---

## 9. Audit findings to close

From the committed reports in `docs/audits/` that name this module:

- [ ] PR-055 `INDEX_COVERAGE` (low) ×3 — unindexed foreign keys in `0013_documents.py`
- [ ] PR-057 `UNBOUNDED_QUERY` (medium) and `PAGINATION` (medium) — `documents.py`
- [ ] PR-057 `QUERY_EXECUTION` (low) — review of repeated `db.execute` calls in `documents.py`
- [x] PR-058 findings on the document pages cleared (no high, medium or low finding reported for `pages/documents`, `pages/templates` on 2026-10-03)
- [ ] PR-056 `AUTHORIZATION` (info) — confirm or replace the role guard in `documents.py`

---

## 10. Documentation and sign-off

- [x] Twelve standard documents present in `specs/PR-013-documents/` (plus `BATCH_STATUS.md`)
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed and recorded
- [ ] Acceptance criteria in [ACCEPTANCE.md](ACCEPTANCE.md) verified
- [ ] Acceptance sign-off

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.

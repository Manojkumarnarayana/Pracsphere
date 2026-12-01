# PR-013-documents — ACCEPTANCE.md

## 1. Purpose

This document defines the conditions under which PR-013 Document Management is accepted. Acceptance is a human
sign-off made after the criteria below have been verified on a running system. This review was static
(2026-10-03, working tree only), so every criterion is left unchecked, including those whose source is present.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Reasons known from the static review:

- The master plan lists uploads, object storage, secure downloads, folders and approval under PR-013. Upload,
  object storage and a proxied download exist on the backend only (no UI, no signed URLs, no access log); folders
  and approval are not built.
- Evidence immutability is not enforced.
- No runtime verification (migration, tests, build, smoke) has been recorded for this batch.

---

## 3. Dependencies

Acceptance of this batch presupposes that these are in place and working:

| Dependency | Needed for |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | Application, error body, request ID, storage settings |
| [PR-002-authentication](../PR-002-authentication/README.md) | Bearer token and current user |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `X-Tenant-ID` resolution and membership roles |
| [PR-005-client-management](../PR-005-client-management/README.md) | Client link |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | Entity link |
| [PR-012-financial-year](../PR-012-financial-year/README.md) | Financial-year link |
| MinIO or S3-compatible storage reachable from the backend | Upload and download criteria (group D) |

---

## 4. Acceptance criteria

### A. Metadata register (original batch scope)

- [ ] Document metadata can be stored: `POST /api/v1/documents` with name and category returns `201` and the row is returned by `GET /api/v1/documents`.
- [ ] A document can link to an entity, a client and a financial year of the active tenant, and the links are returned on read.
- [ ] A link to a client, entity or financial year that does not exist in the tenant is refused with `400`.
- [ ] Creating a document creates its initial version row.
- [ ] Version history can be stored: `POST /api/v1/documents/{document_id}/versions` adds a row, earlier rows remain, and the document shows the new current version.
- [ ] Signed and approved states can be stored and read back.
- [ ] Storage provider and key can be stored on the document and on each version.
- [ ] Document requests can be created, listed by status and updated.
- [ ] `uploaded_by_id` and `created_by_id` equal the authenticated user whatever the request body contains.

### B. Tenancy and authorization

- [ ] Every route refuses a request without a valid Bearer token (`401`) and without `X-Tenant-ID` (`400`).
- [ ] A user who is not a member of the tenant receives `403`.
- [ ] A document, version list or request of another tenant returns `404`.
- [ ] A plain member can read but receives `403` on every create and update route.
- [ ] `fulfilled_document_id` pointing at a document of another tenant is refused.

### C. Data integrity

- [ ] Version numbers are assigned by the server and are unique per document.
- [ ] Signed, approval, document and request statuses accept only the defined values and transitions.
- [ ] An update with `null` for a required field is refused with `422`.
- [ ] `file_size_bytes` is numeric and reflects the stored object.
- [ ] The three list routes are paginated with a bounded page size.

### D. Files, storage and download (master-plan scope)

- [ ] A file can be uploaded; the server records its size, MIME type and SHA-256 checksum.
- [ ] The file is written to object storage under a server-generated key; no file content is stored in PostgreSQL.
- [ ] Each version has its own object; uploading a new version never replaces an existing object.
- [ ] Oversized files and disallowed types are refused.
- [ ] A file can be downloaded only by an authorised member of the owning tenant, through a time-limited link.
- [ ] The storage key is not exposed in API responses or in the UI.
- [ ] Documents can be organised in folders.

### E. Approval and evidence

- [ ] Approval is an explicit action that records approver and time.
- [ ] Where maker-checker applies, the uploader cannot approve their own document.
- [ ] A signed document, or one attached to a submitted filing, cannot be re-pointed, overwritten or moved back to an earlier status; a correction is a new version.
- [ ] Documents are archived, not deleted.
- [ ] A document produced by AI extraction or drafting stays unapproved until a human reviews it.

### F. Audit

- [ ] Each create, update, new version, approval and request change writes an audit record with actor, time and before / after values.
- [ ] Each download writes an access record.

### G. User interface

- [ ] Documents UI exists: Documents Dashboard, All Documents, Document Details and Document Requests are reachable from the sidebar and from each other.
- [ ] All Documents shows document name, entity, client, category, type, FY, version, signed status, approval status, uploader and upload date, with the filters of mock screen 14.1.
- [ ] Document Details shows metadata with entity and FY names and the version history, and offers download and new version.
- [ ] Document Requests can be created and updated from the UI.
- [ ] Documents Dashboard shows the cards and chart of mock screen 14.2 from live data.
- [ ] Every wired screen has loading, empty and error states and follows root `DESIGN.md`.
- [ ] Write actions are hidden or disabled for users who may not perform them.
- [ ] Template Library and Template Editor are either delivered or formally moved to another batch.

### H. Migration and tests

- [ ] Migration applies cleanly: `alembic upgrade head` creates `documents`, `document_versions`, `document_requests`; `alembic downgrade` removes them.
- [ ] Tests run: the module tests and the required API, tenant-isolation and authorization tests in [TESTING.md](TESTING.md) exist and pass.
- [ ] `npx tsc --noEmit`, `npm run build` and `npm run test` complete without error.

---

## 5. Required verification commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m pytest tests/test_document_models.py tests/test_documents_slice_uploads.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

Then the manual smoke script in [TESTING.md](TESTING.md) section 6. None of these commands was run in this review.

---

## 6. Evidence to capture

- Output of each command above, with date and commit hash.
- `alembic current` before and after the upgrade.
- HTTP transcripts (request and response, with `X-Request-ID`) for criteria in groups A to F, including the `403` and `404` cases with two tenants.
- For group D: the object listing of the test bucket before and after a second version is uploaded, and the stored checksum compared with a locally computed one.
- Screenshots of each screen in group G beside the mock screens in `specs/mockscreens/14-documents/`.
- The list of open items from [CHECKLIST.md](CHECKLIST.md) at the time of sign-off.

---

## 7. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Compliance / company secretary reviewer | | | |
| Backend lead | | | |
| Frontend lead | | | |
| Security reviewer | | | |
| QA | | | |

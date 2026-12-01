# PR-013-documents — SECURITY.md

## 1. Purpose

This document states the security requirements of PR-013 Document Management, records which of them the working
tree met on 2026-10-03, and lists the gaps. Documents are the platform's filing and compliance evidence, so this
module carries the "never overwrite filing evidence" rule as well as the general tenancy and audit rules.
Platform-level behaviour is described in root [SECURITY.md](../../SECURITY.md); this file must stay consistent with it.

The review was static. No request was sent and no security test was run.

---

## 2. Authentication

- Authentication is required. Every route depends on `get_tenant_context`, which depends on `get_current_user`
  (`backend/app/api/deps.py`): a Bearer JWT is required, the token is decoded and the user must exist and be active.
- Failures return `401` with `Authentication required`, `Invalid access token` or `Invalid user`.
- The module has no unauthenticated route, no API-key route and no public link; the download route requires the
  same Bearer token and tenant header as every other route. Status: `Built`.

---

## 3. Tenant isolation

Tenant context is required: `X-Tenant-ID` is resolved by `backend/app/core/tenancy.py:get_tenant_context`
(missing or malformed header `400`, unknown or inactive tenant `404`, non-member `403`; a superuser bypasses
membership).

How each query is scoped:

| Statement | Scope |
|---|---|
| `list_documents` | `Document.tenant_id == context.tenant.id` |
| `get_document_or_404` (used by read, update, list versions, both version paths, download) | `Document.id` and `Document.tenant_id` |
| `list_document_versions` | `DocumentVersion.tenant_id` and `document_id`, after the parent check |
| `download_document` version lookup | `DocumentVersion.id`, `document_id` and `tenant_id` |
| `download_document` object key | must start with `tenants/<active tenant id>/`, else `404` |
| `attach_display_fields` financial-year labels | `EntityFinancialYear.tenant_id` and the row ids |
| `list_document_requests` | `DocumentRequest.tenant_id` |
| `update_document_request` | `DocumentRequest.id` and `tenant_id` |
| `validate_links` | `Client`, `Entity`, `EntityFinancialYear` each by `id` and `tenant_id` |

Inserted rows take `tenant_id` from the context; no request schema or form has a `tenant_id` field. Object keys
written by the upload paths are built on the server under `tenants/<tenant id>/documents/<document id>/`. A record
of another tenant is reported as `404`, not `403`, so its existence is not disclosed.

Cross-tenant reference validation:

| Reference | Validated against the tenant | Status |
|---|---|---|
| `documents.client_id`, `entity_id`, `financial_year_id` (JSON create and upload) | Yes — linked client / entity / FY must belong to the active tenant | Built |
| `document_requests.client_id`, `entity_id` | Yes | Built |
| `document_requests.fulfilled_document_id` (create and update) | **No** | Gap |
| `documents.related_reference_id` | Not applicable — free text, not resolved | Gap (no integrity) |
| `storage_key` supplied on the JSON paths | Not validated on write; the download route refuses keys outside the tenant prefix | Partial |

The `fulfilled_document_id` gap lets an admin of tenant A store the id of a document of tenant B on a request.
The response then returns that id, and the foreign key's existence check confirms whether the id is a real
document. No content of tenant B is returned by this module, but the reference must be rejected.

`backend/tests/test_audit_rules.py` asserts at source level that `documents.py` has no tenant-context exemption.
`backend/tests/test_documents_slice_uploads.py` checks, with a fake session, that the document list query and the
financial-year label query carry the caller's tenant, that a key outside the tenant prefix is not served and that
an entity outside the tenant is refused on upload. There is no end-to-end tenant-isolation test against a database.

---

## 4. Authorization matrix

Create, upload and update require the tenant owner or admin role in this batch.

| Action | Required as built | Target |
|---|---|---|
| List / read documents | Tenant member | Permission to view documents, optionally restricted by client or entity assignment |
| List versions | Tenant member | Same as read |
| Upload a document (`POST /documents/upload`) | `owner`, `admin`, `superuser` (`require_admin`) | Upload permission, available to preparers |
| Register a document by reference (`POST /documents`) | `owner`, `admin`, `superuser` | Restricted or retired once all files go through upload |
| Update document metadata | `owner`, `admin`, `superuser` | Edit permission; blocked when the document is locked |
| Change `signed_status` | `owner`, `admin`, `superuser` via `PATCH` | Set only by the signing flow (PR-023), not by free edit |
| Change `approval_status` | `owner`, `admin`, `superuser` via `PATCH` | Approve permission; approver differs from uploader for evidence documents |
| Add version (upload or JSON) | `owner`, `admin`, `superuser` | Upload permission; blocked when locked |
| Download file | Tenant member | Download permission, time-limited URL, logged |
| Delete / archive | Not available | Archive permission; no hard delete while retention applies |
| List document requests | Tenant member | Permission to view requests |
| Create / update request | `owner`, `admin`, `superuser` | Request permission |
| Fulfil a request from the client portal | Not available | Portal user, limited to its own client (PR-040) |

The router does not use the PR-004 `require_permission` or the PR-047 `require_permission_code` helpers. Target
permission codes are not named here because none is defined for documents in the code; they must be added to the
permission catalogue when the authorization model is implemented. Status: `Partial`.

---

## 5. Sensitive data and PII

| Data | Where | Sensitivity | Handling as built |
|---|---|---|---|
| Requested-from name and e-mail | `document_requests.requested_from_name`, `requested_from_email` | Personal data | Stored in clear text; returned to every tenant member |
| Document names and notes | `documents.name`, `notes` | May reveal confidential corporate actions | Returned to every tenant member |
| File content (identity proofs, signed statements, board papers) | Object storage bucket `settings.storage_bucket`, uploaded through the API | High | Stored as received; no encryption setting applied by the code; downloadable by every tenant member |
| Storage location | `storage_provider`, `storage_key` on documents and versions | Internal infrastructure detail | Returned in `DocumentRead` / `DocumentVersionRead` and shown on the details screen |
| Checksum | `document_versions.checksum` | Integrity value | SHA-256 computed by the server on upload; caller-supplied on the JSON path; never verified on download |

Storage credentials (`storage_access_key`, `storage_secret_key`) live in settings and are read by
`backend/app/services/documents/storage.py`. `backend/app/core/config.py` refuses to start outside local
environments when `STORAGE_SECRET_KEY` is the development default.

---

## 6. Audit requirements

Required: every create, upload, update, version, approval, download and request change records actor, time and the
before / after values, and the record cannot be altered by the actor.

As built: `uploaded_by_id` and `created_by_id` are taken from the authenticated session (the payload values are
ignored, as root `SECURITY.md` requires). Nothing else is recorded. A `PATCH` that turns `approval_status` from
`DRAFT` to `APPROVED`, or `signed_status` to `SIGNED`, leaves no trace of who did it or what the value was
before. Downloads leave no record. Requests have no creator column. There is no audit-log service on the platform
yet (`backend/app/audit/*` is a placeholder). Status: `Planned`.

---

## 7. Input validation

- Path and query identifiers are typed `UUID`; malformed values are rejected with `422`.
- String lengths are bounded by the schemas and form parameters and match the column lengths.
- Uploads: empty files are refused (`400`), files over 25 MB are refused (`413`); the stored filename is reduced to
  `A-Za-z0-9._-` by `safe_filename`, so path segments in the client filename cannot alter the key.
- Search input `q` is bound as a parameter of an `ILIKE` expression, not concatenated into SQL. The characters
  `%` and `_` in `q` are not escaped, so they act as wildcards.
- Not validated: status, category and priority values; e-mail format; numeric `file_size_bytes` on the JSON paths;
  the uploaded content type (taken from the client) against an allow-list or the file's actual content;
  `storage_key` format on the JSON paths; explicit `null` on required fields in `PATCH`.

---

## 8. File security and evidence rules

### 8.1 Uploads — Partial

`POST /documents/upload` and `POST /documents/{document_id}/versions/upload` accept a file, require the admin role,
enforce a 25 MB limit, compute SHA-256 and size on the server and write the object under a server-generated key.
Not built: MIME allow-list, content sniffing, malware-scan hook, streaming (the whole file is held in memory), and
removal of the object when the database commit after the write fails.

### 8.2 Object storage — Partial

`backend/app/services/documents/storage.py` writes to an S3-compatible endpoint with `boto3`. Built: keys generated
by the server and namespaced by tenant; one object per version with a random key segment, so an upload never
replaces an existing object; credentials from settings. Not built: private-bucket policy, server-side encryption,
bucket versioning or object lock for evidence (the code creates the bucket on demand with no such settings).

### 8.3 Download — Partial

`GET /documents/{document_id}/download` checks tenant membership, the document's tenant and the key prefix, and
returns the bytes with `Content-Disposition: attachment`. Not built: a download permission narrower than tenant
membership, short-lived signed URLs, an access log entry per download, checksum verification on read, and hiding
the storage key from the browser (it is still returned and displayed).

### 8.4 Evidence immutability — Planned

Platform rule: never overwrite filing evidence; evidence documents are immutable and versioned.

What holds today: the API has no handler that edits or deletes a `document_versions` row; adding a version does not
change earlier rows; uploaded objects get fresh keys and are never written twice by this code.

What does not hold: the JSON version path can re-point a document at any key and any `version_number`; nothing
outside this code is prevented from replacing an object (no object lock); the stored checksum is never compared
with the object; `signed_status`, `approval_status` and `document_status` can be moved in any direction by an
admin, including from `APPROVED` back to `DRAFT`; there is no lock when a document is attached to a submitted
filing; deleting a document row in the database cascades to its versions.

### 8.5 AI-derived documents

No field marks a document as AI-generated or AI-extracted. When PR-041 / PR-043 attach output here, such a
document must remain unapproved until a human reviews it. Status: `Planned`.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual gap |
|---|---|---|
| Cross-tenant read of documents or files | `tenant_id` filter on every query; `404` for foreign ids; tenant key prefix on download | No database-backed isolation test |
| Cross-tenant link on create | `validate_links` | `fulfilled_document_id` unchecked |
| Member without authority alters records | `require_admin` on all writes | Coarse role set; no preparer / approver split |
| Actor spoofing through the payload | Actor ids taken from the session | Unused actor fields remain in the JSON schemas |
| Forged evidence metadata (claiming a signed, approved file) | Upload path records server size and checksum | JSON paths still create rows with any pointer and status |
| Silent replacement of an evidence file | Fresh key per upload | No object lock; no checksum verification; JSON re-pointing |
| Self-approval | None | No approver field or maker-checker rule |
| Storage-path disclosure | Keys contain only ids and a sanitised filename | `storage_key` returned and displayed |
| Bulk extraction by a member | None | Unbounded lists, any member can download, no download log, no rate limit on reads |
| Malicious upload | 25 MB limit; filename sanitised; served as attachment | No MIME allow-list, sniffing or malware scan |
| Memory exhaustion through uploads | 25 MB cap per request | Whole file buffered in memory; no concurrency limit |
| SQL injection through search | Parameter binding by SQLAlchemy | Wildcards not escaped |

---

## 10. Security gaps

1. Evidence immutability is not enforced (REQ-DOC-SEC-005).
2. Upload controls are partial: no MIME allow-list, sniffing or malware hook (REQ-DOC-SEC-004).
3. Downloads are proxied without signed URLs or access log; storage keys exposed (REQ-DOC-SEC-003, REQ-DOC-AUD-002).
4. `fulfilled_document_id` not tenant-validated (REQ-DOC-TEN-003).
5. No audit trail for metadata, status or request changes (REQ-DOC-AUD-001, REQ-DOC-AUD-003).
6. Authorization is a fixed role set; no permission codes, no maker-checker (REQ-DOC-SEC-002, REQ-DOC-BE-010).
7. Status fields are free text and freely reversible (REQ-DOC-BE-009).
8. Personal data on requests and every file are visible to every tenant member; no client- or entity-level restriction.
9. Tenant-isolation and authorization tests exist only as fake-session unit tests for the upload and download
   handlers; none covers the JSON and request routes (REQ-DOC-TEST-003, REQ-DOC-TEST-004).

Related: [docs/security/file-security.md](../../docs/security/file-security.md),
[docs/security/authorization.md](../../docs/security/authorization.md),
[docs/security/audit-logging.md](../../docs/security/audit-logging.md).

# MCA public documents

This document explains which company and LLP documents the MCA makes available for public inspection, how they are grouped, what they are used for in due diligence and secretarial work, and how PracROC's PR-034 public-document records model them as built. It is for engineers working on public-document tracking, company intelligence or due-diligence reporting.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. Public inspection in law

Documents filed with the Registrar of Companies are, with limited exceptions, open to inspection by any person on payment of the prescribed fee. For companies this flows from section 399 of the Companies Act 2013 (inspection, production and evidence of documents kept by the Registrar); for LLPs from section 36 of the LLP Act 2008. Inspection is offered electronically through the MCA portal's public-document service and physically at ROC offices. Certified copies can also be requested.

Some information is free (for example the master data of a company or LLP, the index of charges and the list of signatories shown on the portal); viewing the filed documents themselves is a paid service charged per company or LLP for a session, under a fee schedule set by rules. Treat any fee figure as configuration, never as a constant.

## 2. What is available

The portal has historically grouped a company's public documents into categories similar to these (names and grouping vary between portal generations):

| Category | Typical content | Useful for |
|---|---|---|
| Certificates | Certificate of incorporation, fresh certificate on name or status change, charge registration certificates | Confirming identity, name history, conversions |
| Incorporation documents | Incorporation form, memorandum and articles of association | Objects, authorised capital at incorporation, original subscribers |
| Change in directors | DIR-12 filings with attachments | Board history, appointment and cessation dates |
| Charge documents | CHG-1, CHG-4 and related instruments | Secured borrowings, lenders, satisfaction status |
| Annual returns and balance sheet forms | AOC-4 / AOC-4 XBRL, MGT-7 / MGT-7A with financial statements | Financial position, shareholding pattern, filing regularity |
| Other e-form documents | MGT-14, PAS-3, SH-7, INC-22, ADT-1, DPT-3 and others | Capital changes, resolutions, registered-office moves, auditor history |
| LLP forms | LLP Form 3, 4, 8, 11 | Partners, contribution, solvency statements, annual returns |
| Other attachments | Optional or supporting attachments not tied to a category above | Context and explanations |

Because filed attachments become public, what the firm attaches to its own filings is also what third parties will later inspect (see [attachments.md](attachments.md)).

## 3. Uses in practice

- **Due diligence** before an investment, loan, acquisition or vendor onboarding: confirm directors, charges, capital history and whether annual filings are current.
- **Onboarding a new client** to a CA / CS practice: reconstruct the filing history and spot defaults before taking on the engagement.
- **Reconciling the firm's own records**: check that forms the firm believes were filed and approved appear in the public record.
- **Company intelligence**: a periodic view of director, capital, charge, registered-office and auditor changes for a portfolio of entities.

## 4. How PracROC models this

### Data model (PR-034)

Migration `backend/migrations/versions/0034_public_documents.py` creates two tenant-scoped tables.

`public_documents` (model `backend/app/models/public_document.py`):

| Group | Columns | Defaults / notes |
|---|---|---|
| Links | `tenant_id` (FK `tenants.id`, `CASCADE`), `entity_id` (FK `entities.id`, `SET NULL`), `mca_sync_job_id` (FK `mca_sync_jobs.id`, `SET NULL`) | a document can exist without an entity, e.g. for a target company in due diligence |
| Classification | `document_category`, `document_type`, `document_name`, `form_code` | category, type and form code are upper-cased by the router |
| Provenance | `source`, `provider_name`, `external_reference`, `mca_reference`, `filing_reference` | `source` default `MANUAL` |
| Lifecycle | `status`, `payment_status`, `requested_at`, `purchased_at`, `available_at`, `downloaded_at`, `expires_at` | `status` default `DISCOVERED`; `payment_status` default `NOT_REQUIRED` |
| Fees | `amount` Numeric(14,2), `currency` | `currency` default `INR` |
| Retrieval | `document_reference`, `download_reference`, `checksum_reference` | free-text references; no file is stored |
| Errors | `error_code`, `error_message`, `notes` | |

`public_document_history` (model `backend/app/models/public_document_history.py`): `public_document_id`, `event_type`, `from_status`, `to_status`, `event_at`, `external_reference`, `document_reference`, `notes`.

### API

Router `backend/app/api/v1/public_documents.py`, prefix `/api/v1`. Reads need tenant membership; writes need membership role `owner`, `admin` or `superuser` (local `require_admin`).

```text
GET   /public-documents                          list_public_documents (q, entity_id, document_category, document_type, status)
POST  /public-documents                          create_public_document  -> history PUBLIC_DOCUMENT_CREATED
GET   /public-documents/{document_id}            get_public_document
PATCH /public-documents/{document_id}            update_public_document  -> history STATUS_CHANGED on status change
GET   /public-documents/{document_id}/history    list_public_document_history
POST  /public-documents/{document_id}/history    create_public_document_history
```

`validate_links()` returns `400 Invalid entity` or `400 Invalid MCA sync job` for an entity or sync job of another tenant, and `400 MCA sync job belongs to a different entity` when both are given and disagree. This ties a document captured during a sync to the PR-033 job that produced it (see [integration-boundaries.md](integration-boundaries.md)).

### Frontend

- `#public-documents` → `PublicDocumentsDashboardPage` (wired; `listPublicDocuments`): summary counts for status `AVAILABLE`, `DOWNLOADED` and `FAILED`, and a table with category, source and payment status. Read-only; no create action.
- `#public-documents/<uuid>` → `PublicDocumentDetailsPage` (wired; `getPublicDocument`, `listPublicDocumentHistory`): classification, provenance, lifecycle, payment and the history table.
- Sidebar: "Public Documents" (`frontend/src/app/navigation.ts`).
- `#mca-intelligence` and `#mca-intelligence/company-lookup` are `PendingScreen` placeholders.
- Mock screen `specs/mockscreens/15-mca-intelligence/15.3 public-documents-report.png` (prompt `specs/mockscreens/prompts/15-mca-intelligence/public-documents-report.md`) shows a company summary, recent filings, director / capital / charge / registered-office / auditor changes, statuses *Available, Retrieved, Not Retrieved*, and actions *Open Filing, Retrieve Document, Export Report*. None of this report exists.

Tests (not executed in this review): `backend/tests/test_public_document_models.py` (`test_public_document_is_tenant_scoped`, `test_public_document_links_entity`, `test_public_document_history_links_document`).

## 5. Gaps

1. Records are entered by hand; there is no retrieval. `backend/app/integrations/mca/public_documents.py` is a placeholder and no adapter implements `get_public_documents()`.
2. Status, source, payment status and category are free text; the dashboard counts `AVAILABLE`, `DOWNLOADED`, `FAILED`, which the backend never assigns.
3. The downloaded file is not stored: there is no link from `public_documents` to PR-013 `documents` / `document_versions`, and `checksum_reference` is a free-text field, not a computed hash.
4. No category vocabulary or mapping to form codes; classification relies on what the user types.
5. No company-intelligence views (change feeds) and no exportable public-documents report.
6. No reconciliation between public documents and the firm's own `filing_register` / `filing_references`.
7. The UI cannot create or edit public-document records; only the API can.

## Related

- [mca-overview.md](mca-overview.md), [company-master.md](company-master.md), [director-master.md](director-master.md), [attachments.md](attachments.md), [srn.md](srn.md), [integration-boundaries.md](integration-boundaries.md)
- Specs: [PR-034-public-documents](../../specs/PR-034-public-documents/README.md), [PR-033-mca-integration](../../specs/PR-033-mca-integration/README.md), [PR-013-documents](../../specs/PR-013-documents/README.md), [PR-021-filing-register](../../specs/PR-021-filing-register/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

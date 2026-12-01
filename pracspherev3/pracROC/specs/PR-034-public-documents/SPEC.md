# PR-034-public-documents — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-034 |
| Name | Public Documents |
| Product | PracROC |
| Status | Partial — data capture, API, read-only screens and the per-company report built; lifecycle enforcement and retrieval planned |
| Priority | Medium (MCA Intelligence track) |
| Type | Feature batch (model + migration + API + frontend + tests) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-033 upstream; PR-035 follows in the migration chain |

---

## 2. Purpose

Indian companies and LLPs file documents with the Registrar of Companies through the MCA portal; most of those
filings become **public documents** that any user can inspect or purchase from the MCA "View Public Documents"
service (incorporation documents, annual returns, financial statements, charge forms, change-of-director forms
and so on). CA / CS practices routinely retrieve such documents for due diligence, onboarding a new client,
reconstructing a compliance history, or verifying what the Registrar actually holds.

PR-034 gives PracROC a tenant-scoped register of those documents: what was discovered, which entity it belongs
to, which MCA / SRN / filing reference identifies it, whether it was requested, paid for, made available and
downloaded, what it cost, where the downloaded copy is referenced, and what went wrong if retrieval failed.
Each record carries an append-only history so the retrieval trail is preserved.

---

## 3. Objectives

1. Record MCA public documents per tenant with optional entity and MCA sync-job linkage. — **Built**
2. Classify each document by category, type, name and MCA form code. — **Built (free text, upper-cased)**
3. Store provenance (`source`, `provider_name`, external / MCA / filing references). — **Built**
4. Track a request → payment → availability → download lifecycle with timestamps and fee metadata. — **Built as
   data fields; transitions not enforced**
5. Keep an append-only activity history for every record. — **Built**
6. Expose tenant-scoped APIs and two screens under MCA Intelligence. — **Built (read-only UI)**
7. Provide company intelligence and a public filing report per entity. — **Planned**
8. Retrieve documents through an MCA / provider adapter and store them immutably. — **Planned**

---

## 4. Scope

### In scope (this batch)

- Tables `public_documents` and `public_document_history`, migration `0034_public_documents`.
- Routes `GET/POST /api/v1/public-documents`, `GET/PATCH /api/v1/public-documents/{document_id}`,
  `GET/POST /api/v1/public-documents/{document_id}/history`.
- Cross-tenant reference validation for `entity_id` and `mca_sync_job_id`.
- Automatic history rows `PUBLIC_DOCUMENT_CREATED` and `STATUS_CHANGED`.
- `PublicDocumentsDashboardPage` (`#public-documents`) and `PublicDocumentDetailsPage` (`#public-documents/<id>`).
- Model-level tests.

### Out of scope

- Live MCA interaction, payment, download, OCR or parsing of retrieved documents.
- Object storage, file versioning, checksum verification (PR-013 target).
- Company intelligence feeds and the exportable report (mock 15.3).
- Fee tables and statutory rules; permission codes; central audit log; background workers.

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | Representation | Notes |
| --- | --- | --- |
| Public document | `PublicDocument` row | One MCA document instance a tenant tracks |
| Classification | `document_category`, `document_type`, `document_name`, `form_code` | All strings; category/type/form_code upper-cased on write |
| Provenance | `source`, `provider_name`, `external_reference`, `mca_reference`, `filing_reference`, `mca_sync_job_id` | `mca_sync_job_id` links to a PR-033 sync job |
| Lifecycle | `status`, `payment_status`, five timestamps | Free text, upper-cased |
| Fee | `amount`, `currency` | Numeric(14,2), default `INR` |
| Retrieval metadata | `document_reference`, `download_reference`, `checksum_reference` | Free text; no file storage |
| Failure | `error_code`, `error_message` | Free text |
| Activity history | `PublicDocumentHistory` row | `event_type`, `from_status`, `to_status`, `event_at`, references, notes |

### 5.2 Status values

The code sets defaults only (`status="DISCOVERED"`, `payment_status="NOT_REQUIRED"`, `source="MANUAL"`,
`currency="INR"`) and upper-cases whatever the client sends. The following vocabularies are the **target**
(carried over from the original batch note) and must be enforced by a validator or a lookup table — **Planned**:

```text
status          : DISCOVERED | REQUESTED | PAYMENT_PENDING | PURCHASED | AVAILABLE | DOWNLOADED | EXPIRED | FAILED | CANCELLED
source          : MANUAL | IMPORT | MCA | PROVIDER
payment_status  : NOT_REQUIRED (default, in code) — further values such as PENDING | PAID | FAILED are a proposal, not in code
document_category (proposal, free text today):
                  INCORPORATION | ANNUAL_FILING | EVENT_FILING | CHARGE | DIRECTOR_SIGNATORY |
                  FINANCIAL_STATEMENTS | LLP | MASTER_DATA | OTHER
history.event_type (written by code): PUBLIC_DOCUMENT_CREATED | STATUS_CHANGED
                   (client-supplied values accepted on POST /history, upper-cased)
```

Values seen in the test file: `document_category` `ANNUAL_FILING`, `MASTER_DATA`; `document_type` `AOC4`,
`COMPANY_MASTER`.

### 5.3 Target lifecycle (not enforced in code)

```text
DISCOVERED ──► REQUESTED ──► PAYMENT_PENDING ──► PURCHASED ──► AVAILABLE ──► DOWNLOADED
    │              │               │                 │             │
    │              │               └──► FAILED       │             └──► EXPIRED
    │              └──► CANCELLED                    └──► FAILED
    └──► CANCELLED
Any state ──► FAILED (with error_code / error_message)
```

Target rules (all **Planned**): `requested_at` set when entering `REQUESTED`; `purchased_at` when entering
`PURCHASED` (and `payment_status` moves off `NOT_REQUIRED`); `available_at` when entering `AVAILABLE`;
`downloaded_at` and a non-null `download_reference` when entering `DOWNLOADED`; `expires_at` must be after
`available_at`; `FAILED` requires `error_code`; terminal states `DOWNLOADED`, `EXPIRED`, `CANCELLED` may not be
patched back except by an explicit re-request that creates a new history row.

### 5.4 Rules actually enforced (as built)

- `document_category`, `document_type`, `document_name` require 2–N characters (Pydantic `min_length=2`).
- `entity_id`, when given, must be an entity of the caller's tenant (400 `Invalid entity`).
- `mca_sync_job_id`, when given, must be a sync job of the caller's tenant (400 `Invalid MCA sync job`) and, if
  both are given and the job has an `entity_id`, it must match (400 `MCA sync job belongs to a different entity`).
- On create, a `PUBLIC_DOCUMENT_CREATED` history row is written with `to_status` = the stored status.
- On patch, if `status` changed, a `STATUS_CHANGED` history row is written with `from_status` / `to_status`.
- All reads and writes filter by `tenant_id == context.tenant.id`.
- Mutations require `membership_role` in `{owner, admin, superuser}`.

---

## 6. Architecture and flow

```text
Browser (#public-documents, #public-documents/<id>)
   │  frontend/src/api/publicDocuments.ts  (axios apiClient: Authorization + X-Tenant-ID)
   ▼
FastAPI  backend/app/api/router.py  →  /api/v1  →  public_documents.router
   │  Depends(get_db), Depends(get_tenant_context)
   │  require_admin() for POST / PATCH
   │  validate_links()  → entities, mca_sync_jobs (same tenant)
   ▼
SQLAlchemy models  PublicDocument ── 1:N ── PublicDocumentHistory
   ▼
PostgreSQL  public_documents, public_document_history  (migration 0034)

Not built:  MCA / provider adapter (integrations/mca/public_documents.py placeholder)
            object storage for downloaded files, workers, audit service, report builder
```

Request flow as built: the dashboard calls `listPublicDocuments({q})`; a row click sets
`window.location.hash` to `#public-documents/<id>`; the details page calls `getPublicDocument(id)` and
`listPublicDocumentHistory(id)`. Creating or updating a record is only possible through the API (no UI).

---

## 7. Data model summary

| Table | Purpose | Key columns |
| --- | --- | --- |
| `public_documents` | One row per tracked MCA document | `id`, `tenant_id` (FK tenants, CASCADE), `entity_id` (FK entities, SET NULL), `mca_sync_job_id` (FK mca_sync_jobs, SET NULL), classification, provenance, status, timestamps, fee, references, errors, notes, `created_at`, `updated_at` |
| `public_document_history` | Append-only events per document | `id`, `tenant_id`, `public_document_id` (FK public_documents, CASCADE), `event_type`, `from_status`, `to_status`, `event_at`, `external_reference`, `document_reference`, `notes`, `created_at`, `updated_at` |

Full column tables, keys and indexes are in `DATABASE.md`.

---

## 8. API summary

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| GET | `/api/v1/public-documents` | List / search tenant documents | Tenant member |
| POST | `/api/v1/public-documents` | Create document (+ history row) | owner / admin / superuser |
| GET | `/api/v1/public-documents/{document_id}` | Read one | Tenant member |
| PATCH | `/api/v1/public-documents/{document_id}` | Update lifecycle / fee / references (+ history row on status change) | owner / admin / superuser |
| GET | `/api/v1/public-documents/{document_id}/history` | List history, newest first | Tenant member |
| POST | `/api/v1/public-documents/{document_id}/history` | Append a manual history event | owner / admin / superuser |

Details in `API.md`.

---

## 9. Frontend summary

| Hash | Component | State |
| --- | --- | --- |
| `#public-documents` | `PublicDocumentsDashboardPage` | Wired: 4 stat cards, search, antd table (page size 12) |
| `#public-documents/<id>` | `PublicDocumentDetailsPage` | Wired: Descriptions (18 fields), Activity History table (page size 8) |

Sidebar: "MCA Intelligence" → "Public Documents" (`frontend/src/app/navigation.ts`). Neither page uses the
shared `ui` primitives or `useTenantQuery`; there are no forms. Details in `FRONTEND.md`.

---

## 10. Platform-rule compliance

| Rule | How PR-034 meets it | Where it does not yet |
| --- | --- | --- |
| 1 No hard-coded MCA form logic in UI | UI shows `form_code` as data; no form rendering | — |
| 2 Configurable compliance rules | Not applicable; no due dates in this module | Fee amounts are free data, not rule-driven (acceptable) |
| 3 Tenant isolation | Every query filters `tenant_id`; FK links validated against the same tenant | Frontend caches are not tenant-keyed (`useState`) |
| 4 Audit sensitive changes | Status changes and creation write `public_document_history` | No actor on history rows; no central audit log; non-status PATCH fields (references, amounts) are not historised |
| 5 Human review of AI-derived data | Not applicable; no AI in this batch | — |
| 6 Never overwrite filing evidence | — | `document_reference`, `download_reference`, `checksum_reference` can be overwritten by PATCH; no immutable file store |
| 7 Database migrations | `0034_public_documents` creates both tables | Model/migration index drift (see DATABASE.md) |
| 8 Integration adapters | Only `mca_sync_job_id` linkage; no portal coupling | Adapter is a placeholder, so no retrieval at all |
| 9 Preserve history / provenance | `source`, `provider_name`, references, history rows | No link to a snapshot or source timestamp |
| 10 Maker-checker | — | Not implemented; a single admin can set any status |
| 11 Acceptance checklist | `ACCEPTANCE.md` present | Not signed off |

---

## 11. Non-functional requirements

| Area | Requirement | As built |
| --- | --- | --- |
| Performance | List must stay responsive at 10k+ rows per tenant | No pagination; `ILIKE '%q%'` on five columns; indexes on `tenant_id`, `entity_id`, `mca_sync_job_id`, `status` only |
| Consistency | Create + history row in one transaction | Yes: single `db.commit()` after both `add()` calls |
| Idempotency | Repeated POST should not duplicate the same MCA document | No uniqueness on (`tenant_id`, `mca_reference`) or similar — Planned |
| Observability | Requests carry `X-Request-ID`; errors use the standard envelope | Provided by platform middleware |
| Data retention | History is append-only and survives document deletion | History rows cascade-delete with the document; no soft delete |
| Accessibility | Keyboard-reachable row navigation | Row link is a `<button>`; no `aria-label`; table pagination from antd |

---

## 12. Risks and open questions

1. Free-text status and category values will fragment reporting (`AOC4` vs `AOC-4`) until a vocabulary is enforced.
2. Without a unique key, re-imports from PR-033 sync jobs will create duplicates.
3. `download_reference` is a 300-character string with no semantics (URL? object key? path?). Decide before
   building storage.
4. The mock (15.3) is a per-company **report**, not a list; the current dashboard does not match the approved
   design and will need a redesign rather than an increment.
5. Should history rows record `changed_by` (user id) now, before PR-048 lands? Recommended: yes (additive column).
6. MCA fee amounts for public-document inspection / certified copies change by notification; keep them out of
   code and never present a stored `amount` as current pricing.

---

## 13. Definition of done

- [x] Tables, migration, schemas and router exist and are registered (statically verified).
- [x] Tenant filter on every query; cross-tenant FK validation on create.
- [x] History rows on create and on status change.
- [x] Dashboard and details screens wired to the API.
- [ ] Status / source / payment-status / category vocabularies enforced server-side.
- [ ] Transition and timestamp consistency rules enforced.
- [ ] Uniqueness guard against duplicate MCA documents per tenant.
- [ ] Create / edit UI, `useTenantQuery`, `QueryState`, design-system primitives.
- [ ] API, tenant-isolation and authorization tests; frontend tests.
- [ ] Retrieval adapter contract (`get_public_documents()` in PR-033 interfaces) and immutable file storage.
- [ ] Company intelligence + Public Documents Report (mock 15.3).
- [ ] Acceptance checklist signed (`ACCEPTANCE.md`).

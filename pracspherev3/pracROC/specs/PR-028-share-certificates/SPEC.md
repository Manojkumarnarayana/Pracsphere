# PR-028-share-certificates — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-028 |
| Name | Share Certificates |
| Product | PracROC |
| Status | Partial — data foundation, list screen with record / mark-issued / cancel actions and read-only details screen built; generation, numbering, lifecycle actions, printing and register are planned |
| Priority | High (company-secretarial core; evidence of title for members) |
| Type | Feature batch (backend + database + frontend) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-027 (hard); PR-010, PR-013, PR-026 (logical, no foreign key) |
| Migration | `0028_share_certificates` (revises `0027_share_capital`) |
| Requirement code | `SCT` (see [REQUIREMENTS.md](REQUIREMENTS.md)) |

---

## 2. Purpose

PracROC must track share-certificate records for every company it manages: which certificate number was
issued to which holder, for how many shares of which class, covering which distinctive numbers, when, from
which capital transaction, and what has happened to the certificate since (cancelled, surrendered, lost,
replaced by a duplicate or renewed certificate).

The original specification text, preserved: PracROC must track physical / dematerialised share-certificate
records, covering certificate number, holder, folio / reference, share class, number of shares, distinctive
number from / to, issue date, status, the duplicate / reissue / cancellation lifecycle, source transaction,
transfer / transmission / allotment references, document reference and history. Demat / depository
integrations can be expanded later.

---

## 3. Objectives

1. Hold one tenant-scoped record per share certificate, linked to the entity, its capital profile and share class.
2. Allocate certificate numbers from a controlled series per entity so numbers are unique and sequential.
3. Record and validate distinctive-number ranges so no share is covered by two live certificates.
4. Support the lifecycle: issue, cancel on transfer / surrender, split, consolidate, renew, issue duplicate.
5. Generate the certificate document from a versioned template and make it printable.
6. Produce the certificate register and the register of renewed and duplicate certificates.
7. Keep a permanent, attributable history of every certificate.

Objectives 1 and 7 are partly met by the code. Objectives 2 to 6 are not implemented.

---

## 4. Scope

### In scope

- `share_certificates` and `share_certificate_history` tables with tenant isolation.
- REST API under `/api/v1/share-certificates`: list, create, read, update, history list, history create.
- Share Certificates dashboard and Share Certificate details screens.
- Target: numbering series, distinctive-number validation, lifecycle actions, document generation,
  printing, certificate register, maker-checker approval, audit with actor.

### Out of scope

- Depository / demat integration and ISIN handling.
- Shareholder master and holdings (PR-010); capital structure and transactions (PR-027);
  Register of Members and other statutory registers (PR-026); MCA e-forms (PR-017, PR-020).
- DSC signing of certificates (PR-023) and stamp-duty computation.

---

## 5. Domain model and business rules

### 5.1 Statutory background

Stated for orientation only. Sections, rules, form numbers and time limits change; the authoritative values
must be held in versioned compliance rules and form definitions and verified against current MCA
notifications before use. No statutory value is encoded in the PR-028 code.

- Companies Act, 2013, section 45: every share in a company having a share capital is distinguished by its
  distinctive number, except shares held in a depository.
- Section 46: a certificate specifying the shares held by a person is prima facie evidence of title; a
  duplicate may be issued where the original is proved lost or destroyed, or is defaced, mutilated or torn
  and surrendered.
- Companies (Share Capital and Debentures) Rules, 2014: rule 5 (certificate of shares, Form SH-1, issued
  under a board resolution and signed as the rule prescribes), rule 6 (renewed and duplicate certificates;
  the wording to be marked on them; entry in the register of renewed and duplicate share certificates,
  Form SH-2), rule 7 (custody of blank certificate forms and related records).
- Section 56(4): time limits for delivering certificates after incorporation, allotment, transfer or
  transmission. These are due dates and belong in the compliance engine (PR-014), not in this module.

### 5.2 Concepts as built

| Concept | Representation in code |
|---|---|
| Certificate | row in `share_certificates` (`ShareCertificate`) |
| Issuer | `entity_id` → `entities.id` |
| Capital context | `capital_profile_id` → `share_capital_profiles.id`, `share_class_id` → `share_classes.id` |
| Holder | free text `holder_name` plus optional `holder_reference_type` / `holder_reference_id` strings |
| Folio | free text `folio_number` |
| Quantity | `number_of_shares` `Numeric(20, 4)` |
| Distinctive range | free text `distinctive_from`, `distinctive_to` |
| Origin | optional `source_transaction_id` → `share_capital_transactions.id`, plus free text `source_reference_type` / `source_reference_id` |
| Evidence | free text `document_reference` |
| History event | row in `share_certificate_history` (`ShareCertificateHistory`) |

### 5.3 Status and type values as built

The backend defines no enumeration. Both columns accept any string and the router upper-cases it.

| Field | Default in model, migration and schema | Other values that appear in code |
|---|---|---|
| `certificate_type` | `ORIGINAL` | `DUPLICATE`, `RENEWED`, `SPLIT`, `CONSOLIDATED` (dashboard constant `CERTIFICATE_TYPES`; `DUPLICATE` and `RENEWED` are counted by the "Duplicate / Renewed" card) |
| `status` | `ISSUED` | `PENDING_SIGNATURE`, `CANCELLED`, `SURRENDERED` (dashboard constant `STATUSES`; the create modal defaults to `PENDING_SIGNATURE`) |
| `event_type` (history) | none | `CERTIFICATE_CREATED` (written on create), `STATUS_CHANGED` (written when PATCH changes `status`); any upper-cased string through the manual history route |

These lists live only in the frontend page; the backend accepts any value. The mock screen uses the statuses
Issued, Pending Signature, Duplicate, Renewed, Cancelled and treats "Duplicate" and "Renewed" as statuses
rather than types. This is an open question (section 12).

### 5.4 Rules enforced as built

1. The entity must belong to the tenant.
2. The capital profile must belong to the tenant and to that entity.
3. The share class must belong to the tenant and to that capital profile.
4. If given, the source transaction must belong to the tenant and to that capital profile.
5. `certificate_number` must be unique per tenant and entity (database constraint; reported as 409).
6. `holder_name` is 2 to 240 characters; `certificate_number` is 1 to 100 characters.
7. A change of `status` through PATCH writes a `STATUS_CHANGED` history row with the old and new value.
8. Entity, capital profile, share class, holder, certificate number, number of shares, issue date and
   source transaction cannot be changed after creation (they are absent from `ShareCertificateUpdate`).

### 5.5 Target lifecycle (not yet implemented)

Proposal, marked `Planned`; the status names are to be confirmed against the mock vocabulary.

```text
DRAFT ──submit──▶ PENDING_APPROVAL ──approve──▶ PENDING_SIGNATURE ──sign / issue──▶ ISSUED
                                                                                      │
              ┌──────────────────────────┬───────────────────────┬───────────────────┤
              ▼                          ▼                       ▼                   ▼
         CANCELLED                  SURRENDERED                 LOST          (replaced by)
   (transfer, split,           (for renewal / split /     (duplicate issued   DUPLICATE or RENEWED
    consolidation, buyback)      consolidation)            after formalities)  certificate, linked back
```

Planned rules: a certificate is never deleted; a replacement certificate references the certificate it
replaces; distinctive ranges of live certificates of one share class do not overlap; the sum of live
certificate quantities per holder and class reconciles to the holding in PR-010.

---

## 6. Architecture and flow

As built:

```text
Browser (#share-certificates, #share-certificates/<id>)
   │  axios apiClient: Authorization: Bearer <jwt>, X-Tenant-ID: <tenant uuid>
   ▼
FastAPI router  backend/app/api/v1/share_certificates.py
   │  Depends(get_tenant_context) → TenantContext (membership verified)
   │  require_admin(context) on POST / PATCH
   │  validate_links(...) on create
   ▼
SQLAlchemy session (get_db)
   ├── share_certificates            (tenant_id filter on every query)
   └── share_certificate_history     (row added on create and on status change)
```

Target additions (Planned): a service layer owning numbering, range validation and lifecycle transitions;
a template renderer producing the certificate document into the document store (PR-013); a register
projection for PR-026; audit events with the acting user (PR-048); an approval step (PR-016).

---

## 7. Data model summary

Two tables, both with `tenant_id` (indexed, `ON DELETE CASCADE` to `tenants`):

- `share_certificates` — 24 columns; unique `(tenant_id, entity_id, certificate_number)`; indexes on
  `tenant_id`, `entity_id`, `capital_profile_id`, `share_class_id`.
- `share_certificate_history` — 12 columns; indexes on `tenant_id`, `certificate_id`.

Detail in [DATABASE.md](DATABASE.md).

---

## 8. API summary

Six routes under `/api/v1`, tag `share-certificates`: `GET` and `POST /share-certificates`, `GET` and
`PATCH /share-certificates/{certificate_id}`, `GET` and `POST /share-certificates/{certificate_id}/history`.
There is no delete route. Detail in [API.md](API.md).

---

## 9. Frontend summary

Two wired screens; neither renders the `PendingScreen` placeholder. `ShareCertificatesDashboardPage` at
`#share-certificates` lists certificates with browser-side filters and CSV export, records a certificate
(`createShareCertificate`) and offers "Mark issued" and "Cancel certificate" status changes
(`updateShareCertificate`). `ShareCertificateDetailsPage` at `#share-certificates/<id>` is read-only. There is
no duplicate, renew, generate or print action. Detail in [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-rule compliance

| Platform rule | Position of this batch |
|---|---|
| 1. No hard-coded MCA form logic in UI | Met: the screens contain no form logic. Target certificate layout must come from a versioned template, not from a component. |
| 2. Configurable, versioned compliance rules | Not applicable as built: no due date or threshold is encoded. Delivery time limits must be modelled in PR-014 rules when added. |
| 3. Tenant isolation | Met for all six routes: every query filters `tenant_id == context.tenant.id`; linked records are validated against the tenant on create. |
| 4. Audit sensitive mutations | Partial: create and status change write history rows; other field changes do not; no actor is stored; no central audit. |
| 5. Human review of AI-derived data | Not applicable: the module has no AI input. |
| 6. Never overwrite filing evidence | Partial: there is no delete route and core fields are immutable through the API, but `document_reference` and `notes` can be overwritten without a prior-value record, and database cascades can remove certificates. |
| 7. Schema change through migrations | Met: `0028_share_certificates`. |
| 8. Integration adapters | Not applicable: no external integration. |
| 9. Preserve historical versions and provenance | Partial: `source_transaction_id` and `source_reference_*` record origin; there is no template version or generated-document version because nothing is generated. |
| 10. Maker-checker for critical workflows | Not met: a certificate is created in whatever status the caller sends (API default `ISSUED`; the UI defaults to `PENDING_SIGNATURE`) and any admin can move it to `ISSUED` without a second user. |
| 11. Acceptance checklist | Open: see [ACCEPTANCE.md](ACCEPTANCE.md). |

---

## 11. Non-functional requirements

- List endpoints must be paginated with a bounded page size. As built they return every row of the tenant.
- Certificate number allocation must be safe under concurrent requests (database-level uniqueness exists;
  allocation does not).
- Monetary and quantity values must use `Decimal` end to end. As built `number_of_shares` is `Numeric(20, 4)`
  in the database and `Decimal` in the schema; the frontend type is `string`.
- History must be append-only and attributable to a user.
- Screens must provide loading, empty and error states and follow `DESIGN.md`.

---

## 12. Risks and open questions

1. **Vocabulary.** The frontend treats `DUPLICATE` and `RENEWED` as certificate types; the mock shows
   "Duplicate" and "Renewed" as statuses. The canonical status and type lists are undecided and are enforced
   only by the options of the dashboard's selects, not by the backend.
2. **Holder identity.** Should `share_certificates` reference `shareholder_people` / a membership row
   instead of free text? [PR-010-shareholders](../PR-010-shareholders/SPEC.md) raises the same question.
3. **Fractional quantities.** `number_of_shares` allows four decimal places; whether a certificate may
   represent a fraction of a share needs a product decision.
4. **Distinctive numbers as text.** Text columns cannot support overlap checks; a numeric representation
   (or several ranges per certificate) is needed for the target rules.
5. **Duplicate source of truth.** `shareholder_holdings.certificate_numbers` / `distinctive_numbers` (PR-010)
   and `share_capital_transactions.certificate_number` / `distinctive_numbers` (PR-027) store the same facts
   as free text with no reconciliation to this table.
6. **Cascades.** `ON DELETE CASCADE` from entity and capital profile can erase certificate history.
7. **Demat.** Shares held in dematerialised form carry no certificate; the model has no flag for this.

---

## 13. Definition of done

- All `REQ-SCT-*` requirements in [REQUIREMENTS.md](REQUIREMENTS.md) are `Built` with evidence.
- Every box in [ACCEPTANCE.md](ACCEPTANCE.md) is checked by a human reviewer and the sign-off table is completed.
- The migration applies and downgrades on a clean database; backend and frontend checks listed in
  [TESTING.md](TESTING.md) have been run and their output captured.
- The documents in this folder are updated to match the delivered code.

None of these conditions has been verified in this review; it was a static reading of the working tree on 2026-10-03.

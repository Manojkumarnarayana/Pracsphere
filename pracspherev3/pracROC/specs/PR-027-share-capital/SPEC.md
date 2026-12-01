# PR-027-share-capital — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-027 |
| Name | Share Capital |
| Product | PracROC |
| Status | Partial — data foundation, CRUD API and four wired screens built; corporate-action workflows, posting to totals, approval and profile / class maintenance screens not built |
| Priority | High (PR-028 share certificates and the register of members depend on it) |
| Type | Feature batch (backend + database + frontend) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-010, PR-012, PR-020, PR-025; consumed by PR-028 |

---

## 2. Purpose

PracROC must maintain the capital structure of every company it manages and keep a permanent record of each event that changes it.

The capital position (authorised, issued, subscribed, paid-up) and the list of share classes are inputs to annual filing, event-based filing, the register of members, share certificates and XBRL. A wrong or untraceable capital figure produces a wrong statutory filing, so every change must be linked to its authority (resolution), its filing (event workspace, SRN) and the person who made and approved it.

---

## 3. Objectives

- Hold one authoritative capital profile per entity.
- Hold every class of share with its face value, share counts, premium and rights.
- Record each corporate action as a capital transaction with a controlled type and lifecycle.
- Apply a completed transaction to the class and profile totals in one database transaction, and never let issued capital exceed authorised capital.
- Link each transaction to its resolution, its event-filing workspace and, for transfers, the transferor and transferee.
- Keep an append-only history that names the actor.
- Enforce tenant isolation on every row and every referenced id.
- Provide the Capital Overview, Share Class Details, PAS-3 Workspace and Share Transfers screens defined by the mock screens.

---

## 4. Scope

### 4.1 In scope

- Authorised and paid-up capital (with issued and subscribed capital).
- Share classes including preference shares.
- Allotment, rights issue, bonus issue, private placement, ESOP and buyback.
- Increase, reduction, consolidation, subdivision, conversion and cancellation of capital.
- Share transfer and transmission records (transferor, transferee, folio, certificate, distinctive numbers, instrument status, stamp duty).
- Capital history, tenant-scoped API, screens, migration and tests.

### 4.2 Out of scope

- Share certificates (PR-028), shareholder master and holdings (PR-010), statutory registers (PR-026).
- Form definitions and rendering (PR-017), validation engine (PR-018), filing register and SRN (PR-021, PR-022).
- LLP contribution (PR-029).
- Statutory due dates, fees and thresholds as code. They belong to versioned compliance rules (PR-014).

---

## 5. Domain Model and Business Rules

### 5.1 Concepts

| Concept | Meaning | Table |
| --- | --- | --- |
| Capital profile | The capital position of one entity: authorised, issued, subscribed and paid-up amounts in one currency | `share_capital_profiles` |
| Share class | A kind of security of the entity (equity, preference, other) with face value and share counts | `share_classes` |
| Capital transaction | One corporate action or transfer affecting the profile, optionally scoped to a class | `share_capital_transactions` |
| Capital history | A dated event about the profile or one of its transactions | `share_capital_history` |

### 5.2 Values in the code (as built)

There is no backend enum, constant list or check constraint for any of these fields. The router upper-cases what the caller sends and stores it. The frontend pages offer fixed lists of their own (constants in `frontend/src/pages/share-capital/*.tsx`), which the backend does not check.

| Field | Default | Values that appear in the code |
| --- | --- | --- |
| `share_capital_profiles.status` | `ACTIVE` | `ACTIVE` only |
| `share_capital_profiles.currency` | `INR` | `INR` only |
| `share_classes.status` | `ACTIVE` | `ACTIVE` only |
| `share_classes.security_type` | none (required) | `EQUITY` (test data) |
| `share_capital_transactions.transaction_type` | none (required) | Backend: `ALLOTMENT`, `TRANSFER`, `TRANSMISSION` in tests and the `split_codes` docstring. Frontend: `ALLOTMENT`, `RIGHTS_ISSUE`, `BONUS_ISSUE`, `PRIVATE_PLACEMENT`, `ESOP_ALLOTMENT`, `INCREASE_AUTHORISED_CAPITAL` (`CAPITAL_ACTIONS` in `ShareCapitalDashboardPage.tsx`) and `TRANSFER` (`ShareTransfersPage.tsx`) |
| `share_capital_transactions.status` | `DRAFT` | Backend: `DRAFT`; `APPROVED` in tests. Frontend: new actions and transfers are created as `PENDING`; Share Transfers offers `DRAFT`, `PENDING`, `DOCUMENTS_PENDING`, `BOARD_APPROVAL_PENDING`, `APPROVED`, `COMPLETED`, `REJECTED` |
| `share_capital_transactions.instrument_status` | null | Backend: `RECEIVED`, `VERIFIED` in tests. Frontend: `NOT_RECEIVED`, `SH-4 RECEIVED`, `SH-4 EXECUTED`, `STAMPED`, `VERIFIED` |
| `share_capital_history.event_type` | none (required) | `CAPITAL_PROFILE_CREATED`, `STATUS_CHANGED`, `TRANSACTION_RECORDED`, `TRANSACTION_STATUS_CHANGED` |
| `share_capital_history.related_reference_type` | null | `SHARE_CAPITAL_TRANSACTION` |

### 5.3 Rules enforced today (as built)

- One capital profile per `(tenant_id, entity_id)` — unique constraint `uq_share_capital_profile_tenant_entity`; a duplicate create returns 409.
- The entity of a new profile must belong to the tenant; an optional financial year must belong to the same tenant and entity.
- A transaction may reference only a share class of the same profile, a resolution and an event-filing workspace of the same tenant and entity, and shareholders of the same tenant.
- A history row is written when a profile is created, when a profile status changes, when a transaction is recorded and when a transaction status changes.
- Mutations require the membership role `owner` or `admin` (or a superuser).

### 5.4 Target rules (not yet implemented)

- Controlled vocabularies for transaction type, status, security type and instrument status, held as configuration rather than as literals in code or UI.
- Proposed transaction types: `ALLOTMENT`, `RIGHTS_ISSUE`, `BONUS_ISSUE`, `PRIVATE_PLACEMENT`, `PREFERENCE_ISSUE`, `ESOP_EXERCISE`, `BUYBACK`, `INCREASE_AUTHORISED`, `REDUCTION`, `CONSOLIDATION`, `SUBDIVISION`, `CONVERSION`, `CANCELLATION`, `TRANSFER`, `TRANSMISSION`.
- Proposed transaction lifecycle: `DRAFT` → `UNDER_REVIEW` → `APPROVED` → `COMPLETED`, with `CANCELLED` reachable before `COMPLETED`. The mock screens additionally show `Documents Pending`, `Board Approval Pending`, `Validation Issues`, `Ready to File` and `Filed` as display states.
- Posting: when a transaction reaches `COMPLETED`, share counts on the class and amounts on the profile are updated atomically; a completed transaction cannot be edited, only reversed by a new transaction.
- Invariants: paid-up ≤ subscribed ≤ issued ≤ authorised, per class and for the profile; amount = share count × face value; premium tracked separately.
- Maker-checker: the user who prepares a transaction cannot approve it.
- A transaction that changes capital cannot be completed without a linked resolution where the law requires one.

### 5.5 Statutory orientation

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

| Corporate action | Governing provision (Companies Act, 2013) | Forms commonly involved |
| --- | --- | --- |
| Authorised capital and its alteration (increase, consolidation, subdivision, cancellation) | Sections 2(8), 61, 64 | SH-7 (notice to Registrar); MGT-14 where a special resolution is filed |
| Kinds of share capital; preference shares | Sections 43, 55 | — |
| Rights issue | Section 62(1)(a) | PAS-3 (return of allotment) |
| ESOP | Section 62(1)(b) | PAS-3 on allotment; MGT-14 |
| Preferential issue | Section 62(1)(c) read with section 42 | PAS-3; MGT-14 |
| Private placement | Section 42 | PAS-4 (offer letter), PAS-5 (record), PAS-3 |
| Return of allotment | Section 39(4) | PAS-3 |
| Bonus issue | Section 63 | PAS-3 |
| Buyback | Sections 68 to 70 | SH-8, SH-9, SH-10, SH-11 |
| Reduction of capital | Section 66 | INC-28 (order of the Tribunal) |
| Transfer and transmission | Section 56 | SH-4 (instrument of transfer) |

None of these provisions, forms or time limits is encoded in this module today, which is consistent with the platform rule that they must come from form definitions and compliance rules.

---

## 6. Architecture and Flow

As built:

```text
Browser (hash routes #share-capital, #share-capital/pas-3, #share-transfers,
         #share-capital/<id>/classes/<id>)
  └─ four pages ── frontend/src/api/shareCapital.ts ── apiClient (Bearer + X-Tenant-ID)
       (PAS-3 Workspace also calls frontend/src/api/eventFilings.ts → PR-020)
        │
        ▼
FastAPI router backend/app/api/v1/share_capital.py   (prefix /api/v1)
  ├─ get_tenant_context  → TenantContext (tenant, membership_role)
  ├─ require_admin       → owner | admin | superuser for mutations
  ├─ validate_entity_and_fy / validate_transaction_links
  └─ SQLAlchemy session  → share_capital_profiles
                           share_classes
                           share_capital_transactions
                           share_capital_history   (rows added by the router itself)
```

Target (not yet implemented):

```text
Entity ─► Capital profile ─► Share classes
                │
Corporate action (allotment / rights / bonus / placement / ESOP / buyback / transfer)
  1. Draft transaction            (maker)
  2. Link resolution (PR-025) and event-filing workspace (PR-020)
  3. Validate against rules       (PR-014 / PR-018)
  4. Review and approve           (checker, PR-016)
  5. Complete → post to class and profile totals → history + audit event
  6. Prepare form (PAS-3, SH-7 …) from the versioned form definition (PR-017)
  7. File → SRN / challan (PR-021, PR-022)
  8. Update register of members (PR-026) and certificates (PR-028)
```

---

## 7. Data Model Summary

Four tables, all with `tenant_id` (indexed, `ON DELETE CASCADE` to `tenants`): `share_capital_profiles`, `share_classes`, `share_capital_transactions`, `share_capital_history`. Seven transfer columns were added to `share_capital_transactions` by the later revision `0052_directors_txn_transfer`. Column-level detail and integrity gaps are in [DATABASE.md](DATABASE.md).

---

## 8. API Summary

Fourteen routes under `/api/v1`: profile list / create / get / update; class list / create / update; transaction list / create / update; history list / create; and two tenant-wide listings (`GET /share-capital/transactions`, `GET /share-classes`). There is no delete route. Detail is in [API.md](API.md).

---

## 9. Frontend Summary

Four hash routes exist, all wired to the API: `#share-capital` (Capital Overview; records capital actions), `#share-capital/pas-3` (PAS-3 Workspace; starts a PR-020 event-filing workspace for an allotment), `#share-transfers` (Share Transfers; records transfers and moves their status) and the pattern route `#share-capital/<profileId>/classes/<classId>` (Share Class Details, read-only, not linked from any page). No screen creates or edits a profile or a share class. Detail is in [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-Rule Compliance

| Rule | Position |
| --- | --- |
| No MCA form logic in UI components | Largely met: the PAS-3 Workspace holds no PAS-3 field definitions and sends the user to the form library (`#mca/forms`), and the due date is read from the event-filing workspace. It does hard-code the form code `PAS-3` and the list of issue types that trigger it; that mapping belongs in configuration. |
| Versioned, configurable compliance rules | Not applicable yet: no due date or threshold is encoded. Planned filing deadlines must come from PR-014 rules. |
| Tenant isolation | Met for all fourteen routes; every query filters on `tenant_id`. One reference (`financial_year_id` on profile update) is not validated. See [SECURITY.md](SECURITY.md). |
| Audit sensitive mutations | Partial: four history event types, no actor, no history for share-class changes or capital-amount edits, no central audit log. |
| Human review of AI-derived statutory data | Not applicable: no AI input reaches this module. |
| Never overwrite filing evidence | Not applicable: the module stores no documents. Transactions and profile amounts are, however, overwritten in place. |
| Schema change through migrations | Met: `0027_share_capital` and `0052_directors_txn_transfer`. |
| Integration adapters for MCA | Not applicable: no MCA call. |
| Provenance for imported data | Not met: there is no source or provenance column on any of the four tables. |
| Maker-checker for critical workflows | Not met. |
| Acceptance checklist | Not accepted; see [ACCEPTANCE.md](ACCEPTANCE.md). |

---

## 11. Non-Functional Requirements

- Monetary amounts use `NUMERIC(18, 2)`, share counts `NUMERIC(20, 4)` and face value `NUMERIC(14, 4)`; no binary floating point in storage or calculation.
- List endpoints must be paginated and filterable. As built they return every row.
- Posting must be atomic and idempotent.
- The Capital Overview must load with a bounded number of requests. As built it issues a fixed set of six queries for the selected company (profiles, entities, classes, transactions, register, history), using the tenant-wide listings filtered by `entity_id`.
- History must be append-only and retained for the life of the entity record.

---

## 12. Risks and Open Questions

1. Two capital summaries exist (`company_capital_profiles` from PR-007 and `share_capital_profiles`). Which one is authoritative, and how the other is derived, is undecided.
2. The profile is unique per entity yet carries a `financial_year_id`. Whether year-end capital snapshots are needed (for annual filing and XBRL) is open; the current constraint does not allow them.
3. Transfers are stored as capital transactions although a transfer does not change capital. A separate transfer record, or a clear rule that transfers never post to totals, is needed.
4. Holdings live in PR-010 tables. How an allotment or transfer updates `shareholder_holdings` is not defined.
5. Partly-paid shares and calls in arrears cannot be represented precisely with one paid-up share count per class.
6. Cascading deletes from `tenants` and `entities` would remove capital history. Retention policy needs a decision.

---

## 13. Definition of Done

- All requirements in [REQUIREMENTS.md](REQUIREMENTS.md) are `Built`.
- Every item in [ACCEPTANCE.md](ACCEPTANCE.md) is checked and the sign-off table is completed by the named roles.
- API, tenant-isolation, authorization and validation tests exist and pass in CI.
- The four screens match their mock screens and prompts and follow root `DESIGN.md`.
- Migration upgrade and downgrade have been run against a disposable database.
- Documentation in this folder matches the code.

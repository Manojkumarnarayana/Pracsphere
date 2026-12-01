# PR-010-shareholders — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for PR-010 — Shareholders. Each requirement has an ID
`REQ-SHR-<AREA>-NNN`, one "must" statement, and a status reflecting a static review of the working tree on
2026-10-03: `Built` (present in source), `Partial` (present but incomplete), `Planned` (not present).
A `Built` status means the code exists; it does not mean the behaviour was executed or accepted.

---

## 2. Scope

Covered: the holder master, entity memberships and folios, current holdings, joint holders, nominees,
beneficial owners, holding history, their API, the two screens, security, audit, tenancy, tests and documents.

Not covered: capital structure and capital events (PR-027), share certificates (PR-028), statutory registers
(PR-026), MCA forms and filings, document storage (PR-013), LLP partners (PR-008 / PR-029).

The original stub listed these deliverables, all retained below: the seven tables `shareholder_people`,
`shareholder_memberships`, `shareholder_holdings`, `shareholder_joint_holders`, `shareholder_nominees`,
`shareholder_beneficial_owners`, `shareholder_holding_history`; tenant-scoped APIs; entity validation;
Shareholders List; Shareholder Details showing current holdings, nominees, joint holders, beneficial
ownership and holding history.

---

## 3. Database requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-DB-001 | The schema must contain the seven tables named in section 2. | Built | `backend/migrations/versions/0010_shareholders.py` |
| REQ-SHR-DB-002 | Every table must carry a non-null, indexed `tenant_id` referencing `tenants.id`. | Built | migration; `backend/app/models/shareholder_*.py` |
| REQ-SHR-DB-003 | A membership must reference one holder and one entity by foreign key. | Built | `shareholder_memberships.shareholder_id`, `.entity_id` |
| REQ-SHR-DB-004 | A holding must reference a membership (not null). | Built | `shareholder_holdings.membership_id` |
| REQ-SHR-DB-005 | Every foreign-key column must be indexed. | Partial | `membership_id` unindexed on nominees, beneficial owners, history |
| REQ-SHR-DB-006 | Share quantities must be stored in an exact numeric type. | Planned | `shares_held` and history quantities are `String(40)` |
| REQ-SHR-DB-007 | Folio number must be unique per entity within a tenant. | Planned | no unique constraint exists |
| REQ-SHR-DB-008 | Percentages, dates and joint-holder order must be protected by check constraints. | Planned | none exist |
| REQ-SHR-DB-009 | Member and history rows must not be physically deleted by cascade from an entity or holder. | Planned | all foreign keys are `ON DELETE CASCADE` |
| REQ-SHR-DB-010 | All schema objects must be created by an Alembic migration with a working downgrade. | Built | `upgrade()` / `downgrade()` in `0010_shareholders.py` (not executed in this review) |

---

## 4. Backend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-BE-001 | The backend must provide one SQLAlchemy model per table, registered in `app.models`. | Built | `backend/app/models/__init__.py` |
| REQ-SHR-BE-002 | A membership must be rejected when its entity is not in the caller's tenant. | Built | `validate_entity` |
| REQ-SHR-BE-003 | A holding, joint holder, nominee, beneficial owner or history row must be rejected when its membership does not belong to the same holder and tenant. | Built | `validate_membership` |
| REQ-SHR-BE-004 | Type and status codes must be normalised to upper case; email to lower case. | Built | create / update handlers |
| REQ-SHR-BE-005 | Type, status and event values must be restricted to a controlled vocabulary. | Planned | free text |
| REQ-SHR-BE-006 | Any change to a holding must append a history row in the same transaction. | Planned | holdings cannot be changed; history is manual |
| REQ-SHR-BE-007 | History quantities must satisfy `shares_after = shares_before + shares_change`. | Planned | no check |
| REQ-SHR-BE-008 | Memberships must support cessation with `cessation_date` not earlier than `member_since`. | Partial | columns exist; no update route, no date rule |
| REQ-SHR-BE-009 | Holding changes must originate from approved capital events (allotment, transfer, transmission). | Planned | no link to PR-027 |
| REQ-SHR-BE-010 | Business logic must live in a service layer, not in route handlers. | Planned | handlers call the session directly |
| REQ-SHR-BE-011 | PAN and email must be format-validated before storage. | Planned | length checks only |

---

## 5. API requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-API-001 | The API must list holders with search on name, PAN and email and filters on holder type and status. | Built | `list_shareholders` |
| REQ-SHR-API-002 | The API must create, read and update a holder. | Partial | update covers six fields; address not updatable and not returned |
| REQ-SHR-API-003 | The API must list and create memberships, holdings, joint holders, nominees, beneficial owners and history for a holder. | Built | 12 sub-resource routes |
| REQ-SHR-API-004 | The API must update and end sub-resource records. | Planned | no route |
| REQ-SHR-API-005 | List responses must be paginated and bounded. | Planned | bare arrays, no limit |
| REQ-SHR-API-006 | The API must provide an entity-scoped member listing. | Built | `GET /shareholders/register` with optional `entity_id` (`list_shareholder_register`); unpaginated |
| REQ-SHR-API-007 | Errors must use the platform body (`detail` plus `error{code,message,request_id}`). | Built | `backend/app/core/exceptions.py` |
| REQ-SHR-API-008 | The OpenAPI document must declare every status code a route can return. | Partial | only success and `422` declared in `docs/audits/pr054-api-contract-validation.json`, which also predates the register route |
| REQ-SHR-API-009 | A holder from another tenant must be reported as `404`. | Built | `get_shareholder_or_404` |

---

## 6. Frontend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-FE-001 | `#shareholders` must show a searchable list of members. | Built | `ShareholdersPage.tsx` (register rows, search on name / folio / PAN) |
| REQ-SHR-FE-002 | A user must be able to add a holder from the list screen. | Built | "Add Shareholder" modal, `createShareholder` |
| REQ-SHR-FE-003 | `#shareholders/<id>` must show the master, memberships / folios, current holdings, beneficial ownership, nominees and holding history. | Built | `ShareholderDetailsPage.tsx` |
| REQ-SHR-FE-004 | The details screen must show joint holders. | Planned | `listJointHolders` exists in the client but the page has no joint-holder card |
| REQ-SHR-FE-005 | The list must show folio, entity, share class, number of shares, percentage holding, beneficial owner, nominee, joint holder and status per mock 5.5. | Built | register table columns in `ShareholdersPage.tsx` |
| REQ-SHR-FE-006 | The list must offer the filters, summary cards, ownership chart and actions of mock 5.5. | Partial | five cards, donut chart and four filters built; Beneficial Ownership filter and Transmission action absent |
| REQ-SHR-FE-007 | Users must be able to add and edit memberships, holdings, joint holders, nominees, beneficial owners. | Planned | details page is read-only |
| REQ-SHR-FE-008 | Every data request must have loading, empty and error states. | Partial | list page uses `QueryState` (loading, retryable error); details page has no error state |
| REQ-SHR-FE-009 | Screens must use the shared `components/ui` primitives and follow `DESIGN.md`. | Partial | list page uses the primitives; details page body is raw antd |
| REQ-SHR-FE-010 | Data must be keyed by the active tenant and refetched on organisation switch. | Partial | list page uses `useTenantQuery`; details page uses `useState` / `useEffect` |
| REQ-SHR-FE-011 | Memberships must display the entity name, not its identifier. | Planned | raw `entity_id` shown |

---

## 7. Security requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-SEC-001 | Every route must require an authenticated user. | Built | `get_tenant_context` → `get_current_user` |
| REQ-SHR-SEC-002 | Mutations must be limited to authorised users. | Partial | `require_admin` role check; no permission codes |
| REQ-SHR-SEC-003 | Read access must be controlled by permission and limited to the caller's entities where configured. | Planned | any tenant member can read |
| REQ-SHR-SEC-004 | PAN must be masked unless the caller holds a permission to view it. | Planned | returned in full |
| REQ-SHR-SEC-005 | Mutating UI actions must be hidden or disabled for users who cannot perform them. | Planned | `frontend/src/app/permissions.ts` is a placeholder |

---

## 8. Audit requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-AUD-001 | Every create and update must record actor, time, action and before / after values. | Planned | no audit write |
| REQ-SHR-AUD-002 | Holding history must be append-only and protected from modification. | Partial | no update / delete route; no database protection |
| REQ-SHR-AUD-003 | Nominee and beneficial-owner records must reference stored evidence documents. | Planned | free-text `document_reference` |
| REQ-SHR-AUD-004 | Exports and full-PAN views must be audited. | Planned | the register CSV export is generated in the browser and not audited; PAN is never masked |

---

## 9. Tenancy requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-TEN-001 | Every query must filter by the tenant resolved from `X-Tenant-ID`. | Built | all selects in `shareholders.py` |
| REQ-SHR-TEN-002 | `tenant_id` must never be accepted from a request body. | Built | no schema has `tenant_id` |
| REQ-SHR-TEN-003 | Cross-tenant entity and membership references must be rejected. | Built | `validate_entity`, `validate_membership` |
| REQ-SHR-TEN-004 | Tenant consistency between parent and child rows must be enforced in the database. | Planned | single-column foreign keys |

---

## 10. Testing requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-TEST-001 | Model tests must cover tenant scope and the link fields of each table. | Partial | `backend/tests/test_shareholder_models.py` (6 tests; joint holder not covered) |
| REQ-SHR-TEST-002 | API tests must cover each route, success and failure. | Partial | only `list_shareholder_register` is exercised, called directly with a fake session (`backend/tests/test_directors_shareholder_register.py`); no HTTP-level test |
| REQ-SHR-TEST-003 | A tenant-isolation test must prove another tenant's holder, entity and membership are rejected. | Partial | `test_register_queries_are_scoped_to_the_callers_tenant_and_entity_filter` checks the register queries' tenant filter; no test for the holder lookup or reference validation |
| REQ-SHR-TEST-004 | Authorization tests must prove a non-admin member cannot mutate. | Planned | none |
| REQ-SHR-TEST-005 | Frontend tests must cover list, create and details rendering. | Planned | none |

---

## 11. Documentation requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-SHR-DOC-001 | The spec folder must contain the 12 standard documents. | Built | `specs/PR-010-shareholders/` |
| REQ-SHR-DOC-002 | Documents must distinguish built from planned behaviour. | Built | status columns in each document |
| REQ-SHR-DOC-003 | Statutory references must point to versioned rules rather than fixed values. | Partial | SPEC.md section 5.5 states the principle; no rule files exist |

---

## 12. Summary

| Area | Built | Partial | Planned |
|---|---|---|---|
| Database | 5 | 1 | 4 |
| Backend | 4 | 1 | 6 |
| API | 5 | 2 | 2 |
| Frontend | 4 | 4 | 3 |
| Security | 1 | 1 | 3 |
| Audit | 0 | 1 | 3 |
| Tenancy | 3 | 0 | 1 |
| Testing | 0 | 3 | 2 |
| Documentation | 2 | 1 | 0 |
| Total | 24 | 14 | 24 |

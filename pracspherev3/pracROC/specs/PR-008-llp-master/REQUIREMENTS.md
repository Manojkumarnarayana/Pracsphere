# PR-008-llp-master — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for **PR-008 — LLP Master** and records, for each one, whether the
working tree satisfies it. Status values: `Built` (present in source), `Partial` (present but incomplete),
`Planned` (not implemented). Status comes from a static review on 2026-10-03; nothing was executed.

Requirement IDs use the module code `LLPM`.

---

## 2. Scope

Backend: `llp_profiles`, `llp_partners`, `llp_contribution_profiles`, `llp_agreements`, `llp_mca_sync_states`,
tenant-scoped APIs, LLP entity validation.

Frontend: LLP Master screen, partner list, contribution summary, LLP agreement summary, MCA sync summary.

Out of scope: generic entity data (PR-006), director / person master (PR-009), LLP filing workspaces (PR-029),
MCA connectivity (PR-033).

---

## 3. Backend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-BE-001 | LLP-specific data must be stored in dedicated tables linked to `entities`, not as extra columns on the entity row. | Built | `backend/app/models/llp_*.py` |
| REQ-LLPM-BE-002 | Every LLP master route must reject an entity whose `entity_type` is not `LLP` with HTTP 400. | Built | `get_llp_entity()` in `backend/app/api/v1/llp_master.py` |
| REQ-LLPM-BE-003 | The profile, contribution profile, agreement and sync state must each be created on first `PUT` and updated on later `PUT`s. | Built | `upsert_llp_profile`, `upsert_llp_contribution_profile`, `upsert_llp_agreement`, `upsert_llp_mca_sync_state` |
| REQ-LLPM-BE-004 | Partner creation must normalise `name` (trim), `din_dpin`, `pan` and `status` (upper case) and `email` (lower case). | Built | `create_llp_partner` |
| REQ-LLPM-BE-005 | A partner must be editable, and cessation must be recorded with a date without deleting the partner row. | Planned | No `PATCH` / `DELETE` route |
| REQ-LLPM-BE-006 | LLPIN, DIN / DPIN and PAN must be format-validated, and `llp_profiles.llpin` must agree with `entities.llpin`. | Planned | Schema checks length only |
| REQ-LLPM-BE-007 | `cessation_date` must not be earlier than `appointment_date`; contribution amounts must not be negative. | Planned | No cross-field validator in `backend/app/schemas/llp_master.py` |
| REQ-LLPM-BE-008 | The sum of `profit_share_percent` across active partners of one LLP must not exceed 100. | Planned | Only the per-row `ge=0, le=100` bound exists |
| REQ-LLPM-BE-009 | Partner counts and total contribution shown for an LLP must be derived from partner and contribution rows. | Planned | `total_partners`, `designated_partners`, `total_contribution_text` are free-text columns |
| REQ-LLPM-BE-010 | Updating a single-row record must not silently clear fields the caller did not send. | Partial | `PUT` applies `payload.model_dump()` (full replace); no `PATCH` |
| REQ-LLPM-BE-011 | Minimum partner and designated-partner conditions must be evaluated by configurable, versioned compliance rules, not hard-coded. | Planned | No rule engine (`backend/app/compliance/*` are placeholders) |
| REQ-LLPM-BE-012 | Business logic must live in a service layer callable from routers, workers and integrations. | Planned | Handlers query the database directly; `backend/app/services/llps/` has no logic |

---

## 4. Database requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-DB-001 | The five tables must exist with UUID primary keys and `created_at` / `updated_at`. | Built | `backend/migrations/versions/0008_llp_master.py` |
| REQ-LLPM-DB-002 | Each table must reference `tenants.id` and `entities.id` with `ON DELETE CASCADE`. | Built | Migration `ForeignKeyConstraint` entries |
| REQ-LLPM-DB-003 | Single-row tables must be unique on (`tenant_id`, `entity_id`). | Built | `uq_llp_profiles_tenant_entity`, `uq_llp_contribution_profiles_tenant_entity`, `uq_llp_agreements_tenant_entity`, `uq_llp_mca_sync_states_tenant_entity` |
| REQ-LLPM-DB-004 | `tenant_id` and `entity_id` must be indexed on every table. | Built | `ix_<table>_tenant_id`, `ix_<table>_entity_id` |
| REQ-LLPM-DB-005 | Monetary values must be `Numeric(18, 2)` and percentages `Numeric(8, 4)`. | Partial | True for partners and contribution profile; profile totals are `String` |
| REQ-LLPM-DB-006 | A partner must not be duplicated within one LLP (unique on tenant, entity and identifier). | Planned | No unique constraint on `llp_partners` |
| REQ-LLPM-DB-007 | Status columns must be constrained to a defined value set. | Planned | Free-text `String(40)` columns |
| REQ-LLPM-DB-008 | Changes to partners, contribution and agreement must be preserved in history tables. | Planned | No `*_history` table in this batch |
| REQ-LLPM-DB-009 | The database must guarantee that `entity_id` belongs to the same tenant as `tenant_id`. | Planned | Enforced only in the router |

---

## 5. API requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-API-001 | The module must expose `GET` / `PUT` for profile, contribution profile, agreement and MCA sync state, and `GET` / `POST` for partners, under `/api/v1/entities/{entity_id}/`. | Built | `backend/app/api/v1/llp_master.py`, `backend/app/api/router.py` |
| REQ-LLPM-API-002 | `GET` of a single-row record that does not exist must return 404 with a resource-specific message. | Built | e.g. `LLP profile not found` |
| REQ-LLPM-API-003 | `POST …/llp-partners` must return 201 and the created partner. | Built | `status_code=status.HTTP_201_CREATED` |
| REQ-LLPM-API-004 | Errors must use the platform error body (`detail` plus `error{code,message,request_id}`). | Built | `backend/app/core/exceptions.py` (global handlers) |
| REQ-LLPM-API-005 | The partner list must support pagination and filtering by status and designated-partner flag. | Planned | Returns all rows |
| REQ-LLPM-API-006 | Partner update and cessation endpoints must exist. | Planned | — |
| REQ-LLPM-API-007 | Read models must expose `created_at` / `updated_at`. | Planned | `*Read` schemas add only `id` and `entity_id` |
| REQ-LLPM-API-008 | A concurrent first write of a single-row record must return 409, not 500. | Planned | No `IntegrityError` handling |
| REQ-LLPM-API-009 | A tenant-wide read must list every LLP entity of the tenant with active-partner and designated-partner counts, total contribution, optional partner changes since a date, and MCA sync status. | Built | `GET /llp-master/overview` (`list_llp_overview`, `LlpOverviewRead`) |

---

## 6. Frontend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-FE-001 | An LLP Master screen must be reachable at `#entities/<id>/llp-master` and from the entity details page for LLP entities. | Built | `frontend/src/App.tsx`, `frontend/src/pages/entities/EntityDetailsPage.tsx` |
| REQ-LLPM-FE-002 | The screen must show LLP identity, partners and designated partners, contribution, LLP agreement and MCA sync status. | Built | `frontend/src/pages/entities/LlpMasterPage.tsx` |
| REQ-LLPM-FE-003 | The `#llp-master` sidebar destination must list the tenant's LLP entities and link to each LLP Master. | Built | `LlpMasterIndexPage.tsx` lists the LLPs from `listLlpOverview()` (`GET /llp-master/overview`) through `useTenantQuery`; each row links to `#entities/<id>/llp-master` |
| REQ-LLPM-FE-004 | The screen must provide Edit LLP, Add Partner, Sync MCA Data and Prepare Annual Filing actions. | Planned | No action buttons; no write functions in `frontend/src/api/llpMaster.ts` |
| REQ-LLPM-FE-005 | The screen must show summary cards for Partners, Designated Partners, Contribution and Upcoming Filings. | Planned | Not rendered |
| REQ-LLPM-FE-006 | The screen must use the shared `ui` primitives and tenant-keyed queries, with explicit loading, empty and error states. | Partial | The `#llp-master` index uses `useTenantQuery`, `QueryState` and the `ui` primitives; the entity screen `LlpMasterPage` only uses the `Page` frame, with antd `Card` / `Descriptions` and `useEffect` inside; its empty states exist, errors are swallowed |
| REQ-LLPM-FE-007 | Dates, amounts and percentages must be formatted with the shared helpers in `frontend/src/utils/format.ts`. | Planned | `LlpMasterPage` renders raw API strings (the index uses `formatDate` / `formatINR`) |
| REQ-LLPM-FE-008 | Mutating actions must be hidden or disabled for users who lack permission. | Planned | `frontend/src/app/permissions.ts` is a placeholder |

---

## 7. Security requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-SEC-001 | Every route must require a valid Bearer token. | Built | `get_tenant_context` depends on `get_current_user` |
| REQ-LLPM-SEC-002 | Create and update operations must be limited to tenant owner / admin (or superuser) in this batch. | Built | `require_llp_admin` |
| REQ-LLPM-SEC-003 | Authorization must move to named permission codes evaluated through the RBAC layer. | Planned | `require_permission_code` in `backend/app/core/rbac.py` is not used here |
| REQ-LLPM-SEC-004 | Partner PAN, email and phone must be treated as personal data: masked where full value is not needed and never logged. | Planned | Returned in full to every tenant member |
| REQ-LLPM-SEC-005 | `raw_snapshot_json` must be size-limited, validated and withheld from ordinary read responses. | Planned | Unbounded `Text`, included in `LlpMcaSyncStateRead` |

---

## 8. Tenancy requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-TEN-001 | Every row must carry `tenant_id`, taken from the resolved tenant context and never from the request body. | Built | Handlers set `tenant_id=context.tenant.id`; schemas have no `tenant_id` field |
| REQ-LLPM-TEN-002 | Every query must filter on the active tenant. | Built | All `select()` calls in `llp_master.py` include `tenant_id == context.tenant.id` |
| REQ-LLPM-TEN-003 | An `entity_id` belonging to another tenant must produce 404, indistinguishable from a missing entity. | Built | `get_llp_entity()` (by inspection; no test) |
| REQ-LLPM-TEN-004 | A tenant-isolation test must cover all eleven routes. | Planned | No `test_llp_master_tenant_isolation.py` exists; only the overview handler's query scoping is asserted (`backend/tests/test_meetings_registers_llp.py`) |

---

## 9. Audit requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-AUD-001 | Every create and update must record actor, time, action and before / after values. | Planned | No audit write in the router |
| REQ-LLPM-AUD-002 | Rows must carry `created_by` / `updated_by` taken from the authenticated session. | Planned | Columns do not exist |
| REQ-LLPM-AUD-003 | MCA-sourced data must be stored with source provenance and reviewed by a human before it replaces master data. | Planned | `last_source` is caller-supplied text; no staging or review |

---

## 10. Testing and documentation requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPM-TEST-001 | Model tests must show each of the five models links to an entity. | Built | `backend/tests/test_llp_master_models.py` |
| REQ-LLPM-TEST-002 | API tests must cover success, 400 (non-LLP), 403, 404 and 422 paths for all routes. | Planned | — |
| REQ-LLPM-TEST-003 | Frontend tests must cover the populated, empty and error states of the LLP Master screen. | Planned | — |
| REQ-LLPM-TEST-004 | Handler tests must cover the overview's active-partner counting, contribution fallback, `changes_since` count, tenant scoping of each query and the no-LLP short cut. | Built | `test_llp_overview_counts_active_partners_and_contribution`, `test_llp_overview_skips_lookups_when_there_are_no_llps` in `backend/tests/test_meetings_registers_llp.py` |
| REQ-LLPM-DOC-001 | The spec folder must contain the 12 standard documents. | Built | This folder |
| REQ-LLPM-DOC-002 | LLP domain reference documents must describe partners, contribution and forms and link back to this spec. | Partial | `docs/llp/*.md` exist and are maintained outside this folder |

---

## 11. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| Backend (12) | 4 | 1 | 7 |
| Database (9) | 4 | 1 | 4 |
| API (9) | 5 | 0 | 4 |
| Frontend (8) | 3 | 1 | 4 |
| Security (5) | 2 | 0 | 3 |
| Tenancy (4) | 3 | 0 | 1 |
| Audit (3) | 0 | 0 | 3 |
| Testing / documentation (6) | 3 | 1 | 2 |

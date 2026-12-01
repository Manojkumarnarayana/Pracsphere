# PR-026-statutory-registers — REQUIREMENTS.md

## 1. Purpose

This document lists the requirements for **PR-026 — Statutory Registers**. Each requirement is one testable statement with a status: `Built`, `Partial` or `Planned`. Status reflects a static review of the working tree on 2026-10-03; nothing was executed.

Module code: `SREG`.

---

## 2. Scope

Register master, register entries, register history, the register catalogue of the master plan (MGT-1, MBP-1 to MBP-4, SH-2, CHG-7, share transfer, share transmission, directors / KMP, deposits, securities), tenant-scoped API, screens, migration and tests. The source masters are PR-009, PR-010, PR-027 and PR-028; filing is PR-019 to PR-022; document storage is PR-013.

---

## 3. Database requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-SREG-DB-001 | A `statutory_registers` table must store one row per register with `tenant_id`, `entity_id` and an optional `financial_year_id`. | Built | `backend/app/models/statutory_register.py` |
| REQ-SREG-DB-002 | A register code must be unique within a tenant and entity. | Built | `uq_statutory_register_tenant_entity_code` |
| REQ-SREG-DB-003 | A `statutory_register_entries` table must store entries with entry number, effective date, party, entry type, payload, source reference, sort order and status. | Built | `backend/app/models/statutory_register_entry.py` |
| REQ-SREG-DB-004 | A `statutory_register_history` table must store events with event type, from / to status, related reference and notes. | Built | `backend/app/models/statutory_register_history.py` |
| REQ-SREG-DB-005 | Every table must carry a non-null, indexed `tenant_id` with a foreign key to `tenants.id`. | Built | Migration `0026_statutory_registers.py` |
| REQ-SREG-DB-006 | Register definitions (code, statutory reference, field layout, version) must be stored in a versioned table and referenced by each register. | Planned | No table; `register_code` / `register_type` are free text |
| REQ-SREG-DB-007 | Entry payloads must be stored as `JSONB`. | Planned | `payload_json` is `Text` |
| REQ-SREG-DB-008 | Status and event-type columns must be constrained to the documented vocabulary. | Planned | Unconstrained `String` |
| REQ-SREG-DB-009 | Registers, entries and history rows must reference the acting user. | Planned | No user column |
| REQ-SREG-DB-010 | Party and source references must be verifiable links, not free strings. | Planned | `String(120)` without foreign key |
| REQ-SREG-DB-011 | Statutory records must not be removed by cascading deletes of an entity or register. | Planned | `ondelete=CASCADE` on `entity_id` and `register_id` |
| REQ-SREG-DB-012 | Indexes must cover list filters and ordering, including status and entry-history lookups. | Partial | `tenant_id`, `entity_id`, `financial_year_id`, `register_code`, `register_id` indexed; `status`, `sort_order`, `related_reference_id` not |
| REQ-SREG-DB-013 | A register kept per financial year must be representable without encoding the year in the code. | Planned | Unique key excludes `financial_year_id` |

---

## 4. Backend requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-SREG-BE-001 | Creating a register must reject an entity that is not in the caller's tenant. | Built | `validate_entity_and_fy` → 400 `Invalid entity` |
| REQ-SREG-BE-002 | A linked financial year must be in the caller's tenant and belong to the same entity, on create and on update. | Partial | Checked in `create_register`; not in `update_register` |
| REQ-SREG-BE-003 | A duplicate register code for an entity must fail with a conflict. | Built | `IntegrityError` → 409 |
| REQ-SREG-BE-004 | Code-like values must be normalised to upper case on write and in filters. | Built | `create_register`, `register_list_statement`, entry and history handlers |
| REQ-SREG-BE-005 | Updates must be partial: only fields present in the request change. | Built | `model_dump(exclude_unset=True)` |
| REQ-SREG-BE-006 | A non-empty entry payload must be a JSON object. | Built | `validate_payload_json` → 400 |
| REQ-SREG-BE-007 | An entry payload must conform to the field layout of its register's definition version. | Planned | No definitions |
| REQ-SREG-BE-008 | Each register named in the master plan must be creatable from a catalogue with its statutory reference. | Planned | Caller types code, type, name and reference by hand |
| REQ-SREG-BE-009 | Register and entry status changes must follow a defined lifecycle. | Planned | Any string is accepted |
| REQ-SREG-BE-010 | Entries must be generated from source events (allotment, transfer, transmission, appointment, disclosure, certificate renewal, charge event) with provenance. | Planned | No module imports the register models |
| REQ-SREG-BE-011 | An approved filing with an SRN must trigger the corresponding register update. | Planned | No link from PR-021 / PR-022 |
| REQ-SREG-BE-012 | A register must be rebuildable from source and differences reported. | Planned | No code |
| REQ-SREG-BE-013 | An approved entry must be corrected only by strike-off with a reason and a replacing entry. | Planned | Entries are patched in place |
| REQ-SREG-BE-014 | `null` for a non-nullable field in a patch must not cause a server error. | Partial | Entry `status: null` is ignored; register `status` / `register_name` `null` is not handled |
| REQ-SREG-BE-015 | List queries must be paginated and bounded. | Planned | Six list handlers return all rows |
| REQ-SREG-BE-016 | A dashboard roll-up must be produced in a fixed number of queries. | Built | `list_register_summaries` — two queries |
| REQ-SREG-BE-017 | Business logic must live in a service layer with the router kept thin. | Planned | Logic inline; `app/services/registers/` is an empty scaffold |
| REQ-SREG-BE-018 | Each register must be exportable in its prescribed layout as Excel and PDF. | Planned | No code |

---

## 5. API requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-SREG-API-001 | The API must list, create, read and update registers under `/api/v1/registers`. | Built | Routes 1, 4, 5, 6 in [API.md](API.md) |
| REQ-SREG-API-002 | The register list must filter by entity, type, code and status. | Built | `list_registers` |
| REQ-SREG-API-003 | The API must return registers with entry counts by status and by source and the last activity time. | Built | `GET /api/v1/registers/summary` |
| REQ-SREG-API-004 | The API must list, create and update entries of a register. | Built | Routes 7, 8, 9 |
| REQ-SREG-API-005 | The API must list entries across entities for given register codes or types. | Built | `GET /api/v1/register-entries` |
| REQ-SREG-API-006 | The API must return the history of a register and of a single entry. | Built | Routes 10, 11 |
| REQ-SREG-API-007 | Error bodies must follow the platform shape `detail` + `error{code, message, request_id}`. | Built | `backend/app/core/exceptions.py` |
| REQ-SREG-API-008 | Entry lists must filter by date range and party. | Planned | Only `status`, `entity_id`, code and type |
| REQ-SREG-API-009 | List responses must be paginated per `docs/api/pagination.md`. | Planned | Plain arrays |
| REQ-SREG-API-010 | Register responses must include timestamps and actor fields. | Planned | `StatutoryRegisterRead` has neither |
| REQ-SREG-API-011 | The API must expose register definitions, rebuild, export, review and strike-off operations. | Planned | No routes |
| REQ-SREG-API-012 | System history events must not be creatable through the manual history route. | Planned | `create_register_history` accepts any `event_type` |

---

## 6. Frontend requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-SREG-FE-001 | `#registers` must list the tenant's registers with name, code, type, statutory reference and status. | Partial | `RegistersDashboardPage.tsx` shows name, code and statutory reference; `register_type` and the stored `status` are not columns (a derived health value is shown instead) |
| REQ-SREG-FE-002 | The dashboard must show company name, last updated date, number of entries, pending updates, data source, compliance health and export status. | Partial | All present from the summary route except export status; health is derived client-side |
| REQ-SREG-FE-003 | The dashboard must filter by company, register type and update status and show the four summary cards of the mock. | Built | Company, Register Type, Update Status filters and Total / Current / Update Pending / Review Required cards (client-side filtering) |
| REQ-SREG-FE-004 | `#registers/<id>` must show a register with its entries and history. | Built | `RegisterDetailsPage.tsx` |
| REQ-SREG-FE-005 | Users with permission must be able to add and correct entries from the UI. | Partial | Add Entry form in `components/RegisterView.tsx` (`createRegister`, `createRegisterEntry`); no edit or correction |
| REQ-SREG-FE-006 | `#registers/mgt-1` must render the register of members per the MGT-1 mock. | Partial | `Mgt1RegisterPage.tsx`: columns, statuses and cards of the mock; no share-class / date-range filter, Open Member or Print |
| REQ-SREG-FE-007 | `#registers/mbp-1` must render directors' disclosures per the MBP-1 mock. | Partial | `Mbp1RegisterPage.tsx`: columns and cards; no director / FY filter, Open Disclosure, Request MBP-1 or document download |
| REQ-SREG-FE-008 | `#registers/chg-7` must render the register of charges per the CHG-7 mock. | Partial | `Chg7RegisterPage.tsx`: columns, cards and status chart; no lender / date-range filter, Open Charge, View Form or View SRN |
| REQ-SREG-FE-009 | Register column layouts must come from versioned definitions, not from component code. | Planned | Layouts are `RegisterConfig` constants in the three page components |
| REQ-SREG-FE-010 | Every screen must show loading, empty and error states. | Partial | `QueryState` on the dashboard and dedicated screens; the details page has a skeleton but no error state |
| REQ-SREG-FE-011 | Screens must use the shared `ui` primitives and tokens of `DESIGN.md`. | Partial | Dashboard and `RegisterView` use them; the details page uses raw Ant Design `Card`, `Descriptions`, `Table`, `Tag` |
| REQ-SREG-FE-012 | Data must be fetched through TanStack Query with the tenant in the query key. | Partial | `useTenantQuery` on the dashboard and dedicated screens; the details page uses `useEffect` + `useState` |
| REQ-SREG-FE-013 | Write actions must be hidden or disabled for users who lack permission. | Planned | Add Entry shown to every member; no permission helper |
| REQ-SREG-FE-014 | Export Excel, Export PDF, Print Register and Rebuild Register actions must be available. | Planned | Client-side CSV export only |

---

## 7. Security, tenancy and audit requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-SREG-SEC-001 | Every route must require an authenticated user. | Built | `get_tenant_context` → `get_current_user` |
| REQ-SREG-SEC-002 | Mutations must require an administrative role. | Built | `require_admin` on routes 4, 6, 8, 9, 12 |
| REQ-SREG-SEC-003 | Authorization must use permission codes resolved through enterprise RBAC. | Planned | `core/rbac.py` not used; no `registers.*` codes |
| REQ-SREG-SEC-004 | Critical register updates must require maker-checker approval by a different user. | Planned | No review state |
| REQ-SREG-SEC-005 | Personal identifiers in entries and history must be masked for users without the PII permission. | Planned | Returned in full to every member |
| REQ-SREG-SEC-006 | The request must not be able to set `tenant_id`, `entity_id` of an existing register or `register_id` of an existing entry. | Built | Absent from update schemas; `tenant_id` set from context |
| REQ-SREG-TEN-001 | Every query must filter on the caller's tenant. | Built | All handlers; asserted for the roll-up and cross-register queries in `test_meetings_registers_llp.py` |
| REQ-SREG-TEN-002 | A record of another tenant must be reported as not found. | Built | `get_register_or_404`; entry lookups by id and tenant |
| REQ-SREG-TEN-003 | Every referenced record must be validated as belonging to the caller's tenant on every write. | Partial | Entity and FY on create only; FY on patch and string references unchecked |
| REQ-SREG-AUD-001 | Register creation and status change must write a history event. | Built | `REGISTER_CREATED`, `STATUS_CHANGED` |
| REQ-SREG-AUD-002 | Entry creation and change must write a history event that identifies the entry. | Built | `ENTRY_ADDED`, `ENTRY_UPDATED` with `REGISTER_ENTRY` reference |
| REQ-SREG-AUD-003 | An entry change must retain the replaced values. | Built | `notes` = `{"previous": {...}}` |
| REQ-SREG-AUD-004 | Every history event must record the acting user and request id. | Planned | No columns |
| REQ-SREG-AUD-005 | Every edit to a register, not only status, must be recorded. | Planned | Name, reference, notes and FY edits write nothing |
| REQ-SREG-AUD-006 | History must be immutable and must reach the platform audit trail. | Partial | No update / delete route; no database protection; no central audit service |

---

## 8. Test and documentation requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-SREG-TEST-001 | Models must have constructor-level tests. | Built | `backend/tests/test_statutory_register_models.py` (3 tests) |
| REQ-SREG-TEST-002 | Handlers for roll-up, cross-register listing, entry create and entry update must have unit tests. | Built | `backend/tests/test_meetings_registers_llp.py` (7 register tests, fake session) |
| REQ-SREG-TEST-003 | Register create, read, patch and history routes must have tests. | Planned | None |
| REQ-SREG-TEST-004 | HTTP-level tests must prove cross-tenant requests return 404 and non-admin writes return 403 on every route. | Partial | 403 asserted for `update_register_entry` only, at function level |
| REQ-SREG-TEST-005 | Schema validation (lengths, required fields, payload) must be tested. | Partial | Non-object payload on create only |
| REQ-SREG-TEST-006 | Frontend pages must have component tests and an end-to-end path. | Planned | None; `frontend/src/app/routes.test.tsx` only checks that sidebar hashes resolve to a page |
| REQ-SREG-DOC-001 | The spec folder must contain the twelve standard documents. | Built | This folder |
| REQ-SREG-DOC-002 | `docs/secretarial/statutory-registers.md` must describe the domain and map it to this module. | Built | `docs/secretarial/statutory-registers.md` (domain explanation and mapping to the PR-026 tables) |

---

## 9. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| Database (13) | 5 | 1 | 7 |
| Backend (18) | 6 | 2 | 10 |
| API (12) | 7 | 0 | 5 |
| Frontend (14) | 2 | 9 | 3 |
| Security / tenancy / audit (15) | 8 | 2 | 5 |
| Test / documentation (8) | 4 | 2 | 2 |
| **Total (80)** | **32** | **16** | **32** |

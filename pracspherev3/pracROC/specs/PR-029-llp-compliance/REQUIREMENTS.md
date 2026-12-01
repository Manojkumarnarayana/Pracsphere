# PR-029-llp-compliance — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for **PR-029 — LLP Compliance** and records, for each one, whether
the working tree satisfies it. Status values: `Built` (present in source), `Partial` (present but incomplete),
`Planned` (not implemented). Status comes from a static review on 2026-10-03; nothing was executed.

Requirement IDs use the module code `LLPC`.

---

## 2. Scope

Backend: `llp_compliance_workspaces`, `llp_compliance_checklist_items`, `llp_compliance_history`, tenant-scoped
APIs under `/api/v1/llp-compliance`, LLP entity and financial-year validation.

Frontend: LLP Dashboard, LLP compliance details, LLP Annual Filing.

Target scope from the master plan that has no implementation yet: partner events, contribution changes, LLP
agreement changes, Form 3, Form 4, preparation of Form 8 and Form 11.

Out of scope: LLP master data (PR-008), rule evaluation (PR-014), form engine (PR-017), filing register and
SRN records (PR-021, PR-022), MCA connectivity (PR-033).

---

## 3. Backend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPC-BE-001 | A workspace must be creatable only for an entity of the caller's tenant whose `entity_type` is `LLP`; otherwise the request must fail with HTTP 400. | Built | `validate_entity_and_fy` in `backend/app/api/v1/llp_compliance.py` |
| REQ-LLPC-BE-002 | The financial year of a workspace must belong to the same tenant and entity; otherwise HTTP 400. | Built | `validate_entity_and_fy` |
| REQ-LLPC-BE-003 | A second workspace for the same tenant, entity and financial year must be rejected with HTTP 409. | Built | `create_llp_compliance` (`IntegrityError` → 409) |
| REQ-LLPC-BE-004 | Creating a workspace must seed the default checklist in the same transaction. | Built | `default_checklist` in `create_llp_compliance` (eight items) |
| REQ-LLPC-BE-005 | The default checklist must come from versioned, configurable compliance rules, not from source code. | Planned | Literal list in the router; `backend/app/compliance/*` are placeholders |
| REQ-LLPC-BE-006 | The workspace must store Form 8 and Form 11 status and due date independently. | Built | `form8_status`, `form8_due_date`, `form11_status`, `form11_due_date` |
| REQ-LLPC-BE-007 | Form 8 and Form 11 due dates must be computed from versioned compliance rules for the financial year and stored with the rule reference. | Planned | Due dates are caller-supplied; no rule reference column |
| REQ-LLPC-BE-008 | The workspace must store partner, contribution and agreement compliance status. | Built | Three `*_compliance_status` columns |
| REQ-LLPC-BE-009 | Partner admission, cessation and change events must be recorded with their Form 4 obligation and status. | Planned | No table or route |
| REQ-LLPC-BE-010 | LLP agreement changes must be recorded with their Form 3 obligation and status. | Planned | No table or route; PR-008 `llp_agreements` holds one metadata row only |
| REQ-LLPC-BE-011 | Contribution changes must be recorded and reflected in contribution compliance status. | Planned | No table or route |
| REQ-LLPC-BE-012 | Status values must be restricted to a defined vocabulary and invalid values rejected with HTTP 422. | Planned | Schemas accept any string up to 40 characters |
| REQ-LLPC-BE-013 | Status transitions must follow a defined lifecycle; a form must not become `FILED` without review approval and an SRN. | Planned | `update_llp_compliance` applies any value |
| REQ-LLPC-BE-014 | `readiness_status` must be derived from required checklist items and validation results. | Planned | Set manually |
| REQ-LLPC-BE-015 | Checklist items must be addable and updatable per workspace. | Built | `create_checklist_item`, `update_checklist_item` |
| REQ-LLPC-BE-016 | A checklist item's `completed` flag and `status` must stay consistent. | Planned | Independent fields |
| REQ-LLPC-BE-017 | A `PATCH` must not be able to set a non-nullable field to `null`. | Planned | Update schemas accept `null`; database error is not handled |
| REQ-LLPC-BE-018 | The list for screens must return financial-year label and checklist progress without one query per workspace. | Built | `list_llp_compliance_summaries` (three queries) |
| REQ-LLPC-BE-019 | Business logic must live in a service layer callable from routers and workers. | Planned | Handlers query the database directly; `backend/app/services/llps/` has no logic |
| REQ-LLPC-BE-020 | Form 8, Form 11, Form 3 and Form 4 must be prepared from versioned form definitions. | Planned | `form-definitions/llp/FORM-*/definition.json` are empty placeholders |

---

## 4. Database requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPC-DB-001 | The three tables must exist with UUID primary keys and `created_at` / `updated_at`. | Built | `backend/migrations/versions/0029_llp_compliance.py` |
| REQ-LLPC-DB-002 | Workspaces must be unique on (`tenant_id`, `entity_id`, `financial_year_id`). | Built | `uq_llp_compliance_tenant_entity_fy` |
| REQ-LLPC-DB-003 | `tenant_id` must be a non-null indexed foreign key on every table. | Built | `ix_llp_compliance_workspaces_tenant_id`, `ix_llp_compliance_checklist_tenant_id`, `ix_llp_compliance_history_tenant_id` |
| REQ-LLPC-DB-004 | Checklist and history rows must reference their workspace with an indexed foreign key. | Built | `ix_llp_compliance_checklist_workspace_id`, `ix_llp_compliance_history_workspace_id` |
| REQ-LLPC-DB-005 | Status columns must be constrained to a defined value set. | Planned | Free-text `String(40)` |
| REQ-LLPC-DB-006 | Checklist `code` must be unique within a workspace. | Planned | No constraint |
| REQ-LLPC-DB-007 | Compliance history must not be deleted when an entity or financial year is deleted. | Planned | All foreign keys use `ON DELETE CASCADE` |
| REQ-LLPC-DB-008 | Tables must carry actor columns populated from the authenticated session. | Planned | No actor column |
| REQ-LLPC-DB-009 | Index names in the migration must match the names generated from model metadata. | Partial | Checklist index names differ (see [DATABASE.md](DATABASE.md) section 9) |
| REQ-LLPC-DB-010 | A workspace must be linkable to its form submissions, filings and SRN records by foreign key. | Planned | Only free-text `related_reference_*` |

---

## 5. API requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPC-API-001 | The module must expose list, create, read and patch for workspaces under `/api/v1/llp-compliance`. | Built | Routes 1, 3, 4, 5 in [API.md](API.md) |
| REQ-LLPC-API-002 | The workspace list must filter by `entity_id`, `financial_year_id` and `status`. | Built | `list_llp_compliance`, `list_llp_compliance_summaries` |
| REQ-LLPC-API-003 | The module must expose list, create and patch for checklist items and list and create for history. | Built | Routes 6–10 |
| REQ-LLPC-API-004 | Creation routes must return 201 and the created resource. | Built | `status_code=status.HTTP_201_CREATED` on three `POST` routes |
| REQ-LLPC-API-005 | A resource of another tenant must be indistinguishable from a missing one (404). | Built | `get_workspace_or_404` filters by `tenant_id` |
| REQ-LLPC-API-006 | Errors must use the platform error body (`detail` plus `error{code,message,request_id}`). | Built | `backend/app/core/exceptions.py` |
| REQ-LLPC-API-007 | List routes must be paginated and bounded. | Planned | No `limit`; PR-057 report lists the module under `UNBOUNDED_QUERY` and `PAGINATION` |
| REQ-LLPC-API-008 | Workspace reads must include entity name, LLPIN and timestamps. | Partial | Summary adds `fy_label` and `updated_at`; no entity name or LLPIN |
| REQ-LLPC-API-009 | Endpoints must exist to prepare, validate, send for review and mark filed for Form 8 and Form 11. | Planned | — |
| REQ-LLPC-API-010 | Endpoints must exist for partner, contribution and agreement events. | Planned | — |

---

## 6. Frontend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPC-FE-001 | `#llp-compliance` must show the tenant's LLP compliance workspaces with Form 8 / Form 11 status and due date. | Built | `frontend/src/pages/llp-compliance/LlpComplianceDashboardPage.tsx` |
| REQ-LLPC-FE-002 | `#llp-compliance/<id>` must show summary, checklist with progress, and history. | Built | `LlpComplianceDetailsPage.tsx` |
| REQ-LLPC-FE-003 | `#llp-compliance/annual-filing` must provide the LLP Annual Filing screen of mock 10.1. | Partial | `LlpAnnualFilingPage.tsx` is wired (FY, form statuses and due dates, checklist, progress); no financial data, validation, documents, signatory, certification or Validate / Send for Review / Mark Filed actions |
| REQ-LLPC-FE-004 | Screens must show entity name and financial-year label, not raw UUIDs. | Partial | Dashboard and Annual Filing show LLP name (PR-008 overview) and `fy_label`; `LlpComplianceDetailsPage.tsx` prints raw `entity_id` and `financial_year_id` |
| REQ-LLPC-FE-005 | Screens must provide create-workspace, status-update and checklist-completion actions for permitted users. | Partial | `createLlpCompliance` and `updateLlpChecklistItem` used by `LlpAnnualFilingPage.tsx`; no status-update action; actions are shown to every member |
| REQ-LLPC-FE-006 | Screens must show loading, empty and error states using the shared `QueryState` primitive. | Partial | Dashboard and Annual Filing use `QueryState`; Details shows a `Skeleton` only and has no error handling |
| REQ-LLPC-FE-007 | Data fetching must use tenant-keyed queries (`useTenantQuery`). | Partial | Dashboard and Annual Filing use `useTenantQuery`; Details uses `useEffect` + `useState` |
| REQ-LLPC-FE-008 | Screens must use the shared `ui` primitives and tokens from `DESIGN.md`. | Partial | Dashboard and Annual Filing use `Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar`, `QueryState`; Details uses raw antd inside `Page` |
| REQ-LLPC-FE-009 | The dashboard must provide the filters, summary cards and chart of mock 10.2. | Partial | FY / LLP / Filing Status filters, eight stat cards, filing-status donut, deadlines and recent filings; no Owner filter, KYC/DSC issues, Prepare Form 8 / Form 11 or Add Partner Event actions |
| REQ-LLPC-FE-010 | No MCA form logic may be coded in the pages. | Built | Pages render API fields only |

---

## 7. Security, tenancy and audit requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPC-SEC-001 | Every route must require a valid Bearer token. | Built | `get_tenant_context` depends on `get_current_user` |
| REQ-LLPC-SEC-002 | Mutations must be restricted to authorised roles. | Built | `require_admin` (`owner`, `admin`, `superuser`) |
| REQ-LLPC-SEC-003 | Authorization must use RBAC permission codes for read, manage, review and file actions. | Planned | No permission code is seeded or checked for this module |
| REQ-LLPC-SEC-004 | Marking a form as filed must require approval by a second user (maker-checker). | Planned | — |
| REQ-LLPC-SEC-005 | The UI must hide or disable actions the user is not permitted to perform. | Planned | `frontend/src/app/permissions.ts` is a placeholder; the annual-filing write buttons render for every member |
| REQ-LLPC-TEN-001 | Every query must be filtered by the tenant resolved from `X-Tenant-ID`. | Built | All `select()` statements in the router include a `tenant_id` predicate |
| REQ-LLPC-TEN-002 | Referenced entity and financial year must be validated against the tenant. | Built | `validate_entity_and_fy` |
| REQ-LLPC-TEN-003 | The schema must prevent a child row from carrying a different tenant than its workspace. | Planned | Router-only enforcement |
| REQ-LLPC-AUD-001 | Workspace creation and changes to `workspace_status`, `form8_status`, `form11_status` must write a history event. | Built | `create_llp_compliance`, `update_llp_compliance` |
| REQ-LLPC-AUD-002 | Every history event must record the acting user and time. | Planned | No actor column; `event_at` is null for router-written events |
| REQ-LLPC-AUD-003 | Changes to readiness, partner / contribution / agreement status, due dates and checklist items must be recorded. | Planned | Not written |
| REQ-LLPC-AUD-004 | History must be append-only: not editable or deletable through any interface, and not client-forgeable. | Partial | No update / delete route; `POST …/history` accepts arbitrary events from an admin |

---

## 8. Testing and documentation requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-LLPC-TEST-001 | Model tests must cover the three tables. | Built | `backend/tests/test_llp_compliance_models.py` (3 tests) |
| REQ-LLPC-TEST-002 | Handler tests must cover the summary list and form-status history. | Built | `backend/tests/test_meetings_registers_llp.py` (2 LLP compliance tests) |
| REQ-LLPC-TEST-003 | API tests must cover every route, including 400 / 403 / 404 / 409 paths. | Planned | No HTTP-level test |
| REQ-LLPC-TEST-004 | Tenant-isolation tests must prove cross-tenant reads and writes fail. | Partial | Summary test asserts each statement is tenant-scoped; no test for other routes |
| REQ-LLPC-TEST-005 | Frontend tests must cover the three screens. | Planned | No component test; `frontend/src/app/routes.test.tsx` only checks that the two sidebar hashes resolve |
| REQ-LLPC-DOC-001 | The spec folder must contain the 12 standard documents. | Built | This folder |
| REQ-LLPC-DOC-002 | LLP domain documentation must describe the forms and map them to this module. | Built | `docs/llp/overview.md`, `annual-filing.md`, `forms.md`, `partners.md`, `contribution.md` (content not re-verified in this review) |

---

## 9. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| Backend (20) | 8 | 0 | 12 |
| Database (10) | 4 | 1 | 5 |
| API (10) | 6 | 1 | 3 |
| Frontend (10) | 3 | 7 | 0 |
| Security / tenancy / audit (12) | 5 | 1 | 6 |
| Testing / documentation (7) | 4 | 1 | 2 |

Counts are a reading aid derived from the tables above; the tables are authoritative.

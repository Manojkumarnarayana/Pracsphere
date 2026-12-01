# PR-021-filing-register — REQUIREMENTS.md

## 1. Purpose

This document lists the requirements for **PR-021 — Filing Register** of **PracROC**. Each requirement is
one testable statement with an ID of the form `REQ-FRG-<AREA>-NNN`. The status column records what a static
read of the working tree found on 2026-10-03: `Built`, `Partial` or `Planned`. No command was executed.
`Built` means the implementing code is present; it does not mean the behaviour was observed at run time.

---

## 2. Scope

PR-021 covers the permanent filing register: one record per filing attempt with its form, entity, financial
year, event, filing date, status, fees, references, resubmission tracking and history, the API that maintains
them, and the Filing Register, Filing Details and Resubmission Workspace screens. Master-plan items not yet
represented in the schema (signatory, certifying professional, attachments) are included as target
requirements. Multiple references per filing and payment tracking are PR-022; documents are PR-013; MCA
submission is PR-033.

---

## 3. Backend Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-BE-001 | The system must create a filing record for an entity with form code, form name, filing category and initial status. | Built | `create_filing` in `backend/app/api/v1/filings.py` |
| REQ-FRG-BE-002 | The system must reject an entity that is not in the calling tenant with 400. | Built | `validate_links` (`Invalid entity`) |
| REQ-FRG-BE-003 | The system must reject a financial year, annual workspace, event workspace or form instance that is not in the tenant or does not belong to the entity with 400. | Built | `validate_links` (four messages) |
| REQ-FRG-BE-004 | Filing category, form code and all status values must be stored upper-cased. | Built | `create_filing`, `update_filing`, `create_filing_history`, issue handlers |
| REQ-FRG-BE-005 | The system must store submission time, SRN, challan number, acknowledgement number, normal fee, additional fee, total fee, resubmission due date, rejection reason, portal reference and notes. | Built | columns on `FilingRecord` |
| REQ-FRG-BE-006 | The filing status must be restricted to a defined, versioned vocabulary and transitions must be validated. | Planned | free-text `String(40)`; `update_filing` sets any value |
| REQ-FRG-BE-007 | `total_fee` must equal `normal_fee + additional_fee` when all three are supplied, and fees must be non-negative. | Partial | `record_filed_form` rejects negative fees and computes `total_fee`; `update_filing` recomputes it when a fee changes; `POST /filings` and `PATCH` accept negative values |
| REQ-FRG-BE-008 | Evidence columns (`submitted_at`, `srn`, `challan_number`, `acknowledgement_number`, fees) must not be changed in place once set; corrections must be recorded as new reference or history rows. | Partial | `srn`, `challan_number`, `acknowledgement_number` write-once in `update_filing` (409) and in PR-022 `mirror_evidence_to_filing` (empty fields only); `resubmit_filing` appends; `submitted_at` and fees still mutable; application-level only |
| REQ-FRG-BE-009 | The system must record a resubmission as a new `filing_references` row and history rows, set the status to `RESUBMITTED`, and leave the original references untouched. | Built | `resubmit_filing`; `test_resubmit_appends_reference_and_history_without_overwriting_evidence` |
| REQ-FRG-BE-010 | A resubmission must be refused with 409 unless the filing is awaiting resubmission and all its issues are closed. | Built | two 409 branches in `resubmit_filing`; guard accepts any status containing `RESUBMI` or any due date |
| REQ-FRG-BE-011 | The system must track resubmission issues (ROC remarks) per filing with severity, status, resolution notes, resolved time and resolver. | Built | `FilingResubmissionIssue`; `create_resubmission_issue`, `update_resubmission_issue` |
| REQ-FRG-BE-012 | The register view must return the FY label, event type, latest reference payment / approval status and issue counts per filing. | Built | `list_filing_register`, `FilingRegisterRead` |
| REQ-FRG-BE-013 | The register must record the signatory and the certifying professional of each filing. | Planned | no columns; no link to directors, DSC or professionals |
| REQ-FRG-BE-014 | The register must link filing evidence documents (challan, acknowledgement, filed form) as immutable document versions. | Partial | filed form, receipt / challan and approval order uploaded as FILING documents (`related_reference_type = FILING`, versioned by the documents module); the link itself is not write-once |
| REQ-FRG-BE-015 | A filing record must be created automatically when a form instance or workspace is submitted, and updated from MCA status responses. | Partial | `POST /filings/record` creates the row (and a FILED instance) for forms filed outside PracROC and converts same-SRN drafts; no automatic creation on submission or MCA refresh |
| REQ-FRG-BE-016 | Statutory due dates for resubmission must come from versioned compliance rules, not manual entry. | Planned | `resubmission_due_at` is caller-supplied |
| REQ-FRG-BE-017 | Business logic must live in a service layer with typed errors; the router must only translate HTTP. | Partial | recorded-filing rules in `app/services/filings/recorded.py`; the rest is in the router |
| REQ-FRG-BE-018 | List endpoints must be paginated with a maximum page size. | Planned | no `limit` anywhere (PR-057 medium findings) |
| REQ-FRG-BE-019 | A user must be able to record a form already filed on the MCA portal (company, form, SRN, filing date, status, fees, challan / BharatKosh ID, event date, CIN and name used, approval reference and date, resubmission SRN, supersedes, notes); it is saved as filed, never as a draft. | Built | `record_filed_form`; `test_recorded_filings.py` |
| REQ-FRG-BE-020 | Recorded statuses are limited to Approved, Pending Approval, Resubmission, Rejected and Filed - status to confirm; Approved is only ever set by the user. | Built | `RECORDED_STATUSES`; `test_status_is_never_inferred_from_an_approval_date` |
| REQ-FRG-BE-021 | An unfiled draft of the same form with the same SRN must be converted into the recorded filing, not duplicated. | Built | `draft_instance_for_srn`, `live_filing_with_srn`; `DRAFT_CONVERTED_TO_FILED` history |
| REQ-FRG-BE-022 | The FY must be derived from the filing date (April–March). | Built | `financial_year_label`; `FilingRead.financial_year_label` |
| REQ-FRG-BE-023 | Filing records must not store passwords, GSTIN, PAN, TAN, Aadhaar or bank account numbers. | Built | `reject_sensitive` (422 `SENSITIVE_DATA`) on record and edit |
| REQ-FRG-BE-024 | Filings and form instances can be archived with a reason: hidden from lists, history kept, nothing deleted. | Built | `archive_filing`, `archive_instance`; `include_archived` list parameter |

---

## 4. Database Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-DB-001 | Tables `filing_register` and `filing_status_history` must exist with the columns in DATABASE.md. | Built | `backend/migrations/versions/0021_filing_register.py` |
| REQ-FRG-DB-002 | Table `filing_resubmission_issues` must exist. | Built | `0052_mca_filing_dsc_ext.py` |
| REQ-FRG-DB-003 | Every table must carry a non-null, indexed `tenant_id` with a foreign key to `tenants.id`. | Built | models and migrations |
| REQ-FRG-DB-004 | Foreign keys to entity, FY, workspaces and form instance must exist with the declared `ondelete` behaviour. | Built | `0021_filing_register.py` (CASCADE / SET NULL) |
| REQ-FRG-DB-005 | `srn` must be indexed. | Built | `ix_filing_register_srn` |
| REQ-FRG-DB-006 | `srn` must be unique per company where not null (decision 2026-10-03: per tenant + entity, live rows only). | Built | `uq_filing_register_entity_srn` on `(tenant_id, entity_id, upper(btrim(srn))) WHERE srn IS NOT NULL AND archived_at IS NULL` (`0056_recorded_filings`) |
| REQ-FRG-DB-007 | Status and category columns must be constrained to the vocabulary. | Planned | no check constraint |
| REQ-FRG-DB-008 | Filings must not be removable by cascade from entity deletion; history tables must be insert-only at the database. | Planned | `entity_id … ON DELETE CASCADE`; no privilege or trigger guard |
| REQ-FRG-DB-009 | Register and history rows must carry the acting user. | Partial | `archived_by_user_id` on archive; record / edit / archive write `security_audit_events.actor_reference`; history rows have no actor column |
| REQ-FRG-DB-010 | All foreign-key columns must be indexed. | Partial | `filing_resubmission_issues.resolved_by_user_id` has no index |
| REQ-FRG-DB-011 | Schema changes must arrive as Alembic revisions in a single linear chain. | Partial | revisions exist; nine `0052_*` files share `down_revision = 0051` and are joined by `0053_mockscreen_merge`; `alembic heads` not run (MIGRATION.md §7) |
| REQ-FRG-DB-012 | `filing_register` must store event description / date, CIN and company name used, approval reference / date, resubmission SRN, supersedes link and the record source. | Built | `0056_recorded_filings` |
| REQ-FRG-DB-013 | `filing_register` and `mca_form_instances` must carry archive columns (`archived_at`, `archived_by_user_id`, `archive_reason`). | Built | `0056_recorded_filings` |

---

## 5. API Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-API-001 | `GET /api/v1/filings` must list tenant filings filtered by `q`, `entity_id`, `financial_year_id`, `filing_category`, `status`, ordered by submission time descending. | Built | `list_filings` |
| REQ-FRG-API-002 | `POST /api/v1/filings` must return 201 with the created filing and write a `FILING_CREATED` history row. | Built | `create_filing` |
| REQ-FRG-API-003 | `GET /api/v1/filings/register` must return the joined register view with `resubmission_only` filter. | Built | `list_filing_register` |
| REQ-FRG-API-004 | `GET /api/v1/filings/{filing_id}` and `PATCH /api/v1/filings/{filing_id}` must read and update one tenant filing; a status change must write `STATUS_CHANGED`; changing a recorded SRN / challan / acknowledgement must return 409. | Built | `get_filing`, `update_filing`; `test_filing_evidence_immutability.py` |
| REQ-FRG-API-005 | `GET|POST /api/v1/filings/{filing_id}/history` must list and append history rows. | Built | `list_filing_history`, `create_filing_history` |
| REQ-FRG-API-006 | `GET|POST /api/v1/filings/{filing_id}/resubmission-issues`, `GET /api/v1/filings/resubmission-issues`, `PATCH /api/v1/filings/resubmission-issues/{issue_id}` must manage issues. | Built | four issue handlers |
| REQ-FRG-API-007 | `POST /api/v1/filings/{filing_id}/resubmit` must perform REQ-FRG-BE-009 / 010. | Built | `resubmit_filing` |
| REQ-FRG-API-008 | Errors must use the platform body `{detail, error{code,message,request_id}}`. | Built | `backend/app/core/exceptions.py` |
| REQ-FRG-API-009 | Responses must include `created_at` / `updated_at` so clients can show record time. | Planned | `FilingRead`, `FilingHistoryRead` omit them |
| REQ-FRG-API-010 | A manual history row's `from_status` must match the filing's current status or be rejected. | Planned | stored as supplied |
| REQ-FRG-API-011 | No endpoint may delete a filing, history row or issue. | Built | no `DELETE` route and no row deletion in `filings.py` |
| REQ-FRG-API-012 | Evidence documents and an export must be available (`/filings/{id}/evidence`, `/filings/export`). | Partial | evidence via `GET /documents?related_reference_type=FILING&related_reference_id=<id>`; export is the register's client-side CSV; the dedicated routes are not declared |
| REQ-FRG-API-013 | `POST /api/v1/filings/record` must return 201 with the filing, 409 `DUPLICATE_SRN` for a live duplicate SRN of the company, and 422 for an unknown status, invalid CIN or sensitive text. | Built | `record_filed_form` |
| REQ-FRG-API-014 | `POST /api/v1/filings/{id}/archive` must archive the filing and its form instance (409 when already archived); list routes must hide archived rows unless `include_archived=true`. | Built | `archive_filing`, `list_filings`, `list_filing_register` |

---

## 6. Frontend Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-FE-001 | `#filings` must render the Filing Register with summary cards, search, status filter and a table linking to filing details. | Built | `FilingRegisterPage.tsx` on `listFilingRegister`: five cards, Company / Form / FY / Status filters, search, table with form link |
| REQ-FRG-FE-002 | `#filings/<id>` must render the filing's details and its status history. | Built | `FilingDetailsPage.tsx`: all recorded fields, notes, supersedes link, attachments, change history |
| REQ-FRG-FE-003 | `#filings/resubmissions` must render the Resubmission Workspace (issues, due date, timeline, actions of mock 6.7). | Partial | `ResubmissionWorkspacePage.tsx`: list, issues, add issue, status select, timeline, "Mark Resubmitted"; no severity / type filters, validate or send-for-review |
| REQ-FRG-FE-004 | The register must show company name, CIN, FY / event, filing date, SRN, status, fees, signatory, professional, acknowledgement and per-row actions (mock 6.4). | Partial | all columns except signatory and professional; SRN and form links only, no download / attachment / audit actions |
| REQ-FRG-FE-005 | Screens must show loading, empty and error states through the shared `QueryState` primitive. | Built | register, details and workspace use `QueryState` |
| REQ-FRG-FE-006 | Screens must use `useTenantQuery` so data is keyed by tenant and refetched on tenant switch. | Built | register, details and workspace |
| REQ-FRG-FE-007 | Screens must use the design-system primitives (`Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar`) per `DESIGN.md`. | Partial | register on primitives; workspace hand-builds its filter bar; details uses `Page` with raw antd `Card`, `Descriptions`, `Tag` |
| REQ-FRG-FE-008 | Admin users must be able to create and edit a filing, add history notes, manage issues and record a resubmission from the UI. | Partial | Record Filed Form and Edit (filed forms), Archive, issues and resubmit; no form for workflow filings or history notes |
| REQ-FRG-FE-009 | Dates and amounts must be formatted with `frontend/src/utils/format.ts`. | Built | register, details and workspace use `formatDate` / `formatINR` |
| REQ-FRG-FE-010 | Sidebar must expose "Filed Forms Register" and "Resubmissions" under MCA / ROC. | Built | `frontend/src/app/navigation.ts` |
| REQ-FRG-FE-011 | "Record Filed Form" must be available on the register and next to "Prepare" in the Form Library; SRN duplicates are shown inline; typed DD/MM/YYYY dates save and Enter in a date field never submits. | Built | `RecordFilingModal.tsx` (`DateInput`, `preventEnterSubmitFromWidgets`); live browser check 2026-10-03 |
| REQ-FRG-FE-012 | Register cards (Total Filed, Approved, Pending Approval, Resubmission, Rejected) and "Filing Volume by Form" must count recorded filings; CIN and company name used must be shown when they differ from the current master. | Built | `FilingRegisterPage.tsx`, `utils/filingStatus.ts` |
| REQ-FRG-FE-013 | A company's Filings tab and activity timeline must show its filings. | Built | `EntityDetailsPage.tsx` (`#filings?entity=<id>`; undated filings placed on their event date) |
| REQ-FRG-FE-014 | Filings and form instances must offer "Archive" with confirmation. | Built | `FilingDetailsPage.tsx`, `FormLibraryPage.tsx` |

---

## 7. Security Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-SEC-001 | Every route must require a valid Bearer token and a resolvable `X-Tenant-ID`. | Built | `Depends(get_tenant_context)` on all handlers |
| REQ-FRG-SEC-002 | Mutations must require an administrative role. | Built | `require_admin` (`owner`, `admin`, `superuser`) |
| REQ-FRG-SEC-003 | Authorization must use permission codes with preparer / reviewer separation and maker-checker for submission and approval. | Planned | no permission codes; no review step |
| REQ-FRG-SEC-004 | Actor fields must come from the session, never from the body. | Built | `resolved_by_user_id = context.user.id`; no actor field accepted in any schema |
| REQ-FRG-SEC-005 | Free-text notes must not be exposed outside the tenant. | Built | all reads tenant-scoped |

---

## 8. Audit Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-AUD-001 | Creation, status change, resubmission and issue events must write a history row. | Built | six `event_type` values written by the router (incl. `EVIDENCE_RECORDED`) |
| REQ-FRG-AUD-002 | Every change to an evidence column must write a history row with old and new values. | Partial | `update_filing` writes one row listing every changed field (`Label: old -> new`) plus an audit event; SRN / challan / ack stay write-once; evidence mirrored from PR-022 writes a row only on the reference |
| REQ-FRG-AUD-003 | History rows must record the acting user and the server time separately from the business time. | Partial | `created_at` is the server time; `event_at` is business time; actor only in `security_audit_events` for record / edit / archive |
| REQ-FRG-AUD-004 | History rows must be immutable. | Partial | no API path updates or deletes them; cascade and direct SQL can |
| REQ-FRG-AUD-005 | Filing events must be emitted to the central audit log. | Planned | `backend/app/audit/*` placeholders |

---

## 9. Tenancy Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-TEN-001 | Every query must filter on `tenant_id = context.tenant.id`. | Built | all `select()` calls in `filings.py` |
| REQ-FRG-TEN-002 | A filing or issue of another tenant must answer 404 for read and write. | Built | `get_filing_or_404`; issue lookup |
| REQ-FRG-TEN-003 | Linked rows (entity, FY, workspaces, form instance) must be validated inside the tenant. | Built | `validate_links` |
| REQ-FRG-TEN-004 | Frontend queries must be keyed by tenant. | Partial | register, workspace and dashboards via `useTenantQuery`; `FilingDetailsPage` not |

---

## 10. Test Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-TEST-001 | Model tests must exist for both 0021 models. | Built | `backend/tests/test_filing_register_models.py` |
| REQ-FRG-TEST-002 | Unit tests must cover the register view and the resubmit guards. | Built | six tests in `backend/tests/test_mca_slice_endpoints.py` |
| REQ-FRG-TEST-003 | HTTP tests must cover every route, every 400 / 403 / 404 / 409 branch and tenant isolation. | Planned | none |
| REQ-FRG-TEST-004 | Tests must prove evidence immutability. | Partial | five function-level tests in `backend/tests/test_filing_evidence_immutability.py`; no HTTP or database-level test |
| REQ-FRG-TEST-005 | Frontend unit and e2e tests must cover the three screens. | Planned | none |

---

## 11. Documentation Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-DOC-001 | The spec folder must hold the twelve standard documents. | Built | this folder |
| REQ-FRG-DOC-002 | `docs/mca/filing-status.md` and `docs/mca/srn.md` must describe the lifecycle this register stores. | Partial | both files have content on 2026-10-03; not cross-checked against this spec |
| REQ-FRG-DOC-003 | The PR-053 audit expectation (`filing_register.py`) must be reconciled with the real module name and documented. | Built | `scripts/audit/integration_e2e_audit.py` lists `filings.py`; committed PR-053 / PR-060 reports carry no such finding; history in SPEC.md §12.1 |

---

## 12. Traceability Summary

| Area | Built | Partial | Planned |
| --- | --- | --- | --- |
| Backend (18) | 9 | 1 | 8 |
| Database (11) | 5 | 2 | 4 |
| API (12) | 9 | 0 | 3 |
| Frontend (10) | 2 | 8 | 0 |
| Security (5) | 4 | 0 | 1 |
| Audit (5) | 1 | 3 | 1 |
| Tenancy (4) | 3 | 1 | 0 |
| Test (5) | 2 | 1 | 2 |
| Documentation (3) | 2 | 1 | 0 |

# Annual filing (companies)

This document explains the annual compliance cycle of an Indian company under the Companies Act, 2013 — financial year, approval and audit of accounts, the annual general meeting (AGM), and the ROC filings that follow (AOC-4 / AOC-4 XBRL, MGT-7 / MGT-7A, ADT-1) with the adjacent yearly returns (DIR-3 KYC, DPT-3, MSME-1) — and maps each step to the PracROC module that records it. It is written for an engineer new to Indian corporate compliance who needs to understand what the annual-filing workspace (PR-019) is tracking and how it depends on financial years (PR-012), XBRL (PR-030) and financial statements (PR-031). LLP annual filing is covered separately in [`../llp/annual-filing.md`](../llp/annual-filing.md).

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

## The cycle in one picture

```text
 FY start ─────────────────────────── FY end (31 Mar) ──────────────────────────────► next FY
                                         │
   books of account (s.128)              │  close books, prepare financial statements (s.129, Schedule III)
                                         │  statutory audit → auditor's report (s.143)
                                         │  Board meeting: approve FS + Board's report (s.134)
                                         │  notice of AGM (21 clear days, s.101) + FS circulated (s.136)
                                         ▼
                                       AGM (s.96) — adopt FS, declare dividend, appoint/confirm auditor, regularise directors
                                         │
            ┌────────────────────────────┼─────────────────────────────┐
            ▼                            ▼                             ▼
   ADT-1 (auditor appointed      AOC-4 / AOC-4 XBRL / AOC-4 CFS     MGT-7 or MGT-7A
   at this AGM) — 15 days        (s.137) — 30 days from AGM          (s.92) — 60 days from AGM
                                         │
                                         ▼
                             SRN / challan / acknowledgement → filing register → permanent history
```

Standalone yearly returns that are not tied to the AGM date: DIR-3 KYC (per DIN holder), DPT-3 (deposits / exempted deposits), MSME-1 (half-yearly), and for public companies MGT-14 for the Board resolution approving the financial statements.

## Steps and dependencies

| # | Step | Governing provision (orientation) | Typical timing | Depends on |
| --- | --- | --- | --- | --- |
| 1 | Financial year | s.2(41): 1 April – 31 March; a company incorporated on or after 1 January may close its first FY on 31 March of the following year; other year-ends need tribunal / Central Government approval | fixed | entity master |
| 2 | Books and financial statements | s.128 books of account; s.129 and Schedule III financial statements (balance sheet, statement of profit and loss, cash-flow statement where applicable, notes); consolidated FS where the company has subsidiaries | after FY end | step 1 |
| 3 | Statutory audit | s.139 auditor in office; s.143 auditor's report; CARO where applicable | before Board approval | auditor appointed (see [`auditor-events.md`](auditor-events.md)) |
| 4 | Board approval | s.134: Board approves and signs FS and the Board's report (directors' report); s.179(3)(g); public companies also file MGT-14 for this resolution within 30 days (private companies are exempted by notification) | before AGM notice | steps 2–3, board meeting (PR-024) |
| 5 | AGM | s.96: first AGM within 9 months of the first FY end; later AGMs within 6 months of FY end and not more than 15 months after the previous AGM; the Registrar may extend a non-first AGM by up to 3 months on application; OPC is exempt; s.101 notice of 21 clear days (shorter with consent); s.136 FS sent with the notice | usually by 30 September | step 4 |
| 6 | AOC-4 | s.137 and Companies (Accounts) Rules, 2014 rule 12: FS adopted at the AGM filed within 30 days of the AGM; if the AGM did not adopt them, unadopted FS within 30 days and adopted FS within 30 days of the adjourned AGM; if no AGM was held, within 30 days of the last date on which it should have been held, with reasons. Variants: AOC-4 XBRL (classes covered by the Companies (Filing of Documents and Forms in XBRL) Rules, 2015 — listed companies and their Indian subsidiaries, companies above prescribed paid-up capital / turnover thresholds, companies preparing Ind AS statements), AOC-4 CFS (consolidated), AOC-4 NBFC (Ind AS NBFCs); CSR-2 is an addendum for companies covered by s.135 | AGM + 30 days | steps 2–5, XBRL instance where applicable (PR-030) |
| 7 | MGT-7 / MGT-7A | s.92 and Companies (Management and Administration) Rules, 2014: annual return made up to the FY end, filed within 60 days of the AGM (or of the date by which it should have been held); MGT-7A for OPCs and small companies; MGT-8 certification by a company secretary in practice for listed companies and companies above prescribed capital / turnover thresholds; signed by a director and the company secretary (or a PCS where there is no CS) | AGM + 60 days | step 5, registers of members / directors / charges current (PR-026, PR-010, PR-009) |
| 8 | ADT-1 | s.139(1) and Companies (Audit and Auditors) Rules, 2014 rule 4(2): notice of the auditor's appointment to the Registrar within 15 days of the meeting; only when an auditor is appointed or re-appointed at this AGM (a five-year term does not need a yearly ADT-1) | AGM + 15 days | step 5 |
| 9 | Additional fees | s.403 and the Companies (Registration Offices and Fees) Rules, 2014: AOC-4 and MGT-7 filed late attract a per-day additional fee with no upper limit on the number of days (currently stated as INR 100 per day; verify) | after due date | — |

Orientation items usually tracked in the same annual plan:

- **DIR-3 KYC** — Companies (Appointment and Qualification of Directors) Rules, 2014 rule 12A: every DIN holder files DIR-3 KYC (or the DIR-3 KYC web confirmation when nothing changed) by 30 September for the previous FY; failure deactivates the DIN and a fixed fee applies for reactivation. Tracked per person, not per company; see [`director-events.md`](director-events.md).
- **DPT-3** — Companies (Acceptance of Deposits) Rules, 2014 rule 16 / 16A: yearly return of deposits and of receipts that are not treated as deposits, by 30 June for the FY ended 31 March, with the auditor's certificate where required.
- **MSME-1** — half-yearly return under the s.405 order of January 2019 of amounts outstanding to micro and small enterprises beyond 45 days: by 30 April (October–March) and 31 October (April–September).
- **Dividend** — s.123 declaration at the AGM, payment within 30 days (s.127), unpaid dividend account within 7 days thereafter (s.124), IEPF-1 / IEPF-2 later; recorded as resolutions and compliance items rather than a dedicated module.

## How PracROC models this

### Financial year (PR-012)

- Table `entity_financial_years` (`backend/app/models/entity_financial_year.py`): `fy_label`, `start_date`, `end_date`, `is_current`, `status` (default `"OPEN"`), `prior_financial_year_id`, `agm_due_date`, `annual_filing_due_date`; unique `uq_entity_financial_years_tenant_entity_label`. The two due-date columns are entered by the caller — nothing derives them from the FY end (platform rule 2 requires a rule to do that; see [`../architecture/compliance-engine.md`](../architecture/compliance-engine.md)).
- Table `entity_financial_year_settings`: `start_month` (4), `start_day` (1), `end_month` (3), `end_day` (31), `auto_create_workspace` (true). `auto_create_workspace` is stored by `PUT /api/v1/entities/{entity_id}/financial-year-settings` (`backend/app/api/v1/entities.py`) but no code reads it: workspaces are never created automatically.
- Table `financial_year_readiness` (one row per FY, created by `create_financial_year`): `agm_status`, `financial_statements_status`, `auditor_report_status`, `directors_report_status`, `aoc4_status`, `mgt7_status` (all default `"NOT_STARTED"`), `mgt7a_status`, `xbrl_status` (default `"NOT_APPLICABLE"`), `overall_status`.
- Router `backend/app/api/v1/financial_years.py`: `GET /api/v1/financial-years`, `GET|POST /api/v1/entities/{entity_id}/financial-years`, `GET|PATCH /api/v1/financial-years/{financial_year_id}`, `GET|PUT /api/v1/financial-years/{financial_year_id}/readiness`. Creating a FY with `is_current=true` clears `is_current` on the entity's other years.
- Pages: `#entities/<id>/financial-years` → `frontend/src/pages/financial-years/FinancialYearsPage.tsx` and `#financial-years/<id>` → `FinancialYearWorkspacePage.tsx`, both wired through `frontend/src/api/financialYears.ts`.

### Annual filing workspace (PR-019)

- Table `annual_filing_workspaces` (`backend/app/models/annual_filing_workspace.py`), unique per `(tenant_id, entity_id, financial_year_id)` (`uq_annual_filing_workspace_tenant_entity_fy`). Status columns, all `String(40)` and upper-cased but not validated against an enum: `workspace_status` (`"NOT_STARTED"`), `readiness_status` (`"NOT_READY"`), `agm_status`, `financial_statements_status`, `auditor_report_status`, `directors_report_status`, `aoc4_status`, `mgt7_status` (`"NOT_STARTED"`), `mgt7a_status`, `xbrl_status` (`"NOT_APPLICABLE"`), plus `xbrl_applicable` (bool) and `notes`. The readiness statuses duplicate `financial_year_readiness`; nothing synchronises the two tables.
- Table `annual_filing_checklist_items`: `code`, `title`, `category`, `sort_order`, `required`, `completed`, `status` (`"PENDING"`), `related_reference_type/_id`. `create_annual_filing` seeds seven items: `AGM`, `FIN_STMTS`, `AUDITOR_REPORT`, `DIRECTORS_REPORT`, `AOC4`, `MGT7` ("Prepare MGT-7 or MGT-7A"), `FINAL_REVIEW`. The seed list is hard-coded in `backend/app/api/v1/annual_filings.py`, not driven by compliance rules or the entity's class (an OPC gets the same AGM item as a public company).
- Table `annual_filing_history`: `event_type`, `from_status`, `to_status`, `event_at`, `user_id`, `notes`. Written automatically with `WORKSPACE_CREATED` on create and `WORKSPACE_STATUS_CHANGED` when `workspace_status` changes; changes to the other nine status columns are not historised unless the client posts a history row.
- Router (`tags=["annual-filings"]`, prefix `/api/v1`): `GET /annual-filings` (filters `entity_id`, `financial_year_id`, `status`), `GET /annual-filings/tracking` (FY label and checklist progress), `POST /annual-filings` (409 when the entity/FY already has a workspace), `GET|PATCH /annual-filings/{workspace_id}`, `GET|POST /annual-filings/{workspace_id}/checklist`, `PATCH /annual-filings/{workspace_id}/checklist/{item_id}`, `GET|POST /annual-filings/{workspace_id}/history`. Writes require the local `require_admin` (`membership_role` in `{owner, admin, superuser}`); reads need tenant membership (`X-Tenant-ID`).
- Frontend: `#annual-filings` → `frontend/src/pages/annual-filing/AnnualFilingDashboardPage.tsx` and `#annual-filings/<id>` → `AnnualFilingWorkspacePage.tsx`, both wired through `frontend/src/api/annualFilings.ts`. The dashboard lists workspaces from `listAnnualFilingTracking` and has a create form that calls `createAnnualFiling` (entity, financial year, `xbrl_applicable`, notes) and then navigates to the new workspace. The workspace page is read-only: it shows the status columns, checklist and history. The client exports `updateAnnualFiling` and `updateAnnualFilingChecklistItem` but no page calls them. Mock screen: `specs/mockscreens/06-mca-roc/6.2 annual-filing-dashboard.png` (prompt `specs/mockscreens/prompts/06-mca-roc/annual-filing-dashboard.md`).
- Migration `0019_annual_filing.py` (`down_revision = "0018_validation_engine"`); model tests `backend/tests/test_annual_filing_models.py`.

### Financial statements (PR-031) and XBRL (PR-030)

- `financial_statements` (`statement_type`, `period_start/_end`, `status` `"DRAFT"`, `review_status` / `approval_status` `"PENDING"`, `audit_status` `"NOT_AUDITED"`, `auditor_reference`, `document_reference`) and `financial_statement_lines` (`line_code`, `line_label`, `line_group`, `current_value`, `comparative_value`, `xbrl_fact_reference`). Router `backend/app/api/v1/financial_statements.py` includes an import preview/confirm pair (`POST /financial-statements/import/preview|confirm`, logic in `backend/app/services/financials/statement_import.py`) and a line catalogue (`services/financials/line_catalogue.py`). `#financial-statements`, `#financial-statements/<id>` (`FinancialStatementDetailsPage.tsx`) and `#financial-statements/import` (`FinancialImportPage.tsx`, calling `previewFinancialImport` and the line catalogue) are wired.
- `xbrl_workspaces` (per entity + FY: `applicable`, `taxonomy_name/_version`, `workspace_status` `"NOT_STARTED"`, `mapping_status`, `validation_status` / `prescutiny_status` `"NOT_RUN"`, `instance_document_reference`, `xml_reference`), `xbrl_fact_mappings` (`mapping_status` `"UNMAPPED"`, `mapping_source`, `reviewed_at`), `xbrl_validation_runs`. Router `backend/app/api/v1/xbrl.py` has `POST /xbrl/{workspace_id}/validate` backed by `backend/app/services/xbrl/validation.py`; there is no instance-document or XML generation. `#xbrl`, `#xbrl/<id>` (`XbrlWorkspacePage.tsx`), `#xbrl/mapping` / `#xbrl/<id>/mapping` (`XbrlMappingPage.tsx`) and `#xbrl/validation` / `#xbrl/<id>/validation` (`XbrlValidationPage.tsx`) are wired through `frontend/src/api/xbrl.ts`. See [`../xbrl/filing-workflow.md`](../xbrl/filing-workflow.md).
- The annual workspace's `xbrl_applicable` / `xbrl_status` and `financial_statements_status` are free-standing flags; no code sets them from the XBRL or financial-statement modules.

### Filing evidence (PR-021 / PR-022)

The filing register row (`filing_register`, `backend/app/models/filing_record.py`) carries `annual_filing_workspace_id`, `form_code`, `filing_status` (`"DRAFT"`), `srn`, `challan_number`, `acknowledgement_number`, fees and `resubmission_due_at`. `PATCH /api/v1/filings/{filing_id}` rejects any change to an already-recorded `srn`, `challan_number` or `acknowledgement_number` with 409 (`EVIDENCE_FIELDS` in `backend/app/api/v1/filings.py`); later submissions are added as `filing_references` rows. This is the as-built implementation of platform rule 6. Nothing links a workspace checklist item (`AOC4`, `MGT7`) to the filing row automatically; `related_reference_type/_id` on the checklist item is free text.

### Meetings and resolutions (PR-024 / PR-025)

AGM and Board approval are recorded in `meetings` (`meeting_type`, `meeting_status` `"SCHEDULED"`, `quorum_status` `"PENDING"`, `notice_date`) and `resolutions` (`resolution_type`, `resolution_class`, `result` `"PENDING"`, `filing_required`, `form_code`). The annual workspace's `agm_status` is not derived from a meeting row. `#meetings`, `#meetings/<id>` (`MeetingDetailsPage.tsx`), `#meetings/agm` and `#meetings/board` are wired (the last two render the shared `MeetingRegister` component filtered to `AGM` / `BOARD` over `listMeetingSummaries`).

### Compliance items (PR-014)

AOC-4, MGT-7, ADT-1, DPT-3, MSME-1 and DIR-3 KYC due dates are expected to arrive as `compliance_items` generated from `compliance_rules` (`form_code`, `frequency`, `due_date_basis`, `due_offset_days`). As built, items are created one at a time through `POST /api/v1/compliance/items`; no evaluator exists, and no rule file for the annual cycle exists under `compliance-rules/annual-filing/` (only `.gitkeep`).

## Gaps

1. **No due-date derivation.** `agm_due_date`, `annual_filing_due_date`, `filing_due_date` and compliance-item due dates are all typed in by users. The target is a versioned rule per form (AOC-4 = AGM + 30 days, MGT-7 = AGM + 60 days, ADT-1 = meeting + 15 days, extensions and AGM-not-held branches) evaluated by `backend/app/compliance/` (placeholder package).
2. **No applicability logic.** MGT-7A vs MGT-7, AOC-4 XBRL vs AOC-4, CSR-2, MGT-8 certification and MGT-14 for the Board approval depend on company class, listing status, capital and turnover held in `entities` / `company_profiles` (`is_opc`, `is_small_company`, `listing_status`). The workspace seeds the same checklist for every entity and leaves `mgt7a_status` / `xbrl_status` for the user to set.
3. **Status values are free text.** Ten `String(40)` columns are upper-cased but never validated; the dashboard treats a status as done by string match against a hard-coded set (`FILED`, `APPROVED`, `COMPLETED`, `NOT_APPLICABLE`). A documented enum (or a lookup table) and a transition check are not built.
4. **Readiness is duplicated.** `financial_year_readiness` and `annual_filing_workspaces` carry the same eight status columns with no synchronisation; the FY page and the annual-filing page can disagree.
5. **No automatic linkage across modules.** Workspace ↔ meeting (AGM date), workspace ↔ `financial_statements` (approval / audit status), workspace ↔ `xbrl_workspaces`, checklist item ↔ `filing_register` row, filing row ↔ statutory register updates: every link is a free-text `related_reference_*` pair or absent. `auto_create_workspace` is stored and ignored.
6. **Mostly read-only UI.** The dashboard can create a workspace, but no page can change a status or tick a checklist item; the mock screen's summary cards, filters and actions are not implemented. Partial history: only `workspace_status` transitions are recorded automatically.
7. **No form preparation or MCA submission.** `form-definitions/company/{AOC-4,MGT-7,MGT-7A,ADT-1,DPT-3}/definition.json` are empty `{}`; `mca_form_instances` can be created but nothing renders a form or files it; `backend/app/integrations/mca/*` are placeholders. SRN and challan values are entered manually in the filing register.
8. **No maker-checker.** `FINAL_REVIEW` is a checklist item; there is no approval record tying a reviewer to the AOC-4 / MGT-7 content (platform rule 10).

## Related

- Specs: [`../../specs/PR-019-annual-filing/README.md`](../../specs/PR-019-annual-filing/README.md), [`../../specs/PR-012-financial-year/README.md`](../../specs/PR-012-financial-year/README.md), [`../../specs/PR-030-xbrl/README.md`](../../specs/PR-030-xbrl/README.md), [`../../specs/PR-031-financial-statements/README.md`](../../specs/PR-031-financial-statements/README.md), [`../../specs/PR-014-compliance-engine/README.md`](../../specs/PR-014-compliance-engine/README.md), [`../../specs/PR-021-filing-register/README.md`](../../specs/PR-021-filing-register/README.md), [`../../specs/PR-022-srn-challan-ack/README.md`](../../specs/PR-022-srn-challan-ack/README.md), [`../../specs/PR-024-meetings/README.md`](../../specs/PR-024-meetings/README.md)
- Sibling docs: [`event-based-filing.md`](event-based-filing.md), [`auditor-events.md`](auditor-events.md), [`director-events.md`](director-events.md), [`../llp/annual-filing.md`](../llp/annual-filing.md), [`../xbrl/filing-workflow.md`](../xbrl/filing-workflow.md), [`../mca/forms.md`](../mca/forms.md), [`../mca/srn.md`](../mca/srn.md), [`../architecture/compliance-engine.md`](../architecture/compliance-engine.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

# PR-031-financial-statements — REQUIREMENTS.md

## 1. Purpose

Testable requirements for the Financial Statements module, each with its build status as of the 2026-10-03 static review and the evidence path. Module code `FST`. Status values: `Built`, `Partial`, `Planned`.

---

## 2. Scope

Statement headers, lines, history, line catalogue, Excel / CSV import, prior-year comparison, summary, statuses, API, screens, migration, tests. Excluded: ledger features, XBRL generation (PR-030), fixed assets (PR-032), AOC-4 preparation (PR-019).

---

## 3. Backend — `REQ-FST-BE-*`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-FST-BE-001 | A statement must be unique per tenant, entity, financial year and statement type; a duplicate create must return 409. | Built | `uq_financial_statement_tenant_entity_fy_type`; `create_financial_statement` catches `IntegrityError` → 409 |
| REQ-FST-BE-002 | Creating or re-linking a statement must verify that the entity, the financial year (of that entity) and the XBRL workspace (of that entity and year) belong to the caller's tenant, returning 400 otherwise. | Built | `validate_links` in `backend/app/api/v1/financial_statements.py` |
| REQ-FST-BE-003 | `statement_type`, `status`, `review_status`, `approval_status`, `audit_status`, line `currency` and line `status` must be normalised to upper case on write. | Built | `create_financial_statement`, `update_financial_statement`, `create_statement_line`, `update_statement_line` |
| REQ-FST-BE-004 | A standard line catalogue must name every line the product understands, with code, label, statement type, section, group, total flag and aliases, and must be served by the API. | Partial | `line_catalogue.py` (47 lines, 3 types); `GET /financial-statements/line-catalogue`. Not versioned; no Changes in Equity / Notes |
| REQ-FST-BE-005 | The catalogue must be a versioned definition with an effective period, so a financial year can be read against the layout in force. | Planned | No table or version field |
| REQ-FST-BE-006 | Import must read `.xlsx` / `.xlsm` and `.csv`, enforce size / sheet / row / column limits and reject unreadable files with 400. | Built | `read_workbook`, `_read_xlsx`, `_read_csv`, `MAX_*` constants; `parse_upload` → 400 |
| REQ-FST-BE-007 | Import must detect label, note, current and comparative columns from a header row or from the data, and allow the user to override them. | Built | `detect_columns`, `ColumnMap`, `ImportColumns` |
| REQ-FST-BE-008 | Import must map each row to a catalogue line by label or alias within the detected statement type, and allow per-row overrides including clearing a mapping. | Built | `match_label`, `overrides` in `parse_sheet` |
| REQ-FST-BE-009 | Import must flag amount format errors, missing current amounts, duplicate labels, unmapped accounts and a balance-sheet total mismatch. | Built | `parse_sheet`, `_check_totals` |
| REQ-FST-BE-010 | Import must validate sub-total arithmetic (for example total income = revenue + other income) and the comparative column. | Planned | Only `TOTAL_ASSETS` vs `TOTAL_EQUITY_AND_LIABILITIES`, current column |
| REQ-FST-BE-011 | Preview must store nothing; confirm must re-parse the same file with the same options on the server. | Built | `preview_statement_import` has no `db` dependency; `confirm_statement_import` calls `parse_upload` again |
| REQ-FST-BE-012 | Confirm must skip rows with errors, optionally skip unmapped rows, and set the statement to `REVIEW_REQUIRED` when anything was skipped or imported unmapped, else `IMPORTED`. | Built | `confirm_statement_import` |
| REQ-FST-BE-013 | Confirm must refuse to touch a statement that is approved, audited or outside `REIMPORTABLE_STATUSES`, and must refuse to replace existing lines unless asked. | Built | 409 branches in `confirm_statement_import` |
| REQ-FST-BE-014 | Each imported line must record provenance (`source_reference_type="IMPORT"`, `source_reference_id="<sheet>!<row>"`). | Built | `confirm_statement_import` |
| REQ-FST-BE-015 | The uploaded workbook must be retained as immutable evidence and referenced from the statement. | Planned | Not stored; only the file name in history |
| REQ-FST-BE-016 | The summary must compute key figures, five ratios, a year-on-year trend, asset mix and cash-flow items from catalogue-coded lines, returning `null` where inputs are missing. | Built | `summary.py`, `get_financial_summary` |
| REQ-FST-BE-017 | Prior-year figures must come from the statement's comparative column, falling back to the prior financial year's statements. | Built | `get_financial_summary` (`prior_financial_year_id`) |
| REQ-FST-BE-018 | The summary must consider only statements in an agreed status (for example approved) or state which status it used. | Planned | Status ignored |
| REQ-FST-BE-019 | A statement must carry a rounding unit (absolute / thousands / lakhs / crores) applied consistently to lines, summary and export. | Planned | No field |
| REQ-FST-BE-020 | Status changes must follow defined transitions; approval must be by a different user than the last importer / editor and must record who and when. | Planned | Free-text statuses, no transition or actor |
| REQ-FST-BE-021 | Lines of an approved or audited statement must not be added or edited through the line routes. | Planned | `create_statement_line`, `update_statement_line` do not check the parent status |
| REQ-FST-BE-022 | Notes to accounts and schedules must be stored as structured records linked to statement lines. | Planned | Only `note_reference` text |
| REQ-FST-BE-023 | A statement (lines, current and comparative) must be exportable to Excel. | Planned | No endpoint |
| REQ-FST-BE-024 | Unexpected `IntegrityError` on confirm (concurrent create of the same statement) must map to 409, not 500. | Planned | Only `create_financial_statement` catches it |

---

## 4. Database — `REQ-FST-DB-*`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-FST-DB-001 | Tables `financial_statements`, `financial_statement_lines`, `financial_statement_history` must be created by an Alembic migration in the linear chain. | Built | `backend/migrations/versions/0031_financial_statements.py` (`0030_xbrl` → `0031` → `0032_fixed_assets`) |
| REQ-FST-DB-002 | Amounts must be stored as exact decimals, not floats. | Built | `Numeric(20, 4)` for `current_value`, `comparative_value` |
| REQ-FST-DB-003 | Every table must carry an indexed `tenant_id` with `ondelete="CASCADE"` to `tenants`. | Built | models and migration indexes `ix_financial_statement*_tenant_id` |
| REQ-FST-DB-004 | Lines and history must cascade on statement delete; the XBRL link must null on workspace delete. | Built | FKs in migration |
| REQ-FST-DB-005 | Status columns must be constrained to known values. | Planned | `String(40)` free text |
| REQ-FST-DB-006 | A line code must be unique within a statement. | Planned | No constraint |
| REQ-FST-DB-007 | History must record the acting user. | Planned | No `actor_user_id` column |

---

## 5. API — `REQ-FST-API-*`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-FST-API-001 | Routes must be served under `/api/v1` and require `Authorization: Bearer` and `X-Tenant-ID`. | Built | `backend/app/api/router.py`, `get_tenant_context` |
| REQ-FST-API-002 | List statements with filters `entity_id`, `financial_year_id`, `statement_type`, `status`. | Built | `list_financial_statements` |
| REQ-FST-API-003 | Create / read / update statement; list / create lines; update line; list / create history. | Built | eight CRUD routes (API.md routes 2 and 8–14) |
| REQ-FST-API-004 | Serve the catalogue, an activity feed (bounded by `limit`) and the entity summary. | Built | `get_line_catalogue`, `list_statement_activity`, `get_financial_summary` |
| REQ-FST-API-005 | Import preview and confirm as `multipart/form-data` with `file` and a JSON `options` field; invalid options → 422, unreadable file → 400. | Built | `preview_statement_import`, `confirm_statement_import`, `load_options` |
| REQ-FST-API-006 | List routes must paginate. | Planned | Only `activity` has `limit` |
| REQ-FST-API-007 | Export route returning a workbook. | Planned | — |
| REQ-FST-API-008 | Error bodies must carry `detail` and `error{code,message,request_id}`. | Built | `backend/app/core/exceptions.py` (platform-wide) |

---

## 6. Frontend — `REQ-FST-FE-*`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-FST-FE-001 | Sidebar group `Financials` with Dashboard and Financial Import entries. | Built | `frontend/src/app/navigation.ts` (`key: 'financials'`) |
| REQ-FST-FE-002 | Dashboard lists statements with approval / audit / status tags and links to details. | Built | `FinancialStatementsDashboardPage.tsx` |
| REQ-FST-FE-003 | Dashboard shows KPI cards (Revenue, PAT, Net Worth, Total Assets), trend, asset-liability mix, cash-flow summary, BS / P&L summaries, ratios, import status, filing linkage and activity, with FY / entity / statement filters. | Partial | Built except filing linkage (no backend relation) |
| REQ-FST-FE-004 | Details screen shows header, lines and history. | Built | `FinancialStatementDetailsPage.tsx` (read-only) |
| REQ-FST-FE-005 | Financial Import screen: upload, sheet selector, detected headers, mapping grid with overrides, issues, summary cards, confirm with options. | Built | `FinancialImportPage.tsx` |
| REQ-FST-FE-006 | Entity and FY must be shown by name / label, not UUID. | Partial | Dashboard and import show names; the details page still shows raw ids |
| REQ-FST-FE-007 | Loading, empty and error states on every async screen; shared `ui` primitives per `DESIGN.md`. | Partial | Dashboard and import use `QueryState` and shared primitives; details has a loading text only |
| REQ-FST-FE-008 | API client covers every route the screens need. | Partial | Reads, summary, activity, catalogue, import preview / confirm; no statement or line writes |

---

## 7. Security, audit, tenancy — `REQ-FST-SEC/AUD/TEN-*`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-FST-SEC-001 | Mutations and both import routes require `owner` / `admin` / `superuser`; reads require tenant membership. | Built | `require_admin` |
| REQ-FST-SEC-002 | Authorization must use permission codes (for example `financials.read`, `financials.import`, `financials.approve`) instead of a role set. | Planned | No codes exist for this module |
| REQ-FST-SEC-003 | Upload handling must bound size and parse without executing content. | Built | `read_upload` reads at most 5 MiB + 1; XML parse only |
| REQ-FST-AUD-001 | Create, import and `status` change write a history row. | Built | `STATEMENT_CREATED`, `LINES_IMPORTED`, `STATUS_CHANGED` |
| REQ-FST-AUD-002 | Every change to any status field, any line value and any manual history post must be attributable to a user with timestamp. | Planned | No actor; other fields unrecorded |
| REQ-FST-TEN-001 | Every query filters by `context.tenant.id`; cross-tenant ids yield 404 / 400, never data. | Built | all handlers; `get_statement_or_404`, `validate_links` |

---

## 8. Tests and documentation — `REQ-FST-TEST/DOC-*`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-FST-TEST-001 | Model tests for the three tables. | Built | `backend/tests/test_financial_statement_models.py` |
| REQ-FST-TEST-002 | Parsing, mapping, override, totals, rejection, preview, confirm (incl. 409 / 400 / 403) and summary tests. | Built | `backend/tests/test_compliance_financial_import.py` (fake session, handlers called directly) |
| REQ-FST-TEST-003 | HTTP-level API tests, database-backed tenant-isolation tests, frontend tests. | Planned | None |
| REQ-FST-DOC-001 | The 12 spec documents in this folder describe target and as-built state. | Built | this folder |

---

## 9. Traceability summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| BE (24) | 13 | 1 | 10 |
| DB (7) | 4 | 0 | 3 |
| API (8) | 6 | 0 | 2 |
| FE (8) | 3 | 1 | 4 |
| SEC / AUD / TEN (6) | 4 | 0 | 2 |
| TEST / DOC (4) | 3 | 0 | 1 |

Nothing was executed in this review; `Built` means the code is present and reads as described.

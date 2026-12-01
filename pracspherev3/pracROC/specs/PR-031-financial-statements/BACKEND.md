# PR-031-financial-statements — BACKEND.md

## 1. Purpose

Backend implementation of the Financial Statements module as it exists on 2026-10-03: module layout, models, schemas, the three service modules, every router handler and helper, the rules they enforce, authorization, history recording, error handling, and the target-state pieces that are not built.

---

## 2. Module layout

```text
backend/app/
├── api/v1/financial_statements.py          # router, 14 routes, 812 lines
├── api/v1/financials.py                    # legacy one-line placeholder, not registered
├── models/financial_statement.py           # FinancialStatement
├── models/financial_statement_line.py      # FinancialStatementLine
├── models/financial_statement_history.py   # FinancialStatementHistory
├── schemas/financial_statements.py         # Pydantic request / response models
└── services/financials/
    ├── __init__.py                         # empty
    ├── line_catalogue.py                   # CATALOGUE, STATEMENT_TYPES, match_label
    ├── statement_import.py                 # workbook readers, column detection, parse_sheet
    └── summary.py                          # key_figures, build_metrics, build_ratios, …
backend/migrations/versions/0031_financial_statements.py
backend/tests/test_financial_statement_models.py
backend/tests/test_compliance_financial_import.py
```

Registration: `backend/app/api/router.py` imports `financial_statements_router` and includes it with `prefix=settings.api_prefix`; the models are imported in `backend/app/models/__init__.py`. External dependency inside the module: `parse_number` from `backend/app/services/xbrl/validation.py`. No repository, no worker, no event, no storage client.

---

## 3. Models

| Model | Table | Notable columns |
|---|---|---|
| `FinancialStatement(TimestampMixin, Base)` | `financial_statements` | `tenant_id`, `entity_id`, `financial_year_id`, `xbrl_workspace_id` (nullable, `SET NULL`), `statement_type`, `statement_name`, `period_start/_end`, `status="DRAFT"`, `review_status="PENDING"`, `approval_status="PENDING"`, `audit_status="NOT_AUDITED"`, `auditor_reference`, `document_reference`, `notes`; unique `(tenant_id, entity_id, financial_year_id, statement_type)` |
| `FinancialStatementLine` | `financial_statement_lines` | `statement_id`, `line_code`, `line_label`, `line_group`, `current_value` / `comparative_value` `Numeric(20, 4)`, `currency="INR"`, `sort_order=0`, `note_reference`, `source_reference_type/_id`, `xbrl_fact_reference`, `status="DRAFT"`, `notes` |
| `FinancialStatementHistory` | `financial_statement_history` | `statement_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type/_id`, `notes` |

No relationships are declared; handlers query by id. Column detail in [DATABASE.md](DATABASE.md).

---

## 4. Schemas (`backend/app/schemas/financial_statements.py`)

| Schema | Use |
|---|---|
| `FinancialStatementCreate` / `Update` / `Read` | routes 2, 9, 1 / 8; `Read` adds `id`, `created_at`, `updated_at` |
| `FinancialStatementLineCreate` / `Update` / `Read` | routes 11, 12, 10; `Update` excludes label, code, group, sort order |
| `FinancialStatementHistoryCreate` / `Read` | routes 14, 13 |
| `FinancialStatementActivityRead` | route 4; history + `statement_name`, `statement_type`, `entity_id`, `financial_year_id` |
| `CatalogueLineRead`, `FinancialLineCatalogue` | route 3 |
| `FinancialMetric`, `FinancialRatio(unit)`, `FinancialTrendPoint`, `FinancialMixSlice`, `FinancialCashFlowItem`, `FinancialSummary` | route 5 |
| `ImportColumns`, `ImportOptions`, `ImportConfirmOptions`, `ImportIssue`, `ImportRowRead`, `ImportSheetInfo`, `ImportSummary`, `ImportPreview`, `ImportResult` | routes 6, 7 (`options` arrives as a JSON string form field and is parsed with `model_validate_json`) |

Length limits mirror the columns (`max_length` 80 / 240 / 40 / 180 / 120 / 100 / 10). `statement_name` needs ≥ 2 characters, `line_label` ≥ 1. `ImportColumns` indexes are `ge=0`. No enum types.

---

## 5. Services

### 5.1 `line_catalogue.py`

`STATEMENT_TYPES` (3), `CatalogueLine` frozen dataclass, `CATALOGUE` tuple of 47 `_line(...)` entries with aliases, `BY_CODE` dict, `normalise_label` (strips `(a)` / `II.` / `1)` enumerators, lower-cases, `&`→`and`, drops apostrophes and punctuation), `_INDEX` normalised label / alias → lines, `match_label(label, statement_type=None)` → first candidate (optionally filtered by type). Pure, no I/O.

### 5.2 `statement_import.py`

- Limits: `MAX_FILE_BYTES` 5 MiB, `MAX_UNCOMPRESSED_BYTES` 60 MiB, `MAX_SHEETS` 30, `MAX_ROWS` 5000, `MAX_COLUMNS` 60, `HEADER_SCAN_ROWS` 25.
- `ImportFileError(ValueError)`; dataclasses `Sheet`, `ColumnMap`, `ParsedRow` (`has_error`), `ParsedSheet` (`summary()`).
- `_read_xlsx`: `zipfile` + `ElementTree`; checks total uncompressed size; reads `xl/sharedStrings.xml`, `xl/_rels/workbook.xml.rels`, `xl/workbook.xml`, each worksheet (`sheetData/row/c`; cell types `s`, `inlineStr`, plain `v`); column index from the `r` attribute; caps sheets / rows / columns. `_read_csv`: `utf-8-sig` then `latin-1`. `read_workbook(file_name, content)`: empty / oversize / extension checks, drops blank sheets.
- `detect_columns(rows)`: header-row strategy (`LABEL_HEADERS`, `NOTE_HEADERS`, remaining header cells → current, comparative) else text / number counting; raises when no label column.
- `guess_statement_type(sheet, columns)`: catalogue-match scores + sheet-name hints (`balance`, `profit` / `p and l` / `pl` / `income`, `cash`); default `BALANCE_SHEET`.
- `parse_sheet(sheet, statement_type, columns, overrides)`: headings become `line_group`; amount parsing via `parse_number`; issues (ERROR / WARNING); duplicate-label detection; overrides; `_check_totals` (Total Assets vs Total Equity and Liabilities, current column); final row status `ERROR` / `MAPPED` / `UNMAPPED`.
- `select_sheet(sheets, name)`.

### 5.3 `summary.py`

`key_figures(values)` (ten figures with fallbacks: net worth from share capital + reserves, total assets from total equity and liabilities, total liabilities = assets − net worth, EBITDA = PBT + finance costs + D&A), `FIGURE_LABELS` (7 exposed), `RATIOS` (5), `build_metrics`, `build_ratios` (`_ratio` quantizes to `0.01`, `None` when a denominator is missing or zero), `build_asset_mix` (asset-side non-total lines by group), `CASH_FLOW_CODES`, `build_cash_flow`. All `Decimal`.

---

## 6. Router (`backend/app/api/v1/financial_statements.py`)

### 6.1 Helpers

| Function | Does |
|---|---|
| `require_admin(context)` | 403 unless `membership_role ∈ {owner, admin, superuser}` |
| `get_statement_or_404(db, tenant_id, statement_id)` | select by id **and** tenant; 404 `Financial statement not found` |
| `validate_links(db, tenant_id, entity_id, financial_year_id, xbrl_workspace_id)` | entity in tenant (400 `Invalid entity`); FY in tenant and of that entity (400 `Invalid financial year`); if given, XBRL workspace in tenant, entity and FY (400 `Invalid XBRL workspace`) |
| `read_upload(file)` | reads `MAX_FILE_BYTES + 1` bytes so oversize is detected by `read_workbook`; returns `(filename or "upload", bytes)` |
| `parse_upload(file_name, content, options)` | `read_workbook` → `select_sheet` → `ColumnMap` from options → `parse_sheet`; `ImportFileError` → 400 with its message |
| `load_options(raw, model)` | `model.model_validate_json(raw or "{}")`; `ValidationError` → 422 with `errors(include_url=False, include_input=False)` |
| `REIMPORTABLE_STATUSES` | `{"DRAFT", "IMPORTED", "REVIEW_REQUIRED"}` |

### 6.2 Handlers

| Handler | Route | Behaviour |
|---|---|---|
| `list_financial_statements` | GET `/financial-statements` | tenant filter + optional `entity_id`, `financial_year_id`, `statement_type` (upper), `status` (alias of `statement_status`, upper); order `created_at` desc |
| `create_financial_statement` | POST `/financial-statements` | admin; `validate_links`; upper-case type and statuses; `flush` inside `try` → `IntegrityError` → rollback → 409; history `STATEMENT_CREATED` (`to_status`); commit |
| `get_line_catalogue` | GET `/financial-statements/line-catalogue` | serialises `STATEMENT_TYPES` and `CATALOGUE`; tenant context only |
| `list_statement_activity` | GET `/financial-statements/activity` | join history ⋈ statement, both tenant-filtered; optional `entity_id`; `limit` 1–200 (default 20); newest first |
| `get_financial_summary` | GET `/financial-statements/summary` | entity 404; loads the entity's years (by `start_date`), all statements and their lines; indexes `current` / `comparative` per year by `line_code` (only codes in `BY_CODE`); selects FY (`financial_year_id` → 400 if not the entity's; else latest year with a statement); prior figures = prior year's current values overridden by this year's comparative column; builds metrics, ratios, trend, asset mix, cash flow |
| `preview_statement_import` | POST `/financial-statements/import/preview` | admin; `load_options(ImportOptions)`; `read_upload`; `parse_upload`; returns `ImportPreview`; no `db` |
| `confirm_statement_import` | POST `/financial-statements/import/confirm` | admin; `load_options(ImportConfirmOptions)`; `validate_links` (no XBRL); parse; `importable` = no error and (mapped or `include_unmapped`); 400 if none; find statement by tenant / entity / FY / parsed type; `new_status` `REVIEW_REQUIRED` or `IMPORTED`; create statement (name from options, `STATEMENT_TYPES`, or title-cased type) or guard existing (409 when not reimportable / approved / audited; 409 when lines exist and not `replace_existing`; else `DELETE` lines); add lines in order with `IMPORT` provenance; history `LINES_IMPORTED` (`from_status`, `to_status`, `event_at=now`, `IMPORT_FILE`, file name, notes with counts and user name); commit; `ImportResult` |
| `get_financial_statement` | GET `/financial-statements/{statement_id}` | `get_statement_or_404` |
| `update_financial_statement` | PATCH `/financial-statements/{statement_id}` | admin; 404; `exclude_unset`; upper-case the four status fields; `validate_links` when a non-null `xbrl_workspace_id` is sent; `setattr` loop; history `STATUS_CHANGED` only if `status` changed; commit |
| `list_statement_lines` | GET `…/{statement_id}/lines` | 404 guard; tenant + statement filter; order `sort_order`, `line_label` |
| `create_statement_line` | POST `…/{statement_id}/lines` | admin; 404 guard; copies payload, upper-cases `currency` and `status`; commit; no history; no parent-status check |
| `update_statement_line` | PATCH `/financial-statement-lines/{line_id}` | admin; select by id + tenant → 404 `Financial statement line not found`; upper-case `currency`, `status`; `setattr`; commit; no history |
| `list_statement_history` | GET `…/{statement_id}/history` | 404 guard; tenant + statement; `created_at` desc |
| `create_statement_history` | POST `…/{statement_id}/history` | admin; 404 guard; upper-cases `event_type`, `from_status`, `to_status`; commit |

---

## 7. Validation and business rules enforced

- Cross-reference integrity (entity, FY, XBRL workspace) on create, on XBRL re-link and on import confirm.
- Uniqueness of statement per entity / FY / type (DB constraint, 409 on create; unhandled on confirm race).
- Import: file type, size, structure; column detection; mapping; amount format; duplicate labels; balance-sheet total equality; error rows never stored; unmapped rows optional.
- Re-import guard: status in `REIMPORTABLE_STATUSES`, not `APPROVED`, not `AUDITED`; explicit `replace_existing` to drop lines.
- Normalisation: upper-case for types, statuses, currency, event types.

Not enforced: status transitions, maker-checker, line edits on signed-off statements, `line_code` membership in the catalogue, `period_*` within the FY, `currency` whitelist, rounding unit, non-null status on `PATCH`.

---

## 8. Authorization as built

Reads need a valid tenant membership (or superuser). Writes and both import routes need `owner` / `admin` / `superuser` through the local `require_admin`. Neither `backend/app/core/permissions.py:require_permission` nor `backend/app/core/rbac.py:require_permission_code` is used; no permission codes are seeded for this module. PR-056 audit records the role guard as an INFO item to confirm (`docs/audits/pr056-security-auth-hardening.md`).

---

## 9. History and audit recording as built

| Event | Written by | Fields set |
|---|---|---|
| `STATEMENT_CREATED` | `create_financial_statement` | `to_status` |
| `LINES_IMPORTED` | `confirm_statement_import` | `from_status`, `to_status`, `event_at`, `related_reference_type="IMPORT_FILE"`, `related_reference_id=<file name>`, `notes` (counts, sheet, user full name) |
| `STATUS_CHANGED` | `update_financial_statement` | `from_status`, `to_status` |
| any | `create_statement_history` | whatever the admin posts |

No actor id; no rows for review / approval / audit status changes, line creation or edits, XBRL re-link or reference edits. There is no central audit-log service in the repository (`backend/app/audit/*` are placeholders).

---

## 10. Error handling

`HTTPException` for 400 / 403 / 404 / 409 / 422 as listed in [API.md](API.md); `ImportFileError` → 400; Pydantic `ValidationError` on `options` → 422. `IntegrityError` is caught only in `create_financial_statement`. Everything else falls through to `backend/app/core/exceptions.py` (500 with no detail). All error bodies carry `detail` and `error{code, message, request_id}`.

---

## 11. Target-state items not built (`Planned`)

| Item | Note |
|---|---|
| Versioned catalogue table / loader with effective dates, Changes in Equity and Notes lines | replaces Python constants |
| Export service (workbook from lines, comparison, summary) | new route |
| Notes / schedules models and routes | new tables + migration |
| Status service with transitions, actor, maker-checker; line-edit guard on approved / audited statements | plus history rows with `actor_user_id` |
| Storage of the uploaded workbook as a PR-013 document; `document_reference` becomes an FK | evidence immutability |
| Rounding unit on statement / import options; unit-aware summary | — |
| Derivation of `financial_year_readiness.financial_statements_status` and `annual_filing_workspaces.financial_statements_status` | cross-module |
| Pagination on list routes; catch `IntegrityError` on confirm | hardening |
| Repository / service split, domain events, background import for large files | architecture |

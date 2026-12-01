# PR-031-financial-statements — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-031 |
| Name | Financial Statements |
| Product | PracROC |
| Status | Partial — storage, API, import and summary built; export, notes / schedules, workflow and import UI not built |
| Priority | High (feeds XBRL and AOC-4 annual filing) |
| Type | Feature batch (backend + frontend + migration) |
| Dependencies | PR-002, PR-003, PR-006, PR-012, PR-030 upstream; PR-019, PR-030, PR-032 downstream |

---

## 2. Purpose

Hold an entity's financial statements for a financial year as structured, reviewable reporting data so that ROC and XBRL work (AOC-4, AOC-4 XBRL, MGT-7 financial fields, dashboards) reads one source of truth instead of a spreadsheet. Financial statements are stored as statement headers with ordered line items; each line carries a current and a comparative amount. This batch is not an accounting-ledger engine. It stores and manages structured reporting data for ROC / XBRL workflows.

---

## 3. Objectives

1. One statement per entity, financial year and statement type, with linkage to the XBRL workspace.
2. Lines keyed to a standard catalogue so dashboards, comparisons and XBRL mapping work by code, not by label text.
3. Import from Excel / CSV that a person reviews before anything is stored, with provenance kept per line.
4. Prior-year comparison per line and per key figure.
5. Review, approval and audit status with an append-only history.
6. Notes, schedules and export (target).

---

## 4. Scope

**In:** statement headers, lines, history; line catalogue; import preview and confirm; summary (key figures, ratios, trend, asset mix, cash flow); dashboard, details and import screens; migration `0031`; tests.

**Out:** chart of accounts, vouchers, bank reconciliation, budgets; XBRL taxonomy and instance generation (PR-030); fixed assets (PR-032); AOC-4 form preparation (PR-019); document storage of uploads (PR-013); AI extraction (PR-041).

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | As built |
|---|---|
| Financial statement | Row in `financial_statements`: `tenant_id`, `entity_id`, `financial_year_id`, optional `xbrl_workspace_id`, `statement_type`, `statement_name`, `period_start`, `period_end`, four statuses, `auditor_reference`, `document_reference`, `notes`. Unique per `(tenant_id, entity_id, financial_year_id, statement_type)`. |
| Statement line | Row in `financial_statement_lines`: `line_code` (catalogue code or null), `line_label`, `line_group`, `current_value`, `comparative_value` (`Numeric(20, 4)`), `currency` (`INR`), `sort_order`, `note_reference`, `source_reference_type` / `source_reference_id`, `xbrl_fact_reference`, `status`, `notes`. |
| History event | Row in `financial_statement_history`: `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type` / `related_reference_id`, `notes`. No actor column. |
| Catalogue line | `CatalogueLine(code, label, statement_type, section, group, is_total, aliases)` in `backend/app/services/financials/line_catalogue.py`; 47 lines. |
| Import row | `ParsedRow` in `statement_import.py` with `row_number`, `label`, `note`, raw texts, parsed values, `line_group`, `line_code`, `status`, `issues`. Never stored as such. |

### 5.2 Statement types

`STATEMENT_TYPES` in `line_catalogue.py`:

```python
BALANCE_SHEET = "BALANCE_SHEET"        # "Balance Sheet"
PROFIT_AND_LOSS = "PROFIT_AND_LOSS"    # "Statement of Profit and Loss"
CASH_FLOW = "CASH_FLOW"                # "Cash Flow Statement"
```

`financial_statements.statement_type` is free text (`String(80)`, upper-cased on create). `POST /financial-statements` accepts any value, so `CHANGES_IN_EQUITY`, `NOTES` or `OTHER` can be stored, but the importer, catalogue and summary recognise only the three above. Target: a versioned catalogue that also covers Statement of Changes in Equity and Notes to Accounts (`Planned`).

### 5.3 Status values

| Field | Default | Values written or checked by code | Rule as built |
|---|---|---|---|
| `financial_statements.status` | `DRAFT` | `DRAFT`, `IMPORTED`, `REVIEW_REQUIRED` (importer); any text via `PATCH` | `REIMPORTABLE_STATUSES = {"DRAFT", "IMPORTED", "REVIEW_REQUIRED"}` — re-import is refused outside this set |
| `financial_statements.review_status` | `PENDING` | any text | none |
| `financial_statements.approval_status` | `PENDING` | `APPROVED` checked by importer | re-import refused when `APPROVED` |
| `financial_statements.audit_status` | `NOT_AUDITED` | `AUDITED` checked by importer and by both screens | re-import refused when `AUDITED` |
| `financial_statement_lines.status` | `DRAFT` | any text | none |
| `financial_statement_history.event_type` | — | `STATEMENT_CREATED`, `LINES_IMPORTED`, `STATUS_CHANGED` written by code; any text via `POST .../history` | none |
| Import row `status` | — | `MAPPED`, `UNMAPPED`, `ERROR` | derived from issues and mapping |
| Import issue `severity` | — | `ERROR`, `WARNING` | rows with an `ERROR` are never imported |

Target lifecycle (not enforced anywhere today, `Planned`):

```text
DRAFT ──import──▶ IMPORTED ──review──▶ REVIEWED ──approve (different user)──▶ APPROVED ──audit──▶ AUDITED
   │                 │
   └──import with issues──▶ REVIEW_REQUIRED ──fix / re-import──▶ IMPORTED
```

### 5.4 Amount storage and comparison

- Amounts are `Numeric(20, 4)` columns (`current_value`, `comparative_value`), nullable; Pydantic `Decimal` in and out, serialised as JSON strings (the frontend types them `string | null`).
- `currency` is `String(10)` default `INR`; the importer always writes `INR`; `POST` / `PATCH` upper-case whatever is sent.
- There is no rounding-unit field. Amounts are treated as absolute rupees; the summary quantizes ratios to `0.01` and leaves figures unrounded.
- `parse_number` (`backend/app/services/xbrl/validation.py`) accepts Indian digit grouping (`1,49,43,320`), parentheses negatives (`(9,804)`) and signed decimals; anything else (for example `12 lakh`) is a format error.
- Prior-year comparison: each line holds its own `comparative_value`. The summary builds the prior-year figure set from the comparative column of the selected year's statements, falling back to the `current_value` of the prior year's statements found through `entity_financial_years.prior_financial_year_id`; the comparative column wins where both exist.

### 5.5 Line catalogue

47 lines: 17 Statement of Profit and Loss (`REVENUE_FROM_OPERATIONS` … `PROFIT_AFTER_TAX`), 26 Balance Sheet (13 equity-and-liabilities, 13 assets, incl. totals `SHAREHOLDERS_FUNDS`, `TOTAL_LIABILITIES`, `TOTAL_EQUITY_AND_LIABILITIES`, `TOTAL_ASSETS`), 4 Cash Flow (`NET_CASH_FROM_OPERATING_ACTIVITIES`, `NET_CASH_FROM_INVESTING_ACTIVITIES`, `NET_CASH_FROM_FINANCING_ACTIVITIES`, `NET_INCREASE_IN_CASH`). Each has `section`, optional `group` (for example `Current Assets`, `Shareholders' Funds`), `is_total` and label aliases. `normalise_label` strips enumerators such as `(a)`, `II.`, lower-cases, replaces `&` with `and`; `match_label(label, statement_type)` returns the first catalogue line whose label or alias matches, optionally restricted to one statement type.

The layout follows Schedule III to the Companies Act 2013 (Division I terminology such as "Reserves and Surplus" and "Shareholders' Funds", with Ind AS aliases such as "other equity"). Statutory layouts change; the authoritative, dated layout must live in a versioned definition and be re-verified against current MCA notifications before use — today it is Python constants.

### 5.6 Import rules (`statement_import.py`, `confirm_statement_import`)

1. File: `.xlsx` / `.xlsm` (stdlib `zipfile` + `ElementTree`, shared strings and inline strings) or `.csv` (`utf-8-sig`, fallback `latin-1`). Limits: `MAX_FILE_BYTES` 5 MiB, `MAX_UNCOMPRESSED_BYTES` 60 MiB, `MAX_SHEETS` 30, `MAX_ROWS` 5000, `MAX_COLUMNS` 60. Empty sheets are dropped; no sheet → error.
2. Sheet: `options.sheet` or the first sheet.
3. Columns: header row found within the first 25 rows by a label header (`particulars`, `description`, `account`, `line item`, `narration`); note column by `note` / `schedule` / `sch`; the first two other non-empty header cells are current and comparative. Without a header row, the column with most text is the label and numeric columns are amounts. The user may override with `options.columns`.
4. Statement type: `options.statement_type` or `guess_statement_type` (most catalogue matches, sheet name breaks ties, default `BALANCE_SHEET`).
5. Rows: a label with no amounts is a section heading and becomes `line_group` for following rows. Issues: `ERROR` — `Amount format mismatch`, `Comparative amount format mismatch`, `Unknown statement line selected`, `Total does not match Total Assets`; `WARNING` — `No current year amount`, `Possible duplicate of row N`, `Unmapped account`.
6. Mapping: `options.overrides` (`{row_number: code | null}`) beats automatic matching.
7. Confirm: rows with an `ERROR` are skipped; unmapped rows are imported only when `include_unmapped` (default `true`). Statement status becomes `REVIEW_REQUIRED` if anything was skipped or an unmapped row was imported, else `IMPORTED`. An existing statement is re-imported only if its status is reimportable and it is neither `APPROVED` nor `AUDITED`; existing lines are deleted only when `replace_existing=true`, otherwise 409. Lines get `source_reference_type="IMPORT"`, `source_reference_id="<sheet>!<row>"`, `sort_order` 1…n, `status="DRAFT"`. One `LINES_IMPORTED` history row records file name, counts and the importing user's name in `notes`.

### 5.7 Summary rules (`summary.py`, `get_financial_summary`)

Figures by catalogue code: `REVENUE`, `TOTAL_EXPENSES`, `EBITDA` (= `PROFIT_BEFORE_TAX` + `FINANCE_COSTS` + `DEPRECIATION_AND_AMORTISATION`), `PROFIT_AFTER_TAX`, `NET_WORTH` (`SHAREHOLDERS_FUNDS` or share capital + reserves), `TOTAL_ASSETS` (or total equity and liabilities), `TOTAL_LIABILITIES` (or assets − net worth), plus internal `CURRENT_ASSETS`, `CURRENT_LIABILITIES`, `BORROWINGS`. Ratios: `EBITDA_MARGIN`, `NET_PROFIT_MARGIN`, `RETURN_ON_NET_WORTH` (`PERCENT`), `CURRENT_RATIO`, `DEBT_TO_EQUITY` (`TIMES`). A figure whose inputs are missing is `null`, never estimated. Trend = revenue and PAT per financial year that has a statement. Asset mix = asset-side non-total lines summed by group. Statement status is not considered.

---

## 6. Architecture and flow

```text
Excel / CSV ──▶ POST import/preview ──▶ read_workbook → select_sheet → detect_columns → parse_sheet ──▶ ImportPreview (nothing stored)
                      │  user fixes sheet / columns / overrides, re-previews
                      ▼
               POST import/confirm ──▶ same parse ──▶ financial_statements (+ lines, + LINES_IMPORTED history)
                                                            │
     POST /financial-statements, POST .../lines ────────────┤  (manual capture)
                                                            ▼
             GET .../summary ◀── line_code → key_figures / ratios / trend     GET .../lines, .../history
                                                            │
                           xbrl_workspace_id ───▶ PR-030 XBRL workspace;  annual filing (PR-019) — Planned linkage
```

Everything runs inside the request; there is no service layer beyond the three pure modules, no repository, no event, no worker and no object storage.

---

## 7. Data model summary

Three tables, all with `tenant_id` (FK `tenants.id`, `CASCADE`, indexed). `financial_statements` → `entities`, `entity_financial_years` (`CASCADE`), `xbrl_workspaces` (`SET NULL`). `financial_statement_lines` and `financial_statement_history` → `financial_statements` (`CASCADE`). Unique `uq_financial_statement_tenant_entity_fy_type`. Detail in [DATABASE.md](DATABASE.md).

---

## 8. API summary

Base `/api/v1`, 14 routes in `backend/app/api/v1/financial_statements.py`: list / create statement; `line-catalogue`; `activity`; `summary`; `import/preview`; `import/confirm`; get / patch statement; list / create lines; patch line; list / create history. Mutations and both import routes require `owner` / `admin` / `superuser`. Detail in [API.md](API.md).

---

## 9. Frontend summary

Sidebar group `Financials` → `#financial-statements` (dashboard from `summary` and `activity`), `#financial-statements/import` (upload, preview, override, confirm), `#financial-statements/<id>` (details, read-only). Client `frontend/src/api/financialStatements.ts` covers reads, summary, activity, catalogue and import. Detail in [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-rule compliance

| Rule | As built | Gap |
|---|---|---|
| 1 No hard-coded MCA form logic in UI | Screens contain no statement logic; the catalogue is served by the API | Catalogue is hard-coded Python, not a versioned definition |
| 2 Configurable, versioned rules | — | Catalogue, cross-checks and status rules are code constants (`Planned`: versioned catalogue table) |
| 3 Tenant isolation | Every query filters `tenant_id`; `validate_links` checks entity, FY and XBRL workspace belong to the tenant and to each other | None found |
| 4 Audit sensitive mutations | History rows for create, import and `status` change | No actor, no rows for other status fields, line edits or manual history posts; no central audit log |
| 5 Human review of AI-derived data | Not applicable (no AI path); import is human-reviewed via preview | — |
| 6 Never overwrite filing evidence | Re-import blocked once approved / audited | Replace-import hard-deletes lines; uploaded workbook not retained |
| 7 Schema change via migrations | `0031_financial_statements.py` | None |
| 8 Integration adapters | Not applicable | — |
| 9 Preserve versions and provenance | `source_reference_type/_id` per imported line, file name in history | Manually posted lines carry whatever the client sends; no catalogue version recorded |
| 10 Maker-checker | — | `Planned`: approver must differ from importer; no reviewer identity stored |
| 11 Acceptance checklist | [ACCEPTANCE.md](ACCEPTANCE.md) | Not accepted |

---

## 11. Non-functional requirements

- Import parsing is bounded (size, sheets, rows, columns) and uses the standard library only; no external parser dependency.
- The same parse backs preview and confirm, so what the user reviewed is what is stored.
- List routes must paginate (target); today only `activity` is bounded (`limit` ≤ 200).
- Decimal arithmetic end to end; no float conversion in services.
- Screens must follow `DESIGN.md` and shared `ui` primitives (target; not the case today).

---

## 12. Risks and open questions

1. Rounding unit: statements are commonly presented in thousands or lakhs; without a unit field the summary and XBRL values are wrong by a factor. Decide whether the unit lives on the statement or on the import options.
2. Catalogue versioning: Schedule III Division I vs Division II (Ind AS) layouts differ; one flat catalogue with aliases will misclassify some Ind AS lines (for example `Other Equity` → `RESERVES_AND_SURPLUS`).
3. Maker-checker and sign-off identity: should approval reuse the PR-016 workflow / approvals module or a local reviewer table?
4. Evidence: should the uploaded workbook be stored as a PR-013 document and referenced from `document_reference`?
5. Duplicate codes within a year (two lines sharing a `line_code`) silently collapse in the summary; a uniqueness rule per statement is needed.
6. The free-text `status` fields accept `null` through `PATCH` (schema types allow it), which would violate the `NOT NULL` column.

---

## 13. Definition of done

- [ ] All `REQ-FST-*` requirements in [REQUIREMENTS.md](REQUIREMENTS.md) are `Built`.
- [ ] Versioned catalogue incl. Changes in Equity and Notes; export endpoint; notes / schedules tables and migration.
- [ ] Status transitions with actor, maker-checker and history for every sensitive change.
- [ ] Financial Import and dashboard screens match the mocks and use `DESIGN.md` primitives.
- [ ] API, tenant-isolation, authorization and frontend tests exist and are run (not executed in this review).
- [ ] [ACCEPTANCE.md](ACCEPTANCE.md) signed off.

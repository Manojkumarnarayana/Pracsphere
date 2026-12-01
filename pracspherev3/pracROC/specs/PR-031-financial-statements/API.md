# PR-031-financial-statements — API.md

## 1. Purpose

Every route declared in `backend/app/api/v1/financial_statements.py` (router tag `financial-statements`, registered in `backend/app/api/router.py` under `settings.api_prefix` = `/api/v1`), with parameters, bodies from `backend/app/schemas/financial_statements.py`, response models and the status codes the handlers raise. Nothing was executed; this is read from source on 2026-10-03.

---

## 2. Base path and headers

```http
Authorization: Bearer <access token>
X-Tenant-ID: <tenant uuid>
Content-Type: application/json            # import routes use multipart/form-data
```

`get_tenant_context` (`backend/app/core/tenancy.py`): missing header → 400, malformed → 400 `Invalid tenant ID`, unknown / inactive tenant → 404, non-member → 403. Mutations and both import routes call the local `require_admin`, which allows `membership_role` in `{owner, admin, superuser}` and otherwise raises 403 `Financial statement administration permission required`.

---

## 3. Endpoint summary (router order)

| # | Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|---|
| 1 | GET | `/financial-statements` | List statements with filters | tenant member | Built |
| 2 | POST | `/financial-statements` | Create statement | admin | Built |
| 3 | GET | `/financial-statements/line-catalogue` | Standard line catalogue | tenant member | Built |
| 4 | GET | `/financial-statements/activity` | Recent history events across statements | tenant member | Built |
| 5 | GET | `/financial-statements/summary` | Key figures, ratios, trend for one entity | tenant member | Built |
| 6 | POST | `/financial-statements/import/preview` | Parse an upload, return rows (stores nothing) | admin | Built |
| 7 | POST | `/financial-statements/import/confirm` | Re-parse and store as statement lines | admin | Built |
| 8 | GET | `/financial-statements/{statement_id}` | Read statement | tenant member | Built |
| 9 | PATCH | `/financial-statements/{statement_id}` | Update statement fields / statuses | admin | Built |
| 10 | GET | `/financial-statements/{statement_id}/lines` | List lines | tenant member | Built |
| 11 | POST | `/financial-statements/{statement_id}/lines` | Add line | admin | Built |
| 12 | PATCH | `/financial-statement-lines/{line_id}` | Update line | admin | Built |
| 13 | GET | `/financial-statements/{statement_id}/history` | List history | tenant member | Built |
| 14 | POST | `/financial-statements/{statement_id}/history` | Add manual history event | admin | Built |

Routes 3–7 are declared before route 8 so that the literal segments are not captured as `{statement_id}`.

---

## 4. Endpoint detail

### 4.1 `GET /financial-statements`

Query: `entity_id` (UUID), `financial_year_id` (UUID), `statement_type` (string, upper-cased), `status` (string, upper-cased; parameter name `status`, handler variable `statement_status`). Ordered by `created_at` desc. Response `list[FinancialStatementRead]`. No pagination.

### 4.2 `POST /financial-statements` → 201

Body `FinancialStatementCreate`:

| Field | Type | Notes |
|---|---|---|
| `entity_id` | UUID | required; must belong to tenant |
| `financial_year_id` | UUID | required; must belong to tenant and entity |
| `xbrl_workspace_id` | UUID \| null | must belong to tenant, entity and FY |
| `statement_type` | str ≤ 80 | required; stored upper-case; any value accepted |
| `statement_name` | str 2–240 | required |
| `period_start`, `period_end` | date \| null | not validated against the FY |
| `status` | str ≤ 40 | default `DRAFT` |
| `review_status`, `approval_status` | str ≤ 40 | default `PENDING` |
| `audit_status` | str ≤ 40 | default `NOT_AUDITED` |
| `auditor_reference`, `document_reference` | str ≤ 180 \| null | free text |
| `notes` | str \| null | |

Errors: 400 `Invalid entity` / `Invalid financial year` / `Invalid XBRL workspace`; 409 `Statement type already exists for entity/FY`; 403; 422 (schema). Side effect: history row `STATEMENT_CREATED` with `to_status`. Response `FinancialStatementRead` (`id`, all create fields, `created_at`, `updated_at`).

### 4.3 `GET /financial-statements/line-catalogue`

No query. Response `FinancialLineCatalogue`: `statement_types` (`{"BALANCE_SHEET": "Balance Sheet", "PROFIT_AND_LOSS": "Statement of Profit and Loss", "CASH_FLOW": "Cash Flow Statement"}`) and `lines[]` of `CatalogueLineRead` (`code`, `label`, `statement_type`, `section`, `group`, `is_total`). 47 lines. Does not touch the database.

### 4.4 `GET /financial-statements/activity`

Query: `entity_id` (UUID, optional), `limit` (int, default 20, 1–200). Joins history to statements, both filtered by tenant, ordered by history `created_at` desc. Response `list[FinancialStatementActivityRead]` = history fields + `statement_name`, `statement_type`, `entity_id`, `financial_year_id`.

### 4.5 `GET /financial-statements/summary`

Query: `entity_id` (UUID, required), `financial_year_id` (UUID, optional; defaults to the latest year that has a statement). Errors: 404 `Entity not found`; 400 `Invalid financial year` when the id is not one of the entity's years; 422 when `entity_id` is missing. Response `FinancialSummary`:

| Field | Content |
|---|---|
| `entity_id`, `financial_year_id`, `fy_label`, `period_end` | selected year (`financial_year_id` null when nothing is on file) |
| `statement_types` | sorted types present for the selected year |
| `metrics[]` | `FinancialMetric{code,label,current,comparative}` for `REVENUE`, `TOTAL_EXPENSES`, `EBITDA`, `PROFIT_AFTER_TAX`, `NET_WORTH`, `TOTAL_ASSETS`, `TOTAL_LIABILITIES` |
| `ratios[]` | `FinancialRatio{…, unit}` for `EBITDA_MARGIN`, `NET_PROFIT_MARGIN`, `RETURN_ON_NET_WORTH` (`PERCENT`), `CURRENT_RATIO`, `DEBT_TO_EQUITY` (`TIMES`), quantized to 0.01 |
| `trend[]` | `FinancialTrendPoint{financial_year_id, fy_label, revenue, profit_after_tax}` per year with a statement |
| `asset_mix[]` | `FinancialMixSlice{group, value}` from asset-side non-total lines |
| `cash_flow[]` | `FinancialCashFlowItem{code, label, value}` for the four cash-flow codes present |

### 4.6 `POST /financial-statements/import/preview`

`multipart/form-data`: `file` (required), `options` (string, default `"{}"`, JSON of `ImportOptions`):

```json
{"sheet": "Profit & Loss", "statement_type": "PROFIT_AND_LOSS",
 "columns": {"label": 0, "current": 2, "comparative": 3, "note": 1, "header_row": 1},
 "overrides": {"9": "OTHER_EXPENSES", "4": null}}
```

Errors: 403; 422 (invalid `options`, body is the Pydantic error list); 400 with the `ImportFileError` message (`Upload an .xlsx or .csv file`, `The file is empty`, `The file is larger than the 5 MB import limit`, `The file is not a valid .xlsx workbook`, `The workbook is damaged or not a standard .xlsx file`, `The workbook is too large to import`, `No rows were found in the file`, `Could not find a column with line item names`, `Sheet '<name>' was not found in the file`). Response `ImportPreview`: `file_name`, `file_size`, `sheets[{name,row_count}]`, `sheet`, `statement_type`, `columns`, `headers[]`, `rows[]` (`ImportRowRead`: `row_number`, `label`, `note`, `current_text`, `comparative_text`, `current_value`, `comparative_value`, `line_group`, `line_code`, `status` ∈ `MAPPED|UNMAPPED|ERROR`, `issues[{severity,message}]`), `summary{rows_detected,mapped,unmapped,errors,warnings}`. No database access.

### 4.7 `POST /financial-statements/import/confirm` → 201

`multipart/form-data`: `file` (required), `options` (required, JSON of `ImportConfirmOptions` = `ImportOptions` + `entity_id` (UUID), `financial_year_id` (UUID), `statement_name` (≤ 240, optional), `include_unmapped` (default `true`), `replace_existing` (default `false`)). Errors: 403; 422; 400 `Invalid entity` / `Invalid financial year`; 400 (file errors as above); 400 `No valid rows to import`; 409 `This statement has been reviewed or approved and cannot be re-imported`; 409 `A statement of this type already has lines for the year; choose to replace them`. Response `ImportResult{statement: FinancialStatementRead, imported, skipped}`. Side effects: statement created or status updated, lines (re)created, `LINES_IMPORTED` history row.

### 4.8 `GET /financial-statements/{statement_id}`

404 `Financial statement not found` when the id is absent or belongs to another tenant. Response `FinancialStatementRead`.

### 4.9 `PATCH /financial-statements/{statement_id}`

Body `FinancialStatementUpdate` (all optional, `exclude_unset`): `xbrl_workspace_id`, `period_start`, `period_end`, `status`, `review_status`, `approval_status`, `audit_status`, `auditor_reference`, `document_reference`, `notes`. Status fields upper-cased; a non-null `xbrl_workspace_id` is validated with `validate_links`. `entity_id`, `financial_year_id`, `statement_type`, `statement_name` cannot be changed. Errors: 403, 404, 400 `Invalid XBRL workspace`. Side effect: `STATUS_CHANGED` history row only when `status` changed. Response `FinancialStatementRead`.

### 4.10 `GET /financial-statements/{statement_id}/lines`

404 if the statement is not visible. Ordered by `sort_order`, `line_label`. Response `list[FinancialStatementLineRead]`.

### 4.11 `POST /financial-statements/{statement_id}/lines` → 201

Body `FinancialStatementLineCreate`: `line_code` (≤ 100, not checked against the catalogue), `line_label` (1–240, required), `line_group` (≤ 120), `current_value`, `comparative_value` (Decimal), `currency` (≤ 10, default `INR`, upper-cased), `sort_order` (int, default 0), `note_reference` (≤ 120), `source_reference_type` (≤ 80), `source_reference_id` (≤ 120), `xbrl_fact_reference` (≤ 180), `status` (≤ 40, default `DRAFT`, upper-cased), `notes`. Errors: 403, 404. No history row. Parent status not checked. Response `FinancialStatementLineRead` (create fields + `id`, `statement_id`).

### 4.12 `PATCH /financial-statement-lines/{line_id}`

Body `FinancialStatementLineUpdate`: `current_value`, `comparative_value`, `currency`, `note_reference`, `source_reference_type`, `source_reference_id`, `xbrl_fact_reference`, `status`, `notes` (label, code, group and sort order are not updatable). 404 `Financial statement line not found` for a foreign or missing id. No history row. Response `FinancialStatementLineRead`.

### 4.13 `GET /financial-statements/{statement_id}/history`

Ordered by `created_at` desc. Response `list[FinancialStatementHistoryRead]` (`id`, `statement_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes`, `created_at`).

### 4.14 `POST /financial-statements/{statement_id}/history` → 201

Body `FinancialStatementHistoryCreate`: `event_type` (≤ 80, required, upper-cased), `from_status`, `to_status` (≤ 40, upper-cased), `event_at` (datetime), `related_reference_type` (≤ 80), `related_reference_id` (≤ 120), `notes`. Errors: 403, 404. No actor recorded.

---

## 5. Error behaviour as built

`backend/app/core/exceptions.py` wraps every error:

```json
{"detail": "Statement type already exists for entity/FY",
 "error": {"code": "conflict", "message": "Statement type already exists for entity/FY", "request_id": "…"}}
```

Codes: 400 `bad_request`, 401 `unauthorized`, 403 `forbidden`, 404 `not_found`, 409 `conflict`, 422 `validation_error`, 500 `internal_error`. For the import `options` 422, `detail` is the Pydantic error list and `message` is the HTTP status phrase. A unique-constraint race in `confirm_statement_import` is not caught and would surface as 500 `Internal server error`.

---

## 6. Example

```http
POST /api/v1/financial-statements/import/confirm
Authorization: Bearer <token>
X-Tenant-ID: 7d1b…
Content-Type: multipart/form-data; boundary=X

--X
Content-Disposition: form-data; name="file"; filename="financials.xlsx"
<binary>
--X
Content-Disposition: form-data; name="options"

{"sheet":"PL","entity_id":"3f2a…","financial_year_id":"9c41…","include_unmapped":true}
--X--
```

```json
{"statement": {"id": "b7e0…", "entity_id": "3f2a…", "financial_year_id": "9c41…",
  "xbrl_workspace_id": null, "statement_type": "PROFIT_AND_LOSS",
  "statement_name": "Statement of Profit and Loss", "period_start": null, "period_end": null,
  "status": "REVIEW_REQUIRED", "review_status": "PENDING", "approval_status": "PENDING",
  "audit_status": "NOT_AUDITED", "auditor_reference": null, "document_reference": null,
  "notes": null, "created_at": "2026-10-03T09:00:00Z", "updated_at": "2026-10-03T09:00:00Z"},
 "imported": 6, "skipped": 1}
```

Decimal fields such as `current_value` are serialised as strings (`"14943320.0000"`), which is why `frontend/src/api/financialStatements.ts` types them `string | null`.

---

## 7. Planned endpoints

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/financial-statements/{statement_id}/export` | Workbook of lines (current, comparative, note) | Planned |
| POST | `/financial-statements/{statement_id}/submit` / `approve` / `audit` | Transition with actor and maker-checker | Planned |
| GET/POST | `/financial-statements/{statement_id}/notes`, `/schedules` | Notes to accounts and schedules | Planned |
| GET | `/financial-statements/line-catalogue?version=` | Versioned catalogue incl. Changes in Equity | Planned |
| DELETE | statement / line | Not present; needed with history and status guard | Planned |
| — | `limit` / `offset` on routes 1, 10, 13 | Pagination | Planned |

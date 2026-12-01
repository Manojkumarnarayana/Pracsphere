# PR-039-mis-reports — BACKEND.md

## 1. Purpose

This document describes the backend of **PR-039 — MIS & Reports** as it exists in `backend/app/` on 2026-10-03: module layout, models, schemas, every router handler and helper, the two service modules, the rules actually enforced, authorization, history recording and error handling, followed by the target-state items that are not built. Nothing was executed.

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                       # line 47 import, line 129 include_router(reports_router, prefix=settings.api_prefix)
│   │   └── v1/reports.py                   # 618 lines, 17 routes, 2 helpers, 2 constants
│   ├── models/
│   │   ├── report_definition.py            # ReportDefinition
│   │   ├── report_schedule.py              # ReportSchedule
│   │   ├── report_run.py                   # ReportRun
│   │   ├── report_export.py                # ReportExport
│   │   └── __init__.py                     # lines 233–236 import the four models
│   ├── schemas/reports.py                  # create / update / read / list-item models, ReportQuery, ReportResult, CompanyMis*
│   ├── services/reports/
│   │   ├── __init__.py                     # empty
│   │   ├── engine.py                       # 388 lines: catalogue, validation, SQL and in-memory runners
│   │   └── company_mis.py                  # 446 lines: aggregated rows, summary, alerts
│   └── workers/report_tasks.py             # 2-line placeholder ("# worker report_tasks")
├── migrations/versions/0039_mis_reports.py
└── tests/
    ├── test_report_models.py
    ├── test_billing_slice_reports.py
    └── billing_slice_fakes.py              # FakeSession, make_context, compiled, sql, tenant_bound
```

There is no repository layer and no event emission for this module.

---

## 3. Models

All four subclass `TimestampMixin, Base` (`backend/app/models/base.py`) with UUID PKs and an indexed `tenant_id` FK (`ondelete="CASCADE"`). Column detail is in DATABASE.md.

| Class | Table | Notable relations |
| --- | --- | --- |
| `ReportDefinition` | `report_definitions` | `UniqueConstraint("tenant_id", "report_code", name="uq_report_definition_tenant_code")` |
| `ReportSchedule` | `report_schedules` | `report_id` → `report_definitions.id` CASCADE |
| `ReportRun` | `report_runs` | `report_id` CASCADE; `schedule_id` → `report_schedules.id` SET NULL |
| `ReportExport` | `report_exports` | `run_id` → `report_runs.id` CASCADE |

No SQLAlchemy `relationship()` attributes are declared; the router joins explicitly.

---

## 4. Schemas (`backend/app/schemas/reports.py`)

| Model | Role |
| --- | --- |
| `ReportDefinitionCreate` / `ReportDefinitionUpdate` / `ReportDefinitionRead` | Definition payloads; `Read` adds `id`, `created_at`, `updated_at` (`from_attributes=True`) |
| `ReportScheduleCreate` / `ReportScheduleRead` / `ReportScheduleListItem` | Schedule payloads; list item adds `report_name`, `report_scope` |
| `ReportRunCreate` / `ReportRunRead` / `ReportRunListItem` | Run payloads; `row_count >= 0`; list item adds `report_name`, `report_scope` |
| `ReportExportCreate` / `ReportExportRead` / `ReportExportListItem` | Export payloads; list item adds `report_id`, `report_name`, `row_count` |
| `ReportFieldRead`, `ReportSourceRead` | Catalogue output |
| `ReportFilter`, `ReportSort`, `ReportQuery` | Engine input; limits `columns ≤ 40`, `filters ≤ 20`, `sort ≤ 5`, `limit 1–5000` |
| `ReportGroupRow`, `ReportResult`, `ReportExecution` | Engine output; `ReportExecution` adds `run: ReportRunRead` |
| `CompanyMisRow`, `CompanyMisSummary`, `CompanyMisTypeCount`, `CompanyMisManagerRow`, `CompanyMisAlert`, `CompanyMisPage` | Company-wise MIS output |

`ReportDefinitionRead` inherits from `ReportDefinitionCreate`, so the response echoes every stored field including the JSON text columns.

---

## 5. Router (`backend/app/api/v1/reports.py`)

Constants: `PREVIEW_ROW_LIMIT = 100`, `EXECUTE_ROW_LIMIT = 5000`.

| Function | Route | What it does |
| --- | --- | --- |
| `require_admin(context)` | helper | 403 `Report administration permission required` unless `membership_role in {owner, admin, superuser}` |
| `get_report_or_404(db, tenant_id, report_id)` | helper | `select(ReportDefinition)` by id **and** tenant; 404 `Report not found` |
| `list_reports` | `GET /reports` | Tenant filter; optional `q` (ILIKE code / name / description), `report_scope`, `visibility` (both `.upper()`), `active`; order by `report_name`; unbounded |
| `create_report` | `POST /reports` | admin; builds `ReportDefinition` upper-casing code / scope / type / visibility; commit; `IntegrityError` → rollback + 409 |
| `list_all_schedules` | `GET /reports/schedules` | Join definitions; both tenant predicates; `enabled` filter; order `next_run_at asc nullslast, created_at desc`; `limit` / `offset`; enriches `ReportScheduleListItem` |
| `list_all_runs` | `GET /reports/runs` | Join definitions; `status` (alias, `.upper()`), `created_from`; order `created_at desc`; `limit` / `offset` |
| `list_all_exports` | `GET /reports/exports` | Join runs and definitions; three tenant predicates; order `created_at desc`; `limit` / `offset`; adds `report_id`, `row_count`, `report_name` |
| `report_catalog` | `GET /reports/catalog` | Returns `engine.catalog()`; requires only tenant context |
| `preview_report` | `POST /reports/preview` | `payload.limit = min(limit, 100)`; `run_report`; `ReportError` → 400; writes nothing |
| `company_mis` | `GET /reports/company-mis` | `company_mis_rows(...)` → `summarise(rows)` → apply `health` filter → slice page → add `compliance_alerts(db, tenant)` |
| `stored_query(report, limit)` | helper | `json.loads` each JSON column (invalid JSON → `ReportError`), `grouping_json` must be an object, builds `ReportQuery(source=report_scope, …)`; `ValidationError` → `ReportError` |
| `execute_report` | `POST /reports/{id}/execute` | admin; 404; creates `ReportRun(run_source=MANUAL, status=COMPLETED, started_at=now)`; on `ReportError` flips to `FAILED` / `INVALID_DEFINITION`, commits, 400; on success stores `parameters_json`, `row_count`, `completed_at`; returns result + `run` |
| `get_report` | `GET /reports/{id}` | `get_report_or_404` |
| `update_report` | `PATCH /reports/{id}` | admin; `model_dump(exclude_unset=True)`; upper-cases `report_type`, `visibility` when non-empty strings; `setattr` loop; commit |
| `list_schedules` | `GET /reports/{id}/schedules` | 404 via helper; tenant + report filter; order `created_at desc`; unbounded |
| `create_schedule` | `POST /reports/{id}/schedules` | admin; 404 via helper; upper-cases `cadence`, `output_format`; commit |
| `list_runs` | `GET /reports/{id}/runs` | 404 via helper; tenant + report filter; order `created_at desc`; unbounded |
| `create_run` | `POST /reports/{id}/runs` | admin; 404 via helper; if `schedule_id`: select schedule by id + tenant + report, else 400 `Invalid report schedule`; upper-cases `run_source`, `status`; commit |
| `list_exports` | `GET /report-runs/{run_id}/exports` | Select run by id + tenant → 404 `Report run not found`; tenant + run filter; order `created_at desc`; unbounded |
| `create_export` | `POST /report-runs/{run_id}/exports` | admin; run lookup as above; upper-cases `export_format`, `status`; commit |

Every mutation calls `db.commit()` then `db.refresh(row)` and returns the ORM row, serialised by the `response_model`.

---

## 6. Service: `engine.py`

- `ReportField(key, label, type, group, column=None)` and `ReportSource(key, label, module, fields, model=None)` are frozen dataclasses; `ReportSource.field(key)` raises `ReportError` for an unknown key.
- `ENTITY_FIELDS` (`entity_name`, `entity_type`, `entity_cin` from `Entity`) are prepended to the four SQL sources so every row can carry its company.
- `SOURCES`: `COMPANIES` (no model; 22 fields produced by `company_mis_rows`), `COMPLIANCE` (`ComplianceItem`), `FILINGS` (`FilingRecord`), `TASKS` (`WorkTask`), `INVOICES` (`BillingInvoice`).
- `catalog()` serialises `SOURCES` for the API. `get_source(key)` is case-insensitive.
- `_coerce(field, value)` converts filter values to `date`, `datetime` / `date`, `Decimal`, or `str`; failures → `ReportError`.
- `_validate(source, query)` → `(columns, filters, sort, group_field, aggregate, aggregate_field)`; enforces `OPERATORS`, `AGGREGATES`, sort direction, `sum` needs a numeric `aggregate_field`, non-empty values for comparison operators; default columns = first six fields.
- `_sql_condition` maps operators to SQLAlchemy expressions (`ilike` for `contains`, `in_`, `is_`, `is_not`).
- `_run_sql(db, tenant_id, source, plan, limit)`: `select(columns).select_from(model).outerjoin(Entity, Entity.id == model.entity_id AND Entity.tenant_id == tenant_id).where(model.tenant_id == tenant_id, *filters)`; sort or default `created_at desc`; fetch `limit + 1`; optional grouped `count()` / `coalesce(sum(), 0)` query ordered by measure desc, `limit(MAX_GROUPS)`.
- `_matches(row, field, operator, value)` and `_run_companies(...)`: in-memory filter, stable multi-key sort (nulls last on asc, first on desc), grouping, slicing for the `COMPANIES` source.
- `run_report(db, tenant_id, query)` → dict `{source, columns, rows, row_count, truncated, groups}`; group keys `None` / `""` become `"-"`, values become `float`.

---

## 7. Service: `company_mis.py`

- Constants: `ENTITY_CAP = 5000`, `COMPLIANCE_DONE_STATUSES`, `TASK_CLOSED_STATUSES`, `INVOICE_EXCLUDED_STATUSES`, `DUE_SOON_DAYS = 15`, `DSC_ALERT_DAYS = 30`, `HEALTH_OVERDUE / ATTENTION / HEALTHY / NOT_TRACKED`.
- `compliance_health(tracked, overdue, due_soon)` — bucket rule (see SPEC §5.3).
- `company_mis_rows(db, tenant_id, *, q, entity_type, client_id, manager_id, date_from, date_to, today)` → `(rows, truncated)`. Queries, in order: (1) entities with `Client` (tenant-scoped join) and `User` (manager) outer joins, search / type / client / manager filters, `limit(ENTITY_CAP + 1)`; (2) compliance aggregates per entity (`tracked`, `due`, `completed`, `overdue`, `due_soon`, `next_due`) using `is_open = completed_date IS NULL AND upper(status) NOT IN done`; (3) open tasks; (4) filing counts; (5) latest filing per entity via grouped `max(submitted_at)` subquery; (6) latest annual-filing workspace via grouped `max(created_at)`; (7) active directors (`cessation_date IS NULL`, distinct `person_id`); (8) active shareholders (distinct `shareholder_id`); (9) DSC alerts (`dsc_entity_links` join `dsc_certificates`, `valid_to <= today + 30d`); (10) outstanding billing (`sum(balance_due)`, excluding `DRAFT` / `CANCELLED`). Each aggregate is tenant-filtered and `limit(ENTITY_CAP)`. Rows are assembled in Python; `registration_number = cin or llpin`; `outstanding_amount` defaults to `Decimal("0")`.
- `summarise(rows)` → `{summary, by_entity_type, manager_workload}`; managers keyed by `manager_id` with `"Unassigned"` fallback, top 10 by company count.
- `compliance_alerts(db, tenant_id, *, limit=5, today)` → open items with `due_date <= today + 15d`, joined to `Entity` (tenant-scoped), ordered by due date; `title = form_code or title`; `status = OVERDUE | DUE_SOON`.

When no entity matches, `company_mis_rows` returns early after query (1), so the handler issues only the entity and alert queries (asserted by a test).

---

## 8. Validation and business rules enforced

- Pydantic length / range limits per schema; `row_count >= 0`; `limit 1–5000`; `page_size ≤ 500`; list `limit` caps 500 / 1000.
- Upper-casing of code-like fields (see router table). No membership validation against an allowed list.
- Unique report code per tenant (409).
- Schedule referenced by a run must be the same tenant and report (400).
- Engine whitelist (unknown source / field / operator / direction / aggregate → 400 before any SQL).
- Preview cap 100 rows; execute cap 5000; groups cap 50; MIS entity cap 5000 with `truncated` flag.

Not enforced: JSON validity on save; `report_scope` ∈ catalogue on save; `visibility` on reads; `enabled` / `next_run_at` consistency; `started_at <= completed_at`.

---

## 9. Authorization as built

Module-local `require_admin` on `create_report`, `update_report`, `execute_report`, `create_schedule`, `create_run`, `create_export`. Reads, catalogue, preview and Company-wise MIS need tenant membership only. Neither `backend/app/core/permissions.py:require_permission` nor `backend/app/core/rbac.py:require_permission_code` is used, and no `reports.*` permission code exists. PR-056's audit recorded this as an INFO AUTHORIZATION finding ("Privileged membership-role bypass/guard present; confirm this is intentional.") (`docs/audits/pr056-security-auth-hardening.md`).

---

## 10. History and audit recording as built

- `report_runs` rows are written by `execute_report` (always, success or failure) and by `create_run` (caller-supplied). `report_exports` rows by `create_export`. Neither table has update or delete endpoints.
- `report_runs.parameters_json` snapshots the executed `ReportQuery`.
- No audit-log write for any mutation; there is no central audit service in the codebase (`backend/app/audit/*` are placeholders).

---

## 11. Error handling

`HTTPException` with plain-string `detail`; the global handlers in `backend/app/core/exceptions.py` add `error{code,message,request_id}`. `IntegrityError` on create is caught and rolled back (409). `ReportError` (subclass of `ValueError`) is caught in `preview_report` and `execute_report` and converted to 400; it is **not** caught anywhere else, so an unexpected `ReportError` would surface as 500 via the generic handler. Database errors other than the create-time `IntegrityError` are not caught (500 `internal_error`).

---

## 12. Target-state items not built (Planned)

| Item | Note |
| --- | --- |
| Schedule executor | `backend/app/workers/report_tasks.py` placeholder; needs cadence / expression evaluation, `next_run_at` advance, `ReportRun(run_source="SCHEDULED", schedule_id=…)`, failure recording |
| Export renderer | PDF / XLSX / CSV generation from `run_report` output; immutable storage via PR-013; `document_reference` becomes a real reference |
| Remaining MIS services | director-, shareholder-, client-, CA/CS-, professional-, group-, filing-wise aggregates following the `company_mis.py` pattern (constant query count, tenant-bound, capped) |
| Definition validation on save | Run `stored_query` + `engine._validate` inside `create_report` / `update_report` |
| Permission codes | `reports.read`, `reports.manage`, `reports.execute` via `require_permission_code`; resolve preview-vs-execute asymmetry |
| Visibility enforcement | `owner_reference` → user FK; `PRIVATE` visible to owner and admins only |
| Audit events | definition / schedule create-update, execute, export — once an audit service exists (PR-048) |
| Bounded lists | `limit` / `offset` on `list_reports`, `list_schedules`, `list_runs`, `list_exports` |
| Service / repository layer for CRUD | Router currently holds all persistence logic; acceptable at this size, but the MIS views will need shared helpers |
| Tenant-configurable windows | `DUE_SOON_DAYS`, `DSC_ALERT_DAYS` from tenant settings instead of constants |

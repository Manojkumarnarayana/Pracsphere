# PR-012-financial-year — BACKEND.md

## 1. Purpose

This document describes the backend of the financial-year module as it stands in the working tree:
files, models, schemas, every function in the router, the rules the code enforces and the ones it does
not. The original stub asked for models, schemas, APIs, a migration and tests; all five exist. Nothing
was executed in this review.

---

## 2. Module Layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                         includes financial_years_router under /api/v1
│   │   └── v1/financial_years.py             router: 3 helpers, 7 handlers (266 lines)
│   ├── models/
│   │   ├── __init__.py                       imports both model classes
│   │   ├── entity_financial_year.py          EntityFinancialYear
│   │   └── financial_year_readiness.py       FinancialYearReadiness
│   └── schemas/financial_years.py            5 Pydantic models
├── migrations/versions/0012_financial_year.py
└── tests/test_financial_year_models.py       3 model tests
```

Files with similar names that are not part of this module:

| File | What it is |
| --- | --- |
| `backend/app/models/financial_year.py` | legacy scaffold, a single comment line, no table |
| `backend/app/models/entity_financial_year_setting.py` | `entity_financial_year_settings`, owned by PR-006 (migration `0006_entity_master`, routes in `backend/app/api/v1/entities.py`) |
| `backend/app/api/v1/financials.py` | unregistered placeholder router |

There is no service module, repository module, event or worker for financial years. The router uses the
SQLAlchemy session directly.

---

## 3. Models

`EntityFinancialYear` (`entity_financial_years`): `id`, `tenant_id`, `entity_id`, `fy_label`,
`start_date`, `end_date`, `is_current` (default `False`), `status` (default `OPEN`),
`prior_financial_year_id`, `agm_due_date`, `annual_filing_due_date`, plus `created_at` / `updated_at`
from `TimestampMixin`. Unique constraint `uq_entity_financial_years_tenant_entity_label`.

`FinancialYearReadiness` (`financial_year_readiness`): `id`, `tenant_id`, `financial_year_id`, nine
status columns (seven default `NOT_STARTED`; `mgt7a_status` and `xbrl_status` default `NOT_APPLICABLE`),
plus timestamps. Unique constraint `uq_financial_year_readiness_tenant_fy`.

Neither class declares a SQLAlchemy `relationship`; the router joins them by explicit queries. Column
detail is in [DATABASE.md](DATABASE.md).

---

## 4. Schemas (`backend/app/schemas/financial_years.py`)

| Class | Use | Notes |
| --- | --- | --- |
| `FinancialYearCreate` | body of `POST` | `fy_label` 4–20 chars; `start_date`, `end_date` required; `status` default `OPEN`, max 40 |
| `FinancialYearUpdate` | body of `PATCH` | every field optional, default `None` |
| `FinancialYearRead` | response | `from_attributes=True`; ten fields, no `tenant_id`, no timestamps |
| `ReadinessUpsert` | body of `PUT` | nine strings, each with a default, max 40 |
| `ReadinessRead` | response | `ReadinessUpsert` plus `id`, `financial_year_id`; `from_attributes=True` |

No schema defines a `field_validator` or `model_validator`.

---

## 5. Router (`backend/app/api/v1/financial_years.py`)

`router = APIRouter(tags=["financial-years"])`. All handlers are synchronous and take
`db: Session = Depends(get_db)` and `context: TenantContext = Depends(get_tenant_context)`.

### 5.1 Helpers

| Function | Behaviour |
| --- | --- |
| `require_admin(context)` | raises 403 `Financial year administration permission required` unless `context.membership_role` is in `{"owner", "admin", "superuser"}` |
| `validate_entity(db, tenant_id, entity_id)` | selects `Entity` by `id` and `tenant_id`; raises 404 `Entity not found`; returns the row |
| `get_fy_or_404(db, tenant_id, financial_year_id)` | selects `EntityFinancialYear` by `id` and `tenant_id`; raises 404 `Financial year not found`; returns the row |

### 5.2 Handlers

| Function | Route | What it does |
| --- | --- | --- |
| `list_all_financial_years` | `GET /financial-years` | selects the tenant's rows across all entities; optional `is_current` filter and `status` filter (query alias `status`, compared upper-cased); ordered by `start_date` descending; no limit |
| `list_financial_years` | `GET /entities/{entity_id}/financial-years` | `validate_entity`; selects rows for tenant and entity ordered by `start_date` descending; returns the full list |
| `create_financial_year` | `POST /entities/{entity_id}/financial-years` | `require_admin`; `validate_entity`; when `payload.is_current`, loads the entity's current rows and sets `is_current = False`; adds the new row with `status=payload.status.upper()`; `db.flush()`; adds a `FinancialYearReadiness` row with defaults; `db.commit()`; `db.refresh(row)` |
| `get_financial_year` | `GET /financial-years/{financial_year_id}` | returns `get_fy_or_404` |
| `update_financial_year` | `PATCH /financial-years/{financial_year_id}` | `require_admin`; `get_fy_or_404`; `payload.model_dump(exclude_unset=True)`; when `is_current` is `True`, clears the flag on the entity's other current rows; upper-cases a non-empty `status`; `setattr` for each supplied key; commit; refresh |
| `get_readiness` | `GET /financial-years/{financial_year_id}/readiness` | `get_fy_or_404`; selects readiness by tenant and year; 404 `Financial year readiness not found` when absent |
| `upsert_readiness` | `PUT /financial-years/{financial_year_id}/readiness` | `require_admin`; `get_fy_or_404`; selects readiness; creates it when absent; writes every key of `payload.model_dump()` with strings upper-cased; commit; refresh |

---

## 6. Validation and Business Rules Enforced

| Rule | Where |
| --- | --- |
| Entity must belong to the tenant | `validate_entity` (list, create) |
| Financial year must belong to the tenant | `get_fy_or_404` (read, patch, both readiness routes) |
| Tenant-wide list returns only the tenant's rows | `EntityFinancialYear.tenant_id == context.tenant.id` in `list_all_financial_years` |
| `fy_label` length 4–20; `status` and readiness strings up to 40 | Pydantic `Field` constraints |
| Label unique per tenant and entity | database constraint only |
| Marking a year current clears the flag on the entity's other years | `create_financial_year`, `update_financial_year` |
| `status` and readiness values stored upper-case | `.upper()` in the three write handlers |
| One readiness row per year | created with the year; unique constraint; upsert reuses the row |
| `tenant_id` and `entity_id` come from context and path | not present in any request schema |

Rules that are not enforced (each is a requirement in [REQUIREMENTS.md](REQUIREMENTS.md)):

- No allow-list for `status` or readiness values; no transition rule; an empty string is accepted.
- No check that `end_date` follows `start_date`, that periods do not overlap, or that the label matches
  the dates.
- `prior_financial_year_id` is stored as supplied: no tenant check, no entity check, no self-reference check.
- Clearing the current flag is a read followed by writes in one transaction without a row lock or a
  database constraint; two concurrent requests can both end up current.
- `PATCH` with `is_current: false` leaves the entity with no current year; nothing requires one.
- `PATCH` applies an explicit `null` to `NOT NULL` columns.
- `PUT …/readiness` replaces all nine values, resetting omitted ones to defaults.
- A year's `status` is never consulted before a write, in this router or in any other.
- Due dates are stored as given; `backend/app/compliance/*` holds no logic that could compute them.
- `EntityFinancialYearSetting` (start / end month and day, `auto_create_workspace`) is never read.

---

## 7. Authorization as Built

| Handler | Check |
| --- | --- |
| `list_all_financial_years`, `list_financial_years`, `get_financial_year`, `get_readiness` | tenant membership only (`get_tenant_context`) |
| `create_financial_year`, `update_financial_year`, `upsert_readiness` | `require_admin`: role in `owner`, `admin`, `superuser` |

The router does not use `require_permission` (`backend/app/core/permissions.py`) or
`require_permission_code` (`backend/app/core/rbac.py`), and `backend/scripts/seed_permissions.py` seeds no
financial-year permission code. `docs/audits/pr056-security-auth-hardening.md` lists this router with an
Info `AUTHORIZATION` note ("Privileged membership-role bypass/guard present; confirm this is intentional").

---

## 8. History and Audit Recording as Built

None. The handlers do not write to a history table, do not call an audit service (`backend/app/audit/*`
are placeholders) and do not store the acting user, although `context.user` is available. `updated_at`
changes through the `onupdate` of `TimestampMixin`.

---

## 9. Error Handling

The router raises `HTTPException` with 403 and 404 only. Authentication and tenant errors (401, 400, 404,
403) come from the dependencies; 422 comes from request validation. All are formatted by
`backend/app/core/exceptions.py` as `detail` plus `error{code, message, request_id}`.

No handler has a `try` / `except`. A database integrity failure at `flush` or `commit` (duplicate label,
unknown `prior_financial_year_id`, `null` in a `NOT NULL` column) propagates to the generic handler,
which, by static reading, logs it and returns 500 `Internal server error` without database detail. Other
routers in the code base (for example `backend/app/api/v1/ai_drafting.py`) catch `IntegrityError`; this
one does not.

---

## 10. Interaction With Other Modules

Thirteen routers import `EntityFinancialYear`. Besides this one they are `annual_filings.py`,
`compliance.py`, `documents.py`, `event_filings.py`, `filings.py`, `financial_statements.py`,
`fixed_assets.py`, `llp_compliance.py`, `meetings.py`, `share_capital.py`, `statutory_registers.py` and
`xbrl.py`. The two opened in this review (`documents.py`, `annual_filings.py`) select the year by `id` and
`tenant_id` to validate a supplied `financial_year_id`; the others were not opened. No router compares
the year's `status`, so closing a year has no effect outside this table.

---

## 11. Target-State Items Not Yet Built

| Item | Description | Status |
| --- | --- | --- |
| Service layer | a financial-year service owning creation, current-year switch, close, reopen and validation, called by a thin router | Planned |
| Status vocabulary | constants or enum for `OPEN`, `CLOSED`, `REOPENED` and for readiness values | Planned |
| Close / reopen | dedicated operations with reason, actor, maker-checker on reopen | Planned |
| Lock guard | a shared dependency or helper that downstream routers call to refuse writes to a closed year | Planned |
| History and audit | history rows per change and integration with the central audit service of PR-048 | Planned |
| Snapshot | immutable capture of annual data at close | Planned |
| Carry-forward | creation of the next year from the prior one | Planned |
| Derived readiness | computed from annual filing, meetings, financial statements and XBRL state | Planned |
| Rule-driven due dates | AGM and filing due dates from PR-014 compliance rules | Planned |
| Settings-driven creation | use of `entity_financial_year_settings`, including `auto_create_workspace` | Planned |
| Integrity-error mapping | 409 for duplicate label, 422 for invalid references | Planned |
| Pagination | `limit` / `offset` on the list route | Planned |
| Permission codes | replace `require_admin` with permission checks | Planned |

Related: [docs/architecture/backend-architecture.md](../../docs/architecture/backend-architecture.md),
[API.md](API.md), [SECURITY.md](SECURITY.md).

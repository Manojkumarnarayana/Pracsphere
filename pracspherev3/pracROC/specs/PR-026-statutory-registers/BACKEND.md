# PR-026-statutory-registers — BACKEND.md

## 1. Purpose

This document describes the backend of **PR-026 — Statutory Registers** as it exists in the working tree: files, models, schemas, every function in the router, the rules the code enforces and the ones it does not. Target-state components that do not exist are listed separately and marked `Planned`. Static review of 2026-10-03; nothing was executed.

---

## 2. Module Layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                         # includes statutory_registers_router under /api/v1
│   │   └── v1/
│   │       ├── statutory_registers.py        # the router: 12 routes, 5 helpers
│   │       └── registers.py                  # one-line scaffold comment, not registered
│   ├── models/
│   │   ├── statutory_register.py             # StatutoryRegister
│   │   ├── statutory_register_entry.py       # StatutoryRegisterEntry
│   │   ├── statutory_register_history.py     # StatutoryRegisterHistory
│   │   ├── register.py                       # one-line scaffold comment
│   │   └── __init__.py                       # imports the three models
│   ├── schemas/
│   │   └── statutory_registers.py            # 10 Pydantic models
│   └── services/
│       └── registers/__init__.py             # empty scaffold; no service logic
├── migrations/versions/
│   └── 0026_statutory_registers.py
└── tests/
    ├── test_statutory_register_models.py     # 3 constructor tests
    └── test_meetings_registers_llp.py        # 7 register handler tests (shared with LLP tests)
```

There is no repository, service, event or worker for this module. All logic is inline in the router and runs in the request.

---

## 3. Models

| Model | Table | Notable fields |
|---|---|---|
| `StatutoryRegister` | `statutory_registers` | `tenant_id`, `entity_id`, `financial_year_id`, `register_code`, `register_type`, `register_name`, `statutory_reference`, `status` (default `ACTIVE`), `notes` |
| `StatutoryRegisterEntry` | `statutory_register_entries` | `tenant_id`, `register_id`, `entry_number`, `effective_date`, `party_name`, `party_reference_type`, `party_reference_id`, `entry_type`, `payload_json`, `source_reference_type`, `source_reference_id`, `sort_order` (default `0`), `status` (default `ACTIVE`), `notes` |
| `StatutoryRegisterHistory` | `statutory_register_history` | `tenant_id`, `register_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes` |

All inherit `TimestampMixin`. No model declares a SQLAlchemy `relationship`; joins are written explicitly in the router. Full column detail is in [DATABASE.md](DATABASE.md).

---

## 4. Schemas

`backend/app/schemas/statutory_registers.py`:

| Schema | Use | Notes |
|---|---|---|
| `StatutoryRegisterCreate` | `POST /registers` body | `register_code` 2–80, `register_type` 2–100, `register_name` 2–240 characters; `status` default `ACTIVE` |
| `StatutoryRegisterUpdate` | `PATCH /registers/{id}` body | `financial_year_id`, `register_name`, `statutory_reference`, `status`, `notes`; all optional and nullable |
| `StatutoryRegisterRead` | Register responses | `StatutoryRegisterCreate` + `id`; `from_attributes=True` |
| `StatutoryRegisterSummaryRead` | `GET /registers/summary` | Adds `entry_count`, `entry_status_counts`, `entry_source_counts`, `last_activity_at` |
| `StatutoryRegisterEntryCreate` | `POST /registers/{id}/entries` body | `entry_type` 2–100 characters required; `payload_json` is `str | None` |
| `StatutoryRegisterEntryUpdate` | `PATCH /register-entries/{id}` body | `party_name`, `effective_date`, `payload_json`, source reference pair, `status`, `notes` |
| `StatutoryRegisterEntryRead` | Entry responses | Create fields + `id`, `register_id`, `created_at`, `updated_at` |
| `StatutoryRegisterEntryListRead` | `GET /register-entries` | Adds `entity_id`, `register_code`, `register_type`, `register_name` of the owning register |
| `StatutoryRegisterHistoryCreate` | `POST /registers/{id}/history` body | `event_type` up to 80 characters, no minimum |
| `StatutoryRegisterHistoryRead` | History responses | Create fields + `id`, `register_id`, `created_at` |

The read models inherit from the create models, so the create-side length constraints also apply when a response is serialised.

---

## 5. Router

`backend/app/api/v1/statutory_registers.py`. `router = APIRouter(tags=["statutory-registers"])`. Constant `ENTRY_REFERENCE_TYPE = "REGISTER_ENTRY"`.

### 5.1 Helpers

| Function | What it does |
|---|---|
| `validate_payload_json(payload_json)` | Accepts `None` and `""`. Otherwise parses the string with `json.loads`; raises `400 payload_json is not valid JSON` on a parse error and `400 payload_json must be a JSON object` when the parsed value is not a `dict` |
| `require_admin(context)` | Raises `403 Statutory register administration permission required` unless `context.membership_role` is `owner`, `admin` or `superuser` |
| `get_register_or_404(db, tenant_id, register_id)` | Selects the register by `id` **and** `tenant_id`; raises `404 Statutory register not found` |
| `validate_entity_and_fy(db, tenant_id, entity_id, financial_year_id)` | Selects the entity by `id` and `tenant_id` (`400 Invalid entity`); if a financial year is given, selects it by `id`, `tenant_id` **and** `entity_id` (`400 Invalid financial year`) |
| `register_list_statement(tenant_id, entity_id, register_type, register_code, register_status)` | Builds the tenant-scoped `select(StatutoryRegister)` with the optional filters (type, code and status upper-cased) and the ordering `register_type`, `register_name`. Shared by the list and summary handlers |

### 5.2 Handlers

| Handler | Route | What it does |
|---|---|---|
| `list_registers` | `GET /registers` | Executes `register_list_statement` and returns all rows |
| `list_register_summaries` | `GET /registers/summary` | Loads the matching registers, then one grouped query over entries (`register_id`, `status`, `source_reference_type`, `count`, `max(updated_at)`) restricted to the tenant and to those register ids. Builds `entry_count`, per-status and per-source counts (`MANUAL` for a null source, `UNKNOWN` for a null status) and `last_activity_at`. Returns `[]` without the second query when no register matches |
| `list_entries_across_registers` | `GET /register-entries` | Joins entries to registers with `tenant_id` filters on both sides; optional `register_code` / `register_type` lists combined with `OR`; optional `entity_id` and entry `status`; ordered by `sort_order`, `effective_date`; copies the register's `entity_id`, code, type and name onto each item |
| `create_register` | `POST /registers` | `require_admin`; `validate_entity_and_fy`; inserts with upper-cased code, type and status; `flush` inside `try` — `IntegrityError` → rollback and `409`; adds a `REGISTER_CREATED` history row; commits |
| `get_register` | `GET /registers/{register_id}` | `get_register_or_404` |
| `update_register` | `PATCH /registers/{register_id}` | `require_admin`; loads the register; applies the fields present in the body with `setattr` (status upper-cased); adds a `STATUS_CHANGED` history row when the status differs from before; commits |
| `list_register_entries` | `GET /registers/{register_id}/entries` | Confirms the register belongs to the tenant, then selects entries by `tenant_id` and `register_id`, ordered by `sort_order`, `effective_date` |
| `create_register_entry` | `POST /registers/{register_id}/entries` | `require_admin`; `get_register_or_404`; `validate_payload_json`; inserts with upper-cased `entry_type` and `status`; `flush`; adds an `ENTRY_ADDED` history row that references the entry; commits |
| `update_register_entry` | `PATCH /register-entries/{entry_id}` | `require_admin` (before any query); loads the entry by `id` and `tenant_id` (`404`); upper-cases `status` and drops an explicit `null` status; validates `payload_json` when present; computes the fields that actually change; if any, stores the replaced values and adds an `ENTRY_UPDATED` history row; commits |
| `list_register_entry_history` | `GET /register-entries/{entry_id}/history` | Loads the entry by `id` and `tenant_id` (`404`); selects history rows of the entry's register with `related_reference_type = REGISTER_ENTRY` and `related_reference_id = str(entry_id)`, newest first |
| `list_register_history` | `GET /registers/{register_id}/history` | Confirms the register; selects its history rows by `tenant_id` and `register_id`, newest first |
| `create_register_history` | `POST /registers/{register_id}/history` | `require_admin`; confirms the register; inserts a history row from the body with `event_type`, `from_status` and `to_status` upper-cased |

---

## 6. Validation and Business Rules Enforced

1. Every query filters on `context.tenant.id`.
2. A register's entity must belong to the caller's tenant; a financial year must belong to the same tenant and the same entity. Enforced on create only.
3. `(tenant_id, entity_id, register_code)` is unique; a duplicate returns `409`.
4. `register_code`, `register_type`, `entry_type`, `status`, history `event_type`, `from_status` and `to_status` are stored upper-case. Filters are upper-cased to match.
5. `payload_json` must be a JSON object when it is not empty.
6. Updates are partial. On entries, a field equal to the stored value is not treated as a change.
7. `entity_id`, `register_code` and `register_type` of a register, and `entry_number`, `entry_type`, `sort_order` and the party reference of an entry, cannot be changed through the API (absent from the update schemas).
8. Field lengths are bounded by the schemas to match the column sizes.

Not enforced (see section 10): status vocabularies and transitions, register-specific required fields, existence of referenced parties and sources, uniqueness of `entry_number`, financial-year validity on patch, `null` for non-nullable register fields, any approval step.

---

## 7. Authorization As Built

- Dependencies: `get_db`, `get_tenant_context` (which depends on `get_current_user`).
- Read routes need only tenant membership (or superuser).
- Write routes call the local `require_admin`.
- `backend/app/core/permissions.py:require_permission` and `backend/app/core/rbac.py:require_permission_code` are not imported. No `registers.*` permission code exists in `backend/scripts/seed_permissions.py`.

The matrix is in [SECURITY.md](SECURITY.md).

---

## 8. History and Audit Recording As Built

| Trigger | `event_type` | Fields set |
|---|---|---|
| Register created | `REGISTER_CREATED` | `to_status` |
| Register status changed by `PATCH` | `STATUS_CHANGED` | `from_status`, `to_status` |
| Entry created | `ENTRY_ADDED` | `to_status`, `related_reference_type`, `related_reference_id`, `notes` (entry number or party name) |
| Entry changed by `PATCH` | `ENTRY_UPDATED` | `from_status`, `to_status`, `related_reference_type`, `related_reference_id`, `notes` = `{"previous": {...}}` |
| Manual | Caller-supplied | Body fields |

Limits of what is recorded:

- No row stores the acting user or the request id. `TenantContext.user` is available to the handlers and is not used.
- Register edits other than a status change (name, statutory reference, notes, financial year) leave no history.
- `ENTRY_UPDATED` stores the replaced values, not the new ones; the new values are the current row.
- `event_at` is not set by automatic events.
- There is no central audit service (`backend/app/audit/*` are placeholders); this table is the only record.

---

## 9. Error Handling

Handlers raise `HTTPException` with a string `detail`. The handlers in `backend/app/core/exceptions.py` wrap it into `{detail, error{code, message, request_id}}`. The only database error caught is the `IntegrityError` in `create_register`; it is reported as a duplicate code whatever the violated constraint was. Other database errors reach the unhandled-exception handler and return the generic `500` body.

---

## 10. Target-State Items Not Yet Built

| Item | Status | Notes |
|---|---|---|
| Register definition catalogue with versions (MGT-1, MBP-1…4, SH-2, CHG-7, transfer, transmission, directors / KMP, deposits, securities) | Planned | Replaces free-text code / type; supplies field layout and statutory reference per version |
| Payload validation against the definition | Planned | Today only "is a JSON object" |
| Service layer (`app/services/registers/`) with the router kept thin | Planned | Package exists as an empty scaffold |
| Register builders that derive entries from PR-009, PR-010, PR-027 and PR-028 data | Planned | No other module imports the register models |
| Update hook after an approved filing (SRN recorded in PR-022) | Planned | Core flow step "Statutory register update" |
| Reconciliation between `GET /shareholders/register` (PR-010, computed) and stored MGT-1 entries | Planned | Two unreconciled representations exist |
| Source and party reference resolver with tenant checks | Planned | Strings are stored unchecked |
| Status lifecycle for registers and entries; strike-off with reason | Planned | |
| Maker-checker review of entries | Planned | |
| Actor on every history row; integration with the PR-048 audit trail | Planned | |
| Financial-year validation and `null` rejection in `update_register` | Planned | |
| Pagination on all list handlers | Planned | Flagged in `docs/audits/pr057-performance-query-hardening.md` |
| Export (Excel / PDF), print and rebuild jobs | Planned | Would need the worker infrastructure, which is also a placeholder |
| Permission codes through `core/rbac.py` | Planned | |

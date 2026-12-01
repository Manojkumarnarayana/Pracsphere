# PR-020-event-filing — BACKEND.md

## 1. Purpose

This document describes the backend of **PR-020 — Event-Based Filings**: the files that make up the module, what each model, schema, helper and handler does, which rules are actually enforced, and which target-state components are not built.

It reflects a static review of the working tree on 2026-10-03. No code was run.

---

## 2. Module Layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                         # includes event_filings_router under /api/v1
│   │   └── v1/
│   │       └── event_filings.py              # router, helpers, 10 handlers (484 lines)
│   ├── models/
│   │   ├── __init__.py                       # imports the three models
│   │   ├── event_filing_workspace.py         # EventFilingWorkspace
│   │   ├── event_filing_checklist_item.py    # EventFilingChecklistItem
│   │   └── event_filing_history.py           # EventFilingHistory
│   └── schemas/
│       └── event_filings.py                  # 9 Pydantic models
├── migrations/versions/
│   └── 0020_event_filing.py
└── tests/
    └── test_event_filing_models.py
```

There is no `services/`, `repositories/`, `workflows/`, `compliance/` or `audit/` code for this module. Those packages exist in the repository only as one- or two-line placeholders. The router talks to the SQLAlchemy session directly.

Shared dependencies used by the router: `app.api.deps.get_db`, `app.core.tenancy.get_tenant_context` / `TenantContext`, and the models `Entity`, `EntityFinancialYear`, `ComplianceItem` for link validation.

---

## 3. Models

| Class | Table | Notes |
| --- | --- | --- |
| `EventFilingWorkspace` | `event_filing_workspaces` | `TimestampMixin`; defaults `workspace_status="NOT_STARTED"`, `readiness_status="NOT_READY"` |
| `EventFilingChecklistItem` | `event_filing_checklist_items` | `TimestampMixin`; defaults `sort_order=0`, `required=True`, `completed=False`, `status="PENDING"` |
| `EventFilingHistory` | `event_filing_history` | `TimestampMixin`; nullable `user_id`, `event_at` |

No `relationship()` attributes, no model-level validators, no enums, no `__table_args__`. Column detail is in [DATABASE.md](DATABASE.md).

---

## 4. Schemas

`backend/app/schemas/event_filings.py`:

| Schema | Used by | Notes |
| --- | --- | --- |
| `EventFilingWorkspaceCreate` | `POST /event-filings` | `event_type` 2–100, `event_category` 2–80, `form_code` ≤ 80, statuses ≤ 40 with defaults |
| `EventFilingWorkspaceUpdate` | `PATCH /event-filings/{id}` | All optional; no `entity_id` |
| `EventFilingWorkspaceRead` | Responses | Extends `Create`, adds `id`; `from_attributes=True`; omits `tenant_id`, `created_at`, `updated_at` |
| `EventFilingTrackingRead` | `GET /event-filings/tracking` | Extends `WorkspaceRead`, adds `checklist_total` and `checklist_completed` (int, default `0`) |
| `EventFilingChecklistCreate` | `POST …/checklist` | `code` 2–100, `title` 2–240, `category` ≤ 80 |
| `EventFilingChecklistUpdate` | `PATCH …/checklist/{item_id}` | `completed`, `status`, references, `notes` only |
| `EventFilingChecklistRead` | Responses | Extends `Create`, adds `id`, `workspace_id` |
| `EventFilingHistoryCreate` | `POST …/history` | Contains a `user_id` field that the router ignores |
| `EventFilingHistoryRead` | Responses | Extends `Create`, adds `id`, `workspace_id`; omits `created_at` |

The schemas apply length limits only. No field validators, no enumerations, no cross-field checks.

---

## 5. Router: Helpers

`backend/app/api/v1/event_filings.py`, `router = APIRouter(tags=["event-filings"])`.

| Function | What it does |
| --- | --- |
| `require_admin(context)` | Raises 403 `Event filing administration permission required` unless `context.membership_role` is in `{"owner", "admin", "superuser"}` |
| `get_workspace_or_404(db, tenant_id, workspace_id)` | Selects the workspace by `id` **and** `tenant_id`; raises 404 `Event filing workspace not found` otherwise |
| `validate_links(db, tenant_id, entity_id, financial_year_id, compliance_item_id)` | Checks the entity exists in the tenant (400 `Invalid entity`); if given, checks the financial year matches tenant and entity (400 `Invalid financial year`) and the compliance item matches tenant and entity (400 `Invalid compliance item`) |

---

## 6. Router: Handlers

In declaration order.

| Handler | Route | What it does |
| --- | --- | --- |
| `list_event_filings` | `GET /event-filings` | Selects workspaces of the tenant; optional filters `entity_id`, `event_category` (upper-cased), `status` → `workspace_status` (upper-cased); orders by `event_date` descending; returns all rows |
| `list_event_filing_tracking` | `GET /event-filings/tracking` | Selects all workspaces of the tenant (by `event_date` descending); returns `[]` if none; otherwise runs one grouped query over checklist items of the tenant (`count(id)`, `sum(case(completed → 1))` per `workspace_id`) and returns `EventFilingTrackingRead` rows with `checklist_total` / `checklist_completed` (`0 / 0` when a workspace has no items) |
| `create_event_filing` | `POST /event-filings` | `require_admin`; `validate_links`; inserts the workspace with upper-cased `event_type`, `event_category`, `form_code`, `workspace_status`, `readiness_status`; `flush()`; inserts six default checklist items; inserts history `WORKSPACE_CREATED` with `to_status`; single `commit()` |
| `get_event_filing` | `GET /event-filings/{workspace_id}` | Returns `get_workspace_or_404` |
| `update_event_filing` | `PATCH /event-filings/{workspace_id}` | `require_admin`; loads the workspace; applies `model_dump(exclude_unset=True)` with upper-casing of `workspace_status`, `readiness_status`, `event_type`, `event_category`, `form_code`; if `workspace_status` changed, inserts history `WORKSPACE_STATUS_CHANGED` with `from_status` / `to_status`; commits |
| `list_checklist` | `GET …/checklist` | Verifies the workspace; selects items by `tenant_id` and `workspace_id`; orders by `sort_order` |
| `create_checklist_item` | `POST …/checklist` | `require_admin`; verifies the workspace; inserts an item with upper-cased `code`, `category`, `status` |
| `update_checklist_item` | `PATCH …/checklist/{item_id}` | `require_admin`; verifies the workspace; selects the item by `id`, `workspace_id`, `tenant_id` (404 `Checklist item not found`); applies the set fields, upper-casing `status` |
| `list_history` | `GET …/history` | Verifies the workspace; selects history by `tenant_id` and `workspace_id`; orders by `created_at` descending |
| `create_history` | `POST …/history` | `require_admin`; verifies the workspace; inserts a row with upper-cased `event_type`, `from_status`, `to_status`, caller's `event_at`, and `user_id=context.user.id` |

---

## 7. Validation and Business Rules Actually Enforced

Enforced:

1. Tenant scoping on every read and write.
2. Entity, financial-year and compliance-item ownership on **create**.
3. Field lengths from the schemas.
4. Upper-case normalisation of codes and statuses.
5. Atomic creation of workspace, default checklist and creation history.
6. Actor on manual history rows taken from the session, not the payload.
7. Immutable `entity_id`; immutable checklist `code`, `title`, `category`, `sort_order`, `required`.

Not enforced:

1. Ownership of `financial_year_id` / `compliance_item_id` on **update**.
2. Any vocabulary for `event_type`, `event_category`, `form_code` or any status.
3. Status transitions; a workspace can move from any status to any status.
4. Consistency between checklist completion and `readiness_status`, or between `completed` and `status` on an item.
5. `filing_due_date` not earlier than `event_date`.
6. Uniqueness of checklist codes or of workspaces per event.
7. Existence of the record named by `related_reference_type` / `related_reference_id`.
8. Rejection of explicit `null` for non-nullable columns in `PATCH`.
9. Locking after filing; optimistic concurrency on update.

---

## 8. Authorization as Built

- Every route depends on `get_tenant_context`, which requires a valid Bearer token and tenant membership (or superuser).
- `GET` routes have no further check: any member of the tenant, whatever their role, can read all event filings of the tenant.
- `POST` and `PATCH` routes call `require_admin`.
- `app.core.permissions.require_permission` (PR-004) and `app.core.rbac.require_permission_code` (PR-047) are not used by this router. No permission code for event filings exists in `backend/scripts/seed_permissions.py`.
- There is no entity-level or client-level access restriction and no maker-checker separation.

---

## 9. History and Audit Recording as Built

| Trigger | History row | `user_id` | `event_at` |
| --- | --- | --- | --- |
| Workspace created | `WORKSPACE_CREATED`, `to_status` | not set | not set |
| `workspace_status` changed via `PATCH` | `WORKSPACE_STATUS_CHANGED`, `from_status`, `to_status` | not set | not set |
| Manual `POST …/history` | caller's `event_type` | `context.user.id` | caller's value or null |
| `readiness_status` or any other workspace field changed | none | — | — |
| Checklist item created or updated | none | — | — |

`created_at` is the only reliable timestamp on automatic rows, and it is not returned by `EventFilingHistoryRead`. There is no call into a central audit service because none exists.

---

## 10. Error Handling

- The router raises `HTTPException` with string `detail`; `backend/app/core/exceptions.py` wraps it into the standard body (see [API.md](API.md) section 5).
- There is no `try` / `except` around `db.commit()`. Database errors (for example a foreign-key violation from an unknown `financial_year_id` in `PATCH`, or a `NOT NULL` violation) are not translated to 400 / 409; they fall through to the generic 500 response. The session is closed by `get_db`; an explicit rollback is not issued.
- No handler logs a domain event; only the shared access log line is produced.

---

## 11. Query Characteristics

The module contains ten `db.execute` calls across helpers and handlers. No query uses `limit`. `docs/audits/pr057-performance-query-hardening.md` records `MEDIUM - UNBOUNDED_QUERY`, `MEDIUM - PAGINATION` and `LOW - QUERY_EXECUTION` (the report's evidence says `db.execute=8`; the working tree now has ten) for `backend/app/api/v1/event_filings.py`. The tracking route avoids a per-workspace query by aggregating checklist counts in one grouped select, but that select is not limited to the listed workspaces' ids beyond the tenant filter. Every mutating checklist or history route runs one extra select to verify the workspace.

---

## 12. Target-State Items Not Yet Built

| Item | Description | Status |
| --- | --- | --- |
| Service layer | `EventFilingService` holding creation, transition and readiness logic so that source modules (directors, auditors, resolutions, charges, share capital) can open workspaces without going through HTTP | Planned |
| Repository | Tenant-scoped query helpers with pagination and filters | Planned |
| Event catalogue | Controlled event types and categories mapped to form codes | Planned |
| Rule resolution | Use the compliance engine (PR-014) to propose form code and due date and to record the rule version | Planned — `backend/app/compliance/*` are placeholders |
| Checklist templates | Derive the checklist from the form definition / rule instead of the hard-coded list in `create_event_filing()` | Planned |
| State machine | Enforced `workspace_status` transitions and derived `readiness_status` | Planned |
| Maker-checker | Submit / approve / reject through the workflow engine (PR-016) | Planned — `backend/app/workflows/*` are placeholders |
| Audit | Actor and timestamp on every automatic history row; history for checklist and field changes; central audit event (PR-048) | Planned |
| Link re-validation on update | Call `validate_links()` in `update_event_filing()` | Planned |
| Permission codes | Replace `require_admin` with permission checks from `app.core.rbac` | Planned |
| Pagination | `limit` / `offset` or cursor on the four list routes (workspaces, tracking, checklist, history) | Planned — `backend/app/core/pagination.py` is a placeholder |
| Domain events / workers | Emit "event filing created / due soon / overdue" for the calendar and reminders (PR-015) | Planned — no workers exist |

---

## 13. Addendum A: Work Order Services (v1 built)

Status: **Built (v1)**. Context in [SPEC.md](SPEC.md) section 14.

- `app/services/event_filing/playbooks.py` (Built): the system-shipped, versioned catalogue in code; `CHANGE_OF_NAME` v1 with its 14 steps and input fields; template lookup over `STANDARD_RESOLUTIONS` and `STANDARD_DOCUMENTS`, so generation does not depend on the tenant having installed the template library.
- `app/services/event_filing/work_orders.py` (Built): database-free rules: the status machine, dependency and progress rules, `enable_when` evaluation, merge-value assembly (system values, then job inputs, then supplied values, then entity master data last) and the minimal `.docx` writer.
- `app/api/v1/event_filing_work_orders.py` (Built): the endpoints in API section 8 plus step guards, task sync (one `WORK_ORDER_STEP` task per enabled step; completing or switching off a step completes or cancels its task; an assignee change moves open tasks), engagement `progress_percent` update when an engagement is linked, filing register write and audit. Registered before the existing event filing router.
- Maker-checker: the person who submitted for review (read from `SUBMITTED_FOR_REVIEW` history) cannot approve.
- Every mutation writes `event_filing_history` with `user_id` and `event_at` and a `SecurityAuditEvent` (module `EVENT_FILINGS`, target `EVENT_FILING_WORK_ORDER`).
- Not built: separate `documents.py` and `tasks_sync.py` modules (the logic lives in the router for v1), `require_permission` codes, PDF export, meeting and resolution linking for `MEETING` steps (v1 completes a `MEETING` step when its special resolution has been generated), tenant-editable playbooks. When several work orders share an engagement, its `progress_percent` is that of the work order changed last.

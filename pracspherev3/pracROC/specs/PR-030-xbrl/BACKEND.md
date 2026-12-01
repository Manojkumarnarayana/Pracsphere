# PR-030-xbrl — BACKEND.md

## 1. Purpose

This document describes the backend of the XBRL module as it exists: file layout, models, schemas, every router handler and helper, the validation service, the rules actually enforced, authorization, history recording and error handling, followed by the target-state components that are not built. Everything below was read from source on 2026-10-03; nothing was executed.

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                       includes xbrl_router under /api/v1
│   │   └── v1/xbrl.py                      12 routes, 6 helpers (689 lines)
│   ├── models/
│   │   ├── xbrl_workspace.py               XbrlWorkspace
│   │   ├── xbrl_fact_mapping.py            XbrlFactMapping
│   │   ├── xbrl_history.py                 XbrlHistory
│   │   ├── xbrl_validation_run.py          XbrlValidationRun
│   │   ├── xbrl_validation_result.py       XbrlValidationResult
│   │   ├── xbrl.py                         legacy scaffold, comment only
│   │   └── __init__.py                     imports the five models
│   ├── schemas/xbrl.py                     11 Pydantic models
│   └── services/xbrl/
│       ├── __init__.py                     empty
│       └── validation.py                   structural checks (247 lines)
├── migrations/versions/
│   ├── 0030_xbrl.py
│   └── 0052_compliance_xbrl_validation.py
└── tests/
    ├── test_xbrl_models.py
    └── test_compliance_xbrl_validation.py
```

Not present for this module: repository, worker, event emission, integration adapter, audit-log writer. `backend/app/services/financials/statement_import.py` (PR-031) imports `parse_number` from the XBRL validation service.

---

## 3. Models

Column detail is in [DATABASE.md](DATABASE.md). Notes that matter to the backend:

- `XbrlWorkspace` declares `UniqueConstraint("tenant_id", "entity_id", "financial_year_id", name="uq_xbrl_workspace_tenant_entity_fy")`; the router converts the resulting `IntegrityError` into 409.
- `XbrlFactMapping` carries review fields (`mapping_source`, `confidence`, `reviewed_by_user_id`, `reviewed_at`) with a comment stating that an automated suggestion stays `SUGGESTED` or `REVIEW_REQUIRED` until a person accepts it.
- `XbrlValidationRun` and `XbrlValidationResult` have docstrings describing them as one server-side pass and one failed or warning check.
- No model declares `relationship()`; handlers query children explicitly.

---

## 4. Schemas (`backend/app/schemas/xbrl.py`)

| Schema | Role | Notes |
|---|---|---|
| `XbrlWorkspaceCreate` | `POST /xbrl` body | Status strings with defaults; counters `ge=0`; lengths match the columns |
| `XbrlWorkspaceUpdate` | `PATCH /xbrl/{id}` body | All optional; no `entity_id` / `financial_year_id` |
| `XbrlWorkspaceRead` | Response | `from_attributes`; adds `id`, `created_at`, `updated_at` |
| `XbrlFactCreate` | `POST .../facts` body | `source_label` 1 – 240; `mapping_source` max 40; `confidence` 0 – 100 |
| `XbrlFactUpdate` | `PATCH /xbrl/facts/{id}` body | All optional; no `mapping_source` / `confidence` |
| `XbrlFactRead` | Response | Adds `id`, `workspace_id`, `reviewed_by_user_id`, `reviewed_at`, `updated_at` |
| `XbrlHistoryCreate` | `POST .../history` body | `event_type` max 80, no minimum length |
| `XbrlHistoryRead` | Response | Adds `id`, `workspace_id`, `created_at` |
| `XbrlValidationResultRead` | Response | Mirrors the result columns except `tenant_id` and timestamps |
| `XbrlValidationRunRead` | Response | Mirrors the run columns except `tenant_id`, `notes` and timestamps |
| `XbrlValidationReport` | Response | `run: XbrlValidationRunRead | None`, `results: list[...]` |

No schema constrains a status to an enumerated set.

---

## 5. Router (`backend/app/api/v1/xbrl.py`)

### 5.1 Module constants and helpers

| Name | What it does |
|---|---|
| `AUTOMATED_MAPPING_SOURCES = {"AI", "AI_SUGGESTED", "RULE_SUGGESTED"}` | Sources that may only propose a mapping |
| `require_admin(context)` | 403 unless `context.membership_role in {"owner", "admin", "superuser"}` |
| `get_workspace_or_404(db, tenant_id, workspace_id)` | Selects the workspace by id and tenant; 404 `XBRL workspace not found` |
| `validate_entity_and_fy(db, tenant_id, entity_id, financial_year_id)` | 400 `Invalid entity` unless the entity is in the tenant; 400 `Invalid financial year` unless the financial year is in the tenant and belongs to the entity |
| `list_workspace_facts(db, tenant_id, workspace_id)` | All facts of the workspace ordered by `source_label` |
| `refresh_fact_counts(workspace, facts)` | Sets `total_facts`, `mapped_facts` (concept present and status in `MAPPED_STATUSES`), `validated_facts` (`validation_status == "PASSED"`) and `mapping_status` (`NOT_STARTED` / `IN_PROGRESS` / `COMPLETED`) |
| `load_validation_report(db, tenant_id, workspace_id)` | Latest run by `run_at` and its results, or an empty report |

### 5.2 Handlers in router order

| Handler | Route | Behaviour |
|---|---|---|
| `list_xbrl` | `GET /xbrl` | Tenant filter plus optional `entity_id`, `financial_year_id`, `status` (upper-cased against `workspace_status`); newest first |
| `create_xbrl` | `POST /xbrl` | `require_admin`; `validate_entity_and_fy`; builds the row with status fields upper-cased; `flush()` inside `try` → 409 on `IntegrityError` (after `rollback()`); adds `WORKSPACE_CREATED` history; commit |
| `list_validation_runs` | `GET /xbrl/validation-runs` | Tenant filter, optional `workspace_id`, `limit` 1 – 1000 (default 200), newest `run_at` first |
| `get_xbrl` | `GET /xbrl/{workspace_id}` | `get_workspace_or_404` |
| `update_xbrl` | `PATCH /xbrl/{workspace_id}` | `require_admin`; applies `model_dump(exclude_unset=True)`; upper-cases non-empty status strings; writes `WORKSPACE_STATUS_CHANGED` when `workspace_status` changed; commit |
| `list_xbrl_facts` | `GET /xbrl/{workspace_id}/facts` | 404 check then `list_workspace_facts` |
| `create_xbrl_fact` | `POST /xbrl/{workspace_id}/facts` | `require_admin`; 404 check; downgrades automated-source mapped status to `SUGGESTED`; downgrades mapped status without concept to `UNMAPPED`; `validation_status` forced to `NOT_RUN`; sets reviewer and time when the stored status is mapped; `refresh_fact_counts`; commit. No history row |
| `update_xbrl_fact` | `PATCH /xbrl/facts/{fact_id}` | `require_admin`; selects the fact by id and tenant (404 `XBRL fact not found`); loads its workspace; drops `validation_status`, empty `mapping_status`, empty `source_label`; computes `content_changed`; applies fields; clears to `UNMAPPED` when the concept is empty (unless `NOT_APPLICABLE` / `EXCLUDED`); a concept without a status becomes `MAPPED` / `MANUAL` with `confidence = None`; records reviewer plus `FACT_MAPPING_ACCEPTED`, or clears reviewer plus `FACT_MAPPING_CLEARED`; resets `validation_status` to `NOT_RUN` when content changed; `refresh_fact_counts`; commit |
| `get_xbrl_validation` | `GET /xbrl/{workspace_id}/validation` | 404 check then `load_validation_report` |
| `run_xbrl_validation` | `POST /xbrl/{workspace_id}/validate` | `require_admin`; 404 check; `validate_facts`; inserts the run (`flush()` to obtain its id) and one result per finding; sets each fact's `validation_status` through `fact_validation_status`; sets workspace `validation_status` to the outcome status; `refresh_fact_counts`; writes `VALIDATION_RUN` history with the run id and a count summary; commit; returns the report |
| `list_xbrl_history` | `GET /xbrl/{workspace_id}/history` | 404 check; newest `created_at` first |
| `create_xbrl_history` | `POST /xbrl/{workspace_id}/history` | `require_admin`; 404 check; stores the event with `event_type`, `from_status`, `to_status` upper-cased |

The session is created with `autoflush=False` (`backend/app/core/database.py`), which is why `create_xbrl_fact` appends the new row to the fact list by hand before recounting and why `run_xbrl_validation` flushes explicitly before building results.

---

## 6. Validation service (`backend/app/services/xbrl/validation.py`)

Taxonomy-agnostic instance checks, run on the server so every client sees the same result.

| Code | Type | Severity | Applies to | Fails when |
|---|---|---|---|---|
| `MAPPING_PRESENT` | TAXONOMY | WARNING | every fact | no concept or status `UNMAPPED` |
| `MAPPING_REVIEWED` | BUSINESS_RULE | WARNING | every fact | status is `SUGGESTED`, `REVIEW_REQUIRED` or any other non-mapped status |
| `CONCEPT_FORMAT` | TAXONOMY | ERROR | mapped facts | concept does not match the QName pattern `^([A-Za-z_][\w.\-]*:)?[A-Za-z_][\w.\-]*$` |
| `VALUE_PRESENT` | MANDATORY | ERROR | mapped facts | empty `fact_value` |
| `CONTEXT_PRESENT` | MANDATORY | ERROR | mapped facts | empty `context_reference` |
| `UNIT_PRESENT` | MANDATORY | ERROR | mapped facts | numeric value and empty `unit_reference` |
| `NUMERIC_VALUE` | CALCULATION | ERROR | mapped facts | unit present and value not numeric |
| `DUPLICATE_FACT` | CALCULATION | CRITICAL | mapped facts | same concept and context (case-insensitive) reported with different values |

Mechanics: facts with status `NOT_APPLICABLE` or `EXCLUDED` are removed first (`is_excluded`). Each remaining fact counts 2 checks; a fact that passes the two always-on checks counts 6 more. `ValidationOutcome` exposes `findings`, `facts_checked`, `checks_run`, `passed_count` (= checks run − findings), `count(severity)`, `status` (`FAILED` if any ERROR or CRITICAL, else `WARNINGS` if any WARNING, else `PASSED`) and `fact_severity` (worst severity per fact). `fact_validation_status(severity)` maps none → `PASSED`, WARNING → `WARNING`, otherwise `FAILED`. `parse_number` accepts Indian digit grouping (`1,49,43,320`), spaces, bracketed negatives (`(9,804)`) and plain decimals; it returns `None` for non-numeric or non-finite input.

The check definitions are a Python constant, not versioned configuration. There is no taxonomy, calculation-linkbase, dimension or period check.

---

## 7. Validation and business rules enforced

See [SPEC.md](SPEC.md) section 5.4 for the list. All are enforced in the router or the service; none is enforced by the database beyond the unique constraint and foreign keys.

---

## 8. Authorization as built

`require_admin` is called at the top of every `POST` and `PATCH` handler before any query. Reads rely on `get_tenant_context` alone. `backend/app/core/permissions.py:require_permission` and `backend/app/core/rbac.py` are not used by this router, and no XBRL permission codes are seeded.

---

## 9. History and audit recording as built

| Event | Written by | `from_status` / `to_status` | Reference |
|---|---|---|---|
| `WORKSPACE_CREATED` | `create_xbrl` | — / `workspace_status` | — |
| `WORKSPACE_STATUS_CHANGED` | `update_xbrl` | previous / new `workspace_status` | — |
| `FACT_MAPPING_ACCEPTED` | `update_xbrl_fact` | previous / new `mapping_status` | `xbrl_fact`, fact id; notes `label -> concept` |
| `FACT_MAPPING_CLEARED` | `update_xbrl_fact` | previous / new `mapping_status` | `xbrl_fact`, fact id; notes `label (was concept)` |
| `VALIDATION_RUN` | `run_xbrl_validation` | previous / new workspace `validation_status` | `xbrl_validation_run`, run id; notes with counts |
| any | `create_xbrl_history` | caller supplied | caller supplied |

Not recorded: fact creation, edits that do not cross the mapped boundary, changes to `mapping_status`, `validation_status`, `prescutiny_status`, taxonomy or references on the workspace, and the actor of workspace-level events. There is no central audit log (`backend/app/audit/*` are placeholders).

---

## 10. Error handling

Handlers raise `HTTPException` with the messages listed in [API.md](API.md). The only caught database error is the `IntegrityError` on workspace creation. Any other database error (for example a `NOT NULL` violation from an explicit `null` in `PATCH /xbrl/{workspace_id}`) propagates to the global handler and becomes a 500 whose body carries only `Internal server error` and the request id, with no exception text.

---

## 11. Target-state components (not built)

| Component | Status | Proposal |
|---|---|---|
| `services/xbrl/taxonomy.py` — load and version MCA taxonomies, concept search | Planned | Tables `xbrl_taxonomies`, `xbrl_taxonomy_concepts`; loader behind an adapter |
| `services/xbrl/tagging.py` — contexts, units, dimensions, footnotes | Planned | Tables and validation against the taxonomy version |
| `services/xbrl/instance.py` — instance XML generation | Planned | Generates from accepted facts; stores through the document module as an immutable version |
| `services/xbrl/applicability.py` | Planned | Evaluates a versioned compliance rule and records the rule version |
| MCA validation / pre-scrutiny adapter | Planned | `backend/app/integrations/` behind an interface; sets `prescutiny_status` |
| Repository layer | Planned | Move queries out of the router |
| Background job for validation and generation | Planned | No worker infrastructure exists |
| Domain events (`xbrl.validated`, `xbrl.instance_generated`) | Planned | For annual filing and notifications |
| Central audit writes with actor, before and after | Planned | Depends on PR-048 |
| Permission codes (`xbrl.read`, `xbrl.manage`, `xbrl.review`, `xbrl.approve` proposed; see [SECURITY.md](SECURITY.md) section 4) | Planned | Replace `require_admin` |
| Maker-checker | Planned | Preparer column on facts; approver on workspace; separation check |

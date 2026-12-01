# PR-045-automation — BACKEND.md

## 1. Purpose

Backend reference for **PR-045 — Automation Engine** as found in the working tree on 2026-10-03: module
layout, models, schemas, every router handler and helper, the rules actually enforced, authorization,
history recording, error handling, and the engine components that the target state needs but that do not
exist. Static review only.

---

## 2. Module Layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                       # from app.api.v1.automation import router as automation_router
│   │   │                                   # api_router.include_router(automation_router, prefix=settings.api_prefix)
│   │   └── v1/automation.py                # 451 lines: 2 helpers, 9 handlers
│   ├── models/
│   │   ├── __init__.py                     # imports AutomationRule, AutomationRun, AutomationHistory
│   │   ├── automation_rule.py              # AutomationRule  → automation_rules
│   │   ├── automation_run.py               # AutomationRun   → automation_runs
│   │   └── automation_history.py           # AutomationHistory → automation_history
│   ├── schemas/automation.py               # 8 Pydantic classes
│   ├── workers/                            # PLACEHOLDERS — one comment line each
│   │   ├── celery_app.py  compliance_tasks.py  document_tasks.py
│   │   ├── mca_tasks.py   reminder_tasks.py    report_tasks.py
│   └── services/                           # no automation service
├── migrations/versions/0045_automation.py
└── tests/
    ├── test_automation_models.py           # 3 model tests
    └── test_billing_slice_reports.py       # 1 list_all_runs test (fakes in billing_slice_fakes.py)
```

Nothing under `backend/app/services/`, `repositories/`, `workflows/`, `integrations/` or `audit/` references
the automation models. `celery` and `redis` are in `backend/requirements.txt` / `pyproject.toml` but
`workers/celery_app.py` contains only `# worker celery_app`.

---

## 3. Models

All three inherit `TimestampMixin, Base` (`backend/app/models/base.py`): UUID primary key with
`default=uuid.uuid4`, `created_at` / `updated_at` with `datetime.utcnow`. Column detail in
[DATABASE.md](DATABASE.md).

| Class | Table | Notable declarations |
| --- | --- | --- |
| `AutomationRule` | `automation_rules` | `__table_args__ = (UniqueConstraint("tenant_id", "rule_code", name="uq_automation_rule_tenant_code"),)`; `tenant_id` FK CASCADE `index=True`; `entity_id` FK SET NULL `index=True`; `status` default `"DRAFT"`; `enabled` default `False` |
| `AutomationRun` | `automation_runs` | `tenant_id`, `rule_id` FK CASCADE `index=True`; `run_source` default `"SYSTEM"`; `status` default `"PENDING"`; `attempt_number` default 1; `retry_count` default 0 |
| `AutomationHistory` | `automation_history` | `tenant_id`, `rule_id` FK CASCADE `index=True`; `event_type` non-null |

No `relationship()` attributes, no hybrid properties, no validators.

---

## 4. Schemas (`backend/app/schemas/automation.py`)

| Class | Base | Role |
| --- | --- | --- |
| `AutomationRuleCreate` | `BaseModel` | create body; `rule_code` 2–100, `rule_name` 2–240, `trigger_type` / `action_type` ≤ 60 required, `status` default `"DRAFT"`, `enabled` default `False` |
| `AutomationRuleUpdate` | `BaseModel` | patch body; all optional; no `entity_id`, no `rule_code` |
| `AutomationRuleRead` | `AutomationRuleCreate` | `from_attributes=True`; adds `id`, `created_at`, `updated_at` |
| `AutomationRunCreate` | `BaseModel` | run body; `attempt_number ge=1`, `retry_count ge=0` |
| `AutomationRunRead` | `AutomationRunCreate` | adds `id`, `rule_id`, `created_at` |
| `AutomationHistoryCreate` | `BaseModel` | `event_type` ≤ 80 required |
| `AutomationHistoryRead` | `AutomationHistoryCreate` | adds `id`, `rule_id`, `created_at` |
| `AutomationRunListItem` | `AutomationRunRead` | adds `rule_name`, `rule_code`, `module_code` (`str \| None`) for the tenant-wide listing |

No `Literal` / `Enum` types, no JSON validators, no cross-field validators.

---

## 5. Router (`backend/app/api/v1/automation.py`)

`router = APIRouter(tags=["automation"])`. Dependencies: `get_db` (`app.api.deps`), `get_tenant_context`
(`app.core.tenancy`). Imports `Entity` for the tenant check and `IntegrityError` for the 409 mapping.

### 5.1 Helpers

| Function | Behaviour |
| --- | --- |
| `require_admin(context)` | raises `HTTPException(403, "Automation administration permission required")` unless `context.membership_role in {"owner", "admin", "superuser"}` |
| `get_rule_or_404(db, tenant_id, rule_id)` | `select(AutomationRule).where(id == rule_id, tenant_id == tenant_id)`; `scalar_one_or_none()`; raises `HTTPException(404, "Automation rule not found")` |

### 5.2 Handlers (router order)

| Handler | Route | What it does |
| --- | --- | --- |
| `list_rules` | `GET /automation/rules` | Builds `select(AutomationRule).where(tenant_id == context.tenant.id)`; adds `or_(ilike)` over `rule_code`, `rule_name`, `description`, `linked_reference_id` for `q`; equality filters for `entity_id`, `module_code.upper()`, `trigger_type.upper()`, `action_type.upper()`, `status.upper()` (query alias `status` → `rule_status`), `enabled`; `order_by(rule_name)`; returns all rows. |
| `create_rule` | `POST /automation/rules` (201) | `require_admin`; if `entity_id`, selects `Entity` by id and `tenant_id` else 400 `Invalid entity`; builds the row upper-casing `rule_code`, `module_code`, `trigger_type`, `action_type`, `status`; `db.flush()` inside `try` — `IntegrityError` → `db.rollback()` + 409 `Automation rule code already exists`; adds `AutomationHistory(AUTOMATION_RULE_CREATED, to_status=row.status)`; `commit`, `refresh`, return. |
| `get_rule` | `GET /automation/rules/{rule_id}` | `get_rule_or_404`. |
| `update_rule` | `PATCH /automation/rules/{rule_id}` | `require_admin`; `get_rule_or_404`; `previous_status = row.status`; `data = payload.model_dump(exclude_unset=True)`; upper-cases `module_code`, `trigger_type`, `action_type`, `status` when they are non-empty strings; `setattr` for every key; if `status` changed adds `AutomationHistory(AUTOMATION_RULE_STATUS_CHANGED, from_status, to_status)`; `commit`, `refresh`. |
| `list_runs` | `GET /automation/rules/{rule_id}/runs` | `get_rule_or_404`; `select(AutomationRun).where(tenant_id, rule_id).order_by(created_at.desc())`; returns all rows. |
| `create_run` | `POST /automation/rules/{rule_id}/runs` (201) | `require_admin`; `get_rule_or_404`; builds `AutomationRun` with `run_source.upper()`, `status.upper()` and the caller's timestamps, payloads, counters, errors; `flush`; adds `AutomationHistory(AUTOMATION_RUN_CREATED, related_reference_type="RUN", related_reference_id=str(row.id))`; `commit`, `refresh`. Does not touch the rule. |
| `list_all_runs` | `GET /automation/runs` | `select(AutomationRun, AutomationRule.rule_name, AutomationRule.rule_code, AutomationRule.module_code).join(AutomationRule, AutomationRule.id == AutomationRun.rule_id).where(AutomationRun.tenant_id == …, AutomationRule.tenant_id == …)`; optional `status.upper()`, `rule_id`, `created_at >= created_from`; `order_by(created_at.desc()).limit(limit).offset(offset)`; builds `AutomationRunListItem.model_validate(run)` and sets the three rule fields. Docstring: "Runs across every rule of the tenant, newest first, with the rule name." |
| `list_history` | `GET /automation/rules/{rule_id}/history` | `get_rule_or_404`; `select(AutomationHistory).where(tenant_id, rule_id).order_by(created_at.desc())`; returns all rows. |
| `create_history` | `POST /automation/rules/{rule_id}/history` (201) | `require_admin`; `get_rule_or_404`; builds `AutomationHistory` upper-casing `event_type`, `from_status`, `to_status`; `commit`, `refresh`. No automatic history for this write. |

Transactions: each handler commits once at the end; the history insert shares the transaction with the
rule / run insert, so both persist or neither does (except `create_rule`, where the 409 path rolls back).

---

## 6. Validation and Business Rules Actually Enforced

| Rule | Mechanism |
| --- | --- |
| `rule_code` unique per tenant | DB constraint `uq_automation_rule_tenant_code` → 409 |
| `entity_id` belongs to tenant (create only) | explicit query → 400 |
| Code normalisation to upper case | router, on create / update / run / history |
| String lengths and required fields | Pydantic `Field(min_length, max_length)` → 422 |
| `attempt_number ≥ 1`, `retry_count ≥ 0` | Pydantic `ge` → 422 |
| `limit` 1–1000, `offset ≥ 0` on `list_all_runs` | `Query(ge, le)` → 422 |
| Rule must exist in tenant before runs / history | `get_rule_or_404` |

Not enforced: trigger / action / status vocabularies, status transitions, JSON validity of the two config
columns, `schedule_expression` syntax, `timezone` validity, `enabled` / `status` consistency, run timestamp
ordering, `linked_reference_*` existence, `entity_id` on update (not updatable at all), `null` for non-null
columns on `PATCH`.

---

## 7. Authorization as Built

- Reads (`list_rules`, `get_rule`, `list_runs`, `list_all_runs`, `list_history`): any authenticated tenant
  member (or superuser).
- Writes (`create_rule`, `update_rule`, `create_run`, `create_history`): `require_admin` role set.
- `backend/app/core/permissions.py:require_permission` and `backend/app/core/rbac.py:require_permission_code`
  are not used here, and no `automation.*` permission code is seeded. PR-056 recorded this guard as
  `INFO AUTHORIZATION — privileged membership-role bypass/guard present; confirm this is intentional`.

---

## 8. History / Audit Recording as Built

Three automatic `AutomationHistory` rows (see table in SPEC.md §5.6). Observations:

- No `user_id` / actor column exists on the model, so `context.user` is never recorded.
- `event_at` is left `None` on system rows; only `created_at` dates them.
- `enabled` toggles, configuration, schedule, linkage and owner changes produce no history.
- `create_history` is an open insert for admins; `create_run` is the only "run" producer.
- No call into a central audit log (`backend/app/audit/*` are placeholders), no outbox / event emission.

---

## 9. Error Handling

- `HTTPException` with the messages listed in [API.md](API.md) §5; rendered by
  `backend/app/core/exceptions.py` as `detail` + `error{code,message,request_id}`.
- `IntegrityError` is caught only in `create_rule`. In `update_rule` a `NOT NULL` violation (explicit `null`
  in the patch) or any other DB error propagates to `unhandled_exception_handler` → 500 with the generic
  body and a server-side log line.
- No custom exception classes, no retry on serialization failures.

---

## 10. Target-State Components Not Yet Built (`Planned`)

| Component | Proposed location | Responsibility |
| --- | --- | --- |
| Vocabulary and config schemas | `backend/app/schemas/automation.py` (`Literal` types) + `app/automation/config_schemas.py` | Validate `trigger_type` / `action_type`; parse and validate `trigger_config_json` / `action_config_json` per type; store `config_version` |
| `AutomationService` | `backend/app/services/automation_service.py` | Lifecycle transitions, `enabled` / `status` consistency, history with actor, `last_run_at` / `next_run_at` maintenance, test-run and run-now |
| Trigger evaluator | `backend/app/workers/automation_tasks.py` (new) | Subscribe to module events (`docs/architecture/event-driven-design.md`), scan due dates via PR-014 / PR-015, match `ACTIVE` + `enabled` rules, create `PENDING` runs idempotently |
| Scheduler | `backend/app/workers/celery_app.py` beat or equivalent | Parse `schedule_expression` in `timezone`, compute `next_run_at`, enqueue runs |
| Action dispatcher + adapters | `backend/app/workflows/` / `backend/app/integrations/` | One adapter per `action_type` (`work_tasks`, `compliance_reminder_rules`, `notifications`, `communication_messages`, webhook through PR-046 `integration_connections`); never a direct provider call from the router |
| Retry / escalation policy | service + worker | Back-off, max attempts per rule, escalation notification to `owner_reference`, `run_source = RETRY` |
| Audit emission | `backend/app/audit/*` | Audit event on create / activate / pause / run / retry / cancel with actor and request id |
| Repository | `backend/app/repositories/automation.py` | Bounded, tenant-scoped queries shared by API and workers |
| Pagination | router | `limit` / `offset` on `list_rules`, `list_runs`, `list_history` |

Until these exist, the router is a CRUD façade over three tables and the words "trigger", "action",
"schedule" and "retry" in the data model describe intent, not behaviour.

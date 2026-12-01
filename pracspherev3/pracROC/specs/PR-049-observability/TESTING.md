# PR-049-observability — TESTING.md

## 1. Purpose

Inventory of the tests that exist for the observability batch and for the instrumentation it relies
on, the coverage gaps, the tests required for acceptance, the commands and a manual smoke script.
**Nothing was executed in this review (2026-10-03); no pass / fail status is claimed for any test.**

---

## 2. Test inventory as built

### 2.1 Module tests

`backend/tests/test_observability_models.py` — constructs ORM objects only; no database session.

| Test | Asserts |
|---|---|
| `test_observability_service_is_tenant_scoped` | `ObservabilityService(tenant_id, service_code="API", service_name=...)` keeps `tenant_id` |
| `test_observability_metric_links_service` | `ObservabilityMetric(..., metric_value=Decimal("42.5"))` keeps `service_id` |
| `test_observability_job_is_tenant_scoped` | `ObservabilityJobRun(tenant_id, job_code="REMINDER_DISPATCH")` keeps `tenant_id` |
| `test_observability_error_links_service` | `ObservabilityError(..., error_type="RuntimeError", message="example")` keeps `service_id` |
| `test_observability_alert_links_service` | `ObservabilityAlert(..., alert_type="LATENCY_HIGH", summary=...)` keeps `service_id` |

`backend/tests/test_observability_tenant_isolation.py` — reads the router as text
(`Path("app/api/v1/observability.py")`, so it must run with `backend/` as the working directory).

| Test | Asserts |
|---|---|
| `test_observability_api_filters_tenant` | the five strings `Observability<Model>.tenant_id == context.tenant.id` for Service, Metric, JobRun, Error, Alert appear in the source (History is not checked) |

### 2.2 Hardening tests that cover this module

| File | Test | What it checks for observability |
|---|---|---|
| `backend/tests/test_validation_contracts.py` | `test_observability_uptime_rejects_above_100` | `ObservabilityServiceCreate(uptime_percent=Decimal("101"))` raises `ValidationError` |
| `backend/tests/test_privileged_route_guards.py` | `test_recent_privileged_modules_have_guard_markers` | `observability.py` contains one of the guard markers (`require_observability_admin(` is listed) |
| `backend/tests/test_recent_query_index_markers.py` | `test_recent_tenant_models_index_tenant_id` | `observability_service.py` contains `tenant_id` and `index=True` |
| `backend/tests/test_recent_foreign_key_policies.py` | `test_recent_migrations_use_explicit_delete_policies`, `test_recent_migrations_index_tenant_id` | `0049_observability.py` contains `ondelete=`, `tenant_id` and `create_index` |
| `backend/tests/test_performance_query_hardening.py` | `test_recent_history_endpoints_are_bounded` | `observability.py` declares `/history` and therefore must contain `.limit(` |
| `backend/tests/test_api_contract_hardening.py` | `test_hardening_routes_exist_in_openapi` | at least one OpenAPI path starts with `/api/v1/observability` |
| `backend/tests/test_frontend_route_hygiene.py` | `test_recent_hardening_routes_are_present` | `#observability` appears in `App.tsx` |
| `backend/tests/test_frontend_ux_accessibility_hardening.py` | `test_recent_frontend_pages_use_table_row_keys` | `ObservabilityDashboardPage.tsx` exists and every `<Table` has `rowKey=` |
| `backend/tests/test_security_auth_hardening.py`, `test_integration_hardening.py`, `test_database_integrity_hardening.py`, `test_enterprise_audit_baseline.py` | (inventory lists) | presence of the router / migration / route prefix in the audit inventories |

### 2.3 Instrumentation tests (PR-001 foundation; relied on by this batch)

`backend/tests/test_foundation.py` (fixture `probe_client` and fake sessions `HealthyDb` / `BrokenDb` defined in the file; `api_client` comes from `backend/tests/conftest.py`):

| Test | Asserts |
|---|---|
| `test_every_response_carries_a_request_id` | `X-Request-ID` present on responses |
| `test_caller_supplied_request_id_is_echoed` | a safe supplied ID is returned unchanged |
| `test_unsafe_request_id_is_replaced` (parametrised) | IDs failing the regex are replaced |
| `test_request_id_is_available_to_handlers_and_cleared_afterwards` | `ContextVar` set during a request and reset after |
| `test_request_id_header_is_exposed_to_browsers` | CORS `expose_headers` includes `X-Request-ID` |
| `test_http_error_keeps_detail_and_adds_error_object` | `{detail, error{code,message,request_id}}` |
| `test_unhandled_error_returns_generic_500` | generic body; stack logged |
| `test_unhandled_error_response_keeps_security_and_cors_headers` | middleware ordering |
| `test_json_log_line_carries_request_id_and_context` | `JsonFormatter` fields incl. `request_id`, `tenant_id` extra, UTC timestamp |
| `test_sensitive_context_is_redacted` (parametrised: `password`, `new_password`, `refresh_token`, `Authorization`, `jwt_secret`, `api_key`) | `[REDACTED]` in both formatters |
| `test_configure_logging_installs_one_handler` | idempotent handler install; unknown level → INFO |
| `test_each_request_is_logged_once_without_query_string` | one `app.request` record with `method`, `path`, `status`, `duration_ms`, matching `request_id`; query string absent |
| `test_legacy_health_endpoint_is_unchanged` | `GET /health` body |
| `test_liveness_does_not_touch_the_database` | `/health/live` 200 with `BrokenDb` |
| `test_readiness_reports_ready_when_database_answers` | `/health/ready` 200 body |
| `test_readiness_fails_closed_without_leaking_details` | 503, `{"database": "unavailable"}`, no secrets in text |
| `test_health_probes_require_no_authentication` | all four probe paths 200 without a token |

`backend/tests/test_settings_tenant_settings.py::test_system_health_reports_live_probe_results` —
monkeypatches `probe_database` / `probe_redis` / `probe_storage`, calls `settings_api.get_system_health`
directly and asserts component statuses `{"API": "HEALTHY", "DATABASE": "HEALTHY", "REDIS": "DOWN",
"STORAGE": "HEALTHY"}`, `environment`, `api_version` and per-component `latency_ms`.

### 2.4 Frontend

`frontend/src/App.test.tsx` has no observability case. `frontend/e2e/pr053-*.spec.ts` do not open
`#observability`. No unit test for either page.

---

## 3. Coverage gaps

1. No test calls any `/api/v1/observability/*` route through a client; 201 / 403 / 404 / 409 paths,
   upper-casing, filters and ordering are untested.
2. `require_observability_admin` is never exercised against a `member` context.
3. History writes (`SERVICE_CREATED`, `SERVICE_HEALTH_CHANGED`, `ALERT_CREATED`,
   `ALERT_STATUS_CHANGED`) are untested; `ObservabilityHistory` has no model test.
4. Tenant isolation is asserted by string search, not by data.
5. Schema tests cover one bound (`uptime_percent > 100`); negative latency, `attempt_number = 0`,
   short `service_code` are untested.
6. No migration round-trip test; the model / migration index drift is undetected.
7. No frontend rendering tests; no e2e for dashboard → details navigation.
8. No test guards against `SystemHealthPage` remaining a `PendingScreen`.

---

## 4. Required tests for acceptance (Planned)

| Area | Test (proposed name) | Expectation |
|---|---|---|
| API | `test_create_service_uppercases_and_returns_201` | code / env / status upper-cased; history row written |
| API | `test_create_service_duplicate_code_returns_409` | second post same code → 409 `conflict` |
| API | `test_update_service_health_change_writes_history` | `SERVICE_HEALTH_CHANGED` with from / to |
| API | `test_alert_status_patch_writes_history` | `ALERT_STATUS_CHANGED` |
| API | `test_metric_with_foreign_service_returns_404` | tenant B `service_id` → 404 |
| API | `test_list_filters_and_aliases` | `status` alias on jobs / alerts; `health_status` upper-casing; `enabled=false` |
| API | `test_history_limit_500` | 501 rows → 500 returned, newest first |
| Authorization | `test_member_cannot_mutate_observability` | all six write routes → 403 for `member` |
| Authorization | `test_superuser_passes_observability_guard` | `membership_role="superuser"` accepted |
| Tenant isolation | `test_observability_lists_are_tenant_scoped` | rows seeded in two tenants; each tenant sees only its own |
| Validation | `test_schema_bounds` | negative `latency_ms`, `attempt_number=0`, 1-char `service_code` → 422 |
| Migration | `test_0049_upgrade_downgrade_roundtrip` | tables / indexes created and dropped (requires DB) |
| Instrumentation | existing `test_foundation.py` suite stays green when the error sink is added |
| Frontend | `ObservabilityDashboardPage.test.tsx` | counters and table from mocked `listObservabilityServices` / `listObservabilityAlerts` |
| Frontend | `ObservabilityServiceDetailsPage.test.tsx` | loading, loaded and 404 branches |
| e2e | `pr049-observability.spec.ts` | login → `#observability` → click service → details renders |

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_observability_models.py tests/test_observability_tenant_isolation.py -q
cd backend && python -m pytest tests/test_validation_contracts.py tests/test_privileged_route_guards.py tests/test_recent_query_index_markers.py -q
cd backend && python -m pytest tests/test_foundation.py tests/test_settings_tenant_settings.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

`test_observability_tenant_isolation.py` uses a relative path, so run pytest from `backend/`.
None of these commands was run for this document.

---

## 6. Manual smoke script

1. Start PostgreSQL (5436), Redis (6390), MinIO (9010) via `docker-compose.dev.yml`; run
   `alembic upgrade head`; start the API (`uvicorn app.main:app --reload --port 8010`) and the
   frontend (`npm run dev`, 5190).
2. Log in as an owner / admin; note the `X-Tenant-ID`.
3. `POST /api/v1/observability/services` for `API`, `DATABASE`, `WORKER` with mixed-case values;
   confirm 201 and upper-cased fields; repeat one → 409.
4. `PATCH` `WORKER` to `health_status: degraded`; `GET /observability/history` shows
   `SERVICE_HEALTH_CHANGED UNKNOWN → DEGRADED`.
5. `POST /observability/alerts` linked to `WORKER` with `severity: critical`; `PATCH` to
   `status: acknowledged` then `resolved`; history shows two `ALERT_STATUS_CHANGED` rows.
6. `POST /observability/errors` with `request_reference` set to an `X-Request-ID` copied from a
   previous response; confirm it lists under `GET /observability/errors?service_id=<WORKER id>`.
7. Log in as a plain member; repeat step 3 → 403; `GET` routes still succeed.
8. Second tenant: `GET /observability/services` returns none of the above; `POST /observability/metrics`
   with tenant A's `service_id` → 404.
9. Open `#observability`: counters 3 / 1 healthy / 1 degraded / … ; search `work`; click WORKER →
   details show the alert and the error.
10. Open `#settings/system-health`: currently the placeholder (record as a failing criterion).
11. Stop Redis; `GET /api/v1/settings/system-health` shows `REDIS: DOWN`; `GET /api/v1/health/ready`
    still 200 (Redis is not part of readiness); stop PostgreSQL → `/health/ready` 503, `/health/live` 200.
12. Inspect the API stderr: one JSON line per request with `request_id`, no query strings, and a
    stack trace for any forced 500.

---

## 7. Test data needs

- Two tenants, each with one `owner` / `admin` and one `member` user.
- Service codes covering each intended health value; at least one `enabled=false` service.
- Alerts in each status; errors with and without `service_id`; ≥ 501 history rows for the limit test.
- Fake `HealthyDb` / `BrokenDb` sessions (already in `test_foundation.py`) and monkeypatched probes
  (already in `test_settings_tenant_settings.py`) for instrumentation tests without live dependencies.

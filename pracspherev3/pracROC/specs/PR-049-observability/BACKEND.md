# PR-049-observability — BACKEND.md

## 1. Purpose

Describe the backend of the observability batch as it exists in the working tree on 2026-10-03:
module layout, models, schemas, every router handler and helper, the rules actually enforced,
authorization, history recording and error handling — and, separately, the instrumentation modules
the batch relies on but does not own. Target-state items that are not built are marked `Planned`.

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                       # line 58 import, line 140 include (prefix /api/v1)
│   │   └── v1/
│   │       ├── observability.py            # 573 lines, 14 routes, 2 helpers      ← this batch
│   │       ├── health.py                   # /health, /api/v1/health{,/live,/ready}, probe_* helpers
│   │       └── settings.py                 # get_system_health (line 534) reuses the probes
│   ├── core/
│   │   ├── logging.py                      # configure_logging, JsonFormatter, TextFormatter, RequestIdFilter, redaction
│   │   ├── middleware.py                   # RequestContextMiddleware, resolve_request_id, access log
│   │   ├── exceptions.py                   # error_response, register_exception_handlers
│   │   ├── config.py                       # log_level, log_format, redis_url, storage_endpoint
│   │   └── tenancy.py                      # TenantContext, get_tenant_context
│   ├── models/
│   │   ├── observability_service.py
│   │   ├── observability_metric.py
│   │   ├── observability_job_run.py
│   │   ├── observability_error.py
│   │   ├── observability_alert.py
│   │   ├── observability_history.py
│   │   └── __init__.py                     # lines 291–296 import the six classes
│   ├── schemas/
│   │   └── observability.py                # 13 Pydantic models
│   └── workers/                            # celery_app.py, *_tasks.py — 2-line placeholders (no queue)
├── migrations/versions/0049_observability.py
└── tests/
    ├── test_observability_models.py
    └── test_observability_tenant_isolation.py
```

There is no service layer, repository, event bus or worker for this module; the router talks to
SQLAlchemy directly. `backend/app/services/`, `repositories/`, `workers/` contain placeholders for
this area.

---

## 3. Models

Six declarative classes on `Base` + `TimestampMixin` (`backend/app/models/base.py`). Column detail
is in `DATABASE.md`. Model-level facts worth knowing when coding:

- Only `tenant_id` (all six) and `service_id` (metrics, errors, alerts) carry `index=True`; the
  migration creates five further indexes the models do not declare.
- `ObservabilityService.__table_args__` declares `UniqueConstraint("tenant_id", "service_code",
  name="uq_observability_service_tenant_code")`.
- Python-side defaults: `health_status="UNKNOWN"`, `enabled=True`, job `status="PENDING"`,
  `attempt_number=1`, `retry_count=0`, error `severity="ERROR"`, alert `severity="WARNING"`,
  alert `status="OPEN"`; the migration mirrors them as `server_default`.
- No `relationship()` attributes; joins are done by explicit queries (none exist today).

---

## 4. Schemas — `backend/app/schemas/observability.py`

| Model | Role | Notable constraints |
|---|---|---|
| `ObservabilityServiceCreate` | POST body | `service_code` 2–100, `service_name` 2–240, `health_status` default `"UNKNOWN"`, `latency_ms ≥ 0`, `uptime_percent` 0–100 |
| `ObservabilityServiceUpdate` | PATCH body | same fields optional, no `service_code` |
| `ObservabilityServiceRead` | response | `Create` + `id`, `from_attributes=True` |
| `ObservabilityMetricCreate` / `Read` | | `metric_name` 1–180, `metric_value: Decimal` required |
| `ObservabilityJobRunCreate` / `Read` | | `job_code` 1–140, `attempt_number ≥ 1`, `retry_count ≥ 0`, `duration_ms ≥ 0` |
| `ObservabilityErrorCreate` / `Read` | | `error_type` 1–140, `message` required, `severity` default `"ERROR"` |
| `ObservabilityAlertCreate` / `Update` / `Read` | | `alert_type` 1–120, `summary` 2–500, `severity` default `"WARNING"`, `status` default `"OPEN"` |
| `ObservabilityHistoryRead` | response | explicit fields; no `Create` schema (history is never posted) |

All status-like fields are plain `str` with `max_length=40`; there is no `Literal` or `Enum`.
Read models omit `tenant_id`, `created_at`, `updated_at`.

---

## 5. Router — `backend/app/api/v1/observability.py`

`router = APIRouter(tags=["observability"])`. Dependencies on every handler:
`db: Session = Depends(get_db)` and `context: TenantContext = Depends(get_tenant_context)`.

### 5.1 Helpers

| Function | Behaviour |
|---|---|
| `require_observability_admin(context)` | raises `HTTPException(403, "Observability administration permission required")` unless `context.membership_role in {"owner", "admin", "superuser"}` |
| `get_service_or_404(db, tenant_id, service_id)` | `select(ObservabilityService).where(id == service_id, tenant_id == tenant_id)`; `scalar_one_or_none()`; raises `HTTPException(404, "Observability service not found")` |

### 5.2 Handlers (router order)

| Handler | Route | What it does |
|---|---|---|
| `list_services` | `GET /observability/services` | tenant filter; optional `q` (`ilike` on code / name / endpoint via `or_`), `environment.upper()`, `health_status.upper()`, `enabled`; `order_by(service_name)`; returns all rows |
| `create_service` | `POST /observability/services` | admin; builds row with `service_code.upper()`, `component_type` / `environment` upper-cased if present, `health_status.upper()`; `db.flush()` inside `try` — `IntegrityError` → `db.rollback()` + 409; adds `ObservabilityHistory(SERVICE_CREATED, SERVICE, str(row.id), to_status=health_status)`; `commit`, `refresh`, return |
| `get_service` | `GET /observability/services/{service_id}` | `get_service_or_404` |
| `update_service` | `PATCH /observability/services/{service_id}` | admin; `get_service_or_404`; `data = payload.model_dump(exclude_unset=True)`; upper-cases `component_type`, `environment`, `health_status` when non-empty strings; `setattr` loop; if `health_status` changed adds history `SERVICE_HEALTH_CHANGED` with `from_status` / `to_status`; commit |
| `list_metrics` | `GET /observability/metrics` | tenant filter; optional `service_id`, exact `metric_name`; `order_by(captured_at.desc().nullslast(), created_at.desc())` |
| `create_metric` | `POST /observability/metrics` | admin; validates `service_id` via `get_service_or_404` when given; insert; commit; no history |
| `list_jobs` | `GET /observability/jobs` | tenant filter; `q` (`ilike` on job_code / job_name / queue_name), `status` (`Query(alias="status")` → `job_status.upper()`); `order_by(created_at.desc())` |
| `create_job_run` | `POST /observability/jobs` | admin; `job_code.upper()`, `status.upper()`; insert; commit; no history |
| `list_errors` | `GET /observability/errors` | tenant filter; `service_id`, `severity.upper()`; `order_by(occurred_at.desc().nullslast(), created_at.desc())` |
| `create_error` | `POST /observability/errors` | admin; validates `service_id`; `severity.upper()`; insert; commit; no history |
| `list_alerts` | `GET /observability/alerts` | tenant filter; `service_id`, `severity.upper()`, `status` alias → `alert_status.upper()`; `order_by(triggered_at.desc().nullslast(), created_at.desc())` |
| `create_alert` | `POST /observability/alerts` | admin; validates `service_id`; `alert_type.upper()`, `severity.upper()`, `status.upper()`; `flush`; history `ALERT_CREATED` with `to_status`; commit |
| `update_alert` | `PATCH /observability/alerts/{alert_id}` | admin; inline tenant-scoped select → 404 `"Observability alert not found"`; upper-cases `severity`, `status`; `setattr` loop; history `ALERT_STATUS_CHANGED` when status changed; commit |
| `list_history` | `GET /observability/history` | tenant filter; `order_by(created_at.desc()).limit(500)` |

`db.execute` appears 8 times, which PR-057 flagged as LOW `QUERY_EXECUTION` ("review for
repeated-query patterns"); none of the handlers queries in a loop.

---

## 6. Validation and business rules actually enforced

1. Pydantic length / range bounds listed in §4 (422 on violation, with submitted values stripped
   from the error body by `core/exceptions.py`).
2. Upper-casing of codes and status-like fields (see §5.2).
3. Per-tenant uniqueness of `service_code` (409).
4. In-tenant existence of a referenced `service_id` (404).
5. `service_code` immutable after creation (absent from the update schema).
6. History rows for the four events in §7.

Not enforced (Planned): vocabulary membership for any status / severity; alert transition order;
server-side stamping of `acknowledged_at` / `resolved_at` / `last_healthy_at` / `last_failure_at`;
`duration_ms` consistency with `started_at` / `completed_at`; JSON validity of `*_json` fields;
pagination; rate limiting of telemetry posts.

---

## 7. History / audit recording as built

| Trigger | `event_type` | `subject_type` | `from_status` | `to_status` |
|---|---|---|---|---|
| `create_service` | `SERVICE_CREATED` | `SERVICE` | — | `health_status` |
| `update_service` with changed `health_status` | `SERVICE_HEALTH_CHANGED` | `SERVICE` | previous | new |
| `create_alert` | `ALERT_CREATED` | `ALERT` | — | `status` |
| `update_alert` with changed `status` | `ALERT_STATUS_CHANGED` | `ALERT` | previous | new |

`subject_reference = str(row.id)`; `event_at`, `details_json`, `notes` are left `NULL`; no actor is
recorded. History and subject rows share one transaction (history is added before `commit()`).
No `SecurityAuditEvent` (PR-048) is written by this module.

---

## 8. Authorization as built

Reads: any tenant member (`get_tenant_context` succeeds). Writes: `require_observability_admin`
(role tier). A superuser who is **not** a member of the tenant bypasses the membership check in
`get_tenant_context` and receives `membership_role="superuser"`, so passes the guard. A superuser who
**is** a member gets that membership's role (`membership.role if membership else "superuser"`), so a
superuser holding a plain `member` membership is refused by the guard. Neither `core/permissions.py:require_permission`
nor `core/rbac.py:require_permission_code` is used; no `observability.*` permission code is seeded.
PR-056 recorded this as INFO `AUTHORIZATION` ("privileged membership-role bypass/guard present").

---

## 9. Error handling

- Module raises `HTTPException` 403 / 404 / 409 only; everything else is Pydantic 422 or the
  generic 500.
- `create_service` is the only handler that catches an exception (`IntegrityError` → rollback → 409).
  Other integrity failures (for example a `service_id` pointing at a row deleted between the check
  and the insert) surface as 500 via `RequestContextMiddleware`, which logs the stack and returns
  `{"detail": "Internal server error", "error": {"code": "internal_error", "request_id": ...}}`.
- All responses, including errors, carry `X-Request-ID`.

---

## 10. Instrumentation modules (built, outside this module)

| Module | What it provides |
|---|---|
| `backend/app/core/logging.py` | `configure_logging(level, log_format)` installs one named `StreamHandler("pracroc")` on the root logger (idempotent); `JsonFormatter` emits `{timestamp, level, logger, message, request_id, …extra, exception?}`; `TextFormatter` for `LOG_FORMAT=text`; `RequestIdFilter` stamps `record.request_id` from the `request_id_var` `ContextVar`; `_context()` copies `extra=` fields and replaces values whose key contains `password`, `secret`, `token`, `authorization`, `cookie`, `api_key` with `[REDACTED]` |
| `backend/app/core/middleware.py` | `RequestContextMiddleware` (pure ASGI): `resolve_request_id` keeps a supplied `X-Request-ID` matching `^[A-Za-z0-9._-]{8,128}$`, else `uuid4().hex`; stores it in `scope["state"]` and the `ContextVar`; injects the header on `http.response.start`; on an escaped exception logs `"Unhandled error"` with stack and sends `internal_error_response` unless headers were already sent; `finally` logs one `app.request` INFO line with `method`, `path` (no query string), `status`, `duration_ms`, `client` |
| `backend/app/core/exceptions.py` | `ERROR_CODES` map, `error_response`, `internal_error_response`, handlers for `StarletteHTTPException`, `RequestValidationError` (drops `input`), bare `Exception` |
| `backend/app/api/v1/health.py` | `SERVICE_NAME = "pracroc-backend"`, `PROBE_TIMEOUT_SECONDS = 1.0`; `ProbeResult(code, name, healthy, latency_ms)`; `probe_database(db)` (`SELECT 1`), `probe_redis()` and `probe_storage()` (TCP connect to `settings.redis_url` / `settings.storage_endpoint`); routes `health`, `api_health`, `liveness`, `readiness` |
| `backend/app/api/v1/settings.py:get_system_health` | member-authenticated; returns `SystemHealthRead` with components `API` (always `HEALTHY`), `DATABASE`, `REDIS`, `STORAGE` (`HEALTHY` / `DOWN` + latency), `environment=settings.app_env`, `api_version=request.app.version`, `checked_at` |
| `backend/app/core/config.py` | `log_level: str = "INFO"`, `log_format: str = "json"` (pydantic-settings; env `LOG_LEVEL`, `LOG_FORMAT`, not in `.env.example`) |
| `backend/app/main.py` | calls `configure_logging(settings.log_level, settings.log_format)` at import; registers handlers; adds `RequestContextMiddleware` innermost, security headers, CORS exposing `X-Request-ID` |

---

## 11. Target-state items not yet built (`Planned`)

| Item | Intent |
|---|---|
| `backend/app/services/observability_service.py` (proposal) | move upper-casing, vocabulary validation, transition rules and history writing out of the router |
| Error sink | `RequestContextMiddleware` / `unhandled_exception_handler` persist an `ObservabilityError` (`request_reference = request_id`, `route_reference = path`, `fingerprint = hash(type + route)`) — must not itself raise or block the response |
| Probe recorder | a scheduled job or the `get_system_health` call upserts `observability_services` rows (`API`, `DATABASE`, `REDIS`, `STORAGE`) and writes `SERVICE_HEALTH_CHANGED` history on transitions |
| Job telemetry hook | when `backend/app/workers/*` gain a real queue, each task writes an `ObservabilityJobRun` row at start and completion |
| Vocabularies | `Literal[...]` in schemas + `CheckConstraint`s in a follow-up migration; reconcile `UNHEALTHY` with the probe's `DOWN` |
| Pagination | `limit` / `offset` with a 200-row cap on all list endpoints; index `(tenant_id, created_at)` on history |
| Permission codes | `observability.read` / `observability.manage` via PR-047 `require_permission_code`; seed in `backend/scripts/seed_permissions.py` |
| Retention | purge metrics / errors older than a configurable window |
| Alert notifications | emit a PR-015 / PR-037 notification on `ALERT_CREATED` for `ERROR` / `CRITICAL` |

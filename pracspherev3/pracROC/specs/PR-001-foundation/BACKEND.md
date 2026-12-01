# PR-001-foundation — BACKEND.md

## 1. Purpose

This document defines the backend architecture and implementation requirements for **PR-001 — Foundation** of **PracROC**.

The backend foundation must provide a clean, modular, secure, testable, and production-ready base for all future PracROC modules.

PR-001 must establish the backend framework only. Business-specific logic belonging to later specifications must remain outside the foundation layer.

---

## 2. Backend Technology

Preferred backend stack:

- Python 3.12+
- FastAPI
- SQLAlchemy
- Alembic
- PostgreSQL
- Pydantic
- pytest
- Uvicorn
- structured logging

Supporting services such as Redis, workers, schedulers, queues, and object storage may be introduced later where required.

As built, `backend/pyproject.toml` requires Python `>=3.12` and lists `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `alembic`, `psycopg[binary]`, `pydantic>=2`, `pydantic-settings`, `redis`, `celery`, `httpx`, `python-multipart`, `passlib[bcrypt]`, `bcrypt<4.1`, `pyjwt`, `boto3`. `backend/requirements.txt` lists the same packages without `bcrypt<4.1` and adds the development tools (`pytest`, `pytest-asyncio`, `ruff`, `mypy`). No version is pinned. `redis`, `celery` and `boto3` are installed and not imported by any foundation module.

---

## 3. Backend Goals

The backend foundation must support modular and versioned API routing, configuration management, database connectivity, migrations, request validation, standardized error handling, request correlation IDs, structured logging, security middleware, health / readiness / liveness checks, authentication and authorization integration, tenant isolation, background processing, observability, automated testing and production deployment.

---

## 4. Recommended Backend Structure (not built)

The earlier draft recommended the layout below. It was **not** adopted and is kept as a recommendation only. Section 5 shows the real tree.

```text
backend/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── router.py
│   │   └── v1/
│   │       ├── router.py
│   │       └── endpoints/        health.py, system.py
│   ├── core/                     config.py, logging.py, security.py, exceptions.py
│   ├── db/                       base.py, session.py, models/
│   ├── middleware/               request_id.py, logging.py, error_handler.py
│   ├── schemas/                  common.py, health.py
│   ├── services/
│   └── utils/
├── alembic/                      versions/, env.py
├── tests/                        conftest.py, test_health.py
├── alembic.ini
├── pyproject.toml
├── requirements.txt
├── .env.example
└── README.md
```

---

## 5. Module Layout As Built

Foundation files only; other files under `backend/app` belong to later batches.

```text
backend/
├── Dockerfile                    python:3.12-slim, pip install -r requirements.txt, uvicorn on 0.0.0.0:8000
├── alembic.ini                   script_location = migrations
├── pyproject.toml, requirements.txt
├── README.md                     backend developer guide (490 lines)
├── app/
│   ├── main.py                   application object, middleware, CORS (68 lines)
│   ├── version.py                __version__ string; malformed, unused
│   ├── api/
│   │   ├── router.py             api_router; 58 include_router calls
│   │   ├── deps.py               get_db (get_current_user added by PR-002)
│   │   └── v1/health.py          router, probe_router, probe helpers (122 lines)
│   ├── core/
│   │   ├── config.py             Settings, get_settings, settings (119 lines)
│   │   ├── database.py           engine, SessionLocal (7 lines)
│   │   ├── exceptions.py         error envelope and handlers (114 lines)
│   │   ├── logging.py            formatters, filter, configure_logging (102 lines)
│   │   ├── middleware.py         RequestContextMiddleware (82 lines)
│   │   ├── pagination.py         placeholder (2 lines)
│   │   └── redis.py              placeholder (2 lines)
│   └── models/base.py            Base, metadata, TimestampMixin (32 lines)
├── migrations/
│   ├── env.py                    Alembic environment (64 lines)
│   ├── script.py.mako            empty
│   └── versions/                 0002 … 0053 (later batches)
└── tests/
    ├── conftest.py               api_client fixture
    └── test_foundation.py        21 test functions
```

Differences from the recommendation: there is no `app/db`, no `app/middleware` package, no `api/v1/router.py` or `endpoints/` folder, no `schemas/health.py`, no `tests/test_health.py` (replaced by `test_foundation.py`), no `backend/.env.example` (the file is at the repository root), and migrations live in `backend/migrations`.

---

## 6. Models and Schemas

- Models: none. `backend/app/models/base.py` provides `NAMING_CONVENTION`, `metadata`, `Base` and `TimestampMixin` (see [DATABASE.md](DATABASE.md)).
- Schemas: none. The health handlers return dictionaries; the error body is built in `error_response()`.

---

## 7. Functions and Classes As Built

### 7.1 `app/main.py`

| Name | What it does |
| --- | --- |
| module body | Calls `configure_logging(settings.log_level, settings.log_format)`; creates `app = FastAPI(title="PracROC API", version="0.1.0", …)` with `docs_url`, `redoc_url`, `openapi_url` set only when `settings.is_local_environment`; calls `register_exception_handlers(app)`; adds `RequestContextMiddleware`; registers `add_security_headers`; adds `CORSMiddleware`; includes `api_router` |
| `SECURITY_HEADERS` | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`, `Permissions-Policy: camera=(), geolocation=(), microphone=()` |
| `add_security_headers(request, call_next)` | Sets the headers above with `setdefault`; adds `Cache-Control: no-store` when the path starts with the API prefix; adds `Strict-Transport-Security: max-age=31536000; includeSubDomains` outside local environments |

Middleware order, outermost first: CORS → security headers → request context → application. There is no `create_app()` factory; the generator script had one.

Part B differs from the built code on three points: it recommends a `create_app()` factory (B.6), `GET /ready` and `GET /version` routes (B.26) and an `ENABLE_API_DOCS` switch (B.99), whereas the code has a module-level `app`, readiness at `/api/v1/health/ready`, no version route, and docs controlled by `is_local_environment`.

### 7.2 `app/api/router.py`

`api_router = APIRouter()`. Includes `health_router` without a prefix, then `health_probe_router` and 56 module routers with `prefix=settings.api_prefix` (58 `include_router` calls in all). The file begins with a UTF-8 byte-order mark.

### 7.3 `app/api/v1/health.py`

| Name | What it does |
| --- | --- |
| `SERVICE_NAME` | `"pracroc-backend"` |
| `router`, `probe_router` | Unprefixed router and `/health`-prefixed router, both tagged `health` |
| `health()` | `GET /health` → `{"status": "ok", "service": SERVICE_NAME}` |
| `api_health()` | `GET /api/v1/health` → same body |
| `liveness()` | `GET /api/v1/health/live` → `{"status": "alive", …}`; no dependency |
| `readiness(db)` | `GET /api/v1/health/ready`; executes `SELECT 1`; on any exception logs with `logger.exception` and returns 503 with `checks.database = "unavailable"` |
| `PROBE_TIMEOUT_SECONDS`, `ProbeResult`, `_elapsed_ms`, `_tcp_reachable` | Added after the foundation batch: 1-second timeout, a `code` / `name` / `healthy` / `latency_ms` dataclass, a latency helper and a TCP-connect helper |
| `probe_database(db)`, `probe_redis()`, `probe_storage()` | Return a `ProbeResult` for `SELECT 1`, a TCP connect to `redis_url` (default port 6379) and a TCP connect to `storage_endpoint` (port 443 or 80). Declare no route; called only by `get_system_health` in `backend/app/api/v1/settings.py`, not by `readiness` |

### 7.4 `app/api/deps.py`

`get_db()` yields `SessionLocal()` and closes it in `finally`. It does not commit or roll back.

### 7.5 `app/core/config.py`

| Name | What it does |
| --- | --- |
| `LOCAL_ENVIRONMENTS`, `ALLOWED_JWT_ALGORITHMS`, `INSECURE_JWT_SECRETS`, `MIN_JWT_SECRET_LENGTH` | Constants used by the validator (32-character minimum secret) |
| `Settings(BaseSettings)` | Reads `../.env` (relative to the working directory, so the process must start in `backend/`), UTF-8, ignores unknown keys |
| fields | `app_name`, `app_env`, `debug`, `api_prefix`, `log_level`, `log_format`, `database_url`, `redis_url`, `storage_endpoint`, `storage_access_key`, `storage_secret_key`, `storage_bucket`, `jwt_secret`, `jwt_algorithm`, `access_token_minutes`, `refresh_token_days`, `password_reset_minutes`, `cors_origins`, `login_max_attempts`, `login_ip_max_attempts`, `login_attempt_window_seconds`, `password_reset_max_requests`, `password_reset_window_seconds` |
| `is_local_environment` | True when `app_env` (trimmed, lower-cased) is in `LOCAL_ENVIRONMENTS` |
| `_validate_security_settings()` | Always rejects a JWT algorithm outside the allow-list. Outside local environments collects every problem (weak or placeholder JWT secret, default database credentials, default storage secret, `debug`, wildcard CORS) and raises one `ValueError` naming them |
| `get_settings()`, `settings` | Cached accessor and module-level instance |

Default `cors_origins`: `http://localhost` and `http://127.0.0.1` on ports 5173, 5190 and 5191.

### 7.6 `app/core/exceptions.py`

| Name | What it does |
| --- | --- |
| `ERROR_CODES`, `error_code(status)` | Status → code map; fallback `http_<status>` |
| `_status_phrase(status)` | HTTP reason phrase, or `Error` for an unknown status |
| `error_response(status, message, *, request_id, detail=None, headers=None)` | Builds the `JSONResponse` with `detail` and `error{code, message, request_id}` |
| `internal_error_response(request_id)` | The only 500 body: `Internal server error` |
| `_request_id(request)` | Reads `request.state.request_id` |
| `http_exception_handler` | Keeps `detail` and headers; message is the `detail` string or the status phrase |
| `validation_exception_handler` | 422; reduces each error to `type`, `loc`, `msg` |
| `unhandled_exception_handler` | Logs with `exc_info`; returns the generic 500 |
| `register_exception_handlers(app)` | Registers the three handlers |

### 7.7 `app/core/logging.py`

| Name | What it does |
| --- | --- |
| `request_id_var` | `ContextVar` set per request by the middleware |
| `get_request_id()` | Current request ID or `None` |
| `_is_sensitive(key)`, `_context(record)` | Collect `extra=` fields and replace values of sensitive keys with `[REDACTED]` |
| `RequestIdFilter` | Copies the request ID onto every record |
| `JsonFormatter` | One JSON object: `timestamp` (UTC ISO 8601), `level`, `logger`, `message`, `request_id`, context fields, optional `exception` |
| `TextFormatter` | `<timestamp> <LEVEL> [<request_id or ->] <logger>: <message> key=value …` |
| `configure_logging(level, log_format)` | Removes any earlier handler named `pracroc`, installs one `StreamHandler` on `stderr`, sets the root level (unknown level → `INFO`) |

### 7.8 `app/core/middleware.py`

| Name | What it does |
| --- | --- |
| `REQUEST_ID_HEADER` | `"X-Request-ID"` |
| `resolve_request_id(supplied)` | Returns the supplied ID when it matches `^[A-Za-z0-9._-]{8,128}$`, otherwise `uuid.uuid4().hex` |
| `RequestContextMiddleware` | Pure ASGI middleware. For HTTP scopes: resolves the ID, stores it in `scope["state"]["request_id"]` and `request_id_var`, adds the header on `http.response.start`, converts an escaped exception into `internal_error_response` (re-raises if the response already started), logs one `request` record on logger `app.request` with `method`, `path`, `status`, `duration_ms`, `client`, then resets the context variable |

---

## 8. Validation, Authorization, Audit, Errors

- **Validation enforced:** configuration validation at import time; request-ID format; FastAPI request validation with sanitised output.
- **Authorization as built:** none in PR-001. The health routes are public by design. `health.py` imports no model, repository or service and issues no ORM query, which is the control the PR-052 audit verifies for its tenant-context exemption (`docs/audits/README.md`).
- **History and audit as built:** no audit record is written. The access log line and `request_id` are the only trace. `backend/app/audit/*` are placeholders.
- **Error handling:** see section 7.6 and [API.md](API.md) section 5.

---

## 9. Target Items Not Yet Built

| Item | Status |
| --- | --- |
| Redis client and `check_redis()` (`core/redis.py`); today only the TCP probe `probe_redis()` exists | Planned |
| Shared object-storage client using `storage_*` settings (the documents module has its own in `backend/app/services/documents/storage.py`) | Planned |
| Pagination helper (`core/pagination.py`) | Planned |
| Application factory `create_app()` to allow per-test configuration | Planned |
| Single version constant (repair `version.py`, use it in `main.py` and `/health`) | Planned |
| Service and repository base classes | Planned |
| Domain event bus, background workers, scheduler (`backend/app/workers/*` are placeholders) | Planned |
| Central audit-event service | Planned (PR-048) |
| Metrics endpoint and tracing | Planned (PR-049) |
| Pinned dependency versions and separation of runtime from development requirements | Planned |

Related: [docs/architecture/backend-architecture.md](../../docs/architecture/backend-architecture.md).

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This document defines the backend implementation requirements for PR-001 — Foundation of PracROC.

PR-001 establishes the backend architecture, application lifecycle, configuration, database integration, API bootstrap, middleware, logging, security, testing, observability, background processing, and operational standards that all future PracROC backend modules must follow.

This foundation must support later modules including:

- PR-002 — Authentication
- PR-003 — Tenancy
- PR-004 — Users & Access
- PR-005 — Client Management
- PR-006 — Entity Master
- PR-007 — Company Master
- PR-008 — LLP Master
- PR-009 — Directors / KMP
- PR-010 — Shareholders
- PR-011 — Auditors / Professionals
- PR-012 — Financial Year
- PR-013 — Documents
- PR-014 — Compliance Engine
- PR-015 — Calendar / Reminders
- PR-016 — Workflow / Tasks
- PR-017 — MCA Form Engine
- PR-018 — Form Validation
- PR-019 — Annual Filing
- PR-020 — Event-Based Filing
- PR-021 — Filing Register
- PR-022 — SRN / Challan
- PR-023 — DSC
- PR-024 — Meetings
- PR-025 — Resolutions / Minutes
- PR-026 — Statutory Registers
- PR-027 — Share Capital
- PR-028 — Share Certificates
- PR-029 — LLP Compliance
- and all later PracROC modules

### B.2 Backend Goals

The backend foundation must provide:

- a stable application entry point
- modular architecture
- centralized configuration
- database connectivity
- database migration support
- request lifecycle management
- reusable middleware
- API versioning
- global error handling
- structured logging
- request correlation
- security defaults
- validation framework
- tenant-ready request context
- authentication-ready request context
- reusable repository/service patterns
- transaction handling
- audit-event hooks
- cache integration
- object-storage integration
- background worker integration
- scheduler integration
- observability
- health/readiness endpoints
- testability
- deployment readiness

### B.3 Recommended Technology Baseline

PracROC backend should use a modern Python backend stack.

Recommended baseline:

Python 3.12+

FastAPI

Pydantic v2

SQLAlchemy 2.x

PostgreSQL

Alembic

Redis

Pytest

```text
HTTPX
```

Uvicorn

Equivalent technologies may be used only if they preserve the requirements in this specification.

### B.4 Backend Project Structure

Recommended structure:

```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   ├── dependencies.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── router.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── security.py
│   │   ├── errors.py
│   │   ├── middleware.py
│   │   ├── request_context.py
│   │   └── constants.py
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── session.py
│   │   ├── models.py
│   │   └── transaction.py
│   ├── repositories/
│   ├── services/
│   ├── schemas/
│   ├── models/
│   ├── integrations/
│   │   ├── cache/
│   │   ├── storage/
│   │   └── external/
│   ├── workers/
│   ├── jobs/
│   ├── audit/
│   ├── observability/
│   └── utils/
├── migrations/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── api/
│   └── conftest.py
├── scripts/
├── pyproject.toml
├── alembic.ini
├── .env.example
└── README.md
```

Equivalent structures are acceptable if separation of concerns remains clear.

### B.5 Application Entry Point

The backend must expose a stable entry point:

```text
app.main
```

The following must succeed:

```text
python -c "import app.main"
```

The application must not depend on hidden import-order side effects.

### B.6 Application Factory

Use an application factory where practical.

Example conceptual structure:

```text
def create_app() -> FastAPI:
    app = FastAPI(...)
    configure_middleware(app)
    configure_exception_handlers(app)
    configure_routes(app)
    configure_lifecycle(app)
    return app

app = create_app()
```

The factory should make testing easier and reduce global state.

### B.7 Application Lifecycle

Startup and shutdown must be handled through an explicit lifecycle.

Startup may initialize:

- configuration
- database pool
- Redis client
- storage client
- metrics
- tracing
- scheduler coordination
- external integration clients

Shutdown must close:

- database connections
- Redis connections
- HTTP clients
- storage clients
- worker resources
- background resources

No connection pool should be leaked on shutdown.

### B.8 Configuration Management

Configuration must be centralized.

Recommended file:

```text
app/core/config.py
```

Configuration must support:

```text
development
test
staging
production
```

### B.9 Configuration Validation

Use typed configuration.

Configuration must validate:

- environment name
- app name
- host
- port
- database URL
- Redis URL
- allowed origins
- storage settings
- log level
- secret keys
- external integration URLs
- timeouts
- connection pool sizes

Invalid mandatory configuration must fail startup clearly.

### B.10 Environment Variables

No production configuration should be hard-coded.

Recommended environment variables:

```text
APP_NAME=
APP_ENV=
APP_HOST=
APP_PORT=
API_PREFIX=
DATABASE_URL=
DATABASE_POOL_SIZE=
DATABASE_MAX_OVERFLOW=
DATABASE_POOL_TIMEOUT=
REDIS_URL=
REDIS_PREFIX=
CORS_ORIGINS=
LOG_LEVEL=
SECRET_KEY=
FRONTEND_URL=
STORAGE_PROVIDER=
OBJECT_STORAGE_ENDPOINT=
OBJECT_STORAGE_BUCKET=
OBJECT_STORAGE_ACCESS_KEY=
OBJECT_STORAGE_SECRET_KEY=
OBJECT_STORAGE_REGION=
```

Feature-specific configuration belongs in later specs.

### B.11 Secret Handling

Secrets must:

- come from environment variables or approved secret stores
- never appear in source control
- never appear in API responses
- never appear in logs
- never have insecure production defaults
- be rotatable without code changes

Production startup should reject known placeholder secrets.

### B.12 Database Engine

Use a single configured database engine/pool per application process.

Do not create a new engine per request.

Connection configuration should support:

- pool size
- max overflow
- pool timeout
- connection recycle
- pre-ping
- statement timeout where applicable

### B.13 Database Session Management

Each request must use a scoped database session or connection.

The lifecycle must guarantee cleanup.

Conceptually:

request starts

→ acquire session

→ execute service/repository logic

→ commit/rollback as required

→ close/release session

Sessions must not leak across requests.

### B.14 Async vs Sync Strategy

Choose one consistent strategy.

If using async SQLAlchemy:

AsyncEngine

AsyncSession

```text
asyncpg
```

If using synchronous SQLAlchemy, the application must avoid blocking async event loops incorrectly.

Do not mix sync and async database access without a documented reason.

### B.15 Transaction Management

Transactions must be explicit.

Use a transaction when:

- multiple database writes must succeed together
- state transition must be atomic
- audit event must be persisted with a mutation where required
- related records must remain consistent

Failed operations must rollback.

### B.16 Repository Layer

Repositories should own persistence concerns.

Responsibilities may include:

- querying
- inserts
- updates
- deletes
- tenant scoping
- pagination
- filtering
- locking

Repositories should not contain presentation/UI logic.

### B.17 Service Layer

Services should own business logic.

Services may:

- validate business rules
- call repositories
- coordinate multiple repositories
- invoke external integrations
- emit audit events
- schedule jobs
- enforce state transitions

Routes should remain thin.

### B.18 Route Layer

API route handlers should primarily:

- parse request
- resolve dependencies
- call service
- map result
- return response

Route handlers must not become large business-logic containers.

### B.19 Schemas

Use explicit request and response schemas.

Separate when appropriate:

CreateSchema

UpdateSchema

ResponseSchema

ListSchema

FilterSchema

Never serialize ORM models directly without controlling fields.

### B.20 Domain Models vs API Schemas

Database models and API schemas should remain separate concepts.

This prevents:

- accidental sensitive-field exposure
- mass assignment
- tight coupling
- migration-driven API breakage

### B.21 Validation

All external inputs must be validated before business logic.

Validate:

- path parameters
- query parameters
- request bodies
- enum values
- identifiers
- dates
- string length
- array length
- numeric ranges
- URLs
- emails where applicable

### B.22 Unknown Fields

Write APIs should reject unexpected fields by default.

This prevents clients from writing internal fields such as:

```text
tenant_id
created_by
is_admin
permission_flags
deleted_at
```

### B.23 API Routing

Recommended router structure:

```text
/api/v1
```

Example:

api_router = APIRouter(prefix="/api/v1")

Each module should contribute its own router.

### B.24 Router Composition

Recommended pattern:

```text
app/api/router.py
app/api/v1/router.py
```

app/modules/<module>/router.py

The central router should include feature routers.

Do not place every route in one file.

### B.25 Health Endpoint

Required:

```text
GET /health
```

Response:

```text
{
  "status": "ok"
}
```

Requirements:

- unauthenticated
- fast
- no secrets
- minimal dependencies
- HTTP 200 while process is alive

### B.26 Readiness Endpoint

Required:

```text
GET /ready
```

Readiness must verify critical dependencies.

At minimum:

- database

Where enabled:

- Redis
- storage
- required queue/broker

Failure should return:

```text
503 Service Unavailable
```

### B.27 Version Endpoint

Optional:

```text
GET /version
```

Safe response may include:

```text
{
  "service": "pracroc-api",
  "version": "1.0.0"
}
```

Do not expose sensitive infrastructure details.

### B.28 Middleware Ordering

Middleware order must be intentional.

Typical order:

trusted proxy / forwarded headers

request ID

security headers

```text
CORS
```

request context

```text
authentication
```

tenant context

```text
logging
metrics/tracing
```

exception handling

Exact order may vary based on framework behavior.

### B.29 Request ID Middleware

Every request must have a correlation ID.

Recommended header:

X-Request-ID

If a valid trusted ID is absent, generate one.

Request ID must be available to:

- logs
- errors
- tracing
- downstream internal calls

### B.30 Request Context

Provide a request-scoped context capable of holding:

```text
request_id
user_id
tenant_id
organization_id
session_id
roles
permissions
locale
timezone
source_ip
user_agent
```

Only values that are resolved should be populated.

No request context must leak between concurrent requests.

### B.31 Authentication Hook

PR-001 must prepare the backend for PR-002.

The foundation must provide:

- dependency/middleware hook
- principal representation
- unauthenticated route support
- protected route support
- standardized 401 behavior

It must not contain unsafe fake authentication in production.

### B.32 Authorization Hook

Prepare for later RBAC/permission checks.

Authorization APIs should be capable of evaluating:

```text
principal
tenant
permission
resource
action
```

resource state

### B.33 Tenant Context Hook

Prepare for PR-003 tenancy.

Tenant context may come from:

- request header
- route
- authenticated session
- subdomain

Regardless of source, server-side authorization must validate tenant access.

### B.34 Tenant Isolation

All tenant-aware repository queries must include tenant scope.

Never rely only on frontend filtering.

The backend must prevent:

- cross-tenant reads
- cross-tenant updates
- cross-tenant deletes
- cross-tenant relationship creation
- cross-tenant background processing

### B.35 Global Error Handling

Implement centralized exception handling.

Known exceptions should map to stable API errors.

Unhandled exceptions should return:

```text
500 Internal Server Error
```

without stack traces.

### B.36 Standard Domain Errors

Recommended classes or equivalents:

AppError

ValidationError

NotFoundError

AuthenticationError

AuthorizationError

ConflictError

TenantError

RateLimitError

DependencyError

StorageError

ExternalServiceError

### B.37 Error Response Shape

Recommended:

```text
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "request_id": "..."
  }
}
```

### B.38 Validation Error Shape

Recommended:

```text
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are invalid.",
    "field_errors": [
      {
        "field": "name",
        "code": "REQUIRED",
        "message": "Name is required."
      }
    ],
    "request_id": "..."
  }
}
```

### B.39 Database Error Mapping

Map common database errors safely.

Examples:

unique violation → 409

foreign-key violation → 400/409

database unavailable → 503

unexpected database error → 500

Never return raw SQL errors.

### B.40 Logging

Use centralized structured logging.

Logs should contain:

```text
timestamp
level
event/message
request_id
route
method
status_code
duration_ms
tenant_id
user_id
```

where applicable.

### B.41 Log Redaction

Never log:

- passwords
- password hashes
- access tokens
- refresh tokens
- authorization headers
- API keys
- private keys
- storage credentials
- database credentials
- OTP values
- sensitive raw document content

### B.42 Request Logging

Request logs should include metadata only.

Do not log full bodies by default.

Particularly avoid body logging for:

- authentication
- KYC
- documents
- financial records
- user secrets
- API-key creation

### B.43 Security Headers

Backend or reverse proxy must support:

X-Content-Type-Options

Referrer-Policy

Strict-Transport-Security

Content-Security-Policy

Permissions-Policy

as applicable.

### B.44 CORS

CORS configuration must be environment-driven.

Production must not use wildcard origins with credentialed requests.

Allowed origins should be parsed and validated.

### B.45 CSRF Readiness

If cookie-based auth is used later, backend must support CSRF protection.

If bearer tokens are used, the threat model must still prevent credential leakage.

### B.46 SQL Injection Prevention

All database operations must use parameterized queries or ORM constructs.

Do not concatenate untrusted input into SQL.

Dynamic:

- sort columns
- filter fields
- table names
- operators

must use allowlists.

### B.47 Command Injection Prevention

Avoid shell execution.

If shell execution is unavoidable:

- do not use shell=True with untrusted input
- use argument arrays
- validate allowed inputs
- sanitize file paths

### B.48 Path Traversal Prevention

File operations must:

- normalize paths
- prevent ../
- avoid raw user filenames as storage keys
- isolate tenant prefixes
- use server-generated identifiers

### B.49 SSRF Prevention

External URL fetch functionality must:

- validate schemes
- block unsafe internal IP ranges where required
- restrict allowed hosts when possible
- use timeouts
- avoid unrestricted redirects

### B.50 Rate Limiting Integration

Foundation should provide hooks for rate limiting.

Possible dimensions:

- IP
- user
- tenant
- route
- API key

Authentication endpoints later should have stricter limits.

### B.51 Idempotency Integration

Foundation should support idempotency for critical actions.

Recommended header:

Idempotency-Key

The implementation should support:

- request fingerprint
- result reuse
- mismatch conflict
- expiry
- tenant/user scope

### B.52 Optimistic Locking

Foundation must support version-aware updates for sensitive entities.

Possible patterns:

version column

updated_at comparison

ETag / If-Match

### B.53 Pagination Utility

Provide reusable pagination utilities.

Recommended parameters:

```text
page
page_size
```

Default:

page=1

page_size=25

Maximum:

page_size=100

unless an endpoint explicitly defines otherwise.

### B.54 Filtering Utility

Filtering must be explicit.

Do not expose arbitrary database field filtering.

Use validated filter schemas.

### B.55 Sorting Utility

Sorting must use a whitelist.

Recommended convention:

sort=created_at

sort=-created_at

### B.56 Search Utility

Search must:

- be bounded
- be tenant-scoped
- avoid expensive unrestricted queries
- validate query length
- use database indexes where practical

### B.57 Cache Integration

If Redis is enabled, provide a reusable cache adapter.

Responsibilities:

- namespaced keys
- serialization
- TTL
- invalidation
- error handling

### B.58 Cache Key Convention

Recommended:

pracroc:{environment}:{tenant_id}:{domain}:{key}

Example:

pracroc:prod:tenant_123:client:list:abc

Never use tenant-agnostic keys for tenant-private data.

### B.59 Cache Failure Behavior

Redis failure must not corrupt authoritative database state.

Feature behavior may:

- bypass cache
- return controlled dependency error

depending on whether Redis is optional or critical.

### B.60 Object Storage Integration

Provide a storage adapter.

Recommended interface responsibilities:

```text
upload
download
delete
exists
presign_upload
presign_download
metadata
```

### B.61 Storage Providers

Storage abstraction should support:

- local development filesystem
- S3-compatible storage
- cloud object storage

Business modules must not hard-code provider-specific APIs.

### B.62 Storage Security

Uploads must validate:

- tenant
- permission
- file size
- MIME type
- allowed extension
- safe filename
- checksum where needed

Storage credentials must remain backend-only.

### B.63 External HTTP Client

Provide reusable external HTTP client utilities.

Use explicit:

- connect timeout
- read timeout
- total timeout
- retry rules
- request ID propagation
- user agent

### B.64 External Integration Adapters

Each external provider should live behind an adapter.

Do not call providers directly from routes.

### B.65 Retry Policy

Retries must only apply to safe/retryable operations.

Recommended retry targets:

- temporary network errors
- safe GET requests
- idempotent internal requests

Do not blindly retry irreversible operations.

### B.66 Circuit Breaker Readiness

Critical provider integrations should support circuit breaking or equivalent protection.

### B.67 Background Worker Architecture

Foundation must support background jobs.

Possible implementations:

Celery

RQ

Arq

Dramatiq

custom PostgreSQL queue

Choice must be documented.

### B.68 Job Contract

A job should support:

```text
id
type
tenant_id
actor_id
payload
status
attempts
max_attempts
created_at
started_at
completed_at
last_error
```

Sensitive payload data must be minimized.

### B.69 Job States

Recommended:

```text
queued
running
succeeded
failed
cancelled
```

Optional:

```text
retrying
scheduled
```

### B.70 Job Idempotency

Background jobs should be idempotent where possible.

Critical operations must have duplicate protection.

### B.71 Job Retry

Retry policy must define:

- maximum attempts
- retry delay
- backoff
- retryable exceptions
- final failure handling

No infinite retries.

### B.72 Dead-Letter Handling

Failed jobs that exceed retries should remain inspectable.

They must not disappear silently.

### B.73 Scheduler Architecture

Foundation should support scheduled work.

Examples:

- reminders
- compliance scans
- recurring tasks
- synchronization
- digest generation

### B.74 Scheduler Safety

Multiple application instances must not cause uncontrolled duplicate scheduled jobs.

Use one or more:

- distributed lock
- leader election
- database advisory lock
- dedicated scheduler process

### B.75 Audit Event Foundation

Provide a standard audit service.

Recommended event fields:

```text
id
tenant_id
actor_id
actor_type
action
resource_type
resource_id
request_id
metadata
created_at
```

### B.76 Audit Event Rules

Audit events should be append-only.

They must not store:

- passwords
- access tokens
- raw secrets
- unnecessary sensitive document content

### B.77 Domain Event Foundation

Optional domain event architecture should support:

```text
event_id
event_type
event_version
tenant_id
actor_id
resource_id
occurred_at
payload
```

### B.78 Outbox Pattern Readiness

For reliable event publication, architecture should allow an outbox pattern.

This is particularly useful for:

- filing workflows
- notifications
- integrations
- audit/event propagation

### B.79 Observability

Foundation must include hooks for:

- structured logs
- metrics
- tracing
- error monitoring

### B.80 Metrics

Recommended backend metrics:

HTTP request count

HTTP latency

HTTP status counts

database query latency

database connection pool usage

Redis failures

storage failures

external API latency

background job count

background job failures

queue depth

### B.81 Distributed Tracing

If tracing is enabled:

- request ID should correlate with traces
- external calls should create spans
- database calls may create spans
- secrets must not be attached to spans

### B.82 Error Monitoring

Unhandled exceptions should be capturable by tools such as:

Sentry

OpenTelemetry-compatible platforms

Integration must be optional/config-driven.

### B.83 Health Model

System health should distinguish:

```text
healthy
degraded
unhealthy
```

At minimum internally.

Public readiness responses may use simpler states.

### B.84 Database Migration

Alembic should manage schema migrations.

Required command:

```text
alembic upgrade head
```

must pass.

### B.85 Migration Rules

Every schema change must have a migration.

No production schema changes should depend on manual SQL unless documented and version-controlled.

### B.86 Revision ID Constraint

For PracROC:

Alembic revision IDs must be 32 characters or fewer.

### B.87 Migration Safety

Migrations should consider:

- large tables
- locks
- defaults
- nullability changes
- index creation
- destructive column removal
- rollback strategy

### B.88 Seed Data

Seed data must be separated from migrations unless the data is required for schema correctness.

Environment-specific demo data must not be inserted into production automatically.

### B.89 Database Naming

Use consistent naming:

```text
snake_case
```

for:

- tables
- columns
- indexes
- constraints

### B.90 Common Database Columns

Where applicable, common entities should use:

```text
id
created_at
created_by
updated_at
updated_by
```

Tenant entities should include:

```text
tenant_id
```

Soft-deletable entities may include:

```text
deleted_at
deleted_by
```

### B.91 Timestamp Rules

Store timestamps in UTC.

Prefer timezone-aware values.

Use database defaults carefully and consistently.

### B.92 Identifier Strategy

Prefer:

- UUIDv7
- UUID
- ULID

Avoid depending on public sequential IDs where not required.

### B.93 Monetary Values

Use:

NUMERIC / DECIMAL

Never use binary floating point for authoritative money.

### B.94 Database Indexing

Indexes must be added for common:

- tenant filters
- foreign keys
- status filters
- dates
- unique identifiers
- search keys

Composite indexes should reflect actual query patterns.

### B.95 Unique Constraints

Business uniqueness should be enforced in the database when possible.

Do not rely solely on pre-check queries.

### B.96 Foreign Keys

Use foreign keys where relational integrity is required.

Cross-tenant relationships must be prevented at application and schema levels where practical.

### B.97 Soft Delete

If soft delete is used:

- default queries should exclude deleted rows
- restore behavior should be explicit
- unique constraint interactions must be considered
- audit history must remain intact

### B.98 Concurrency

Use appropriate mechanisms for concurrent updates:

- row locks
- optimistic versioning
- unique constraints
- serializable transactions only where necessary

### B.99 API Documentation

FastAPI/OpenAPI should expose schema documentation in development.

Production exposure must be configurable.

### B.100 OpenAPI Requirements

Routes should define:

- summary
- description
- tags
- request model
- response model
- status codes
- authentication requirement
- error responses

### B.101 OpenAPI Production Control

Support configuration such as:

```text
ENABLE_API_DOCS=true/false
```

Production may disable interactive docs.

### B.102 Testing Strategy

Backend tests should be divided into:

```text
unit
integration
API
security
migration
```

### B.103 Unit Tests

Unit tests should cover:

- services
- validators
- utilities
- domain rules
- adapters

Mock only external dependencies when useful.

### B.104 Integration Tests

Integration tests should cover:

- repository/database behavior
- transaction behavior
- Redis adapter
- storage adapter
- external integration wrappers

### B.105 API Tests

API tests must verify:

- success
- validation
- authentication
- authorization
- not found
- conflict
- tenant isolation
- error shape

### B.106 Test Database

Tests must never use the production database.

Use:

- isolated PostgreSQL database
- ephemeral container
- dedicated test schema

### B.107 Test Isolation

Tests must not depend on execution order.

Data must be reset using:

- transaction rollback
- schema reset
- fixture isolation

### B.108 Test Factories

Use factories/fixtures for reusable test objects.

Examples:

```text
tenant
user
client
company
document
```

Feature factories belong in later modules.

### B.109 Required Foundation Tests

At minimum test:

application import

health endpoint

readiness endpoint

database connectivity

request ID

error handler

404 behavior

configuration validation

### B.110 Security Tests

Foundation tests should cover:

- no stack trace leakage
- invalid CORS origin
- malformed identifiers
- unsafe sort/filter values
- request-body size controls
- path traversal prevention in storage helper
- tenant context isolation hooks

### B.111 Migration Tests

Migration verification should test:

```text
alembic upgrade head
```

against a fresh database.

Where practical:

upgrade from previous revision

downgrade/upgrade critical migration

### B.112 Formatting

Use a consistent Python formatter.

Recommended:

```text
ruff format
```

or:

```text
black
```

### B.113 Linting

Recommended:

```text
ruff
```

Checks should include:

- unused imports
- invalid syntax
- common bug patterns
- import ordering
- security-sensitive patterns where available

### B.114 Type Checking

Use:

```text
mypy
```

or:

```text
pyright
```

for important backend modules.

Gradually strengthen typing rather than disabling checks broadly.

### B.115 Dependency Management

Use a reproducible dependency mechanism.

Examples:

```text
uv
```

Poetry

```text
pip-tools
```

or equivalent.

Dependency versions must be lockable.

### B.116 Dependency Security

Regularly review:

- known vulnerabilities
- abandoned packages
- unnecessary packages
- transitive risk

### B.117 Production Server

Use an appropriate ASGI server.

Recommended:

```text
uvicorn
```

or deployment behind a suitable process manager.

### B.118 Worker Count

Worker count must be environment-configurable.

Do not hard-code production concurrency based on a development laptop.

### B.119 Graceful Shutdown

Backend must handle termination signals.

It should:

- stop accepting new work
- finish/abort in-flight requests per policy
- close connections
- exit cleanly

### B.120 Reverse Proxy Support

Backend must work behind:

- Nginx
- Traefik
- cloud load balancers
- API gateways

Trusted proxy headers must be configured explicitly.

### B.121 HTTPS Assumption

Production must operate behind HTTPS.

If TLS terminates at a proxy, backend must correctly understand trusted scheme headers.

### B.122 Request Size Limits

Configure limits for:

- JSON bodies
- multipart uploads
- large exports/imports

Very large tasks should be asynchronous.

### B.123 Response Size Control

Avoid returning unbounded collections.

Use pagination and export jobs.

### B.124 Timeout Strategy

Define:

- database timeout
- external HTTP timeout
- worker timeout
- request timeout

No network call should wait indefinitely.

### B.125 Performance Baseline

The foundation should avoid:

- N+1 queries
- per-request engine creation
- repeated configuration parsing
- blocking network calls in async routes
- unbounded collection loads

### B.126 Internal Utilities

Reusable helpers should be centralized only when genuinely shared.

Avoid creating a generic utils.py dumping ground.

Prefer focused modules such as:

```text
datetime.py
identifiers.py
pagination.py
crypto.py
files.py
```

### B.127 Dependency Injection

Use dependency injection for:

- database sessions
- request context
- auth principal
- tenant context
- services
- repositories
- external clients

This improves testing and isolation.

### B.128 Global Mutable State

Avoid mutable application globals.

If process-wide clients are used, they must be safely initialized and immutable in identity.

Never store current user/tenant in global variables.

### B.129 Pydantic Model Rules

Use Pydantic configuration to:

- reject unknown fields where needed
- validate strings
- validate enum values
- serialize timestamps
- prevent accidental ORM leakage

### B.130 Decimal Serialization

Money/decimal values must have consistent JSON serialization.

Recommended:

string decimal

where exact precision matters.

### B.131 Enum Strategy

Use stable string enum values.

Example:

ACTIVE = "active"

INACTIVE = "inactive"

Avoid exposing Python enum names unintentionally.

### B.132 Domain Constants

Domain constants should be centrally defined within their feature module.

Do not create hard-coded status strings across many files.

### B.133 Feature Module Architecture

Future modules should generally follow:

```text
modules/<feature>/
├── models.py
├── schemas.py
├── repository.py
├── service.py
├── router.py
├── permissions.py
├── audit.py
└── tests/
```

Equivalent modular structure is acceptable.

### B.134 Cross-Module Dependencies

Modules should not import deeply into each other's internals.

Shared contracts should be exposed through services/interfaces.

### B.135 Circular Dependency Prevention

Avoid circular imports by:

- separating interfaces
- moving shared types to focused common modules
- using service boundaries

Do not solve architecture problems with widespread runtime imports.

### B.136 Audit Integration in Services

Mutating service methods should be able to emit audit events.

Example conceptual flow:

```text
validate
authorize
transaction
mutate
audit
commit
return
```

### B.137 Authorization Placement

Authorization should happen before sensitive repository mutation.

Do not rely on routes alone where services may be invoked from:

- jobs
- internal commands
- other services

### B.138 Background Context

Jobs must carry explicit tenant context.

Never infer tenant from process-global state.

### B.139 External Provider Credentials

Provider credentials must:

- be environment-driven or stored securely
- be tenant-scoped where needed
- be encrypted at rest if stored in DB
- never appear in logs

### B.140 Encryption Services

Foundation should provide an encryption abstraction where later modules require encrypted secrets.

Key management must remain external/configurable.

### B.141 Password Handling

Actual password behavior belongs in PR-002, but foundation must permit:

- secure hash algorithms
- secret-safe logging
- auth-specific rate limiting
- token signing/verification

### B.142 File Antivirus Hook

Document storage architecture should allow malware scanning before final acceptance of uploaded files.

Actual scanner implementation may be introduced later.

### B.143 Data Retention Readiness

Architecture should support future retention policies.

Soft-deleted data, audit data, files, and logs must be separable for retention enforcement.

### B.144 Backup Compatibility

Database and object-storage architecture must be compatible with production backup/restore procedures.

Backup execution itself is operational infrastructure.

### B.145 Feature Flags

Feature-flag evaluation should be server-controlled.

Potential dimensions:

```text
environment
tenant
user
```

percentage rollout

Feature flags must not bypass authorization.

### B.146 Maintenance Mode

Backend should support controlled maintenance mode.

During maintenance:

- health should remain available
- readiness may report not ready
- normal API may return 503
- administrators may have explicitly allowed operational paths if required

### B.147 API Deprecation

Backend should support route deprecation through:

- OpenAPI markers
- documentation
- optional response headers
- versioned replacement

### B.148 Internal Admin Endpoints

Internal operational endpoints must:

- be explicitly protected
- not be accidentally public
- use separate permission policies
- avoid exposing secrets

### B.149 Metrics Endpoint Security

If /metrics is exposed, access should be limited according to deployment design.

Do not expose sensitive labels.

### B.150 Debug Mode

Production must disable:

debug exception pages

auto reload

test routes

fake auth

development CORS

verbose SQL with secrets

### B.151 SQL Logging

SQL logging may be enabled in development.

Production logging must not expose bound sensitive values.

### B.152 Error Classification

Every major exception should be categorized as:

client error

authorization error

```text
conflict
```

dependency error

internal error

This enables consistent logging and alerting.

### B.153 Retryable Errors

Error objects may classify temporary failures:

```text
{
  "retryable": true
}
```

Only where useful.

### B.154 Service Unavailable Behavior

Critical dependency outages should map to:

```text
503 Service Unavailable
```

rather than misleading 500 responses where possible.

### B.155 Database Readiness

Readiness database test should be lightweight.

Example:

SELECT 1

Do not execute expensive queries.

### B.156 Redis Readiness

If Redis is critical, readiness may perform:

```text
PING
```

with a short timeout.

### B.157 Storage Readiness

If storage is critical, use a lightweight operation.

Avoid expensive bucket listing.

### B.158 API Docs Readiness

OpenAPI schema generation must not import modules with unsafe side effects.

### B.159 Developer Scripts

Backend scripts may include:

```text
run_dev
run_tests
lint
format
migrate
create_migration
seed_dev
```

Scripts must fail on errors.

### B.160 Windows Development Support

Because PracROC development may occur on Windows, backend setup should work in:

PowerShell

and should avoid unnecessary Unix-only assumptions.

### B.161 Cross-Platform Paths

Use pathlib or equivalent.

Do not hard-code:

C:\

```text
/home/...
```

inside application logic.

### B.162 PowerShell Generation Safety

When code is generated by PowerShell scripts:

- use literal single-quoted here-strings:

@'

...

'@

- closing '@ must start at column 0
- do not use expandable here-strings for source code containing $, backticks, URLs, or regex-sensitive text
- use placeholder tokens plus .Replace() where interpolation is necessary

### B.163 Patch Safety

Generated patch scripts must:

- use literal markers
- use .Replace() where possible
- use [regex]::Escape(...) for regex patch matching
- be idempotent
- detect missing markers
- fail instead of silently corrupting files

### B.164 Corruption Checks

Before declaring backend generation successful, scan for malformed patterns including:

lines beginning with /api/

=\s*#

broken // inside URLs

broken quote delimiters

accidental PowerShell interpolation

malformed imports

### B.165 Required Verification Commands

At minimum:

```text
python -c "import app.main"
```

must pass.

If using Alembic:

```text
alembic upgrade head
```

must pass.

Tests:

```text
pytest
```

must pass for the applicable batch/new tests.

### B.166 Build-Time Verification

Backend CI should verify:

- import
- formatting
- lint
- type checks where enabled
- migration
- tests

### B.167 CI Requirements

CI must fail if:

- application import fails
- migration fails
- tests fail
- lint fails
- required static checks fail

### B.168 Logging in CI

CI logs must not expose:

- secrets
- database credentials
- tokens
- API keys

### B.169 Development Error Detail

Development may expose more diagnostic information locally.

Production must return safe generic errors.

### B.170 Production Configuration Validation

Production startup should validate at least:

- strong secret values
- database URL
- allowed origins
- debug disabled
- supported environment
- storage configuration where required

### B.171 Dependency Health Classification

Dependencies should be classified as:

```text
critical
optional
```

Readiness must fail only for dependencies that prevent normal service.

### B.172 Graceful Degradation

Optional services may degrade safely.

Example:

Redis unavailable → cache bypass

if Redis is not required for correctness.

### B.173 Data Integrity First

Cache, queue, and external provider failures must never silently produce inconsistent authoritative database state.

### B.174 Eventual Consistency

Where operations are eventually consistent, API responses and documentation must make that clear.

### B.175 Long-Running Commands

Operations expected to exceed normal HTTP request time must move to jobs.

Return:

```text
202 Accepted
```

with job information.

### B.176 Export Handling

Large exports should be:

request export

→ queue job

→ generate file

→ controlled download

not generated synchronously for large datasets.

### B.177 Import Handling

Large imports should support:

```text
upload
validate
preview
process
```

result report

### B.178 API Idempotency Storage

Idempotency records may live in:

- database
- Redis

They must be scoped by:

```text
tenant
actor/client
endpoint/action
key
```

### B.179 Background Job Observability

Each job should log:

```text
job_id
job_type
tenant_id
attempt
status
duration
```

### B.180 Scheduler Observability

Scheduled task logs should include:

```text
schedule_id
job_type
scheduled_time
actual_start
status
duration
```

### B.181 Audit Write Failure

For legally/compliance-critical operations, audit write failures may require the business transaction to fail.

For low-risk actions, policy may differ.

Each feature must define this explicitly.

### B.182 Data Export Security

Any backend export must enforce:

- authentication
- permission
- tenant scope
- row-level scope
- download expiry where appropriate

### B.183 Internal Service Authentication

If PracROC later becomes multi-service, internal calls must not trust network location alone.

Support:

- signed service tokens
- mTLS
- workload identity

as architecture evolves.

### B.184 API Compatibility

Backend changes must not silently break existing frontend contracts.

Breaking changes require:

- new API version
- migration strategy
- coordinated frontend change

### B.185 Database Compatibility

Migrations and application deployment must consider rolling deployments where possible.

Avoid migrations requiring immediate simultaneous code cutover unless planned.

### B.186 Foundation Acceptance Checklist

The backend foundation is complete only when:

- [ ] Backend project structure exists.
- [ ] app.main exists.
- [ ] Application factory/lifecycle is implemented.
- [ ] Configuration is centralized.
- [ ] Production configuration is validated.
- [ ] Secrets are environment-driven.
- [ ] Database engine is configured.
- [ ] Database sessions are request-safe.
- [ ] Transactions are supported.
- [ ] Alembic is configured.
- [ ] Fresh migration to head succeeds.
- [ ] Alembic revision IDs comply with the 32-character limit.
- [ ] Repository/service separation is established.
- [ ] Request/response schemas are explicit.
- [ ] Input validation is enforced.
- [ ] API router structure is modular.
- [ ] /health works.
- [ ] /ready works.
- [ ] Request ID middleware works.
- [ ] Request context works.
- [ ] Authentication hook exists.
- [ ] Authorization hook exists.
- [ ] Tenant hook exists.
- [ ] Cross-request tenant state cannot leak.
- [ ] Global exception handling works.
- [ ] Stable error codes exist.
- [ ] Structured logging works.
- [ ] Secrets are redacted.
- [ ] CORS is configurable and secure.
- [ ] Security headers are supported.
- [ ] SQL injection-safe patterns are enforced.
- [ ] Path traversal protections exist in storage abstraction.
- [ ] Cache adapter exists or integration is intentionally deferred.
- [ ] Storage adapter exists or integration is intentionally deferred.
- [ ] External HTTP client uses timeouts.
- [ ] Background job pattern is defined.
- [ ] Scheduler pattern is defined.
- [ ] Audit event pattern is defined.
- [ ] Observability hooks exist.
- [ ] Tests are configured.
- [ ] Foundation tests pass.
- [ ] python -c "import app.main" passes.
- [ ] alembic upgrade head passes.
- [ ] pytest passes.
- [ ] Corruption checks pass.
- [ ] Production debug behavior is disabled.
- [ ] API docs exposure is configurable.
- [ ] CI validates backend correctness.

### B.187 Negative Acceptance Conditions

The backend must not be marked complete if any of the following remain:

- app.main cannot import
- application startup crashes
- migrations fail
- fresh database cannot migrate to head
- health endpoint fails
- readiness endpoint misreports dependency failures
- secrets are committed
- production uses placeholder secrets
- raw database errors reach clients
- stack traces are exposed in production
- tenant context is stored globally
- cross-tenant access is possible
- routes contain business logic that cannot be tested independently
- database sessions leak
- external calls lack timeouts
- unbounded retries exist
- job failures disappear silently
- backend tests fail
- CI fails
- code generation corruption remains

### B.188 Definition of Done

PR-001 — Foundation — BACKEND is considered complete only when:

1. The backend has a stable, documented, modular architecture.
2. app.main imports and starts successfully.
3. Typed configuration and secret handling are implemented.
4. Database connectivity and transaction handling are stable.
5. Alembic migrations work from a fresh database.
6. API routing, validation, errors, logging, and request correlation are standardized.
7. Health and readiness endpoints are operational.
8. Authentication, authorization, and tenancy integration points are ready for PR-002, PR-003, and PR-004.
9. Cache, storage, background processing, audit, and observability foundations are available or explicitly documented for staged enablement.
10. Security defaults prevent common injection, leakage, traversal, and cross-tenant issues.
11. Backend tests and required verification commands pass.
12. Production runtime behavior is safe and configurable.
13. Future PracROC modules can be added without redesigning the backend foundation.
14. No critical foundation defect, migration blocker, security blocker, or data-isolation blocker remains.
15. Implementation evidence exists and no capability is claimed complete without successful verification.

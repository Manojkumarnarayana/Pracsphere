# PR-001-foundation — CHECKLIST.md

## 1. Purpose

This checklist tracks implementation and verification of **PR-001 — Foundation** for **PracROC**.

PR-001 must not be marked complete until all mandatory items below have been implemented, verified, and reflected in the related specification documents.

A ticked box means the file or content was seen in the source during the static review. It does not mean a command was run. Items that need execution (install, start, build, test, migrate, smoke, sign-off) stay unticked.

---

## 2. Project Structure

- [x] `pracROC/` application root exists.
- [x] Frontend structure exists (`frontend/`).
- [x] Backend structure exists (`backend/`).
- [x] `specs/` structure exists.
- [x] `seed-data/` structure exists where applicable (folders with `.gitkeep` only).
- [x] `docs/` structure exists where applicable.
- [x] `scripts/` structure exists where applicable.
- [x] Root README exists (`README.MD`).
- [x] Environment example file exists (`.env.example`).
- [x] `.gitignore` excludes local secrets and generated files (`.env`, `.venv/`, `node_modules/`, `dist/`, caches).
- [ ] No temporary/generated files are unintentionally committed (git was not inspected; `frontend/tsconfig.tsbuildinfo` is not covered by `.gitignore`).

---

## 3. Frontend Foundation

- [ ] Frontend dependencies install successfully.
- [ ] Frontend development server starts.
- [ ] Application loads successfully.
- [x] Main application shell exists (`frontend/src/layouts/AppLayout.tsx`).
- [x] Sidebar/navigation exists (`Sidebar.tsx`, 25 groups in `app/navigation.ts`).
- [x] Top bar exists (`Topbar.tsx`).
- [x] Command palette exists (`CommandPalette.tsx`, Ctrl/Cmd + K handler).
- [x] Main content layout exists (`.pr-shell__content`).
- [x] Routing foundation is configured (`app/hashRouter.ts`, `staticRoutes` and `patternRoutes` in `App.tsx`).
- [x] Active navigation resolver exists (`resolveActiveNav`).
- [ ] Active navigation states work.
- [ ] Unknown routes are handled (as built they fall back to `DashboardPage`; no not-found screen).
- [x] Loading state exists (`QueryState` skeleton).
- [x] Empty state exists (antd `Empty`, table `emptyText`, `ActivityList` `emptyText`).
- [x] Error state exists (`QueryState` alert with Retry).
- [x] Responsive layout foundation exists (media queries at 1280px, 1080px, 900px in `global.css`).
- [ ] PracROC visual system is applied consistently (needs a visual check in a browser).
- [x] Design tokens exist (`--pr-*` in `global.css`) and are mirrored in `app/theme.ts`.
- [x] Reusable buttons exist (antd `Button` themed in `theme.ts`; `LinkButton`).
- [x] Reusable cards exist (`SectionCard`, `StatCard`, `StatGrid`).
- [x] Reusable form controls exist (antd controls with themed heights; no PracROC form wrapper).
- [x] Reusable table styling exists (antd `Table` tokens in `theme.ts`, `.pr-table-wrap`).
- [x] Reusable status badge styling exists (`StatusTag`).
- [ ] Modal/drawer foundation exists where required (`components/dialogs` and `components/drawers` are empty; pages such as the command palette, `SelectOrganisationPage` and `UserProfilePage` use antd `Modal` directly).
- [x] Shared API client exists with token, tenant header and single refresh (`api/client.ts`).
- [x] Tenant-scoped query hook exists (`hooks/useTenantQuery.ts`).
- [x] Dashboard page is wired to the API (`pages/dashboard/DashboardPage.tsx`).
- [x] `main.tsx` mounts `AppProviders`.
- [x] Global search screen is wired to the API (`GlobalSearchPage.tsx` → `globalSearch` in `api/search.ts`).
- [x] Notifications screen is wired to the API (`NotificationsPage.tsx` → `api/notifications.ts`).
- [x] Select-organisation screen is wired to the API (`SelectOrganisationPage.tsx` → `listTenantDirectory`, `createTenant`).
- [x] User-profile screen is wired to the API (`UserProfilePage.tsx` → `api/auth.ts`).
- [ ] The four shell screens are reviewed against their mock prompts and observed working in a browser.
- [ ] System Health screen implemented (`pages/settings/SystemHealthPage.tsx` is a `PendingScreen` today).
- [ ] Permission-aware navigation (`app/permissions.ts` is a placeholder).
- [ ] API error envelope parsed in the client (`api/errors.ts` is a placeholder).
- [ ] `frontend/.env.example` exists.

---

## 4. Frontend Verification

- [ ] TypeScript check passes.

```bash
npx tsc --noEmit
```

- [ ] Production build succeeds.

```bash
npm run build
```

- [ ] Unit tests pass.

```bash
npx vitest run
```

- [ ] Browser smoke test passes against a configured `baseURL`.

```bash
npm run test:e2e
```

---

## 5. Backend Foundation

- [ ] Backend dependencies install successfully.
- [ ] Backend starts with `uvicorn app.main:app`.
- [x] FastAPI application object exists (`backend/app/main.py`).
- [x] Router registry applies the API prefix (`backend/app/api/router.py`).
- [x] Settings class with env-file loading exists (`backend/app/core/config.py`).
- [x] Production configuration guard exists (`_validate_security_settings`).
- [x] Standard error envelope and three handlers exist (`backend/app/core/exceptions.py`).
- [x] Request-ID middleware and access log exist (`backend/app/core/middleware.py`).
- [x] JSON and text log formatters with redaction exist (`backend/app/core/logging.py`).
- [x] Security-header middleware exists (`add_security_headers`).
- [x] CORS uses explicit methods and headers and exposes `X-Request-ID`.
- [x] API docs are conditional on `is_local_environment`.
- [x] Session dependency exists (`get_db`).
- [ ] Redis client exists (`core/redis.py` is a placeholder).
- [ ] Object-storage client exists.
- [ ] Pagination helper exists (`core/pagination.py` is a placeholder).
- [ ] Single version constant (`version.py` is malformed and unused).
- [ ] Dependencies are pinned.

---

## 6. API

- [x] `GET /health` is declared.
- [x] `GET /api/v1/health` is declared.
- [x] `GET /api/v1/health/live` is declared and has no dependency.
- [x] `GET /api/v1/health/ready` is declared and runs `SELECT 1`.
- [ ] Readiness covers Redis and object storage.
- [ ] Health endpoints verified against a running server.

---

## 7. Database and Migrations

- [x] Engine and session factory exist (`backend/app/core/database.py`).
- [x] Declarative base with naming convention exists (`backend/app/models/base.py`).
- [x] `TimestampMixin` exists.
- [x] `backend/alembic.ini` points at `migrations`.
- [x] `backend/migrations/env.py` uses `settings.database_url` and `Base.metadata`.
- [x] PR-001 adds no revision; the chain starts at `0002_authentication`.
- [ ] `script.py.mako` has a template.
- [ ] `python -m alembic heads` shows one head.
- [ ] `python -m alembic upgrade head` applies on an empty database.
- [ ] Timestamp defaults are time-zone aware with a server default.

---

## 8. Security Baseline

- [x] `.env` is ignored by git configuration.
- [x] Production compose requires all credentials from the environment.
- [x] All compose ports bind to `127.0.0.1`.
- [x] Validation errors omit submitted values.
- [x] Unhandled errors return a generic body.
- [x] Access log omits the query string.
- [ ] Start-up refusal observed with an insecure production configuration.
- [ ] Security and CORS headers observed on live responses.
- [ ] Content-Security-Policy defined for the frontend.
- [ ] Backend image runs as a non-root user.

---

## 9. Infrastructure and CI

- [x] `docker-compose.yml`, `docker-compose.dev.yml`, `docker-compose.prod.yml` define PostgreSQL, Redis and MinIO.
- [x] `backend/Dockerfile` exists.
- [x] `Makefile` (`dev`, `down`) and `Taskfile.yml` (`dev`) exist.
- [ ] `docker compose -f docker-compose.dev.yml up -d` starts all three services.
- [ ] Frontend Dockerfile exists.
- [ ] Application services are defined in compose or another deployment descriptor.
- [ ] `backend-ci.yml` runs backend tests (placeholder today).
- [ ] `frontend-ci.yml` runs type-check, build and tests (placeholder today).
- [ ] `migrations.yml`, `security.yml`, `tests.yml`, `release.yml` do real work (placeholders today).
- [ ] One backend port convention (8000 or 8010) is used everywhere.

---

## 10. Testing

- [x] `backend/tests/test_foundation.py` exists with 21 test functions.
- [x] `backend/tests/conftest.py` provides `api_client`.
- [x] Configuration, header and CORS tests exist in `backend/tests/test_security_hardening.py`.
- [x] `frontend/src/App.test.tsx` exists with one test.
- [ ] `python -m pytest tests/test_foundation.py -q` passes.
- [ ] `python -m pytest -q` passes.
- [x] Frontend unit tests for the route table and navigation resolver exist (`src/app/routes.test.tsx`, `src/app/navigation.test.ts`).
- [ ] Frontend unit tests for `hashRouter.ts`, the command palette, `QueryState` and the API client exist.
- [ ] `playwright.config.ts` defines `baseURL` and `testDir`.
- [x] `vitest.config.ts` excludes `e2e/**`.
- [ ] Database integration test against PostgreSQL exists.

---

## 11. Documentation and Acceptance

- [x] The 12 specification files exist in `specs/PR-001-foundation/`.
- [x] Root `README.MD`, `DESIGN.md` and `SECURITY.md` exist and are consistent with this folder.
- [ ] `.env.example` lists every setting in `Settings` (`LOG_LEVEL`, `LOG_FORMAT` and throttling settings are missing).
- [ ] Manual smoke script in [TESTING.md](TESTING.md) section 9 completed and recorded.
- [ ] Evidence listed in [ACCEPTANCE.md](ACCEPTANCE.md) section 13 captured.
- [ ] Acceptance sign-off recorded.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This checklist is the implementation and verification checklist for PR-001 — Foundation of PracROC.

PR-001 must not be marked complete until every mandatory item below is either:

- completed and verified; or
- explicitly marked N/A with a documented reason.

### B.2 Repository Foundation

Repository Structure

- [ ] pracROC/ project root exists.
- [ ] backend/ exists.
- [ ] frontend/ exists.
- [ ] specs/ exists.
- [ ] docs/ exists or documentation location is defined.
- [ ] scripts/ exists or scripts location is defined.
- [ ] tests/ exists or backend/frontend test locations are clearly defined.
- [ ] .env.example exists.
- [ ] Root README.md exists.
- [ ] Project structure is documented.
- [ ] No duplicate/unexplained application roots exist.
- [ ] Generated build files are excluded from source control.
- [ ] Temporary files are excluded from source control.
- [ ] IDE artifacts are excluded where appropriate.
- [ ] OS-generated artifacts are excluded.
- [ ] Local database files are excluded unless intentionally versioned.
- [ ] Local logs are excluded.
- [ ] node_modules/ is excluded.
- [ ] Python cache directories are excluded.
- [ ] Test cache directories are excluded.
- [ ] Frontend build outputs are excluded.
- [ ] Backend generated artifacts are excluded.

### B.3 Git Hygiene

- [ ] .gitignore exists.
- [ ] .gitignore covers frontend artifacts.
- [ ] .gitignore covers backend artifacts.
- [ ] .gitignore covers local environment files.
- [ ] .gitignore covers logs.
- [ ] .gitignore covers Python caches.
- [ ] .gitignore covers Node.js dependencies.
- [ ] No real .env file containing secrets is committed.
- [ ] No production database credentials are committed.
- [ ] No API keys are committed.
- [ ] No access tokens are committed.
- [ ] No private keys are committed.
- [ ] No object-storage credentials are committed.
- [ ] No JWT signing secrets are committed.
- [ ] No cloud provider credentials are committed.
- [ ] No hard-coded passwords are committed.
- [ ] Repository can be cloned cleanly.
- [ ] Fresh clone can be bootstrapped from documentation.

### B.4 Backend Bootstrap

- [ ] Backend entry point exists.
- [ ] app.main exists.
- [ ] Application imports successfully.
- [ ] Application factory exists or equivalent bootstrap is clear.
- [ ] Router registration is centralized.
- [ ] Middleware registration is centralized.
- [ ] Configuration loading is centralized.
- [ ] Startup lifecycle is implemented.
- [ ] Shutdown lifecycle is implemented.
- [ ] Critical resources are initialized during startup.
- [ ] Critical resources are closed during shutdown.
- [ ] Application does not depend on fragile import-order side effects.
- [ ] Backend start command is documented.
- [ ] Backend starts without unresolved import errors.
- [ ] Backend starts without circular import errors.
- [ ] Backend startup failures produce actionable errors.
- [ ] Backend process exits on fatal startup failure.
- [ ] Backend supports development mode.
- [ ] Backend supports test mode.
- [ ] Backend supports staging mode.
- [ ] Backend supports production mode.

### B.5 Backend Verification

- [ ] Run:

```text
python -c "import app.main"
```

- [ ] Command completes successfully.
- [ ] No import error occurs.
- [ ] No startup-time configuration crash occurs when valid config is present.
- [ ] No hidden circular import error exists.

### B.6 Configuration

- [ ] Central configuration module exists.
- [ ] Configuration uses typed validation.
- [ ] APP_NAME is configurable.
- [ ] APP_ENV is configurable.
- [ ] APP_HOST is configurable.
- [ ] APP_PORT is configurable.
- [ ] API_PREFIX is configurable.
- [ ] DATABASE_URL is configurable.
- [ ] Database pool size is configurable.
- [ ] Database overflow is configurable.
- [ ] Database timeout is configurable.
- [ ] Redis URL is configurable where applicable.
- [ ] CORS origins are configurable.
- [ ] Frontend URL is configurable.
- [ ] Log level is configurable.
- [ ] Secret key is configurable.
- [ ] Object storage settings are configurable where applicable.
- [ ] External integration URLs are configurable.
- [ ] Timeouts are configurable.
- [ ] Required configuration is validated.
- [ ] Invalid booleans fail validation.
- [ ] Invalid numbers fail validation.
- [ ] Invalid URLs fail validation.
- [ ] Invalid enum values fail validation.
- [ ] Missing mandatory values fail clearly.
- [ ] Production insecure defaults are rejected.
- [ ] Production debug mode is rejected or disabled.
- [ ] Configuration does not rely on hard-coded local paths.

### B.7 .env.example

- [ ] .env.example contains all required variables.
- [ ] .env.example contains no real secrets.
- [ ] .env.example documents optional variables.
- [ ] .env.example documents required variables.
- [ ] Obsolete variables are removed.
- [ ] Example values are safe placeholders.
- [ ] Example database URL is non-production.
- [ ] Example secret values are clearly placeholders.

### B.8 Secret Management

- [ ] Secrets are environment-driven.
- [ ] Secrets are not hard-coded.
- [ ] Secrets are not committed.
- [ ] Secrets are not logged.
- [ ] Secrets are not returned in APIs.
- [ ] Secrets can be rotated without code changes.
- [ ] Production placeholder secrets are blocked.
- [ ] Authentication secrets are separated from normal config values.
- [ ] Provider credentials are handled securely.
- [ ] Object storage secrets are handled securely.

### B.9 Database Foundation

- [ ] PostgreSQL is configured as the primary database or selected DB is documented.
- [ ] Database connection module exists.
- [ ] Connection pooling is configured.
- [ ] Pool size is configurable.
- [ ] Max overflow is configurable.
- [ ] Pool timeout is configurable.
- [ ] Connection pre-ping is enabled where appropriate.
- [ ] Database engine is created once per application process.
- [ ] Database engine is not created per request.
- [ ] Request-scoped session handling exists.
- [ ] Sessions are always released.
- [ ] Failed sessions are rolled back.
- [ ] Database credentials are not logged.
- [ ] Database connection errors are normalized.
- [ ] Database dependency is testable.
- [ ] Database health check is lightweight.

### B.10 Database Session Safety

- [ ] Session dependency exists.
- [ ] Session lifecycle is bounded to request/job scope.
- [ ] Session is closed after request.
- [ ] Session is rolled back on failure.
- [ ] Session does not leak across requests.
- [ ] Session does not leak across tenants.
- [ ] Async session strategy is documented if async.
- [ ] Sync session strategy is documented if sync.
- [ ] Sync DB access does not block async event loop incorrectly.

### B.11 Transaction Management

- [ ] Reusable transaction pattern exists.
- [ ] Multi-write operations can be atomic.
- [ ] Failed transactions rollback.
- [ ] Transaction boundaries are explicit.
- [ ] Service layer can control transactions.
- [ ] Repositories do not commit unpredictably unless documented.
- [ ] Audit writes can participate in critical transactions where required.
- [ ] Nested transaction behavior is understood.
- [ ] Concurrency conflicts are handled.

### B.12 Database Models

- [ ] Primary key strategy is defined.
- [ ] Identifier strategy is consistent.
- [ ] UTC timestamp convention is defined.
- [ ] created_at convention is defined.
- [ ] updated_at convention is defined.
- [ ] created_by convention is defined where applicable.
- [ ] updated_by convention is defined where applicable.
- [ ] Tenant-aware models can include tenant_id.
- [ ] Soft-delete strategy is defined.
- [ ] Foreign-key strategy is defined.
- [ ] Constraint naming is consistent.
- [ ] Index naming is consistent.
- [ ] Table naming uses snake_case.
- [ ] Column naming uses snake_case.
- [ ] Money does not use binary floating-point.
- [ ] Date/time fields use correct DB types.
- [ ] Nullable fields are intentional.

### B.13 Database Integrity

- [ ] Unique constraints enforce important uniqueness.
- [ ] Foreign keys enforce relational integrity.
- [ ] Cross-tenant relationship risk is considered.
- [ ] Common tenant filters have indexes.
- [ ] Foreign keys have indexes where useful.
- [ ] Status filters have indexes where useful.
- [ ] Common date queries have indexes where useful.
- [ ] Composite indexes match expected query patterns.
- [ ] No unbounded default query patterns are introduced.

### B.14 Alembic / Migration Foundation

- [ ] alembic.ini exists where Alembic is used.
- [ ] Migration environment is configured.
- [ ] Migration folder exists.
- [ ] Model metadata is connected to Alembic.
- [ ] Migration generation works.
- [ ] Migration upgrade works.
- [ ] Fresh database can migrate to head.
- [ ] Re-running upgrade does not corrupt schema.
- [ ] Migration failure returns non-zero status.
- [ ] Revision IDs are 32 characters or fewer.
- [ ] Migrations are version-controlled.
- [ ] Schema changes are not performed manually in production.
- [ ] Required DB extensions are created by migrations where needed.
- [ ] Seed data is separated appropriately.
- [ ] Demo data is not inserted into production automatically.
- [ ] Destructive migrations are reviewed.
- [ ] Large-table migration risks are reviewed.
- [ ] Rollback or recovery strategy is documented for risky migrations.

### B.15 Migration Verification

- [ ] Run:

```text
alembic upgrade head
```

- [ ] Command passes on current database.
- [ ] Command passes on a fresh database.
- [ ] No revision conflict exists.
- [ ] No duplicate head exists unless intentionally managed.
- [ ] No migration depends on local-only files.
- [ ] No revision ID exceeds 32 characters.

### B.16 API Foundation

- [ ] API base path is defined.
- [ ] Recommended /api/v1 convention is applied or documented.
- [ ] API router is modular.
- [ ] Feature routers can be added without rewriting root router.
- [ ] URL naming conventions are documented.
- [ ] HTTP method conventions are documented.
- [ ] HTTP status conventions are documented.
- [ ] JSON field naming convention is documented.
- [ ] Date/time serialization convention is documented.
- [ ] Identifier serialization convention is documented.
- [ ] Pagination convention is documented.
- [ ] Filtering convention is documented.
- [ ] Sorting convention is documented.
- [ ] Search convention is documented.
- [ ] Bulk operation pattern is documented.
- [ ] File API pattern is documented.
- [ ] Long-running operation pattern is documented.
- [ ] Idempotency pattern is documented.
- [ ] Optimistic concurrency pattern is documented.

### B.17 Health Endpoint

- [ ] GET /health exists.
- [ ] Endpoint is unauthenticated.
- [ ] Endpoint returns HTTP 200 when process is alive.
- [ ] Endpoint is fast.
- [ ] Endpoint does not expose secrets.
- [ ] Endpoint does not perform expensive dependency checks.
- [ ] Response shape is stable.

Recommended response:

```text
{
  "status": "ok"
}
```

### B.18 Readiness Endpoint

- [ ] GET /ready exists.
- [ ] Database readiness is checked.
- [ ] Redis readiness is checked if Redis is critical.
- [ ] Storage readiness is checked if storage is critical.
- [ ] Queue/broker readiness is checked if critical.
- [ ] Dependency checks have timeouts.
- [ ] HTTP 200 is returned when ready.
- [ ] HTTP 503 is returned when critical dependency blocks service.
- [ ] No secrets are exposed.
- [ ] Raw dependency exception text is not exposed.

### B.19 Request Validation

- [ ] Path parameters are validated.
- [ ] Query parameters are validated.
- [ ] Request bodies are validated.
- [ ] Enum values are validated.
- [ ] UUID/ULID/identifier formats are validated.
- [ ] String lengths are bounded.
- [ ] Array lengths are bounded.
- [ ] Numeric ranges are bounded.
- [ ] Date ranges are validated.
- [ ] URL fields are validated.
- [ ] Email fields are validated where required.
- [ ] Unknown writable fields are rejected by default.
- [ ] Validation happens before business logic.
- [ ] Validation errors use standardized responses.

### B.20 API Response Safety

- [ ] Response schemas are explicit.
- [ ] ORM models are not blindly returned.
- [ ] Password hashes cannot be serialized.
- [ ] Secret keys cannot be serialized.
- [ ] Refresh-token hashes cannot be serialized.
- [ ] Private keys cannot be serialized.
- [ ] Internal-only fields are excluded.
- [ ] Timestamps serialize consistently.
- [ ] Decimal values serialize consistently.
- [ ] Null behavior is consistent.

### B.21 Standard Error Handling

- [ ] Global exception handler exists.
- [ ] Known application exceptions map to stable error codes.
- [ ] Validation errors are normalized.
- [ ] 401 responses are normalized.
- [ ] 403 responses are normalized.
- [ ] 404 responses are normalized.
- [ ] 409 responses are normalized.
- [ ] 422 responses are normalized.
- [ ] 429 responses are normalized where rate limiting exists.
- [ ] 500 responses are normalized.
- [ ] 503 responses are normalized.
- [ ] Request ID is included where practical.
- [ ] Production stack traces are hidden.
- [ ] SQL errors are hidden.
- [ ] Filesystem paths are hidden.
- [ ] Internal exceptions are logged securely.

### B.22 Error Codes

- [ ] VALIDATION_ERROR exists.
- [ ] INVALID_REQUEST exists.
- [ ] UNAUTHENTICATED exists.
- [ ] FORBIDDEN or PERMISSION_DENIED exists.
- [ ] RESOURCE_NOT_FOUND exists.
- [ ] RESOURCE_CONFLICT exists.
- [ ] DUPLICATE_RESOURCE exists.
- [ ] TENANT_REQUIRED exists or is reserved for tenancy.
- [ ] TENANT_ACCESS_DENIED exists or is reserved.
- [ ] RATE_LIMITED exists or is reserved.
- [ ] DEPENDENCY_UNAVAILABLE exists.
- [ ] INTERNAL_ERROR exists.
- [ ] SERVICE_UNAVAILABLE exists.
- [ ] IDEMPOTENCY_CONFLICT exists or is reserved.
- [ ] Error codes are machine-readable and stable.

### B.23 Request ID

- [ ] Request ID middleware exists.
- [ ] Missing request ID results in generated ID.
- [ ] Trusted supplied request ID can be preserved if policy allows.
- [ ] Request ID is available in logs.
- [ ] Request ID is returned in response header.
- [ ] Request ID is included in error payloads where practical.
- [ ] Request ID can propagate to downstream services.
- [ ] Request ID does not leak across requests.

### B.24 Request Context

- [ ] Request-scoped context exists.
- [ ] Context supports request_id.
- [ ] Context supports user_id.
- [ ] Context supports tenant_id.
- [ ] Context supports organization/company context where required.
- [ ] Context supports session ID where needed.
- [ ] Context supports roles/permissions where needed.
- [ ] Context supports locale/timezone where needed.
- [ ] Context supports source IP metadata.
- [ ] Context supports user-agent metadata.
- [ ] Context is concurrency-safe.
- [ ] Context is async-safe.
- [ ] Context does not use global mutable user/tenant state.

### B.25 Authentication Integration Readiness

- [ ] Public route support exists.
- [ ] Protected route support exists or integration point is ready.
- [ ] Principal model can be attached to request.
- [ ] 401 response format is standardized.
- [ ] Authentication middleware/dependency insertion point exists.
- [ ] No development bypass is active in production.
- [ ] PR-002 can integrate without redesigning the application foundation.

### B.26 Authorization Integration Readiness

- [ ] Permission-check abstraction is planned/available.
- [ ] Role checks can be supported.
- [ ] Permission checks can be supported.
- [ ] Tenant-scoped authorization can be supported.
- [ ] Resource-level authorization can be supported.
- [ ] Ownership checks can be supported.
- [ ] State-based authorization can be supported.
- [ ] Backend remains authoritative for authorization.
- [ ] Frontend visibility is not treated as security.

### B.27 Tenancy Integration Readiness

- [ ] Tenant ID can be resolved per request.
- [ ] Tenant ID can be attached to request context.
- [ ] Tenant ID can flow to repository/service layers.
- [ ] Tenant ID can flow to background jobs.
- [ ] Tenant ID can flow to audit events.
- [ ] Cache keys can include tenant scope.
- [ ] Storage paths can include tenant scope.
- [ ] Logs can safely include tenant identifier.
- [ ] No global tenant state exists.
- [ ] Concurrent tenant requests remain isolated.
- [ ] PR-003 can integrate without foundational redesign.

### B.28 Repository Layer

- [ ] Repository abstraction exists where useful.
- [ ] Persistence logic is separated from route handlers.
- [ ] Tenant-aware queries can be enforced.
- [ ] Pagination logic can be reused.
- [ ] Filtering logic can be reused.
- [ ] Sorting logic can be reused.
- [ ] Repositories use parameterized queries.
- [ ] Repositories do not contain UI logic.
- [ ] Repository methods have clear transaction behavior.

### B.29 Service Layer

- [ ] Business logic lives outside route handlers.
- [ ] Services can orchestrate multiple repositories.
- [ ] Services can enforce domain validation.
- [ ] Services can enforce state transitions.
- [ ] Services can trigger audit events.
- [ ] Services can schedule background jobs.
- [ ] Services can call external adapters.
- [ ] Services are unit-testable.
- [ ] Services do not depend on HTTP request objects unnecessarily.

### B.30 Route Layer

- [ ] Route handlers remain thin.
- [ ] Route handlers parse/validate request.
- [ ] Route handlers resolve dependencies.
- [ ] Route handlers invoke service layer.
- [ ] Route handlers return standardized responses.
- [ ] Large business workflows are not embedded directly in routers.

### B.31 Structured Logging

- [ ] Central logging configuration exists.
- [ ] Log level is configurable.
- [ ] Production supports structured logs.
- [ ] Timestamp exists.
- [ ] Severity exists.
- [ ] Event/message exists.
- [ ] Request ID is included.
- [ ] Route is included where relevant.
- [ ] Method is included where relevant.
- [ ] Status code is included where relevant.
- [ ] Request duration is included.
- [ ] Tenant ID is included where safe.
- [ ] User ID is included where safe.
- [ ] Error stack trace is logged internally where appropriate.

### B.32 Log Redaction

- [ ] Passwords are redacted.
- [ ] Password hashes are redacted.
- [ ] Authorization headers are redacted.
- [ ] Access tokens are redacted.
- [ ] Refresh tokens are redacted.
- [ ] API keys are redacted.
- [ ] Secret keys are redacted.
- [ ] Private keys are redacted.
- [ ] OTP values are redacted.
- [ ] Database URLs/passwords are redacted.
- [ ] Storage credentials are redacted.
- [ ] Sensitive request bodies are not logged by default.

### B.33 Security Foundation

- [ ] Security baseline is documented.
- [ ] Production runs with debug disabled.
- [ ] Secrets are externalized.
- [ ] Input validation is enforced.
- [ ] Output serialization is controlled.
- [ ] Parameterized DB queries are used.
- [ ] Shell execution is avoided.
- [ ] Unsafe deserialization is avoided.
- [ ] Path traversal is prevented.
- [ ] SSRF risk is considered for outbound fetch functionality.
- [ ] Mass assignment is prevented.
- [ ] Tenant isolation is enforceable.
- [ ] IDOR risk is addressed.
- [ ] File uploads are constrained.
- [ ] Rate-limiting integration exists or is planned.
- [ ] Security headers are supported.
- [ ] CORS is secured.
- [ ] HTTPS is required in production.

### B.34 CORS

- [ ] CORS origins are configurable.
- [ ] Development origins are separate from production.
- [ ] Production wildcard origin is not used with credentials.
- [ ] Allowed methods are constrained.
- [ ] Allowed headers are constrained where practical.
- [ ] Credentials behavior is explicit.
- [ ] Preflight works for supported frontend requests.
- [ ] Disallowed origins are rejected.

### B.35 Security Headers

- [ ] X-Content-Type-Options is supported.
- [ ] Referrer-Policy is supported.
- [ ] Frame embedding is controlled.
- [ ] HSTS is configured at application/proxy layer for HTTPS production.
- [ ] CSP support exists where applicable.
- [ ] Permissions Policy support exists where applicable.
- [ ] Security-header responsibilities between backend and reverse proxy are documented.

### B.36 SQL Injection Safety

- [ ] All SQL is parameterized.
- [ ] Raw SQL use is reviewed.
- [ ] Dynamic sort fields use allowlists.
- [ ] Dynamic filter fields use allowlists.
- [ ] Dynamic operators use allowlists.
- [ ] User input is never concatenated directly into SQL.
- [ ] Search query implementation is injection-safe.

### B.37 Command Injection Safety

- [ ] Shell commands are avoided.
- [ ] Untrusted input is not passed to shell.
- [ ] shell=True is not used with user-controlled input.
- [ ] External command arguments are passed safely.
- [ ] Any unavoidable command execution has strict validation.

### B.38 Path Traversal Safety

- [ ] File paths are normalized.
- [ ] ../ traversal is blocked.
- [ ] User filenames are not trusted as storage paths.
- [ ] Storage keys use generated identifiers.
- [ ] Tenant storage prefixing is supported.
- [ ] File access remains inside controlled storage roots.

### B.39 SSRF Safety

- [ ] Outbound URL fetches validate schemes.
- [ ] Unsafe local/internal address ranges can be blocked where required.
- [ ] Redirect behavior is controlled.
- [ ] Timeouts are mandatory.
- [ ] Host allowlists can be used for restricted providers.
- [ ] Metadata endpoints are protected from arbitrary access patterns.

### B.40 Redis / Cache Foundation

- [ ] Redis integration is implemented or intentionally marked N/A.
- [ ] Redis URL is configurable.
- [ ] Redis client lifecycle is managed.
- [ ] Redis timeouts are configured.
- [ ] Redis key prefix exists.
- [ ] Tenant-aware keys include tenant context.
- [ ] Cache TTL is explicit.
- [ ] Cache failures do not corrupt source-of-truth data.
- [ ] Redis client shuts down cleanly.
- [ ] Redis health is checked if critical.
- [ ] Redis failure behavior is documented.

### B.41 Cache Key Convention

- [ ] Environment is included where needed.
- [ ] Tenant ID is included for tenant data.
- [ ] Domain/resource type is included.
- [ ] Cache keys are deterministic.
- [ ] User-private data does not use tenant-global key accidentally.
- [ ] Cache invalidation strategy is defined.

### B.42 Object Storage Foundation

- [ ] Storage abstraction exists or is intentionally marked N/A.
- [ ] Local development storage is supported where needed.
- [ ] S3-compatible/object storage can be supported.
- [ ] Provider configuration is environment-driven.
- [ ] Bucket/container is configurable.
- [ ] Credentials are not exposed.
- [ ] Upload API is abstracted.
- [ ] Download API is abstracted.
- [ ] Delete API is abstracted.
- [ ] Presigned upload can be supported.
- [ ] Presigned download can be supported.
- [ ] Tenant isolation can be applied to storage paths.

### B.43 File Upload Security

- [ ] Maximum file size is configurable.
- [ ] MIME type validation exists.
- [ ] Extension validation exists where appropriate.
- [ ] Filename sanitization exists.
- [ ] Generated storage key is used.
- [ ] Path traversal is prevented.
- [ ] Tenant access is checked before upload.
- [ ] Download authorization is checked.
- [ ] Antivirus/malware scan hook can be introduced.
- [ ] Upload metadata is auditable where needed.

### B.44 External HTTP Client

- [ ] Shared HTTP client exists or pattern is defined.
- [ ] Connect timeout exists.
- [ ] Read timeout exists.
- [ ] Total timeout exists where appropriate.
- [ ] Retry rules are explicit.
- [ ] Request ID can propagate.
- [ ] Tenant context can propagate only through trusted internal mechanisms.
- [ ] Provider credentials are injected safely.
- [ ] Raw provider errors are normalized.
- [ ] Clients close during shutdown.

### B.45 External Integrations

- [ ] Provider-specific code is isolated behind adapters.
- [ ] Routes do not call providers directly.
- [ ] Services consume provider interfaces.
- [ ] Provider timeouts are bounded.
- [ ] Provider retries are bounded.
- [ ] Non-idempotent calls are not blindly retried.
- [ ] Provider secrets are redacted.
- [ ] Failure mapping is standardized.

### B.46 Background Jobs

- [ ] Background job framework is selected or intentionally deferred.
- [ ] Worker start command is documented.
- [ ] Worker uses same configuration system.
- [ ] Worker uses structured logging.
- [ ] Worker has database access.
- [ ] Worker can receive tenant context.
- [ ] Worker can receive actor context.
- [ ] Job status is represented.
- [ ] Retry policy exists.
- [ ] Maximum retry count exists.
- [ ] Infinite retries are prevented.
- [ ] Failed jobs remain inspectable.
- [ ] Job idempotency is considered.
- [ ] Worker shutdown is graceful.

### B.47 Job States

- [ ] queued supported.
- [ ] running supported.
- [ ] succeeded supported.
- [ ] failed supported.
- [ ] cancelled supported where applicable.
- [ ] retrying supported if retries are exposed.
- [ ] scheduled supported if scheduling is used.

### B.48 Scheduler

- [ ] Scheduler is implemented or intentionally deferred.
- [ ] Scheduler process/start command is documented.
- [ ] Multiple instances do not create uncontrolled duplicates.
- [ ] Distributed locking/leader strategy exists where needed.
- [ ] Timezone handling is explicit.
- [ ] Missed-run behavior is defined.
- [ ] Scheduled execution is logged.
- [ ] Scheduler failures are visible.
- [ ] Production scheduler does not depend on a developer machine.

### B.49 Audit Foundation

- [ ] Standard audit event model is defined.
- [ ] Audit service exists or interface is defined.
- [ ] Tenant ID can be recorded.
- [ ] Actor ID can be recorded.
- [ ] Action can be recorded.
- [ ] Resource type can be recorded.
- [ ] Resource ID can be recorded.
- [ ] Request ID can be recorded.
- [ ] Timestamp can be recorded.
- [ ] Safe metadata can be recorded.
- [ ] Audit events are append-only by design.
- [ ] Passwords are not stored in audit metadata.
- [ ] Tokens are not stored in audit metadata.
- [ ] Secrets are not stored in audit metadata.
- [ ] Critical operations can fail if mandatory audit write fails.

### B.50 Domain Event Readiness

- [ ] Event ID can be generated.
- [ ] Event type convention exists.
- [ ] Event versioning can be supported.
- [ ] Tenant ID can be included.
- [ ] Actor ID can be included.
- [ ] Resource ID can be included.
- [ ] Event time is recorded.
- [ ] Payload excludes secrets.
- [ ] Outbox pattern can be introduced if needed.

### B.51 Observability

- [ ] Structured logs exist.
- [ ] Metrics hooks exist.
- [ ] Tracing hooks exist or are intentionally deferred.
- [ ] Error monitoring hooks exist or are intentionally deferred.
- [ ] Request latency can be measured.
- [ ] Error rate can be measured.
- [ ] Database latency can be measured.
- [ ] Worker failures can be measured.
- [ ] Queue depth can be measured where queue exists.
- [ ] External API latency can be measured.
- [ ] Sensitive labels are avoided.

### B.52 Metrics

- [ ] HTTP request count metric supported.
- [ ] HTTP latency metric supported.
- [ ] HTTP status metric supported.
- [ ] Database pool metric support considered.
- [ ] Database latency metric support considered.
- [ ] Redis error metric support considered.
- [ ] Storage error metric support considered.
- [ ] Worker count/failure metrics considered.
- [ ] Queue metrics considered.
- [ ] Route labels use normalized route templates.

### B.53 Error Monitoring

- [ ] Unhandled backend exceptions can be captured.
- [ ] Error monitoring is config-driven.
- [ ] Error-monitoring DSN/key is not hard-coded.
- [ ] Sensitive request data is filtered.
- [ ] Production stack traces remain internal.
- [ ] Request ID is available for correlation.

### B.54 API Documentation

- [ ] OpenAPI generation works where framework supports it.
- [ ] API schema generation does not crash.
- [ ] Health endpoint appears correctly if intended.
- [ ] Readiness endpoint appears correctly if intended.
- [ ] Request schemas are documented.
- [ ] Response schemas are documented.
- [ ] Authentication scheme can be represented.
- [ ] Tags are used.
- [ ] Production docs exposure is configurable.
- [ ] No real credentials appear in examples.
- [ ] No secrets appear in documentation.

### B.55 Pagination

- [ ] Default page size exists.
- [ ] Maximum page size exists.
- [ ] Page number is validated.
- [ ] Page size is validated.
- [ ] Pagination metadata is standardized.
- [ ] Sorting is deterministic.
- [ ] Tie-breaker ordering exists where required.
- [ ] Unbounded list endpoints are avoided.

Recommended:

page=1

page_size=25

max page_size=100

### B.56 Filtering

- [ ] Filter schemas are explicit.
- [ ] Unknown filters are rejected or ignored consistently.
- [ ] Filter values are validated.
- [ ] Tenant scope cannot be overridden via filter.
- [ ] Sensitive/internal fields cannot be filtered arbitrarily.
- [ ] Date-range filters validate ordering.

### B.57 Sorting

- [ ] Sortable fields use allowlist.
- [ ] Ascending convention is defined.
- [ ] Descending convention is defined.
- [ ] Unknown sort fields are rejected.
- [ ] Raw sort strings are never interpolated directly into SQL.

Recommended:

sort=created_at

sort=-created_at

### B.58 Search

- [ ] Search query length is bounded.
- [ ] Search is tenant-scoped.
- [ ] Search results are paginated.
- [ ] Search implementation is injection-safe.
- [ ] Search does not expose protected fields.
- [ ] Search does not query all fields indiscriminately.
- [ ] Expensive search patterns are constrained.

### B.59 Idempotency

- [ ] Idempotency strategy is defined for critical commands.
- [ ] Idempotency-Key can be accepted.
- [ ] Same key + same request can return prior result.
- [ ] Same key + different request can return conflict.
- [ ] Keys are scoped by tenant/actor/action.
- [ ] Key retention is defined.
- [ ] Stored request fingerprints do not expose sensitive payloads.

### B.60 Optimistic Concurrency

- [ ] Resource versioning strategy exists or is documented.
- [ ] ETag strategy is considered.
- [ ] If-Match strategy is considered.
- [ ] Stale writes can be rejected.
- [ ] Concurrency error uses stable status/error code.

### B.61 Rate Limiting

- [ ] Rate-limit integration exists or is documented.
- [ ] Anonymous routes can be limited.
- [ ] Authentication routes can be limited more strictly.
- [ ] User-level limits can be supported.
- [ ] Tenant-level limits can be supported.
- [ ] IP-level limits can be supported.
- [ ] 429 response is standardized.
- [ ] Retry-After can be returned.
- [ ] Rate-limit storage failure behavior is defined.

### B.62 Timeouts

- [ ] External HTTP calls have timeouts.
- [ ] Database pool acquisition has timeout.
- [ ] Background jobs can have execution limits.
- [ ] File/storage operations have bounded time where possible.
- [ ] No request waits indefinitely on external network operations.

### B.63 Long-Running Operations

- [ ] Long-running operations can be moved to background jobs.
- [ ] 202 Accepted pattern is documented.
- [ ] Job ID can be returned.
- [ ] Job status can be queried.
- [ ] Job failure can be surfaced.
- [ ] Large exports do not block normal HTTP requests unnecessarily.
- [ ] Large imports can be asynchronous.

### B.64 Frontend Bootstrap

- [ ] Frontend project exists.
- [ ] Frontend package manager is documented.
- [ ] package.json exists.
- [ ] Lockfile exists.
- [ ] Dependencies install successfully.
- [ ] Development server starts.
- [ ] Root application renders.
- [ ] Initial page has no fatal console errors.
- [ ] Frontend environment variables are supported.
- [ ] API base URL is configurable.
- [ ] Production build command is documented.

### B.65 Frontend Application Shell

- [ ] Root application shell exists.
- [ ] Router provider exists.
- [ ] Query/data provider exists where used.
- [ ] Authentication provider hook exists.
- [ ] Tenant provider hook exists.
- [ ] Notification provider exists.
- [ ] Error boundary exists.
- [ ] Theme provider exists where applicable.
- [ ] Layout provider exists where applicable.
- [ ] Providers are not duplicated unnecessarily.

### B.66 Frontend Routing

- [ ] Routing library/config exists.
- [ ] Root route exists.
- [ ] 404 route exists.
- [ ] Protected-route mechanism can be supported.
- [ ] Tenant-aware routing can be supported.
- [ ] Feature routes can be added modularly.
- [ ] Internal navigation avoids full page reload.
- [ ] Route loading errors are handled.
- [ ] Page titles can update by route.
- [ ] Breadcrumb foundation can be supported.

### B.67 Frontend API Client

- [ ] Central API client exists.
- [ ] Base URL is configurable.
- [ ] JSON serialization is standardized.
- [ ] Authorization header injection exists or hook is ready.
- [ ] Tenant header injection exists or hook is ready.
- [ ] Request ID header support exists.
- [ ] Timeout behavior exists.
- [ ] Cancellation is supported where practical.
- [ ] Errors are normalized.
- [ ] 401 handling hook exists.
- [ ] Tokens are not logged.
- [ ] Feature modules use shared API client.

### B.68 Frontend Query/Data Layer

- [ ] Query client/provider exists where query library is used.
- [ ] Query key convention exists.
- [ ] Tenant ID can be included in tenant-specific keys.
- [ ] Retry behavior is explicit.
- [ ] Authentication failures do not retry indefinitely.
- [ ] Mutations can invalidate queries.
- [ ] Logout can clear protected cache.
- [ ] Tenant switching can clear/isolate cache.
- [ ] Previous tenant data cannot flash into next tenant.
- [ ] Sensitive data does not survive user-session changes improperly.

### B.69 Frontend Error Boundary

- [ ] Global error boundary exists.
- [ ] Unexpected rendering errors show controlled UI.
- [ ] Raw stack traces are not shown in production.
- [ ] Retry/recovery action exists where reasonable.
- [ ] Error monitoring can receive frontend errors.
- [ ] Blank-screen failure is avoided.

### B.70 Frontend Loading States

- [ ] Reusable page loading state exists.
- [ ] Reusable component loading state exists.
- [ ] Reusable button loading state exists.
- [ ] Skeletons/spinners are consistent.
- [ ] Loading states are accessible.
- [ ] Duplicate submit is prevented while mutation is pending.
- [ ] Loading state does not unnecessarily block unrelated content.

### B.71 Frontend Empty States

- [ ] No-records state exists.
- [ ] No-search-results state exists.
- [ ] No-permission state exists.
- [ ] Not-configured state exists.
- [ ] Filtered-empty state exists.
- [ ] Empty screens do not appear as unexplained blank pages.

### B.72 Frontend Error States

- [ ] Generic error state exists.
- [ ] Network error state exists.
- [ ] Permission error state exists.
- [ ] Not-found state exists.
- [ ] Retry action exists where appropriate.
- [ ] Raw API errors are normalized before display.
- [ ] Raw stack traces are never rendered to users.

### B.73 Frontend Forms

- [ ] Shared form pattern exists.
- [ ] Labels are present.
- [ ] Required fields are indicated.
- [ ] Client validation is supported.
- [ ] Server validation errors are supported.
- [ ] Field-level errors are supported.
- [ ] Form-level errors are supported.
- [ ] Disabled state is supported.
- [ ] Submit loading state is supported.
- [ ] Duplicate submit is prevented.
- [ ] Failed submission preserves user input.
- [ ] Keyboard navigation works.
- [ ] Reset behavior is defined.

### B.74 Frontend Notifications

- [ ] Success notification exists.
- [ ] Error notification exists.
- [ ] Warning notification exists.
- [ ] Info notification exists.
- [ ] Critical validation is not shown only in toast.
- [ ] Notifications are accessible.
- [ ] Duplicate/noisy notifications are controlled.

### B.75 Frontend Responsive Baseline

- [ ] Desktop layout works.
- [ ] Tablet layout works.
- [ ] Mobile behavior is defined.
- [ ] Navigation works on smaller widths.
- [ ] No uncontrolled horizontal overflow.
- [ ] Tables have responsive behavior.
- [ ] Forms remain usable.
- [ ] Dialogs remain usable.
- [ ] Drawers remain usable.
- [ ] Buttons do not overflow containers.
- [ ] Long labels wrap safely.

### B.76 Frontend Accessibility Baseline

- [ ] Keyboard navigation works.
- [ ] Focus indicators are visible.
- [ ] Buttons are semantically correct.
- [ ] Inputs have labels.
- [ ] Dialog focus is managed.
- [ ] Icon-only buttons have accessible labels.
- [ ] Color is not the only status indicator.
- [ ] Heading hierarchy is reasonable.
- [ ] Form errors are associated with fields where practical.
- [ ] Loading state is exposed to assistive technology where practical.
- [ ] Interactive elements have sufficient hit targets.

### B.77 Shared UI Foundation

- [ ] Button primitive exists.
- [ ] Input primitive exists.
- [ ] Select primitive exists.
- [ ] Checkbox primitive exists.
- [ ] Radio primitive exists.
- [ ] Dialog primitive exists.
- [ ] Drawer primitive exists.
- [ ] Card primitive exists.
- [ ] Badge primitive exists.
- [ ] Alert primitive exists.
- [ ] Table primitive exists.
- [ ] Pagination primitive exists.
- [ ] Tabs primitive exists.
- [ ] Tooltip primitive exists.
- [ ] Dropdown primitive exists.
- [ ] Loading primitive exists.
- [ ] Empty-state primitive exists.
- [ ] Error-state primitive exists.
- [ ] Destructive action variant exists.
- [ ] Disabled state is consistent.

### B.78 Frontend Layout Foundation

- [ ] Header/top navigation can be rendered.
- [ ] Main sidebar can be rendered.
- [ ] Secondary navigation can be rendered.
- [ ] Breadcrumb area exists or can be added.
- [ ] Page title area exists.
- [ ] Page actions area exists.
- [ ] Main content area exists.
- [ ] Modal/drawer layers exist.
- [ ] Notifications layer exists.
- [ ] Layout is not hard-coded to one module.

### B.79 Frontend TypeScript

- [ ] TypeScript is enabled.
- [ ] Strictness level is documented.
- [ ] Shared types are organized.
- [ ] API response types are defined.
- [ ] any usage is controlled.
- [ ] Broad @ts-ignore usage is avoided.
- [ ] Type errors are not suppressed globally.

### B.80 Frontend Type Check

- [ ] Run:

```text
npx tsc --noEmit
```

- [ ] Command passes.
- [ ] No unresolved module errors.
- [ ] No JSX/TSX type errors.
- [ ] No route typing errors.
- [ ] No provider typing errors.
- [ ] No API client typing errors.

### B.81 Frontend Linting

- [ ] ESLint or equivalent is configured.
- [ ] Lint command is documented.
- [ ] Lint command passes.
- [ ] Unused imports are detected.
- [ ] React hook rules are enabled where React is used.
- [ ] Dangerous patterns are flagged.
- [ ] Lint errors block CI where required.

### B.82 Frontend Formatting

- [ ] Formatter is configured.
- [ ] Formatting command is documented.
- [ ] TS files format consistently.
- [ ] TSX files format consistently.
- [ ] JSON files format consistently where required.
- [ ] Generated files are excluded if necessary.

### B.83 Frontend Production Build

- [ ] Production build command exists.
- [ ] Production build passes.
- [ ] No unresolved imports.
- [ ] No build-time crashes.
- [ ] No production secret leakage.
- [ ] No server-only credentials are bundled.
- [ ] Static assets resolve correctly.
- [ ] Base path configuration works where required.

### B.84 Frontend Security

- [ ] Tokens are not logged.
- [ ] Tokens are not placed in URLs.
- [ ] Raw HTML rendering is avoided.
- [ ] Any raw HTML is sanitized.
- [ ] Unsafe javascript: URLs are blocked/avoided.
- [ ] Logout clears auth state.
- [ ] Logout clears protected query cache.
- [ ] Tenant switch clears/isolate tenant state.
- [ ] Sensitive state is not persisted unnecessarily.
- [ ] Browser storage usage is documented.
- [ ] CSRF requirements are understood if cookie auth is used.

### B.85 Backend Testing Framework

- [ ] Pytest or equivalent is configured.
- [ ] Test command is documented.
- [ ] conftest.py exists where useful.
- [ ] Test DB configuration exists.
- [ ] Tests never use production DB.
- [ ] Test isolation strategy exists.
- [ ] Test fixtures/factories are reusable.
- [ ] Test failures return non-zero status.

### B.86 Required Backend Tests

- [ ] Application import test exists.
- [ ] Health endpoint test exists.
- [ ] Readiness success test exists.
- [ ] Readiness dependency failure test exists.
- [ ] Request ID generation test exists.
- [ ] Request ID propagation test exists.
- [ ] 404 test exists.
- [ ] Validation error test exists.
- [ ] Global exception normalization test exists.
- [ ] Configuration validation test exists.
- [ ] Database connection test exists.
- [ ] Migration test exists.
- [ ] CORS test exists.
- [ ] Production stack trace leakage test exists.

### B.87 Backend Test Command

- [ ] Run:

```text
pytest
```

- [ ] Foundation tests pass.
- [ ] No skipped critical tests without explanation.
- [ ] No flaky foundation tests remain.
- [ ] Tests do not depend on execution order.

### B.88 Frontend Testing Framework

- [ ] Frontend test framework exists or explicit implementation milestone is documented.
- [ ] Test command is documented.
- [ ] Application shell smoke test exists.
- [ ] Shared utility tests exist where useful.
- [ ] API client tests exist where useful.
- [ ] Error boundary test exists where useful.
- [ ] Test environment uses non-production configuration.

### B.89 Integration Testing

- [ ] Database integration tests exist.
- [ ] Transaction rollback behavior is tested.
- [ ] Repository behavior is tested.
- [ ] Redis adapter is tested if enabled.
- [ ] Storage adapter is tested if enabled.
- [ ] External adapters can be mocked.
- [ ] Request context behavior is tested.
- [ ] Tenant context does not leak between concurrent tests.

### B.90 Security Testing

- [ ] SQL injection attempts are tested.
- [ ] Unsafe sort values are tested.
- [ ] Unsafe filter values are tested.
- [ ] Cross-tenant access pattern is tested when tenancy arrives.
- [ ] Mass assignment attempts are tested.
- [ ] Path traversal attempts are tested.
- [ ] Unsupported content types are tested.
- [ ] Oversized payload behavior is tested where configured.
- [ ] Secret leakage in errors is tested.
- [ ] Production stack traces are hidden.
- [ ] Invalid request IDs are handled safely.

### B.91 CI Foundation

- [ ] CI configuration exists.
- [ ] CI installs backend dependencies.
- [ ] CI installs frontend dependencies.
- [ ] CI runs backend import check.
- [ ] CI runs backend lint.
- [ ] CI runs backend tests.
- [ ] CI runs migrations.
- [ ] CI runs frontend lint.
- [ ] CI runs TypeScript check.
- [ ] CI runs frontend tests where configured.
- [ ] CI runs frontend production build.
- [ ] CI fails on required check failure.
- [ ] CI does not print secrets.
- [ ] CI uses reproducible dependency installation.
- [ ] Pull requests trigger CI.
- [ ] Main branch is protected by required checks where repository settings allow.

### B.92 Dependency Management

Backend

- [ ] Dependency manager is selected.
- [ ] Dependency file exists.
- [ ] Lock strategy exists.
- [ ] Development dependencies are separated where practical.
- [ ] Unused dependencies are removed.
- [ ] Vulnerability review is possible.

Frontend

- [ ] package.json exists.
- [ ] Lockfile exists.
- [ ] One package manager is standard.
- [ ] Duplicate lockfiles are removed unless justified.
- [ ] CI uses same package manager.
- [ ] Dependency install is reproducible.

### B.93 Local Development

- [ ] Prerequisites are documented.
- [ ] Python version is documented.
- [ ] Node version is documented.
- [ ] Package manager is documented.
- [ ] PostgreSQL setup is documented.
- [ ] Redis setup is documented if required.
- [ ] Object storage setup is documented if required.
- [ ] Environment setup is documented.
- [ ] Migration command is documented.
- [ ] Backend dev command is documented.
- [ ] Frontend dev command is documented.
- [ ] Test commands are documented.
- [ ] Lint commands are documented.
- [ ] Build commands are documented.
- [ ] Common troubleshooting is documented.

### B.94 Cross-Platform Development

- [ ] Windows development is supported.
- [ ] PowerShell commands are documented where needed.
- [ ] Cross-platform filesystem handling is used.
- [ ] Application code does not hard-code Windows paths.
- [ ] Application code does not hard-code Linux paths.
- [ ] pathlib or equivalent is used for filesystem operations.

### B.95 PowerShell Code Generation Safety

For any PracROC batch scripts that generate code:

- [ ] Code uses literal single-quoted here-strings:

@'

...

'@

- [ ] Closing '@ starts at column 0.
- [ ] Expandable " ... "@ is not used for generated source code.
- [ ] $ inside generated code cannot be unintentionally interpolated.
- [ ] Backticks cannot corrupt generated code.
- [ ] URLs cannot be corrupted by interpolation.
- [ ] Regex-sensitive text is protected.
- [ ] Placeholder replacement is used when substitution is required.
- [ ] Patch operations are idempotent.
- [ ] Missing patch markers cause failure.
- [ ] Existing files are not blindly overwritten unless intended.
- [ ] [regex]::Escape(...) is used for literal regex match text where required.

### B.96 Corruption Scan

Before declaring a batch successful:

- [ ] Check for unintended lines beginning with:

```text
/api/
```

- [ ] Check for malformed patterns such as:

=\s*#

- [ ] Check for broken // inside URLs.
- [ ] Check for broken quote delimiters.
- [ ] Check for malformed imports.
- [ ] Check for malformed route definitions.
- [ ] Check for accidental PowerShell variable expansion.
- [ ] Check for damaged JSON.
- [ ] Check for damaged Python.
- [ ] Check for damaged TypeScript/TSX.
- [ ] Any corruption found is fixed before success is printed.

### B.97 Docker / Container Foundation

If container deployment is used:

- [ ] Backend Dockerfile exists.
- [ ] Frontend Dockerfile exists if independently deployed.
- [ ] Build succeeds.
- [ ] Runtime image does not include unnecessary dev tools.
- [ ] .dockerignore exists.
- [ ] Secrets are not baked into image.
- [ ] Environment variables configure runtime.
- [ ] Container exits on fatal startup failure.
- [ ] Container supports graceful shutdown.
- [ ] Health check can be configured.
- [ ] Non-root runtime user is considered.
- [ ] File permissions are safe.

### B.98 Docker Compose / Local Dependencies

If Compose is used:

- [ ] PostgreSQL service exists.
- [ ] Redis service exists where required.
- [ ] Object storage service exists where required.
- [ ] Volumes are configured.
- [ ] Development credentials are clearly non-production.
- [ ] Ports are documented.
- [ ] Service dependencies are documented.
- [ ] Application does not assume Compose-specific hostnames outside relevant environment.

### B.99 Reverse Proxy Readiness

- [ ] Backend works behind reverse proxy.
- [ ] Forwarded headers are handled safely.
- [ ] Trusted proxy list is configurable.
- [ ] Client IP is not trusted from arbitrary headers.
- [ ] HTTPS scheme is reconstructed correctly behind TLS termination.
- [ ] Request IDs can pass through proxy.
- [ ] Upload size limits are coordinated with proxy.
- [ ] Timeouts are coordinated with proxy.

### B.100 Graceful Shutdown

- [ ] SIGTERM handling works.
- [ ] New work stops being accepted appropriately.
- [ ] Database pool closes.
- [ ] Redis client closes.
- [ ] HTTP clients close.
- [ ] Storage clients close.
- [ ] Worker resources close.
- [ ] Shutdown is bounded.
- [ ] In-flight request behavior is documented.
- [ ] Job shutdown behavior is documented.

### B.101 Performance Baseline

- [ ] No DB engine creation per request.
- [ ] No unbounded list endpoints.
- [ ] No obvious N+1 query patterns in foundation code.
- [ ] External HTTP clients are reused.
- [ ] Configuration is not reparsed excessively.
- [ ] Blocking calls are not placed in async paths improperly.
- [ ] DB pool limits are configurable.
- [ ] Request duration is measurable.
- [ ] Response sizes are bounded.
- [ ] Pagination is mandatory for scalable list APIs.

### B.102 API Performance Safety

- [ ] Maximum page size exists.
- [ ] Search result size is bounded.
- [ ] Bulk operation size is bounded.
- [ ] File upload size is bounded.
- [ ] Date-range searches are bounded where necessary.
- [ ] Nested expansion is bounded.
- [ ] Expensive exports are asynchronous.
- [ ] External provider calls have deadlines.

### B.103 Documentation

- [ ] Root README is complete.
- [ ] Backend README exists or root README covers backend.
- [ ] Frontend README exists or root README covers frontend.
- [ ] Architecture summary exists.
- [ ] Environment variables are documented.
- [ ] Migration workflow is documented.
- [ ] Testing workflow is documented.
- [ ] CI workflow is documented.
- [ ] Development commands are documented.
- [ ] Security assumptions are documented.
- [ ] Operational dependencies are documented.
- [ ] Known limitations are documented.

### B.104 PR-001 Spec Documents

Verify the following exist and contain complete content:

- [ ] ACCEPTANCE.md
- [ ] API.md
- [ ] BACKEND.md
- [ ] CHECKLIST.md
- [ ] DATABASE.md
- [ ] FRONTEND.md
- [ ] MIGRATION.md
- [ ] README.md
- [ ] REQUIREMENTS.md
- [ ] SECURITY.md
- [ ] SPEC.md
- [ ] TESTING.md

### B.105 Documentation Consistency

- [ ] Documents do not contradict one another.
- [ ] Commands match the actual repository.
- [ ] Paths match the actual repository.
- [ ] Technology names match implementation.
- [ ] Environment variables match implementation.
- [ ] No placeholder-only document remains.
- [ ] No obsolete architecture remains documented as current.
- [ ] No unfinished TODO is presented as completed functionality.

### B.106 Required Verification Sequence

Run the required checks before marking PR-001 complete.

Backend Import

```text
python -c "import app.main"
```

- [ ] Passed.

Database Migration

```text
alembic upgrade head
```

- [ ] Passed.

Backend Tests

```text
pytest
```

- [ ] Passed.

Frontend Type Check

```text
npx tsc --noEmit
```

- [ ] Passed.

Frontend Lint

```text
npm run lint
```

or repository-equivalent command.

- [ ] Passed.

Frontend Tests

```text
npm test
```

or repository-equivalent command.

- [ ] Passed or explicitly N/A with documented reason.

Frontend Build

```text
npm run build
```

or package-manager equivalent.

- [ ] Passed.

### B.107 Foundation Smoke Tests

- [ ] Backend starts.
- [ ] Frontend starts.
- [ ] Database connects.
- [ ] /health returns 200.
- [ ] /ready reports correct state.
- [ ] Frontend can call backend health/API endpoint.
- [ ] Request ID appears in backend response/logging.
- [ ] Unknown backend route returns controlled 404.
- [ ] Unknown frontend route shows not-found page.
- [ ] Backend validation errors are controlled.
- [ ] Frontend API errors render controlled state.
- [ ] Fresh DB migration succeeds.
- [ ] Graceful backend shutdown succeeds.

### B.108 Security Smoke Tests

- [ ] No secret appears in browser bundle.
- [ ] No secret appears in API response.
- [ ] No secret appears in normal logs.
- [ ] Production exception does not expose stack trace.
- [ ] CORS blocks disallowed production origin.
- [ ] SQL-like input cannot alter query structure.
- [ ] Path traversal attempt is rejected.
- [ ] Unknown write fields cannot change protected properties.
- [ ] Tenant-context architecture does not trust client tenant ID blindly.
- [ ] Debug/test routes are disabled in production.

### B.109 Failure-State Tests

- [ ] Database unavailable state is controlled.
- [ ] Redis unavailable state is controlled where Redis exists.
- [ ] Storage unavailable state is controlled where storage exists.
- [ ] External provider timeout is controlled.
- [ ] Invalid environment configuration fails clearly.
- [ ] Missing required secret fails clearly.
- [ ] Invalid database URL fails clearly.
- [ ] Readiness reports not ready for critical dependency outage.
- [ ] Optional dependency outage can degrade safely where intended.

### B.110 Production Readiness

- [ ] Debug disabled.
- [ ] Auto reload disabled.
- [ ] Development authentication bypass disabled.
- [ ] Test-only endpoints disabled.
- [ ] Production CORS configured.
- [ ] HTTPS assumed/enforced at deployment.
- [ ] Trusted proxy handling configured.
- [ ] Production secrets are externalized.
- [ ] Database pool is sized appropriately.
- [ ] Worker concurrency is configurable.
- [ ] Logging level is appropriate.
- [ ] Error monitoring can be enabled.
- [ ] Metrics can be enabled.
- [ ] API docs exposure is intentionally configured.
- [ ] Health/readiness endpoints remain available for infrastructure.

### B.111 Dependency Readiness Classification

For every external dependency:

- [ ] Dependency is classified as critical or optional.
- [ ] Startup behavior is defined.
- [ ] Readiness behavior is defined.
- [ ] Runtime failure behavior is defined.
- [ ] Timeout is defined.
- [ ] Retry behavior is defined.
- [ ] Logging behavior is defined.
- [ ] Metrics behavior is defined.

Applicable dependencies:

- [ ] PostgreSQL
- [ ] Redis
- [ ] Object storage
- [ ] Queue/broker
- [ ] External APIs
- [ ] Error monitoring
- [ ] Metrics/tracing platform

### B.112 Data Integrity

- [ ] Database is source of truth for authoritative data.
- [ ] Cache failure cannot silently change authoritative state.
- [ ] Queue failure cannot silently mark work complete.
- [ ] External API failure cannot silently mark operation successful.
- [ ] Transactions protect multi-write operations.
- [ ] Unique constraints protect race conditions where applicable.
- [ ] Idempotency can protect duplicate irreversible commands.
- [ ] Partial failure behavior is explicit.
- [ ] Eventual-consistency workflows are documented.

### B.113 Cross-Tenant Safety Readiness

Even before full PR-003 implementation:

- [ ] Tenant-aware models have a defined pattern.
- [ ] Tenant-aware repositories have a defined pattern.
- [ ] Tenant context is request-scoped.
- [ ] Tenant cache namespace is defined.
- [ ] Tenant storage namespace is defined.
- [ ] Tenant job context is defined.
- [ ] Tenant audit context is defined.
- [ ] No process-global current tenant exists.
- [ ] No singleton mutable current user/tenant exists.

### B.114 Extensibility Check

Confirm PR-001 can support later modules without redesigning foundation:

- [ ] Authentication
- [ ] Tenancy
- [ ] Users & Access
- [ ] Client Management
- [ ] Entity Master
- [ ] Company Master
- [ ] LLP Master
- [ ] Directors / KMP
- [ ] Shareholders
- [ ] Auditors / Professionals
- [ ] Financial Years
- [ ] Documents
- [ ] Compliance Engine
- [ ] Calendar / Reminders
- [ ] Workflow / Tasks
- [ ] MCA Form Engine
- [ ] Form Validation
- [ ] Annual Filing
- [ ] Event-Based Filing
- [ ] Filing Register
- [ ] SRN / Challan
- [ ] DSC
- [ ] Meetings
- [ ] Resolutions / Minutes
- [ ] Statutory Registers
- [ ] Share Capital
- [ ] Share Certificates
- [ ] LLP Compliance

### B.115 Code Quality

- [ ] No large unexplained dead-code blocks.
- [ ] No duplicate utility implementations.
- [ ] No broad exception swallowing.
- [ ] No silent except: pass.
- [ ] No uncontrolled global mutable state.
- [ ] No production TODO bypasses.
- [ ] No hard-coded environment-specific URLs.
- [ ] No hard-coded credentials.
- [ ] No hard-coded tenant IDs.
- [ ] No hard-coded user IDs.
- [ ] No hard-coded local file paths.
- [ ] Functions/classes have focused responsibilities.
- [ ] Shared abstractions are not over-generalized.
- [ ] Naming is consistent.
- [ ] Imports are clean.
- [ ] Circular dependencies are resolved architecturally.

### B.116 Static Analysis

- [ ] Python formatter passes.
- [ ] Python linter passes.
- [ ] Python type checker passes where configured.
- [ ] Frontend formatter passes.
- [ ] Frontend linter passes.
- [ ] TypeScript checker passes.
- [ ] No critical static-analysis warning remains unexplained.
- [ ] Security-oriented static checks are enabled where practical.

### B.117 Corruption Verification

After any generated-code batch:

- [ ] No line unintentionally begins with /api/.
- [ ] No =\s*# corruption exists.
- [ ] No malformed URLs contain broken //.
- [ ] No broken Python strings exist.
- [ ] No broken TS/TSX strings exist.
- [ ] No malformed route paths exist.
- [ ] No accidental PowerShell substitutions exist.
- [ ] No truncated file exists.
- [ ] No generated file contains unresolved placeholders.
- [ ] No generated file contains unexpected heredoc markers.

### B.118 Completion Evidence

Collect evidence for:

- [ ] backend import success
- [ ] backend startup success
- [ ] database migration success
- [ ] backend test success
- [ ] frontend type-check success
- [ ] frontend lint success
- [ ] frontend test success where configured
- [ ] frontend build success
- [ ] health endpoint response
- [ ] readiness endpoint response
- [ ] CI success
- [ ] corruption scan success
- [ ] security smoke-test success

Evidence may be:

- command output
- CI logs
- test reports
- screenshots
- API responses
- commit references
- pull-request references

### B.119 Blocking Conditions

PR-001 must remain INCOMPLETE if any of the following are true:

- [ ] Backend cannot import.
- [ ] Backend cannot start.
- [ ] Frontend cannot start.
- [ ] TypeScript check fails.
- [ ] Production build fails.
- [ ] Migration fails.
- [ ] Fresh DB cannot migrate.
- [ ] Foundation tests fail.
- [ ] Health endpoint fails.
- [ ] Readiness endpoint is incorrect.
- [ ] Secrets are committed.
- [ ] Production debug is enabled.
- [ ] CORS is dangerously open.
- [ ] Raw stack traces are exposed.
- [ ] Raw SQL errors are exposed.
- [ ] DB sessions leak.
- [ ] Tenant context can leak.
- [ ] Generated code corruption exists.
- [ ] Required documentation is missing.
- [ ] CI required checks fail.
- [ ] Critical/high-severity security defect remains unresolved.

If any item above is checked, PR-001 is not complete.

### B.120 Final Sign-Off

Architecture

- [ ] Architecture reviewed.
- [ ] Repository structure approved.
- [ ] Backend architecture approved.
- [ ] Frontend architecture approved.
- [ ] API conventions approved.
- [ ] Database conventions approved.
- [ ] Migration conventions approved.
- [ ] Security conventions approved.
- [ ] Testing conventions approved.

Verification

- [ ] Backend import passed.
- [ ] Backend tests passed.
- [ ] Migration passed.
- [ ] Frontend type check passed.
- [ ] Frontend lint passed.
- [ ] Frontend tests passed or approved N/A.
- [ ] Frontend build passed.
- [ ] Health test passed.
- [ ] Readiness test passed.
- [ ] Security smoke tests passed.
- [ ] Corruption checks passed.
- [ ] CI passed.

Documentation

- [ ] ACCEPTANCE.md complete.
- [ ] API.md complete.
- [ ] BACKEND.md complete.
- [ ] CHECKLIST.md complete.
- [ ] DATABASE.md complete.
- [ ] FRONTEND.md complete.
- [ ] MIGRATION.md complete.
- [ ] README.md complete.
- [ ] REQUIREMENTS.md complete.
- [ ] SECURITY.md complete.
- [ ] SPEC.md complete.
- [ ] TESTING.md complete.

Final Status

- [ ] No critical blocker remains.
- [ ] No high-severity security issue remains.
- [ ] No migration blocker remains.
- [ ] No build blocker remains.
- [ ] No unresolved foundation architecture issue remains.
- [ ] Completion evidence has been recorded.
- [ ] PR-001 is ready for dependent specs.

### B.121 Definition of Done

PR-001 — Foundation may be marked DONE only when all mandatory checklist items have passed, all required verification commands succeed, all critical documentation is complete, and no known architecture, security, migration, build, data-isolation, or testing blocker remains.

Required final commands include:

```text
python -c "import app.main"
alembic upgrade head
pytest
npx tsc --noEmit
```

plus the repository-defined frontend lint, test, and production build commands.

No feature or foundation capability must be reported as working unless the relevant checks actually pass.

# Backend architecture

This document describes the PracROC API as it is built under `backend/app/`: the FastAPI application
and its middleware stack, how routers are registered, the dependency chain every tenant endpoint runs
through, the error envelope, logging, throttling and configuration validation, the per-module
router / model / schema pattern (walked through on one real module), the services that exist, and the
layers the specs call for that do not exist yet. It is for engineers adding or reviewing backend
code. All statements come from a static read of the working tree on 2026-10-03.

## Current implementation

### Application entry: `backend/app/main.py`

```python
configure_logging(settings.log_level, settings.log_format)
app = FastAPI(title="PracROC API", version="0.1.0",
              docs_url="/docs" if _docs_enabled else None, ...)   # local environments only
register_exception_handlers(app)
app.add_middleware(RequestContextMiddleware)        # added first  -> innermost
@app.middleware("http") add_security_headers       # added second -> wraps the above
app.add_middleware(CORSMiddleware, ...)             # added last   -> outermost, answers preflights
app.include_router(api_router)
```

Starlette applies middleware in reverse registration order, so a request passes CORS, then the
security-header middleware, then `RequestContextMiddleware`, then the router. The ordering is
deliberate: a 500 built inside `RequestContextMiddleware` still receives the security and CORS
headers on the way out (asserted by `tests/test_foundation.py::test_unhandled_error_response_keeps_security_and_cors_headers`).

| Layer | Behaviour |
| --- | --- |
| `CORSMiddleware` | `allow_origins=settings.cors_origins`, credentials on, methods `GET POST PUT PATCH DELETE OPTIONS`, headers `Accept Authorization Content-Type X-Tenant-ID X-Request-ID`, exposes `X-Request-ID` |
| `add_security_headers` | sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`, `Permissions-Policy: camera=(), geolocation=(), microphone=()`; `Cache-Control: no-store` for paths under `settings.api_prefix`; HSTS (`max-age=31536000; includeSubDomains`) outside local environments |
| `RequestContextMiddleware` (`core/middleware.py`) | pure ASGI middleware: resolves the request ID (caller value kept only if it matches `^[A-Za-z0-9._-]{8,128}$`, else `uuid4().hex`), stores it on `scope["state"]["request_id"]` and in the `request_id_var` ContextVar, adds `X-Request-ID` to the response, writes one `app.request` log line (`method`, `path`, `status`, `duration_ms`, `client`; never the query string), and turns an escaped exception into `internal_error_response` when the response has not started |

### Router registration: `backend/app/api/router.py`

`api_router = APIRouter()` includes 58 router objects. `health_router` (`GET /health`) is mounted
without a prefix; everything else is mounted with `prefix=settings.api_prefix` (`/api/v1`), in this
order: health probes, `auth`, `tenants`, `tenant_context`, `notifications`, `search`, `access`,
`clients`, `entities`, `company_master`, `llp_master`, `directors_kmp`, `shareholders`,
`professionals`, `financial_years`, `documents`, `document_templates`, `mca_intelligence`,
`compliance`, `compliance_calendar`, `work`, `mca_forms`, `validation`, `annual_filings`,
`event_filings`, `filings`, `filing_references`, `dsc`, `meetings`, `resolutions`,
`statutory_registers`, `share_capital`, `share_certificates`, `llp_compliance`, `xbrl`,
`financial_statements`, `fixed_assets`, `mca_integration`, `public_documents`,
`regulatory_updates`, `schemes`, `communications`, `billing`, `reports`, `client_portal`,
`ai_extraction`, `ai_form_checker`, `ai_drafting`, `ai_compliance`, `automation`, `integrations`,
`rbac`, `security`, `settings`, `observability`, `production_readiness`, `release_acceptance`.

Each router module sets its own `APIRouter(prefix=..., tags=[...])` (for example
`APIRouter(prefix="/auth", tags=["auth"])`) or declares full paths on an un-prefixed router
(`financial_years.py` declares both `/financial-years` and `/entities/{entity_id}/financial-years`).

Eleven files in `api/v1/` are 2-line comment placeholders from the original scaffold and are not
imported anywhere: `ai.py`, `auditors.py`, `capital.py`, `charges.py`, `companies.py`,
`directors.py`, `financials.py`, `forms.py`, `llps.py`, `registers.py`, `users.py`. The real
functionality lives in the longer-named modules listed above.

### Dependency chain

```text
get_db (api/deps.py)
  SessionLocal() from core/database.py
  engine = create_engine(settings.database_url, pool_pre_ping=True)
  sessionmaker(autoflush=False, expire_on_commit=False); closed in `finally`
        │
get_current_user (api/deps.py)
  Authorization header must start with "bearer " (case-insensitive)      -> 401 "Authentication required"
  core/security.py:decode_access_token: HS* only, requires exp/iat/sub,
  rejects payload["type"] != "access"                                     -> 401 "Invalid access token"
  repositories/users.py:get_user_by_id; user must exist and be active     -> 401 "Invalid user"
        │
get_tenant_context (core/tenancy.py)
  X-Tenant-ID header required                                             -> 400 "X-Tenant-ID header is required"
  must parse as UUID                                                      -> 400 "Invalid tenant ID"
  repositories/tenants.py:get_tenant; tenant must exist and be active     -> 404 "Tenant not found"
  repositories/tenants.py:get_membership (active membership only);
  missing membership and not is_superuser                                 -> 403 "Tenant access denied"
  returns TenantContext(tenant, membership_role, user, membership)
        │
handler-local authorization
  require_admin(context): membership_role in {"owner", "admin", "superuser"} -> else 403
```

`TenantContext` is a dataclass with fields `tenant: Tenant`, `membership_role: str`,
`user: User | None`, `membership: TenantMembership | None`. For a superuser without a membership,
`membership_role` is the literal string `"superuser"` and `membership` is `None`.

Two further helpers exist for permission codes but are not wired into feature routers:
`core/permissions.py:require_permission(code)` (PR-004 role / permission tables; no router imports it)
and `core/rbac.py:effective_permission_codes` / `require_permission_code` (PR-047 `rbac_*` tables;
used only by `api/v1/rbac.py`). Both evaluate only the caller's own membership inside the current
tenant and short-circuit for `owner` and `superuser`.

### Error envelope: `backend/app/core/exceptions.py`

`register_exception_handlers(app)` installs three handlers. Every error keeps FastAPI's `detail`
(string or structured) and adds a stable `error` object:

```json
{
  "detail": "Tenant not found",
  "error": {"code": "not_found", "message": "Tenant not found", "request_id": "1f3c...9a"}
}
```

| Handler | Status | Notes |
| --- | --- | --- |
| `http_exception_handler` (`StarletteHTTPException`) | as raised | preserves `headers` (e.g. `Retry-After` on 429); non-string `detail` is passed through and `message` becomes the HTTP phrase |
| `validation_exception_handler` (`RequestValidationError`) | 422 | `detail` is a list of `{type, loc, msg}`; Pydantic's `input` is dropped so submitted passwords or tokens are never echoed |
| `unhandled_exception_handler` (`Exception`) | 500 | logs with stack, returns `"Internal server error"` and the request ID only |

`ERROR_CODES` maps 400 `bad_request`, 401 `unauthorized`, 403 `forbidden`, 404 `not_found`,
405 `method_not_allowed`, 409 `conflict`, 422 `validation_error`, 429 `rate_limited`,
500 `internal_error`, 503 `service_unavailable`; any other status becomes `http_<status>`.

### Logging and request IDs: `backend/app/core/logging.py`

`configure_logging(level, log_format)` installs a single named handler (`pracroc`) on the root
logger, idempotently. `JsonFormatter` writes one object per line with `timestamp`, `level`,
`logger`, `message`, `request_id`, any `extra=` context and `exception`; `TextFormatter` is the
`LOG_FORMAT=text` alternative. `RequestIdFilter` stamps `request_id` from the ContextVar set by the
middleware. Context keys containing `password`, `secret`, `token`, `authorization`, `cookie` or
`api_key` are replaced with `[REDACTED]`.

### Throttling: `backend/app/core/rate_limit.py`

`AttemptLimiter(max_attempts, window_seconds)` is an in-process sliding window (`deque` per key,
`threading.Lock`, at most 50 000 tracked keys). `api/v1/auth.py` instantiates five limiters
(`login_account_limiter`, `login_client_limiter`, `password_reset_limiter`,
`password_reset_confirm_limiter`, `password_change_limiter`) from the `login_*` and
`password_reset_*` settings and rejects with 429 plus `Retry-After` through `_reject_if_throttled`.
Counters are per process: with several workers the effective limit is multiplied by the worker
count. Nothing else in the API is rate limited.

### Configuration: `backend/app/core/config.py`

`Settings(BaseSettings)` reads `../.env` relative to the backend package (`extra="ignore"`).
Fields: `app_name`, `app_env`, `debug`, `api_prefix`, `log_level`, `log_format`, `database_url`,
`redis_url`, `storage_endpoint` / `storage_access_key` / `storage_secret_key` / `storage_bucket`,
`jwt_secret`, `jwt_algorithm`, `access_token_minutes` (15), `refresh_token_days` (30),
`password_reset_minutes` (30), `cors_origins` (localhost / 127.0.0.1 on 5173, 5190, 5191),
`login_max_attempts` (5), `login_ip_max_attempts` (50), `login_attempt_window_seconds` (900),
`password_reset_max_requests` (5), `password_reset_window_seconds` (900).

`_validate_security_settings` always requires `jwt_algorithm` in `{HS256, HS384, HS512}`. When
`app_env` is not one of `development, dev, local, test, testing` it raises on: a known or
short (< 32 chars) `jwt_secret`, `pracroc:pracroc@` in `database_url`, `storage_secret_key ==
"minio123"`, `debug=True`, or `*` in `cors_origins`. The process therefore refuses to start with
development defaults outside local environments. `get_settings()` is `lru_cache`d and the module
exposes a `settings` singleton.

### Per-module pattern, walked through on financial years (PR-012)

Every feature batch adds the same four pieces. For financial years they are:

| Piece | File | Content |
| --- | --- | --- |
| Model | `models/entity_financial_year.py`, `models/financial_year_readiness.py` | `EntityFinancialYear(TimestampMixin, Base)`, table `entity_financial_years`, `tenant_id` FK `tenants.id ON DELETE CASCADE` indexed, `entity_id` FK `entities.id`, `UniqueConstraint("tenant_id", "entity_id", "fy_label", name="uq_entity_financial_years_tenant_entity_label")`, `status String(40) default "OPEN"`, self-FK `prior_financial_year_id ON DELETE SET NULL` |
| Migration | `migrations/versions/0012_financial_year.py` | `revision = "0012_financial_year"`, `down_revision = "0011_auditors_professionals"` |
| Schemas | `schemas/financial_years.py` | `FinancialYearCreate`, `FinancialYearUpdate` (all optional), `FinancialYearRead` (`from_attributes=True`), `ReadinessUpsert`, `ReadinessRead` |
| Router | `api/v1/financial_years.py` | `router = APIRouter(tags=["financial-years"])` |

Router helpers and handlers, in file order:

```text
require_admin(context)            403 unless membership_role in {owner, admin, superuser}
validate_entity(db, tenant_id, entity_id)
                                  select Entity where id == entity_id AND tenant_id == tenant_id, else 404
get_fy_or_404(db, tenant_id, financial_year_id)
                                  select EntityFinancialYear where id AND tenant_id, else 404

GET  /financial-years                       list_all_financial_years   filters is_current, status (upper-cased)
GET  /entities/{entity_id}/financial-years  list_financial_years       validate_entity first
POST /entities/{entity_id}/financial-years  create_financial_year      require_admin; validate_entity;
                                                                       clears other is_current rows of the entity;
                                                                       creates a FinancialYearReadiness row; 201
GET  /financial-years/{id}                  get_financial_year
PATCH /financial-years/{id}                 update_financial_year      require_admin; exclude_unset patch;
                                                                       is_current=True demotes siblings
GET  /financial-years/{id}/readiness        get_readiness
PUT  /financial-years/{id}/readiness        upsert_readiness           require_admin; upper-cases string statuses
```

What this walkthrough shows about the pattern in general:

- Tenant scoping is a `where(Model.tenant_id == context.tenant.id)` clause written by hand in each
  query; the lookup helpers return 404 rather than 403 for another tenant's row, so existence is not
  revealed.
- Cross-references supplied by the client are re-validated inside the tenant with a `validate_*`
  helper (`validate_entity` here, `validate_group` / `validate_members` in `clients.py`).
  Not every foreign key gets this treatment: `prior_financial_year_id` is stored as sent.
- Status values are upper-cased free-text strings with a default (`OPEN`, `NOT_STARTED`,
  `NOT_APPLICABLE`); there is no enum at the database or Pydantic level.
- Mutations are `require_admin` gated; reads need tenant membership only.
- Writes happen directly on the session inside the handler: `db.add`, `db.flush`, `db.commit`,
  `db.refresh`. There is no unit-of-work wrapper, no service call and no event emitted.
- History, where a module has it, is written inline next to the mutation, for example
  `db.add(DscHistory(tenant_id=..., dsc_id=row.id, event_type="DSC_CREATED", to_status=row.status))`
  in `api/v1/dsc.py`. Financial years have no history table.
- Most collection endpoints return full lists. Some list endpoints in 14 routers (`access`,
  `ai_compliance`, `automation`, `billing`, `communications`, `company_master`,
  `financial_statements`, `fixed_assets`, `integrations`, `notifications`, `reports`, `search`,
  `settings`, `xbrl`) accept a bounded `limit` query parameter, and only `automation.py` also takes
  `offset`; there is no shared page envelope and `core/pagination.py` is a placeholder.

### Services that exist

| Module | Purpose | Called from |
| --- | --- | --- |
| `services/auth.py` | `authenticate_user` (constant-time via `burn_password_verification`), `create_session` (opaque refresh token stored as SHA-256 hash in `auth_sessions`), `get_session_by_refresh_token`, `is_session_valid` | `api/v1/auth.py` |
| `services/client_service.py`, `services/entity_service.py` | `next_client_code` (`CLI-00001`), `next_entity_code` (`ENT-00001`) from per-tenant row counts | `clients.py`, `entities.py` |
| `services/company_master_service.py` | master-field registry, MCA snapshot comparison (`MATCH`, `DIFFERENT`, `NO_MCA_VALUE`, `MISSING_INTERNAL`), `company_master_history` writer with events `EDIT`, `ACCEPT_MCA`, `KEEP_INTERNAL`, `FLAG_FOR_REVIEW` | `company_master.py` |
| `services/documents/storage.py` | boto3 S3 client against `settings.storage_endpoint`; `build_storage_key` writes every version under a fresh key; `put_object` creates the bucket on `NoSuchBucket`; `get_object`; 25 MB `MAX_UPLOAD_BYTES` | `documents.py` |
| `services/documents/merge_fields.py` | `{{field_key}}` catalogue (`ENTITY`, `SYSTEM`, `INPUT` sources) and rendering for document templates | `document_templates.py` |
| `services/financials/{line_catalogue,statement_import,summary}.py` | server-side parse of uploaded `.xlsx` / `.csv` statements onto a line catalogue; the same parse backs preview and confirmed import | `financial_statements.py` |
| `services/reports/{engine,company_mis}.py` | whitelisted report catalogue (`BillingInvoice`, `ComplianceItem`, `Entity`, `FilingRecord`, `WorkTask`), tenant-scoped runner, operators `eq ne contains in gte lte is_empty not_empty` | `reports.py` |
| `services/xbrl/validation.py` | taxonomy-agnostic structural checks on fact mappings; statuses `MAPPED`, `VALIDATED`, `SUGGESTED`, `REVIEW_REQUIRED`; severities `WARNING`, `ERROR`, `CRITICAL` | `xbrl.py` |
| `services/notifications.py` | `create_notification(db, tenant_id=, user_id=, title=, ...)` with membership check and `NOTIFICATION_SEVERITIES` (`CRITICAL`, `WARNING`, `INFO`) | no router calls it yet |

`repositories/tenants.py` (`get_tenant`, `get_membership`, `list_user_tenants`) and
`repositories/users.py` (`get_user_by_email`, `get_user_by_id`) are the only repository modules with
code. The `services/<module>/__init__.py` packages (`companies`, `compliance`, `directors`, `dsc`,
`entities`, `filings`, `forms`, `llps`, `meetings`, `registers`, `shareholders`) are empty.

### Scaffold packages that are still placeholders

`app/audit/{service,events,middleware}.py`, `app/compliance/{engine,evaluator,due_dates,applicability,rule_loader}.py`,
`app/forms/{engine,loader,mapping,validators,attachments,signatories}.py`,
`app/workflows/{engine,definitions,transitions,approvals}.py`,
`app/documents/{storage,templates,merge,pdf,versions,security}.py`, `app/ai/*.py`,
`app/workers/{celery_app,compliance_tasks,reminder_tasks,mca_tasks,document_tasks,report_tasks}.py`,
`app/integrations/**`, `app/utils/*.py`, `app/core/pagination.py`, `app/core/redis.py` each hold a
one-line comment. Consequently there is no rule evaluator, no form-rendering engine, no workflow
engine, no central audit service, no background job and no external provider call anywhere in the
API. The 18 legacy model files named in [database-architecture](database-architecture.md) are
placeholders too.

### Tests and scripts

- `backend/tests/conftest.py` provides `api_client`, a `TestClient(app, raise_server_exceptions=False)`
  that restores `app.dependency_overrides` after each test. About 108 `test_*.py` files sit directly in
  `tests/`; 22 of them assert on source text with `Path(...).read_text()` (static checks such as
  `test_security_tenant_isolation.py`). The planned sub-folders `tests/{api,compliance,fixtures,forms,integration,security,unit}` exist but are empty.
- `backend/scripts/create_admin.py`, `create_tenant.py`, `seed_permissions.py` have logic; `seed.py`,
  `import_forms.py`, `rebuild_compliance.py` are stubs. `scripts/runbackend.py` at the repo root runs
  `alembic upgrade head`, `pytest` and `uvicorn app.main:app --reload` in sequence.

None of these were executed in this review.

## Target design (not yet implemented)

| Item | Target | Status |
| --- | --- | --- |
| Service layer | Business rules, status transitions, history and notification writes move out of routers into `services/<module>/`; routers only parse, authorize and serialise | Planned (only the services listed above exist) |
| Repository layer | Tenant-scoped query builders in `repositories/*` so `tenant_id` filtering is applied in one place per aggregate | Planned (`repositories/base.py` is a placeholder) |
| Pagination | A shared `core/pagination.py` with `limit` / `offset` or cursor parameters and a paged response schema used by every list endpoint | Planned |
| Authorization | One `require_permission_code` dependency applied uniformly, replacing the 41 local `require_admin` copies; reviewer / approver roles for maker-checker | Planned (helpers exist, not applied) |
| Audit service | `app/audit/service.py` writing an append-only, hash-chained event for every sensitive mutation, invoked from services rather than ad hoc in five routers | Planned |
| Engines | Compliance evaluator over versioned rules, form engine over versioned definitions, workflow engine with maker-checker transitions, document pipeline (templates, merge, PDF, versions) | Planned ([compliance-engine](compliance-engine.md), [form-engine](form-engine.md), [workflow-engine](workflow-engine.md), [document-engine](document-engine.md)) |
| Workers and events | Celery (`celery` and `redis` are already declared in `backend/pyproject.toml`) for reminders, MCA sync, document generation and reports; domain events published from services | Planned ([event-driven-design](event-driven-design.md)) |
| Integrations | Adapters under `app/integrations/{mca,email,sms,storage,accounting,webhooks}` behind interfaces, never coupled to MCA portal HTML | Planned ([integration-layer](integration-layer.md)) |
| Distributed throttling | Move `AttemptLimiter` state to Redis before running more than one API worker | Planned |
| Transactions | A per-request unit of work (commit on success, rollback on error) instead of explicit `db.commit()` in each handler | Planned |

## Related

- [overview.md](overview.md), [database-architecture.md](database-architecture.md), [multi-tenancy.md](multi-tenancy.md)
- [compliance-engine.md](compliance-engine.md), [form-engine.md](form-engine.md), [workflow-engine.md](workflow-engine.md),
  [document-engine.md](document-engine.md), [event-driven-design.md](event-driven-design.md), [integration-layer.md](integration-layer.md)
- Specs: [PR-001-foundation](../../specs/PR-001-foundation/README.md),
  [PR-002-authentication](../../specs/PR-002-authentication/README.md),
  [PR-003-tenancy](../../specs/PR-003-tenancy/README.md),
  [PR-004-users-access](../../specs/PR-004-users-access/README.md),
  [PR-012-financial-year](../../specs/PR-012-financial-year/README.md),
  [PR-047-enterprise-rbac](../../specs/PR-047-enterprise-rbac/README.md),
  [PR-049-observability](../../specs/PR-049-observability/README.md),
  [PR-056-security-auth-hardening](../../specs/PR-056-security-auth-hardening/README.md)
- Root [SECURITY.md](../../SECURITY.md) (current behaviour and known gaps)

_Last reviewed: 2026-10-03 (static review of the working tree)._

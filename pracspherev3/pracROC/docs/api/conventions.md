# API Conventions

This document describes how the PracROC HTTP API is shaped as it is built today: base path, resource
naming, methods and status codes, required headers, schema conventions, filtering, identifiers and
timestamps. It is for engineers adding or consuming endpoints. Everything under "Current implementation"
was read from `backend/app/api/v1/*.py`, `backend/app/schemas/*.py` and `backend/app/main.py` in the
working tree; the "Inconsistencies" and "Target" sections record where the code departs from the
convention it mostly follows. Nothing was executed for this review.

## Current implementation

### Base path and registration

- All versioned routes are mounted under `settings.api_prefix`, which defaults to `/api/v1`
  (`backend/app/core/config.py`). `backend/app/api/router.py` makes 58 `include_router` calls; all of
  them pass that prefix except the unprefixed `health_router`.
- One unprefixed route exists: `GET /health` (`backend/app/api/v1/health.py`, `router`). The probe
  router adds `GET /api/v1/health`, `/api/v1/health/live` and `/api/v1/health/ready`.
- The FastAPI app is created in `backend/app/main.py` with `title="PracROC API"`, `version="0.1.0"`.
  `/docs`, `/redoc` and `/openapi.json` are served only when `settings.is_local_environment` is true
  (`APP_ENV` in `development`, `dev`, `local`, `test`, `testing`); outside those environments they are
  `None`.
- Twelve files in `backend/app/api/v1/` (`ai.py`, `auditors.py`, `capital.py`, `charges.py`,
  `companies.py`, `directors.py`, `financials.py`, `forms.py`, `llps.py`, `registers.py`, `users.py`
  and the package `__init__.py`) are 1–2 line scaffolds and are not registered. The real routes for those
  areas live in the longer-named modules (`company_master.py`, `directors_kmp.py`, `share_capital.py`,
  `statutory_registers.py`, `mca_forms.py`, `llp_master.py`, `professionals.py`, `access.py`).

### Resource naming and nesting

Routers are declared one of two ways:

| Style | Routers | Example |
| --- | --- | --- |
| `APIRouter(prefix=...)` and relative paths | `auth`, `tenants`, `tenant-context`, `notifications`, `search`, `access`, health probes | `router = APIRouter(prefix="/tenants", tags=["tenants"])` then `@router.get("")` |
| `APIRouter(tags=[...])` with absolute paths in each decorator | the other 51 registered routers | `@router.get("/clients", response_model=list[ClientRead])` |

Path conventions observed across the sampled routers (`clients`, `entities`, `financial_years`,
`compliance`, `tenants`, `company_master`, `directors_kmp`, `documents`, `dsc`, `filings`, `integrations`,
`mca_forms`, `rbac`, `access`, `notifications`, `reports`):

- Plural kebab-case collection names: `/clients`, `/client-groups`, `/client-contacts`,
  `/client-engagements`, `/entities`, `/financial-years`, `/directors-kmp`, `/integrations`.
- Module namespaces for grouped resources: `/compliance/rules`, `/compliance/items`, `/mca/forms`,
  `/mca/form-versions`, `/mca/form-instances`, `/rbac/roles`, `/access/members`, `/automation/rules`.
- Child collections nested one level under the parent ID: `/entities/{entity_id}/financial-years`,
  `/directors-kmp/{person_id}/appointments`, `/integrations/{integration_id}/runs`,
  `/mca/form-versions/{version_id}/fields`, `/documents/{document_id}/download`.
- Tenant-wide flattened views of child collections exist beside the nested ones:
  `GET /financial-years` next to `GET /entities/{entity_id}/financial-years`;
  `GET /integrations/runs` next to `GET /integrations/{integration_id}/runs`;
  `GET /directors-kmp/appointments` next to `GET /directors-kmp/{person_id}/appointments`.
  Static segments are declared before `/{id}` routes in each file so they are not shadowed.
- Actions are POST verbs on a resource: `/filings/{filing_id}/resubmit`,
  `/auth/sessions/{session_id}/revoke`, `/access/invitations/{invitation_id}/revoke`,
  `/notifications/{notification_id}/read`, `/notifications/read-all`.
- Path parameters are typed `UUID` in the handler signature (`client_id: UUID`), so a malformed ID is
  rejected as a 422 validation error before any query runs.

### HTTP methods and status codes as returned

| Method | Use as built | Status code |
| --- | --- | --- |
| `GET` collection | Filtered list scoped to the tenant | 200, body is a JSON array |
| `GET` item | Single record or 404 | 200 |
| `POST` collection | Create | 201 (`status_code=status.HTTP_201_CREATED` on the decorator) |
| `POST` action | State change (`/resubmit`, `/revoke`, `/read`) | 200 with the updated resource (bulk actions such as `/notifications/read-all` return `NotificationMarkResult`) |
| `PATCH` item | Partial update using `payload.model_dump(exclude_unset=True)` (46 routers) | 200 |
| `PUT` item | Upsert of a one-per-parent record (`/entities/{id}/financial-year-settings`, `/directors-kmp/{id}/compliance-status`, `/financial-years/{id}/readiness`, company-master and LLP-master detail blocks, settings) | 200 |
| `DELETE` | Rare: `DELETE /access/teams/{team_id}` and `DELETE /rbac/roles/{role_id}/permissions/{grant_id}` return 204; `DELETE /access/teams/{team_id}/members/{membership_id}` returns 200 with `TeamRead` | 204 or 200 |

Error codes actually raised: 400 (missing/invalid `X-Tenant-ID`, invalid cross-reference such as
`"Invalid client"`, wrong current password), 401 (missing or invalid bearer token, bad credentials),
403 (tenant non-member, role check failed), 404 (tenant or record not found in the caller's tenant),
409 (uniqueness or state conflicts, e.g. `"Tenant slug already exists"`, `"Filing is not awaiting
resubmission"`; present in 25 routers), 422 (Pydantic validation), 429 (auth throttling, with
`Retry-After`), 500 (generic body only), 503 (`/api/v1/health/ready` when `SELECT 1` fails).
The body format for every error is described in [errors.md](errors.md).

Records are never hard-deleted by the domain routers; lifecycle is a `status` column and, where the
module has one, a `*_history` table written by the same request.

### Headers

| Header | Direction | Behaviour |
| --- | --- | --- |
| `Authorization: Bearer <access JWT>` | request | Read by `get_current_user` in `backend/app/api/deps.py`. Missing or non-bearer → 401 `"Authentication required"`; undecodable or wrong `type` claim → 401 `"Invalid access token"`; unknown or inactive user → 401 `"Invalid user"`. |
| `X-Tenant-ID: <tenant UUID>` | request | Read by `get_tenant_context` in `backend/app/core/tenancy.py`. Missing → 400 `"X-Tenant-ID header is required"`; not a UUID → 400 `"Invalid tenant ID"`; unknown or inactive tenant → 404 `"Tenant not found"`; caller not a member and not superuser → 403 `"Tenant access denied"`. Not required by `/auth/*`, `/tenants*`, `/health*`. |
| `X-Request-ID` | both | `RequestContextMiddleware` (`backend/app/core/middleware.py`) reuses a caller value matching `^[A-Za-z0-9._-]{8,128}$`, otherwise generates `uuid4().hex`; it is set on every response and exposed to browsers through CORS `expose_headers`. |
| `Cache-Control: no-store` | response | Added by the security-header middleware in `main.py` for every path under `/api/v1`. |
| `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cross-Origin-Resource-Policy`, `Permissions-Policy` | response | Set on every response; `Strict-Transport-Security` only outside local environments. |
| `Content-Type: application/json` | request | All bodies are JSON except `POST /documents/upload`, which takes `multipart/form-data` (`UploadFile` plus `Form` fields). |

CORS (`main.py`) allows methods `GET, POST, PUT, PATCH, DELETE, OPTIONS` and request headers `Accept`,
`Authorization`, `Content-Type`, `X-Tenant-ID`, `X-Request-ID` from `settings.cors_origins` only.

### Request and response schemas

- One Pydantic module per feature in `backend/app/schemas/<module>.py`, with the triplet
  `<Resource>Create`, `<Resource>Update`, `<Resource>Read` (for example `ClientCreate` / `ClientUpdate` /
  `ClientRead` in `schemas/client.py`; `FinancialYearCreate` / `FinancialYearUpdate` / `FinancialYearRead`
  in `schemas/financial_years.py`). Several modules add `<Resource>DetailRead` (more columns for the item
  view: `ClientDetailRead`, `EntityDetailRead`) or `<Resource>ListRead` (joined columns for the list view:
  `ClientContactListRead`, `ClientEngagementListRead`).
- `Read` models carry `model_config = ConfigDict(from_attributes=True)` and are returned directly from
  ORM rows; handlers declare them with `response_model=`.
- `Update` models make every field `Optional` with `default=None`; handlers apply
  `payload.model_dump(exclude_unset=True)` so a field that is omitted is left alone, while `null` clears
  it.
- Field names are `snake_case` and match the column names. Enumerated values are free-text `String`
  columns normalised to upper case in the handler (`payload.status.upper()`, `client_type.upper()`); there
  are no `Enum` types in the schemas sampled.
- Actor fields (`created_by`, `uploaded_by`, `changed_by`, reviewer, approver) are set from the
  authenticated session, not from the body (root `SECURITY.md`).
- Lists are returned as bare JSON arrays (`response_model=list[ClientRead]`), not envelopes. The
  exceptions are described in [pagination.md](pagination.md).
- `Decimal` fields (`billing_amount`) and `date` / `datetime` fields serialise as strings.

### Filtering

List endpoints accept optional query parameters declared with `Query(default=None)`:

- `q` — case-insensitive `ILIKE '%q%'` over a module-specific set of columns (clients: `name`,
  `client_code`, `pan`, `gstin`, `email`; entities: `legal_name`, `entity_code`, `cin`, `llpin`, `fcrn`, `pan`, `gstin`).
- `status` — declared in Python as `client_status`, `entity_status`, `fy_status`, `item_status`,
  `run_status` with `Query(alias="status")`, because `status` shadows the imported `fastapi.status`.
- Foreign keys as UUIDs: `group_id`, `client_id`, `entity_id`, `financial_year_id`.
- Module-specific flags: `include_inactive` (tenants), `is_current` (financial years), `unread`
  (notifications), `date_from` / `date_to` (notifications, reports).

Ordering is fixed per endpoint (`order_by(Client.name)`, `order_by(ComplianceItem.due_date)`,
`order_by(EntityFinancialYear.start_date.desc())`); there is no `sort` parameter.

### Identifiers, timestamps and tags

- Primary keys are UUIDv4 generated server-side (`default=uuid.uuid4`, `UUID(as_uuid=True)`), serialised
  as canonical lower-case strings. Business codes are generated separately (`client_code` by
  `services/client_service.next_client_code`, `entity_code` by `services/entity_service.next_entity_code`).
- Timestamps come from `TimestampMixin` in `backend/app/models/base.py`: `created_at` and `updated_at`
  are `DateTime(timezone=True)` with `default=datetime.utcnow`; Pydantic serialises them as ISO-8601.
  `Read` models declare them `datetime | None = None` so legacy tables without the mixin still validate.
- Every router sets one OpenAPI tag equal to its kebab-case module name (`tags=["financial-years"]`).

## Inconsistencies observed

These are convention drifts, not defects, and most are also recorded by the PR-054 audit
(`docs/audits/pr054-api-contract-validation.md`, generated 2026-10-03T11:31Z, status PASS_WITH_REVIEW,
0 high / 23 medium / 27 low / 3 info over 600 OpenAPI operations).

1. Two router declaration styles (prefix on the router vs. absolute paths per route).
2. `POST /auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/password-reset/request` and
   `/auth/password-reset/confirm` return 200 (PR-054 LOW `ROUTE_CONTRACT`); they are not creations, so
   200 is defensible, but it is not written down anywhere else.
3. `logout`, `password_reset_request`, `password_reset_confirm`, `health` and `tenant_context` return
   ad-hoc dicts with no `response_model` (PR-054 MEDIUM `RESPONSE_MODEL`).
4. `POST /tenants` is open to any authenticated user (PR-054 MEDIUM `AUTHORIZATION`).
5. DELETE semantics differ inside one router (`access.py`: 204 for a team, 200 with a body for a team
   member).
6. Pagination is absent from most list endpoints and uses three shapes where present (see
   [pagination.md](pagination.md)).
7. Authorization is a per-router `require_admin`-style role check (49 routers define one) rather than the
   permission-code dependency `core/permissions.py:require_permission` or
   `core/rbac.py:require_permission_code`; neither is used as a request guard by any registered router
   (`rbac.py` imports only `effective_permission_codes` for `GET /rbac/effective-permissions`).
8. Status vocabularies are free text normalised with `.upper()`; the accepted values are only visible in
   the router constants (for example `DONE_STATUSES` in `compliance.py`).

## Target

- Keep `/api/v1` and the `Create` / `Update` / `Read` triplet; add `response_model` to every route.
- Adopt the list envelope and `limit` / `offset` contract from [pagination.md](pagination.md) for every
  collection route.
- Move mutation guards to permission codes (`require_permission_code`) once PR-047 roles are seeded for
  every tenant, keeping `owner` / `superuser` bypass.
- Declare enumerations as `Literal` or `Enum` types in the schemas so OpenAPI lists the values.
- Publish the OpenAPI document as a build artefact and generate the frontend client from it
  (`frontend/src/api/generated/` is empty today; see [versioning.md](versioning.md)).

## Related

- [authentication.md](authentication.md), [errors.md](errors.md), [pagination.md](pagination.md),
  [versioning.md](versioning.md), [examples.md](examples.md)
- [../architecture/backend-architecture.md](../architecture/backend-architecture.md),
  [../architecture/multi-tenancy.md](../architecture/multi-tenancy.md)
- [../../specs/PR-001-foundation/README.md](../../specs/PR-001-foundation/README.md),
  [../../specs/PR-003-tenancy/README.md](../../specs/PR-003-tenancy/README.md),
  [../../specs/PR-054-api-contract-validation/README.md](../../specs/PR-054-api-contract-validation/README.md)
- [../../SECURITY.md](../../SECURITY.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

# PR-001-foundation — API.md

## 1. Purpose

This document defines the API foundation for **PR-001 — Foundation** of **PracROC**.

The goal is to establish a consistent, secure, versionable, and enterprise-ready API structure that all future PracROC modules will follow.

PR-001 should provide the API foundation only. Business-specific endpoints belonging to later specifications must be implemented in their respective modules.

---

## 2. API Base Path

All application APIs must use a consistent base path.

Preferred convention:

```text
/api/v1
```

As built, the prefix is `settings.api_prefix` in `backend/app/core/config.py` (default `/api/v1`). `backend/app/api/router.py` applies it to every router except the legacy health router, which stays at the root so that `GET /health` keeps working for existing probes.

### Headers

| Header | Direction | Foundation endpoints | Other endpoints |
| --- | --- | --- | --- |
| `Authorization: Bearer <access token>` | request | not required | required (PR-002) |
| `X-Tenant-ID: <tenant uuid>` | request | not required | required on tenant routes (PR-003) |
| `X-Request-ID` | request, optional | reused when it matches `^[A-Za-z0-9._-]{8,128}$` | same |
| `X-Request-ID` | response | always present | always present |
| `Cache-Control: no-store` | response | on paths under `/api/v1` | same |

CORS allows the methods `GET, POST, PUT, PATCH, DELETE, OPTIONS`, the request headers `Accept, Authorization, Content-Type, X-Tenant-ID, X-Request-ID`, credentials, and exposes `X-Request-ID` to browser code. Origins come from `CORS_ORIGINS`.

---

## 3. Endpoint Summary

Every route declared in `backend/app/api/v1/health.py`, in file order:

| Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- |
| GET | `/health` | Static service status for legacy probes | none | Built |
| GET | `/api/v1/health` | Same body under the versioned prefix | none | Built |
| GET | `/api/v1/health/live` | Liveness: the process is up | none | Built |
| GET | `/api/v1/health/ready` | Readiness: the database answers a query | none | Partial (database only) |

Served by FastAPI itself, only when `settings.is_local_environment` is true:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/docs` | Swagger UI |
| GET | `/redoc` | ReDoc |
| GET | `/openapi.json` | OpenAPI schema |

PR-001 declares no other route. None of the health handlers has a Pydantic request or response model; they return plain dictionaries.

`health.py` also defines route-less probe helpers added after the foundation batch: the `ProbeResult` dataclass and `probe_database(db)` (`SELECT 1`), `probe_redis()` and `probe_storage()` (TCP connect with a 1-second timeout, `PROBE_TIMEOUT_SECONDS`). They are imported by `backend/app/api/v1/settings.py` for `GET /api/v1/settings/system-health`, which requires a tenant context and belongs to the settings module, not to PR-001. The readiness handler does not call them.

---

## 4. Endpoint Detail

### 4.1 `GET /health` and `GET /api/v1/health`

Handlers `health()` and `api_health()`. No parameters, no dependencies.

```json
{ "status": "ok", "service": "pracroc-backend" }
```

Status codes: 200.

### 4.2 `GET /api/v1/health/live`

Handler `liveness()`. Checks no dependency, so a database outage does not cause an orchestrator to restart the API.

```json
{ "status": "alive", "service": "pracroc-backend" }
```

Status codes: 200.

### 4.3 `GET /api/v1/health/ready`

Handler `readiness(db: Session = Depends(get_db))`. Executes `SELECT 1` on the request session.

Success, 200:

```json
{ "status": "ready", "service": "pracroc-backend", "checks": { "database": "ok" } }
```

Failure, 503 (any exception from the query; the exception is logged with its stack and never returned):

```json
{ "status": "not_ready", "service": "pracroc-backend", "checks": { "database": "unavailable" } }
```

The 503 body is returned directly as a `JSONResponse`; it is not an `HTTPException`, so it does not carry the `detail` / `error` envelope described in section 5.

---

## 5. Error Behaviour As Built

`backend/app/core/exceptions.py` registers three handlers through `register_exception_handlers(app)`.

| Raised | Handler | Status | `detail` | `error.message` |
| --- | --- | --- | --- | --- |
| `HTTPException` (FastAPI or Starlette, including unknown routes) | `http_exception_handler` | as raised | the original `detail` (string or structure) | the `detail` string, or the HTTP status phrase when `detail` is not a string |
| `RequestValidationError` | `validation_exception_handler` | 422 | list of `{type, loc, msg}`; the `input` value is removed | `Request validation failed` |
| any other exception | `unhandled_exception_handler`, or `RequestContextMiddleware` when it escapes the app | 500 | `Internal server error` | `Internal server error` |

Body shape for every handled error:

```json
{
  "detail": "Authentication required",
  "error": {
    "code": "unauthorized",
    "message": "Authentication required",
    "request_id": "0f3c2a9d5b7e4c1a8d6f2b4e9a1c3d5f"
  }
}
```

`error.code` values: `bad_request` (400), `unauthorized` (401), `forbidden` (403), `not_found` (404), `method_not_allowed` (405), `conflict` (409), `validation_error` (422), `rate_limited` (429), `internal_error` (500), `service_unavailable` (503); any other status becomes `http_<status>`. Headers set on an `HTTPException` (for example `Retry-After`) are preserved.

Part B (B.9 to B.11 and B.99 to B.102) describes a different target: upper-case codes such as `VALIDATION_ERROR` and `RESOURCE_NOT_FOUND`, a `details` / `field_errors` array, and health routes at `/health`, `/ready` and `/version`. The built code uses the lower-case codes above, keeps validation errors in `detail`, and serves `/health`, `/api/v1/health`, `/api/v1/health/live` and `/api/v1/health/ready` with no version route.

---

## 6. Examples

Request with a caller-supplied correlation ID:

```http
GET /api/v1/health/ready HTTP/1.1
Host: 127.0.0.1:8010
X-Request-ID: trace-abc-12345
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: trace-abc-12345
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer
Cross-Origin-Resource-Policy: same-site
Permissions-Policy: camera=(), geolocation=(), microphone=()
Cache-Control: no-store

{"status": "ready", "service": "pracroc-backend", "checks": {"database": "ok"}}
```

Validation failure on a later batch's route (the password is shorter than the 8-character minimum in `LoginRequest`), showing the foundation's error envelope:

```http
POST /api/v1/auth/login HTTP/1.1
Content-Type: application/json

{"email": "user@example.com", "password": "hunter2"}
```

```json
{
  "detail": [
    { "type": "string_too_short", "loc": ["body", "password"], "msg": "String should have at least 8 characters" }
  ],
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "request_id": "5d0e6c1f2a3b4c5d8e9f0a1b2c3d4e5f"
  }
}
```

The examples are assembled from the handler code and the assertions in `backend/tests/test_foundation.py`. They were not captured from a running server; the `type` and `msg` strings in the second example come from Pydantic and may differ.

---

## 7. Conventions for Later Batches

- Register the router in `backend/app/api/router.py` with `prefix=settings.api_prefix`.
- Raise `HTTPException` with a string `detail`; do not build error JSON by hand.
- Do not return exception text to the client.
- Use `Depends(get_db)` for the session.
- List endpoints in the module routers are declared with `response_model=list[...]` and return bare arrays. No shared pagination envelope exists yet (`backend/app/core/pagination.py` is a placeholder).

---

## 8. Planned Endpoints and Changes

| Item | Status |
| --- | --- |
| `checks.redis` and `checks.storage` in the readiness body (the `probe_redis()` / `probe_storage()` helpers exist but readiness does not use them) | Planned |
| Response models for the health routes so they appear typed in OpenAPI | Planned |
| `GET /api/v1/version` or a `version` field in `/health`, sourced from one constant | Planned |
| Shared pagination parameters and response envelope | Planned |
| Use of the standard envelope for the readiness 503 | Planned (open question: probes usually read only the status code) |

Related: [docs/api/conventions.md](../../docs/api/conventions.md), [docs/api/errors.md](../../docs/api/errors.md), [docs/operations/health-checks.md](../../docs/operations/health-checks.md).

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This document defines the API foundation requirements, conventions, contracts, behaviors, and standards for PR-001 — Foundation of PracROC.

PR-001 establishes the common API layer that all later PracROC modules must follow.

This specification applies to:

- public API endpoints
- authenticated API endpoints
- tenant-aware API endpoints
- internal service endpoints
- health and readiness endpoints
- pagination
- filtering
- sorting
- validation
- errors
- request metadata
- response metadata
- versioning
- idempotency
- rate limiting
- audit hooks
- security
- observability
- OpenAPI documentation
- backward compatibility

### B.2 API Design Principles

The PracROC API must follow these principles:

1. Consistency
2. Predictability
3. Security by default
4. Tenant isolation
5. Explicit validation
6. Stable contracts
7. Traceability
8. Observability
9. Idempotency where needed
10. Backward compatibility
11. Clear error semantics
12. Minimal exposure of internal implementation
13. Controlled extensibility
14. Performance awareness
15. Testability

### B.3 API Base Path

The application must expose all business APIs beneath a consistent base path.

Recommended structure:

```text
/api/v1
```

Example:

```text
/api/v1/tenants
/api/v1/users
/api/v1/clients
/api/v1/companies
/api/v1/compliance
```

Infrastructure endpoints may exist outside the business API base path.

Examples:

```text
/health
/ready
/metrics
```

### B.4 API Versioning

#### B.4.1 Version Strategy

PracROC must use explicit API versioning.

Recommended:

```text
/api/v1
```

Future breaking changes may introduce:

```text
/api/v2
```

#### B.4.2 Versioning Rules

A new major API version is required when a change:

- removes an existing field
- renames an existing field
- changes field meaning
- changes response shape incompatibly
- changes validation incompatibly
- changes endpoint semantics incompatibly
- changes authentication behavior incompatibly
- changes pagination model incompatibly
- removes existing endpoints

A new API version is not required for:

- adding optional fields
- adding new endpoints
- adding optional query parameters
- adding additional enum values where clients are expected to handle unknown values safely
- performance improvements
- internal implementation changes

### B.5 URL Conventions

URLs must:

- use lowercase
- use hyphen-separated words if needed
- use plural resource names
- avoid verbs for standard CRUD resources
- avoid file extensions
- avoid trailing slashes unless framework behavior requires them consistently
- use nested resources only where ownership/context is meaningful

Examples:

```text
GET /api/v1/clients
GET /api/v1/clients/{client_id}
POST /api/v1/clients
PATCH /api/v1/clients/{client_id}
DELETE /api/v1/clients/{client_id}
```

Nested example:

```text
GET /api/v1/clients/{client_id}/documents
```

Action example:

```text
POST /api/v1/users/{user_id}/activate
POST /api/v1/users/{user_id}/deactivate
```

### B.6 HTTP Methods

Use HTTP methods consistently.

```text
GET
```

Used for retrieval.

Must not create or mutate application state except unavoidable operational side effects such as logging.

Example:

```text
GET /api/v1/clients
```

```text
POST
```

Used for:

- create operations
- non-idempotent actions
- complex commands
- batch operations
- state transitions when appropriate

Example:

```text
POST /api/v1/clients
```

```text
PUT
```

Used for full replacement where semantics truly represent full replacement.

Use sparingly.

```text
PATCH
```

Preferred for partial updates.

Example:

```text
PATCH /api/v1/clients/{client_id}
```

```text
DELETE
```

Used for delete/archive operations where the API semantics require deletion.

Example:

```text
DELETE /api/v1/clients/{client_id}
```

If the application uses soft-delete semantics, the behavior must be documented.

### B.7 Standard HTTP Status Codes

PracROC APIs must use appropriate status codes.

```text
200 OK
201 Created
202 Accepted
204 No Content
400 Bad Request
401 Unauthorized
403 Forbidden
404 Not Found
405 Method Not Allowed
409 Conflict
410 Gone
412 Precondition Failed
415 Unsupported Media Type
422 Unprocessable Entity
429 Too Many Requests
500 Internal Server Error
502 Bad Gateway
503 Service Unavailable
504 Gateway Timeout
```

### B.8 Standard Success Responses

#### B.8.1 Single Resource

Recommended response:

```text
{
  "data": {
    "id": "01H...",
    "name": "Example"
  }
}
```

Equivalent direct-resource responses are acceptable only if the entire platform consistently follows that model.

PracROC should prefer a standard response envelope.

#### B.8.2 Collection Response

Recommended:

```text
{
  "data": [
    {
      "id": "01H...",
      "name": "Example 1"
    },
    {
      "id": "01H...",
      "name": "Example 2"
    }
  ],
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 25,
      "total": 2,
      "total_pages": 1
    }
  }
}
```

#### B.8.3 Create Response

Successful creation should return:

```text
201 Created
```

Recommended body:

```text
{
  "data": {
    "id": "01H...",
    "name": "Example"
  }
}
```

The Location response header may be included.

Example:

Location: /api/v1/clients/01H...

#### B.8.4 Update Response

Successful update should return either:

```text
200 OK
```

with the updated resource, or:

```text
204 No Content
```

if the API contract intentionally does not return a resource.

The strategy must remain consistent.

#### B.8.5 Delete Response

Successful deletion may return:

```text
204 No Content
```

Soft-delete/archive operations may return:

```text
200 OK
```

with the updated state.

### B.9 Standard Error Response

All API errors must use a consistent format.

Recommended:

```text
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request could not be processed.",
    "details": [],
    "request_id": "01H..."
  }
}
```

### B.10 Error Object Requirements

The error object may contain:

```text
code
message
details
request_id
field_errors
retryable
metadata
```

It must not expose:

- stack traces
- SQL
- database credentials
- tokens
- secrets
- internal file paths
- raw exception dumps

### B.11 Error Codes

PracROC must use stable machine-readable error codes.

Recommended baseline:

```text
VALIDATION_ERROR
INVALID_REQUEST
UNAUTHENTICATED
TOKEN_EXPIRED
TOKEN_INVALID
FORBIDDEN
PERMISSION_DENIED
TENANT_REQUIRED
TENANT_INVALID
TENANT_ACCESS_DENIED
RESOURCE_NOT_FOUND
RESOURCE_CONFLICT
DUPLICATE_RESOURCE
VERSION_CONFLICT
PRECONDITION_FAILED
RATE_LIMITED
DEPENDENCY_UNAVAILABLE
DATABASE_UNAVAILABLE
STORAGE_UNAVAILABLE
INTERNAL_ERROR
SERVICE_UNAVAILABLE
TIMEOUT
IDEMPOTENCY_CONFLICT
UNSUPPORTED_OPERATION
```

Feature modules may introduce additional documented codes.

### B.12 Validation Error Format

Recommended:

```text
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are invalid.",
    "request_id": "01H...",
    "field_errors": [
      {
        "field": "email",
        "code": "INVALID_EMAIL",
        "message": "Enter a valid email address."
      }
    ]
  }
}
```

### B.13 Request Headers

The API must support standard headers where relevant.

Examples:

Authorization

Content-Type

Accept

X-Request-ID

X-Tenant-ID

Idempotency-Key

If-Match

If-None-Match

Accept-Language

Header names may differ if documented consistently.

### B.14 Response Headers

Recommended response headers include:

Content-Type

X-Request-ID

ETag

Cache-Control

Retry-After

RateLimit-Limit

RateLimit-Remaining

RateLimit-Reset

Only include headers that are meaningful to the endpoint.

### B.15 Request ID

Every incoming request must have a request identifier.

If a valid trusted request ID is provided, it may be preserved.

Otherwise, the backend must generate one.

Recommended header:

X-Request-ID

The request ID must:

- be available in logs
- be returned in responses
- be included in error payloads where practical
- be propagated to internal services where appropriate

### B.16 Authentication Header

Protected endpoints should use:

```text
Authorization: Bearer <token>
```

unless a future authentication design explicitly uses secure HTTP-only session cookies.

Authentication handling is further specified in PR-002.

### B.17 Tenant Context Header

Tenant-aware endpoints may accept tenant context using:

```text
X-Tenant-ID: <tenant_id>
```

or route-derived tenant context where appropriate.

The selected tenant context mechanism must be consistent across the application.

The backend must never trust a tenant identifier solely because the client supplied it.

Tenant access must be verified against the authenticated principal.

### B.18 Content Types

The default API content type must be:

```text
application/json
```

For file upload:

```text
multipart/form-data
```

For generated files:

```text
application/pdf
application/vnd.openxmlformats-officedocument.wordprocessingml.document
application/vnd.openxmlformats-officedocument.spreadsheetml.sheet
text/csv
```

The API must return:

```text
415 Unsupported Media Type
```

for unsupported content types where applicable.

### B.19 JSON Conventions

JSON field names should use:

```text
snake_case
```

Recommended:

```text
{
  "created_at": "2026-10-02T12:00:00Z",
  "client_id": "01H..."
}
```

If camelCase is selected instead, it must be used consistently platform-wide.

For backend Python-based APIs, snake_case is recommended.

### B.20 Date and Time Format

All API datetime fields must use ISO 8601.

Recommended:

2026-10-02T12:00:00Z

Rules:

- UTC for transport unless explicitly documented otherwise
- timezone offsets allowed where meaningful
- date-only fields should use:

2026-10-02

- time-only fields should use:

14:30:00

### B.21 Identifier Format

PracROC must use a consistent identifier strategy.

Recommended options:

- UUID
- UUIDv7
- ULID

Identifiers must:

- be globally unique where required
- be immutable
- be validated
- not expose unintended internal sequence information if avoidable
- be represented as strings in JSON

### B.22 Pagination

#### B.22.1 Default Pagination

Collection endpoints must support pagination.

Recommended default:

page=1

page_size=25

Example:

```text
GET /api/v1/clients?page=1&page_size=25
```

#### B.22.2 Limits

Recommended:

default page_size: 25

maximum page_size: 100

Endpoints requiring higher limits must explicitly document them.

#### B.22.3 Pagination Metadata

Recommended:

```text
{
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 25,
      "total": 250,
      "total_pages": 10,
      "has_next": true,
      "has_previous": false
    }
  }
}
```

#### B.22.4 Cursor Pagination

High-volume endpoints may use cursor pagination.

Example:

```text
GET /api/v1/audit-events?cursor=abc123&limit=50
```

Recommended response:

```text
{
  "data": [],
  "meta": {
    "next_cursor": "xyz789",
    "has_more": true
  }
}
```

The pagination strategy must not change unexpectedly for the same endpoint.

### B.23 Sorting

List endpoints should support sorting where required.

Example:

```text
GET /api/v1/clients?sort=created_at
GET /api/v1/clients?sort=-created_at
```

Convention:

```text
field
```

for ascending.

-field

for descending.

Sortable fields must use an allowlist.

Untrusted field names must never be interpolated directly into SQL.

### B.24 Filtering

Filters should use explicit query parameters.

Examples:

```text
GET /api/v1/clients?status=active
GET /api/v1/companies?company_type=private_limited
GET /api/v1/users?role=admin
```

Advanced filters may use documented conventions.

Every filter must be validated.

### B.25 Search

Search endpoints should use:

q

or a documented equivalent.

Example:

```text
GET /api/v1/clients?q=acme
```

Search behavior must document:

- searchable fields
- minimum query length
- case sensitivity
- partial matching
- ranking behavior
- maximum result size

### B.26 Field Selection

Where required, endpoints may support sparse fieldsets.

Example:

```text
GET /api/v1/clients?fields=id,name,status
```

Allowed fields must be validated.

Sensitive fields must never become selectable merely through a query parameter.

### B.27 Expansion of Related Resources

Where needed:

```text
GET /api/v1/clients/{id}?include=contacts,documents
```

Allowed relationships must be explicitly defined.

The API must prevent unbounded nested expansion.

### B.28 Bulk Operations

Bulk endpoints may use:

```text
POST /api/v1/clients/bulk
```

or a resource-specific command.

A bulk request should:

- define maximum batch size
- validate every item
- document atomic versus partial-success behavior
- return per-item failures where partial success is allowed

Example:

```text
{
  "data": {
    "succeeded": 8,
    "failed": 2,
    "results": []
  }
}
```

### B.29 Idempotency

Idempotency must be supported for operations at risk of duplicate execution.

Examples include:

- payment initiation
- filing submission
- document generation
- external service requests
- irreversible compliance actions
- background command creation

Recommended header:

Idempotency-Key

### B.30 Idempotency Behavior

When idempotency is enabled:

- same key + same request returns the original outcome
- same key + different request must return conflict
- keys must be scoped appropriately
- key lifetime must be documented
- sensitive request bodies must not be stored insecurely

Recommended conflict:

```text
409 Conflict
```

Error code:

```text
IDEMPOTENCY_CONFLICT
```

### B.31 Optimistic Concurrency

For resources vulnerable to concurrent modification, use versioning or ETags.

Possible patterns:

ETag

If-Match

or:

```text
{
  "version": 7
}
```

A stale update should return:

```text
409 Conflict
```

or:

```text
412 Precondition Failed
```

The chosen behavior must remain consistent.

### B.32 Soft Delete

Where resources are soft deleted:

Recommended fields:

```text
deleted_at
deleted_by
is_deleted
```

Rules:

- normal list endpoints exclude deleted records by default
- restored records must preserve audit history
- deleted records must remain tenant-isolated
- hard delete requires explicit policy

### B.33 Archive Semantics

Where archive is preferred over deletion:

Example:

```text
POST /api/v1/clients/{id}/archive
POST /api/v1/clients/{id}/restore
```

Archive state must be explicit.

### B.34 Resource State Transitions

State transitions should use explicit action endpoints when they represent business operations.

Examples:

```text
POST /api/v1/users/{id}/activate
POST /api/v1/users/{id}/deactivate
POST /api/v1/filings/{id}/submit
POST /api/v1/tasks/{id}/complete
```

Transitions must:

- validate current state
- validate permission
- be auditable
- prevent invalid transitions

### B.35 Authentication Errors

Missing/invalid authentication should return:

```text
401 Unauthorized
```

Recommended:

```text
{
  "error": {
    "code": "UNAUTHENTICATED",
    "message": "Authentication is required.",
    "request_id": "..."
  }
}
```

Expired tokens may use:

```text
TOKEN_EXPIRED
```

Invalid tokens may use:

```text
TOKEN_INVALID
```

### B.36 Authorization Errors

Authenticated users lacking permission should receive:

```text
403 Forbidden
```

Recommended:

```text
{
  "error": {
    "code": "PERMISSION_DENIED",
    "message": "You do not have permission to perform this action.",
    "request_id": "..."
  }
}
```

The API must not reveal sensitive information about inaccessible resources.

### B.37 Not Found Behavior

Unknown resources should return:

```text
404 Not Found
```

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

For tenant-isolation-sensitive resources, returning 404 may be safer than 403.

### B.38 Conflict Behavior

Use:

```text
409 Conflict
```

for conflicts such as:

- duplicate unique values
- invalid state transition
- optimistic-lock conflict
- idempotency mismatch
- already-existing relationship

### B.39 Rate Limiting

The API should support rate limiting.

Rate limits may differ for:

- anonymous endpoints
- authentication endpoints
- normal authenticated traffic
- expensive exports
- document generation
- external-provider-backed operations

Rate-limit responses should use:

```text
429 Too Many Requests
```

Recommended header:

Retry-After

### B.40 API Rate-Limit Metadata

Optional headers:

RateLimit-Limit

RateLimit-Remaining

RateLimit-Reset

Rate-limit enforcement must be tenant/user/IP aware according to endpoint risk.

### B.41 Timeouts

API requests must have bounded execution behavior.

External calls must use explicit timeouts.

Potential categories:

connect timeout

read timeout

total timeout

Long-running work should be moved to background jobs.

### B.42 Long-Running Operations

Long-running operations should return:

```text
202 Accepted
```

Example:

```text
{
  "data": {
    "job_id": "01H...",
    "status": "queued"
  }
}
```

Clients may poll:

```text
GET /api/v1/jobs/{job_id}
```

or receive updates through future realtime mechanisms.

### B.43 Background Job API Contract

Job status should support states such as:

```text
queued
running
succeeded
failed
cancelled
```

Recommended response:

```text
{
  "data": {
    "id": "01H...",
    "status": "running",
    "progress": 45,
    "created_at": "2026-10-02T12:00:00Z",
    "started_at": "2026-10-02T12:00:03Z"
  }
}
```

### B.44 File Upload API

File upload endpoints must validate:

- file size
- extension
- MIME type
- tenant scope
- authenticated principal
- upload permission
- filename safety

Example:

```text
POST /api/v1/documents
Content-Type: multipart/form-data
```

### B.45 File Download API

Downloads must:

- authorize access
- enforce tenant isolation
- return safe filenames
- use correct MIME type
- avoid exposing storage credentials

Possible headers:

Content-Disposition

Content-Type

Content-Length

### B.46 Presigned URLs

If object storage presigned URLs are used:

- URLs must expire
- permissions must be scoped
- tenant access must be validated before issuance
- secrets must never be exposed
- upload constraints should be applied where supported

### B.47 Cache Control

API responses must define caching deliberately.

Sensitive authenticated endpoints should generally use:

```text
Cache-Control: no-store
```

Public immutable resources may use controlled caching.

No private tenant data may be cached in shared public caches.

### B.48 ETags

ETags may be used for:

- cache validation
- optimistic concurrency

Example:

ETag: "resource-version"

Requests may send:

If-None-Match

If-Match

### B.49 Tenant Isolation

Every tenant-aware endpoint must ensure:

- tenant context is resolved
- tenant access is authorized
- database query is tenant-scoped
- nested resources belong to the same tenant
- related resources cannot cross tenant boundaries
- cache keys include tenant scope
- storage keys include tenant scope where appropriate
- background jobs preserve tenant context
- audit logs include tenant context

### B.50 User and Tenant Context

A request context object should support:

```text
request_id
user_id
tenant_id
organization_id
roles
permissions
session_id
source_ip
user_agent
locale
timezone
```

Only required fields should be populated.

### B.51 Permission Enforcement

Permission checks must occur server-side.

Frontend visibility is not authorization.

Every protected mutation must enforce server-side permissions.

Read endpoints must enforce access scope.

### B.52 API Security Requirements

The API must defend against:

- SQL injection
- command injection
- path traversal
- SSRF
- insecure direct object references
- broken access control
- mass assignment
- unsafe deserialization
- excessive data exposure
- unrestricted file upload
- brute-force authentication
- token leakage
- replay of sensitive requests
- cross-tenant access

### B.53 Mass Assignment Protection

Update/create schemas must explicitly define writable fields.

The API must not blindly bind incoming JSON into database entities.

Sensitive server-controlled fields must not be client-writable.

Examples:

```text
id
tenant_id
created_at
created_by
updated_at
deleted_at
```

permission flags

audit metadata

### B.54 Sensitive Field Protection

Sensitive fields must never be returned unless explicitly required.

Examples:

```text
password_hash
api_key_hash
refresh_token_hash
secret_key
private_key
database_url
```

internal_notes marked confidential

provider credentials

### B.55 API Key Handling

If API keys are supported:

- raw key shown only at creation where appropriate
- only hash stored
- key scopes supported
- expiration supported
- revocation supported
- last-used tracking supported
- tenant association enforced

### B.56 Input Size Limits

The API must define input limits.

Examples:

- JSON request body maximum
- file upload maximum
- search query length
- bulk item count
- text field length
- nested payload depth

Oversized requests must fail safely.

### B.57 Query Complexity Limits

For advanced endpoints, protect against excessive requests such as:

- too many includes
- too many filters
- huge page sizes
- large date ranges
- expensive free-text searches
- excessive export size

### B.58 API Audit Events

Security-sensitive and business-critical operations must create audit events.

Examples:

```text
login
logout
```

password change

role change

permission change

tenant switch

user creation

user deactivation

document deletion

filing submission

compliance status change

configuration change

API key creation

API key revocation

Audit events must record safe metadata.

### B.59 API Logging

Request logs should include:

```text
timestamp
request_id
method
route
status_code
duration_ms
tenant_id
user_id
client_ip
user_agent
```

Sensitive bodies and secrets must not be logged.

### B.60 Request Body Logging

By default, do not log request bodies for:

- authentication
- password changes
- token endpoints
- document upload
- financial data
- API key creation
- personally sensitive content

If body logging is enabled in development, sensitive fields must be redacted.

### B.61 Response Logging

Full response bodies should not be logged by default.

Metadata is preferred.

Examples:

```text
status_code
duration
response_size
error_code
```

### B.62 Metrics

API metrics should support:

```text
request_count
request_latency
error_count
status_code_count
rate_limit_count
database_latency
external_api_latency
queue_time
```

Metrics should include route templates, not raw resource IDs, where possible.

### B.63 Health API

Minimum endpoint:

```text
GET /health
```

Recommended response:

```text
{
  "status": "ok"
}
```

No authentication required.

Must not expose secrets.

### B.64 Readiness API

Recommended:

```text
GET /ready
```

Example:

```text
{
  "status": "ready",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "storage": "ok"
  }
}
```

Only safe dependency information may be exposed.

### B.65 Version API

Optional endpoint:

```text
GET /version
```

Possible response:

```text
{
  "service": "pracroc-api",
  "version": "1.0.0",
  "build": "2026.10.02"
}
```

Do not expose sensitive build system information.

### B.66 API Documentation

OpenAPI must be supported where the backend framework permits it.

Documentation should include:

- endpoint path
- method
- description
- authentication requirement
- permissions
- tenant requirement
- path parameters
- query parameters
- request schema
- response schema
- error responses
- examples

### B.67 OpenAPI Security

Production exposure of interactive API docs must be configurable.

If docs are public:

- no secrets
- no real credentials
- no sensitive internal-only routes
- no debug data

### B.68 API Tags

OpenAPI endpoints should be grouped by domain.

Examples:

Foundation

Authentication

Tenancy

Users

Clients

Entities

Companies

Documents

Compliance

Filings

Meetings

Share Capital

Reports

Settings

### B.69 API Deprecation

Deprecated endpoints must:

- remain functional for the announced transition window
- be marked deprecated in OpenAPI
- have a documented replacement
- have a planned removal version

Optional response header:

Deprecation: true

### B.70 Backward Compatibility

New API changes must avoid breaking existing clients.

Safe additions include:

- optional fields
- new endpoints
- optional query parameters

Clients must not depend on unspecified field ordering.

### B.71 Null Handling

The API must distinguish between:

- field omitted
- field explicitly set to null
- empty string
- zero
- empty array
- empty object

Update semantics must be documented.

### B.72 Boolean Handling

Booleans must use JSON booleans:

```text
true
false
```

Do not use:

"yes"

"no"

"1"

"0"

unless required by an external integration.

### B.73 Monetary Values

Financial APIs must not use binary floating-point for authoritative money amounts.

Recommended representation:

```text
{
  "amount": "12500.00",
  "currency": "INR"
}
```

or an integer minor-unit strategy if used consistently.

Currency must be explicit where ambiguity is possible.

### B.74 Percentages

Percentages must have clear units.

Example:

```text
{
  "shareholding_percentage": "25.00"
}
```

Documentation must clarify whether values are:

25

or:

0.25

PracROC should prefer human-readable percentage units where practical.

### B.75 Enumeration Values

Enums must use stable machine-readable values.

Example:

```text
active
inactive
suspended
archived
```

Avoid display labels as API values.

Frontend should map API values to human-readable labels.

### B.76 Internationalization

Where localization is required, request locale may be provided through:

Accept-Language

Core API errors should expose stable error codes independent of language.

### B.77 Timezone

Where user timezone is required, it should come from:

- user profile
- tenant configuration
- explicit request parameter where necessary

Do not infer authoritative business timezone solely from browser locale.

### B.78 API Search Safety

Search must protect against:

- wildcard abuse
- regex DoS
- SQL injection
- excessive result sets
- sensitive-field searching
- cross-tenant searching

### B.79 Export APIs

Large exports should use asynchronous processing.

Example:

```text
POST /api/v1/reports/exports
```

Response:

```text
{
  "data": {
    "job_id": "01H...",
    "status": "queued"
  }
}
```

Completed export should provide a controlled download.

### B.80 Import APIs

Import workflows must support:

- file validation
- preview
- row-level validation
- dry run where appropriate
- controlled commit
- error report
- audit trail

Large imports should be asynchronous.

### B.81 Webhooks

If webhooks are supported in future modules:

- webhook secrets must be securely generated
- payload signing must be supported
- retries must be bounded
- delivery logs must exist
- tenant scope must be enforced
- replay protection should be considered
- webhook endpoints must use HTTPS in production

### B.82 External API Integrations

External providers must be wrapped behind service adapters.

Business routes must not directly embed provider-specific logic.

Adapters should normalize:

- errors
- timeouts
- retries
- credentials
- response structures

### B.83 Retry Rules

Retries must only be used for safely retryable operations.

Do not blindly retry:

- non-idempotent payments
- filing submissions
- irreversible commands

unless protected by idempotency.

### B.84 Circuit Breaking

Critical external integrations should support circuit-breaking or equivalent failure protection where appropriate.

The API must fail predictably when an external dependency is unavailable.

### B.85 Data Consistency

API mutations must use database transactions when multiple writes must succeed atomically.

External side effects should use:

- outbox pattern
- job queue
- compensating action
- idempotency

where necessary.

### B.86 Event Publishing

If domain events are used:

- event names must be stable
- tenant context must be included
- actor context should be included
- event versioning should be supported
- sensitive fields must be excluded

### B.87 Correlation Across Services

Outgoing internal HTTP requests should propagate:

X-Request-ID

Tenant context may be propagated through trusted internal mechanisms.

### B.88 Frontend API Client Contract

The frontend API client must centrally handle:

- API base URL
- authorization
- tenant header
- request ID
- JSON serialization
- error normalization
- timeout
- cancellation
- unauthorized session handling
- retry policy

Feature modules should use the shared client.

### B.89 Frontend Error Normalization

Frontend should normalize backend errors into a common model such as:

```text
type ApiError = {
  code: string
  message: string
  requestId?: string
  fieldErrors?: Array<{
    field: string
    code?: string
    message: string
  }>
}
```

Equivalent models are acceptable.

### B.90 Cache-Key Isolation

Client-side query keys must include tenant context for tenant-specific data.

Example conceptual key:

["tenant", tenantId, "clients", filters]

Tenant switching must not show stale data from the previous tenant.

### B.91 API Request Cancellation

Frontend should cancel unnecessary in-flight requests when:

- navigating away
- changing search rapidly
- switching tenant
- logging out

where supported.

### B.92 Duplicate Submission Protection

Frontend and backend should both protect sensitive operations from accidental duplicate submission.

Possible controls:

- disabled submit button
- request state tracking
- idempotency keys
- unique database constraints

### B.93 API Testing Requirements

Every feature endpoint should have tests for applicable cases:

- success
- validation failure
- unauthenticated
- unauthorized
- not found
- tenant isolation
- duplicate/conflict
- malformed identifiers
- pagination
- filtering
- sorting
- rate limiting
- dependency failure
- idempotency
- concurrency

### B.94 Contract Testing

Critical shared response structures should have contract tests.

Examples:

- error envelope
- pagination metadata
- auth errors
- tenant errors
- health response
- readiness response

### B.95 API Security Testing

Tests should cover:

- SQL injection attempts
- IDOR/cross-tenant access
- permission bypass
- oversized payloads
- invalid MIME type
- path traversal
- mass assignment
- token misuse
- expired credentials

### B.96 API Performance Testing

High-volume endpoints should be evaluated for:

- pagination efficiency
- N+1 queries
- missing indexes
- slow filters
- expensive joins
- response size
- serialization overhead

### B.97 Database Query Rules

API repositories/services must:

- parameterize queries
- scope tenant data
- avoid unbounded selects
- select only required columns where practical
- use indexes for common filters
- avoid N+1 query patterns
- use transactions where needed

### B.98 Endpoint Naming Examples

Recommended patterns:

```text
GET    /api/v1/clients
POST   /api/v1/clients
GET    /api/v1/clients/{client_id}
PATCH  /api/v1/clients/{client_id}
DELETE /api/v1/clients/{client_id}
```

```text
GET    /api/v1/companies
POST   /api/v1/companies
GET    /api/v1/companies/{company_id}
PATCH  /api/v1/companies/{company_id}
```

```text
POST   /api/v1/users/{user_id}/activate
POST   /api/v1/users/{user_id}/deactivate
```

### B.99 Foundation API Endpoints

PR-001 should provide at minimum:

```text
GET /health
GET /ready
```

Optional:

```text
GET /version
GET /metrics
```

Business APIs may remain limited until dependent specs are implemented.

### B.100 Health Endpoint Contract

Request

```text
GET /health
```

Response

```text
200 OK
Content-Type: application/json
{
  "status": "ok"
}
```

### B.101 Readiness Endpoint Contract

Request

```text
GET /ready
```

Successful Response

```text
200 OK
{
  "status": "ready",
  "checks": {
    "database": "ok"
  }
}
```

Optional:

```text
{
  "status": "ready",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "storage": "ok"
  }
}
```

### B.102 Readiness Failure Contract

Example:

```text
503 Service Unavailable
{
  "status": "not_ready",
  "checks": {
    "database": "failed"
  }
}
```

Sensitive exception details must not be returned.

### B.103 Request Validation Rules

Every endpoint must validate:

- content type
- body schema
- path identifiers
- query parameters
- enums
- string lengths
- numeric ranges
- dates
- nested objects
- array lengths

Validation must occur before business logic.

### B.104 Unknown Fields

The platform must choose a consistent policy.

Recommended for write operations:

Reject unknown fields.

Example:

```text
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Unknown field: is_admin"
  }
}
```

This helps prevent accidental mass assignment.

### B.105 Empty Request Bodies

Endpoints requiring a body must reject missing/empty bodies using a controlled error.

### B.106 Duplicate Resources

Uniqueness conflicts should return:

```text
409 Conflict
```

Example:

```text
{
  "error": {
    "code": "DUPLICATE_RESOURCE",
    "message": "A resource with the same unique value already exists.",
    "request_id": "..."
  }
}
```

### B.107 Database Failure Mapping

Database exceptions must be mapped safely.

Do not expose raw database messages.

Examples:

unique constraint -> 409

foreign key violation -> 400/409 depending on context

database unavailable -> 503

unexpected DB error -> 500

### B.108 Dependency Failure Mapping

External dependency failures should use controlled errors.

Example:

```text
{
  "error": {
    "code": "DEPENDENCY_UNAVAILABLE",
    "message": "A required service is temporarily unavailable.",
    "retryable": true,
    "request_id": "..."
  }
}
```

### B.109 Retry-After

For temporary failures, the API may include:

```text
Retry-After: 30
```

Useful for:

- rate limits
- maintenance
- temporary dependency outages

### B.110 Maintenance Mode

The platform may support maintenance mode.

Non-exempt API requests may return:

```text
503 Service Unavailable
```

with a controlled message.

Health endpoints should remain available.

### B.111 API Feature Flags

Feature flags must not be controlled solely by untrusted request parameters.

Server-side feature evaluation is authoritative.

### B.112 Environment Separation

API behavior must support:

```text
development
test
staging
production
```

Production must disable:

- debug stack traces
- unsafe test endpoints
- development bypasses
- fake authentication
- unrestricted CORS
- verbose secret-bearing logs

### B.113 Test-Only Endpoints

Test-only endpoints must not be registered in production.

### B.114 API Documentation Examples

Examples must use fake data.

Never include:

- real Aadhaar values
- real PAN values
- real GST credentials
- production API keys
- real tokens
- passwords
- production URLs containing secrets

### B.115 PII Protection

Endpoints returning personal information must:

- enforce authentication
- enforce authorization
- enforce tenant isolation
- return only necessary fields
- avoid logging sensitive values
- support audit events where appropriate

### B.116 Compliance Data Protection

Compliance-related resources may include sensitive corporate and personal data.

The API must support access controls around:

- directors
- shareholders
- beneficial owners
- DSC details
- statutory documents
- filing records
- financial data
- KYC data

### B.117 API Access Scopes

Future authentication/API-key systems should support scopes.

Example:

clients:read

clients:write

companies:read

companies:write

documents:read

documents:write

filings:read

filings:submit

settings:admin

### B.118 API Permission Evaluation

Permissions should be evaluated against:

authenticated principal

```text
tenant
resource
```

requested action

resource state

### B.119 Resource Ownership Checks

Nested endpoints must validate ownership.

Example:

```text
GET /api/v1/clients/{client_id}/documents/{document_id}
```

The backend must verify:

- client belongs to tenant
- document belongs to same client
- caller has permission

### B.120 Pagination Stability

Sorting must be deterministic for paginated results.

When sorting by a non-unique field, include a stable tie-breaker such as ID.

### B.121 Search Pagination

Search results must also use bounded pagination.

No search endpoint should return an unbounded result set.

### B.122 Date Range Queries

Date range filters should use explicit names.

Example:

```text
created_from
created_to
due_from
due_to
```

Validation must reject invalid ranges.

### B.123 Standard Metadata

Where useful, resources may expose:

```text
created_at
created_by
updated_at
updated_by
version
```

Deletion/archive metadata should be included only where the caller is allowed to see it.

### B.124 Resource Links

HATEOAS is not mandatory.

PracROC APIs may return identifiers rather than embedded navigation links.

### B.125 API Response Size

Large payloads must be controlled through:

- pagination
- sparse fields
- summary endpoints
- async exports

Avoid returning large nested graphs.

### B.126 API Compression

Production infrastructure should support response compression where safe and beneficial.

Sensitive compression-related risks must be considered where applicable.

### B.127 API Gateway Compatibility

The API should remain compatible with reverse proxies/API gateways.

It must correctly handle trusted forwarding headers according to deployment configuration.

### B.128 Proxy Headers

Trusted proxy configuration may include:

X-Forwarded-For

X-Forwarded-Proto

X-Forwarded-Host

These must only be trusted from configured proxies.

### B.129 HTTPS

Production API traffic must use HTTPS.

The application may rely on TLS termination at a trusted reverse proxy.

### B.130 CORS

CORS configuration must be explicit.

Allowed origins must come from configuration.

Production must not use:

Access-Control-Allow-Origin: *

with credentials.

### B.131 CSRF

If authenticated sessions use cookies, CSRF protection must be implemented for state-changing operations.

### B.132 Security Headers

API infrastructure should support:

X-Content-Type-Options

Referrer-Policy

Strict-Transport-Security

Content-Security-Policy

Permissions-Policy

as applicable.

### B.133 Error Localization

Machine-readable error codes must remain stable.

Human-readable messages may later be localized.

Client logic must rely on error codes, not exact English strings.

### B.134 API Changelog

Breaking and significant API changes should be recorded in a changelog or release notes.

### B.135 Acceptance Criteria

PR-001 API foundation is accepted only when:

- [ ] API base path is defined.
- [ ] API versioning strategy is defined.
- [ ] URL naming convention is documented.
- [ ] HTTP method conventions are documented.
- [ ] HTTP status conventions are documented.
- [ ] Standard success response format is implemented or finalized.
- [ ] Standard error format is implemented.
- [ ] Stable error codes exist.
- [ ] Validation error format is standardized.
- [ ] Request ID handling exists.
- [ ] Authentication integration point exists.
- [ ] Tenant-context integration point exists.
- [ ] Pagination convention exists.
- [ ] Sorting convention exists.
- [ ] Filtering convention exists.
- [ ] Search convention exists.
- [ ] Input size limits are configurable.
- [ ] Mass assignment is prevented.
- [ ] Sensitive fields are protected.
- [ ] API logging is structured.
- [ ] Error responses do not leak stack traces.
- [ ] Health endpoint works.
- [ ] Readiness endpoint works.
- [ ] OpenAPI generation works where supported.
- [ ] Production API docs exposure is configurable.
- [ ] CORS is secure.
- [ ] Tenant isolation is enforceable.
- [ ] Permission enforcement is server-side.
- [ ] Rate-limiting integration exists or is documented.
- [ ] Idempotency integration exists for future critical commands.
- [ ] Long-running operation pattern is defined.
- [ ] File upload/download pattern is defined.
- [ ] Audit integration pattern is defined.
- [ ] External service error mapping is defined.
- [ ] Database failure mapping is defined.
- [ ] API tests cover foundation endpoints.
- [ ] Security tests cover cross-tenant and access-control boundaries.
- [ ] API documentation contains no secrets.
- [ ] Production debug/test endpoints are disabled.
- [ ] Frontend API client can consume the standardized API contract.

### B.136 Required Tests

At minimum, PR-001 API testing must verify:

```text
GET /health
GET /ready
```

and applicable framework behavior.

Tests must include:

- successful health response
- successful readiness response
- readiness dependency failure
- request ID generation
- request ID propagation
- not-found response
- validation error response
- unexpected-error normalization
- CORS behavior
- oversized request behavior where configured
- OpenAPI schema generation where enabled

### B.137 Security Tests

At minimum, verify that:

- stack traces are not returned in production mode
- secrets are not returned
- unsupported content types are rejected where applicable
- invalid identifiers are handled safely
- untrusted SQL fragments cannot be supplied through sort/filter fields
- raw request credentials are not logged
- tenant header alone cannot authorize tenant access

### B.138 Definition of Done

PR-001 — Foundation — API is considered complete only when:

1. A stable API base path and versioning model are established.
2. Response and error contracts are standardized.
3. Request validation is enforced.
4. Request IDs are implemented.
5. Health and readiness APIs are operational.
6. Security conventions are implemented.
7. Authentication and tenancy integration points are ready for PR-002 and PR-003.
8. Pagination, filtering, sorting, and search conventions are established.
9. Long-running, file, bulk, and idempotent operation patterns are defined.
10. API logging and observability hooks are implemented.
11. OpenAPI documentation works where supported.
12. Foundation API tests pass.
13. Production behavior does not expose secrets, debug internals, or unsafe endpoints.
14. Frontend and future modules can use this API foundation without redefining core conventions.

# PR-048-audit-security — API.md

## 1. Purpose

Reference for every route declared in `backend/app/api/v1/security.py`, in router order, with
the query parameters, body fields (from `backend/app/schemas/security.py`), response models
and status codes the code actually raises. Related routes owned by other modules that read or
write the same tables are listed in section 6.

---

## 2. Base path and headers

- Router: `APIRouter(tags=["security"])`, no own prefix; included in `backend/app/api/router.py`
  with `prefix=settings.api_prefix` → base `/api/v1`.
- `Authorization: Bearer <access_token>` — resolved by `get_current_user`; missing / invalid → 401.
- `X-Tenant-ID: <tenant uuid>` — resolved by `get_tenant_context`; missing → 400
  `X-Tenant-ID header is required`; malformed → 400 `Invalid tenant ID`; unknown or inactive
  tenant → 404 `Tenant not found`; non-member (and not superuser) → 403 `Tenant access denied`.
- Write routes additionally call `require_security_admin(context)`: `membership_role` must be
  `owner`, `admin` or `superuser`, else 403 `Security administration permission required`.

---

## 3. Endpoint summary

| # | Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|---|
| 1 | GET | `/security/audit-events` | List tenant audit events | member | Built |
| 2 | POST | `/security/audit-events` | Append an audit event | owner / admin / superuser | Built |
| 3 | GET | `/security/events` | List security events | member | Built |
| 4 | POST | `/security/events` | Create a security event (+ history) | owner / admin / superuser | Built |
| 5 | GET | `/security/events/{event_id}` | Read one security event | member | Built |
| 6 | PATCH | `/security/events/{event_id}` | Triage / update a security event (+ history on status change) | owner / admin / superuser | Built |
| 7 | GET | `/security/access-reviews` | List access reviews | member | Built |
| 8 | POST | `/security/access-reviews` | Create an access review (+ history) | owner / admin / superuser | Built |
| 9 | GET | `/security/history` | List security history (max 500) | member | Built |
| 10 | POST | `/security/history` | Append a history row | owner / admin / superuser | Built |

No `DELETE` routes exist. No detail route exists for audit events, access reviews or history.

---

## 4. Endpoint detail

### 4.1 `GET /security/audit-events` — `list_audit_events`

Query: `q` (ILIKE `%q%` over `event_type`, `actor_reference`, `target_reference_id`,
`request_reference`), `entity_id` (UUID), `event_category`, `event_type`, `module_code`
(each upper-cased before an equality match).
Order: `event_at DESC NULLS LAST`, `created_at DESC`. No limit.
Response: `list[SecurityAuditEventRead]` — 200.

### 4.2 `POST /security/audit-events` — `create_audit_event`

Body `SecurityAuditEventCreate`:

| Field | Type | Constraint |
|---|---|---|
| `entity_id` | UUID \| null | must exist in the caller's tenant, else 400 `Invalid entity` |
| `event_category` | str | required, ≤60, stored upper-cased |
| `event_type` | str | required, ≤100, upper-cased |
| `event_at` | datetime \| null | |
| `actor_reference`, `membership_reference`, `request_reference`, `session_reference`, `device_reference` | str \| null | ≤180 |
| `ip_address` | str \| null | ≤120 |
| `user_agent` | str \| null | ≤500 |
| `module_code` | str \| null | ≤100, upper-cased |
| `target_reference_type` | str \| null | ≤80 |
| `target_reference_id` | str \| null | ≤180 |
| `action` | str \| null | ≤120 |
| `outcome` | str \| null | ≤60, upper-cased |
| `before_json`, `after_json`, `metadata_json` | str \| null | free text (JSON by convention) |
| `previous_event_hash`, `event_hash` | str \| null | ≤128, stored as received |
| `notes` | str \| null | |

Response: `SecurityAuditEventRead` (all Create fields + `id`) — 201. `tenant_id` is taken
from the context and is not in the body or the response.

### 4.3 `GET /security/events` — `list_security_events`

Query: `q` (ILIKE over `summary`, `event_type`, `actor_reference`, `linked_reference_id`),
`entity_id`, `event_type`, `severity`, `status` (parameter name `status`, bound to
`event_status`; each upper-cased). Order: `occurred_at DESC NULLS LAST`, `created_at DESC`.
No limit. Response: `list[SecurityEventRead]` — 200.

### 4.4 `POST /security/events` — `create_security_event`

Body `SecurityEventCreate`:

| Field | Type | Constraint |
|---|---|---|
| `entity_id` | UUID \| null | tenant check → 400 `Invalid entity` |
| `event_type` | str | required, ≤100, upper-cased |
| `severity` | str | default `INFO`, ≤40, upper-cased |
| `status` | str | default `OPEN`, ≤40, upper-cased |
| `occurred_at`, `detected_at`, `resolved_at` | datetime \| null | |
| reference block (`actor_`, `membership_`, `request_`, `session_`, `device_reference`) | str \| null | ≤180 |
| `ip_address` / `user_agent` | str \| null | ≤120 / ≤500 |
| `module_code` | str \| null | ≤100, upper-cased |
| `linked_reference_type` / `linked_reference_id` | str \| null | ≤80 / ≤180 |
| `summary` | str | required, 2–500 chars |
| `details_json` | str \| null | |
| `assigned_to_reference` | str \| null | ≤180 |
| `disposition` | str \| null | ≤100 |
| `resolution_notes`, `notes` | str \| null | |

Side effect: inserts `SecurityHistory(event_type="SECURITY_EVENT_CREATED",
subject_type="SECURITY_EVENT", subject_reference=<new id>, to_status=<status>)` in the same
commit. Response: `SecurityEventRead` — 201.

### 4.5 `GET /security/events/{event_id}` — `get_security_event`

Path `event_id` UUID. 404 `Security event not found` when absent or in another tenant.
Response: `SecurityEventRead` — 200.

### 4.6 `PATCH /security/events/{event_id}` — `update_security_event`

Body `SecurityEventUpdate` (all optional; only fields present are applied via
`model_dump(exclude_unset=True)`): `severity` (≤40), `status` (≤40), `resolved_at`,
`assigned_to_reference` (≤180), `disposition` (≤100), `resolution_notes`, `notes`.
`severity` / `status` are upper-cased when non-empty strings. If `status` changed, inserts
`SecurityHistory(event_type="SECURITY_EVENT_STATUS_CHANGED", subject_type="SECURITY_EVENT",
subject_reference=<id>, from_status, to_status)`. 404 as in 4.5. Response: `SecurityEventRead` — 200.
No transition validation; `resolved_at` is not derived.

### 4.7 `GET /security/access-reviews` — `list_access_reviews`

Query: `status` (bound to `review_status`, upper-cased). Order `created_at DESC`. No limit.
Response: `list[AccessReviewRead]` — 200.

### 4.8 `POST /security/access-reviews` — `create_access_review`

Body `AccessReviewCreate`: `review_name` (required, 2–240), `review_type` (default
`USER_ACCESS`, ≤80, upper-cased), `status` (default `DRAFT`, ≤40, upper-cased),
`period_start` / `period_end` / `due_date` (date \| null), `owner_reference` /
`reviewer_reference` (≤180), `population_count` / `reviewed_count` / `exception_count`
(int ≥0, default 0), `scope_json`, `findings_json`, `completed_at`, `notes`.
Side effect: history `ACCESS_REVIEW_CREATED` (`subject_type="ACCESS_REVIEW"`).
Response: `AccessReviewRead` — 201.

### 4.9 `GET /security/history` — `list_security_history`

No query parameters. Order `created_at DESC`, `.limit(500)`. Response: `list[SecurityHistoryRead]` — 200.

### 4.10 `POST /security/history` — `create_security_history`

Body `SecurityHistoryCreate`: `event_type` (required, ≤100, upper-cased), `subject_type` (≤80),
`subject_reference` (≤180), `actor_reference` (≤180), `event_at`, `from_status` / `to_status`
(≤40, upper-cased), `details_json`, `notes`. Response: `SecurityHistoryRead` — 201.

---

## 5. Error behaviour as built

`backend/app/core/exceptions.py` wraps every `HTTPException` and validation error:

```json
{
  "detail": "Security event not found",
  "error": {
    "code": "not_found",
    "message": "Security event not found",
    "request_id": "0b9d4d2e-3a1f-4c7e-9a52-1e2f0c8e6d11"
  }
}
```

Codes used by this module: 400 `bad_request` (tenant header, `Invalid entity`), 401
`unauthorized`, 403 `forbidden`, 404 `not_found`, 422 `validation_error` (Pydantic; `detail`
carries the field errors), 500 `internal_error`. `request_id` comes from `X-Request-ID`
(`RequestContextMiddleware`).

---

## 6. Related routes in other modules (same tables)

| Method | Path | Module | Relation |
|---|---|---|---|
| GET | `/api/v1/settings/changes` | `settings.py` | reads `security_audit_events` where `event_category="SETTINGS"`, `event_type="TENANT_SETTINGS_UPDATED"`; returns changed field names only |
| PUT | `/api/v1/settings/organisation`, `/settings/compliance`, `/settings/mca-roc`, `/settings/security` | `settings.py` | writes a `SETTINGS` / `TENANT_SETTINGS_UPDATED` audit event with before / after / metadata when a value changed (no-op save writes nothing) |
| PATCH / POST / DELETE | `/api/v1/access/members/{id}`, `/access/invitations*`, `/access/teams*` | `access.py` | write `ACCESS` audit events |
| PATCH / POST | `/api/v1/auth/me`, `/auth/change-password`, `/auth/sessions/{id}/revoke`, `/auth/password-reset/confirm` | `auth.py` | write `ACCOUNT` audit events per active tenant |
| PATCH | `/api/v1/directors-kmp/{person_id}/appointments/{appointment_id}` | `directors_kmp.py` | writes a `DATA_CHANGE` audit event when the snapshot changed |
| GET | `/api/v1/access/login-history` | `access.py` | session history from `auth_sessions` (admin only) |
| GET | `/api/v1/settings/security/sessions` | `settings.py` | active sessions from `auth_sessions` |

---

## 7. Example

```http
POST /api/v1/security/events HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJhbGciOiJIUzI1NiJ9...
X-Tenant-ID: 7f1c6c1e-2b5e-4a7a-9c4b-3d2f1e0a9b8c
Content-Type: application/json

{
  "event_type": "access_denied",
  "severity": "high",
  "summary": "Repeated 403 responses on /api/v1/filings from one address",
  "module_code": "filings",
  "actor_reference": "member@example.test",
  "ip_address": "203.0.113.10",
  "user_agent": "Mozilla/5.0",
  "linked_reference_type": "request",
  "linked_reference_id": "0b9d4d2e-3a1f-4c7e-9a52-1e2f0c8e6d11"
}
```

```json
HTTP/1.1 201 Created
X-Request-ID: 5e0a2b64-8f1c-4d3e-b2a7-6c9d0e1f2a3b

{
  "id": "c1a2b3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d",
  "entity_id": null,
  "event_type": "ACCESS_DENIED",
  "severity": "HIGH",
  "status": "OPEN",
  "occurred_at": null,
  "detected_at": null,
  "resolved_at": null,
  "actor_reference": "member@example.test",
  "membership_reference": null,
  "request_reference": null,
  "session_reference": null,
  "device_reference": null,
  "ip_address": "203.0.113.10",
  "user_agent": "Mozilla/5.0",
  "module_code": "FILINGS",
  "linked_reference_type": "request",
  "linked_reference_id": "0b9d4d2e-3a1f-4c7e-9a52-1e2f0c8e6d11",
  "summary": "Repeated 403 responses on /api/v1/filings from one address",
  "details_json": null,
  "assigned_to_reference": null,
  "disposition": null,
  "resolution_notes": null,
  "notes": null
}
```

Follow-up triage:

```http
PATCH /api/v1/security/events/c1a2b3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d HTTP/1.1
Authorization: Bearer ...
X-Tenant-ID: 7f1c6c1e-2b5e-4a7a-9c4b-3d2f1e0a9b8c
Content-Type: application/json

{"status": "investigating", "assigned_to_reference": "admin@example.test"}
```

Result: 200, `status: "INVESTIGATING"`, plus a `security_history` row
`SECURITY_EVENT_STATUS_CHANGED` (`from_status: "OPEN"`, `to_status: "INVESTIGATING"`).

---

## 8. Planned endpoints

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/security/audit-events/{event_id}` | Audit event detail with before / after diff | Planned |
| GET | `/security/audit-events/verify` | Recompute and verify the tenant hash chain | Planned |
| GET | `/security/access-reviews/{review_id}` | Access review detail | Planned |
| PATCH | `/security/access-reviews/{review_id}` | Progress / complete / cancel a review | Planned |
| GET | `/security/events/{event_id}/history` | History scoped to one event | Planned |
| `limit` / `offset` on all list routes | — | Pagination (cap 500) | Planned |
| GET | `/security/export` | Signed export for auditors / SIEM | Planned |

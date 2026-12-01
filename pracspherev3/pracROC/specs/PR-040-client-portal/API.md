# PR-040-client-portal — API.md

## 1. Purpose

Reference for the client-portal HTTP API as declared in `backend/app/api/v1/client_portal.py` on
2026-10-03, followed by the portal-facing routes the target design still needs (`Planned`). Every route
below is a **staff administration** route; no endpoint is callable by an external client.

---

## 2. Base path and headers

- Base path: `/api/v1/client-portal` (`APIRouter(tags=["client-portal"])` included with prefix
  `settings.api_prefix` in `backend/app/api/router.py`).
- `Authorization: Bearer <staff access token>` — resolved by `get_current_user` (PR-002). Portal users
  have no credentials and cannot obtain this token.
- `X-Tenant-ID: <tenant uuid>` — resolved by `get_tenant_context` (PR-003): missing → 400, unknown or
  inactive tenant → 404, non-member (non-superuser) → 403.
- `Content-Type: application/json` on `POST` / `PATCH`.

---

## 3. Endpoint summary (router order)

| # | Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | GET | `/client-portal/users` | List portal users with filters | tenant member | Built |
| 2 | POST | `/client-portal/users` | Create portal user (+ `PORTAL_USER_CREATED` activity) | `require_admin` | Built |
| 3 | GET | `/client-portal/users/{portal_user_id}` | Read one portal user | tenant member | Built |
| 4 | PATCH | `/client-portal/users/{portal_user_id}` | Partial update | `require_admin` | Built |
| 5 | GET | `/client-portal/users/{portal_user_id}/entities` | List entity grants | tenant member | Built |
| 6 | POST | `/client-portal/users/{portal_user_id}/entities` | Add entity grant | `require_admin` | Built |
| 7 | GET | `/client-portal/users/{portal_user_id}/documents` | List document shares | tenant member | Built |
| 8 | POST | `/client-portal/users/{portal_user_id}/documents` | Share a document | `require_admin` | Built |
| 9 | GET | `/client-portal/users/{portal_user_id}/activity` | List activity | tenant member | Built |
| 10 | POST | `/client-portal/users/{portal_user_id}/activity` | Append activity row | `require_admin` | Built |

`require_admin` = `context.membership_role in {"owner", "admin", "superuser"}`, otherwise 403
`Client portal administration permission required`. No route supports DELETE, and there is no update route
for grants, shares or activity.

---

## 4. Endpoint detail

### 4.1 `GET /client-portal/users` — `list_portal_users`

Query parameters: `q` (string; `ILIKE %q%` on `email`, `full_name`, `client_reference_id`),
`status` (string; compared upper-cased to `status`), `role` (string; compared upper-cased to `role`).
Ordered by `full_name`. No pagination or limit. Response `200 list[ClientPortalUserRead]`.

### 4.2 `POST /client-portal/users` — `create_portal_user`

Request body `ClientPortalUserCreate`:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `email` | `Email` (str, trimmed, lower-cased, max 320, pattern `^[^@\s]+@[^@\s]+\.[^@\s]+$`) | yes | stored lower-cased; column is `String(240)` |
| `full_name` | str 2–240 | yes | |
| `phone` | str ≤ 40 | no | |
| `role` | str ≤ 40 | no, default `CLIENT_USER` | upper-cased, **not validated** |
| `status` | str ≤ 40 | no, default `INVITED` | upper-cased, **not validated** |
| `client_reference_type` | str ≤ 80 | no | |
| `client_reference_id` | str ≤ 180 | no | |
| `invited_at`, `activated_at`, `last_login_at` | datetime | no | caller-supplied |
| `notes` | str | no | |

Behaviour: inserts the row, `flush()`; on `IntegrityError` rolls back and raises 409
`Portal user email already exists`; then inserts `ClientPortalActivity(activity_type="PORTAL_USER_CREATED",
related_reference_type="PORTAL_USER", related_reference_id=<id>)` and commits.
Response `201 ClientPortalUserRead` (= create fields + `id`, `created_at`).
Errors: 403, 409, 422.

### 4.3 `GET /client-portal/users/{portal_user_id}` — `get_portal_user`

Path `portal_user_id: UUID`. Response `200 ClientPortalUserRead`; 404 `Portal user not found` when the
id is missing or belongs to another tenant; 422 when not a UUID.

### 4.4 `PATCH /client-portal/users/{portal_user_id}` — `update_portal_user`

Request body `ClientPortalUserUpdate` (all optional): `full_name` (2–240), `phone`, `role`, `status`,
`client_reference_type`, `client_reference_id`, `activated_at`, `last_login_at`, `notes`. `email` and
`invited_at` cannot be changed. Uses `model_dump(exclude_unset=True)`; `role` / `status` are upper-cased
when present; every other field is set as given (including explicit `null`). Response `200`. Errors: 403, 404, 422.

### 4.5 `GET /client-portal/users/{portal_user_id}/entities` — `list_entity_access`

Resolves the portal user in the tenant (404 otherwise), returns grants ordered by `created_at` ascending.
Response `200 list[ClientPortalEntityAccessRead]`: `id`, `portal_user_id`, `entity_id`, `can_view_filings`,
`can_view_compliance`, `can_view_documents`, `can_view_billing`, `can_message`, `module_access_json`, `notes`.

### 4.6 `POST /client-portal/users/{portal_user_id}/entities` — `create_entity_access`

Body `ClientPortalEntityAccessCreate`: `entity_id` (UUID, required), the five booleans (defaults
true / true / true / false / true), `module_access_json` (str), `notes` (str).
Checks: 403 unless admin; 404 unknown portal user; 400 `Invalid entity` unless an `Entity` with that id
exists in `context.tenant.id`; 409 `Entity access already exists for portal user` on the unique constraint.
Response `201 ClientPortalEntityAccessRead`.

### 4.7 `GET /client-portal/users/{portal_user_id}/documents` — `list_shared_documents`

Returns shares ordered by `created_at` descending. Response `200 list[ClientPortalDocumentShareRead]`.
Inactive and expired shares are returned too; nothing filters on `active` / `expires_at`.

### 4.8 `POST /client-portal/users/{portal_user_id}/documents` — `share_document`

Body `ClientPortalDocumentShareCreate`: `entity_id` (UUID, optional), `document_reference` (str 1–180,
required), `document_name` (str 1–300, required), `document_type` (≤ 100), `source_reference_type` (≤ 80),
`source_reference_id` (≤ 180), `shared_at`, `expires_at` (datetime), `downloadable` (default true),
`active` (default true), `notes`. Checks: 403, 404, and 400 `Invalid entity` when `entity_id` is given and
not in the tenant. `document_reference` is **not** checked against `documents`. Response `201`.

### 4.9 `GET /client-portal/users/{portal_user_id}/activity` — `list_activity`

Returns rows ordered by `created_at` descending. Response `200 list[ClientPortalActivityRead]`:
`id`, `portal_user_id`, `activity_type`, `activity_at`, `related_reference_type`, `related_reference_id`,
`ip_reference`, `user_agent_reference`, `notes`, `created_at`.

### 4.10 `POST /client-portal/users/{portal_user_id}/activity` — `create_activity`

Body `ClientPortalActivityCreate`: `activity_type` (str ≤ 80, required, upper-cased), `activity_at`,
`related_reference_type` (≤ 80), `related_reference_id` (≤ 180), `ip_reference` (≤ 120),
`user_agent_reference` (≤ 240), `notes`. Checks: 403, 404. Response `201`. Any `activity_type` is accepted.

---

## 5. Error behaviour as built

Handlers raise `HTTPException`; `backend/app/core/exceptions.py` renders every error as

```json
{
  "detail": "Entity access already exists for portal user",
  "error": {
    "code": "conflict",
    "message": "Entity access already exists for portal user",
    "request_id": "7a1d0c2e-…"
  }
}
```

Codes used by this module: `bad_request` (400), `unauthorized` (401, missing / invalid token),
`forbidden` (403), `not_found` (404), `conflict` (409), `validation_error` (422, `detail` is a list of
`{type, loc, msg}`). `request_id` comes from `X-Request-ID` (`backend/app/core/middleware.py`).

---

## 6. Example

```http
POST /api/v1/client-portal/users/0b4e4a4c-9d2a-4f0e-9c0e-2f0a9b1d7c11/entities
Authorization: Bearer <staff access token>
X-Tenant-ID: 3f6c9e0a-1b2c-4d5e-8f90-a1b2c3d4e5f6
Content-Type: application/json

{
  "entity_id": "9e2b1a7d-3c4f-4e5a-b6c7-d8e9f0a1b2c3",
  "can_view_filings": true,
  "can_view_compliance": true,
  "can_view_documents": true,
  "can_view_billing": false,
  "can_message": true,
  "notes": "Primary company of the client"
}
```

```json
HTTP/1.1 201 Created
{
  "id": "c1d2e3f4-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
  "portal_user_id": "0b4e4a4c-9d2a-4f0e-9c0e-2f0a9b1d7c11",
  "entity_id": "9e2b1a7d-3c4f-4e5a-b6c7-d8e9f0a1b2c3",
  "can_view_filings": true,
  "can_view_compliance": true,
  "can_view_documents": true,
  "can_view_billing": false,
  "can_message": true,
  "module_access_json": null,
  "notes": "Primary company of the client"
}
```

---

## 7. Planned endpoints (not implemented)

| Method | Path | Purpose | Notes |
| --- | --- | --- | --- |
| POST | `/client-portal/auth/accept-invitation` | Exchange an invitation token for a credential; `INVITED → ACTIVE`, set `activated_at` | needs token and credential columns |
| POST | `/client-portal/auth/login`, `/refresh`, `/logout` | Portal session with a distinct token type; set `last_login_at`; write `LOGIN` activity with IP / UA | must be rejected by staff `get_current_user` |
| GET | `/client-portal/me` | Portal user profile | portal session |
| GET | `/client-portal/me/entities` | Entities with at least one grant | filtered by `client_portal_entity_access` |
| GET | `/client-portal/me/entities/{entity_id}/compliance` | Compliance items from PR-014 / PR-015 | requires `can_view_compliance` |
| GET | `/client-portal/me/entities/{entity_id}/filings` | Filing register rows from PR-021 | requires `can_view_filings` |
| GET | `/client-portal/me/documents` | Active, unexpired shares | requires `can_view_documents` |
| GET | `/client-portal/me/documents/{share_id}/download` | Stream the pinned document version | requires `downloadable`; write `DOWNLOAD` activity |
| POST | `/client-portal/me/requests/{request_id}/upload` | Upload against a PR-013 document request | evidence immutability |
| POST | `/client-portal/me/drafts/{draft_id}/approve` | Client approval feeding maker-checker | PR-016 / PR-017 |
| PATCH / DELETE | `/client-portal/users/{id}/entities/{grant_id}`, `/documents/{share_id}` | Edit or revoke grants and shares | staff admin |
| GET | paginated variants of routes 1, 5, 7, 9 | `limit` / `offset` | PR-057 findings |

Paths are proposals for discussion; none exist in `App.tsx`, `clientPortal.ts` or the router.

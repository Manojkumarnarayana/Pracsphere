# PR-023-dsc — API.md

## 1. Purpose

This document is the API contract of the DSC module as declared in `backend/app/api/v1/dsc.py` on 2026-10-03,
followed by the endpoints the target specification still requires. Field names and types are taken from
`backend/app/schemas/dsc.py`. Nothing here was exercised against a running server.

---

## 2. Base Path and Headers

| Item | Value |
| --- | --- |
| Base path | `/api/v1` (`settings.api_prefix`, applied in `backend/app/api/router.py`) |
| Tag | `dsc` |
| `Authorization` | `Bearer <access token>` — required on every route (`get_current_user`) |
| `X-Tenant-ID` | Tenant UUID — required on every route (`get_tenant_context`) |
| Content type | `application/json` |

Interactive documentation (`/docs`, `/redoc`, `/openapi.json`) is served only in local environments.

---

## 3. Endpoint Summary

Listed in router order. "Member" means any authenticated member of the tenant (or a superuser). "Admin" means
`membership_role` in `owner`, `admin`, `superuser`.

| Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/dsc` | List certificates | Member | Built |
| POST | `/api/v1/dsc` | Create a certificate record | Admin | Built |
| GET | `/api/v1/dsc/entity-links` | List every certificate–entity link of the tenant | Member | Built |
| GET | `/api/v1/dsc/usage` | List usage records across certificates | Member | Built |
| POST | `/api/v1/dsc/{dsc_id}/usage` | Append a usage record | Admin | Built |
| GET | `/api/v1/dsc/{dsc_id}` | Read one certificate | Member | Built |
| PATCH | `/api/v1/dsc/{dsc_id}` | Update permitted fields | Admin | Built |
| GET | `/api/v1/dsc/{dsc_id}/entities` | List links of one certificate | Member | Built |
| POST | `/api/v1/dsc/{dsc_id}/entities` | Link a certificate to an entity | Admin | Built |
| GET | `/api/v1/dsc/{dsc_id}/history` | List history of one certificate | Member | Built |
| POST | `/api/v1/dsc/{dsc_id}/history` | Append a manual history row | Admin | Built |

The frontend client `frontend/src/api/dsc.ts` wraps ten of these (all but `POST /dsc/{dsc_id}/history`). The pages
call eight: every `GET` route, `POST /dsc` (Add DSC) and `POST /dsc/{dsc_id}/entities` (Assign Entity). No page calls
`PATCH /dsc/{dsc_id}` or `POST /dsc/{dsc_id}/usage` (see [FRONTEND.md](FRONTEND.md) section 3).

---

## 4. Endpoint Detail

### 4.1 `GET /api/v1/dsc`

| Query parameter | Type | Behaviour |
| --- | --- | --- |
| `q` | string | Trimmed; case-insensitive substring match on `holder_name`, `certificate_serial_number`, `din`, `pan`, `provider_name` |
| `status` | string | Upper-cased; exact match on `status` |
| `holder_type` | string | Upper-cased; exact match on `holder_type` |

Response `200`: `DscRead[]`, ordered by `valid_to` ascending with nulls last. No pagination.

### 4.2 `POST /api/v1/dsc`

Request body `DscCreate`:

| Field | Type | Required | Constraint |
| --- | --- | --- | --- |
| `holder_name` | string | Yes | 2–240 characters |
| `holder_type` | string | Yes | ≤ 60; stored upper-case |
| `din`, `pan` | string or null | No | ≤ 20 each |
| `holder_reference_type` | string or null | No | ≤ 80 |
| `holder_reference_id` | string or null | No | ≤ 120 |
| `certificate_serial_number` | string | Yes | 2–180 |
| `certificate_type`, `certificate_class` | string or null | No | ≤ 80; stored upper-case |
| `certifying_authority`, `provider_name` | string or null | No | ≤ 180 |
| `token_name`, `token_serial_number`, `device_reference` | string or null | No | ≤ 180 |
| `custodian_name`, `storage_location` | string or null | No | ≤ 180 |
| `issued_on`, `valid_from`, `valid_to` | date or null | No | ISO `YYYY-MM-DD` |
| `status` | string | No | default `ACTIVE`; ≤ 40; stored upper-case |
| `renewal_status` | string | No | default `NOT_DUE`; ≤ 40; stored upper-case |
| `renewal_reference` | string or null | No | ≤ 160 |
| `notes` | string or null | No | |

Response `201`: `DscRead` (all `DscCreate` fields plus `id`). Side effect: one `dsc_history` row `DSC_CREATED`.
The body has no field for a private key, PIN or password; unknown fields are ignored.

### 4.3 `GET /api/v1/dsc/entity-links`

No parameters. Response `200`: `DscEntityLinkRead[]` for the whole tenant, ordered by `created_at` ascending.

### 4.4 `GET /api/v1/dsc/usage`

| Query parameter | Type | Behaviour |
| --- | --- | --- |
| `q` | string | Substring match on `srn`, `used_by_name`, `device_reference`, `audit_reference`, `purpose` |
| `dsc_id` | UUID | Exact |
| `entity_id` | UUID | Exact |
| `form_code` | string | Upper-cased; exact |
| `result` | string | Upper-cased; exact |
| `date_from` | date | `used_at` ≥ start of that day (UTC) |
| `date_to` | date | `used_at` ≤ end of that day (UTC) |

Response `200`: `DscUsageRead[]`, newest `used_at` first. No pagination.

### 4.5 `POST /api/v1/dsc/{dsc_id}/usage`

Request body `DscUsageCreate`:

| Field | Type | Required | Constraint |
| --- | --- | --- | --- |
| `purpose` | string | Yes | 2–120 |
| `entity_id`, `filing_id` | UUID or null | No | must belong to the tenant when given |
| `used_at` | datetime or null | No | defaults to current UTC time |
| `form_code` | string or null | No | ≤ 80; stored upper-case |
| `srn` | string or null | No | ≤ 80 |
| `action_type` | string or null | No | ≤ 120 |
| `result` | string | No | default `SUCCESSFUL`; ≤ 40; stored upper-case |
| `failure_reason` | string or null | No | |
| `used_by_name` | string or null | No | ≤ 240; defaults to the caller's `full_name` |
| `device_reference` | string or null | No | ≤ 180 |
| `audit_reference` | string or null | No | ≤ 120 |
| `notes` | string or null | No | |

Response `201`: `DscUsageRead` (request fields plus `id`, `dsc_id`, `used_at`, `used_by_user_id`).
Side effect: one `dsc_history` row `DSC_USED`. Usage records have no update or delete route.

### 4.6 `GET /api/v1/dsc/{dsc_id}`

Response `200`: `DscRead`.

### 4.7 `PATCH /api/v1/dsc/{dsc_id}`

Request body `DscUpdate` — every field optional: `certificate_type`, `certificate_class`, `certifying_authority`,
`provider_name`, `token_name`, `token_serial_number`, `device_reference`, `custodian_name`, `storage_location`,
`valid_to`, `status`, `renewal_status`, `renewal_reference`, `notes`. Only fields present in the body are applied.
`holder_name`, `holder_type`, `din`, `pan`, `certificate_serial_number`, `issued_on` and `valid_from` cannot be
changed through the API.

Response `200`: `DscRead`. Side effects: `RENEWAL_UPDATED` history when `valid_to` or `renewal_status` changed;
`STATUS_CHANGED` history when `status` changed.

### 4.8 `GET` / `POST /api/v1/dsc/{dsc_id}/entities`

`POST` body `DscEntityLinkCreate`: `entity_id` (UUID, required), `signatory_role` (string ≤ 100, optional),
`status` (default `ACTIVE`, stored upper-case). Response `201`: `DscEntityLinkRead` (`id`, `dsc_id`, `entity_id`,
`signatory_role`, `status`). `GET` returns the links of the certificate, newest first.

### 4.9 `GET` / `POST /api/v1/dsc/{dsc_id}/history`

`POST` body `DscHistoryCreate`: `event_type` (string ≤ 80, required, stored upper-case), `from_status`,
`to_status` (≤ 40, stored upper-case), `event_at` (datetime), `related_reference_type` (≤ 80),
`related_reference_id` (≤ 120), `notes`. Response `201`: `DscHistoryRead` (adds `id`, `dsc_id`). `GET` returns
history newest first by `created_at`; `created_at` itself is not in the response.

---

## 5. Status Codes and Error Behaviour as Built

| Code | When | `detail` |
| --- | --- | --- |
| `200` / `201` | Success | — |
| `400` | Missing or malformed `X-Tenant-ID` | `X-Tenant-ID header is required` / `Invalid tenant ID` |
| `400` | `entity_id` or `filing_id` not found in the tenant | `Invalid entity` / `Invalid filing` |
| `401` | Missing, malformed or invalid bearer token; inactive user | `Authentication required` / `Invalid access token` / `Invalid user` |
| `403` | Caller is not a member of the tenant | `Tenant access denied` |
| `403` | Mutation by a non-admin member | `DSC administration permission required` |
| `404` | Unknown or inactive tenant | `Tenant not found` |
| `404` | Certificate not found in the tenant (including another tenant's ID) | `DSC not found` |
| `422` | Body, query or path validation failure (for example a non-UUID `dsc_id`) | list of `{type, loc, msg}` |

On mutations the role check runs before the certificate lookup, so a non-admin receives `403` even for an unknown
ID. Every error body keeps `detail` and adds the envelope from `backend/app/core/exceptions.py`:

```json
{
  "detail": "DSC not found",
  "error": {
    "code": "not_found",
    "message": "DSC not found",
    "request_id": "<X-Request-ID>"
  }
}
```

No route returns `409`: duplicate serial numbers and duplicate links are accepted.

---

## 6. Examples

Create a certificate record (values are illustrative):

```http
POST /api/v1/dsc HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 6f1c2f0a-0000-4000-8000-000000000001
Content-Type: application/json

{
  "holder_name": "Test Director",
  "holder_type": "director",
  "din": "00000001",
  "certificate_serial_number": "SERIAL-001",
  "certificate_class": "class 3",
  "certifying_authority": "Example CA",
  "token_name": "Token A",
  "custodian_name": "Office Manager",
  "storage_location": "Safe 2",
  "valid_from": "2025-04-01",
  "valid_to": "2027-03-31"
}
```

```json
{
  "holder_name": "Test Director",
  "holder_type": "DIRECTOR",
  "din": "00000001",
  "pan": null,
  "holder_reference_type": null,
  "holder_reference_id": null,
  "certificate_serial_number": "SERIAL-001",
  "certificate_type": null,
  "certificate_class": "CLASS 3",
  "certifying_authority": "Example CA",
  "provider_name": null,
  "token_name": "Token A",
  "token_serial_number": null,
  "device_reference": null,
  "custodian_name": "Office Manager",
  "storage_location": "Safe 2",
  "issued_on": null,
  "valid_from": "2025-04-01",
  "valid_to": "2027-03-31",
  "status": "ACTIVE",
  "renewal_status": "NOT_DUE",
  "renewal_reference": null,
  "notes": null,
  "id": "0b9d5c1e-0000-4000-8000-0000000000aa"
}
```

Record a usage:

```http
POST /api/v1/dsc/0b9d5c1e-0000-4000-8000-0000000000aa/usage HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 6f1c2f0a-0000-4000-8000-000000000001
Content-Type: application/json

{ "purpose": "Form Submission", "form_code": "mgt-7", "result": "failed", "failure_reason": "Token not detected" }
```

The stored row has `form_code = "MGT-7"`, `result = "FAILED"`, `used_at` set to the server's current UTC time and
`used_by_user_id` set to the caller.

---

## 7. Planned Endpoints

None of the following exists. Names are proposals.

| Method | Path | Purpose | Status |
| --- | --- | --- | --- |
| GET | `/api/v1/dsc/summary` | Counts for the dashboard cards (total, active, expiring soon, expired, not associated) and expiry distribution | Planned |
| GET | `/api/v1/dsc?expiring_within_days=&entity_id=&custodian=&limit=&offset=` | Expiry-window, entity and custodian filters; pagination | Planned |
| PATCH | `/api/v1/dsc/{dsc_id}/entities/{link_id}` | End or change an assignment | Planned |
| POST | `/api/v1/dsc/{dsc_id}/renewal-reminders` | Trigger a renewal reminder through PR-015 | Planned |
| POST | `/api/v1/dsc/{dsc_id}/custody` | Record a custody hand-over | Planned |
| GET | `/api/v1/dsc/usage/export` | Export usage history | Planned |

Related conventions: [docs/api/conventions.md](../../docs/api/conventions.md),
[docs/api/errors.md](../../docs/api/errors.md), [docs/api/pagination.md](../../docs/api/pagination.md).

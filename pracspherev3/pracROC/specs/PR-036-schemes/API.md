# PR-036-schemes — API.md

## 1. Purpose

This document describes the schemes API as declared in `backend/app/api/v1/schemes.py` and
`backend/app/schemas/schemes.py` on 2026-10-03, and lists the endpoints the target state still needs. It was
produced by reading the source; no request was sent.

---

## 2. Base Path and Headers

Base path: `/api/v1` (`settings.api_prefix`). The router is included in `backend/app/api/router.py` line 126
as `schemes_router`; its OpenAPI tag is `schemes`.

| Header | Required | Notes |
| --- | --- | --- |
| `Authorization: Bearer <access token>` | yes | resolved by `get_current_user` in `backend/app/api/deps.py` |
| `X-Tenant-ID: <tenant uuid>` | yes | resolved by `get_tenant_context` in `backend/app/core/tenancy.py`; 400 when missing or not a UUID, 404 unknown / inactive tenant, 403 non-member |
| `Content-Type: application/json` | on `POST` / `PATCH` | |
| `X-Request-ID` | optional | echoed and placed in error bodies by `RequestContextMiddleware` |

The frontend client (`frontend/src/api/client.ts`) adds both headers from `authStore` / `tenantStore`.

---

## 3. Endpoint Summary

Every route declared in the router, in router order.

| # | Method | Path | Handler | Purpose | Authorization as built | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | GET | `/api/v1/schemes` | `list_schemes` | List the tenant's schemes with filters | tenant member | Built |
| 2 | POST | `/api/v1/schemes` | `create_scheme` | Create a scheme and its first history row | `owner` / `admin` / `superuser` | Built |
| 3 | GET | `/api/v1/schemes/{scheme_id}` | `get_scheme` | Read one scheme | tenant member | Built |
| 4 | PATCH | `/api/v1/schemes/{scheme_id}` | `update_scheme` | Update references, dates, relief fields, stage, status, notes | `owner` / `admin` / `superuser` | Built |
| 5 | GET | `/api/v1/schemes/{scheme_id}/entities` | `list_scheme_entities` | List entities linked to one scheme | tenant member | Built |
| 6 | POST | `/api/v1/schemes/{scheme_id}/entities` | `create_scheme_entity` | Link a managed or external entity with a role | `owner` / `admin` / `superuser` | Built |
| 7 | GET | `/api/v1/scheme-entities` | `list_all_scheme_entities` | Tenant-wide scheme-entity register with filters | tenant member | Built |
| 8 | PATCH | `/api/v1/scheme-entities/{scheme_entity_id}` | `update_scheme_entity` | Update a scheme entity | `owner` / `admin` / `superuser` | Built |
| 9 | GET | `/api/v1/schemes/{scheme_id}/milestones` | `list_scheme_milestones` | List milestones of one scheme | tenant member | Built |
| 10 | POST | `/api/v1/schemes/{scheme_id}/milestones` | `create_scheme_milestone` | Add a milestone | `owner` / `admin` / `superuser` | Built |
| 11 | PATCH | `/api/v1/scheme-milestones/{milestone_id}` | `update_scheme_milestone` | Update a milestone | `owner` / `admin` / `superuser` | Built |
| 12 | GET | `/api/v1/schemes/{scheme_id}/history` | `list_scheme_history` | List history of one scheme | tenant member | Built |
| 13 | POST | `/api/v1/schemes/{scheme_id}/history` | `create_scheme_history` | Append a manual history row | `owner` / `admin` / `superuser` | Built |

There is no `DELETE` route and no pagination on any list. The original stub listed 12 routes; route 7 was
added after the batch generator ran.

---

## 4. Endpoint Detail

### 4.1 `GET /api/v1/schemes` — `list_schemes`

| Query parameter | Type | Notes |
| --- | --- | --- |
| `q` | string, optional | `ILIKE %q%` on `title`, `application_number`, `petition_number`, `order_reference`, `filing_reference` |
| `scheme_type` | string, optional | upper-cased, exact match |
| `stage` | string, optional | upper-cased, exact match |
| `status` | string, optional | alias of `scheme_status`; upper-cased, exact match |
| `primary_entity_id` | UUID, optional | exact match |

Response 200: `list[SchemeRead]`, ordered by `created_at` descending, unbounded. No filter exists on
`valid_until`, `eligible_entity_types` or `applicable_forms`.

### 4.2 `POST /api/v1/schemes` — `create_scheme`

Request body `SchemeCreate`:

| Field | Type | Rule |
| --- | --- | --- |
| `scheme_type` | string | required, 2–80 chars, stored upper-cased |
| `title` | string | required, 2–320 chars |
| `primary_entity_id` | UUID or null | must belong to the tenant (`validate_entity`) |
| `authority` | string ≤ 120 or null | stored upper-cased |
| `jurisdiction` | string ≤ 180 or null | |
| `application_number`, `petition_number` | string ≤ 160 or null | |
| `order_reference`, `filing_reference`, `document_reference` | string ≤ 180 or null | |
| `appointed_date`, `order_date`, `effective_date`, `valid_from`, `valid_until` | date or null | no ordering check |
| `eligible_entity_types`, `applicable_forms`, `fee_benefit` | string ≤ 240 or null | free text |
| `potential_saving_amount` | decimal ≥ 0 or null | `NUMERIC(14,2)` |
| `stage` | string ≤ 80 | default `DRAFTING`, upper-cased |
| `status` | string ≤ 40 | default `DRAFT`, upper-cased |
| `consideration_summary`, `notes` | text or null | |

Side effect: one `scheme_history` row (`event_type = SCHEME_CREATED`, `to_status = <status>`), committed with
the scheme. Response 201 `SchemeRead`. Errors: 400 `Invalid entity`, 403, 422.

### 4.3 `GET /api/v1/schemes/{scheme_id}` — `get_scheme`

Response 200 `SchemeRead`; 404 `Scheme not found` when the id does not exist in the caller's tenant.

### 4.4 `PATCH /api/v1/schemes/{scheme_id}` — `update_scheme`

Request body `SchemeUpdate`: the same optional fields as `SchemeCreate` except `scheme_type`, `title` and
`primary_entity_id`, which cannot be changed. Only fields present in the body are applied
(`model_dump(exclude_unset=True)`); `authority`, `stage`, `status` are upper-cased. When `status` differs
from the stored value a `STATUS_CHANGED` history row (`from_status`, `to_status`) is appended. Stage changes
and relief-field changes write no history. Response 200 `SchemeRead`; 403, 404, 422.

### 4.5 `GET /api/v1/schemes/{scheme_id}/entities` — `list_scheme_entities`

Checks the scheme exists in the tenant (404 otherwise). Response 200 `list[SchemeEntityRead]` ordered by
`created_at` ascending, unbounded.

### 4.6 `POST /api/v1/schemes/{scheme_id}/entities` — `create_scheme_entity`

Request body `SchemeEntityCreate`:

| Field | Type | Rule |
| --- | --- | --- |
| `entity_role` | string | required, 2–80 chars, upper-cased |
| `entity_id` | UUID or null | must belong to the tenant (400 `Invalid entity`) |
| `external_entity_name` | string ≤ 280 or null | required when `entity_id` is null (422 `Either entity_id or external_entity_name is required`) |
| `registration_reference` | string ≤ 120 or null | |
| `jurisdiction` | string ≤ 180 or null | |
| `status` | string ≤ 40 | default `ACTIVE`, upper-cased |
| `notes` | text or null | |

Response 201 `SchemeEntityRead` (adds `id`, `scheme_id`). No duplicate check.

### 4.7 `GET /api/v1/scheme-entities` — `list_all_scheme_entities`

| Query parameter | Type | Notes |
| --- | --- | --- |
| `scheme_id` | UUID, optional | exact match |
| `entity_id` | UUID, optional | exact match |
| `entity_role` | string, optional | upper-cased, exact match (e.g. `eligible` → `ELIGIBLE`) |

Response 200 `list[SchemeEntityRead]` for the whole tenant, ordered by `created_at`, unbounded. This is the
register behind "View Eligible Entities" and "impacted companies" in the master plan; it is covered by
`test_documents_slice_listings.py::test_scheme_entity_register_is_scoped_and_filterable`.

### 4.8 `PATCH /api/v1/scheme-entities/{scheme_entity_id}` — `update_scheme_entity`

Request body `SchemeEntityUpdate`: `entity_role`, `external_entity_name`, `registration_reference`,
`jurisdiction`, `status`, `notes` (all optional; `entity_role` and `status` upper-cased). `entity_id` cannot
be changed. Lookup filters `tenant_id`; 404 `Scheme entity not found`. Response 200 `SchemeEntityRead`.

### 4.9 `GET /api/v1/schemes/{scheme_id}/milestones` — `list_scheme_milestones`

404 when the scheme is not in the tenant. Response 200 `list[SchemeMilestoneRead]` ordered by
`sort_order`, then `created_at`.

### 4.10 `POST /api/v1/schemes/{scheme_id}/milestones` — `create_scheme_milestone`

Request body `SchemeMilestoneCreate`: `code` (required, 2–100, upper-cased), `title` (required, 2–260),
`stage` (≤ 80, upper-cased), `due_date`, `completed_date`, `sort_order` (int, default 0), `required`
(default true), `completed` (default false), `status` (≤ 40, default `PENDING`, upper-cased),
`document_reference`, `external_reference` (≤ 180), `notes`. Response 201 `SchemeMilestoneRead`.
No uniqueness of `code` per scheme.

### 4.11 `PATCH /api/v1/scheme-milestones/{milestone_id}` — `update_scheme_milestone`

Request body `SchemeMilestoneUpdate`: `stage`, `due_date`, `completed_date`, `completed`, `status`,
`document_reference`, `external_reference`, `notes`. `code`, `title`, `sort_order`, `required` cannot be
changed. Setting `completed` does not set `completed_date` or `status`. 404 `Scheme milestone not found`.
Response 200 `SchemeMilestoneRead`.

### 4.12 `GET /api/v1/schemes/{scheme_id}/history` — `list_scheme_history`

404 when the scheme is not in the tenant. Response 200 `list[SchemeHistoryRead]` ordered by `created_at`
descending.

### 4.13 `POST /api/v1/schemes/{scheme_id}/history` — `create_scheme_history`

Request body `SchemeHistoryCreate`: `event_type` (required, ≤ 80, upper-cased), `from_status`, `to_status`
(≤ 40, upper-cased), `event_at` (datetime), `related_reference_type` (≤ 80), `related_reference_id`
(≤ 180), `notes`. The row does not change the scheme's `status`. No actor is recorded. Response 201
`SchemeHistoryRead`.

---

## 5. Response Models

- `SchemeRead` = every `SchemeCreate` field plus `id`. It does not expose `tenant_id`, `created_at` or
  `updated_at`, so the frontend cannot sort or display creation time.
- `SchemeEntityRead`, `SchemeMilestoneRead`, `SchemeHistoryRead` = their `*Create` fields plus `id` and
  `scheme_id`.
- Dates serialise as `YYYY-MM-DD`; `event_at` as ISO 8601 with offset; `potential_saving_amount` as a
  decimal string.

---

## 6. Error Behaviour as Built

`backend/app/core/exceptions.py` renders every `HTTPException` and validation error as:

```json
{
  "detail": "Scheme not found",
  "error": {"code": "not_found", "message": "Scheme not found", "request_id": "6b1f…"}
}
```

| Status | Raised by | `detail` |
| --- | --- | --- |
| 400 | `get_tenant_context` | `X-Tenant-ID header is required` / `Invalid tenant ID` |
| 400 | `validate_entity` | `Invalid entity` |
| 401 | `get_current_user` | missing / invalid token |
| 403 | `get_tenant_context` | `Tenant access denied` |
| 403 | `require_admin` | `Scheme administration permission required` |
| 404 | `get_tenant_context` | `Tenant not found` |
| 404 | handlers | `Scheme not found`, `Scheme entity not found`, `Scheme milestone not found` |
| 422 | Pydantic | field constraints; `Either entity_id or external_entity_name is required` |

---

## 7. Example

Create a relief scheme and link an eligible entity (illustrative values, not a real MCA scheme):

```http
POST /api/v1/schemes HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7f1c6a2e-4b1d-4d8c-9f0a-2c3e5d7b9a11
Content-Type: application/json

{
  "scheme_type": "fee_waiver",
  "title": "Illustrative additional-fee waiver window FY 2026-27",
  "authority": "mca",
  "valid_from": "2026-04-01",
  "valid_until": "2026-09-30",
  "eligible_entity_types": "COMPANY,LLP",
  "applicable_forms": "AOC-4,MGT-7,DIR-12",
  "fee_benefit": "Additional fee waived; normal fee payable",
  "potential_saving_amount": "25000.00",
  "status": "active"
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "id": "0e4d1f2a-…",
  "primary_entity_id": null,
  "scheme_type": "FEE_WAIVER",
  "title": "Illustrative additional-fee waiver window FY 2026-27",
  "authority": "MCA",
  "jurisdiction": null,
  "application_number": null, "petition_number": null,
  "order_reference": null, "filing_reference": null,
  "appointed_date": null, "order_date": null, "effective_date": null,
  "valid_from": "2026-04-01", "valid_until": "2026-09-30",
  "eligible_entity_types": "COMPANY,LLP",
  "applicable_forms": "AOC-4,MGT-7,DIR-12",
  "fee_benefit": "Additional fee waived; normal fee payable",
  "potential_saving_amount": "25000.00",
  "stage": "DRAFTING", "status": "ACTIVE",
  "consideration_summary": null, "document_reference": null, "notes": null
}
```

```http
POST /api/v1/schemes/0e4d1f2a-…/entities HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7f1c6a2e-4b1d-4d8c-9f0a-2c3e5d7b9a11
Content-Type: application/json

{"entity_id": "3a9b…", "entity_role": "eligible", "notes": "AOC-4 FY 2024-25 overdue"}
```

The response carries `entity_role = "ELIGIBLE"`, `status = "ACTIVE"`. `GET /api/v1/scheme-entities?entity_role=ELIGIBLE`
then lists every eligible link in the tenant.

---

## 8. Planned Endpoints

| Method | Path | Purpose | Status |
| --- | --- | --- | --- |
| GET | `/api/v1/schemes/summary` | Active schemes, eligible-entity count, closing-soon count, potential savings for the dashboard cards | Planned |
| POST | `/api/v1/schemes/{scheme_id}/evaluate-eligibility` | Compare entities and pending filings with the scheme; return proposals, write `ELIGIBLE` rows only on confirmation | Planned |
| GET | `/api/v1/schemes/{scheme_id}/eligible-entities` | Eligible entities with entity names, forms covered and estimated saving | Planned |
| POST | `/api/v1/schemes/{scheme_id}/tasks` | "Create Filing Task" in PR-016 `work_tasks` referencing the scheme | Planned |
| GET | `/api/v1/schemes?closing_before=&entity_type=&form=` | Mock filters Closing Date / Entity Type / Form | Planned |
| all lists | `?limit=&offset=` | Bounded pagination | Planned |
| DELETE | — | Not planned; schemes are closed by status, history must be retained | — |

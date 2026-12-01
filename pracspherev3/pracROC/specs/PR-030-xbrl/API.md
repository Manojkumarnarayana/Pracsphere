# PR-030-xbrl — API.md

## 1. Purpose

This document describes the HTTP API of the XBRL module as declared in `backend/app/api/v1/xbrl.py`, with request and response shapes taken from `backend/app/schemas/xbrl.py`. It lists every route in router order, records the status codes each handler raises, and names the endpoints the target specification still needs. No request was sent in this review.

---

## 2. Base path and headers

The router is included in `backend/app/api/router.py` with prefix `settings.api_prefix` (`/api/v1`) and tag `xbrl`.

| Header | Required | Notes |
|---|---|---|
| `Authorization: Bearer <access token>` | Yes | Resolved by `get_current_user`; missing or invalid token → 401 |
| `X-Tenant-ID: <tenant uuid>` | Yes | Resolved by `get_tenant_context`; missing or malformed → 400, unknown or inactive tenant → 404, caller not a member (and not a superuser) → 403 |
| `Content-Type: application/json` | On `POST` / `PATCH` | |

Authorization as built: every `GET` needs tenant membership only. Every `POST` and `PATCH` calls the local `require_admin(context)`, which allows `membership_role` in `{owner, admin, superuser}` and otherwise raises 403 `XBRL administration permission required`.

---

## 3. Endpoint summary

| # | Method | Path | Purpose | Authorization (as built) | Status |
|---|---|---|---|---|---|
| 1 | GET | `/api/v1/xbrl` | List workspaces | Tenant member | Built |
| 2 | POST | `/api/v1/xbrl` | Create a workspace | owner / admin / superuser | Built |
| 3 | GET | `/api/v1/xbrl/validation-runs` | List validation runs across the tenant | Tenant member | Built |
| 4 | GET | `/api/v1/xbrl/{workspace_id}` | Read a workspace | Tenant member | Built |
| 5 | PATCH | `/api/v1/xbrl/{workspace_id}` | Update a workspace | owner / admin / superuser | Built |
| 6 | GET | `/api/v1/xbrl/{workspace_id}/facts` | List fact mappings | Tenant member | Built |
| 7 | POST | `/api/v1/xbrl/{workspace_id}/facts` | Create a fact mapping | owner / admin / superuser | Built |
| 8 | PATCH | `/api/v1/xbrl/facts/{fact_id}` | Update, accept or clear a fact mapping | owner / admin / superuser | Built |
| 9 | GET | `/api/v1/xbrl/{workspace_id}/validation` | Latest validation run with findings | Tenant member | Built |
| 10 | POST | `/api/v1/xbrl/{workspace_id}/validate` | Run validation and store the result | owner / admin / superuser | Built |
| 11 | GET | `/api/v1/xbrl/{workspace_id}/history` | List history | Tenant member | Built |
| 12 | POST | `/api/v1/xbrl/{workspace_id}/history` | Append a manual history event | owner / admin / superuser | Built |

`/xbrl/validation-runs` is declared before `/xbrl/{workspace_id}`, so the literal segment is matched first. There are no `DELETE` routes.

---

## 4. Endpoint detail

Common errors on every route: 401, 400 / 404 / 403 from tenant resolution, 422 for a malformed UUID path parameter or body.

### 4.1 `GET /api/v1/xbrl`

Query parameters: `entity_id` (UUID, optional), `financial_year_id` (UUID, optional), `status` (string, optional; compared upper-cased with `workspace_status`).
Response 200: `XbrlWorkspaceRead[]`, ordered by `created_at` descending. No pagination.

### 4.2 `POST /api/v1/xbrl`

Body `XbrlWorkspaceCreate`:

| Field | Type | Default | Constraint |
|---|---|---|---|
| `entity_id` | UUID | required | Must exist in the tenant |
| `financial_year_id` | UUID | required | Must exist in the tenant and belong to `entity_id` |
| `applicable` | boolean | `false` | |
| `taxonomy_name` | string or null | null | max 180 |
| `taxonomy_version` | string or null | null | max 80 |
| `workspace_status` | string | `NOT_STARTED` | max 40; stored upper-cased |
| `mapping_status` | string | `NOT_STARTED` | max 40; stored upper-cased |
| `validation_status` | string | `NOT_RUN` | max 40; stored upper-cased |
| `prescutiny_status` | string | `NOT_RUN` | max 40; stored upper-cased |
| `total_facts`, `mapped_facts`, `validated_facts` | integer | `0` | `>= 0` |
| `instance_document_reference` | string or null | null | max 180 |
| `xml_reference` | string or null | null | max 180 |
| `notes` | string or null | null | |

Response 201: `XbrlWorkspaceRead` (the create fields plus `id`, `created_at`, `updated_at`). A `WORKSPACE_CREATED` history row is written.
Errors: 403; 400 `Invalid entity`; 400 `Invalid financial year`; 409 `XBRL workspace already exists for entity/FY`.

### 4.3 `GET /api/v1/xbrl/validation-runs`

Query parameters: `workspace_id` (UUID, optional), `limit` (integer, default 200, 1 – 1000).
Response 200: `XbrlValidationRunRead[]`, ordered by `run_at` descending. A `workspace_id` of another tenant yields an empty list.

### 4.4 `GET /api/v1/xbrl/{workspace_id}`

Response 200: `XbrlWorkspaceRead`. Error: 404 `XBRL workspace not found` (also returned for a workspace of another tenant).

### 4.5 `PATCH /api/v1/xbrl/{workspace_id}`

Body `XbrlWorkspaceUpdate`: every field of the create schema except `entity_id` and `financial_year_id`, all optional. Only fields present in the body are applied; the four status fields are upper-cased when non-empty. A `WORKSPACE_STATUS_CHANGED` history row is written only when `workspace_status` changes.
Response 200: `XbrlWorkspaceRead`. Errors: 403, 404.

As-built caveats: the handler accepts hand-set `validation_status`, `prescutiny_status` and counters; and an explicit `null` for a non-nullable column (`applicable`, a status, a counter) is assigned as sent — the database constraint, not the API, would reject it, and the handler does not catch that error (inferred from the code; not executed).

### 4.6 `GET /api/v1/xbrl/{workspace_id}/facts`

Response 200: `XbrlFactRead[]`, ordered by `source_label`. No pagination or filters. Error: 404.

### 4.7 `POST /api/v1/xbrl/{workspace_id}/facts`

Body `XbrlFactCreate`:

| Field | Type | Default | Constraint |
|---|---|---|---|
| `source_label` | string | required | 1 – 240 |
| `source_reference` | string or null | null | max 180 |
| `taxonomy_element` | string or null | null | max 240 |
| `taxonomy_namespace` | string or null | null | max 240 |
| `context_reference` | string or null | null | max 120 |
| `unit_reference` | string or null | null | max 120 |
| `fact_value` | string or null | null | |
| `mapping_status` | string | `UNMAPPED` | max 40; stored upper-cased |
| `validation_status` | string | `NOT_RUN` | Accepted but ignored; the row is always stored as `NOT_RUN` |
| `notes` | string or null | null | |
| `mapping_source` | string or null | null | max 40; stored upper-cased |
| `confidence` | decimal or null | null | 0 – 100 |

Rules applied: an automated source (`AI`, `AI_SUGGESTED`, `RULE_SUGGESTED`) with a mapped status is stored as `SUGGESTED`; a mapped status without `taxonomy_element` is stored as `UNMAPPED`; when the stored status is `MAPPED` or `VALIDATED` the caller is recorded as reviewer. Workspace counters are refreshed. No history row is written.
Response 201: `XbrlFactRead` (create fields plus `id`, `workspace_id`, `reviewed_by_user_id`, `reviewed_at`, `updated_at`). Errors: 403, 404.

### 4.8 `PATCH /api/v1/xbrl/facts/{fact_id}`

Body `XbrlFactUpdate`: `source_label`, `source_reference`, `taxonomy_element`, `taxonomy_namespace`, `context_reference`, `unit_reference`, `fact_value`, `mapping_status`, `validation_status`, `notes` — all optional. `mapping_source` and `confidence` cannot be sent.

Behaviour: `validation_status` is discarded; an empty `mapping_status` or `source_label` is ignored; the mapping, review, history and validation-reset rules of [SPEC.md](SPEC.md) section 5.4 (rules 5 – 8) apply; workspace counters are refreshed.
Response 200: `XbrlFactRead`. Errors: 403; 404 `XBRL fact not found`; 404 `XBRL workspace not found`.

### 4.9 `GET /api/v1/xbrl/{workspace_id}/validation`

Response 200: `XbrlValidationReport` — `run` (`XbrlValidationRunRead` or null) and `results` (`XbrlValidationResultRead[]`, ordered by `severity`, then `validation_type`). Before the first run the body is `{"run": null, "results": []}`. Error: 404.

### 4.10 `POST /api/v1/xbrl/{workspace_id}/validate`

No body. Validates every fact of the workspace with `validate_facts`, stores one `xbrl_validation_runs` row and one `xbrl_validation_results` row per finding, sets each fact's `validation_status`, sets the workspace `validation_status`, refreshes counters and writes a `VALIDATION_RUN` history row.
Response 201: `XbrlValidationReport`. Errors: 403, 404.

`XbrlValidationRunRead`: `id`, `workspace_id`, `triggered_by_user_id`, `run_at`, `status`, `facts_checked`, `checks_run`, `passed_count`, `warning_count`, `error_count`, `critical_count`.
`XbrlValidationResultRead`: `id`, `run_id`, `workspace_id`, `fact_id`, `check_code`, `validation_type`, `severity`, `status`, `message`, `concept`, `source_label`, `source_value`, `expected_rule`.

### 4.11 `GET /api/v1/xbrl/{workspace_id}/history`

Response 200: `XbrlHistoryRead[]`, ordered by `created_at` descending. No pagination. Error: 404.

### 4.12 `POST /api/v1/xbrl/{workspace_id}/history`

Body `XbrlHistoryCreate`: `event_type` (string, required, max 80), `from_status` (max 40), `to_status` (max 40), `event_at` (datetime), `related_reference_type` (max 80), `related_reference_id` (max 120), `notes`. `event_type`, `from_status` and `to_status` are stored upper-cased.
Response 201: `XbrlHistoryRead` (create fields plus `id`, `workspace_id`, `created_at`). Errors: 403, 404.

---

## 5. Error behaviour as built

Handlers raise `HTTPException`; the global handlers in `backend/app/core/exceptions.py` keep FastAPI's `detail` and add an `error` object. Validation errors return 422 with `detail` as a list of `{type, loc, msg}` (the rejected input is not echoed). An unexpected exception returns 500 `Internal server error`.

```json
{
  "detail": "XBRL workspace not found",
  "error": {
    "code": "not_found",
    "message": "XBRL workspace not found",
    "request_id": "9f0c2a6e-1d0b-4a51-9a55-0c8b6f1f2d11"
  }
}
```

Codes used by this module: `bad_request` (400), `unauthorized` (401), `forbidden` (403), `not_found` (404), `conflict` (409), `validation_error` (422).

---

## 6. Examples

Create a suggested mapping (identifiers are illustrative):

```http
POST /api/v1/xbrl/4b2f6c1e-8a55-4d0e-9a3b-2f6f0d9a1c77/facts HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 0d6f1f0a-3c1b-4a7e-8e52-6a0e5a1d9b10
Content-Type: application/json

{
  "source_label": "Other Income",
  "source_reference": "PL-12",
  "taxonomy_element": "in-gaap:OtherIncome",
  "context_reference": "FY2024-25",
  "unit_reference": "INR",
  "fact_value": "9,80,400",
  "mapping_status": "MAPPED",
  "mapping_source": "AI_SUGGESTED",
  "confidence": 92
}
```

Response body (201). The status is downgraded because the source is automated:

```json
{
  "source_label": "Other Income",
  "source_reference": "PL-12",
  "taxonomy_element": "in-gaap:OtherIncome",
  "taxonomy_namespace": null,
  "context_reference": "FY2024-25",
  "unit_reference": "INR",
  "fact_value": "9,80,400",
  "mapping_status": "SUGGESTED",
  "validation_status": "NOT_RUN",
  "notes": null,
  "mapping_source": "AI_SUGGESTED",
  "confidence": "92.00",
  "id": "a7c1c2de-55b0-4a8e-b6de-7f8f5c2f1e03",
  "workspace_id": "4b2f6c1e-8a55-4d0e-9a3b-2f6f0d9a1c77",
  "reviewed_by_user_id": null,
  "reviewed_at": null,
  "updated_at": "2026-10-03T06:10:00Z"
}
```

The concept name, context and values above are sample data, not taxonomy content shipped with PracROC. The exact serialisation of `confidence` and timestamps was not observed at runtime.

Accept it:

```http
PATCH /api/v1/xbrl/facts/a7c1c2de-55b0-4a8e-b6de-7f8f5c2f1e03 HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 0d6f1f0a-3c1b-4a7e-8e52-6a0e5a1d9b10
Content-Type: application/json

{ "mapping_status": "MAPPED" }
```

---

## 7. Planned endpoints (not implemented)

These are proposals; none exists in the router.

| Method | Path (proposed) | Purpose |
|---|---|---|
| GET | `/api/v1/xbrl/taxonomies` | List taxonomies and versions |
| GET | `/api/v1/xbrl/taxonomies/{version}/concepts` | Search concepts for mapping |
| POST | `/api/v1/xbrl/{workspace_id}/facts/import` | Import lines from the financial statements |
| POST | `/api/v1/xbrl/{workspace_id}/facts/bulk` | Bulk map or bulk accept |
| GET, POST | `/api/v1/xbrl/{workspace_id}/contexts`, `/units`, `/footnotes` | Tagging records |
| POST | `/api/v1/xbrl/{workspace_id}/instance` | Generate and store an instance document version |
| GET | `/api/v1/xbrl/{workspace_id}/validation/export` | Export the validation report |
| POST | `/api/v1/xbrl/{workspace_id}/approve` | Maker-checker approval |

Target changes to existing routes: pagination and status filters on lists, permission codes in place of `require_admin`, and removal of hand-set workspace statuses and counters from `PATCH`.

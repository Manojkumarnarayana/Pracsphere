# PR-007-company-master — API.md

## 1. Purpose

This document describes the HTTP API of the Company Master module as declared in `backend/app/api/v1/company_master.py`, with request and response shapes taken from `backend/app/schemas/company_master.py` and comparison rules from `backend/app/services/company_master_service.py`. It was produced by reading the source; no request was sent in this review.

---

## 2. Base path and headers

Base path: `/api/v1` (`settings.api_prefix`; the router is included in `backend/app/api/router.py`). OpenAPI tag: `company-master`.

| Header | Required | Notes |
|---|---|---|
| `Authorization: Bearer <access token>` | yes | resolved by `get_current_user` in `backend/app/api/deps.py` |
| `X-Tenant-ID: <tenant uuid>` | yes | resolved by `get_tenant_context` in `backend/app/core/tenancy.py` |
| `Content-Type: application/json` | on PUT and POST | |

Every response carries `X-Request-ID` (set by `RequestContextMiddleware`).

All eleven routes take the path parameter `entity_id` (UUID). Only `GET …/company-master-history` takes a query parameter (`limit`).

---

## 3. Endpoint summary

Listed in router order.

| # | Method | Path | Purpose | Authorization as built | Status |
|---|---|---|---|---|---|
| 1 | GET | `/api/v1/entities/{entity_id}/company-profile` | Read the company profile | tenant member (`get_tenant_context`) | Built |
| 2 | PUT | `/api/v1/entities/{entity_id}/company-profile` | Create or replace the company profile; history for changed fields | `require_company_admin` (`owner`, `admin`, `superuser`) | Built |
| 3 | GET | `/api/v1/entities/{entity_id}/company-office-history` | List office-history entries | tenant member | Built |
| 4 | POST | `/api/v1/entities/{entity_id}/company-office-history` | Add an office-history entry | `require_company_admin` | Built |
| 5 | GET | `/api/v1/entities/{entity_id}/company-capital-profile` | Read the capital profile | tenant member | Built |
| 6 | PUT | `/api/v1/entities/{entity_id}/company-capital-profile` | Create or replace the capital profile; history for changed fields | `require_company_admin` | Built |
| 7 | GET | `/api/v1/entities/{entity_id}/mca-sync-state` | Read the MCA sync state | tenant member | Built |
| 8 | PUT | `/api/v1/entities/{entity_id}/mca-sync-state` | Create or replace the MCA sync state | `require_company_admin` | Built |
| 9 | GET | `/api/v1/entities/{entity_id}/company-master-comparison` | Compare internal values with the MCA snapshot | tenant member | Built |
| 10 | POST | `/api/v1/entities/{entity_id}/company-master-review` | Record review decisions per field | `require_company_admin` | Built |
| 11 | GET | `/api/v1/entities/{entity_id}/company-master-history` | List master change history, newest first | tenant member | Built |

---

## 4. Responses common to every route

| Code | `detail` | Raised by |
|---|---|---|
| 401 | `Authentication required`, `Invalid access token`, `Invalid user` | `get_current_user` |
| 400 | `X-Tenant-ID header is required`, `Invalid tenant ID` | `get_tenant_context` |
| 404 | `Tenant not found` | `get_tenant_context` (unknown or inactive tenant) |
| 403 | `Tenant access denied` | `get_tenant_context` (not a member, not a superuser) |
| 404 | `Entity not found` | `get_company_entity` (no entity with this id in the tenant) |
| 400 | `Entity is not a company-compatible type` | `get_company_entity` (`entity_type` not in `COMPANY_TYPES`) |
| 422 | list of validation errors | FastAPI / Pydantic (malformed `entity_id`, invalid body or query) |

On the five mutating routes the role check runs before the entity lookup, so a non-administrator receives 403 `Company master administration permission required` even when the entity does not exist.

---

## 5. Endpoint detail

### 5.1 `GET …/company-profile`

Response 200: `CompanyProfileRead`. Additional status: 404 `Company profile not found` when no row exists for the entity.

### 5.2 `PUT …/company-profile`

Body: `CompanyProfileUpsert`. Response 200: `CompanyProfileRead` (200 for both create and update).

| Field | Type | Constraint | Default |
|---|---|---|---|
| `former_name` | string or null | max 240 | null |
| `company_category` | string or null | max 120 | null |
| `company_class` | string or null | max 120 | null |
| `company_sub_category` | string or null | max 160 | null |
| `listing_status` | string or null | max 80 | null |
| `company_status_detail` | string or null | max 160 | null |
| `number_of_members` | string or null | max 40 | null |
| `number_of_directors` | string or null | max 40 | null |
| `is_section_8` | boolean | | false |
| `is_foreign_company` | boolean | | false |
| `is_small_company` | boolean | | false |
| `is_opc` | boolean | | false |
| `email_domain` | string or null | max 180 | null |
| `mca_master_source` | string or null | max 80 | null |

`CompanyProfileRead` adds `id` (UUID) and `entity_id` (UUID). It does not return `tenant_id`, `created_at` or `updated_at`.

The handler calls `record_edits()` with `payload.model_dump()` (one `EDIT` history row per field whose text value changes) and then assigns every field. A field left out of the body is written with its default: the operation is a full replace.

Exception since gap fix 1 (PR-066, migration `0069_entity_classification_backfill`): `company_category`, `company_class`, `company_sub_category` and `listing_status` are copies of `entities.category`, `entity_class`, `sub_category` and `listing_status`, which are the source of truth. When the body contains one of them, the value is written to the entity (history under the entity field name, for example `entity_class`); when the body leaves them out, the entity keeps its values. Either way the profile copies are then set equal to the entity. Edit Company Master saves them through `PATCH /api/v1/entities/{entity_id}` and leaves them out of this body. An `ACCEPT_MCA` decision on one of these fields also refreshes the profile copy.

### 5.3 `GET …/company-office-history`

Response 200: array of `CompanyOfficeHistoryRead` (with `district` and `source`), open rows first, then `effective_from` descending (rows without a start date last), then newest first (PR-066). No pagination and no limit. An entity with no entries returns `[]`.

Since PR-066 a change of the current office is recorded here automatically by `PATCH /entities/{entity_id}/addresses/{address_id}` and `PUT /entities/{entity_id}/offices/{office_type}` ([PR-006 API](../PR-006-entity-master/API.md) 4.7a, 4.7b), which close the previous open row; use those to change an office. `source`: `ADDRESS_UPDATE`, `MIGRATION_0070` (backfilled current address, start date not known) or null (entered here).

### 5.4 `POST …/company-office-history`

Body: `CompanyOfficeHistoryCreate`. Response 201: `CompanyOfficeHistoryRead`. No history row is written, and open rows are not closed: use it to record a past office.

| Field | Type | Constraint | Default |
|---|---|---|---|
| `office_type` | string | max 50; stored upper-cased | `REGISTERED` |
| `line1` | string | required, 2 to 240 | |
| `line2` | string or null | max 240 | null |
| `city` | string | required, 2 to 120 | |
| `district` | string or null | max 120 (PR-066) | null |
| `state` | string | required, 2 to 120 | |
| `postal_code` | string | required, 3 to 20 | |
| `country` | string | max 120 | `India` |
| `effective_from` | date or null | ISO date | null |
| `effective_to` | date or null | ISO date | null |
| `related_form` | string or null | max 40 | null |
| `related_srn` | string or null | max 80 | null |

`CompanyOfficeHistoryRead` adds `id` and `entity_id`. Date order and overlap are not checked.

### 5.5 `GET …/company-capital-profile`

Response 200: `CompanyCapitalProfileRead`. Additional status: 404 `Company capital profile not found`.

### 5.6 `PUT …/company-capital-profile`

Body: `CompanyCapitalProfileUpsert`. Response 200: `CompanyCapitalProfileRead`. Full replace with `record_edits()` history, as in 5.2.

| Field | Type | Constraint | Default |
|---|---|---|---|
| `authorised_capital` | decimal or null | column `Numeric(18, 2)` | null |
| `issued_capital` | decimal or null | column `Numeric(18, 2)` | null |
| `subscribed_capital` | decimal or null | column `Numeric(18, 2)` | null |
| `paid_up_capital` | decimal or null | column `Numeric(18, 2)` | null |
| `equity_face_value` | decimal or null | column `Numeric(12, 4)` | null |
| `preference_face_value` | decimal or null | column `Numeric(12, 4)` | null |
| `equity_share_count` | string or null | max 40 | null |
| `preference_share_count` | string or null | max 40 | null |

The schema declares no minimum, so negative amounts are accepted, and no rule relates paid-up to subscribed, issued or authorised capital. The frontend type declares the decimal fields as `string | null`.

### 5.7 `GET …/mca-sync-state`

Response 200: `CompanyMcaSyncStateRead`, including `raw_snapshot_json`. Additional status: 404 `MCA sync state not found`.

### 5.8 `PUT …/mca-sync-state`

Body: `CompanyMcaSyncStateUpsert`. Response 200: `CompanyMcaSyncStateRead`. Full replace; no history row is written.

| Field | Type | Constraint | Default |
|---|---|---|---|
| `sync_status` | string | max 40, free text | `NOT_SYNCED` |
| `last_synced_at` | datetime or null | ISO 8601 | null |
| `last_source` | string or null | max 80 | null |
| `last_error` | string or null | no length limit | null |
| `external_reference` | string or null | max 120 | null |
| `raw_snapshot_json` | string or null | no length limit; not validated as JSON on write | null |

### 5.9 `GET …/company-master-comparison`

Response 200: `CompanyMasterComparisonRead`, built by `build_comparison()`.

| Field | Type | Notes |
|---|---|---|
| `entity_id` | UUID | |
| `entity_name` | string | `entities.legal_name` |
| `sync_status` | string | the stored value, or `NOT_SYNCED` when no sync state exists |
| `last_synced_at` | datetime or null | from the sync state |
| `last_source` | string or null | from the sync state |
| `fields` | array of `CompanyMasterComparisonField` | always 25 items, in `MASTER_FIELDS` order |

Each `CompanyMasterComparisonField`:

| Field | Type | Notes |
|---|---|---|
| `field`, `label`, `group` | string | registry key, label and group (`IDENTIFICATION`, `CAPITAL`, `ADDRESS`, `TAX`, `BUSINESS`) |
| `internal_value` | string or null | from the entity, the company profile or the formatted primary address (`internal_value()`) |
| `mca_value` | string or null | `snapshot[field]` from `raw_snapshot_json`; invalid or non-object JSON counts as an empty snapshot |
| `previous_value` | string or null | `old_value` of the latest `EDIT` / `ACCEPT_MCA` history row for the field |
| `status` | string | `MATCH`, `DIFFERENT`, `NO_MCA_VALUE`, `MISSING_INTERNAL` (`compare_values()`) |
| `can_accept` | boolean | true when status is `DIFFERENT` or `MISSING_INTERNAL` and the field is not an address |
| `review_decision`, `reviewed_at`, `reviewed_by` | string / datetime / string or null | latest decision whose `mca_value` equals the current MCA value; read from the newest 500 history rows |

| `status` | Condition (after normalisation) |
|---|---|
| `NO_MCA_VALUE` | the snapshot has no non-empty value for the field |
| `MISSING_INTERNAL` | MCA has a value, the internal side is empty |
| `MATCH` | both present and equal, ignoring case and whitespace; `amount` ignores commas and `₹`; `date` accepts the formats in `DATE_FORMATS` |
| `DIFFERENT` | otherwise |

The route does not return 404 when the sync state is missing.

### 5.10 `POST …/company-master-review`

Body: `CompanyMasterReviewRequest`. Response 200: `CompanyMasterComparisonRead` recomputed after commit.

| Field | Type | Constraint |
|---|---|---|
| `decisions` | array of `CompanyMasterReviewDecision` | 1 to 100 items |
| `decisions[].field` | string | 1 to 80 characters; must be a registry key |
| `decisions[].decision` | string | `ACCEPT_MCA`, `KEEP_INTERNAL` or `FLAG_FOR_REVIEW` |
| `decisions[].notes` | string or null | max 1000 |

Behaviour: each decision is checked against a comparison computed at the start of the request. `ACCEPT_MCA` writes the coerced MCA value to the entity column or (for profile-sourced fields) the company profile, creating the profile when absent. Every decision appends one history row with `old_value` (internal value before), `new_value`, `mca_value` and `notes`. All changes are committed once at the end.

Additional status codes (all 400, nothing committed):

| `detail` | Condition |
|---|---|
| `Unknown master field: <field>` | key not in `MASTER_FIELDS` |
| `<label> has no MCA value to review` | the snapshot has no value for the field (any decision) |
| `MCA value for <label> cannot be applied automatically` | `ACCEPT_MCA` when `can_accept` is false (matching value or address field) |
| `MCA value for <label> is not a recognisable date` | `ACCEPT_MCA` on a `date` field whose MCA value does not parse |

### 5.11 `GET …/company-master-history`

Query: `limit` integer, default 50, minimum 1, maximum 200. Response 200: array of `CompanyMasterHistoryRead` (`id`, `entity_id`, `event_type`, `field_name`, `field_label`, `old_value`, `new_value`, `mca_value`, `actor_name`, `event_at`, `notes`), ordered by `event_at` descending. `actor_user_id` and `tenant_id` are not returned.

---

## 6. Error behaviour as built

`backend/app/core/exceptions.py` wraps every error. The body keeps FastAPI's `detail` and adds an `error` object:

```json
{
  "detail": "Entity is not a company-compatible type",
  "error": {
    "code": "bad_request",
    "message": "Entity is not a company-compatible type",
    "request_id": "…"
  }
}
```

Codes used by this module: `bad_request` (400), `unauthorized` (401), `forbidden` (403), `not_found` (404), `validation_error` (422), `internal_error` (500). For 422 the `detail` is a list of `{type, loc, msg}`. A unique-constraint violation is not caught by the router and would surface as 500.

---

## 7. Examples

Field names are real; the values are illustrative.

```http
PUT /api/v1/entities/6f0c1d9e-2b6a-4f7e-9a57-0c5d2f3b8a11/company-profile HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 1b2e4c88-9d1f-4c0a-8a3e-7f5b6a9c0d21
Content-Type: application/json

{
  "company_category": "Company limited by shares",
  "company_class": "Private",
  "company_sub_category": "Non-government company",
  "listing_status": "Unlisted",
  "number_of_members": "5",
  "is_small_company": true,
  "mca_master_source": "MANUAL"
}
```

```json
{
  "former_name": null,
  "company_category": "Company limited by shares",
  "company_class": "Private",
  "company_sub_category": "Non-government company",
  "listing_status": "Unlisted",
  "company_status_detail": null,
  "number_of_members": "5",
  "number_of_directors": null,
  "is_section_8": false,
  "is_foreign_company": false,
  "is_small_company": true,
  "is_opc": false,
  "email_domain": null,
  "mca_master_source": "MANUAL",
  "id": "c1a7c0de-5a44-4a0b-9a50-2f6f0b1d3e77",
  "entity_id": "6f0c1d9e-2b6a-4f7e-9a57-0c5d2f3b8a11"
}
```

```http
POST /api/v1/entities/6f0c1d9e-2b6a-4f7e-9a57-0c5d2f3b8a11/company-master-review HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 1b2e4c88-9d1f-4c0a-8a3e-7f5b6a9c0d21
Content-Type: application/json

{
  "decisions": [
    {"field": "authorised_capital", "decision": "ACCEPT_MCA"},
    {"field": "gstin", "decision": "FLAG_FOR_REVIEW", "notes": "Check GST portal"}
  ]
}
```

```json
{
  "entity_id": "6f0c1d9e-2b6a-4f7e-9a57-0c5d2f3b8a11",
  "entity_name": "ABC Private Limited",
  "sync_status": "SYNCED",
  "last_synced_at": "2026-10-01T09:30:00Z",
  "last_source": "MCA_PORTAL",
  "fields": [
    {
      "field": "authorised_capital", "label": "Authorised Capital", "group": "CAPITAL",
      "internal_value": "500000", "mca_value": "500000", "previous_value": "1000000",
      "status": "MATCH", "can_accept": false,
      "review_decision": "ACCEPT_MCA", "reviewed_at": "2026-10-03T08:00:00Z", "reviewed_by": "Asha Reviewer"
    }
  ]
}
```

The response is shortened; the real array has 25 items.

---

## 8. Planned endpoints

None of the following exists. Names are proposals.

| Method | Path | Purpose | Status |
|---|---|---|---|
| PATCH | `/api/v1/entities/{entity_id}/company-profile` | Partial update that leaves other fields unchanged | Planned |
| PATCH | `/api/v1/entities/{entity_id}/company-office-history/{history_id}` | Correct or close an entry, with a reason | Planned |
| POST | `/api/v1/entities/{entity_id}/company-master-review/{history_id}/approve` | Checker approval of an accepted MCA value | Planned |
| POST | `/api/v1/entities/{entity_id}/mca-sync` | Request a refresh through the MCA adapter (PR-033) | Planned |

When the sync adapter exists, `PUT …/mca-sync-state` should stop accepting `raw_snapshot_json` from clients.

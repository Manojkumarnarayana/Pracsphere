# PR-027-share-capital — API.md

## 1. Purpose

This document describes the HTTP API of the share-capital module as declared in `backend/app/api/v1/share_capital.py`, with request and response fields taken from `backend/app/schemas/share_capital.py`. It then lists the endpoints the target specification still needs. It is a static description; no request was sent in this review.

---

## 2. Base Path and Headers

The router is created as `APIRouter(tags=["share-capital"])` and registered in `backend/app/api/router.py` with `prefix=settings.api_prefix`, so every path below starts with `/api/v1`.

| Header | Required | Notes |
| --- | --- | --- |
| `Authorization: Bearer <access token>` | Yes | Resolved by `get_current_user` in `backend/app/api/deps.py` |
| `X-Tenant-ID: <tenant uuid>` | Yes | Resolved by `get_tenant_context` in `backend/app/core/tenancy.py` |
| `X-Request-ID` | Optional | `backend/app/core/middleware.py` gives every request an id, returns it as `X-Request-ID` and it is included in error bodies |

Authorization as built: read routes need tenant membership only; mutating routes call the local `require_admin`, which allows `membership_role` in `owner`, `admin`, `superuser`.

---

## 3. Endpoint Summary

Routes are listed in the order they are declared in the router. The two fixed-path routes under `/share-capital/transactions` are declared before `/share-capital/{profile_id}` so that the word `transactions` is not parsed as a profile id.

| # | Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | GET | `/api/v1/share-capital/transactions` | Transactions across all profiles of the tenant | Member | Built |
| 2 | PATCH | `/api/v1/share-capital/transactions/{transaction_id}` | Update status, references and transfer details of a transaction | Admin | Built |
| 3 | GET | `/api/v1/share-classes` | Share classes across all profiles of the tenant | Member | Built |
| 4 | GET | `/api/v1/share-capital` | List capital profiles | Member | Built |
| 5 | POST | `/api/v1/share-capital` | Create a capital profile | Admin | Built |
| 6 | GET | `/api/v1/share-capital/{profile_id}` | Read one profile | Member | Built |
| 7 | PATCH | `/api/v1/share-capital/{profile_id}` | Update a profile | Admin | Built |
| 8 | GET | `/api/v1/share-capital/{profile_id}/classes` | List classes of a profile | Member | Built |
| 9 | POST | `/api/v1/share-capital/{profile_id}/classes` | Create a class | Admin | Built |
| 10 | PATCH | `/api/v1/share-classes/{class_id}` | Update a class | Admin | Built |
| 11 | GET | `/api/v1/share-capital/{profile_id}/transactions` | List transactions of a profile | Member | Built |
| 12 | POST | `/api/v1/share-capital/{profile_id}/transactions` | Record a transaction | Admin | Built |
| 13 | GET | `/api/v1/share-capital/{profile_id}/history` | List history of a profile | Member | Built |
| 14 | POST | `/api/v1/share-capital/{profile_id}/history` | Add a history row manually | Admin | Built |

There is no `DELETE` route and no pagination parameter on any list route.

---

## 4. Endpoint Detail

### 4.1 Tenant-wide listings (routes 1 and 3)

`GET /share-capital/transactions` — handler `list_all_capital_transactions`, response `list[ShareCapitalTransactionListRead]`.

| Query parameter | Type | Behaviour |
| --- | --- | --- |
| `entity_id` | UUID, optional | Filters on the entity of the owning profile |
| `transaction_type` | string, optional | One value or a comma-separated list; each part is trimmed and upper-cased (`split_codes`) |
| `status` | string, optional | One value or a comma-separated list, same handling |

Ordering: `transaction_date` descending, then `created_at` descending. Each row is the transaction plus `entity_id` of its profile.

`GET /share-classes` — handler `list_all_share_classes`, response `list[ShareClassListRead]`. Query parameters `entity_id` (UUID) and `status` (single value, upper-cased). Ordering: `class_name`. Each row is the class plus `entity_id`.

### 4.2 Capital profiles (routes 4 to 7)

`GET /share-capital` — query parameters `entity_id` (UUID) and `status` (single value, upper-cased); ordered by `created_at` descending; response `list[ShareCapitalProfileRead]`.

`POST /share-capital` — body `ShareCapitalProfileCreate`, response `ShareCapitalProfileRead`, status 201.

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `entity_id` | UUID | Yes | Must be an entity of the tenant |
| `financial_year_id` | UUID or null | No | Must belong to the tenant and to `entity_id` |
| `authorised_capital` | decimal or null | No | |
| `issued_capital` | decimal or null | No | |
| `subscribed_capital` | decimal or null | No | |
| `paid_up_capital` | decimal or null | No | |
| `currency` | string, max 10 | No | Default `INR`; stored upper-case |
| `status` | string, max 40 | No | Default `ACTIVE`; stored upper-case |
| `notes` | string or null | No | |

Side effect: a `share_capital_history` row with `event_type = CAPITAL_PROFILE_CREATED` and `to_status` set to the profile status.

Status codes raised: 201; 400 `Invalid entity`; 400 `Invalid financial year`; 409 `Share capital profile already exists for entity` (any `IntegrityError` at flush is reported this way); 403 for non-admins.

`GET /share-capital/{profile_id}` — 200 or 404 `Share capital profile not found`.

`PATCH /share-capital/{profile_id}` — body `ShareCapitalProfileUpdate` (all optional: `financial_year_id`, the four capital amounts, `currency`, `status`, `notes`). `entity_id` cannot be changed. Only fields present in the body are applied. `currency` and `status` are upper-cased. When the status changes, a history row with `event_type = STATUS_CHANGED`, `from_status` and `to_status` is added. `ShareCapitalProfileRead` returns the create fields plus `id`; it has no timestamps.

Observations from the code, not executed:

- `financial_year_id` is assigned without the tenant and entity check used on create.
- An explicit `null` for `status` or `currency` is assigned to a non-nullable column; the handler has no guard, so the commit error would reach the generic 500 handler.

### 4.3 Share classes (routes 8 to 10)

`GET /share-capital/{profile_id}/classes` — 404 if the profile is not in the tenant; ordered by `class_name`; response `list[ShareClassRead]`.

`POST /share-capital/{profile_id}/classes` — body `ShareClassCreate`, response `ShareClassRead` (create fields plus `id`, `capital_profile_id`), status 201.

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `class_code` | string, 1 to 80 | Yes | Stored upper-case; no uniqueness check |
| `class_name` | string, 2 to 180 | Yes | |
| `security_type` | string, max 80 | Yes | Stored upper-case; free text |
| `face_value` | decimal | Yes | |
| `authorised_shares`, `issued_shares`, `subscribed_shares`, `paid_up_shares` | decimal or null | No | |
| `share_premium` | decimal or null | No | |
| `voting_rights`, `dividend_rights` | string or null, max 180 | No | |
| `status` | string, max 40 | No | Default `ACTIVE`; stored upper-case |
| `notes` | string or null | No | |

`PATCH /share-classes/{class_id}` — body `ShareClassUpdate`: `face_value`, the four share counts, `share_premium`, `voting_rights`, `dividend_rights`, `status`, `notes`. `class_code`, `class_name` and `security_type` cannot be changed. 404 `Share class not found`. No history row is written for class creation or change.

### 4.4 Transactions (routes 2, 11 and 12)

`GET /share-capital/{profile_id}/transactions` — ordered by `transaction_date` descending; response `list[ShareCapitalTransactionRead]`.

`POST /share-capital/{profile_id}/transactions` — body `ShareCapitalTransactionCreate`, response `ShareCapitalTransactionRead` (create fields plus `id`, `capital_profile_id`, `created_at`, `updated_at`), status 201.

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `share_class_id` | UUID or null | No | Must be a class of this profile |
| `transaction_type` | string, max 80 | Yes | Stored upper-case; free text |
| `transaction_date` | date | Yes | |
| `share_count`, `face_value`, `amount`, `premium_amount` | decimal or null | No | |
| `resolution_id` | UUID or null | No | Must belong to the tenant and to the entity of the profile |
| `event_filing_workspace_id` | UUID or null | No | Same check |
| `reference_number` | string or null, max 120 | No | |
| `status` | string, max 40 | No | Default `DRAFT`; stored upper-case |
| `notes` | string or null | No | |
| `from_shareholder_id`, `to_shareholder_id` | UUID or null | No | Must be `shareholder_people` rows of the tenant |
| `folio_number`, `certificate_number` | string or null, max 100 | No | |
| `distinctive_numbers` | string or null, max 500 | No | |
| `instrument_status` | string or null, max 40 | No | Stored upper-case |
| `stamp_duty` | decimal or null, `>= 0` | No | |

Side effect: history row `TRANSACTION_RECORDED` with `related_reference_type = SHARE_CAPITAL_TRANSACTION`, `related_reference_id` = transaction id and `notes` = type plus reference number. Class and profile totals are not changed.

Status codes raised: 201; 400 `Invalid share class`, `Invalid resolution`, `Invalid event filing workspace`, `Invalid shareholder`; 404 profile not found; 403.

`PATCH /share-capital/transactions/{transaction_id}` — body `ShareCapitalTransactionUpdate`: `status`, `reference_number`, `notes`, `resolution_id`, `event_filing_workspace_id`, the two shareholder ids, `folio_number`, `certificate_number`, `distinctive_numbers`, `instrument_status`, `stamp_duty`. Type, date, share class, share count and amounts cannot be changed. A `null` status is ignored. When the status changes, history row `TRANSACTION_STATUS_CHANGED` is added. 404 `Capital transaction not found`; 400 for invalid references.

### 4.5 History (routes 13 and 14)

`GET /share-capital/{profile_id}/history` — ordered by `created_at` descending; response `list[ShareCapitalHistoryRead]` (`event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes`, `id`, `capital_profile_id`, `created_at`).

`POST /share-capital/{profile_id}/history` — body `ShareCapitalHistoryCreate` (`event_type` required, max 80; the other fields optional). `event_type`, `from_status` and `to_status` are upper-cased. Status 201. This lets an admin insert any history event; see section 7.

---

## 5. Error Behaviour as Built

All errors pass through the handlers in `backend/app/core/exceptions.py`. The body keeps the FastAPI `detail` and adds an `error` object.

| Status | `error.code` | Raised when |
| --- | --- | --- |
| 400 | `bad_request` | `X-Tenant-ID header is required`, `Invalid tenant ID`, `Invalid entity`, `Invalid financial year`, `Invalid share class`, `Invalid resolution`, `Invalid event filing workspace`, `Invalid shareholder` |
| 401 | `unauthorized` | `Authentication required`, `Invalid access token`, `Invalid user` |
| 403 | `forbidden` | `Tenant access denied`, `Share capital administration permission required` |
| 404 | `not_found` | `Tenant not found`, `Share capital profile not found`, `Share class not found`, `Capital transaction not found` |
| 409 | `conflict` | `Share capital profile already exists for entity` |
| 422 | `validation_error` | Body or parameter fails Pydantic validation; `detail` is a list of `{type, loc, msg}` |
| 500 | `internal_error` | Unhandled exception; body is `Internal server error` with the request id only |

---

## 6. Examples

Request and response shapes below are built from the schema field names. They are illustrations, not captured traffic. Decimal values are shown as strings, which is how the frontend types in `frontend/src/api/shareCapital.ts` declare them.

```http
POST /api/v1/share-capital HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7f0c2a6e-2f0b-4a55-9a41-0c2d6b1e9a10
Content-Type: application/json

{
  "entity_id": "b3f1c2d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "authorised_capital": "50000000.00",
  "issued_capital": "35000000.00",
  "subscribed_capital": "33000000.00",
  "paid_up_capital": "32500000.00"
}
```

```json
{
  "entity_id": "b3f1c2d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "financial_year_id": null,
  "authorised_capital": "50000000.00",
  "issued_capital": "35000000.00",
  "subscribed_capital": "33000000.00",
  "paid_up_capital": "32500000.00",
  "currency": "INR",
  "status": "ACTIVE",
  "notes": null,
  "id": "0d9e8f7a-6b5c-4d3e-2f1a-0b9c8d7e6f5a"
}
```

```http
POST /api/v1/share-capital/0d9e8f7a-6b5c-4d3e-2f1a-0b9c8d7e6f5a/transactions HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7f0c2a6e-2f0b-4a55-9a41-0c2d6b1e9a10
Content-Type: application/json

{
  "transaction_type": "allotment",
  "transaction_date": "2026-10-01",
  "share_count": "100000",
  "face_value": "10",
  "amount": "1000000.00",
  "reference_number": "ALLOT-2026-001"
}
```

The transaction is stored with `transaction_type = "ALLOTMENT"` and `status = "DRAFT"`.

Error example (duplicate profile):

```json
{
  "detail": "Share capital profile already exists for entity",
  "error": {
    "code": "conflict",
    "message": "Share capital profile already exists for entity",
    "request_id": "<request id>"
  }
}
```

---

## 7. Planned Endpoints

These do not exist. Names are proposals.

| Method | Path | Purpose | Status |
| --- | --- | --- | --- |
| GET | `/api/v1/share-capital/{profile_id}/summary` | Totals by class, shareholder count, pending actions for the overview screen | Planned |
| POST | `/api/v1/share-capital/transactions/{transaction_id}/submit` | Send a draft for review | Planned |
| POST | `/api/v1/share-capital/transactions/{transaction_id}/approve` | Checker approval (different user from the preparer) | Planned |
| POST | `/api/v1/share-capital/transactions/{transaction_id}/complete` | Post to class and profile totals | Planned |
| POST | `/api/v1/share-capital/transactions/{transaction_id}/cancel` | Cancel before completion | Planned |
| GET | `/api/v1/share-capital/transactions/{transaction_id}` | Read one transaction with its allottees or transfer parties | Planned |
| GET | `/api/v1/share-classes/{class_id}` | Read one class (the details screen currently loads the whole list) | Planned |

Planned changes to existing routes: pagination and sorting on all list routes; validation of `financial_year_id` on profile update; controlled values for type and status; removal or restriction of route 14; permission codes in place of `require_admin`.

# PR-028-share-certificates — API.md

## 1. Purpose

This document describes the REST API of PR-028 Share Certificates as declared in
`backend/app/api/v1/share_certificates.py`, and lists the endpoints the target specification still needs.
It is a static description of the source on 2026-10-03; no request was sent in this review.

---

## 2. Base path and headers

- Base path: `/api/v1` (`settings.api_prefix`; the router is included in `backend/app/api/router.py`).
- OpenAPI tag: `share-certificates`.
- Required headers on every route:

| Header | Value | Enforced by |
|---|---|---|
| `Authorization` | `Bearer <access token>` | `get_current_user` in `backend/app/api/deps.py` |
| `X-Tenant-ID` | tenant UUID | `get_tenant_context` in `backend/app/core/tenancy.py` |

- Request and response bodies are JSON. Schemas are in `backend/app/schemas/share_certificates.py`.

---

## 3. Endpoint summary

Every route declared in the router, in router order.

| Method | Path | Purpose | Authorization as built | Status |
|---|---|---|---|---|
| GET | `/api/v1/share-certificates` | List certificates of the tenant | tenant member | Built |
| POST | `/api/v1/share-certificates` | Create a certificate | `owner`, `admin`, `superuser` | Built |
| GET | `/api/v1/share-certificates/{certificate_id}` | Read one certificate | tenant member | Built |
| PATCH | `/api/v1/share-certificates/{certificate_id}` | Update mutable fields | `owner`, `admin`, `superuser` | Built |
| GET | `/api/v1/share-certificates/{certificate_id}/history` | List history of a certificate | tenant member | Built |
| POST | `/api/v1/share-certificates/{certificate_id}/history` | Append a history row | `owner`, `admin`, `superuser` | Built |

There is no `DELETE` route.

---

## 4. Endpoint detail

### 4.1 GET /api/v1/share-certificates

Handler `list_share_certificates`. Response model `list[ShareCertificateRead]`.

| Query parameter | Type | Behaviour |
|---|---|---|
| `q` | string, optional | trimmed, then case-insensitive `ILIKE %q%` over `holder_name`, `certificate_number`, `folio_number`, `distinctive_from`, `distinctive_to` |
| `entity_id` | UUID, optional | exact match |
| `share_class_id` | UUID, optional | exact match |
| `status` | string, optional | upper-cased, exact match on `status` |

Ordering: `issue_date` descending with nulls last, then `created_at` descending.
No pagination and no limit: every matching row of the tenant is returned.

Status codes: 200; 422 for a malformed UUID parameter; plus the common codes in section 5.

### 4.2 POST /api/v1/share-certificates

Handler `create_share_certificate`. Request `ShareCertificateCreate`, response `ShareCertificateRead`, status 201.

| Field | Type | Required | Constraint / default |
|---|---|---|---|
| `entity_id` | UUID | yes | must be an entity of the tenant |
| `capital_profile_id` | UUID | yes | must belong to the tenant and to `entity_id` |
| `share_class_id` | UUID | yes | must belong to the tenant and to `capital_profile_id` |
| `holder_name` | string | yes | 2–240 characters |
| `holder_reference_type` | string or null | no | max 80 |
| `holder_reference_id` | string or null | no | max 120 |
| `certificate_number` | string | yes | 1–100 characters; unique per tenant and entity |
| `folio_number` | string or null | no | max 100 |
| `number_of_shares` | decimal | yes | no minimum |
| `distinctive_from` | string or null | no | max 100 |
| `distinctive_to` | string or null | no | max 100 |
| `issue_date` | date or null | no | |
| `cancellation_date` | date or null | no | |
| `certificate_type` | string | no | default `ORIGINAL`; max 60; stored upper-cased |
| `status` | string | no | default `ISSUED`; max 40; stored upper-cased |
| `source_transaction_id` | UUID or null | no | if given, must belong to the tenant and to `capital_profile_id` |
| `source_reference_type` | string or null | no | max 80 |
| `source_reference_id` | string or null | no | max 120 |
| `document_reference` | string or null | no | max 160 |
| `notes` | string or null | no | |

Processing order: role check → link validation → insert and flush → history row `CERTIFICATE_CREATED`
(`to_status` = stored status, `related_reference_*` = `source_reference_*`) → commit.

Status codes: 201; 400 `Invalid entity` / `Invalid share capital profile` / `Invalid share class` /
`Invalid capital transaction`; 403 `Share certificate administration permission required`;
409 `Certificate number already exists for entity` (raised for any `IntegrityError` on flush); 422.

### 4.3 GET /api/v1/share-certificates/{certificate_id}

Handler `get_share_certificate`. Response `ShareCertificateRead`.
Status codes: 200; 404 `Share certificate not found` (also returned for a certificate of another tenant); 422.

### 4.4 PATCH /api/v1/share-certificates/{certificate_id}

Handler `update_share_certificate`. Request `ShareCertificateUpdate`, response `ShareCertificateRead`.
Only fields present in the body are applied (`model_dump(exclude_unset=True)`).

| Field | Type | Constraint |
|---|---|---|
| `folio_number` | string or null | max 100 |
| `distinctive_from` | string or null | max 100 |
| `distinctive_to` | string or null | max 100 |
| `cancellation_date` | date or null | |
| `certificate_type` | string or null | max 60; upper-cased when a non-empty string |
| `status` | string or null | max 40; upper-cased when a non-empty string |
| `source_reference_type` | string or null | max 80 |
| `source_reference_id` | string or null | max 120 |
| `document_reference` | string or null | max 160 |
| `notes` | string or null | |

Not updatable: `entity_id`, `capital_profile_id`, `share_class_id`, `holder_name`, `holder_reference_type`,
`holder_reference_id`, `certificate_number`, `number_of_shares`, `issue_date`, `source_transaction_id`.
The schema does not forbid extra fields, so these keys are ignored if sent rather than rejected.

If the resulting `status` differs from the previous one, a history row `STATUS_CHANGED` is added with
`from_status` and `to_status`. Other field changes write no history.

Status codes: 200; 403; 404; 422.
Gap: `status: null` or `certificate_type: null` passes schema validation but targets a non-nullable column;
the handler has no guard and does not catch the database error (static reading; not executed).

### 4.5 GET /api/v1/share-certificates/{certificate_id}/history

Handler `list_share_certificate_history`. Response `list[ShareCertificateHistoryRead]`, ordered by
`created_at` descending, filtered by tenant and certificate. No pagination.
Status codes: 200; 404 when the certificate is not found in the tenant; 422.

### 4.6 POST /api/v1/share-certificates/{certificate_id}/history

Handler `create_share_certificate_history`. Request `ShareCertificateHistoryCreate`, response
`ShareCertificateHistoryRead`, status 201.

| Field | Type | Required | Constraint |
|---|---|---|---|
| `event_type` | string | yes | max 80; stored upper-cased; any value accepted |
| `from_status` | string or null | no | max 40; upper-cased |
| `to_status` | string or null | no | max 40; upper-cased |
| `event_at` | datetime or null | no | |
| `related_reference_type` | string or null | no | max 80 |
| `related_reference_id` | string or null | no | max 120 |
| `notes` | string or null | no | |

The route appends a history row only. It does not change the certificate's `status`.
Status codes: 201; 403; 404; 422.

---

## 5. Response models and common errors

`ShareCertificateRead` = every field of `ShareCertificateCreate` plus `id`.
`ShareCertificateHistoryRead` = every field of `ShareCertificateHistoryCreate` plus `id` and `certificate_id`.
Neither model returns `tenant_id`, `created_at` or `updated_at`.

Common status codes raised before the handler body:

| Code | `detail` | Source |
|---|---|---|
| 401 | `Authentication required` / `Invalid access token` / `Invalid user` | `get_current_user` |
| 400 | `X-Tenant-ID header is required` / `Invalid tenant ID` | `get_tenant_context` |
| 404 | `Tenant not found` | `get_tenant_context` (unknown or inactive tenant) |
| 403 | `Tenant access denied` | `get_tenant_context` (not a member, not a superuser) |
| 422 | list of `{type, loc, msg}` | request validation |

Error body as built (`backend/app/core/exceptions.py`): FastAPI's `detail` is kept and an `error` object
is added. Codes used by this module: `bad_request`, `unauthorized`, `forbidden`, `not_found`, `conflict`,
`validation_error`, `internal_error`.

```json
{
  "detail": "Share certificate not found",
  "error": {
    "code": "not_found",
    "message": "Share certificate not found",
    "request_id": "<X-Request-ID of the call>"
  }
}
```

The route decorators declare no `responses=` entries, so the generated OpenAPI lists only the success code
and 422 for each operation (as recorded in `docs/audits/pr054-api-contract-validation.json`).

---

## 6. Example

Request:

```http
POST /api/v1/share-certificates HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7b0e6c1e-0000-4000-8000-000000000001
Content-Type: application/json

{
  "entity_id": "3f2a9d10-0000-4000-8000-000000000010",
  "capital_profile_id": "3f2a9d10-0000-4000-8000-000000000020",
  "share_class_id": "3f2a9d10-0000-4000-8000-000000000030",
  "holder_name": "Example Holder",
  "certificate_number": "SC-001",
  "folio_number": "F001",
  "number_of_shares": "1000",
  "distinctive_from": "1",
  "distinctive_to": "1000",
  "issue_date": "2026-04-15",
  "source_reference_type": "ALLOTMENT",
  "source_reference_id": "BR-2026-04"
}
```

Response body shape (201), built from `ShareCertificateRead`; the identifier and the decimal rendering are illustrative:

```json
{
  "id": "3f2a9d10-0000-4000-8000-000000000040",
  "entity_id": "3f2a9d10-0000-4000-8000-000000000010",
  "capital_profile_id": "3f2a9d10-0000-4000-8000-000000000020",
  "share_class_id": "3f2a9d10-0000-4000-8000-000000000030",
  "holder_name": "Example Holder",
  "holder_reference_type": null,
  "holder_reference_id": null,
  "certificate_number": "SC-001",
  "folio_number": "F001",
  "number_of_shares": "1000.0000",
  "distinctive_from": "1",
  "distinctive_to": "1000",
  "issue_date": "2026-04-15",
  "cancellation_date": null,
  "certificate_type": "ORIGINAL",
  "status": "ISSUED",
  "source_transaction_id": null,
  "source_reference_type": "ALLOTMENT",
  "source_reference_id": "BR-2026-04",
  "document_reference": null,
  "notes": null
}
```

`source_reference_type` is free text; `ALLOTMENT` is an example value, not an enumerated constant.

---

## 7. Planned endpoints

None of the following exists. Paths are proposals and must be confirmed when the features are built.

| Method | Proposed path | Purpose | Status |
|---|---|---|---|
| GET | `/api/v1/share-certificates/next-number?entity_id=` | Preview the next number in the entity's series | Planned |
| POST | `/api/v1/share-certificates/{certificate_id}/submit`, `/approve`, `/reject` | Maker-checker before issue | Planned |
| POST | `/api/v1/share-certificates/{certificate_id}/cancel` | Cancel with reason and date | Planned |
| POST | `/api/v1/share-certificates/{certificate_id}/duplicate` | Issue a duplicate linked to the original | Planned |
| POST | `/api/v1/share-certificates/{certificate_id}/renew` | Split, consolidate or replace, linking new to old | Planned |
| POST | `/api/v1/share-certificates/{certificate_id}/generate` | Render the certificate document from a versioned template | Planned |
| POST | `/api/v1/share-certificates/{certificate_id}/print` | Record a print and return the printable document | Planned |
| GET | `/api/v1/share-certificates/register?entity_id=` | Certificate register and renewed / duplicate register | Planned |
| GET | list routes with `limit` / `offset` | Pagination with a bounded page size | Planned |

Planned contract changes to existing routes: enumerated `status` and `certificate_type`; positive
`number_of_shares`; `created_at` / `updated_at` in read models; removal or restriction of the free-form
history `POST` once events are generated by the server.

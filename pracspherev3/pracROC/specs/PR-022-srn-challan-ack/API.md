# PR-022-srn-challan-ack — API.md

## 1. Purpose

This document describes the HTTP API of **PR-022 — SRN / Challan / Acknowledgement** exactly as declared in `backend/app/api/v1/filing_references.py`, and lists the endpoints the target state still needs. Field names and types are taken from `backend/app/schemas/filing_references.py`.

The router file was being edited while this review was written (on 2026-10-03 the register list in section 4.3 and the evidence write-once guard in section 4.5 were added). Re-read the router before relying on this list. Nothing was executed.

---

## 2. Base path and headers

```text
Base path : /api/v1            (settings.api_prefix, applied in backend/app/api/router.py)
Tag       : filing-references
```

| Header | Required | Purpose |
|---|---|---|
| `Authorization: Bearer <access token>` | Yes | Resolved by `get_current_user` (`backend/app/api/deps.py`) |
| `X-Tenant-ID: <tenant uuid>` | Yes | Resolved by `get_tenant_context` (`backend/app/core/tenancy.py`) |
| `Content-Type: application/json` | On POST / PATCH | Request bodies are JSON |

"Member" below means any user with an active membership in the tenant, or a superuser. "Admin" means `membership_role` in `owner`, `admin` or `superuser` (the router's `require_admin`).

---

## 3. Endpoint summary

In router order.

| Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|
| GET | `/api/v1/filings/{filing_id}/references` | List the references of one filing | Member | Built |
| POST | `/api/v1/filings/{filing_id}/references` | Create a reference under a filing | Admin | Built |
| GET | `/api/v1/filing-references` | Tenant-wide SRN / challan register | Member | Built (no pagination) |
| GET | `/api/v1/filing-references/{reference_id}` | Read one reference | Member | Built |
| PATCH | `/api/v1/filing-references/{reference_id}` | Update a reference | Admin | Built (recorded evidence is write-once: 409) |
| GET | `/api/v1/filing-references/{reference_id}/history` | List history of a reference | Member | Built |
| POST | `/api/v1/filing-references/{reference_id}/history` | Append a manual history event | Admin | Built |

There is no DELETE route for references or history.

---

## 4. Endpoint detail

### 4.1 GET /filings/{filing_id}/references

Handler `list_filing_references`. Response `list[FilingReferenceRead]`, ordered by `created_at` descending. No query parameters, no pagination.

Status codes: 200; 404 `Filing record not found` when the filing does not exist in the caller's tenant; 422 when `filing_id` is not a UUID.

### 4.2 POST /filings/{filing_id}/references

Handler `create_filing_reference`. Request body `FilingReferenceCreate`:

| Field | Type | Required | Default | Limit |
|---|---|---|---|---|
| `reference_type` | string | No | `PRIMARY` | 40 |
| `srn` | string or null | No | null | 80 |
| `challan_number` | string or null | No | null | 100 |
| `acknowledgement_number` | string or null | No | null | 120 |
| `payment_status` | string | No | `NOT_APPLICABLE` | 40 |
| `filing_status` | string | No | `SUBMITTED` | 40 |
| `approval_status` | string | No | `PENDING` | 40 |
| `amount_due` | decimal or null | No | null | — |
| `amount_paid` | decimal or null | No | null | — |
| `submitted_at` | datetime or null | No | null | — |
| `paid_at` | datetime or null | No | null | — |
| `acknowledged_at` | datetime or null | No | null | — |
| `approved_at` | datetime or null | No | null | — |
| `resubmission_due_at` | datetime or null | No | null | — |
| `portal_reference` | string or null | No | null | 160 |
| `response_code` | string or null | No | null | 100 |
| `reason` | string or null | No | null | — |
| `notes` | string or null | No | null | — |

Every field is optional, so an empty object `{}` creates a reference with no SRN. `reference_type` and the three statuses are upper-cased before storage. Side effects: one `REFERENCE_CREATED` history row; `mirror_evidence_to_filing` copies each non-empty `srn`, `challan_number`, `acknowledgement_number` to the parent `filing_register` row only where the filing has no value for that field yet (an SRN already on the filing is never replaced).

Response `FilingReferenceRead` = all fields above plus `id` (UUID) and `filing_id` (UUID). `tenant_id`, `created_at` and `updated_at` are not returned.

Status codes: 201; 403 `Filing reference administration permission required`; 404 `Filing record not found`; 422 on validation failure.

### 4.3 GET /filing-references

Handler `list_all_filing_references`. Joins `filing_references` to `filing_register` inside the caller's tenant.

| Query parameter | Type | Behaviour |
|---|---|---|
| `q` | string | Trimmed, wrapped in `%`, matched case-insensitively (`ILIKE`) against `srn`, `challan_number`, `acknowledgement_number` and the filing's `form_code`. `%` and `_` in the value are not escaped and act as wildcards. |
| `entity_id` | UUID | Exact match on the filing's `entity_id` |
| `payment_status` | string | Upper-cased, exact match |
| `approval_status` | string | Upper-cased, exact match |

Ordering: `submitted_at` descending with nulls last, then `created_at` descending. No `limit`, `offset` or `filing_status` filter.

Response `list[FilingReferenceRegisterRead]` = `FilingReferenceRead` plus `entity_id` (UUID), `form_code` (string), `form_name` (string or null), `filing_category` (string or null).

Status codes: 200; 422 when `entity_id` is not a UUID.

### 4.4 GET /filing-references/{reference_id}

Handler `get_filing_reference`. Response `FilingReferenceRead`.

Status codes: 200; 404 `Filing reference not found`; 422 when `reference_id` is not a UUID.

### 4.5 PATCH /filing-references/{reference_id}

Handler `update_filing_reference`. Request body `FilingReferenceUpdate` — every field optional:

`srn`, `challan_number`, `acknowledgement_number`, `payment_status`, `filing_status`, `approval_status`, `amount_due`, `amount_paid`, `paid_at`, `acknowledged_at`, `approved_at`, `resubmission_due_at`, `portal_reference`, `response_code`, `reason`, `notes` (same types and limits as in 4.2).

`reference_type`, `submitted_at` and `filing_id` are not in the schema and cannot be changed.

Behaviour as built:

- Only fields present in the body are applied (`model_dump(exclude_unset=True)`).
- Evidence is write-once (`EVIDENCE_FIELDS = ("srn", "challan_number", "acknowledgement_number")`). If the body contains one of these fields, the reference already holds a non-empty value for it, and the sent value differs (including `null` or a different string), the request is refused with 409 and detail `Filing evidence is append-only: <fields> is already recorded on this reference. Add a new filing reference for a resubmission.` Nothing is changed or committed. Re-sending the identical value is allowed. An empty field may be filled once.
- For the three status fields, which are `NOT NULL` in the database, a `null` is not rejected by the schema or the router; the commit would then violate the column constraint and, having no dedicated handler, would surface as the generic 500 body (not executed in this review).
- Non-null statuses are upper-cased.
- `mirror_evidence_to_filing` then copies non-empty identifiers to the parent `filing_register` row only where the filing's field is empty.
- One history row is written when `filing_status` changed (`event_type` `STATUS_CHANGED`) or, failing that, when at least one previously empty identifier was recorded (`EVIDENCE_RECORDED`). It carries `from_status`, `to_status` and the identifiers after the update. `event_at` is left null. Changes to other fields write no history row.

Response `FilingReferenceRead`. Status codes: 200; 403; 404 `Filing reference not found` (or `Filing record not found` if the parent is missing); 409 on an attempt to change recorded evidence; 422.

### 4.6 GET /filing-references/{reference_id}/history

Handler `list_reference_history`. Response `list[FilingReferenceHistoryRead]`, ordered by `created_at` descending. No pagination.

Status codes: 200; 404 `Filing reference not found`; 422.

### 4.7 POST /filing-references/{reference_id}/history

Handler `create_reference_history`. Request body `FilingReferenceHistoryCreate`:

| Field | Type | Required | Limit |
|---|---|---|---|
| `event_type` | string | Yes | 80 |
| `from_status` | string or null | No | 40 |
| `to_status` | string or null | No | 40 |
| `event_at` | datetime or null | No | — |
| `srn` | string or null | No | 80 |
| `challan_number` | string or null | No | 100 |
| `acknowledgement_number` | string or null | No | 120 |
| `notes` | string or null | No | — |

`event_type`, `from_status` and `to_status` are upper-cased. The row is stored as given: it is not checked against the reference's actual state and it does not change the reference.

Response `FilingReferenceHistoryRead` = the fields above plus `id` and `filing_reference_id`. Status codes: 201; 403; 404 `Filing reference not found`; 422.

---

## 5. Error behaviour as built

All errors pass through `backend/app/core/exceptions.py`. The body keeps FastAPI's `detail` and adds an `error` object.

| Status | `error.code` | Raised by | `detail` |
|---|---|---|---|
| 400 | `bad_request` | `get_tenant_context` | `X-Tenant-ID header is required` / `Invalid tenant ID` |
| 401 | `unauthorized` | `get_current_user` | `Authentication required` / `Invalid access token` / `Invalid user` |
| 403 | `forbidden` | `get_tenant_context` | `Tenant access denied` |
| 403 | `forbidden` | `require_admin` | `Filing reference administration permission required` |
| 404 | `not_found` | `get_tenant_context` | `Tenant not found` |
| 404 | `not_found` | router helpers | `Filing record not found` / `Filing reference not found` |
| 409 | `conflict` | `update_filing_reference` | `Filing evidence is append-only: ...` |
| 422 | `validation_error` | FastAPI / Pydantic | List of `{type, loc, msg}`; the rejected input is not echoed |
| 500 | `internal_error` | unhandled exception | `Internal server error` |

```json
{
  "detail": "Filing reference not found",
  "error": {
    "code": "not_found",
    "message": "Filing reference not found",
    "request_id": "<X-Request-ID of the call>"
  }
}
```

The only 409 is the evidence write-once guard on `PATCH`. There is no duplicate-SRN or status-transition check.

---

## 6. Example

Identifiers and numbers below are illustrative.

```http
POST /api/v1/filings/5b0e7a52-3c1d-4f6e-9a55-0c2f6d1e8a11/references HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 9f3c1c1e-2b7a-4a55-8d53-6a1f0f1b2c3d
Content-Type: application/json

{
  "srn": "AA1234567",
  "challan_number": "CH-0001",
  "payment_status": "paid",
  "filing_status": "submitted",
  "amount_due": "600.00",
  "amount_paid": "600.00",
  "submitted_at": "2026-09-30T10:15:00+05:30",
  "paid_at": "2026-09-30T10:18:00+05:30"
}
```

```json
{
  "reference_type": "PRIMARY",
  "srn": "AA1234567",
  "challan_number": "CH-0001",
  "acknowledgement_number": null,
  "payment_status": "PAID",
  "filing_status": "SUBMITTED",
  "approval_status": "PENDING",
  "amount_due": "600.00",
  "amount_paid": "600.00",
  "submitted_at": "2026-09-30T10:15:00+05:30",
  "paid_at": "2026-09-30T10:18:00+05:30",
  "acknowledged_at": null,
  "approved_at": null,
  "resubmission_due_at": null,
  "portal_reference": null,
  "response_code": null,
  "reason": null,
  "notes": null,
  "id": "0d6f3a8e-7f55-4c0b-b6a4-3f1f1c2d9e77",
  "filing_id": "5b0e7a52-3c1d-4f6e-9a55-0c2f6d1e8a11"
}
```

Amounts are `Decimal` in the schema; the frontend client types them as `string | null`. The exact timestamp offset in a response depends on the database session and was not observed.

A later status change:

```http
PATCH /api/v1/filing-references/0d6f3a8e-7f55-4c0b-b6a4-3f1f1c2d9e77 HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 9f3c1c1e-2b7a-4a55-8d53-6a1f0f1b2c3d
Content-Type: application/json

{
  "filing_status": "resubmission",
  "approval_status": "resubmission_required",
  "resubmission_due_at": "2026-10-15T23:59:00+05:30",
  "reason": "Attachment illegible"
}
```

This writes a history row `{"event_type": "STATUS_CHANGED", "from_status": "SUBMITTED", "to_status": "RESUBMISSION", ...}`. The status strings are whatever the caller sends; the API does not define them. A further `PATCH` with `{"srn": "AA7654321"}` on this reference would return 409, because an SRN is already recorded.

---

## 7. Related endpoints in the PR-021 router

Declared in `backend/app/api/v1/filings.py` (tag `filings`), read on 2026-10-03 while that file was being changed. They write or read PR-022 tables and are listed here for completeness; their contract belongs to [PR-021-filing-register](../PR-021-filing-register/README.md).

| Method | Path | Effect on PR-022 tables | Authorization |
|---|---|---|---|
| GET | `/api/v1/filings/register` | Adds `latest_reference_id`, `payment_status`, `approval_status` from the newest `filing_references` row per filing | Member |
| PATCH | `/api/v1/filings/{filing_id}` | Not a PR-022 table, but applies the same write-once rule to the filing's own `srn`, `challan_number`, `acknowledgement_number` (409 `Filing evidence is append-only: ...`) | Admin |
| POST | `/api/v1/filings/{filing_id}/resubmit` | Inserts a `RESUBMISSION` reference (`filing_status` `RESUBMITTED`, `srn` = payload or the filing's SRN) and a `REFERENCE_CREATED` history row; the filing's own identifiers are not changed; 409 `Filing is not awaiting resubmission` or `Resolve all resubmission issues before marking the filing resubmitted` | Admin |
| GET / POST | `/api/v1/filings/{filing_id}/resubmission-issues` | ROC remarks per filing (`filing_resubmission_issues`); not a PR-022 table | Member / Admin |
| GET | `/api/v1/filings/resubmission-issues` | Tenant-wide issue list | Member |
| PATCH | `/api/v1/filings/resubmission-issues/{issue_id}` | Issue status; sets `resolved_by_user_id` from the session | Admin |

---

## 8. Planned endpoints and changes

None of the following exists. Names are proposals.

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/api/v1/filing-references?limit=&offset=&filing_status=&reference_type=&from=&to=` | Pagination and further filters on the register | Planned |
| POST | `/api/v1/filing-references/{reference_id}/corrections` | Record a correction as a new linked reference with a mandatory reason, instead of overwriting | Planned |
| POST | `/api/v1/filing-references/{reference_id}/refresh` | Refresh status through the MCA adapter (PR-033) | Planned |
| POST | `/api/v1/filing-references/{reference_id}/documents` | Attach a challan or acknowledgement document held in PR-013 | Planned |
| GET | `/api/v1/filing-references/{reference_id}/documents` | List attached evidence documents | Planned |
| POST | `/api/v1/filing-references/{reference_id}/resubmission-task` | Raise a resubmission task in PR-016 | Planned |

Planned behaviour changes to existing routes: statuses are validated (422) and transitions checked (409); a `null` status on `PATCH` returns 422; duplicate SRN in a tenant returns 409; every field change writes history; read models expose `created_at`, `updated_at` and the actor; authorization moves to permission codes. (The write-once guard on recorded identifiers is already built; see 4.5.)

# PR-051-release-acceptance — API.md

## 1. Purpose

Reference for every route declared in `backend/app/api/v1/release_acceptance.py` as of 2026-10-03,
with request / response shapes taken from `backend/app/schemas/release_acceptance.py` and the
status codes the handlers raise. Nothing was executed; OpenAPI output was not generated in this review.

---

## 2. Base path and headers

- Router: `APIRouter(tags=["release-acceptance"])`, included in `backend/app/api/router.py`
  line 142 with `prefix=settings.api_prefix` (`/api/v1`).
- `Authorization: Bearer <access-jwt>` — resolved by `get_current_user` (401 on missing / invalid /
  expired token).
- `X-Tenant-ID: <tenant uuid>` — resolved by `get_tenant_context` (400 missing or malformed,
  404 unknown or inactive tenant, 403 non-member unless superuser).
- `Content-Type: application/json` on POST / PATCH.

---

## 3. Endpoint summary (router order)

| # | Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|---|
| 1 | GET | `/api/v1/release-acceptance` | List tenant acceptances with filters | tenant member | Built |
| 2 | POST | `/api/v1/release-acceptance` | Create acceptance | `require_admin` | Built |
| 3 | GET | `/api/v1/release-acceptance/history` | Tenant-wide history (latest 500) | tenant member | Built — declared before route 4, see §6 |
| 4 | GET | `/api/v1/release-acceptance/{acceptance_id}` | Read one acceptance | tenant member | Built |
| 5 | PATCH | `/api/v1/release-acceptance/{acceptance_id}` | Update acceptance fields / status | `require_admin` | Built |
| 6 | GET | `/api/v1/release-acceptance/{acceptance_id}/criteria` | List criteria | tenant member | Built |
| 7 | POST | `/api/v1/release-acceptance/{acceptance_id}/criteria` | Add criterion | `require_admin` | Built |
| 8 | GET | `/api/v1/release-acceptance/{acceptance_id}/decisions` | List decisions | tenant member | Built |
| 9 | POST | `/api/v1/release-acceptance/{acceptance_id}/decisions` | Add decision | `require_admin` | Built |
| 10 | GET | `/api/v1/release-acceptance/{acceptance_id}/evidence` | List evidence | tenant member | Built |
| 11 | POST | `/api/v1/release-acceptance/{acceptance_id}/evidence` | Add evidence reference | `require_admin` | Built |

`require_admin` = `context.membership_role in {"owner", "admin", "superuser"}`, else 403
`Release acceptance administration permission required`. No PR-047 permission code is checked.

---

## 4. Endpoint detail

### 4.1 `GET /release-acceptance` — `list_acceptances`

Query parameters: `q` (string, `ILIKE %q%` over `acceptance_code`, `release_reference`, `summary`),
`environment` (string, compared after `.upper()`), `status` (string, alias of handler parameter
`acceptance_status`, compared after `.upper()`). Ordered by `created_at` desc. No pagination.
Response `200 list[ReleaseAcceptanceRead]`.

### 4.2 `POST /release-acceptance` — `create_acceptance`

Body `ReleaseAcceptanceCreate`:

| Field | Type | Rule |
|---|---|---|
| `acceptance_code` | str | required, 2–100 chars, stored upper-cased |
| `release_reference` | str | required, 1–160 |
| `environment` | str | required, 1–80, stored upper-cased |
| `status` | str | default `DRAFT`, ≤40, stored upper-cased |
| `acceptance_score` | Decimal or null | 0 ≤ value ≤ 100 |
| `uat_start_date`, `uat_end_date` | date or null | no ordering check |
| `owner_reference`, `reviewer_reference`, `approver_reference` | str or null | ≤180 |
| `accepted_at`, `released_at` | datetime or null | client-supplied |
| `release_notes`, `summary`, `notes` | str or null | free text |

Responses: `201 ReleaseAcceptanceRead`; `409` `Acceptance code already exists` (IntegrityError on
`uq_release_acceptance_tenant_code`, session rolled back); `422` on validation. Side effect: one
`release_acceptance_history` row (`event_type=ACCEPTANCE_CREATED`, `subject_type=ACCEPTANCE`,
`subject_reference=<id>`, `to_status=<status>`).

### 4.3 `GET /release-acceptance/{acceptance_id}` — `get_acceptance`

Path `acceptance_id: UUID` (non-UUID → 422). `200 ReleaseAcceptanceRead`; `404`
`Release acceptance not found` when the id is absent or belongs to another tenant.

### 4.4 `PATCH /release-acceptance/{acceptance_id}` — `update_acceptance`

Body `ReleaseAcceptanceUpdate`: every field of `ReleaseAcceptanceCreate` except `acceptance_code`,
`release_reference`, `environment`; all optional; `model_dump(exclude_unset=True)` so omitted fields
are untouched and explicit `null` clears a nullable field. `status` is upper-cased when non-empty.
`200 ReleaseAcceptanceRead`; `403`; `404`; `422`. Side effect: history row
`ACCEPTANCE_STATUS_CHANGED` with `from_status` / `to_status` only when the status value changed.

### 4.5 Criteria — `list_criteria`, `create_criterion`

Parent is loaded with `get_acceptance_or_404` first. List ordered by `category`, `criterion_name`.
Body `ReleaseAcceptanceCriterionCreate`:

| Field | Type | Rule |
|---|---|---|
| `criterion_code` | str | required, 1–120, upper-cased |
| `criterion_name` | str | required, 2–300 |
| `category` | str | required, ≤80, upper-cased |
| `status` | str | default `NOT_TESTED`, upper-cased |
| `required` | str | default `YES`, ≤10, upper-cased |
| `expected_result`, `actual_result`, `notes` | str or null | free text |
| `evidence_reference` | str or null | ≤240 |
| `defect_reference`, `blocker_reference`, `waiver_reference`, `tester_reference` | str or null | ≤180 |

Response `ReleaseAcceptanceCriterionRead` = create fields + `id`, `acceptance_id`. `201` / `200`,
`403`, `404`, `422`. No history row.

### 4.6 Decisions — `list_decisions`, `create_decision`

List ordered by `created_at` desc. Body `ReleaseAcceptanceDecisionCreate`: `decision_type` (str,
≤80, upper-cased), `decision_status` (default `PENDING`, upper-cased), `decision_by_reference`
(≤180), `decided_at` (datetime), `comments`, `conditions`. Response `ReleaseAcceptanceDecisionRead`
adds `id`, `acceptance_id`. No history row; no approver / owner comparison.

### 4.7 Evidence — `list_evidence`, `create_evidence`

List ordered by `created_at` desc. Body `ReleaseAcceptanceEvidenceCreate`: `evidence_type` (≤80,
upper-cased), `evidence_name` (2–280), `reference` (≤300), `checksum_reference` (≤180),
`captured_at`, `captured_by_reference` (≤180), `metadata_json` (str — stored as text, not parsed),
`notes`. Response `ReleaseAcceptanceEvidenceRead` adds `id`, `acceptance_id`. No update or delete
route exists, which is the only immutability guarantee.

### 4.8 `GET /release-acceptance/history` — `list_history`

No parameters. Filters `tenant_id`, orders by `created_at` desc, `.limit(500)`. Response
`list[ReleaseAcceptanceHistoryRead]` (`id`, `event_type`, `subject_type`, `subject_reference`,
`actor_reference`, `event_at`, `from_status`, `to_status`, `details_json`, `notes`). See §6.

---

## 5. Error behaviour as built

Handlers raise `HTTPException`; `backend/app/core/exceptions.py` renders every error as:

```json
{
  "detail": "Release acceptance not found",
  "error": {"code": "not_found", "message": "Release acceptance not found", "request_id": "3f0c…"}
}
```

Codes used by this module: `400 bad_request` (tenant header), `401 unauthorized`, `403 forbidden`,
`404 not_found`, `409 conflict`, `422 validation_error` (body or path), `500 internal_error`
(generic body, no stack). `request_id` comes from `X-Request-ID` middleware.

---

## 6. Route order: `/history`

Starlette tests routes in declaration order, and the pattern `/release-acceptance/{acceptance_id}`
would match the literal segment `history` (then fail UUID coercion with 422). The generator script
`scripts/P051.ps1` originally declared `list_history` last; the working tree now declares it as
route 3, before `get_acceptance`, with the comment
`# Registered before /{acceptance_id} so "history" is not parsed as an id.` A regression test,
`backend/tests/test_route_order.py::test_no_fixed_path_is_shadowed_by_an_earlier_parameterised_route`,
asserts statically over `api_router` that no fixed path is shadowed by an earlier parameterised
route. This is a static reading of the source; neither the route nor the test was executed in this
review. The frontend client does not call this route. A per-record ledger
(`/release-acceptance/{acceptance_id}/history`) still needs an `acceptance_id` column on
`release_acceptance_history` (see `DATABASE.md`).

---

## 7. Examples (real field names)

Request:

```http
POST /api/v1/release-acceptance/5d2c1b9e-0a4f-4e1d-9c3b-7a6f8e2d1c00/criteria HTTP/1.1
Authorization: Bearer eyJ…
X-Tenant-ID: 0b1f3a7c-5e2d-4c8a-9f61-2d4e6a8c0b13
Content-Type: application/json

{
  "criterion_code": "sec-001",
  "criterion_name": "PR-056 security audit reviewed with no open High findings",
  "category": "security",
  "status": "fail",
  "required": "yes",
  "expected_result": "pr056-security-auth-hardening.json has 0 HIGH",
  "actual_result": "1 HIGH (PRIVILEGED_ROUTE, notifications.py; decision pending), 7 LOW, 55 INFO",
  "evidence_reference": "docs/audits/pr056-security-auth-hardening.md",
  "tester_reference": "security-reviewer"
}
```

Response `201 Created`:

```json
{
  "id": "9e7a4c21-1f3b-4d8e-b5a0-6c2d8f1e3a77",
  "acceptance_id": "5d2c1b9e-0a4f-4e1d-9c3b-7a6f8e2d1c00",
  "criterion_code": "SEC-001",
  "criterion_name": "PR-056 security audit reviewed with no open High findings",
  "category": "SECURITY",
  "status": "FAIL",
  "required": "YES",
  "expected_result": "pr056-security-auth-hardening.json has 0 HIGH",
  "actual_result": "1 HIGH (PRIVILEGED_ROUTE, notifications.py; decision pending), 7 LOW, 55 INFO",
  "evidence_reference": "docs/audits/pr056-security-auth-hardening.md",
  "defect_reference": null,
  "blocker_reference": null,
  "waiver_reference": null,
  "tester_reference": "security-reviewer",
  "notes": null
}
```

Duplicate acceptance code, `409 Conflict`:

```json
{"detail": "Acceptance code already exists",
 "error": {"code": "conflict", "message": "Acceptance code already exists", "request_id": "…"}}
```

Note: `acceptance_score` is a `Decimal` and serialises as a JSON string (the frontend type is
`string | null`).

---

## 8. Planned endpoints

| Method | Path | Purpose | Status |
|---|---|---|---|
| PATCH / DELETE | `/release-acceptance/{acceptance_id}/criteria/{criterion_id}` | update outcome, waive, supersede | Planned |
| PATCH | `/release-acceptance/{acceptance_id}/decisions/{decision_id}` | conclude a `PENDING` decision | Planned |
| GET | `/release-acceptance/{acceptance_id}/history` | per-record ledger | Planned |
| POST | `/release-acceptance/{acceptance_id}/transition` | guarded status change with server-set timestamps and score | Planned |
| GET | `/release-acceptance/{acceptance_id}/summary` | derived counts (required / passed / failed / waived / blocked) | Planned |
| — | pagination (`limit`, `offset` or cursor) on all list routes | per `docs/api/pagination.md` | Planned |

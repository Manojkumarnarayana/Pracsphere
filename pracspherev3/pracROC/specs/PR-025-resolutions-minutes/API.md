# PR-025-resolutions-minutes — API.md

## 1. Purpose

This document describes the HTTP API of **PR-025 — Resolutions & Minutes** as declared in `backend/app/api/v1/resolutions.py`, with request and response fields taken from `backend/app/schemas/resolutions.py`. Planned endpoints are listed separately and are not implemented. Nothing was executed in this review; behaviour is read from the code.

---

## 2. Base path and headers

The router is created as `APIRouter(tags=["resolutions"])` and registered in `backend/app/api/router.py` with `prefix=settings.api_prefix`, so every path below starts with `/api/v1`.

| Header | Required | Purpose |
|---|---|---|
| `Authorization: Bearer <access token>` | Yes | Resolved by `get_current_user`; missing or invalid → 401 |
| `X-Tenant-ID: <tenant uuid>` | Yes | Resolved by `get_tenant_context`; missing or malformed → 400, unknown or inactive tenant → 404, caller not a member (and not a superuser) → 403 |
| `Content-Type: application/json` | On `POST` / `PATCH` | Request bodies are JSON |

---

## 3. Endpoint summary

Listed in router order. "Member" means any member of the tenant (only `get_tenant_context`). "Admin" means the handler calls the local `require_admin(context)`, which allows `membership_role` in `{owner, admin, superuser}`. No route uses `require_permission` or `require_permission_code`.

| Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|
| GET | `/api/v1/resolutions` | List resolutions of the tenant | Member | Built |
| POST | `/api/v1/resolutions` | Create a resolution | Admin | Built |
| GET | `/api/v1/resolutions/{resolution_id}` | Read one resolution | Member | Built |
| PATCH | `/api/v1/resolutions/{resolution_id}` | Partially update a resolution; wording of a record needs `revision_note` | Admin | Built |
| GET | `/api/v1/meetings/{meeting_id}/minutes` | Read the minutes of a meeting (or `null`) | Member | Built |
| POST | `/api/v1/meetings/{meeting_id}/minutes` | Create the minutes of a meeting | Admin | Built |
| PATCH | `/api/v1/minutes/{minutes_id}` | Update minutes; text of approved / signed minutes needs `revision_note` | Admin | Built |
| GET | `/api/v1/meetings/{meeting_id}/minutes/versions` | List version snapshots of a meeting's minutes | Member | Built |
| GET | `/api/v1/meetings/{meeting_id}/minutes/comments` | List review comments | Member | Built |
| POST | `/api/v1/meetings/{meeting_id}/minutes/comments` | Add a review comment | Admin | Built |
| PATCH | `/api/v1/minutes-comments/{comment_id}` | Change a comment's status (resolve / reopen) | Admin | Built |
| GET | `/api/v1/resolutions/{resolution_id}/history` | List history of a resolution | Member | Built |
| POST | `/api/v1/resolutions/{resolution_id}/history` | Append a manual history entry | Admin | Built |

There is no `DELETE` route, no minutes list across meetings and no `GET /api/v1/minutes/{minutes_id}`.

---

## 4. Resolutions

### 4.1 `GET /api/v1/resolutions`

| Query parameter | Type | Behaviour |
|---|---|---|
| `entity_id` | UUID, optional | Filters `Resolution.entity_id` |
| `meeting_id` | UUID, optional | Filters `Resolution.meeting_id` |
| `status` | string, optional (alias of `resolution_status`) | Upper-cased, then exact match on `Resolution.status` |

Response `200`: `list[ResolutionRead]`, ordered by `created_at` descending. No pagination, limit or total count.

### 4.2 `POST /api/v1/resolutions`

Request body `ResolutionCreate`:

| Field | Type | Required | Constraint / default |
|---|---|---|---|
| `entity_id` | UUID | Yes | Must exist in the caller's tenant |
| `meeting_id` | UUID \| null | No | If given: must exist in the tenant and have the same `entity_id` |
| `resolution_number` | string \| null | No | max 80 |
| `resolution_type` | string | Yes | max 80; stored upper-cased |
| `resolution_class` | string \| null | No | max 60; stored upper-cased |
| `subject` | string | Yes | 2–300 characters |
| `resolution_text` | string \| null | No | — |
| `passed_on`, `effective_from` | date \| null | No | — |
| `voting_method` | string \| null | No | max 80; stored upper-cased |
| `votes_for`, `votes_against`, `votes_abstained` | string \| null | No | max 80 each; free text |
| `result` | string | No | max 40; default `PENDING`; stored upper-cased |
| `filing_required` | boolean | No | default `false` |
| `form_code` | string \| null | No | max 80; stored upper-cased |
| `status` | string | No | max 40; default `DRAFT`; stored upper-cased |
| `notes` | string \| null | No | — |
| `appointment` | object \| null | No | `{professional_id, appointment_type, term_start?}`: a professional from the PR-011 master that the resolution appoints. Not part of `ResolutionRead`. |

Response `201`: `ResolutionRead` — all `ResolutionCreate` fields except `appointment`, plus `id`, `version_number` (set to `1`), `created_at`, `updated_at`. Side effect: one `resolution_history` row with `event_type = RESOLUTION_CREATED`, `to_status`, `version_number = 1` and `actor_name`.

When `appointment` is given, the same transaction adds a `professional_entity_appointments` row for the resolution's entity: `appointment_type` upper-cased, `appointment_date = passed_on`, `term_start` = the given value, else `effective_from`, else `passed_on`; `status = ACTIVE` when `result = PASSED`, otherwise `PROPOSED`; `adt1_status = PENDING` when the resolution requires an `ADT-1` filing; `related_resolution_reference` = number and subject. It also writes a `security_audit_events` row (`PROFESSIONAL_APPOINTED_BY_RESOLUTION`, module `PROFESSIONALS`). The standard "Appointment of Statutory Auditor" resolution declares an `appointee` (`GET /document-templates/standard-resolutions`), so the Record Resolution dialogs pick the auditor from the master (or add one) instead of typing the firm name and FRN.

Errors: `403` not admin · `400` `Invalid entity` · `404` `Meeting not found` · `400` `Meeting does not belong to entity` · `400` `Invalid professional` (not in the tenant) · `422` professional not `ACTIVE` · `409` the professional already holds an `ACTIVE` or `PROPOSED` appointment of that type for the entity · `422` validation.

### 4.3 `GET /api/v1/resolutions/{resolution_id}`

Response `200`: `ResolutionRead`. `404` `Resolution not found` when the id does not exist in the caller's tenant.

### 4.4 `PATCH /api/v1/resolutions/{resolution_id}`

Request body `ResolutionUpdate` — every field optional; only fields present in the body are applied (`exclude_unset`):

`resolution_number`, `subject` (2–300), `resolution_text`, `passed_on`, `effective_from`, `voting_method`, `votes_for`, `votes_against`, `votes_abstained`, `result`, `filing_required`, `form_code`, `status`, `notes`, and `revision_note` (max 1000, not stored on the resolution).

Behaviour, in order:

1. `voting_method`, `result`, `form_code` and `status` are upper-cased when non-empty; an explicit `null` `subject` is ignored.
2. If `subject` or `resolution_text` would change ("content change"):
   - when the resolution is a **record** — `status` in `FINAL`, `FINALISED`, `FINALIZED`, `APPROVED`, `PASSED`, `SIGNED`, `FILED`, `PUBLISHED`, `CLOSED`, or `result` in `PASSED`, `REJECTED`, `WITHDRAWN`, `LAPSED` — and no non-blank `revision_note` is given → `409`;
   - otherwise a `CONTENT_REVISED` history row stores `previous_subject`, `previous_resolution_text`, the old `version_number`, the note and `actor_name`, and `version_number` is incremented. This also happens for drafts.
3. Fields are applied. If `status` changed, a `STATUS_CHANGED` row is written with `from_status` / `to_status`.

`resolution_type`, `resolution_class`, `meeting_id` and `entity_id` cannot be changed. Response `200`: `ResolutionRead`. Errors: `403`, `404` `Resolution not found`, `409` (record wording without note), `422`.

---

## 5. Minutes

### 5.1 `GET /api/v1/meetings/{meeting_id}/minutes`

Response model `MinutesRead | None`: `200` with the minutes object, or `200` with a JSON `null` body when the meeting has no minutes. `404` `Meeting not found` when the meeting is not in the caller's tenant.

### 5.2 `POST /api/v1/meetings/{meeting_id}/minutes`

Request body `MinutesCreate`:

| Field | Type | Constraint / default |
|---|---|---|
| `minutes_text` | string \| null | — |
| `draft_status` | string | max 40; default `DRAFT`; stored upper-cased |
| `review_status` | string | max 40; default `PENDING`; stored upper-cased |
| `approval_status` | string | max 40; default `PENDING`; stored upper-cased |
| `signing_status` | string | max 40; default `UNSIGNED`; stored upper-cased |
| `approved_on`, `signed_on` | date \| null | — |
| `signatory_name` | string \| null | max 240 |
| `document_reference` | string \| null | max 160 |
| `notes` | string \| null | — |
| `ai_source_reference` | string \| null | max 120; reference of the AI drafting job, if any |

If `ai_source_reference` is set, `approval_status` is `APPROVED` and `review_status` is not one of `REVIEWED`, `APPROVED`, `COMPLETED` → `409` `AI-drafted minutes need a recorded human review before approval`.

Response `201`: `MinutesRead` (the fields above plus `id`, `meeting_id`, `version_number = 1`, `created_at`, `updated_at`). Side effect: a `MINUTES_CREATED` snapshot in `meeting_minutes_versions`. Errors: `403`, `404` `Meeting not found`, `409` (AI guard, or `Minutes already exist for this meeting` on any `IntegrityError` at flush), `422`.

### 5.3 `PATCH /api/v1/minutes/{minutes_id}`

Request body `MinutesUpdate` — the eleven fields above, all optional, plus `revision_note` (max 1000).

Behaviour, in order:

1. Status fields are upper-cased; an explicit `null` status is dropped (treated as unchanged). A recorded `ai_source_reference` cannot be cleared.
2. Minutes are a **record** when `signing_status = SIGNED` or `approval_status = APPROVED`. Changing `minutes_text` of a record without a non-blank `revision_note` → `409`.
3. Changing the text of a record with a note is a **revision**: status fields, `approved_on` and `signed_on` in the request are discarded, and the row is reset to `DRAFT` / `PENDING` / `PENDING` / `UNSIGNED` with both dates cleared.
4. Outside a revision, moving AI-sourced minutes to `APPROVED` while the resulting `review_status` is not `REVIEWED`, `APPROVED` or `COMPLETED` → `409`.
5. An empty effective change returns the row unchanged. Rows with `version_number` null first get a `BASELINE` snapshot at version 1.
6. A text change increments `version_number`. A snapshot is appended with `event_type` `REVISION_STARTED`, `TEXT_UPDATED`, `STATUS_CHANGED` or `DETAILS_UPDATED`, the `change_note` and the actor.

No ordering between draft, review, approval and signing is enforced. Response `200`: `MinutesRead`. Errors: `403`, `404` `Minutes not found`, `409`, `422`.

### 5.4 `GET /api/v1/meetings/{meeting_id}/minutes/versions`

Response `200`: `list[MinutesVersionRead]` ordered by `version_number` then `created_at`, both descending. Fields: `id`, `minutes_id`, `meeting_id`, `version_number`, `event_type`, `minutes_text`, the four statuses, `approved_on`, `signed_on`, `signatory_name`, `document_reference`, `change_note`, `changed_by_name`, `created_at`. `404` `Meeting not found`.

### 5.5 `GET /api/v1/meetings/{meeting_id}/minutes/comments`

Response `200`: `list[MinutesCommentRead]` ordered by `created_at` descending. Fields: `id`, `minutes_id`, `meeting_id`, `author_name`, `comment_text`, `status`, `resolved_at`, `resolved_by_name`, `created_at`. `404` `Meeting not found`.

### 5.6 `POST /api/v1/meetings/{meeting_id}/minutes/comments`

Body `MinutesCommentCreate`: `comment_text` (1–4000, stored trimmed). The comment is attributed to the caller (`author_user_id`, `author_name`) and starts `OPEN`. Response `201`: `MinutesCommentRead`. Errors: `403`, `404` `Meeting not found`, `404` `Minutes not found` (meeting has no minutes yet), `422`.

### 5.7 `PATCH /api/v1/minutes-comments/{comment_id}`

Body `MinutesCommentUpdate`: `status` (string, max 40, required; upper-cased). `RESOLVED` sets `resolved_at` (UTC now) and `resolved_by_name`; any other value clears both. Response `200`: `MinutesCommentRead`. Errors: `403`, `404` `Comment not found`, `422`.

---

## 6. Resolution history

### 6.1 `GET /api/v1/resolutions/{resolution_id}/history`

Response `200`: `list[ResolutionHistoryRead]`, ordered by `created_at` descending. Fields: `id`, `resolution_id`, `event_type`, `from_status`, `to_status`, `event_at`, `notes`, `version_number`, `previous_subject`, `previous_resolution_text`, `actor_name`, `created_at`. `404` `Resolution not found`.

### 6.2 `POST /api/v1/resolutions/{resolution_id}/history`

Body `ResolutionHistoryCreate`: `event_type` (required, max 80), `from_status` (max 40), `to_status` (max 40), `event_at` (datetime), `notes`. `event_type`, `from_status` and `to_status` are stored upper-cased; `actor_name` is taken from the caller. The entry does not change the resolution. Response `201`: `ResolutionHistoryRead`. Errors: `403`, `404` `Resolution not found`, `422`.

---

## 7. Error behaviour as built

Errors are shaped by `backend/app/core/exceptions.py`: the body keeps FastAPI's `detail` and adds `error { code, message, request_id }`.

| Status | `error.code` | Raised when |
|---|---|---|
| 400 | `bad_request` | `X-Tenant-ID header is required`, `Invalid tenant ID`, `Invalid entity`, `Meeting does not belong to entity` |
| 401 | `unauthorized` | `Authentication required`, `Invalid access token`, `Invalid user` |
| 403 | `forbidden` | `Tenant access denied`, `Resolution administration permission required` |
| 404 | `not_found` | `Tenant not found`, `Resolution not found`, `Meeting not found`, `Minutes not found`, `Comment not found` |
| 409 | `conflict` | `Minutes already exist for this meeting`; record wording changed without a revision note (resolution or minutes); `AI-drafted minutes need a recorded human review before approval` |
| 422 | `validation_error` | Body or parameter fails the Pydantic schema; `detail` is a list of `{type, loc, msg}` |
| 500 | `internal_error` | Unhandled exception. By reading the code, a resolution `PATCH` that sets `status`, `result` or `filing_required` to `null` passes the schema and would fail at commit — not executed in this review |

---

## 8. Examples

Create a resolution linked to a meeting:

```http
POST /api/v1/resolutions HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7b1f6c0e-3a55-4c0e-9a57-2f0d6c1e4a10
Content-Type: application/json

{
  "entity_id": "0c7a2c5e-8a41-4f0b-b6f2-0d6b7b0f9a01",
  "meeting_id": "5f0e9f8a-1c2d-4e3f-8a9b-7c6d5e4f3a21",
  "resolution_number": "BR/2026-27/004",
  "resolution_type": "board",
  "subject": "Approval of financial statements",
  "resolution_text": "RESOLVED THAT the financial statements ... be and are hereby approved.",
  "voting_method": "show_of_hands",
  "filing_required": false
}
```

```json
{
  "meeting_id": "5f0e9f8a-1c2d-4e3f-8a9b-7c6d5e4f3a21",
  "entity_id": "0c7a2c5e-8a41-4f0b-b6f2-0d6b7b0f9a01",
  "resolution_number": "BR/2026-27/004",
  "resolution_type": "BOARD",
  "resolution_class": null,
  "subject": "Approval of financial statements",
  "resolution_text": "RESOLVED THAT the financial statements ... be and are hereby approved.",
  "passed_on": null,
  "effective_from": null,
  "voting_method": "SHOW_OF_HANDS",
  "votes_for": null,
  "votes_against": null,
  "votes_abstained": null,
  "result": "PENDING",
  "filing_required": false,
  "form_code": null,
  "status": "DRAFT",
  "notes": null,
  "id": "a3d2b1c0-9e8f-4a7b-8c6d-5e4f3a2b1c0d",
  "version_number": 1,
  "created_at": "2026-10-03T09:15:02.114Z",
  "updated_at": "2026-10-03T09:15:02.114Z"
}
```

Revise the text of signed minutes (starts a new draft version):

```http
PATCH /api/v1/minutes/2e4c6a80-1b3d-4f5e-8a7c-9d0e1f2a3b4c HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 7b1f6c0e-3a55-4c0e-9a57-2f0d6c1e4a10
Content-Type: application/json

{ "minutes_text": "Corrected text ...", "revision_note": "Typo in item 3" }
```

The same request without `revision_note`:

```json
{
  "detail": "Approved or signed minutes are a record. Provide a revision note to start a new draft version; the signed version is kept.",
  "error": {
    "code": "conflict",
    "message": "Approved or signed minutes are a record. Provide a revision note to start a new draft version; the signed version is kept.",
    "request_id": "<request id>"
  }
}
```

Identifiers, timestamps and the resolution number are illustrative.

---

## 9. Planned endpoints (not implemented)

Proposals for the target state; none exists in the router.

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/api/v1/resolutions?limit=&offset=` | Paginated list with type, class, result, filing-required and date filters | Planned |
| POST | `/api/v1/resolutions/{resolution_id}/pass` · `/reject` · `/supersede` | Lifecycle transitions with validation | Planned |
| GET | `/api/v1/minutes/{minutes_id}` and `/api/v1/minutes` | Read by id; list minutes across meetings | Planned |
| POST | `/api/v1/minutes/{minutes_id}/submit-review` · `/approve` · `/sign` | Maker-checker workflow actions recording the acting user and blocking on open comments | Planned |
| GET / POST / PATCH | `/api/v1/resolution-templates`, `/api/v1/resolution-clauses` | Reusable clause and template library | Planned |
| POST | `/api/v1/resolutions/{resolution_id}/event-filing` | Open the linked event filing for a filing-required resolution | Planned |

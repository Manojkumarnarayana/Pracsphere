# PR-043-ai-drafting — API.md

## 1. Purpose

Reference for the nine HTTP endpoints declared in `backend/app/api/v1/ai_drafting.py` (router tag `ai-drafting`, included in `backend/app/api/router.py` with prefix `settings.api_prefix` = `/api/v1`), the request and response schemas in `backend/app/schemas/ai_drafting.py`, the error behaviour inherited from `backend/app/core/exceptions.py`, and the endpoints the target design still needs. Status codes are those raised in the source; none were exercised in this review.

---

## 2. Base path and headers

```text
Base path:  /api/v1
Headers:    Authorization: Bearer <access token>     (get_current_user)
            X-Tenant-ID: <tenant uuid>               (get_tenant_context)
            Content-Type: application/json           (POST / PATCH)
```

`get_tenant_context` returns 400 when `X-Tenant-ID` is missing or malformed, 404 when the tenant is unknown or inactive, 403 when the user is not a member (a superuser bypasses membership; when they have no membership in the tenant, `membership_role = "superuser"`). The response carries `X-Request-ID`.

Authorization as built: every handler needs tenant membership; the five write handlers additionally call `require_admin(context)`, which raises 403 `AI drafting administration permission required` unless `membership_role` is `owner`, `admin` or `superuser`. No permission code is checked.

---

## 3. Endpoint summary (router order)

| Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|
| GET | `/ai-drafting/jobs` | List jobs with filters | Member | Built |
| POST | `/ai-drafting/jobs` | Create a drafting job (+ history row) | Admin | Built |
| GET | `/ai-drafting/jobs/{job_id}` | Read one job | Member | Built |
| PATCH | `/ai-drafting/jobs/{job_id}` | Update provenance / status / review fields (+ history on status change) | Admin | Built |
| GET | `/ai-drafting/jobs/{job_id}/versions` | List versions of a job | Member | Built |
| POST | `/ai-drafting/jobs/{job_id}/versions` | Create a version | Admin | Built |
| PATCH | `/ai-drafting/versions/{version_id}` | Update a version (+ history and reviewer on status change) | Admin | Built |
| GET | `/ai-drafting/jobs/{job_id}/history` | List history events | Member | Built |
| POST | `/ai-drafting/jobs/{job_id}/history` | Append a manual history event | Admin | Built |

No list endpoint accepts `limit`, `offset` or a cursor (PR-057 findings `UNBOUNDED_QUERY` and `PAGINATION` for this file).

---

## 4. Endpoint detail

### 4.1 `GET /ai-drafting/jobs` — `list_jobs`

Query parameters (all optional): `q: str` (ilike `%q%` on `title`, `template_reference`, `source_reference_id`, `model_name`), `entity_id: UUID`, `drafting_type: str` (compared upper-cased), `status: str` (alias of parameter `job_status`, upper-cased), `review_status: str` (upper-cased). Always filtered on `tenant_id = context.tenant.id`; ordered `created_at desc`. Response `200 list[AiDraftingJobRead]`.

### 4.2 `POST /ai-drafting/jobs` — `create_job`

Request `AiDraftingJobCreate`:

| Field | Type | Rules |
|---|---|---|
| `entity_id` | UUID, optional | Must exist in the caller's tenant, else 400 `Invalid entity` |
| `drafting_type` | str | required, 2–100 chars, stored upper-cased |
| `title` | str | required, 2–320 chars |
| `template_reference` | str, optional | ≤ 180 |
| `source_reference_type` / `source_reference_id` | str, optional | ≤ 80 / ≤ 180 |
| `instruction_text`, `context_json`, `variables_json` | str, optional | free text; JSON is not validated |
| `provider_name`, `model_name` | str, optional | ≤ 120 |
| `prompt_version`, `schema_version` | str, optional | ≤ 80 |
| `status` | str | default `QUEUED`, ≤ 40, stored upper-cased |
| `review_status` | str | default `PENDING`, ≤ 40, stored upper-cased |
| `started_at`, `completed_at`, `reviewed_at` | datetime, optional | stored as sent |
| `reviewer_reference`, `output_document_reference` | str, optional | ≤ 180 |
| `error_message`, `notes` | str, optional | free text |

Side effect: one `ai_drafting_history` row `event_type = DRAFTING_JOB_CREATED`, `to_status = <status>`. Response `201 AiDraftingJobRead`. Errors: 400 invalid entity, 403 not admin, 422 validation.

As built, a client may create a job directly as `status = APPROVED`, `review_status = APPROVED`; see §7 for the target restriction.

### 4.3 `GET /ai-drafting/jobs/{job_id}` — `get_job`

Response `200 AiDraftingJobRead`; 404 `AI drafting job not found` when the id is absent or belongs to another tenant.

### 4.4 `PATCH /ai-drafting/jobs/{job_id}` — `update_job`

Request `AiDraftingJobUpdate` (all optional, `exclude_unset`): `provider_name`, `model_name`, `prompt_version`, `schema_version`, `status`, `review_status`, `started_at`, `completed_at`, `reviewed_at`, `reviewer_reference`, `output_document_reference`, `error_message`, `notes`. `title`, `drafting_type`, `entity_id`, `instruction_text`, `context_json`, `variables_json`, `template_reference`, `source_reference_*` cannot be changed. `status` / `review_status` are upper-cased when non-empty strings. If `status` changed, a `DRAFTING_STATUS_CHANGED` history row is written (`from_status`, `to_status`; `event_at` null). A `review_status` change writes nothing. Response `200 AiDraftingJobRead`; 403, 404, 422.

Static-reading note: an explicit `"status": null` or `"review_status": null` is neither rejected nor dropped; it is assigned to a `NOT NULL` column and the commit's `IntegrityError` is unhandled, so the platform's unhandled-exception handler would answer 500 `internal_error`. Not executed.

### 4.5 `GET /ai-drafting/jobs/{job_id}/versions` — `list_versions`

Resolves the job in-tenant first (404), then returns `200 list[AiDraftingVersionRead]` filtered on `tenant_id` and `job_id`, ordered `version_number asc`.

### 4.6 `POST /ai-drafting/jobs/{job_id}/versions` — `create_version`

Request `AiDraftingVersionCreate`:

| Field | Type | Rules |
|---|---|---|
| `version_number` | int | required, ≥ 1, unique per job |
| `status` | str | default `GENERATED`, ≤ 40, upper-cased |
| `generated_text`, `edited_text`, `final_text`, `change_summary`, `notes` | str, optional | free text |
| `editor_reference`, `reviewer_reference`, `document_reference` | str, optional | ≤ 180 |
| `export_reference` | str, optional | ≤ 220 |

Response `201 AiDraftingVersionRead`. Errors: 403, 404 job, 409 `Draft version number already exists for job` (IntegrityError on `uq_ai_drafting_version_job_number`, rolled back), 422. The server does not compute the next version number; the client must.

### 4.7 `PATCH /ai-drafting/versions/{version_id}` — `update_version`

Request `AiDraftingVersionUpdate` (all optional): `status`, `edited_text`, `final_text`, `change_summary`, `editor_reference`, `reviewer_reference`, `document_reference`, `export_reference`, `notes`. A null `status` is dropped ("no change"); a non-empty one is upper-cased. If the status changed: when `reviewer_reference` was not in the payload and `context.user` is set, `reviewer_reference = str(context.user.id)`; a history row `DRAFT_VERSION_STATUS_CHANGED` is written with `from_status`, `to_status`, `event_at = now (UTC)`, `related_reference_type = VERSION`, `related_reference_id = <version id>`, `notes = "Version <n>"`. The version is looked up by id and `tenant_id` only (not via the job). Response `200 AiDraftingVersionRead`; 403, 404 `AI drafting version not found`, 422. No guard prevents editing an `APPROVED` version.

### 4.8 `GET /ai-drafting/jobs/{job_id}/history` — `list_history`

Resolves the job (404), returns `200 list[AiDraftingHistoryRead]` ordered `created_at desc`.

### 4.9 `POST /ai-drafting/jobs/{job_id}/history` — `create_history`

Request `AiDraftingHistoryCreate`: `event_type` (str, required, ≤ 80, upper-cased), `from_status`, `to_status` (≤ 40, upper-cased when present), `event_at` (datetime), `related_reference_type` (≤ 80), `related_reference_id` (≤ 180), `notes`. Response `201 AiDraftingHistoryRead`; 403, 404, 422. No allow-list; no actor is stored.

---

## 5. Response models

- `AiDraftingJobRead` = all `AiDraftingJobCreate` fields + `id: UUID` + `created_at: datetime | None`. `tenant_id` and `updated_at` are not returned.
- `AiDraftingVersionRead` = `AiDraftingVersionCreate` fields + `id`, `job_id`, `created_at`.
- `AiDraftingHistoryRead` = `AiDraftingHistoryCreate` fields + `id`, `job_id`, `created_at`.

---

## 6. Error behaviour as built

Every error passes through `backend/app/core/exceptions.py`:

```json
{
  "detail": "AI drafting job not found",
  "error": {"code": "not_found", "message": "AI drafting job not found", "request_id": "6f1c…"}
}
```

Codes used by this router: `bad_request` (400 invalid entity), `forbidden` (403), `not_found` (404), `conflict` (409 duplicate version), `validation_error` (422; `detail` is a list of `{type, loc, msg}` with the submitted value removed), `internal_error` (500, generic message).

---

## 7. Example

```http
POST /api/v1/ai-drafting/jobs HTTP/1.1
Authorization: Bearer eyJhbGciOi...
X-Tenant-ID: 2b7e8c3a-5f1d-4c2e-9a0b-7d6e5f4c3b2a
Content-Type: application/json

{
  "entity_id": "9c1f2d3e-4b5a-4c6d-8e7f-0a1b2c3d4e5f",
  "drafting_type": "notice",
  "title": "Notice of Board Meeting - 15 Oct 2026",
  "template_reference": "NOTICE_BOARD_MEETING_v3",
  "source_reference_type": "MEETING",
  "source_reference_id": "7a8b9c0d-1e2f-4a3b-8c4d-5e6f7a8b9c0d",
  "instruction_text": "Formal tone. Include video-conference option. Refer to Companies Act 2013 provisions.",
  "variables_json": "{\"meeting_date\": \"2026-10-15\", \"meeting_time\": \"11:00\"}"
}
```

```http
HTTP/1.1 201 Created
X-Request-ID: 6f1c0b2e-...

{
  "id": "e4d3c2b1-a098-4765-b432-10fedcba9876",
  "entity_id": "9c1f2d3e-4b5a-4c6d-8e7f-0a1b2c3d4e5f",
  "drafting_type": "NOTICE",
  "title": "Notice of Board Meeting - 15 Oct 2026",
  "template_reference": "NOTICE_BOARD_MEETING_v3",
  "source_reference_type": "MEETING",
  "source_reference_id": "7a8b9c0d-1e2f-4a3b-8c4d-5e6f7a8b9c0d",
  "instruction_text": "Formal tone. Include video-conference option. Refer to Companies Act 2013 provisions.",
  "context_json": null,
  "variables_json": "{\"meeting_date\": \"2026-10-15\", \"meeting_time\": \"11:00\"}",
  "provider_name": null, "model_name": null, "prompt_version": null, "schema_version": null,
  "status": "QUEUED", "review_status": "PENDING",
  "started_at": null, "completed_at": null, "reviewed_at": null,
  "reviewer_reference": null, "output_document_reference": null,
  "error_message": null, "notes": null,
  "created_at": "2026-10-03T09:12:44.120Z"
}
```

Follow-up as built: `POST /api/v1/ai-drafting/jobs/e4d3…/versions` with `{"version_number": 1, "generated_text": "..."}` → 201; `PATCH /api/v1/ai-drafting/versions/<id>` with `{"status": "EDITED", "edited_text": "..."}` → 200 and a `DRAFT_VERSION_STATUS_CHANGED` event.

---

## 8. Planned endpoints (not in the router)

| Method | Path | Purpose | Status |
|---|---|---|---|
| POST | `/ai-drafting/jobs/{job_id}/generate` | Enqueue generation; server sets provider / model / prompt version; 202 | Planned |
| POST | `/ai-drafting/jobs/{job_id}/cancel` | `QUEUED` / `GENERATING` → `CANCELLED` | Planned |
| POST | `/ai-drafting/jobs/{job_id}/submit-review` | `GENERATED` → `REVIEW_REQUIRED`, notifies reviewers | Planned |
| POST | `/ai-drafting/versions/{version_id}/approve` | Reviewer ≠ requester / editor; sets `final_text`, supersedes others, closes job | Planned |
| POST | `/ai-drafting/versions/{version_id}/reject` | Records reason; job → `REJECTED` or back to `GENERATED` | Planned |
| POST | `/ai-drafting/versions/{version_id}/export` | Creates a new `documents` version (PR-013) or resolution / minutes text (PR-025); never overwrites | Planned |
| GET | `/ai-drafting/clauses` | Clause suggestions from the template library | Planned |

Planned changes to existing endpoints: strip `status`, `review_status`, `reviewed_at`, `reviewer_reference`, `started_at`, `completed_at` from `AiDraftingJobCreate`; reject `status = APPROVED` and `final_text` in `AiDraftingVersionCreate`; add `limit` / `offset` to the three lists; return `tenant_id`, `updated_at` and resolved entity / user labels in read models.

# PR-024-meetings — API.md

## 1. Purpose

This document defines the REST API of **PR-024 — Meetings** of **PracROC**.

Sections 2–6 describe the routes as declared in `backend/app/api/v1/meetings.py` on 2026-10-03.
Section 7 lists planned endpoints that do not exist. No request was sent in this review; status codes and
bodies are read from the router, the schemas in `backend/app/schemas/meetings.py` and the shared
dependencies.

---

## 2. Base Path and Headers

```text
/api/v1/meetings
```

The router is declared as `APIRouter(tags=["meetings"])` and included in `backend/app/api/router.py` with
`prefix=settings.api_prefix` (`/api/v1`).

| Header | Required | Notes |
| --- | --- | --- |
| `Authorization: Bearer <access_token>` | Yes, every route | Resolved by `get_current_user` in `backend/app/api/deps.py` |
| `X-Tenant-ID: <tenant uuid>` | Yes, every route | Resolved by `get_tenant_context` in `backend/app/core/tenancy.py`; membership is checked server-side |
| `Content-Type: application/json` | `POST`, `PATCH` | Bodies are JSON |
| `X-Request-ID` | Optional | Reused when it matches `^[A-Za-z0-9._-]{8,128}$`, otherwise replaced; always returned on the response |

Responses under `/api/v1` carry `Cache-Control: no-store` and the security headers set in
`backend/app/main.py`.

---

## 3. Endpoint Summary

Routes in router order.

| # | Method | Path | Purpose | Authorization as built | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | GET | `/api/v1/meetings` | List the tenant's meetings | Tenant member | Built |
| 2 | GET | `/api/v1/meetings/summary` | List meetings with agenda, attendance, resolution and minutes roll-ups | Tenant member | Built |
| 3 | POST | `/api/v1/meetings` | Create a meeting | `owner`, `admin`, `superuser` | Built |
| 4 | GET | `/api/v1/meetings/{meeting_id}` | Read one meeting | Tenant member | Built |
| 5 | PATCH | `/api/v1/meetings/{meeting_id}` | Update a meeting | `owner`, `admin`, `superuser` | Built |
| 6 | GET | `/api/v1/meetings/{meeting_id}/attendees` | List attendees | Tenant member | Built |
| 7 | POST | `/api/v1/meetings/{meeting_id}/attendees` | Add an attendee | `owner`, `admin`, `superuser` | Built |
| 8 | PATCH | `/api/v1/meetings/{meeting_id}/attendees/{attendee_id}` | Record attendance / proxy details | `owner`, `admin`, `superuser` | Built |
| 9 | GET | `/api/v1/meetings/{meeting_id}/agenda` | List agenda items | Tenant member | Built |
| 10 | POST | `/api/v1/meetings/{meeting_id}/agenda` | Add an agenda item | `owner`, `admin`, `superuser` | Built |
| 11 | PATCH | `/api/v1/meetings/{meeting_id}/agenda/{item_id}` | Update an agenda item | `owner`, `admin`, `superuser` | Built |
| 12 | GET | `/api/v1/meetings/{meeting_id}/history` | List activity history | Tenant member | Built |
| 13 | POST | `/api/v1/meetings/{meeting_id}/history` | Add a history event manually | `owner`, `admin`, `superuser` | Built |

The routes `GET` / `POST /api/v1/meetings/{meeting_id}/minutes` and the other `…/minutes/…` paths are
declared in `backend/app/api/v1/resolutions.py` and belong to
[PR-025](../PR-025-resolutions-minutes/API.md).

The frontend client `frontend/src/api/meetings.ts` declares functions for routes 1, 2, 3, 4, 5, 6, 9 and 12
(`listMeetings`, `listMeetingSummaries`, `createMeeting`, `getMeeting`, `updateMeeting`,
`listMeetingAttendees`, `listMeetingAgenda`, `listMeetingHistory`); `listMeetings` and `updateMeeting` are
not called by any page. Routes 7, 8, 10, 11 and 13 have no client function. See [FRONTEND.md](FRONTEND.md).

---

## 4. Endpoint Detail

### 4.1 `GET /api/v1/meetings`

Query parameters:

| Name | Type | Notes |
| --- | --- | --- |
| `entity_id` | UUID, optional | Exact match on `meetings.entity_id` |
| `meeting_type` | string, optional | Upper-cased, exact match |
| `status` | string, optional | Alias of `meeting_status`; upper-cased, exact match |

Response `200`: `list[MeetingRead]`, ordered by `meeting_date` descending. There is no pagination, limit
or total count.

### 4.2 `GET /api/v1/meetings/summary`

Same query parameters and ordering as 4.1.

Response `200`: `list[MeetingSummaryRead]` — every `MeetingRead` field plus:

| Field | Type | Source |
| --- | --- | --- |
| `financial_year_label` | string or null | `entity_financial_years.fy_label` for the meeting's financial year |
| `agenda_count` | integer | Count of `meeting_agenda_items` |
| `attendee_count` | integer | Count of `meeting_attendees` |
| `present_count` | integer | Attendees whose `attendance_status` is `PRESENT` or `ATTENDED` |
| `proxy_count` | integer | Attendees with `is_proxy` true |
| `resolution_count` | integer | Count of `resolutions` linked to the meeting (PR-025) |
| `filing_resolution_count` | integer | Of those, rows with `filing_required` true |
| `minutes_id` | UUID or null | `meeting_minutes.id` (PR-025) |
| `minutes_version_number` | integer or null | `meeting_minutes.version_number` |
| `minutes_draft_status`, `minutes_review_status`, `minutes_approval_status`, `minutes_signing_status` | string or null | Status columns of the minutes row |

Returns `[]` when no meeting matches. No pagination.

### 4.3 `POST /api/v1/meetings`

Request body `MeetingCreate`:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `entity_id` | UUID | Yes | Must be an entity of the tenant, else 400 `Invalid entity` |
| `financial_year_id` | UUID or null | No | Must be a financial year of that entity in the tenant, else 400 `Invalid financial year` |
| `meeting_type` | string, max 60 | Yes | Stored upper-cased; any value accepted |
| `meeting_number` | string or null, max 60 | No | |
| `title` | string, 2–240 | Yes | |
| `meeting_date` | date | Yes | |
| `start_at`, `end_at` | datetime or null | No | Not cross-validated |
| `mode` | string, max 40 | No | Default `PHYSICAL`; stored upper-cased |
| `location` | string or null, max 320 | No | |
| `virtual_link` | string or null, max 500 | No | |
| `notice_date` | date or null | No | |
| `chairperson_name` | string or null, max 240 | No | |
| `quorum_required`, `quorum_present` | integer or null, `>= 0` | No | |
| `quorum_status` | string, max 40 | No | Default `PENDING`; stored upper-cased |
| `meeting_status` | string, max 40 | No | Default `SCHEDULED`; stored upper-cased |
| `notes` | string or null | No | |

Response `201`: `MeetingRead`. Side effect: one `meeting_history` row, `event_type = MEETING_CREATED`.

Status codes: `201`, `400` (invalid entity or financial year), `403` (not owner / admin / superuser), `422`.

### 4.4 `GET /api/v1/meetings/{meeting_id}`

Response `200`: `MeetingRead`. `404 Meeting not found` when the id does not exist in the tenant.
`422` when `meeting_id` is not a UUID.

### 4.5 `PATCH /api/v1/meetings/{meeting_id}`

Request body `MeetingUpdate`: any subset of `meeting_number`, `title`, `meeting_date`, `start_at`,
`end_at`, `mode`, `location`, `virtual_link`, `notice_date`, `chairperson_name`, `quorum_required`,
`quorum_present`, `quorum_status`, `meeting_status`, `notes`. `entity_id`, `financial_year_id` and
`meeting_type` are not part of the schema and cannot be changed.

Only fields present in the body are applied. `mode`, `quorum_status` and `meeting_status` are upper-cased.
When `meeting_status` changes, a `STATUS_CHANGED` history row is written.

Response `200`: `MeetingRead`. Status codes: `200`, `403`, `404`, `422`.

As built, sending `null` for `title`, `meeting_date`, `mode`, `quorum_status` or `meeting_status` passes
schema validation and is assigned to a non-nullable column; the request is then expected to fail at
commit without a 4xx mapping. Clients must omit a field rather than send `null`.

### 4.6 `GET /api/v1/meetings/{meeting_id}/attendees`

Response `200`: `list[MeetingAttendeeRead]`, ordered by `attendee_name`. `404` when the meeting is not in
the tenant.

### 4.7 `POST /api/v1/meetings/{meeting_id}/attendees`

Request body `MeetingAttendeeCreate`:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `attendee_name` | string, 2–240 | Yes | |
| `attendee_type` | string, max 80 | Yes | Stored upper-cased |
| `attendee_reference_type` | string or null, max 80 | No | Not validated |
| `attendee_reference_id` | string or null, max 120 | No | Not validated |
| `attendance_status` | string, max 40 | No | Default `INVITED`; stored upper-cased |
| `attended_via` | string or null, max 40 | No | Stored upper-cased |
| `is_proxy` | boolean | No | Default `false` |
| `proxy_for_name` | string or null, max 240 | No | |

Response `201`: `MeetingAttendeeRead`. Status codes: `201`, `403`, `404`, `422`.

### 4.8 `PATCH /api/v1/meetings/{meeting_id}/attendees/{attendee_id}`

Request body `MeetingAttendeeUpdate`: any subset of `attendance_status`, `attended_via`, `is_proxy`,
`proxy_for_name`. A `null` `attendance_status` or `is_proxy` is ignored. The name, type and reference
fields cannot be changed.

When `attendance_status` changes, an `ATTENDANCE_RECORDED` history row is written with the attendee name
in `notes`.

Response `200`: `MeetingAttendeeRead`. Status codes: `200`, `403`, `404` (`Meeting not found` or
`Attendee not found`), `422`.

### 4.9 `GET /api/v1/meetings/{meeting_id}/agenda`

Response `200`: `list[MeetingAgendaRead]`, ordered by `sort_order`. `404` when the meeting is not in the
tenant.

### 4.10 `POST /api/v1/meetings/{meeting_id}/agenda`

Request body `MeetingAgendaCreate`:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `item_number` | string or null, max 40 | No | |
| `title` | string, 2–300 | Yes | |
| `description` | string or null | No | |
| `agenda_type` | string, max 80 | No | Default `GENERAL`; stored upper-cased |
| `sort_order` | integer | No | Default `0` |
| `status` | string, max 40 | No | Default `PENDING`; stored upper-cased |
| `related_reference_type` | string or null, max 80 | No | Not validated |
| `related_reference_id` | string or null, max 120 | No | Not validated |

Response `201`: `MeetingAgendaRead`. Status codes: `201`, `403`, `404`, `422`.

### 4.11 `PATCH /api/v1/meetings/{meeting_id}/agenda/{item_id}`

Request body `MeetingAgendaUpdate`: any subset of the fields in 4.10. A `null` `title`, `agenda_type`,
`sort_order` or `status` is ignored. `agenda_type` and `status` are upper-cased.

When `status` changes, an `AGENDA_ITEM_STATUS_CHANGED` history row is written with the item title in `notes`.

Response `200`: `MeetingAgendaRead`. Status codes: `200`, `403`, `404` (`Meeting not found` or
`Agenda item not found`), `422`.

### 4.12 `GET /api/v1/meetings/{meeting_id}/history`

Response `200`: `list[MeetingHistoryRead]`, newest first by `created_at`. The response model does not
include `created_at`. `404` when the meeting is not in the tenant.

### 4.13 `POST /api/v1/meetings/{meeting_id}/history`

Request body `MeetingHistoryCreate`:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `event_type` | string, max 80 | Yes | Stored upper-cased; any value accepted |
| `from_status`, `to_status` | string or null, max 40 | No | Stored upper-cased |
| `event_at` | datetime or null | No | |
| `notes` | string or null | No | |

Response `201`: `MeetingHistoryRead`. Status codes: `201`, `403`, `404`, `422`.

This endpoint lets an administrator insert an arbitrary event into the activity history. The target is to
remove it or restrict it to a typed "note" event (see [SECURITY.md](SECURITY.md)).

---

## 5. Error Behaviour as Built

Every error body keeps FastAPI's `detail` and adds an `error` object (`backend/app/core/exceptions.py`):

```json
{
  "detail": "Meeting not found",
  "error": {
    "code": "not_found",
    "message": "Meeting not found",
    "request_id": "5f0c2d0e9a7b4c1d8e2f3a4b5c6d7e8f"
  }
}
```

| Status | `error.code` | When |
| --- | --- | --- |
| 400 | `bad_request` | Missing or malformed `X-Tenant-ID`; `Invalid entity`; `Invalid financial year` |
| 401 | `unauthorized` | Missing, malformed or invalid bearer token; inactive user |
| 403 | `forbidden` | `Tenant access denied`; `Meeting administration permission required` |
| 404 | `not_found` | `Tenant not found`; `Meeting not found`; `Attendee not found`; `Agenda item not found` |
| 422 | `validation_error` | Body, query or path validation; `detail` is a list of `{type, loc, msg}` and `message` is `Request validation failed` |
| 500 | `internal_error` | Unhandled failure, including a database error at commit; body carries `Internal server error` only |

A meeting that exists in another tenant is reported as `404`, not `403`.

---

## 6. Examples

Create a meeting:

```http
POST /api/v1/meetings HTTP/1.1
Authorization: Bearer <access_token>
X-Tenant-ID: 7b6f1c1e-2f0a-4c57-9d38-0c1f6f3f2a11
Content-Type: application/json

{
  "entity_id": "0d3c8a52-6c1b-4b0e-9d6a-7f5f0c2a9b10",
  "financial_year_id": "c9a1f7de-41b7-4a52-8f0e-2f8d7b6a5c43",
  "meeting_type": "board",
  "meeting_number": "BM-03/2026-27",
  "title": "Third Board Meeting FY 2026-27",
  "meeting_date": "2026-10-20",
  "start_at": "2026-10-20T11:00:00+05:30",
  "mode": "physical",
  "location": "Registered office",
  "notice_date": "2026-10-10",
  "chairperson_name": "A. Sharma",
  "quorum_required": 2
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "entity_id": "0d3c8a52-6c1b-4b0e-9d6a-7f5f0c2a9b10",
  "financial_year_id": "c9a1f7de-41b7-4a52-8f0e-2f8d7b6a5c43",
  "meeting_type": "BOARD",
  "meeting_number": "BM-03/2026-27",
  "title": "Third Board Meeting FY 2026-27",
  "meeting_date": "2026-10-20",
  "start_at": "2026-10-20T11:00:00+05:30",
  "end_at": null,
  "mode": "PHYSICAL",
  "location": "Registered office",
  "virtual_link": null,
  "notice_date": "2026-10-10",
  "chairperson_name": "A. Sharma",
  "quorum_required": 2,
  "quorum_present": null,
  "quorum_status": "PENDING",
  "meeting_status": "SCHEDULED",
  "notes": null,
  "id": "4e7a9b1c-3d2f-4a6b-8c9d-0e1f2a3b4c5d"
}
```

Record attendance for one attendee:

```http
PATCH /api/v1/meetings/4e7a9b1c-3d2f-4a6b-8c9d-0e1f2a3b4c5d/attendees/9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d HTTP/1.1
Authorization: Bearer <access_token>
X-Tenant-ID: 7b6f1c1e-2f0a-4c57-9d38-0c1f6f3f2a11
Content-Type: application/json

{
  "attendance_status": "present",
  "attended_via": "video"
}
```

The stored values become `PRESENT` and `VIDEO`, and a `meeting_history` row with
`event_type = ATTENDANCE_RECORDED`, `from_status = INVITED`, `to_status = PRESENT` is added.

The identifiers above are illustrative. The exact serialisation of datetimes in a response was not
observed in this review.

---

## 7. Planned Endpoints

None of the following exist. Names are proposals.

| Method | Path | Purpose | Status |
| --- | --- | --- | --- |
| GET | `/api/v1/meetings` with `page`, `page_size`, `date_from`, `date_to`, `financial_year_id` | Paginated, date-filtered list | Planned |
| DELETE | `/api/v1/meetings/{meeting_id}/attendees/{attendee_id}` | Remove an attendee added in error (before the meeting is held) | Planned |
| DELETE | `/api/v1/meetings/{meeting_id}/agenda/{item_id}` | Remove an agenda item (before notice is issued) | Planned |
| POST | `/api/v1/meetings/{meeting_id}/notice` | Create / issue the notice, link the notice document, record dispatch | Planned |
| GET | `/api/v1/meetings/{meeting_id}/notice` | Read notice status, recipients and dispatch log | Planned |
| POST | `/api/v1/meetings/{meeting_id}/transition` | Move the meeting through its lifecycle with rule checks and maker-checker | Planned |
| GET | `/api/v1/meetings/{meeting_id}/quorum` | Evaluate quorum from attendance against the applicable rule version | Planned |
| POST | `/api/v1/meetings/{meeting_id}/cancel` / `…/adjourn` | Cancel or adjourn with reason | Planned |

---

## 8. Related Documents

- [BACKEND.md](BACKEND.md) — handler behaviour
- [SECURITY.md](SECURITY.md) — authorization matrix
- [../../docs/api/errors.md](../../docs/api/errors.md), [../../docs/api/pagination.md](../../docs/api/pagination.md)

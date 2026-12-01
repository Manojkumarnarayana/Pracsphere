# PR-015-compliance-calendar-reminders — API.md

## 1. Purpose

This document describes the HTTP API of the compliance calendar and reminder module exactly as declared in `backend/app/api/v1/compliance_calendar.py`, with field types taken from `backend/app/schemas/compliance_calendar.py`. It then lists the endpoints the target specification still needs. Nothing here was exercised against a running server.

---

## 2. Base path and headers

The router is created with `APIRouter(tags=["compliance-calendar"])` and included in `backend/app/api/router.py` with prefix `settings.api_prefix`, so every path below is under `/api/v1`.

| Header | Required | Notes |
|---|---|---|
| `Authorization: Bearer <access token>` | Yes | Checked by `get_current_user` in `backend/app/api/deps.py`. Missing or invalid token gives `401`. |
| `X-Tenant-ID: <tenant uuid>` | Yes | Resolved by `get_tenant_context` in `backend/app/core/tenancy.py`. Missing or malformed gives `400`, unknown or inactive tenant `404`, non-member `403`. |
| `Content-Type: application/json` | On `POST` / `PATCH` | |

---

## 3. Endpoint summary

Listed in router order. "Member" means any authenticated member of the tenant (or a superuser). "Admin" means `membership_role` in `{owner, admin, superuser}`, enforced by the local `require_admin`.

| Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|
| GET | `/api/v1/compliance/calendar` | List calendar events with optional range, bucket and entity filter | Member | Built |
| POST | `/api/v1/compliance/calendar/events` | Create a calendar event | Admin | Built |
| GET | `/api/v1/compliance/reminder-rules` | List reminder rules | Member | Built |
| POST | `/api/v1/compliance/reminder-rules` | Create a reminder rule | Admin | Built |
| PATCH | `/api/v1/compliance/reminder-rules/{rule_id}` | Update a reminder rule | Admin | Built |
| GET | `/api/v1/compliance/reminder-history` | List reminder attempts | Member | Built |
| POST | `/api/v1/compliance/reminder-history` | Record a reminder attempt | Admin | Built |

---

## 4. Endpoint detail

### 4.1 GET /api/v1/compliance/calendar

Handler: `list_calendar_events`. Response model: `list[CalendarEventRead]`. Ordered by `event_date` ascending. Not paginated.

| Query parameter | Type | Effect |
|---|---|---|
| `start_date` | date (`YYYY-MM-DD`), optional | `event_date >= start_date` |
| `end_date` | date, optional | `event_date <= end_date` |
| `bucket` | string, optional | `UPCOMING`: `event_date > today`. `DUE_SOON`: `today <= event_date <= today + 7 days`. `OVERDUE`: `event_date < today` and `status != 'COMPLETED'`. Any other value, including lower-case spellings, is ignored. |
| `entity_id` | UUID, optional | `entity_id == value` |

All filters are combined with AND. `today` is `date.today()` on the server. There is no financial-year, status, priority or compliance-item filter.

Status codes: `200`; `422` for an unparsable date or UUID; `400` / `401` / `403` / `404` from authentication and tenancy.

### 4.2 POST /api/v1/compliance/calendar/events

Handler: `create_calendar_event`. Request model: `CalendarEventCreate`. Response model: `CalendarEventRead`. Success status: `201`.

| Field | Type | Required | Default | Constraint |
|---|---|---|---|---|
| `compliance_item_id` | UUID or null | No | `null` | If present, must be a compliance item of the tenant |
| `entity_id` | UUID or null | No | `null` | If present, must be an entity of the tenant |
| `financial_year_id` | UUID or null | No | `null` | Not validated against the tenant |
| `title` | string | Yes | | 2 to 240 characters |
| `event_date` | date | Yes | | |
| `event_type` | string | No | `COMPLIANCE_DUE` | max 60; stored upper-cased |
| `status` | string | No | `UPCOMING` | max 40; stored upper-cased |
| `priority` | string | No | `NORMAL` | max 40; stored upper-cased |
| `notes` | string or null | No | `null` | |

Status codes raised by the handler: `403` (`Compliance reminder administration permission required`), `400` (`Invalid compliance item`), `400` (`Invalid entity`). Schema validation gives `422`. A non-existent `financial_year_id` is not caught by the handler; it would violate the foreign key at commit and surface through the generic `500` handler (not executed in this review).

### 4.3 GET /api/v1/compliance/reminder-rules

Handler: `list_reminder_rules`. Response model: `list[ReminderRuleRead]`. Ordered by `name`. Not paginated.

| Query parameter | Type | Effect |
|---|---|---|
| `is_active` | boolean, optional | `is_active == value` |

Status codes: `200`; `422` for an unparsable boolean.

### 4.4 POST /api/v1/compliance/reminder-rules

Handler: `create_reminder_rule`. Request model: `ReminderRuleCreate`. Response model: `ReminderRuleRead`. Success status: `201`.

| Field | Type | Required | Default | Constraint |
|---|---|---|---|---|
| `name` | string | Yes | | 2 to 180 characters |
| `channel` | string | No | `IN_APP` | max 40; stored upper-cased |
| `days_before_due` | integer | No | `7` | 0 to 365 |
| `repeat_interval_days` | integer or null | No | `null` | 1 to 365 |
| `stop_on_completion` | boolean | No | `true` | |
| `compliance_type` | string or null | No | `null` | max 60; stored upper-cased |
| `priority_filter` | string or null | No | `null` | max 40; stored upper-cased |
| `is_active` | boolean | No | `true` | |

Status codes raised by the handler: `403`. Schema validation gives `422`. There is no duplicate-name check.

### 4.5 PATCH /api/v1/compliance/reminder-rules/{rule_id}

Handler: `update_reminder_rule`. Request model: `ReminderRuleUpdate` (every field of `ReminderRuleCreate`, all optional, same constraints). Response model: `ReminderRuleRead`. Success status: `200`.

The handler loads the rule by `id` and `tenant_id`, applies `payload.model_dump(exclude_unset=True)`, upper-cases `channel`, `compliance_type` and `priority_filter` when they are non-empty, and commits.

Status codes raised by the handler: `403`, `404` (`Reminder rule not found`). Schema validation gives `422`. An explicit `null` for `name`, `channel`, `days_before_due`, `stop_on_completion` or `is_active` passes the schema and is assigned to a non-nullable column; the handler does not guard against this.

### 4.6 GET /api/v1/compliance/reminder-history

Handler: `list_reminder_history`. Response model: `list[ReminderHistoryRead]`. Ordered by `created_at` descending. Not paginated.

| Query parameter | Type | Effect |
|---|---|---|
| `compliance_item_id` | UUID, optional | `compliance_item_id == value` |

### 4.7 POST /api/v1/compliance/reminder-history

Handler: `create_reminder_history`. Request model: `ReminderHistoryCreate`. Response model: `ReminderHistoryRead`. Success status: `201`.

| Field | Type | Required | Default | Constraint |
|---|---|---|---|---|
| `reminder_rule_id` | UUID or null | No | `null` | Not validated against the tenant |
| `compliance_item_id` | UUID | Yes | | Must be a compliance item of the tenant |
| `channel` | string | Yes | | max 40; stored upper-cased |
| `reminder_status` | string | No | `QUEUED` | max 40; stored upper-cased |
| `recipient` | string or null | No | `null` | max 320 |
| `scheduled_at` | datetime or null | No | `null` | |
| `sent_at` | datetime or null | No | `null` | |
| `provider_reference` | string or null | No | `null` | max 160 |
| `error_message` | string or null | No | `null` | |

Status codes raised by the handler: `403`, `400` (`Invalid compliance item`). This route only stores what the caller sends. It does not send anything.

---

## 5. Response models

`CalendarEventRead`, `ReminderRuleRead` and `ReminderHistoryRead` each extend their `Create` model and add `id: UUID` (`from_attributes=True`). They do not include `tenant_id`, `created_at` or `updated_at`.

---

## 6. Error behaviour as built

`backend/app/core/exceptions.py` wraps every error. The body keeps the FastAPI `detail` field and adds an `error` object:

```json
{
  "detail": "Reminder rule not found",
  "error": {
    "code": "not_found",
    "message": "Reminder rule not found",
    "request_id": "<X-Request-ID value>"
  }
}
```

| Status | `error.code` | Raised when |
|---|---|---|
| 400 | `bad_request` | Missing or malformed `X-Tenant-ID`; `Invalid compliance item`; `Invalid entity` |
| 401 | `unauthorized` | Missing or invalid bearer token, inactive user |
| 403 | `forbidden` | Not a tenant member; not owner / admin on a mutation |
| 404 | `not_found` | Unknown or inactive tenant; reminder rule not found in the tenant |
| 422 | `validation_error` | Schema or query validation; `detail` is a list of `{type, loc, msg}` with the rejected input removed |
| 500 | `internal_error` | Any unhandled exception, including database integrity errors; the body carries no exception text |

---

## 7. Examples

Create a reminder rule:

```http
POST /api/v1/compliance/reminder-rules HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 6f1c2f0e-3d4b-4c7a-9a55-0b8e2f6d1a11
Content-Type: application/json

{
  "name": "Seven Day Reminder",
  "channel": "in_app",
  "days_before_due": 7,
  "repeat_interval_days": 2,
  "stop_on_completion": true,
  "compliance_type": "annual_filing",
  "priority_filter": null,
  "is_active": true
}
```

Response shape (`201 Created`):

```json
{
  "name": "Seven Day Reminder",
  "channel": "IN_APP",
  "days_before_due": 7,
  "repeat_interval_days": 2,
  "stop_on_completion": true,
  "compliance_type": "ANNUAL_FILING",
  "priority_filter": null,
  "is_active": true,
  "id": "b2a7c1de-58f4-4a0b-8f0e-2f5d9a4c7e31"
}
```

List overdue events for one entity:

```http
GET /api/v1/compliance/calendar?bucket=OVERDUE&entity_id=0d9e6a4b-1c2d-4e5f-8a9b-7c6d5e4f3a2b HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 6f1c2f0e-3d4b-4c7a-9a55-0b8e2f6d1a11
```

```json
[
  {
    "compliance_item_id": "4c1b7e2a-9f3d-4b6a-8e1c-5d2f7a9b0c3e",
    "entity_id": "0d9e6a4b-1c2d-4e5f-8a9b-7c6d5e4f3a2b",
    "financial_year_id": null,
    "title": "AOC-4 Due",
    "event_date": "2026-09-20",
    "event_type": "COMPLIANCE_DUE",
    "status": "UPCOMING",
    "priority": "NORMAL",
    "notes": null,
    "id": "e7f8a9b0-c1d2-4e3f-a4b5-c6d7e8f9a0b1"
  }
]
```

The UUIDs, the compliance type and the dates are illustrative. The example shows that an overdue event still carries the stored status `UPCOMING`: the bucket is computed from the date, the status is not updated.

---

## 8. Planned endpoints (not yet implemented)

These are proposals for the target state. None exists in the router.

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/api/v1/compliance/calendar/events/{event_id}` | Read one event | Planned |
| PATCH | `/api/v1/compliance/calendar/events/{event_id}` | Reschedule, complete or annotate an event | Planned |
| DELETE | `/api/v1/compliance/calendar/events/{event_id}` | Remove a manually created event | Planned |
| GET | `/api/v1/compliance/calendar/summary` | Counts for due today, due this week, overdue | Planned |
| DELETE | `/api/v1/compliance/reminder-rules/{rule_id}` | Retire a rule (soft delete) | Planned |
| POST | `/api/v1/compliance/reminders/run` | Trigger a scheduler run for the tenant (admin, for support use) | Planned |
| GET / POST / PATCH | `/api/v1/compliance/escalation-rules` | Manage escalation rules | Planned |

Planned changes to existing routes: paging parameters and a bounded default on all three list routes; `financial_year_id`, `status`, `compliance_type` and owner filters and a `COMPLETED` bucket on `GET /compliance/calendar`; `422` for an unknown `bucket`; `created_at` / `updated_at` on read models; tenant validation of `financial_year_id` and `reminder_rule_id`; removal of caller-supplied `reminder_status`, `sent_at` and `provider_reference` from `POST /compliance/reminder-history` once the scheduler writes history itself.

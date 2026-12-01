# PR-037-communications — API.md

## 1. Purpose

Reference for the fourteen routes declared in `backend/app/api/v1/communications.py` (router
`APIRouter(tags=["communications"])`, included in `backend/app/api/router.py` with `prefix=settings.api_prefix`,
i.e. `/api/v1`). Field types come from `backend/app/schemas/communications.py`. Status codes are those the handlers
raise or that the platform produces. Nothing here was executed; this is a static reading of the code.

---

## 2. Base path and headers

- Base: `/api/v1/communications`
- `Authorization: Bearer <access token>` — resolved by `get_current_user` (401 otherwise).
- `X-Tenant-ID: <tenant uuid>` — resolved by `get_tenant_context`: missing or malformed → 400; unknown or
  inactive tenant → 404; caller not a member and not superuser → 403.
- `Content-Type: application/json` on `POST` / `PATCH`.

Authorization column below: **member** = any tenant membership (or superuser); **admin** = `require_admin`, i.e.
`membership_role` in `{owner, admin, superuser}`, otherwise 403 `Communication administration permission required`.

---

## 3. Endpoint summary (router order)

| # | Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | GET | `/communications/threads` | List threads with filters | member | Built |
| 2 | POST | `/communications/threads` | Create thread (+ history) | admin | Built |
| 3 | GET | `/communications/threads/{thread_id}` | Read thread | member | Built |
| 4 | PATCH | `/communications/threads/{thread_id}` | Update thread (+ history on status change) | admin | Built |
| 5 | GET | `/communications/threads/{thread_id}/messages` | List messages of a thread | member | Built |
| 6 | POST | `/communications/threads/{thread_id}/messages` | Create message (+ history, `last_message_at`) | admin | Built |
| 7 | GET | `/communications/messages/{message_id}/recipients` | List recipients of a message | member | Built |
| 8 | POST | `/communications/messages/{message_id}/recipients` | Add recipient | admin | Built |
| 9 | GET | `/communications/threads/{thread_id}/history` | List history, newest first | member | Built |
| 10 | POST | `/communications/threads/{thread_id}/history` | Append history row | admin | Built |
| 11 | GET | `/communications/messages` | Tenant-wide message list with thread context and recipient count | member | Built |
| 12 | GET | `/communications/recipient-directory` | Clients, contacts, entities, directors with compliance bucket | member | Built |
| 13 | GET | `/communications/campaigns` | List bulk campaigns | member | Built |
| 14 | POST | `/communications/campaigns` | Record a bulk campaign (no delivery) | admin | Built |

No route deletes anything. No route updates a message, recipient or history row.

---

## 4. Schemas

| Schema | Fields (type, constraint) |
| --- | --- |
| `CommunicationThreadCreate` | `entity_id: UUID?`; `subject: str` (1–320, required); `channel: str` (≤40, default `"EMAIL"`); `status: str` (≤40, default `"OPEN"`); `priority: str` (≤40, default `"NORMAL"`); `linked_reference_type?` (≤80); `linked_reference_id?` (≤180); `external_thread_reference?` (≤220); `provider_name?` (≤120); `last_message_at?: datetime`; `closed_at?: datetime`; `owner_reference?` (≤180); `notes?: str` |
| `CommunicationThreadUpdate` | Same fields as Create minus `entity_id`, all optional (`subject` min 1 when present) |
| `CommunicationThreadRead` | Create fields + `id: UUID`, `created_at: datetime?` (`from_attributes`) |
| `CommunicationMessageCreate` | `direction: str` (≤40, required); `channel: str` (≤40, required); `status: str` (≤40, default `"DRAFT"`); `subject?` (≤320); `body_text?`; `body_html?`; `sender_name?` (≤240); `sender_address?` (≤240); `scheduled_at?`, `sent_at?`, `delivered_at?`, `read_at?`, `received_at?: datetime`; `provider_name?` (≤120); `external_message_reference?` (≤220); `in_reply_to_reference?` (≤220); `document_reference?` (≤180); `error_code?` (≤80); `error_message?`; `notes?` |
| `CommunicationMessageRead` | Create fields + `id`, `thread_id`, `created_at?` |
| `CommunicationMessageListItem` | `CommunicationMessageRead` + `thread_subject: str?`, `entity_id: UUID?`, `thread_reference_type: str?`, `recipient_count: int = 0` |
| `CommunicationRecipientCreate` | `recipient_type: str` (≤20, required); `name?` (≤240); `address: str` (1–240, required); `contact_reference_type?` (≤80); `contact_reference_id?` (≤180) |
| `CommunicationRecipientRead` | Create fields + `id`, `message_id` |
| `CommunicationHistoryCreate` | `event_type: str` (≤80, required); `from_status?` (≤40); `to_status?` (≤40); `event_at?: datetime`; `related_reference_type?` (≤80); `related_reference_id?` (≤180); `notes?` |
| `CommunicationHistoryRead` | Create fields + `id`, `thread_id`, `created_at?` |
| `CommunicationDirectoryEntry` | `key: str`; `recipient_type: str`; `name: str`; `email?`; `status?`; `designation?`; `client_id?: UUID`; `client_name?`; `entity_id?: UUID`; `entity_name?`; `entity_type?`; `reference_type: str`; `reference_id: str`; `compliance_status?`; `next_due_date?: date` |
| `CommunicationCampaignRecipient` | `name?` (≤240); `address: str` (3–240, required); `contact_reference_type?` (≤80); `contact_reference_id?` (≤180) |
| `CommunicationCampaignCreate` | `subject: str` (1–320); `body_text: str` (min 1); `channel: str` (default `"EMAIL"`); `status: str` (default `"DRAFT"`); `scheduled_at?: datetime`; `sender_name?`; `sender_address?`; `notes?`; `recipients: list[CommunicationCampaignRecipient]` (1–1000 items) |
| `CommunicationCampaignRead` | `thread_id: UUID`; `message_id: UUID?`; `subject`; `channel`; `status`; `scheduled_at?`; `recipient_count: int = 0`; `created_at?` |

Pydantic length / required violations produce 422 with `error.code = "validation_error"`.

---

## 5. Endpoint detail

### 5.1 `GET /communications/threads` — `list_threads`

Query: `q` (ILIKE on `subject`, `linked_reference_id`, `external_thread_reference`), `entity_id: UUID`,
`channel`, `status` (parameter alias for `thread_status`), `priority` — the last three are upper-cased before
comparison. Order: `last_message_at DESC NULLS LAST`, `created_at DESC`. No limit. 200 `list[CommunicationThreadRead]`.

### 5.2 `POST /communications/threads` — `create_thread`

Body `CommunicationThreadCreate`. If `entity_id` is given it must exist in the tenant (400 `Invalid entity`).
`channel`, `status`, `priority` upper-cased. Writes history `THREAD_CREATED` (`to_status` = thread status).
201 `CommunicationThreadRead`. 403 for non-admin.

### 5.3 `GET /communications/threads/{thread_id}` — `get_thread`

200 `CommunicationThreadRead`; 404 `Communication thread not found` when the id is not in the tenant.

### 5.4 `PATCH /communications/threads/{thread_id}` — `update_thread`

Body `CommunicationThreadUpdate`, applied with `exclude_unset`; `channel` / `status` / `priority` upper-cased when a
non-empty string. If `status` changed, history `THREAD_STATUS_CHANGED` with `from_status` / `to_status`. 200
`CommunicationThreadRead`; 403; 404. Sending an explicit `null` for `subject`, `channel`, `status` or `priority`
is accepted by the schema and reaches a `NOT NULL` column (expected 500 `internal_error` from the platform handler —
not verified at runtime).

### 5.5 `GET /communications/threads/{thread_id}/messages` — `list_messages`

404 if the thread is not in the tenant. Order `created_at ASC`. No limit. 200 `list[CommunicationMessageRead]`.

### 5.6 `POST /communications/threads/{thread_id}/messages` — `create_message`

Body `CommunicationMessageCreate`; `direction`, `channel`, `status` upper-cased; no vocabulary check. Sets
`thread.last_message_at = sent_at or received_at or now(UTC)`. Writes history `MESSAGE_CREATED`
(`related_reference_type = "MESSAGE"`, `related_reference_id = <message id>`). 201 `CommunicationMessageRead`; 403; 404.

### 5.7 `GET /communications/messages/{message_id}/recipients` — `list_recipients`

404 `Communication message not found` if the message is not in the tenant. Order `created_at ASC`. No limit.
200 `list[CommunicationRecipientRead]`.

### 5.8 `POST /communications/messages/{message_id}/recipients` — `create_recipient`

Body `CommunicationRecipientCreate`; `recipient_type` upper-cased; no address validation; no history row.
201 `CommunicationRecipientRead`; 403; 404.

### 5.9 `GET /communications/threads/{thread_id}/history` — `list_thread_history`

404 if the thread is not in the tenant. Order `created_at DESC`. No limit. 200 `list[CommunicationHistoryRead]`.

### 5.10 `POST /communications/threads/{thread_id}/history` — `create_thread_history`

Body `CommunicationHistoryCreate`; `event_type`, `from_status`, `to_status` upper-cased. 201
`CommunicationHistoryRead`; 403; 404.

### 5.11 `GET /communications/messages` — `list_all_messages`

Query: `channel`, `status` (alias for `message_status`), `direction` (each upper-cased), `entity_id: UUID` (on the
thread), `created_from`, `created_to` (datetime, inclusive on `communication_messages.created_at`),
`limit` (1–1000, default 300), `offset` (≥0, default 0). Joins `communication_threads` and filters both tables on
the tenant. Order `created_at DESC`. Recipient counts come from one grouped query over the page's message ids.
200 `list[CommunicationMessageListItem]`; `[]` when nothing matches (the count query is skipped).

### 5.12 `GET /communications/recipient-directory` — `recipient_directory`

No parameters. Six tenant-bound queries, each with a `LIMIT` (`DIRECTORY_LIMIT = 2000` per source, appointments
`4000`, compliance aggregation `10000`): clients, client contacts, entities, director persons, open appointments
(`cessation_date IS NULL`, newest first), and `compliance_by_entity`. Returns one `CommunicationDirectoryEntry`
per row in the order clients → contacts → entities → directors. `key` is `CLIENT:<id>`, `CLIENT_CONTACT:<id>`,
`ENTITY:<id>`, `DIRECTOR:<id>`; `reference_type` is `CLIENT`, `CLIENT_CONTACT`, `ENTITY`, `DIRECTOR_KMP_PERSON`.
Rows without an email are included. 200.

### 5.13 `GET /communications/campaigns` — `list_campaigns`

Query `limit` (1–200, default 50), `offset`. Threads with `linked_reference_type = "BULK_CAMPAIGN"` outer-joined to
their message (tenant checked on both), newest thread first; `status` is the message status or `"DRAFT"` when no
message exists. 200 `list[CommunicationCampaignRead]`.

### 5.14 `POST /communications/campaigns` — `create_campaign`

Body `CommunicationCampaignCreate`. Rules, each 400: status not in `{DRAFT, QUEUED, SCHEDULED}` → `A campaign can
only be saved as DRAFT, QUEUED or SCHEDULED`; `SCHEDULED` without `scheduled_at` → `A scheduled campaign needs a
scheduled time`; channel `EMAIL` and an address without `@` → `Invalid email address: <address>`. Addresses are
trimmed and de-duplicated by lower-case. Creates: thread (`status OPEN`, `priority NORMAL`,
`linked_reference_type BULK_CAMPAIGN`, `owner_reference = <caller user id>`), message (`OUTBOUND`, given channel
and status, `scheduled_at` only when `SCHEDULED`), one `TO` recipient per unique address, history
`CAMPAIGN_CREATED` with `notes = "<n> recipients recorded"`. 201 `CommunicationCampaignRead`; 403 for non-admin.
**Nothing is sent**: there is no provider call and `sent_at` / `delivered_at` stay null.

---

## 6. Error behaviour

All errors use the platform envelope from `backend/app/core/exceptions.py`:

```json
{
  "detail": "Communication thread not found",
  "error": { "code": "not_found", "message": "Communication thread not found", "request_id": "6f1c…" }
}
```

| Status | `error.code` | Raised by |
| --- | --- | --- |
| 400 | `bad_request` | missing / malformed `X-Tenant-ID`; `Invalid entity`; the three campaign rules |
| 401 | `unauthorized` | missing / invalid token |
| 403 | `forbidden` | non-member tenant; `require_admin` on mutations |
| 404 | `not_found` | unknown tenant; thread or message not in tenant |
| 422 | `validation_error` | Pydantic length / type / required failures, bad UUID path parameter |
| 500 | `internal_error` | unhandled database errors (e.g. `null` into a `NOT NULL` column) |

---

## 7. Examples

Create a thread and an outbound message:

```http
POST /api/v1/communications/threads
Authorization: Bearer <token>
X-Tenant-ID: 3b9f…
Content-Type: application/json

{"entity_id":"a1c2…","subject":"AOC-4 FY 2024-25 — documents required","channel":"email","priority":"HIGH",
 "linked_reference_type":"FILING","linked_reference_id":"f77e…","owner_reference":"cs.team"}
```

```json
{"id":"0d5a…","entity_id":"a1c2…","subject":"AOC-4 FY 2024-25 — documents required","channel":"EMAIL",
 "status":"OPEN","priority":"HIGH","linked_reference_type":"FILING","linked_reference_id":"f77e…",
 "external_thread_reference":null,"provider_name":null,"last_message_at":null,"closed_at":null,
 "owner_reference":"cs.team","notes":null,"created_at":"2026-10-03T09:15:02.118Z"}
```

```http
POST /api/v1/communications/threads/0d5a…/messages

{"direction":"outbound","channel":"email","status":"DRAFT","subject":"Documents for AOC-4",
 "body_text":"Please share the signed financial statements.","sender_name":"CS Team",
 "sender_address":"cs@practice.example","document_reference":"DOC-REQ-2026-0144"}
```

Record a campaign (stored as `QUEUED`; not delivered):

```http
POST /api/v1/communications/campaigns

{"subject":"DIR-3 KYC due 30 September","body_text":"Dear {{recipient_name}}, …","channel":"EMAIL","status":"QUEUED",
 "recipients":[{"name":"Sunita Rao","address":"sunita@abc.example","contact_reference_type":"DIRECTOR_KMP_PERSON",
                "contact_reference_id":"9c0e…"},{"address":"Sunita@ABC.example "}]}
```

```json
{"thread_id":"5e21…","message_id":"b8d4…","subject":"DIR-3 KYC due 30 September","channel":"EMAIL",
 "status":"QUEUED","scheduled_at":null,"recipient_count":1,"created_at":"2026-10-03T09:20:41.902Z"}
```

Tenant-wide listing: `GET /api/v1/communications/messages?channel=email&status=queued&limit=50` → items with
`thread_subject`, `thread_reference_type: "BULK_CAMPAIGN"`, `recipient_count`.

---

## 8. Planned endpoints (not in the code)

| Method | Path | Purpose | Status |
| --- | --- | --- | --- |
| POST | `/communications/messages/{message_id}/send` | Hand a `DRAFT` / `QUEUED` message to the channel adapter | Planned |
| POST | `/communications/webhooks/{provider}` | Provider delivery callback → `SENT` / `DELIVERED` / `READ` / `FAILED` with timestamps | Planned |
| PATCH | `/communications/messages/{message_id}` | Correct a draft before sending; forbidden once sent | Planned |
| DELETE | `/communications/messages/{message_id}/recipients/{recipient_id}` | Remove a recipient from a draft | Planned |
| GET / POST / PATCH | `/communications/templates`, `/communications/templates/{template_id}` | Versioned email / SMS / reminder templates | Planned |
| POST | `/communications/templates/{template_id}/preview` | Render with sample variables | Planned |
| GET | `/communications/summary` | Counts by channel and status for a date range (dashboard cards and charts) | Planned |
| POST | `/communications/campaigns/{thread_id}/approve` | Maker-checker approval before a campaign leaves `DRAFT` | Planned |

Frontend coverage of the built routes: `frontend/src/api/communications.ts` calls routes 1, 3, 5, 7 and 9 only.

# Communication, calendar, meetings, notifications

**Status:** Implemented (see known-issues for Partial edges)

### 5.10 Communication, Calendar, Meetings, Notifications

| Module | Routes | File |
|--------|--------|------|
| Communication | 29 | `internal/communication/routes.go` — outbound messages, templates, test send, provider settings (masked), WhatsApp settings/campaigns/automation; audit via `audit_logs` |
| **Mail client** | **26** | `internal/mailclient/routes.go` — IMAP/SMTP accounts, folders, messages, send/drafts, CRM links, rules, audit |
| **Internal chat** | **14** | `internal/chat/routes.go` — org-scoped conversations, messages, attachments, unread counts, SSE events |
| Calendar | 5 | `internal/calendar/routes.go` |
| Meetings | 19 | `internal/meetings/routes.go` — meetings, agenda templates, minutes, action items |
| Notifications | 6 | `internal/notifications/routes.go` — includes **SSE** `GET .../notifications/events` (JWT via header or `?token=`; `new`, `read`, `dismiss` events) |
| GET | `/api/email-settings/status` | Global email config status |
| GET | `/api/sms-settings/status` | Global SMS config status |

**Permissions:** `communication.view`, `.create`, `.update`, `.delete` (org-scoped); WhatsApp org settings use `settings.view` / `settings.manage`

**Audit:** create/update/delete/send actions logged to `audit_logs` (`module=communication`) — filter in `/audit-logs/*` or staff audit UI.

**Staff UI (excluding mail client):** `/communication/messages`, `/communication/email-templates`, `/communication/sms-templates`, `/communication/whatsapp-settings`, `/communication/whatsapp-campaigns`, `/communication/logs`, `/communication/client-messages`, plus legacy `/communication/emails`, `/communication/sms`, `/communication/whatsapp`, `/communication/notifications`.

**Outbound message list API:** `GET /api/organisations/{orgId}/messages` — query filters `channel`, `status`, `recipient_client_id`; optional `limit` (default/cap **500**, phase 2) — response `{ items: Message[] }`, sort `created_at DESC`. Frontend: `MessageLogsListPage.tsx` passes `limit=500`.

#### 5.10.1 Mail client module

Base prefix: `/api/organisations/{orgId}/mail`

| Area | Methods | Notes |
|------|---------|-------|
| Accounts | GET/POST, GET/PATCH/DELETE `{accountId}`, POST `test`, POST `sync` | Personal, organisation-shared, or department-shared (`owner_type`); passwords never returned (`has_password` only) |
| Folders | GET `accounts/{accountId}/folders` | Synced from IMAP |
| Messages | GET list, GET `{messageId}` (lazy body fetch), PATCH `read` / `star` | Header-first list sync; body on demand |
| Send / drafts | POST `send`, POST/PATCH/DELETE `drafts/{draftId}` | SMTP send; draft storage |
| Attachments | GET list, POST `{attachmentId}/download` | Metadata in DB; download on explicit request only |
| CRM links | GET/POST `messages/{messageId}/links`, DELETE `{linkId}`, GET `linked` | Link to `client`, `enquiry`, `task`, `invoice`, `document`, `support_ticket` |
| Rules | GET/POST, GET/PUT/DELETE `rules/{ruleId}` | Rule skeleton (conditions/actions JSON) |
| Audit | GET `logs` | `message_linked`, `message_unlinked`, sync events, etc. |

**Permissions:** `communication.mail.view`, `.send`, `.manage_accounts`, `.link`, `.delete`, `.shared.view`, `.shared.manage`

**Background sync:** `mailclient.StartScheduler` in `cmd/api/main.go` — every 5–15 min per account; max 3 folders, 50 headers/folder, 30s timeout; panic recovery.

**Migrations:** `072_mail_client.sql` (tables + permissions), `073_mail_shared_inbox.sql` (shared mailbox columns + shared permissions)

**Status:** Implemented (backend + frontend UI + CRM linking panels on client/task/enquiry detail pages).

#### 5.10.2 Internal chat module

Base prefix: `/api/organisations/{orgId}/chat`

| Area | Methods | Notes |
|------|---------|-------|
| Conversations | GET list, POST create, GET `{conversationId}` | Types: `direct`, `group`, `client`, `task`, `enquiry`, `support`, `system`; direct dedup via `FindDirectConversation`; entity threads dedup via `chat_entity_links` |
| Messages | GET list, POST send, DELETE `{messageId}` | Soft delete; `last_message_at` updated on send; system messages via `CreateSystemMessage` (no client `message_type: system`) |
| Read / archive | PATCH `{conversationId}/read`, PATCH `{conversationId}/archive` | Per-participant `last_read_message_id`; unread SQL excludes own messages |
| Unread | GET `/unread-count` | Also returned as `total_unread` on list conversations |
| Attachments | POST `{conversationId}/attachments`, GET `.../attachments/{attachmentId}/download` | Max 25 MB; local `uploads/chat/` or S3 `chat/{orgId}/`; **not** document vault; no public URLs |
| Participants | POST `{conversationId}/participants` | Requires `communication.chat.manage` |
| Realtime | GET `/events` | **SSE** (Server-Sent Events); JWT via `Authorization: Bearer` or `?token=`; org + participant scoped; events: `message.new`, `message.deleted`, `conversation.read`, `unread.changed` |

**Permissions:** `communication.chat.view`, `.send`, `.manage`, `.delete` (migration `086`; seeded for owner/admin/manager/staff/viewer roles)

**Notifications:** `EmitChatMessage` in `internal/notifications/emitter.go` — category `chat`, link `/communication/chat?conversationId=…`; skips sender; 10 min body dedup

**Frontend:**

| Surface | Path / component | Notes |
|---------|------------------|-------|
| Full page | `/communication/chat` | `pages/communication/chat/` — gated by `ChatGate` + `communication.chat.view` |
| Quick chat | `QuickChatWidget` in `ApplicationShell` | Floating bubble; only when authenticated + permission; not on login/signup |
| Entity tabs | `LinkedChatPanel` | Client detail **Chat** tab, task detail, enquiry detail — `useEntityChatThread`; July 2026: stable `participantIdsKey`, unread callback ref |
| State | `ChatContext` + `useChatPolling` + `useChatRealtime` | Polling fallback (25s / 9s); slower polls when SSE connected; exponential reconnect |

**Migrations:** `086_create_chat_module.sql` (tables + permissions), `087_create_chat_attachments.sql` (`chat_attachments`)

**Status:** Implemented. **Partial:** message delete API exists; no delete button in chat UI yet. Entity-linked panels use polling only (not SSE).

---

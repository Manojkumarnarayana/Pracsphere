# PR-037-communications — README.md

## Overview

PR-037 delivers the communications register for PracROC: the place where a practice records what it said to, and
heard from, its clients, entities and directors about compliance work. A **thread** groups the correspondence on one
subject (optionally tied to an entity and to another record such as a filing or a document request); each thread
holds **messages** (inbound, outbound or internal, on any channel), each message holds **recipients**, and every
thread carries an append-only **activity history**.

The master plan asks this batch for email, SMS, notification templates, bulk communication and reminder templates.
As built on 2026-10-03 it is a tenant-scoped register plus a bulk-campaign recorder: four tables, one router with
fourteen routes, a frontend API client covering five of them, two wired read-only screens and one placeholder
screen. **Nothing is sent.** `backend/app/integrations/email/` and `backend/app/integrations/sms/` contain only an
empty `__init__.py` and a `.gitkeep`; there is no provider adapter, no outbound queue and no delivery webhook. A
campaign can be saved only as `DRAFT`, `QUEUED` or `SCHEDULED`, never in a state that claims delivery. Templates,
reminder templates and the dashboard metrics shown in the mock screens do not exist.

The module was extended after its generator ran (tenant-wide message listing, recipient directory and campaigns were
added to the router and schemas). The working tree is authoritative over `scripts/P037.ps1`.

---

## Specification ID

`PR-037-communications` (module code used in requirement IDs: `COM`).

---

## Status

| Area | Status | Evidence |
| --- | --- | --- |
| Thread, message, recipient, history tables | Built | `backend/app/models/communication_thread.py`, `communication_message.py`, `communication_recipient.py`, `communication_history.py`; `backend/migrations/versions/0037_communications.py` |
| Thread API (list with filters, create, read, patch) | Built | `backend/app/api/v1/communications.py` — `list_threads`, `create_thread`, `get_thread`, `update_thread` |
| Message API (list per thread, create) | Built | `list_messages`, `create_message`; `last_message_at` maintained on the thread |
| Tenant-wide message listing with filters, limit / offset and recipient counts | Built | `list_all_messages` (`GET /communications/messages`) |
| Recipient API (list per message, create) | Built | `list_recipients`, `create_recipient` |
| History | Partial | automatic rows `THREAD_CREATED`, `THREAD_STATUS_CHANGED`, `MESSAGE_CREATED`, `CAMPAIGN_CREATED`; manual append; no actor column |
| Recipient directory (clients, contacts, entities, directors with compliance bucket) | Built | `recipient_directory` (`GET /communications/recipient-directory`) |
| Bulk campaign recording (one thread + one outbound message + de-duplicated `TO` recipients) | Built | `create_campaign`, `list_campaigns`, `campaign_rows`; status restricted to `CAMPAIGN_STATUSES` |
| Sending through an email or SMS provider | Planned | `backend/app/integrations/email/__init__.py` and `sms/__init__.py` are empty; no code writes `sent_at`, `delivered_at` or `read_at` except by caller input |
| Delivery-status ingestion (webhooks) | Planned | no route; `docs/api/webhooks.md` records that no inbound webhook endpoint exists |
| Notification / email / SMS / reminder templates | Planned | no `communication_template*` table or route; `document_templates` (PR-013) is a different concept |
| Channel, status, direction, priority vocabularies | Partial | free-text `String(40)` / `String(20)`, upper-cased on write; only campaign status is validated |
| Communications Dashboard screen (`#communications`) | Partial | `frontend/src/pages/communications/CommunicationsInboxPage.tsx` — wired, read-only thread list with search and four counters |
| Thread Details screen (`#communications/<id>`) | Partial | `frontend/src/pages/communications/CommunicationThreadPage.tsx` — wired, read-only |
| Bulk Email screen (`#communications/bulk-email`) | Planned | `frontend/src/pages/communications/BulkEmailPage.tsx` renders `PendingScreen` |
| Frontend API client | Partial | `frontend/src/api/communications.ts` — five read functions; no client for messages list, directory or campaigns, no mutations |
| Authorization | Partial | local `require_admin` (owner / admin / superuser) on every `POST` / `PATCH`; reads open to every tenant member; no permission codes |
| Central audit log | Planned | `backend/app/audit/*` are placeholders; the module writes its own `communication_history` |
| Tests | Partial | `backend/tests/test_communication_models.py` (4 model tests); `backend/tests/test_billing_slice_communications.py` (8 handler tests over a fake session) |

---

## Scope

- Communication threads per tenant, optionally linked to an entity (`entity_id`) and to any other record through
  the free-text pair `linked_reference_type` / `linked_reference_id`.
- Channels recorded as data: the batch's intended vocabulary is `EMAIL`, `SMS`, `WHATSAPP`, `PORTAL`, `LETTER`,
  `PHONE`, `OTHER` (default `EMAIL`); the column accepts any upper-cased string.
- Inbound, outbound and internal messages with subject, text and HTML body, sender, scheduled / sent / delivered /
  read / received timestamps, provider and external message references, an `in_reply_to_reference`, a free-text
  `document_reference`, error code and message.
- Recipients per message with type (`TO`, `CC`, `BCC`, `FROM`, `INTERNAL`), name, address and an optional
  reference to the contact, client, entity or director record.
- Append-only activity history per thread.
- Tenant-wide message listing for the dashboard, with channel / status / direction / entity / date filters and
  limit-offset paging.
- Recipient directory aggregating clients, client contacts, entities and directors, each with the entity's open
  compliance position (`OVERDUE`, `DUE_SOON`, `ON_TRACK`) for the bulk-email filters.
- Bulk campaign recording: one thread with `linked_reference_type = "BULK_CAMPAIGN"`, one outbound message and the
  de-duplicated recipient list, in `DRAFT`, `QUEUED` or `SCHEDULED` status.
- Tenant-scoped REST API, Communications Dashboard (inbox), Thread Details and Bulk Email screens.
- Alembic migration `0037_communications` and tests.

---

## Out of Scope

- Actually sending email, SMS, WhatsApp or portal messages, and receiving provider delivery callbacks. The register
  stores what a later provider adapter will write; the adapter itself belongs to the integration layer
  (`backend/app/integrations/email`, `sms`) and is not part of this batch's built scope.
- Mailbox synchronisation (IMAP / Graph) to capture inbound mail automatically.
- Reminder scheduling. Reminder rules live in PR-015 (`compliance_reminder_rules` has its own `channel` column);
  PR-037 would be the delivery record once a worker exists.
- In-app notifications (`notifications` table and `/api/v1/notifications` router) — a separate shell feature.
- Document template authoring (`document_templates`, PR-013) and document storage; PR-037 holds only a
  `document_reference` string.
- Client-portal messaging (PR-040).
- Central audit log, permission catalogue and role administration (PR-047, PR-048).

---

## Dependencies

| Direction | Batch | Why |
| --- | --- | --- |
| Upstream | [PR-001-foundation](../PR-001-foundation/README.md) | app shell, error envelope, Alembic chain |
| Upstream | [PR-002-authentication](../PR-002-authentication/README.md) | Bearer JWT via `get_current_user` |
| Upstream | [PR-003-tenancy](../PR-003-tenancy/README.md) | `X-Tenant-ID`, `get_tenant_context`, `tenants` table (all four tables FK to it) |
| Upstream | [PR-005-client-management](../PR-005-client-management/README.md) | directory reads `clients` and `client_contacts` |
| Upstream | [PR-006-entity-master](../PR-006-entity-master/README.md) | `communication_threads.entity_id` → `entities.id`; directory reads `entities` |
| Upstream | [PR-009-directors-kmp](../PR-009-directors-kmp/README.md) | directory reads `director_kmp_persons` and open `director_kmp_appointments` |
| Upstream | [PR-014-compliance-engine](../PR-014-compliance-engine/README.md) | directory derives the compliance bucket from `compliance_items` |
| Upstream | [PR-036-schemes](../PR-036-schemes/README.md) | migration `0037_communications` revises `0036_schemes` |
| Downstream | [PR-038-billing](../PR-038-billing/README.md) | migration `0038_billing` revises `0037_communications` |
| Consumer | [PR-005-client-management](../PR-005-client-management/README.md) | `backend/app/api/v1/clients.py` joins `communication_recipients` to `communication_messages` (by lower-cased address) to compute `last_communication_at` for the contacts list |
| Not yet connected | [PR-015-compliance-calendar-reminders](../PR-015-compliance-calendar-reminders/README.md) | reminder rules name a channel but no code creates a communication from a reminder |
| Not yet connected | [PR-013-documents](../PR-013-documents/README.md) | `document_reference` is free text, not an FK to `documents` |
| Not yet connected | [PR-045-automation](../PR-045-automation/README.md), [PR-046-integrations](../PR-046-integrations/README.md) | provider adapters, queues and delivery webhooks |
| Not yet connected | [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md), [PR-048-audit-security](../PR-048-audit-security/README.md) | permission codes and central audit trail |
| Audited by | [PR-056-security-auth-hardening](../PR-056-security-auth-hardening/README.md), [PR-057-performance-query-hardening](../PR-057-performance-query-hardening/README.md), [PR-058-frontend-ux-accessibility](../PR-058-frontend-ux-accessibility/README.md) | role-guard note, query-execution count (earlier reports: unbounded list queries), missing loading / error states |

---

## As-Built Implementation Map

| Layer | Path | Notes |
| --- | --- | --- |
| Model | `backend/app/models/communication_thread.py` | `CommunicationThread` → `communication_threads` |
| Model | `backend/app/models/communication_message.py` | `CommunicationMessage` → `communication_messages` |
| Model | `backend/app/models/communication_recipient.py` | `CommunicationRecipient` → `communication_recipients` |
| Model | `backend/app/models/communication_history.py` | `CommunicationHistory` → `communication_history` |
| Model registry | `backend/app/models/__init__.py` | imports the four models (lines 223–226) |
| Migration | `backend/migrations/versions/0037_communications.py` | revision `0037_communications`, revises `0036_schemes` |
| Schemas | `backend/app/schemas/communications.py` | `CommunicationThreadCreate/Update/Read`, `CommunicationMessageCreate/Read`, `CommunicationMessageListItem`, `CommunicationRecipientCreate/Read`, `CommunicationHistoryCreate/Read`, `CommunicationDirectoryEntry`, `CommunicationCampaignRecipient/Create/Read` |
| Router | `backend/app/api/v1/communications.py` | fourteen routes; helpers `require_admin`, `get_thread_or_404`, `compliance_by_entity`, `campaign_rows`; constants `BULK_CAMPAIGN_REFERENCE`, `CAMPAIGN_STATUSES`, `DIRECTORY_LIMIT`, `COMPLIANCE_DONE_STATUSES`, `DUE_SOON_DAYS` |
| Router registration | `backend/app/api/router.py` | `include_router(communications_router, prefix=settings.api_prefix)` (line 127) |
| Provider adapters | `backend/app/integrations/email/`, `backend/app/integrations/sms/` | empty `__init__.py` + `.gitkeep`; no logic |
| Frontend API client | `frontend/src/api/communications.ts` | `listCommunicationThreads`, `getCommunicationThread`, `listCommunicationMessages`, `listCommunicationRecipients`, `listCommunicationHistory` |
| Frontend pages | `frontend/src/pages/communications/CommunicationsInboxPage.tsx`, `CommunicationThreadPage.tsx` | wired, read-only, raw antd |
| Frontend page | `frontend/src/pages/communications/BulkEmailPage.tsx` | `PendingScreen` placeholder |
| Routes | `frontend/src/App.tsx` | static `#communications`, `#communications/bulk-email`; pattern `#communications/<id>` |
| Sidebar | `frontend/src/app/navigation.ts` | group `communications` (icon `MessageSquare`) with children "Communications Dashboard" and "Bulk Email" |
| Frontend module folder | `frontend/src/modules/communications/README.md` | planning README only (intended contents, mock links); no code |
| Tests | `backend/tests/test_communication_models.py`, `backend/tests/test_billing_slice_communications.py` (uses `backend/tests/billing_slice_fakes.py`) | see `TESTING.md` |
| Generator script | `scripts/P037.ps1` | original batch output (five spec stubs, four models, schemas, router with ten routes, `0037_communications`, model tests, client, two pages, `App.tsx` patch); the working tree is authoritative |

---

## Known Gaps

1. **Nothing is delivered.** No email or SMS adapter exists, no queue drains `QUEUED` / `SCHEDULED` messages, and no
   webhook moves a message to `SENT`, `DELIVERED`, `READ` or `FAILED`. Delivery timestamps are whatever the caller
   posts on `POST /communications/threads/{thread_id}/messages`.
2. **No templates.** The master plan's notification templates and reminder templates, and the mock's "Email
   Template" picker and `{{variable}}` substitution, have no table, schema, route or screen.
3. **Free-text vocabularies.** `channel`, `status`, `priority`, `direction`, `recipient_type` and `event_type`
   accept any string; only `create_campaign` validates status. `PATCH` with `"status": null` or
   `"subject": null` reaches a `NOT NULL` column unhandled (`BACKEND.md` section 6). Closing a thread does not
   set `closed_at`.
4. **Bulk Email screen is a placeholder** although `GET /communications/recipient-directory`,
   `GET` / `POST /communications/campaigns` exist; `frontend/src/api/communications.ts` has no function for them
   and no mutation at all.
5. **Dashboard metrics are not built.** The mock's "Emails Sent / SMS Sent / Failed / Reminders Due" cards,
   volume-by-channel chart, recent campaigns and pending document-request reminders have no aggregate endpoint;
   the inbox page counts threads client-side from one unpaginated list.
6. **Unbounded list routes.** `list_threads`, `list_messages`, `list_recipients` and `list_thread_history` have no
   limit or paging; only the later routes take `limit` / `offset`. Earlier PR-057 reports flagged the module for
   `UNBOUNDED_QUERY` / `PAGINATION`; the report regenerated 2026-10-03T11:31:20Z lists only LOW `QUERY_EXECUTION`
   for `communications.py`, because the module-level `.limit(` marker is now present, not because these routes are bounded.
7. **References are not validated.** `linked_reference_id`, `contact_reference_id` and `document_reference` are
   strings; nothing checks they name a record of the same tenant. Only `entity_id` on thread create is checked.
8. **History has no actor and is user-writable.** Rows carry no `user_id`; an administrator can post any event type
   through `POST /communications/threads/{thread_id}/history`. Message and recipient creation under a thread do
   not record who did it (`owner_reference` is free text; only campaigns store the caller's user id in it).
9. **Index drift.** The migration creates `ix_communication_threads_status` and `ix_communication_messages_status`;
   the models do not declare them, so an autogenerate diff would propose dropping them.
10. **Wired screens are read-only and off the design system**: no compose / reply / close actions, no error state,
    raw antd components, entity shown by UUID, fixed `maxWidth`, timestamps unformatted
    (`docs/audits/pr058-frontend-ux-accessibility.md`). Both pages fetch in `useEffect` rather than through
    `useTenantQuery`, so the cache is not keyed by tenant.
11. **Authorization is role-string based**; every tenant member can read all correspondence including message
    bodies and addresses. No permission codes, no per-thread ownership.
12. **No HTTP-level tests** for tenant isolation, authorization or validation of the ten original routes; no
    frontend tests; `test_billing_slice_communications.py` exercises handlers against a fake session only.

---

## Mock Screens

| Screen | Image | Prompt | Implemented by |
| --- | --- | --- | --- |
| 18.1 Bulk Email | [18.1 bulk-email.png](../mockscreens/18-communications/18.1%20bulk-email.png) | [bulk-email.md](../mockscreens/prompts/18-communications/bulk-email.md) | `BulkEmailPage.tsx` (placeholder); backend `recipient-directory` and `campaigns` routes exist |
| 18.2 Communications Dashboard | [18.2 communications-dashboard.png](../mockscreens/18-communications/18.2%20communications-dashboard.png) | [communications-dashboard.md](../mockscreens/prompts/18-communications/communications-dashboard.md) | `CommunicationsInboxPage.tsx` (partial: thread list only) |

There is no mock for the thread details screen; `CommunicationThreadPage.tsx` predates the mock set. `DESIGN.md`
section 8 lists the archetypes (`bulk-email` W, `communications-dashboard` D). The dashboard mock's sidebar shows
further children (Email Templates, SMS Templates, Reminders, Campaigns) that `navigation.ts` does not define.

---

## Document Index

| File | Content |
| --- | --- |
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Domain model, vocabularies, business rules, architecture, platform-rule compliance |
| [REQUIREMENTS.md](REQUIREMENTS.md) | `REQ-COM-*` requirements with built / partial / planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands, sign-off table |
| [API.md](API.md) | The fourteen routes, schemas, status codes, examples, planned endpoints |
| [DATABASE.md](DATABASE.md) | Four tables, keys, indexes, vocabularies, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Hash routes, screens, API client, mock mapping, design-system gaps |
| [BACKEND.md](BACKEND.md) | Models, schemas, handlers, rules enforced, target items |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, PII in message bodies, threats |
| [TESTING.md](TESTING.md) | Test inventory, gaps, required tests, commands, smoke script |
| [MIGRATION.md](MIGRATION.md) | Revision `0037_communications`, downgrade, safety notes |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist from the static review |

---

## Related Documentation

- [DESIGN.md](../../DESIGN.md) — design system; section 8 inventories the `18-communications` screens.
- [SECURITY.md](../../SECURITY.md) — platform authentication and authorization as built.
- [docs/architecture/integration-layer.md](../../docs/architecture/integration-layer.md), [docs/architecture/event-driven-design.md](../../docs/architecture/event-driven-design.md) — where provider adapters and queues belong.
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md), [docs/database/tenancy.md](../../docs/database/tenancy.md), [docs/database/migrations.md](../../docs/database/migrations.md)
- [docs/api/conventions.md](../../docs/api/conventions.md), [docs/api/errors.md](../../docs/api/errors.md), [docs/api/pagination.md](../../docs/api/pagination.md), [docs/api/webhooks.md](../../docs/api/webhooks.md)
- [docs/security/authorization.md](../../docs/security/authorization.md), [docs/security/audit-logging.md](../../docs/security/audit-logging.md), [docs/security/encryption.md](../../docs/security/encryption.md)
- Audit reports: [pr056-security-auth-hardening.md](../../docs/audits/pr056-security-auth-hardening.md), [pr057-performance-query-hardening.md](../../docs/audits/pr057-performance-query-hardening.md), [pr058-frontend-ux-accessibility.md](../../docs/audits/pr058-frontend-ux-accessibility.md)

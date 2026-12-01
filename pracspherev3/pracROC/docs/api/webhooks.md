# API Webhooks

This document records the as-built state of webhooks in PracROC — there is no inbound webhook endpoint
and no outbound delivery; the only trace is a `webhook_reference` string on integration connections —
and then lays out the target design (event catalogue, subscription model, signing, retries, idempotency,
tenant scoping) clearly labelled as not yet implemented. It is for integrators planning against the
platform and for the engineers who will build PR-046's delivery layer. Facts were read from
`backend/app/integrations/`, the PR-046 models and router, `backend/app/api/v1/automation.py`,
`backend/app/workers/` and `backend/app/api/router.py`. Nothing was executed.

## Current implementation

### What exists

| Item | Path | State |
| --- | --- | --- |
| Webhook package | `backend/app/integrations/webhooks/` | Only `__init__.py` (1 line) and `.gitkeep`. No modules, no functions. |
| Other integration adapters | `backend/app/integrations/{mca,email,sms,storage,accounting}/` | Same: empty packages; `mca/client.py`, `mca/srn.py` etc. are one-line comments. |
| Background workers | `backend/app/workers/*.py` (`celery_app.py`, `compliance_tasks.py`, `document_tasks.py`, `mca_tasks.py`, `reminder_tasks.py`, `report_tasks.py`) | Two-line placeholders; no task runner is configured and no scheduler runs. |
| Outbound HTTP | whole of `backend/app/` | No `httpx`, `requests`, `aiohttp` or `urllib.request` import anywhere. The backend never calls out. |
| Inbound webhook route | `backend/app/api/router.py` | No router with "webhook", "callback" or "inbound" in its name or paths; no HMAC/signature verification code anywhere in `backend/app/`. |
| `webhook_reference` | `backend/app/models/integration_connection.py` (table `integration_connections`, `String(220)`, nullable); `backend/app/schemas/integrations.py` (`IntegrationConnectionCreate`/`Update`/`Read`) | A free-text pointer to an externally held secret or URL. It is write-only: `IntegrationConnectionRead` serialises it as `********` (`MASKED_REFERENCE`), and `update_integration` drops the mask if a client echoes it back. Nothing reads it to deliver anything. |

### What the PR-046 integration module does instead

`backend/app/api/v1/integrations.py` (tag `integrations`, admin-guarded mutations via its local
`require_admin`) is a tenant-scoped **register** of connections and their runs:

| Route | Purpose |
| --- | --- |
| `GET/POST /integrations` | List / create `IntegrationConnection` (`integration_code` unique per tenant: `uq_integration_connection_tenant_code`) |
| `GET /integrations/runs` | Tenant-wide run list (`status` filter, `limit` 100 / 500) |
| `GET/PATCH /integrations/{integration_id}` | Read / update one connection |
| `GET/POST /integrations/{integration_id}/runs` | List / record an `IntegrationRun` (`run_type` default `SYNC`, `status` default `PENDING`, counters `records_processed/succeeded/failed`, `error_code`, `error_message`) |
| `GET/POST /integrations/{integration_id}/history` | List / append `IntegrationHistory` (`event_type`, `from_status`, `to_status`, `event_at`) |

Runs and history rows are **recorded by the client**, not produced by an engine. The same pattern holds
for PR-045 automation (`automation_rules` with `trigger_type`, `action_type`, `trigger_config_json`,
`action_config_json`, `schedule_expression`; `POST /automation/rules/{rule_id}/runs` stores an
`AutomationRun` with a client-supplied `status`) and for in-app notifications (`notifications` table with
`title`, `body`, `severity`, `notification_type`, `module`, `target_type`, `target_id`, `read_at`,
served by `GET /notifications` and the read/unread actions). None of these emit anything outside the
database.

Summary for integrators: **today PracROC can only be polled.** Poll the list endpoints with
`updated_at` ordering client-side, or the `*/history` endpoints for status transitions.

## Target design (not yet implemented)

Everything below is a proposal consistent with `docs/architecture/event-driven-design.md` and
`docs/architecture/integration-layer.md`; no table, route or module named here exists.

### Event catalogue (initial)

Events are named `<module>.<resource>.<verb>` in the past tense and carry the resource `Read` model as
`data`. Proposed first set, chosen because each already has a status column or history table to hook:

| Event | Emitted when | Payload `data` |
| --- | --- | --- |
| `compliance.item.status_changed` | `PATCH /compliance/items/{id}` changes `status` | `ComplianceItemRead` + `from_status`, `to_status` |
| `filing.filing.status_changed` | filing status transitions, incl. `/resubmit` | `FilingRead` |
| `filing.srn.recorded` | SRN / challan / acknowledgement reference saved (PR-022 module) | reference record |
| `document.document.uploaded` | `POST /documents/upload` or `POST /documents/{id}/versions/upload` | `DocumentRead` (no file bytes) |
| `work.task.reviewed` / `work.task.approved` | `POST /tasks/{task_id}/reviews` and `POST /tasks/{task_id}/approvals` in `work.py` | task record |
| `dsc.certificate.expiring` | scheduled, from `valid_to` | `DscRead` |
| `integration.run.completed` | `IntegrationRun.status` reaches a terminal value | `IntegrationRunRead` |

### Subscription model

- New table `webhook_subscriptions` (`id`, `tenant_id` FK `tenants.id` `ondelete=CASCADE` indexed,
  `integration_id` FK `integration_connections.id` nullable, `url`, `secret_reference`, `event_types`
  JSON array, `status` `ACTIVE|PAUSED|DISABLED`, `created_by`, timestamps) managed through
  `GET/POST /webhooks/subscriptions`, `PATCH /webhooks/subscriptions/{id}`,
  `POST /webhooks/subscriptions/{id}/test`.
- New table `webhook_deliveries` (`id`, `tenant_id`, `subscription_id`, `event_id`, `event_type`,
  `attempt`, `status` `PENDING|DELIVERED|FAILED|DEAD`, `response_status`, `response_ms`, `next_attempt_at`,
  `last_error`) exposed read-only through `GET /webhooks/deliveries` and
  `POST /webhooks/deliveries/{id}/redeliver`.
- Secrets are never stored in the row: `secret_reference` points at the secret store, matching the
  existing `credential_reference` / `webhook_reference` convention and its masking.

### Delivery format

```http
POST https://customer.example/hooks/pracroc
Content-Type: application/json
User-Agent: PracROC-Webhooks/1
X-PracROC-Event: compliance.item.status_changed
X-PracROC-Event-Id: 7e4b0b2c-1f0a-4a8e-9b1a-2c3d4e5f6a7b
X-PracROC-Tenant-Id: 2b1c6c4e-8a6d-4f0b-9f44-0f3c9f2a1d11
X-PracROC-Delivery-Id: 0c9d8e7f-6a5b-4c3d-8e2f-1a0b9c8d7e6f
X-PracROC-Timestamp: 1790000000
X-PracROC-Signature: v1=<hex HMAC-SHA256>

{
  "id": "7e4b0b2c-1f0a-4a8e-9b1a-2c3d4e5f6a7b",
  "type": "compliance.item.status_changed",
  "occurred_at": "2026-10-03T09:15:00Z",
  "tenant_id": "2b1c6c4e-8a6d-4f0b-9f44-0f3c9f2a1d11",
  "api_version": "v1",
  "data": { "id": "...", "status": "FILED", "from_status": "IN_PROGRESS", "to_status": "FILED" }
}
```

### Signing

- `X-PracROC-Signature: v1=HMAC_SHA256(secret, "<timestamp>.<raw body>")` in lower-case hex.
- Receivers must reject a timestamp older than 5 minutes (replay window) and compare signatures in
  constant time.
- Secret rotation: a subscription may hold two active secrets for 24 hours; during rotation the header
  carries two `v1=` values separated by commas.

### Retries and ordering

- Success is any 2xx within 10 seconds. Anything else, including timeouts and 3xx, is a failure.
- Exponential back-off with jitter: 1 min, 5 min, 30 min, 2 h, 8 h, 24 h (6 attempts), then `DEAD`;
  dead deliveries stay listable and manually redeliverable for 30 days.
- Ordering is not guaranteed across events; each payload carries `occurred_at` and the full current
  state so a late delivery can be ignored by comparing `updated_at`.
- Delivery runs in a worker (the `backend/app/workers/` package is reserved for this); the request that
  caused the event only writes an outbox row inside the same transaction, so an event is never emitted for
  a rolled-back change.

### Idempotency

- `X-PracROC-Event-Id` is stable across retries of the same event; receivers deduplicate on it.
- `X-PracROC-Delivery-Id` is unique per attempt, for support correlation (it maps to `error.request_id`
  style tracing on the PracROC side).
- Redelivery through the API reuses the event id.

### Tenant scoping and authorization

- A subscription belongs to exactly one tenant; the outbox row carries `tenant_id` and the dispatcher
  selects subscriptions `WHERE tenant_id = event.tenant_id`, so a tenant can never receive another
  tenant's event (platform rule 3).
- Managing subscriptions is a mutation guarded like other integration admin actions
  (`owner`/`admin`/`superuser` today; a `webhooks.manage` permission code once PR-047 codes are enforced).
- Payloads carry the `Read` model only: no credentials, no file bytes, no AI-draft content before human
  review (platform rule 5), and documents are referenced by ID so the receiver must call
  `GET /documents/{id}/download` with its own credentials.
- Creating, pausing and deleting a subscription and every `DEAD` delivery is written to the security
  audit trail (platform rule 4).

### Inbound webhooks (from providers)

Separate from outbound: a provider-specific route such as `POST /api/v1/integrations/{integration_id}/
inbound` that verifies the provider's signature using `webhook_reference` as the secret pointer, stores
the raw payload as an `IntegrationRun` with `direction="INBOUND"`, and processes it asynchronously. It
must stay exempt from `X-Tenant-ID` (the tenant is resolved from the path) and must never trust the body
for tenant identity.

## Gaps

1. No outbound delivery, no worker, no outbox: external systems can only poll.
2. No inbound endpoint and no signature verification code; provider callbacks cannot be received.
3. `webhook_reference` is stored and masked but unused.
4. Runs and history are self-reported by clients, so "integration status" is whatever the client last
   wrote.
5. Event names, payload shapes and retry policy above are proposals and need sign-off before any
   subscription table is migrated.

## Related

- [conventions.md](conventions.md), [errors.md](errors.md), [versioning.md](versioning.md)
- [../architecture/event-driven-design.md](../architecture/event-driven-design.md),
  [../architecture/integration-layer.md](../architecture/integration-layer.md)
- [../../specs/PR-046-integrations/README.md](../../specs/PR-046-integrations/README.md),
  [../../specs/PR-045-automation/README.md](../../specs/PR-045-automation/README.md),
  [../../specs/PR-033-mca-integration/README.md](../../specs/PR-033-mca-integration/README.md),
  [../../specs/PR-015-compliance-calendar-reminders/README.md](../../specs/PR-015-compliance-calendar-reminders/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._

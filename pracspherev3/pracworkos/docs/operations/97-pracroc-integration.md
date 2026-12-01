# PracROC Integration (INT-1)

Status: built and tested locally; not deployed; not accepted.

PracROC compliance items, work tasks and filings appear as office tasks in one Office workspace per organization. PracROC stays the system of record; PracWorkOS never writes back to it. Wire contract: `pracROC/docs/integration/pracsphere-integration-contract-v1.md`. Decision: `spec/26-architecture-decision-closure/90-adr-int-001-product-integration-platform.md`.

## How it works

1. PracROC appends a thin CloudEvent (`pracroc.<record_type>.changed`) to the Redis stream `pracsphere:events:v1`.
2. `scripts/integration_stream_consumer.py` reads it in consumer group `pracworkos`, finds the connection for the event's `tenantid` in `integration_tenant_routes`, and binds that organization's tenant scope and the event's `correlationid`.
3. It skips event ids already recorded in `integration_inbound_events`, fetches the record view from PracROC (`GET /api/v1/integration/records/{type}/{id}`), and applies it as one office task through `OfficeCoreService`, acting as the connection's run-as user.
4. The stream entry is acknowledged only after the database transaction commits. Failures are retried with backoff (15 s doubling, capped at 15 min); after 5 attempts the event is marked `DEAD`, a `workflow_dead_letters` row (`source_kind = INTEGRATION_EVENT`) is written and the entry is acknowledged.
5. `scripts/integration_reconcile.py` pages PracROC's `changes` API from each connection's stored cursor and applies the same logic, so missed events are repaired.

### Mapping

| Office task field | From the PracROC record view |
| --- | --- |
| Title | `form_code - title` (no prefix when absent or already present) |
| Description | Short summary (record kind, entity, status, due date) and `Open in PracROC: <deep_link>` |
| Due | `due_date` at 18:00 Asia/Kolkata |
| Assignee | Active workspace member whose email matches `assignee.email`; otherwise unassigned. Re-applied only when PracROC's assignee changes, so a local reassignment is kept until then |
| Priority | Normal |
| Status on create | `IN_PROGRESS` when PracROC says in progress, `DONE`/`CANCELLED` when closed, otherwise `TODO` |
| Status on update | `DONE`/`CANCELLED` always applied. `OPEN`/`IN_PROGRESS` never reopen a task a person closed; a task the sync closed may be reopened by the sync |

Views older than the last applied `updated_at` are ignored. If a person deletes the local task, it is not recreated.

### Duplicate safety

The link reservation (`INSERT .. ON CONFLICT DO NOTHING` plus `SELECT .. FOR UPDATE` on the unique external key), the task creation and the idempotency ledger row run in one database transaction: `OfficeCoreService`'s own `session.begin()` joins it as a savepoint. A crash rolls everything back, and concurrent workers for the same record serialise on the link row, so each external record yields exactly one task.

## Set up

1. In PracROC, create a service client for the tenant with scope `integration.read`; note the `client_id` and `client_secret` (PracROC side; see the contract section 5).
2. Apply the migration: `alembic upgrade integration_hub_0001` (or the merged head once the working-tree heads are merged).
3. Create the connection as an organization owner or administrator (permission `integration.connection.manage`):

   ```http
   POST /api/v1/organizations/{organization_id}/integrations/connections
   {
     "name": "PracROC",
     "external_tenant_id": "<PracROC tenant UUID>",
     "base_url": "https://<pracroc api host>",
     "client_id": "<service client id>",
     "client_secret": "<service client secret>",
     "target_workspace_id": "<Office workspace UUID>",
     "run_as_user_id": "<member holding office.task.manage there>"
   }
   ```

   The target must be an active Office workspace of the organization and the run-as user must hold `office.task.manage` in it. The secret is stored encrypted and is always returned masked. One PracROC tenant can be connected to only one organization.
4. `POST .../connections/{id}/test` fetches a token and marks the connection `ACTIVE` (or `ERROR` with `last_error`).
5. `POST .../connections/{id}/reconcile` with `{"max_pages": 5}` runs a bounded synchronous reconciliation; use it for the first import.

Other endpoints: `GET .../connections`, `GET/PATCH .../connections/{id}` (`enabled: false` stops routing; a new `client_secret` rotates it), `GET .../connections/{id}/links`, `GET .../connections/{id}/events?status=FAILED`. Reads need `integration.connection.read`.

## Run

From `backend/` on Windows:

```powershell
.\.venv\Scripts\python.exe scripts\integration_stream_consumer.py           # long-running
.\.venv\Scripts\python.exe scripts\integration_stream_consumer.py --once    # one batch
.\.venv\Scripts\python.exe scripts\integration_reconcile.py --max-pages 50  # schedule this
```

The consumer creates the group at the stream's current end (`$`); run reconciliation after the first start so earlier changes are imported. Nothing schedules reconciliation automatically yet.

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `PRACWORKOS_INTEGRATION_EVENTS_STREAM` | `pracsphere:events:v1` | Shared stream key |
| `PRACWORKOS_INTEGRATION_EVENTS_REDIS_URL` | `REDIS_URL` | Broker Redis, when different from the application Redis |
| `PRACWORKOS_INTEGRATION_CONSUMER_GROUP` | `pracworkos` | Consumer group name |
| `PRACWORKOS_INTEGRATION_HTTP_TIMEOUT_SECONDS` | `10` | PracROC API timeout |
| `PRACWORKOS_INTEGRATION_PUBLISH_EVENT_TYPES` | empty | Comma-separated PracWorkOS domain event types to publish to the stream |

Client secrets are encrypted with a key derived from `PRACWORKOS_AUTH_JWT_SECRET`; rotating that secret makes stored client secrets unreadable, so re-enter them after a rotation.

## Publishing PracWorkOS events

The wildcard outbox consumer `integration-stream-publisher` publishes a CloudEvent (`source` `pracworkos://organizations/{org}`, `type` `pracworkos.<event type>`, data limited to ids/status) only for event types listed in `PRACWORKOS_INTEGRATION_PUBLISH_EVENT_TYPES`. The default list is empty, so nothing is published. It runs inside domain-event outbox processing; the existing `scripts/event_workflow_worker.py` cannot currently run (it looks up a session factory that does not exist), so no outbox worker is operational yet.

## Troubleshooting

- `integration event dropped: no connection for tenant` in logs: no enabled connection has that `external_tenant_id`.
- Events stuck `FAILED`: see `last_error` via the events endpoint; they retry on redelivery after `next_attempt_at`.
- `DEAD` events: listed in `workflow_dead_letters`; fix the cause, then run reconciliation to repair state.
- Logs from the consumer carry `correlation_id` = the event's `correlationid`, and PracROC calls forward it as `X-Correlation-ID`.

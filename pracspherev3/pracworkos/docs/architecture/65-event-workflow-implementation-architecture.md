# Event, Notification, Scheduler & Automation Implementation Architecture

PW-024 implements the shared event-driven workflow layer defined by SPEC-023.

## Domain Event Envelope

Every durable event carries:

- stable event ID,
- event type/version,
- aggregate type/ID,
- optional workspace and actor,
- occurrence time,
- payload and metadata,
- correlation/causation IDs,
- depth.

Events are past-tense facts or explicit system requests.

The owning domain controls when an event is emitted.

## Transactional Outbox

`domain_event_outbox` is the durable event queue.

Canonical domain services should insert the event into the same PostgreSQL transaction as the business mutation.

This gives at-least-once processing semantics without relying on an in-memory event bus.

## Consumer Inbox / Idempotency

`event_consumer_receipts` records:

- event ID,
- consumer key,
- completion/failure state,
- processed time.

A consumer that already completed for an event is skipped on retry.

Consumers must still be designed idempotently because process crashes may occur around external side effects.

## Retry and Dead-Letter

Outbox processing:

- claims rows with `FOR UPDATE SKIP LOCKED`,
- retries with bounded exponential delay,
- moves exhausted events to Dead Letter.

Scheduled jobs and notification deliveries use the same bounded-retry principle.

Dead-letter records contain operational identifiers and small summaries, not full sensitive business payloads.

## Scheduler

`scheduled_workflow_jobs` is a durable scheduler foundation.

Current safe job type:

- `EMIT_EVENT`

A scheduled job can emit a registered event at a future time.

Optional recurrence uses a positive minute interval.

Canonical recurring business definitions remain owned by their domain. The scheduler is an execution mechanism, not the canonical Recurring record.

## Reminders

The shared scheduler can schedule `system.reminder.due`.

The reminder event creates a notification delivery request.

Domain-specific Personal, Health, Finance and other reminders remain canonical in their domains.

## Notification Preferences

Notification preferences are user-owned and support:

- IN_APP
- EMAIL
- PUSH
- event-specific or wildcard preferences
- optional digest mode foundation.

In-app defaults to enabled when no explicit preference exists.

## Notification Delivery Queue

`notification_deliveries` is a delivery queue, not a duplicate user-facing Notification record.

Concrete adapters are registered explicitly through `NotificationAdapterRegistry`.

PW-024 intentionally does not send email, push or arbitrary network traffic without a configured adapter.

The existing Global Productivity Notifications surface remains the canonical in-app notification experience.

## Safe Automation Rules

Workspace automation rules contain:

- trigger event type,
- bounded declarative conditions,
- bounded action list,
- run-as user,
- max event depth.

No arbitrary:

- Python,
- shell,
- SQL,
- JavaScript,
- HTTP callback

is executed from rule JSON.

Current registered action types:

- `REQUEST_NOTIFICATION`
- `EMIT_EVENT`
- `SCHEDULE_EVENT`

Future domain mutation actions must be registered adapters that call canonical domain services.

## Conditions

Supported condition operators:

- `eq`
- `ne`
- `in`
- `contains`
- `exists`

Conditions read only from:

- event envelope,
- payload,
- metadata.

There is no `eval`.

## Loop Prevention

Automation uses:

- event depth,
- per-rule max depth,
- global max event depth,
- idempotent `rule_id:event_id` run key,
- max action count.

This prevents uncontrolled event loops.

## Automation Run History

`workflow_automation_runs` records:

- rule,
- triggering event,
- idempotency key,
- status,
- action count,
- timestamps,
- stable error code.

## Search Integration

The built-in wildcard Search consumer looks only for explicit Search metadata:

```json
{
  "search": {
    "record_type": "office.task",
    "record_id": "...",
    "operation": "UPSERT"
  }
}
```

It then queues the PW-023 Search index job.

The event layer does not infer searchable fields.

## Workflow Control Center

The web Control Center is discoverable through the Command Palette for the active workspace.

It provides:

- channel preferences,
- workflow operational counts,
- safe automation rule foundation,
- enable/disable controls,
- recent run history.

## Worker Commands

Event + delivery worker:

```powershell
cd backend
python scripts/event_workflow_worker.py
```

Scheduler worker:

```powershell
cd backend
python scripts/workflow_scheduler_worker.py
```

Production deployment should run these as supervised worker processes or an equivalent worker runtime.

## Delivery Semantics

PracWorkOS assumes at-least-once internal delivery.

Exactly-once external side effects are not assumed.

Idempotency, consumer receipts, dedupe keys and canonical service guards are required.
